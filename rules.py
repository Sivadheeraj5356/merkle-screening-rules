"""Rule-based risk screening for wallet transactions.

Each rule takes one transaction plus the small amount of context it needs and
returns an alert dict, or None when the rule does not fire. Rules are deliberately
simple and readable: the point is a clear, testable screening pass, not a model.
"""

LARGE_TRANSFER_USD = 10_000
STRUCTURING_BAND = (9_000, 10_000)
FAN_OUT_COUNT = 5


def large_transfer(tx, context):
    """A single transfer at or above the reporting threshold."""
    if tx["usd_value"] >= LARGE_TRANSFER_USD:
        return _alert(tx, "large_transfer", f"transfer of ${tx['usd_value']:,} is at or above ${LARGE_TRANSFER_USD:,}")
    return None


def structuring(tx, context):
    """Several transfers in the band just under the threshold from the same wallet."""
    low, high = STRUCTURING_BAND
    if not low <= tx["usd_value"] < high:
        return None
    band_count = context["band_count"]
    if band_count >= 3:
        return _alert(tx, "structuring", f"{band_count} transfers from this wallet sit just under ${high:,}")
    return None


def fan_out(tx, context):
    """Many distinct recipients funded by one wallet inside a short window."""
    if context["distinct_recipients"] >= FAN_OUT_COUNT:
        return _alert(tx, "fan_out", f"{context['distinct_recipients']} distinct recipients funded within {context['window_minutes']} minutes")
    return None


def sanctioned_counterparty(tx, context):
    """A transfer that touches an address on the supplied watchlist."""
    if tx["to"].lower() in context["watchlist"] or tx["from"].lower() in context["watchlist"]:
        return _alert(tx, "sanctioned_counterparty", "one side of this transfer is on the watchlist")
    return None


def fresh_wallet(tx, context):
    """A transfer out of a wallet funded only minutes earlier."""
    age = context["sender_age_minutes"]
    if age is not None and age <= 10:
        return _alert(tx, "fresh_wallet", f"sender wallet was funded {age} minutes before sending")
    return None


RULES = (sanctioned_counterparty, large_transfer, structuring, fan_out, fresh_wallet)


def _alert(tx, rule, reason):
    return {
        "tx_id": tx["tx_id"],
        "rule": rule,
        "severity": "high" if rule in ("sanctioned_counterparty", "structuring") else "medium",
        "reason": reason,
    }


def screen(tx, context):
    """Run every rule and return the alerts that fired, in rule order."""
    return [a for a in (rule(tx, context) for rule in RULES) if a]
