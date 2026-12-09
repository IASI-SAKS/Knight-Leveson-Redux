#!/usr/bin/env python3

import argparse
import csv
import sys
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(
        description="Compute average coverage gain statistics per (source, target) pair across multiple CSV files."
    )
    parser.add_argument("directory", help="Directory to search for input CSV files")
    parser.add_argument("-p", "--prefix", required=True, help="File name prefix filter")
    parser.add_argument(
        "-o", "--output",
        default=".",
        help="Output directory for the result CSV (default: current directory)"
    )
    parser.add_argument(
        "-n", "--normalized",
        action="store_true",
        default=False,
        help="Normalize output values using 100*x/(100-y)"
    )
    return parser.parse_args()


def collect_files(directory: Path, prefix: str) -> list[Path]:
    """Recursively collect CSV files matching the given prefix."""
    files = sorted(directory.rglob(f"{prefix}*.csv"))
    if not files:
        print(f"No CSV files found with prefix '{prefix}' in '{directory}'.", file=sys.stderr)
        sys.exit(1)
    return files


def parse_percentage(value: str) -> float | None:
    """Parse a percentage string (e.g. '12.34%' or '12.34') into a float.
    Returns None if the value is N/A or cannot be parsed."""
    value = value.strip()
    if value.upper() == "N/A" or value == "":
        return None
    try:
        return float(value.rstrip("%"))
    except ValueError:
        return None


def parse_parenthesized_percentage(value: str) -> float | None:
    """Extract and parse the percentage value between parentheses.
    E.g. 'something (12.34%)' -> 12.34. Returns None if not found or N/A."""
    import re
    value = value.strip()
    if value.upper() == "N/A" or value == "":
        return None
    match = re.search(r'\(([^)]+)\)', value)
    if not match:
        return None
    return parse_percentage(match.group(1))


def read_csv(filepath: Path) -> list[dict]:
    """Read a CSV file and return its rows as a list of dicts."""
    rows = []
    try:
        with open(filepath, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # skip header
            for row in reader:
                if len(row) >= 9:
                    rows.append({
                        "source":                 row[0].strip(),
                        "target":                 row[1].strip(),
                        "col_c":                  row[2].strip(),
                        "coverage_gain_lines":    row[4].strip(),
                        "col_f":                  row[5].strip(),
                        "coverage_gain_branches": row[7].strip(),
                        "total_ids":              row[8].strip(),
                    })
    except Exception as e:
        print(f"Warning: unable to read '{filepath}': {e}", file=sys.stderr)
    return rows


def compute_averages(files: list[Path]) -> list[dict]:
    """Compute average coverage gains per (source, target) pair.
    If any value for a pair is N/A, the average for that metric is N/A."""

    # { (source, target): {"lines": [values|None], "branches": [values|None]} }
    accumulator: dict[tuple[str, str], dict] = {}

    for filepath in files:
        rows = read_csv(filepath)
        for row in rows:
            key = (row["source"], row["target"])
            if key not in accumulator:
                accumulator[key] = {"lines": [], "branches": [], "total_ids": [], "col_c": [], "col_f": []}
            accumulator[key]["lines"].append(parse_percentage(row["coverage_gain_lines"]))
            accumulator[key]["branches"].append(parse_percentage(row["coverage_gain_branches"]))
            accumulator[key]["total_ids"].append(parse_percentage(row["total_ids"]))
            accumulator[key]["col_c"].append(parse_parenthesized_percentage(row["col_c"]))
            accumulator[key]["col_f"].append(parse_parenthesized_percentage(row["col_f"]))

    results = []
    for (source, target), values in sorted(accumulator.items()):
        # If any value is None (N/A), the average is N/A
        if any(v is None for v in values["lines"]):
            avg_lines = "N/A"
        else:
            avg_lines = round(sum(values["lines"]) / len(values["lines"]), 2)

        if any(v is None for v in values["branches"]):
            avg_branches = "N/A"
        else:
            avg_branches = round(sum(values["branches"]) / len(values["branches"]), 2)

        warning = "Same implementation" if source.lower() == target.lower() else ""

        if any(v is None for v in values["col_c"]):
            avg_col_c = "N/A"
        else:
            avg_col_c = round(sum(values["col_c"]) / len(values["col_c"]), 2)

        if any(v is None for v in values["col_f"]):
            avg_col_f = "N/A"
        else:
            avg_col_f = round(sum(values["col_f"]) / len(values["col_f"]), 2)

        results.append({
            "AVG line coverage independent":   avg_col_c,
            "AVG branch coverage independent": avg_col_f,
            "Source Implementation":          source,
            "Target Implementation":          target,
            "Warnings":                       warning,
            "Avg Coverage Gain Lines (%)":    avg_lines,
            "Avg Coverage Gain Branches (%)": avg_branches,
        })

    return results


def normalize(x, y) -> float | str:
    """Apply normalization formula: 100 * x / (100 - y).
    Returns N/A if any input is N/A or if (100 - y) == 0."""
    if x == "N/A" or y == "N/A":
        return "N/A"
    try:
        denominator = 100 - float(y)
        if denominator == 0:
            return "N/A"
        return round(100 * float(x) / denominator, 2)
    except (ValueError, TypeError):
        return "N/A"


def write_output(results: list[dict], output_path_line: Path, output_path_branch: Path, normalized: bool = False):
    """Write two output CSV files: one for lines and one for branches."""

    line_col_e   = "Avg Coverage Normalized Gain Lines (%)"   if normalized else "Avg Coverage Gain Lines (%)"
    branch_col_e = "Avg Coverage Normalized Gain Branches (%)" if normalized else "Avg Coverage Gain Branches (%)"

    # For the line file: col A = AVG line coverage independent
    fieldnames_line = [
        "AVG line coverage independent",
        "Source Implementation",
        "Target Implementation",
        "Warnings",
        line_col_e,
    ]

    # For the branch file: col A = AVG branch coverage independent
    fieldnames_branch = [
        "AVG branch coverage independent",
        "Source Implementation",
        "Target Implementation",
        "Warnings",
        branch_col_e,
    ]

    def apply_normalization(rows, x_key, y_key, out_key):
        normalized_rows = []
        for row in rows:
            row = dict(row)
            row[out_key] = normalize(row[x_key], row[y_key])
            normalized_rows.append(row)
        return normalized_rows

    rows_line   = apply_normalization(results, "Avg Coverage Gain Lines (%)",    "AVG line coverage independent",   line_col_e)   if normalized else results
    rows_branch = apply_normalization(results, "Avg Coverage Gain Branches (%)", "AVG branch coverage independent", branch_col_e) if normalized else results

    with open(output_path_line, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames_line, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows_line)

    with open(output_path_branch, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames_branch, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows_branch)


def main():
    args = parse_args()

    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"Error: '{directory}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    outdir = Path(args.output)
    if not outdir.is_dir():
        print(f"Error: output directory '{outdir}' does not exist.", file=sys.stderr)
        sys.exit(1)

    print(f"Searching for files with prefix '{args.prefix}' in '{directory}' ...")
    files = collect_files(directory, args.prefix)
    print(f"Found {len(files)} file(s).")

    results = compute_averages(files)
    print(f"Found {len(results)} unique (Source, Target) pair(s).")

    suffix = "normalized_" if args.normalized else ""
    output_path_line   = outdir / f"statistics_cov_{suffix}{args.prefix}_line.csv"
    output_path_branch = outdir / f"statistics_cov_{suffix}{args.prefix}_branch.csv"
    write_output(results, output_path_line, output_path_branch, normalized=args.normalized)
    print(f"Line output saved to:   {output_path_line.resolve()}")
    print(f"Branch output saved to: {output_path_branch.resolve()}")


if __name__ == "__main__":
    main()
