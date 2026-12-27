#!/usr/bin/env python3
"""Extract email, status and batch from text scraped from a group member list.

Each input file holds one record per member. A record is a run of lines ending
with a line consisting of "More options". Within a record:
  * text before the email address is ignored;
  * the first email address found is the member's address;
  * a line consisting of "Invited" or "Declined" sets the status;
  * with neither line, the status is "Accepted".

Inputs are given as FILE,BATCH pairs (split at the first comma), e.g.
    scrape_proton_groups.py members1.txt,"Batch 1" members2.txt,"Batch 2" -o out.csv
Output columns: email, status, batch.
"""
import argparse
import csv
import re
import sys

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
END_LINE = "More options"
STATUS_LINES = {"Invited": "Invited", "Declined": "Declined"}


def parse_file(path, batch):
    """Yield (email, status, batch) for each record in the file."""
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    email = None
    status = "Accepted"
    start = 1  # line number where the current record began
    pending = False  # any non-blank line seen since the last record end
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not pending and line:
            start, pending = lineno, True
        if line == END_LINE:
            if email is None:
                print(f"warning: {path}:{start}-{lineno}: record has no email "
                      "address; skipped", file=sys.stderr)
            else:
                yield email, status, batch
            email, status, pending = None, "Accepted", False
            continue
        if line in STATUS_LINES:
            new = STATUS_LINES[line]
            if status != "Accepted" and status != new:
                print(f"warning: {path}:{lineno}: conflicting status for "
                      f"{email or 'record'} ({status} then {new}); using {new}",
                      file=sys.stderr)
            status = new
            continue
        if email is None:
            m = EMAIL_RE.search(raw)
            if m:
                email = m.group(0)
    if pending:
        print(f"warning: {path}:{start}: trailing text after the last "
              f"'{END_LINE}' line ignored", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("inputs", nargs="+", metavar="FILE,BATCH",
                   help="input text file and its batch name, separated by a comma")
    p.add_argument("-o", "--output", default="-",
                   help="output file (default: stdout)")
    p.add_argument("-f", "--format", choices=["csv", "tab"], default="csv",
                   help="output delimiter: comma or tab (default: csv)")
    args = p.parse_args()

    pairs = []
    for item in args.inputs:
        path, sep, batch = item.partition(",")
        if not sep or not path or not batch:
            p.error(f"expected FILE,BATCH but got {item!r}")
        pairs.append((path, batch))

    out = sys.stdout if args.output == "-" else open(args.output, "w", newline="",
                                                     encoding="utf-8")
    try:
        w = csv.writer(out, delimiter="\t" if args.format == "tab" else ",",
                       lineterminator="\n")
        w.writerow(["email", "status", "batch"])
        count = 0
        for path, batch in pairs:
            try:
                for row in parse_file(path, batch):
                    w.writerow(row)
                    count += 1
            except OSError as e:
                sys.exit(f"error: {e}")
    finally:
        if out is not sys.stdout:
            out.close()
    print(f"{count} rows from {len(pairs)} file(s)", file=sys.stderr)


if __name__ == "__main__":
    main()
