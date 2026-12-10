import os
import sqlite3
import tempfile
import unittest

import rules
import screening

WATCHLIST = {"0xsanctioned000000000000000000000000000000"}


def ctx(**overrides):
    base = {"band_count": 1, "distinct_recipients": 1, "watchlist": WATCHLIST, "sender_age_minutes": 600, "window_minutes": 60}
    base.update(overrides)
    return base


def tx(**overrides):
    base = {"tx_id": "tx-001", "from": "0xalice", "to": "0xbob", "usd_value": 500, "sender_age_minutes": 600}
    base.update(overrides)
    return base


class RuleTest(unittest.TestCase):
    def test_large_transfer_fires_at_threshold(self):
        self.assertIsNotNone(rules.large_transfer(tx(usd_value=10_000), ctx()))

    def test_large_transfer_silent_below_threshold(self):
        self.assertIsNone(rules.large_transfer(tx(usd_value=9_999), ctx()))

    def test_structuring_needs_three_in_band(self):
        self.assertIsNone(rules.structuring(tx(usd_value=9_500), ctx(band_count=2)))
        self.assertIsNotNone(rules.structuring(tx(usd_value=9_500), ctx(band_count=3)))

    def test_structuring_ignores_transfers_outside_band(self):
        self.assertIsNone(rules.structuring(tx(usd_value=9_000 - 1), ctx(band_count=9)))
        self.assertIsNone(rules.structuring(tx(usd_value=10_000), ctx(band_count=9)))

    def test_fan_out_threshold(self):
        self.assertIsNone(rules.fan_out(tx(), ctx(distinct_recipients=4)))
        self.assertIsNotNone(rules.fan_out(tx(), ctx(distinct_recipients=5)))

    def test_sanctioned_matches_either_side_case_insensitively(self):
        self.assertIsNotNone(rules.sanctioned_counterparty(tx(to="0xSANCTIONED000000000000000000000000000000"), ctx()))
        self.assertIsNotNone(rules.sanctioned_counterparty(tx(**{"from": "0xSanctioned000000000000000000000000000000"}), ctx()))

    def test_fresh_wallet_window(self):
        self.assertIsNotNone(rules.fresh_wallet(tx(), ctx(sender_age_minutes=10)))
        self.assertIsNone(rules.fresh_wallet(tx(), ctx(sender_age_minutes=11)))
        self.assertIsNone(rules.fresh_wallet(tx(), ctx(sender_age_minutes=None)))

    def test_screen_returns_several_alerts_in_rule_order(self):
        alerts = rules.screen(tx(usd_value=12_000), ctx(distinct_recipients=6, sender_age_minutes=2))
        self.assertEqual([a["rule"] for a in alerts], ["large_transfer", "fan_out", "fresh_wallet"])
        self.assertEqual(alerts[0]["severity"], "medium")


class ContextTest(unittest.TestCase):
    def test_band_count_and_recipients_accumulate_per_sender(self):
        rows = [
            tx(tx_id="a", usd_value=9_100),
            tx(tx_id="b", usd_value=9_200),
            tx(tx_id="c", to="0xother", usd_value=9_300),
            tx(tx_id="d", **{"from": "0xzed"}, usd_value=50),
        ]
        contexts = screening.build_context(rows, WATCHLIST)
        self.assertEqual(contexts[0]["band_count"], 1)
        self.assertEqual(contexts[1]["band_count"], 2)
        self.assertEqual(contexts[2]["distinct_recipients"], 2)
        self.assertEqual(contexts[3]["band_count"], 0)

    def test_store_writes_alerts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "alerts.db")
            screening.store(path, [{"tx_id": "t", "rule": "large_transfer", "severity": "medium", "reason": "r"}])
            db = sqlite3.connect(path)
            rows = db.execute("SELECT tx_id, rule FROM alerts").fetchall()
            db.close()
        self.assertEqual(rows, [("t", "large_transfer")])

    def test_end_to_end_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "alerts.db")
            self.assertEqual(screening.main(["screening.py", "transactions.jsonl", db_path]), 0)
            db = sqlite3.connect(db_path)
            rows = db.execute("SELECT tx_id, rule FROM alerts ORDER BY tx_id").fetchall()
            db.close()
        self.assertEqual(rows, [
            ("tx-001", "large_transfer"),
            ("tx-004", "structuring"),
            ("tx-005", "sanctioned_counterparty"),
            ("tx-006", "fresh_wallet"),
        ])

    def test_wrong_arguments_exit_two(self):
        self.assertEqual(screening.main(["screening.py"]), 2)


if __name__ == "__main__":
    unittest.main()
