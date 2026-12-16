from coincurve import PublicKey
from eth_hash.auto import keccak

# ADDRESS = "f9711d5b226b8f4821c42aaa962fd79b458817d3"
ADDRESS = "618c3beea32efe4c46b57075ddddcb40bed8da50"

def derive(private_key):
    public_key = PublicKey.from_secret(
        private_key
    ).format(compressed=False)[1:]

    address = keccak(public_key)[-20:]

    return public_key.hex(), address.hex()

# def generate_keys():
#     with open("keys.txt", "r") as f:
#         for line in f:
#             key = "418b15352d981c01892695aa6d4545b54685cf38d14c" + line.split("\t")[0]
#             yield key

def generate_keys():
    PREFIX = "76231b692684b55d5c6ff18bdd131c7b3fbc30b3a2bf576cb559ed1b31" # + "ec1321"
    POSTFIX_LENGTH = 6
    for i in range(16**POSTFIX_LENGTH):
        key = PREFIX + hex(i)[2:].rjust(POSTFIX_LENGTH, "0")
        yield key

for key in generate_keys():
    pubkey, address = derive(bytes.fromhex(key))

    # if match(key, pubkey, address):
    #     save_result(key, pubkey, address)

    if address == ADDRESS:
        print(f"Private Key: {key}")
        print(f"Public Key: {pubkey}")
        print(f"Address: {address}")
        break
    else:
        print(f"Bad Key: {key}")