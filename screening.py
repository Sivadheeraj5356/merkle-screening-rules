"""Screen a JSONL transaction file against the rule set and store the alerts.

Usage:
    python3 screening.py transactions.jsonl alerts.db
"""
import json
import sqlite3
import sys

import rules

WINDOW_MINUTES = 60


def load_transactions(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def build_context(transactions, watchlist):
    """Per-transaction context: how the sending wallet behaved up to that moment."""
    contexts = []
    band_counts = {}
    seen_recipients = {}
    for tx in transactions:
        sender = tx["from"].lower()
        in_band = 9_000 <= tx["usd_value"] < 10_000
        band_counts[sender] = band_counts.get(sender, 0) + (1 if in_band else 0)
        recipients = seen_recipients.setdefault(sender, set())
        recipients.add(tx["to"].lower())
        contexts.append({
            "band_count": band_counts[sender],
            "distinct_recipients": len(recipients),
            "watchlist": watchlist,
            "sender_age_minutes": tx.get("sender_age_minutes"),
            "window_minutes": WINDOW_MINUTES,
        })
    return contexts


def store(db_path, alerts):
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE IF NOT EXISTS alerts (tx_id TEXT, rule TEXT, severity TEXT, reason TEXT)")
    db.executemany(
        "INSERT INTO alerts (tx_id, rule, severity, reason) VALUES (:tx_id, :rule, :severity, :reason)",
        alerts,
    )
    db.commit()
    db.close()


def main(argv):
    if len(argv) != 3:
        print("usage: python3 screening.py <transactions.jsonl> <alerts.db>", file=sys.stderr)
        return 2
    transactions = load_transactions(argv[1])
    watchlist = {"0xsanctioned000000000000000000000000000000"}
    contexts = build_context(transactions, watchlist)
    alerts = []
    for tx, context in zip(transactions, contexts):
        alerts.extend(rules.screen(tx, context))
    store(argv[2], alerts)
    print(f"transactions: {len(transactions)}  alerts: {len(alerts)}")
    for alert in alerts:
        print(f"  {alert['severity']:6} {alert['rule']:22} {alert['tx_id']}  {alert['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
