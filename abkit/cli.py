"""Command line: python -m abkit <command>."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from abkit import design
from abkit.config import load_config
from abkit.i18n import Formatter, tr


def _analyze(args: argparse.Namespace) -> None:
    from abkit.analysis import analyse
    from abkit.datasets import read_table
    from abkit.decision import decide
    from abkit.report import ReportBuilder, write_report

    config = load_config(args.config)
    source = args.data or config.data
    if source is None:
        raise ValueError("no data: set 'data' in the config or pass --data")
    analysis = analyse(read_table(source), config, use_cuped=not args.no_cuped)
    decision = decide(analysis)
    builder = ReportBuilder(analysis, decision, args.lang)
    print(f"{config.title}\n{tr(args.lang, 'h_decision')}: {tr(args.lang, decision.verdict)}\n")
    print(builder.summary())
    for reason in builder.reasons():
        print(f"  - {reason}")
    formats = [x.strip() for x in args.formats.split(",") if x.strip()]
    for path in write_report(analysis, decision, args.out, args.lang, formats):
        print(f"written: {path}")


def _power(args: argparse.Namespace) -> None:
    f = Formatter("en")
    if args.sd is None:
        size = design.sample_size_proportions(args.baseline, args.mde, args.alpha, args.power, args.share)
    else:
        size = design.sample_size_means(args.sd, args.mde, args.alpha, args.power, args.share)
    parts = {"control": size.control, "treatment": size.treatment, "total": size.total}
    print("  ".join(f"{name}: {f.number(value)}" for name, value in parts.items()))
    if args.daily:
        print(f"duration: {design.duration_days(size.total, args.daily)} days")


def _data(args: argparse.Namespace) -> None:
    from abkit.datasets import prepare_all

    for path in prepare_all():
        print(f"written: {path}")


def _plan(args: argparse.Namespace) -> None:
    from abkit.preregistration import preregistration

    text = preregistration(load_config(args.config))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
        print(f"written: {args.out}")
    else:
        print(text)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="abkit", description="A/B testing toolkit")
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("analyze", help="run the full analysis and write the decision report")
    p.add_argument("config")
    p.add_argument("--data", help="CSV or Parquet file, instead of the one in the config")
    p.add_argument("--out", default="output")
    p.add_argument("--lang", choices=["en", "fr"], default="en")
    p.add_argument("--formats", default="md,pdf,docx")
    p.add_argument("--no-cuped", action="store_true")
    p.set_defaults(run=_analyze)

    p = commands.add_parser("power", help="sample size and duration")
    p.add_argument("--baseline", type=float, default=0.1, help="control rate (proportions)")
    p.add_argument("--sd", type=float, help="standard deviation: switches to a test on means")
    p.add_argument("--mde", type=float, required=True, help="absolute minimum detectable effect")
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--power", type=float, default=0.8)
    p.add_argument("--share", type=float, default=0.5, help="share of users in the treatment group")
    p.add_argument("--daily", type=float, help="users per day")
    p.set_defaults(run=_power)

    p = commands.add_parser("data", help="download and prepare the demo datasets")
    p.set_defaults(run=_data)

    p = commands.add_parser("plan", help="fill the pre-registration template from a config")
    p.add_argument("config")
    p.add_argument("--out")
    p.set_defaults(run=_plan)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        args.run(args)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
