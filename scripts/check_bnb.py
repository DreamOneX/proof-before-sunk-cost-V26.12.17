import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from urllib.request import Request, urlopen


DEFAULT_ADDRESS = "0xf9711d5B226b8f4821c42aaa962fd79b458817d3"
NODES = ("https://bsc-rpc.publicnode.com/", "https://bsc-dataseed.binance.org/")
BEIJING = timezone(timedelta(hours=8))


def rpc(node, method, *params):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    request = Request(node, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        reply = json.load(response)
    if not isinstance(reply, dict) or reply.get("id") != 1:
        raise ValueError(f"{method} 响应格式异常")
    if reply.get("error") or reply.get("result") is None:
        raise ValueError(f"{method} 查询失败，{reply.get('error') or '结果为空'}")
    return reply["result"]


def format_bnb(wei):
    whole, fraction = divmod(wei, 10**18)
    return f"{whole}.{fraction:018d}".rstrip("0").rstrip(".")


def check_balance(address):
    errors = []
    for node in NODES:
        try:
            if int(rpc(node, "eth_chainId"), 16) != 56:
                raise ValueError("节点未连接 BSC 主网")
            block = rpc(node, "eth_getBlockByNumber", "latest", False)
            height = int(block["number"], 16)
            timestamp = datetime.fromtimestamp(int(block["timestamp"], 16), BEIJING)
            wei = int(rpc(node, "eth_getBalance", address, hex(height)), 16)
            return f"{timestamp:%Y-%m-%d %H:%M:%S} 北京时间  区块 {height}  {format_bnb(wei)} BNB"
        except (OSError, HTTPException, ValueError, TypeError, KeyError, OverflowError) as error:
            errors.append(f"{node} {error}")
    raise RuntimeError("查询失败，未取得余额\n" + "\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description="查询 BNB Smart Chain 主网上的原生 BNB 余额")
    parser.add_argument("address", nargs="?", default=DEFAULT_ADDRESS, help="公开钱包地址，默认查原帖地址")
    parser.add_argument("--watch", nargs="?", type=int, const=60, metavar="秒", help="定时刷新，默认间隔 60 秒，按 Ctrl+C 退出")
    args = parser.parse_args()
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.address):
        parser.error("公开地址应为 0x 开头的 40 位十六进制数")
    if args.watch is not None and args.watch <= 0:
        parser.error("刷新间隔必须是正整数")

    print(f"https://bscscan.com/address/{args.address}", flush=True)
    while True:
        try:
            print(check_balance(args.address), flush=True)
        except RuntimeError as error:
            print(error, file=sys.stderr)
            if not args.watch:
                return 1
        if not args.watch:
            return 0
        time.sleep(args.watch)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
