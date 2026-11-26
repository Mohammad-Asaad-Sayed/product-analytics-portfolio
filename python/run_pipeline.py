"""Run the complete product analytics pipeline.

Usage:
    python python/run_pipeline.py
"""
from __future__ import annotations

import argparse

import build_lakehouse
import validate

STEPS = {"lakehouse": build_lakehouse.main, "validate": validate.main}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", choices=STEPS)
    args = parser.parse_args(argv)
    for name in args.only or STEPS:
        print(f"\n=== {name} ===")
        STEPS[name]()


if __name__ == "__main__":
    main()
