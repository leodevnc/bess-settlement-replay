# BESS Settlement Replay

Replay three signed settlement components for one **synthetic** hour of battery energy storage system (BESS) activity in an ERCOT-style market. This is an offline teaching tool, not an ERCOT invoice calculator or a trading P&L model.

## Run it

Requires Python 3.10+ and no third-party dependencies. From the repository root:

```sh
python3 bess_replay.py examples/variable.json
python3 -m unittest -v
```

Expected output from the first command:

```json
{
  "currency": "USD",
  "da_reserve_credit": "120.00",
  "rt_reserve_true_up": "-165.00",
  "rt_energy_imbalance": "737.50",
  "net": "692.50"
}
```

The constant-price example (`examples/flat.json`) returns a $690.00 net: $120.00 day-ahead reserve, −$180.00 real-time reserve, and $750.00 real-time energy.

## How it works

| Component | Calculation |
| --- | --- |
| Day-ahead (DA) reserve | DA reserve MW × DA reserve price ($/MW-h) × 1 hour |
| Real-time (RT) reserve true-up | Sum of (RT reserve MW − DA reserve MW) × RT reserve price ($/MW-h) × 0.25 h for each quarter |
| RT energy imbalance | Sum of signed imbalance MW × RT energy price ($/MWh) × 0.25 h for each quarter |

The DA reserve credit is counted once. Quantity and price are multiplied at quarter-hour resolution before aggregation: in the variable fixture, multiplying the two hourly averages would give $756.25 for energy, not $737.50.

The JSON input holds one DA record and four unique RT start times at :00, :15, :30 and :45 within that UTC hour, in any order. Missing, duplicate, and misaligned quarters fail rather than being filled. Timestamps must end in `Z`. Decimal strings preserve exact arithmetic; reserve MW must be nonnegative, while prices and energy imbalance are signed. Each of the three component totals is rounded to cents using half-even rounding, then summed so the displayed lines reconcile. This rounding rule is a prototype choice.

## Source and limits

The three-component structure is inspired by [ERCOT Energy Storage Resources training, slide 42](https://www.ercot.com/files/docs/2026/06/30/2026_10-Energy-Storage-Resources.pdf#page=43). Prices are invented. Fixtures take imbalance as an input, model one reserve product, and omit award eligibility, telemetry, losses, fees, and other compensation. The synthetic RT reserve price does not reconstruct resource-weighted SCED pricing. The net is not a full settlement, Qualified Scheduling Entity (QSE) invoice, or trading result.
