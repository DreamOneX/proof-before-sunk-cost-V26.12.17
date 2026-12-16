#!/usr/bin/env python3
"""按综合概率评分枚举 20 位卡牌。仅使用 Python 标准库。"""

import argparse
import heapq
import json
import math
import sys
from pathlib import Path

CHARS = "0123456789abcdef"
LENGTH = 20


def generate_cards(
    data,
    min_confidence=10.0,
    min_joint_confidence=0.0,
    limit=100,
    order="desc",
    with_score=True,
):
    """返回卡牌字符串列表，或 (字符串, 综合评分) 列表。

    阈值单位是原始百分比，例如 10.0 表示 10%。
    limit=None 表示全部；order='desc'/'asc' 分别表示降序/升序。
    综合评分为各位置概率因子的乘积，而不是真实联合概率估计。
    """
    if order not in ("desc", "asc"):
        raise ValueError("order 必须为 desc 或 asc")
    if limit is not None and (not isinstance(limit, int) or limit < 0):
        raise ValueError("limit 必须是非负整数或 None")
    for threshold in (min_confidence, min_joint_confidence):
        if not 0 <= threshold <= 100:
            raise ValueError("confidence 阈值必须在 0 到 100 之间")
    if limit == 0:
        return []

    # single_character 和 joint_character 就是 JSON 顶层字段。
    single = data.get("single_character", {})
    joint = data.get("joint_character", {}) or {}

    choices = [set(CHARS) for _ in range(LENGTH)]
    covered = set()
    steps = [[] for _ in range(LENGTH)]
    direction = -1 if order == "desc" else 1
    base_log_score = 0.0

    def position_index(value):
        pos = int(value) - 1
        if not 0 <= pos < LENGTH:
            raise ValueError(f"非法字符位置：{value}")
        return pos

    def add_factor(positions, entries, threshold):
        nonlocal base_log_score
        weights = {}
        for chars, percentage in entries:
            p = float(percentage)
            if not math.isfinite(p) or not 0 <= p <= 100:
                raise ValueError(f"非法百分比：{percentage}")
            if all(c in CHARS and len(c) == 1 for c in chars):
                if p > 0 and p >= threshold:
                    # 对数避免极小概率相乘造成的下溢。
                    weights[chars] = math.log(p) - math.log(100)

        if not weights:
            return False

        for i, pos in enumerate(positions):
            covered.add(pos)
            choices[pos].intersection_update(chars[i] for chars in weights)

        reference = (max if order == "desc" else min)(weights.values())
        base_log_score += reference
        costs = {
            chars: direction * (w - reference)
            for chars, w in weights.items()
        }

        if len(positions) == 1:
            steps[positions[0]].append(
                (None, {chars[0]: cost for chars, cost in costs.items()})
            )
        else:
            i, j = positions
            # 统一为较早位置在前，保留原矩阵字符方向。
            if i > j:
                i, j = j, i
                costs = {(b, a): cost for (a, b), cost in costs.items()}

            # 第一个位置确定时先计入最小可能代价；
            # 第二个位置确定时补齐实际代价。提前排除不可能组合。
            best = {}
            for (a, b), cost in costs.items():
                best[a] = min(best.get(a, math.inf), cost)
            steps[i].append((None, best))
            steps[j].append((i, {
                (a, b): cost - best[a]
                for (a, b), cost in costs.items()
            }))
        return True

    # 单位置：
    # 支持 "1": {"天": 30, ...}；
    # 也兼容 "position_1": {"position": 1, "confidence": {...}}。
    for key, rule in single.items():
        if "confidence" in rule:
            pos = rule.get("position", key)
            probabilities = rule["confidence"]
        else:
            pos = key
            probabilities = rule

        pos = position_index(str(pos).removeprefix("position_"))
        if not add_factor(
            (pos,),
            (((c,), p) for c, p in probabilities.items()),
            min_confidence,
        ):
            return []

    # 联合位置名不固定，以每项实际的 positions 为准。
    # 缺少任意联合位置（甚至整个 joint_character）均不报错。
    for rule in joint.values():
        positions = tuple(position_index(p) for p in rule["positions"])
        if len(positions) != 2 or positions[0] == positions[1]:
            raise ValueError("每项联合位置必须包含两个不同的位置")
        entries = (
            ((a, b), p)
            for a, row in rule["support_percent"].items()
            for b, p in row.items()
        )
        if not add_factor(positions, entries, min_joint_confidence):
            return []

    missing = sorted(set(range(LENGTH)) - covered)
    if missing:
        raise ValueError(f"位置缺少概率数据：{[p + 1 for p in missing]}")
    if any(not domain for domain in choices):
        return []

    # 优先队列：代价越低越优先；同分优先完成更长的字符串。
    # 所有未确定的代价下界为零，因此可按指定方向逐个输出。
    choices = [sorted(domain) for domain in choices]
    queue = [(0.0, 0, "")]
    results = []

    while queue and (limit is None or len(results) < limit):
        cost, _, card = heapq.heappop(queue)
        pos = len(card)

        if pos == LENGTH:
            log_score = base_log_score + direction * cost
            score = math.exp(log_score)
            results.append((card, score) if with_score else card)
            continue

        for char in choices[pos]:
            new_cost = cost
            for previous, costs in steps[pos]:
                key = char if previous is None else (card[previous], char)
                if key not in costs:
                    break
                new_cost += costs[key]
            else:
                heapq.heappush(queue, (new_cost, -(pos + 1), card + char))

    return results


def parse_limit(value):
    if value.lower() in ("all", "none"):
        return None
    try:
        result = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("limit 必须是非负整数或 all")
    if result < 0:
        raise argparse.ArgumentTypeError("limit 不能小于 0")
    return result


def main():
    parser = argparse.ArgumentParser(description="按综合评分生成卡牌")
    parser.add_argument("input", nargs="?",
                        default=str(Path(__file__).resolve().parents[1] / "data" / "confidence.json"),
                        help="输入 JSON 文件")
    parser.add_argument("--min-confidence", type=float, default=10.0,
                        help="单字符最低百分比（默认 10）")
    parser.add_argument("--min-joint-confidence", type=float, default=0.0,
                        help="联合字符最低百分比（默认 0，仍排除零概率）")
    parser.add_argument("--limit", type=parse_limit, default=100,
                        help="输出数量；all 表示全部")
    parser.add_argument("--order", choices=("desc", "asc"), default="desc")
    parser.add_argument("--no-score", action="store_true",
                        help="仅输出卡牌字符串")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--output", help="输出文件（默认输出到终端）")
    args = parser.parse_args()

    try:
        with open(args.input) as f:
            data = json.load(f)
        cards = generate_cards(
            data,
            min_confidence=args.min_confidence,
            min_joint_confidence=args.min_joint_confidence,
            limit=args.limit,
            order=args.order,
            with_score=not args.no_score,
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        # parser.exit(1, f"错误：{exc}\n")
        raise exc

    if args.format == "json":
        output = cards if args.no_score else [
            {"card": card, "score": score} for card, score in cards
        ]
        content = json.dumps(output, ensure_ascii=False, indent=2)
    elif args.no_score:
        content = "\n".join(cards)
    else:
        content = "\n".join(f"{card}\t{score:.12e}" for card, score in cards)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(content + "\n")
    elif content:
        print(content)

    if not cards and args.limit != 0:
        print("没有符合条件的卡牌，请检查概率阈值。", file=sys.stderr)


if __name__ == "__main__":
    main()
