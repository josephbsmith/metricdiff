#!/usr/bin/env python3
import argparse
import json
import sqlite3
from pathlib import Path

FIELDS = (
    "definition", "denominator", "units", "classification",
    "seasonal_adjustment", "revision_policy", "source_url",
)


def load_snapshot(path):
    data = json.loads(Path(path).read_text())
    errors = []
    for key in ("agency", "as_of", "series"):
        if not data.get(key):
            errors.append(f"missing {key}")
    seen = set()
    for i, series in enumerate(data.get("series", []), 1):
        for key in ("id", "name", *FIELDS):
            if key not in series or series[key] in (None, ""):
                errors.append(f"series {i}: missing {key}")
        if series.get("id") in seen:
            errors.append(f"series {i}: duplicate id {series.get('id')}")
        seen.add(series.get("id"))
    if errors:
        raise ValueError("\n".join(errors))
    return data


def connect(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS snapshots (
            agency TEXT NOT NULL, as_of TEXT NOT NULL,
            imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (agency, as_of)
        );
        CREATE TABLE IF NOT EXISTS methods (
            agency TEXT NOT NULL, as_of TEXT NOT NULL, series_id TEXT NOT NULL,
            name TEXT NOT NULL, definition TEXT NOT NULL, denominator TEXT NOT NULL,
            units TEXT NOT NULL, classification TEXT NOT NULL,
            seasonal_adjustment TEXT NOT NULL, revision_policy TEXT NOT NULL,
            source_url TEXT NOT NULL,
            PRIMARY KEY (agency, as_of, series_id),
            FOREIGN KEY (agency, as_of) REFERENCES snapshots(agency, as_of) ON DELETE CASCADE
        );
    """)
    return db


def import_snapshot(path, db_path):
    data = load_snapshot(path)
    with connect(db_path) as db:
        db.execute("INSERT OR REPLACE INTO snapshots(agency, as_of) VALUES (?, ?)",
                   (data["agency"], data["as_of"]))
        db.execute("DELETE FROM methods WHERE agency=? AND as_of=?",
                   (data["agency"], data["as_of"]))
        for s in data["series"]:
            db.execute("""INSERT INTO methods VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                       (data["agency"], data["as_of"], s["id"], s["name"],
                        *(s[field] for field in FIELDS)))
    return len(data["series"])


def get_snapshot(db, agency, as_of):
    columns = ("id", "name", *FIELDS)
    rows = db.execute("""SELECT series_id, name, definition, denominator, units,
        classification, seasonal_adjustment, revision_policy, source_url
        FROM methods WHERE agency=? AND as_of=? ORDER BY series_id""", (agency, as_of))
    return {row[0]: dict(zip(columns, row)) for row in rows}


def compare(old, new):
    changes = []
    for series_id in sorted(old.keys() | new.keys()):
        if series_id not in old:
            changes.append({"series_id": series_id, "kind": "added", "name": new[series_id]["name"]})
        elif series_id not in new:
            changes.append({"series_id": series_id, "kind": "removed", "name": old[series_id]["name"]})
        else:
            for field in ("name", *FIELDS):
                if old[series_id][field] != new[series_id][field]:
                    changes.append({"series_id": series_id, "kind": "changed", "field": field,
                                    "old": old[series_id][field], "new": new[series_id][field]})
    return changes


def markdown(agency, old_date, new_date, changes):
    out = [f"# MetricDiff: {agency}", "", f"**Compared:** {old_date} → {new_date}", "",
           f"**Methodology changes requiring review:** {len(changes)}", ""]
    if not changes:
        out.append("No recorded methodology fields changed.")
    for change in changes:
        if change["kind"] == "changed":
            out += [f"## {change['series_id']}: {change['field']}", "",
                    f"- Before: {change['old']}", f"- After: {change['new']}", ""]
        else:
            out += [f"- **{change['kind'].title()}:** {change['series_id']} — {change['name']}"]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Preserve and compare public-metric methodologies")
    sub = parser.add_subparsers(dest="command", required=True)
    val = sub.add_parser("validate"); val.add_argument("snapshot")
    imp = sub.add_parser("import"); imp.add_argument("snapshot"); imp.add_argument("--db", default="metricdiff.sqlite")
    hist = sub.add_parser("history"); hist.add_argument("agency"); hist.add_argument("--db", default="metricdiff.sqlite")
    diff = sub.add_parser("diff"); diff.add_argument("agency"); diff.add_argument("old_date"); diff.add_argument("new_date")
    diff.add_argument("--db", default="metricdiff.sqlite"); diff.add_argument("--out")
    args = parser.parse_args()
    if args.command == "validate":
        data = load_snapshot(args.snapshot); print(f"valid: {data['agency']} {data['as_of']} ({len(data['series'])} series)")
    elif args.command == "import":
        print(f"imported {import_snapshot(args.snapshot, args.db)} series")
    elif args.command == "history":
        with connect(args.db) as db:
            for row in db.execute("SELECT as_of FROM snapshots WHERE agency=? ORDER BY as_of", (args.agency,)):
                print(row[0])
    else:
        with connect(args.db) as db:
            old = get_snapshot(db, args.agency, args.old_date)
            new = get_snapshot(db, args.agency, args.new_date)
        if not old or not new:
            raise SystemExit("both requested snapshots must exist")
        changes = compare(old, new)
        report = markdown(args.agency, args.old_date, args.new_date, changes)
        if args.out: Path(args.out).write_text(report)
        else: print(report, end="")
        raise SystemExit(1 if changes else 0)


if __name__ == "__main__":
    main()
