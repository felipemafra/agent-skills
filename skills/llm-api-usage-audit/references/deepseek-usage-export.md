# DeepSeek console export (platform.deepseek.com/usage)

## Getting it

Usage page → filter Time (Today / custom) → **Export**. The button silently
downloads `usage_data_<from>_<to>.zip` to the browser's default download dir.
The page does not change after the click — verify by listing `~/Downloads`.

Access requires the signed-in session; the automation Chromium gets
`The request could not be satisfied` (CloudFront) — use the user's Firefox via
`computer_use` (see `blocked-page-recovery`). The page exposes a workable
element tree (Export / time filter / API Key filter all have element indices),
so click by element index, not by coordinate.

## Contents

The zip holds one CSV per metric, both hourly and both UTF-8 **with BOM**:

`amount-<from>_<to>.csv`

| column | meaning |
|---|---|
| user_id | account UUID |
| start_time_iso / end_time_iso | hourly bucket, in the console's timezone offset (`-03:00` for GMT-3) |
| model / name | e.g. `deepseek-flash` |
| api_key_name | the label set in the console (e.g. `agent-personal`, `agent-work`) |
| api_key | masked (`sk-77c02***d7f7`) |
| type | `input_cache_hit_tokens`, `input_cache_miss_tokens`, `output_tokens`, `request_count` |
| price | US$ **per token** (`0.00000015` = 0.15/M) |
| amount | token count, or request count for `request_count` |

`cost-<from>_<to>.csv`: `user_id, start_time_iso, end_time_iso, model, name,
wallet_type, cost, currency` — cost per hour in USD, `wallet_type` = `Paid`.

## Aggregation snippet

```python
import csv, collections
P = {'input_cache_hit_tokens': 3e-9, 'input_cache_miss_tokens': 1.5e-7, 'output_tokens': 6e-7}
rows = list(csv.DictReader(open(path, encoding='utf-8-sig')))
agg = collections.defaultdict(int); by_key = collections.defaultdict(collections.Counter)
for r in rows:
    t, a = r['type'], int(float(r['amount']))
    agg[t] += a
    by_key[r['api_key_name']][t] += a
print(sum(agg[t] * p for t, p in P.items()))   # US$ do dia
```

Read `price` from each row instead of the hardcoded `P` when the file is at
hand — the constants above were the deepseek-flash list prices observed and
will drift.

## Reconciling with the dashboard

Dashboard "Tokens" (e.g. 106,975,784) and the CSV token sum can differ by a
small amount that looks like a round number in the request count; the cause is
hourly bucketing plus the displayed "data may be delayed up to 5 minutes".
Report the delta, don't hide it, and note the cost totals usually agree to the
cent (3.9437 CSV vs 3.94 dashboard).
