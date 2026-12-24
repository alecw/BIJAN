#!/usr/bin/env python3
"""Split the Email column of a CSV into range-bucketed text files.

Output files are named <date>_<range>.<sequence>.txt, where <range> is one of
0-D, E-L, M-S, T-Z (by the first character of the address; digits go in 0-D).
Addresses are sorted (case-insensitively) before being split, so the files are
sorted. Invalid addresses are reported on stderr and written to <date>_bad.txt
instead of the regular files.
"""
import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

RANGES = [("0-D", "0123456789ABCD"), ("E-L", "EFGHIJKL"),
          ("M-S", "MNOPQRS"), ("T-Z", "TUVWXYZ")]
BUCKET = {ch: name for name, chars in RANGES for ch in chars}

_LOCAL = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*\Z")
_LABEL = re.compile(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z")
_TLD = re.compile(r"[A-Za-z]{2,63}\Z")


def invalid_reason(addr):
    """Return why addr is not a usable email address, or None if it is fine."""
    if len(addr) > 254:
        return "too long"
    if addr.count("@") != 1:
        return "must contain exactly one '@'"
    local, domain = addr.split("@")
    if not local or len(local) > 64 or not _LOCAL.match(local):
        return "invalid local part"
    labels = domain.split(".")
    if len(labels) < 2 or not all(_LABEL.match(l) for l in labels):
        return "invalid domain"
    if not _TLD.match(labels[-1]):
        return "invalid top-level domain"
    if addr[0].upper() not in BUCKET:
        return "starts with neither a digit nor a letter A-Z"
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv_file", help="input CSV with a column labelled Email")
    p.add_argument("-o", "--output-dir", default=".",
                   help="directory for output files (default: current directory)")
    p.add_argument("-d", "--date", default=date.today().isoformat(),
                   help="date used in file names (default: today, YYYY-MM-DD)")
    p.add_argument("-n", "--per-file", type=int, default=50,
                   help="max addresses per file (default: 50)")
    args = p.parse_args()
    if args.per_file < 1:
        p.error("--per-file must be at least 1")

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    buckets = {name: [] for name, _ in RANGES}
    bad = []
    with open(args.csv_file, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        col = next((h for h in (reader.fieldnames or [])
                    if h.strip().lower() == "email"), None)
        if col is None:
            sys.exit(f"error: no 'Email' column found in {args.csv_file} "
                     f"(columns: {reader.fieldnames})")
        for row in reader:
            addr = (row.get(col) or "").strip()
            if not addr:
                continue
            reason = invalid_reason(addr)
            if reason:
                print(f"invalid: {addr!r} ({reason})", file=sys.stderr)
                bad.append(addr)
                continue
            buckets[BUCKET[addr[0].upper()]].append(addr)

    sortkey = lambda a: (a.lower(), a)
    for addrs in buckets.values():
        addrs.sort(key=sortkey)
    bad.sort(key=sortkey)

    written = 0
    for name, addrs in buckets.items():
        for seq, i in enumerate(range(0, len(addrs), args.per_file)):
            path = out_dir / f"{args.date}_{name}.{seq}.txt"
            path.write_text("\n".join(addrs[i:i + args.per_file]) + "\n",
                            encoding="utf-8")
            written += 1
    if bad:
        (out_dir / f"{args.date}_bad.txt").write_text("\n".join(bad) + "\n",
                                                     encoding="utf-8")
    total = sum(map(len, buckets.values()))
    print(f"{total} addresses -> {written} files in {out_dir}"
          + (f"; {len(bad)} invalid -> {args.date}_bad.txt" if bad else ""))

if __name__ == "__main__":
    main()
