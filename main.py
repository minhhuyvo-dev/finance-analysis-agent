"""CLI-Einstiegspunkt für den Finance Analysis Agent.

Beispiele:
    python main.py "Apple"
    python main.py MSFT --no-cache --save report.md
    python main.py --demo
"""

import argparse
import logging
import sys
from pathlib import Path

from agent import run_analysis
from errors import AgentError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="finance-analysis-agent",
        description="Erstellt einen Investment-Insight-Report für eine Aktie "
                    "(Lern-/Demo-Projekt, keine Anlageberatung).",
    )
    parser.add_argument("query", nargs="?", default=None,
                        help="Firmenname oder Ticker, z.B. 'Apple' oder 'AAPL'")
    parser.add_argument("--demo", action="store_true",
                        help="Demo-Modus: vorgefertigtes Beispiel ohne API-Aufrufe")
    parser.add_argument("--no-cache", action="store_true",
                        help="Cache ignorieren und Daten frisch abrufen")
    parser.add_argument("--save", metavar="DATEI",
                        help="Report zusätzlich als Markdown-Datei speichern")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Detaillierte Log-Ausgaben anzeigen")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if not args.demo and not args.query:
        build_parser().print_help()
        print("\nFehler: Bitte einen Firmennamen/Ticker angeben oder --demo nutzen.")
        return 2

    try:
        result = run_analysis(args.query or "demo",
                              use_cache=not args.no_cache,
                              demo_mode=args.demo)
    except AgentError as exc:
        print(f"\n❌ {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130

    if result.get("from_cache"):
        print("ℹ️  Ergebnis aus dem lokalen Cache (nutze --no-cache für frische Daten).\n")
    for warning in result.get("warnings", []):
        print(f"⚠️  {warning}")
    if result.get("warnings"):
        print()

    print(result["report_markdown"])

    if args.save:
        path = Path(args.save)
        path.write_text(result["report_markdown"], encoding="utf-8")
        print(f"\n💾 Report gespeichert: {path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
