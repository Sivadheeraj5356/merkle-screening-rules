# merkle-screening-rules

A small, readable rule engine that screens wallet transactions for risk and stores the alerts it raises. Written as a backend sample for a blockchain-analytics role: plain Python, SQLite, no dependencies.

## What it does

Five rules run over a JSONL transaction feed, each with a single clear job:

- `sanctioned_counterparty` - either side of the transfer is on the supplied watchlist (case-insensitive).
- `large_transfer` - one transfer at or above the $10,000 reporting threshold.
- `structuring` - three or more transfers from the same wallet in the band just under $10,000.
- `fan_out` - five or more distinct recipients funded by one wallet inside the window.
- `fresh_wallet` - the sending wallet was funded within 10 minutes of sending.

`screening.py` builds per-transaction context (how the sending wallet has behaved so far), runs every rule, writes the alerts to SQLite, and prints a summary:

```
python3 screening.py transactions.jsonl alerts.db
transactions: 6  alerts: 4
  medium large_transfer          tx-001  transfer of $12,500 is at or above $10,000
  high   structuring             tx-004  3 transfers from this wallet sit just under $10,000
  high   sanctioned_counterparty tx-005  one side of this transfer is on the watchlist
  medium fresh_wallet            tx-006  sender wallet was funded 4 minutes before sending
```

## What it does not do

No chain access: it reads a local JSONL file and nothing else. The watchlist is one hard-coded address, not a real sanctions feed. There is no risk score, no clustering, no entity resolution and no case management. `transactions.jsonl` is a hand-written fixture. The rules are thresholds with tests, not a model, and they would need calibration before anyone relied on them.

## Run the tests

```
python3 -m unittest -v      # 12 tests
```

Python 3.10+, standard library only.
