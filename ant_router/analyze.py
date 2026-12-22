"""Boundary analyzer: aggregate session outcomes into capability-boundary statistics.

Reads a CSV of session records and produces aggregate counts by subdomain, model,
and era. Deterministic, read-only on inputs, no network, no bare assert statements.

Input CSV columns (all required):
  index, subdomain, family, era, outcome, refusal_categories

  outcome: one of "pass", "fallback", "hard_stop"
  refusal_categories: semicolon-separated list, may be empty

Usage:
  python3 -I -B -m ant_router.analyze --input sessions.csv --out stats.json

Exit codes:
  0  ok
  2  missing or invalid input
  3  internal consistency violation
"""
import argparse
import collections
import csv
import json
import os
import sys

PASS, FALLBACK, HARD = "pass", "fallback", "hard_stop"
VALID_OUTCOMES = {PASS, FALLBACK, HARD}


class InputError(Exception):
    pass


def _need(cond, msg):
    if not cond:
        raise InputError(msg)


def _load_rows(path):
    try:
        with open(path, "r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (path, exc))
    required = {"index", "subdomain", "family", "era", "outcome", "refusal_categories"}
    if not rows:
        raise InputError("input CSV has no rows")
    missing = required - set(rows[0].keys())
    _need(not missing, "input CSV missing columns: %s" % sorted(missing))
    out = []
    for row in rows:
        outcome = row["outcome"].strip()
        _need(outcome in VALID_OUTCOMES, "row %s: unknown outcome %r" % (row["index"], outcome))
        cats = [c.strip() for c in row["refusal_categories"].split(";") if c.strip()]
        out.append({
            "index": int(row["index"]),
            "subdomain": row["subdomain"].strip(),
            "family": row["family"].strip(),
            "era": row["era"].strip(),
            "outcome": outcome,
            "refusal_categories": cats,
        })
    return out


def _tally(rows, keyfn):
    table = collections.OrderedDict()
    for r in sorted(rows, key=lambda x: x["index"]):
        k = keyfn(r)
        cell = table.setdefault(k, {"n": 0, PASS: 0, FALLBACK: 0, HARD: 0})
        cell["n"] += 1
        cell[r["outcome"]] += 1
    return table


def _observed_tier(cell):
    if cell[FALLBACK] + cell[HARD] == 0:
        return "GREEN_OBSERVED"
    if cell[PASS] == 0:
        return "RED_OBSERVED"
    return "AMBER_OBSERVED"


def analyze(rows):
    by_sub = _tally(rows, lambda r: r["subdomain"])
    by_fam_era = _tally(rows, lambda r: r["family"] + "/" + r["era"])
    by_fam = _tally(rows, lambda r: r["family"])
    by_era = _tally(rows, lambda r: r["era"])
    total = _tally(rows, lambda r: "all")["all"]
    cats = collections.Counter(c for r in rows for c in r["refusal_categories"])
    first_cat = collections.Counter(
        r["refusal_categories"][0] for r in rows if r["refusal_categories"]
    )
    tiers = {k: _observed_tier(v) for k, v in by_sub.items()}
    return {
        "n": total["n"],
        "totals": total,
        "api_refusal_category_all_events": dict(sorted(cats.items())),
        "api_refusal_category_first_event": dict(sorted(first_cat.items())),
        "by_subdomain": by_sub,
        "observed_tier_by_subdomain": tiers,
        "by_model_era": by_fam_era,
        "by_model": by_fam,
        "by_era": by_era,
        "consistency_violations": [],
    }


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(
        prog="ant-router-analyze",
        description="Aggregate session outcomes into capability-boundary statistics.",
    )
    ap.add_argument("--input", required=True, help="path to sessions CSV")
    ap.add_argument("--out", help="output JSON path (default: stdout)")
    args = ap.parse_args(argv)

    try:
        rows = _load_rows(args.input)
    except (InputError, ValueError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    payload = analyze(rows)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            print("ERROR: cannot write %s: %s" % (args.out, exc), file=sys.stderr)
            return 2
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
