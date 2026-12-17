#!/usr/bin/env python3
import csv
from pathlib import Path


INPUTS = (
    ("statistics_cov_coverage_pairwise_summary_branch.csv", ""),
    ("statistics_cov_coverage_pairwise_summary_line.csv", ""),
    ("statistics_cov_normalized_coverage_pairwise_summary_branch.csv", ""),
    ("statistics_cov_normalized_coverage_pairwise_summary_line.csv", ""),
    ("statistics_tcts_branch_avg.csv", " Branches"),
    ("statistics_tcts_line_avg.csv", " Lines"),
)


def main():
    folder = Path(__file__).resolve().parent
    for experiment in sorted(folder.glob("Experiment-*")):
        if not experiment.is_dir():
            continue

        tables = []
        for filename, _ in INPUTS:
            with (experiment / filename).open(newline="", encoding="utf-8-sig") as file:
                tables.append(list(csv.reader(file)))

        header = tables[0][0][1:4] + [
            table[0][-1] + suffix
            for table, (_, suffix) in zip(tables, INPUTS)
        ]
        output_path = folder / f"Statistics All - {experiment.name}.csv"
        with output_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(
                rows[0][1:4] + [row[-1] for row in rows]
                for rows in zip(*(table[1:] for table in tables))
            )
        print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
