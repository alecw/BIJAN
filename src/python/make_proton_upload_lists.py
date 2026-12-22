#!/usr/bin/env python3
"""Split the Email column of a CSV into range-bucketed text files.

Output files are named <date>_<range>.<sequence>.txt, where <range> is one of
0-D, E-L, M-S, T-Z (by the first character of the address; digits go in 0-D).
"""
import argparse
import csv
import sys
from datetime import date
from pathlib import Path

RANGES = [("0-D", "0123456789ABCD"), ("E-L", "EFGHIJKL"),
          ("M-S", "MNOPQRS"), ("T-Z", "TUVWXYZ")]
BUCKET = {ch: name for name, chars in RANGES for ch in chars}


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
    skipped = 0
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
            name = BUCKET.get(addr[0].upper())
            if name is None:
                print(f"warning: skipping {addr!r} (starts with neither a "
                      "digit nor A-Z)", file=sys.stderr)
                skipped += 1
                continue
            buckets[name].append(addr)

    written = 0
    for name, addrs in buckets.items():
        for seq, i in enumerate(range(0, len(addrs), args.per_file)):
            path = out_dir / f"{args.date}_{name}.{seq}.txt"
            path.write_text("\n".join(addrs[i:i + args.per_file]) + "\n",
                            encoding="utf-8")
            written += 1
    total = sum(map(len, buckets.values()))
    print(f"{total} addresses -> {written} files in {out_dir}"
          + (f" ({skipped} skipped)" if skipped else ""))


if __name__ == "__main__":
    main()
