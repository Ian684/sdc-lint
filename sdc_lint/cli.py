"""Command-line interface for sdc-lint."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .checker import lint_sdc
from .render import VALID_FORMATS, render_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sdc-lint",
        description="Static SDC / XDC timing constraint checker and clock topology summarizer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_chk = sub.add_parser("check", help="Validate timing constraints in an .sdc or .xdc file")
    p_chk.add_argument("file", type=Path, help="Path to .sdc or .xdc file")
    p_chk.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="text")
    p_chk.add_argument("--strict", action="store_true", help="Exit 1 on ERROR findings")
    p_chk.add_argument("--fail-on-warn", action="store_true", help="With --strict, also fail on WARNING")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.file.exists() or args.file.is_dir():
        print(f"Error: Constraint file not found: {args.file}", file=sys.stderr)
        return 2
    try:
        source = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Error: Failed to read {args.file}: {exc}", file=sys.stderr)
        return 2

    report = lint_sdc(source)
    print(render_report(report, fmt=args.fmt, target=str(args.file)))

    if args.strict:
        has_err = any(f.severity == "ERROR" for f in report.findings)
        has_warn = any(f.severity == "WARNING" for f in report.findings)
        if has_err or (args.fail_on_warn and has_warn):
            return 1
    return 0
