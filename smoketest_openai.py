#!/usr/bin/env python3
"""Smoke test the OpenAI Python SDK using credentials from the environment.

Prerequisites:
  - Add your API key to .env:
      OPENAI_API_KEY=sk-...
  - Install dependencies:
      python -m pip install -r requirements.txt
"""

from __future__ import annotations

import argparse
import os
import sys


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smoke test an OpenAI API request with the Python SDK."
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OPENAI_SMOKETEST_MODEL", "gpt-5.2"),
        help="Model to use. Defaults to OPENAI_SMOKETEST_MODEL or gpt-5.2.",
    )
    parser.add_argument(
        "--prompt",
        default="Reply with only: OK",
        help="Prompt sent to the model.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout in seconds.",
    )
    return parser.parse_args()


def load_dotenv_file() -> None:
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        return

    load_dotenv()


def main() -> int:
    load_dotenv_file()
    args = parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print(
            "OPENAI_API_KEY is missing. Add it to .env or export it in your shell. "
            "If you already added it to .env, run: python -m pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1

    try:
        from openai import OpenAI, OpenAIError
    except ModuleNotFoundError:
        print(
            "The OpenAI SDK is not installed. Run: python -m pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1

    client = OpenAI(timeout=args.timeout)

    try:
        response = client.responses.create(
            model=args.model,
            input=args.prompt,
            max_output_tokens=32,
        )
    except OpenAIError as exc:
        print(f"OpenAI smoke test failed: {exc}", file=sys.stderr)
        return 1

    output_text = response.output_text.strip()
    if not output_text:
        print("OpenAI smoke test failed: response did not include text output.", file=sys.stderr)
        return 1

    print(f"OpenAI smoke test passed with model {args.model}.")
    print(f"Response id: {response.id}")
    print(f"Output: {output_text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
