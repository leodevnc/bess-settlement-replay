"""Replay one synthetic ERCOT-style BESS settlement hour."""
import argparse
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path

HOUR = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:00Z", re.ASCII)
NUMBER = re.compile(r"-?\d{1,9}(?:\.\d{1,6})?", re.ASCII)
QUARTER = Decimal("0.25")
CENT = Decimal("0.01")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def record(value, fields, label):
    if not isinstance(value, dict) or value.keys() != set(fields.split()):
        raise ValueError(f"{label} must contain exactly: {fields}")
    return value


def utc_minute(value):
    if not isinstance(value, str) or not HOUR.fullmatch(value):
        raise ValueError("timestamps must be UTC: YYYY-MM-DDTHH:MM:00Z")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def decimal_field(row, key):
    value = row[key]
    if not isinstance(value, str) or not NUMBER.fullmatch(value):
        raise ValueError(f"{key} must be a decimal string (up to 9 integer and 6 fractional digits)")
    parsed = Decimal(value)
    if key.endswith("reserve_mw") and parsed < 0:
        raise ValueError(f"{key} must be nonnegative")
    return parsed


def replay(doc):
    doc = record(doc, "da rt", "input")
    da = record(doc["da"], "start_utc reserve_mw reserve_price_usd_per_mw_h", "da")
    start = utc_minute(da["start_utc"])
    if start.minute:
        raise ValueError("da.start_utc must be the start of a UTC hour")
    rt = doc["rt"]
    if not isinstance(rt, list) or len(rt) != 4:
        raise ValueError("rt must contain exactly four quarters")
    expected = {start + timedelta(minutes=i) for i in (0, 15, 30, 45)}
    seen = set()
    with localcontext() as ctx:
        ctx.prec = 40
        da_mw = decimal_field(da, "reserve_mw")
        da_credit = da_mw * decimal_field(da, "reserve_price_usd_per_mw_h")
        rt_reserve = rt_energy = Decimal(0)
        for entry in rt:
            row = record(entry, "start_utc reserve_mw reserve_price_usd_per_mw_h "
                         "energy_imbalance_mw energy_price_usd_per_mwh", "rt entry")
            ts = utc_minute(row["start_utc"])
            if ts not in expected:
                raise ValueError("rt quarter does not align with the DA hour")
            if ts in seen:
                raise ValueError("duplicate rt quarter")
            seen.add(ts)
            rt_reserve += ((decimal_field(row, "reserve_mw") - da_mw)
                           * decimal_field(row, "reserve_price_usd_per_mw_h") * QUARTER)
            rt_energy += (decimal_field(row, "energy_imbalance_mw")
                          * decimal_field(row, "energy_price_usd_per_mwh") * QUARTER)
        totals = {
            "da_reserve_credit": da_credit,
            "rt_reserve_true_up": rt_reserve,
            "rt_energy_imbalance": rt_energy,
        }
        rounded = {key: amount.quantize(CENT, rounding=ROUND_HALF_EVEN)
                   for key, amount in totals.items()}
        rounded["net"] = sum(rounded.values())
        return {"currency": "USD", **{key: f"{(value if value else abs(value)):.2f}"
                                      for key, value in rounded.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="synthetic JSON fixture")
    args = parser.parse_args()
    try:
        result = replay(json.loads(args.input.read_text(encoding="utf-8"),
                                   object_pairs_hook=unique_object))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
