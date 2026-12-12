"""Run repeatable synthetic failure simulations without touching infrastructure."""

import argparse
import json

from datapulse.modules.failure_testing.public import export_report, run_failure_evaluation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    report = run_failure_evaluation()
    if args.format == "markdown":
        print(export_report(report, "markdown"))
    else:
        print(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
