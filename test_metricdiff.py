#!/usr/bin/env python3
import json
import tempfile
from pathlib import Path
from metricdiff import compare, connect, get_snapshot, import_snapshot, load_snapshot


def snapshot(date, changed=False):
    series = []
    for i in range(10):
        series.append({
            "id": f"S{i+1:02}", "name": f"Synthetic measure {i+1}",
            "definition": "Count of eligible events" if not (changed and i == 3) else "Rate of eligible events",
            "denominator": "Not applicable" if not (changed and i == 3) else "Eligible population",
            "units": "count" if not (changed and i == 3) else "events per 1,000 people",
            "classification": "Demo classification 2026", "seasonal_adjustment": "Not seasonally adjusted",
            "revision_policy": "Revised once after 30 days", "source_url": "https://example.invalid/methodology"
        })
    return {"agency": "DEMO", "as_of": date, "series": series}


with tempfile.TemporaryDirectory() as td:
    root = Path(td); old_path = root / "old.json"; new_path = root / "new.json"; db_path = root / "metrics.sqlite"
    old_path.write_text(json.dumps(snapshot("2026-01-01")))
    new_path.write_text(json.dumps(snapshot("2026-07-01", True)))
    assert len(load_snapshot(old_path)["series"]) == 10
    assert import_snapshot(old_path, db_path) == 10
    assert import_snapshot(new_path, db_path) == 10
    with connect(db_path) as db:
        changes = compare(get_snapshot(db, "DEMO", "2026-01-01"), get_snapshot(db, "DEMO", "2026-07-01"))
    assert {(c.get("series_id"), c.get("field")) for c in changes} == {
        ("S04", "definition"), ("S04", "denominator"), ("S04", "units")
    }
print("MetricDiff check passed")
