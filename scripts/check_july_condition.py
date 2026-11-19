"""Offline check of the two CTF positions in the published July 17 mint.

Deployment sources for the position encoding, event ABI and adapter split:
https://polygonscan.com/address/0x4D97DCd97eC945f40cF65F87097ACe5EA0476045#code
https://polygonscan.com/address/0xd91E80cF2E7be2e162c6513ceD06f1dD0dA35296#code
Requires an OpenSSL build exposing the Ethereum KECCAK-256 digest.
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = "v2-one-receipt-20261119T000721Z-a458e88b"
CONDITIONAL_TOKENS = "0x4d97dcd97ec945f40cf65f87097ace5ea0476045"
ADAPTER = "0xd91e80cf2e7be2e162c6513ced06f1dd0da35296"
P = 21888242871839275222246405745257275088696311157297823662689037894645226208583


def openssl_binary():
    git = shutil.which("git")
    candidates = [shutil.which("openssl")]
    if git:
        candidates.append(Path(git).resolve().parents[1] / "mingw64/bin/openssl.exe")
    for binary in candidates:
        if binary and Path(binary).is_file():
            probe = subprocess.run([binary, "dgst", "-keccak-256", "-binary"],
                                   input=b"", capture_output=True)
            if probe.returncode == 0 and probe.stdout.hex() == (
                "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
            ):
                return binary
    raise RuntimeError("Requires OpenSSL with KECCAK-256 (tested with Git for Windows).")


def root_position(condition, collateral, index_set, keccak):
    # CTHelpers.getCollectionId with zero parent: hash to alt_bn128, compress x and y parity.
    seed = int.from_bytes(keccak(condition + index_set.to_bytes(32, "big")), "big")
    x = seed
    while True:
        x = (x + 1) % P
        y_squared = (x**3 + 3) % P
        if pow(y_squared, (P - 1) // 2, P) in (0, 1):
            break
    collection = x | ((seed >> 255) << 254)
    return int.from_bytes(keccak(collateral.to_bytes(20, "big") + collection.to_bytes(32, "big")), "big")


def check(receipt, keccak):
    assert receipt["status"] == "0x1" and int(receipt["blockNumber"], 16) == 90398405
    logs = {int(log["logIndex"], 16): log for log in receipt["logs"]}
    assert len(receipt["logs"]) == len(logs) == 29 and list(logs) == list(range(1954, 1983))
    for log in logs.values():
        assert log["removed"] is False
        assert all(log[k] == receipt[k] for k in ("blockHash", "transactionHash", "transactionIndex", "blockNumber"))

    def event(index, emitter, signature, topic_count):
        log = logs[index]
        topics = log["topics"]
        assert log["address"] == emitter and len(topics) == topic_count
        assert topics[0] == "0x" + keccak(signature.encode("ascii")).hex()
        raw = bytes.fromhex(log["data"][2:])
        assert len(raw) % 32 == 0
        return topics, [int.from_bytes(raw[i:i+32], "big") for i in range(0, len(raw), 32)]

    topics, data = event(1969, CONDITIONAL_TOKENS, "PositionSplit(address,address,bytes32,bytes32,uint256[],uint256)", 4)
    stakeholder, parent, condition = topics[1:]
    collateral, offset, raw_pairs, count, left, right = data
    assert int(stakeholder, 16) == int(ADAPTER, 16) and int(parent, 16) == 0
    assert (offset, raw_pairs, count, left, right) == (96, 115070000, 2, 1, 2)
    adapter_topics, amount = event(1971, ADAPTER, "PositionSplit(address,bytes32,uint256)", 3)
    assert adapter_topics[2] == condition and amount == [raw_pairs]
    ids = [root_position(bytes.fromhex(condition[2:]), collateral, i, keccak) for i in (left, right)]

    exchange = logs[1980]["address"]
    assert exchange == "0xe2222d279d744050d28e00520010520000310f59"
    # Follow each complete set from mint through the two intermediary accounts into the exchange.
    route = [0, int(stakeholder, 16), int(adapter_topics[1], 16), int(exchange, 16)]
    for i, index in enumerate((1968, 1970, 1972)):
        batch, amounts = event(index, CONDITIONAL_TOKENS, "TransferBatch(address,address,address,uint256[],uint256[])", 4)
        assert [int(t, 16) for t in batch[2:]] == route[i:i+2]
        assert amounts == [64, 160, 2, *ids, 2, raw_pairs, raw_pairs]
    for index, token, quantity in ((1973, ids[1], 15070000), (1975, ids[1], 100000000), (1979, ids[0], raw_pairs)):
        transfer, amounts = event(index, CONDITIONAL_TOKENS, "TransferSingle(address,address,address,uint256,uint256)", 4)
        order, fill = event(index+1, exchange, "OrderFilled(bytes32,address,address,uint8,uint256,uint256,uint256,uint256,bytes32,bytes32)", 4)
        assert int(transfer[2], 16) == int(exchange, 16) and transfer[3] == order[2]
        assert amounts == [token, quantity] and len(fill) == 7
        assert fill[0] == 0 and fill[1] == token and fill[3] == quantity
    return {"condition_id": condition, "collateral": f"0x{collateral:040x}", "raw_complete_sets": raw_pairs,
            "taker_index_set": left, "taker_position_id": hex(ids[0]), "passive_index_set": right,
            "passive_position_id": hex(ids[1]), "passive_share_amounts_raw": [15070000, 100000000]}


def main():
    if not __debug__:
        raise SystemExit("This replay requires assertions enabled.")
    manifest = json.loads((ROOT / f"data/manifests/{RUN}.json").read_bytes())
    results = []
    for request in manifest["requests"]:
        body = (ROOT / request["local_file"]).read_bytes()
        assert len(body) == request["body_bytes"] and hashlib.sha256(body).hexdigest() == request["sha256"]
        results.append(json.loads(body)["result"])
    chain, receipt = results
    assert int(chain, 16) == 137 and receipt["blockHash"] == manifest["block_hash"]
    assert receipt["transactionHash"] == manifest["requests"][1]["request"]["params"][0]
    binary = openssl_binary()

    def keccak(value):
        return subprocess.run([binary, "dgst", "-keccak-256", "-binary"],
                              input=value, capture_output=True, check=True).stdout

    print(json.dumps(check(receipt, keccak), indent=2))


if __name__ == "__main__":
    main()
