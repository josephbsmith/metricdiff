# MetricDiff

MetricDiff preserves and compares the **methodology contract** of public statistics. It reports
changes to definitions, denominators, units, classifications, seasonal adjustment, and revision
policy; it deliberately ignores released values.

Snapshots are plain JSON, so an analyst can review and commit them before importing them.

```sh
python3 metricdiff.py validate snapshot.json
python3 metricdiff.py import snapshot.json --db metricdiff.sqlite
python3 metricdiff.py history BLS --db metricdiff.sqlite
python3 metricdiff.py diff BLS 2026-01-01 2026-07-01 --db metricdiff.sqlite --out changes.md
```

Each snapshot has `agency`, `as_of`, and `series`. Every series needs `id`, `name`, `definition`,
`denominator`, `units`, `classification`, `seasonal_adjustment`, `revision_policy`, and `source_url`.
The diff is intentionally exact and field-by-field: it identifies text requiring human review but
does not pretend to decide whether two methodologies are economically equivalent.

Run `python3 test_metricdiff.py` for the focused ten-series check.
