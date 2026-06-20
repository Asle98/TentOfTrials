#!/usr/bin/env python3
"""Validation checks for tools/data_generator.py deterministic output."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "tools" / "data_generator.py"


def run_generator(output_dir: Path, seed: int, *extra_args: str) -> subprocess.CompletedProcess[str]:
    cmd = [
        sys.executable,
        str(GENERATOR),
        "--output-dir",
        str(output_dir),
        "--seed",
        str(seed),
        "--users",
        "5",
        "--orders",
        "7",
        "--trades",
        "9",
        "--ticks",
        "3",
        "--candles",
        "2",
        *extra_args,
    ]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)


def directory_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file_path in sorted(p for p in path.rglob("*") if p.is_file()):
        digest.update(str(file_path.relative_to(path)).encode("utf-8"))
        digest.update(file_path.read_bytes())
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def validate_deterministic_output() -> None:
    for seed in (1, 42, 8675309):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            left_path = Path(left)
            right_path = Path(right)
            first = run_generator(left_path, seed, "--format", "both")
            second = run_generator(right_path, seed, "--format", "both")
            require(first.returncode == 0, first.stderr)
            require(second.returncode == 0, second.stderr)
            require(directory_digest(left_path) == directory_digest(right_path),
                    f"outputs differ for seed {seed}")


def validate_format_both() -> None:
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        result = run_generator(out, 123, "--format", "both")
        require(result.returncode == 0, result.stderr)
        require((out / "users.json").exists(), "users.json missing")
        require((out / "users.csv").exists(), "users.csv missing")
        require((out / "orders.json").exists(), "orders.json missing")
        require((out / "orders.csv").exists(), "orders.csv missing")


def validate_format_flags() -> None:
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        result = run_generator(out, 123, "--json", "--csv")
        require(result.returncode == 0, result.stderr)
        require((out / "users.json").exists(), "--json --csv did not emit JSON")
        require((out / "users.csv").exists(), "--json --csv did not emit CSV")


def validate_negative_counts() -> None:
    with tempfile.TemporaryDirectory() as temp:
        result = subprocess.run(
            [
                sys.executable,
                str(GENERATOR),
                "--output-dir",
                temp,
                "--users",
                "-1",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        require(result.returncode != 0, "negative user count unexpectedly succeeded")
        require("non-negative integer" in result.stderr, result.stderr)


def validate_schema_basics() -> None:
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        result = run_generator(out, 42, "--format", "json")
        require(result.returncode == 0, result.stderr)
        users = json.loads((out / "users.json").read_text())
        orders = json.loads((out / "orders.json").read_text())
        require(users and {"id", "email", "name", "created_at"} <= set(users[0]), "bad user schema")
        require(orders and {"id", "user_id", "instrument", "quantity"} <= set(orders[0]), "bad order schema")


def main() -> int:
    validate_deterministic_output()
    validate_format_both()
    validate_format_flags()
    validate_negative_counts()
    validate_schema_basics()
    print("data_generator validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
