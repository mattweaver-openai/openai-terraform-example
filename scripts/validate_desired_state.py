#!/usr/bin/env python3
from __future__ import annotations

import argparse

from openai_admin_runner.config import load_cost_center_map, load_desired_state


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate OpenAI admin desired-state YAML")
    parser.add_argument("--config", required=True, help="Path to desired-state YAML")
    parser.add_argument("--cost-center-map", required=False, help="Optional path to cost-center map YAML")
    args = parser.parse_args()

    load_desired_state(args.config)
    if args.cost_center_map:
        load_cost_center_map(args.cost_center_map)
    print(f"OK: {args.config} is valid")
    if args.cost_center_map:
        print(f"OK: {args.cost_center_map} is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
