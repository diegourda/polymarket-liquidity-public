"""Count trade_key overlap between the two post-change pilot directories.

Uses the hash-verified hourly shard reader from reward_change_full_coverage.py
and consumes only the `fills` table's pilot_id, condition_id and trade_key
columns; no prices, sizes or outcomes are used, and nothing is written.
Usage: python scripts/postchange_fill_overlap.py <postchange-*.json manifests>
"""

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.reward_change_full_coverage import PILOT, shard_rows  # noqa: E402


def main(paths):
    csv.field_size_limit(16 * 1024 * 1024)
    keys = defaultdict(set)
    pairs = defaultdict(set)
    rows = Counter()

    def consume(table, row):
        if table != "fills":
            return
        pilot = row["pilot_id"]
        rows[pilot] += 1
        if row["trade_key"]:
            keys[pilot].add(row["trade_key"])
            pairs[pilot].add((row["condition_id"], row["trade_key"]))

    inputs, files = shard_rows(paths, consume)
    a, b = PILOT, PILOT + "b"
    print(json.dumps({
        "shards": len(inputs),
        "unique_manifested_files": files,
        "fill_rows": dict(rows),
        "distinct_trade_keys": {p: len(k) for p, k in keys.items()},
        "trade_keys_in_both": len(keys[a] & keys[b]),
        "condition_trade_key_pairs_in_both": len(pairs[a] & pairs[b]),
        "distinct_trade_keys_union": len(keys[a] | keys[b]),
    }, indent=2))


if __name__ == "__main__":
    main([Path(p) for p in sys.argv[1:]])
