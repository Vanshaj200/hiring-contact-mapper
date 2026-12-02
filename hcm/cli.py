"""Command-line entry point: python -m hcm.cli <command>."""

from __future__ import annotations

import argparse
import json
import sys

from . import jd_fetch, llm, search, sheets, verify
from .parser import parse_jd


def _read_jd(args) -> tuple[str, str]:
    if getattr(args, "url", None):
        j = jd_fetch.fetch_job(args.url)
        return j["text"], args.title or j["title"]
    if args.file:
        with open(args.file, encoding="utf-8") as f:
            return f.read(), args.title or ""
    return sys.stdin.read(), args.title or ""


def cmd_parse(a) -> int:
    text, title = _read_jd(a)
    sig = parse_jd(text, title)
    out = sig.to_dict()
    if a.llm:
        out["llm"] = llm.refine(text, sig.predicted_manager_title, a.llm, a.model)
    print(json.dumps(out, indent=2))
    return 0


def cmd_search(a) -> int:
    text, title = _read_jd(a)
    sig = parse_jd(text, title)
    print(search.to_markdown(a.company, search.build_plan(a.company, sig, a.domain)))
    return 0


def cmd_verify(a) -> int:
    rows = verify.load_tracker(a.tracker)
    s, issues, dups = verify.analyse(rows)
    print(verify.report_markdown(s, issues, dups))
    if a.report_dir:
        md, csv_path = verify.write_reports(rows, a.report_dir)
        print(f"Wrote {md} and {csv_path}")
    return 1 if s.errors else 0


def cmd_sheets(a) -> int:
    fn = sheets.push if a.action == "push" else sheets.pull
    print(f"{a.action}: {fn(a.tracker, a.sheet_id, a.tab)} rows")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hcm", description="Hiring Contact Mapper")
    sub = p.add_subparsers(dest="cmd", required=True)

    def jd_args(sp):
        sp.add_argument("--file", help="JD text file (default: stdin)")
        sp.add_argument(
            "--url", help="Public Greenhouse or Lever job URL (documented JSON APIs only)"
        )
        sp.add_argument("--title", default="")

    sp = sub.add_parser("parse", help="Extract JD signals and predict hiring-manager title")
    jd_args(sp)
    sp.add_argument("--llm", choices=sorted(llm.PROVIDERS), help="Optional LLM refinement")
    sp.add_argument("--model")
    sp.set_defaults(fn=cmd_parse)

    sp = sub.add_parser("search", help="Generate X-ray queries + source checklist (no searching)")
    jd_args(sp)
    sp.add_argument("--company", required=True)
    sp.add_argument("--domain", default="", help="Company domain, e.g. example.com")
    sp.set_defaults(fn=cmd_search)

    sp = sub.add_parser("verify", help="Validate tracker, find duplicates, write reports")
    sp.add_argument("--tracker", default="data/tracker.csv")
    sp.add_argument("--report-dir", default="reports")
    sp.set_defaults(fn=cmd_verify)

    sp = sub.add_parser("sheets", help="Sync tracker with Google Sheets (optional)")
    sp.add_argument("action", choices=["push", "pull"])
    sp.add_argument("--tracker", default="data/tracker.csv")
    sp.add_argument("--sheet-id", required=True)
    sp.add_argument("--tab", default="tracker")
    sp.set_defaults(fn=cmd_sheets)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
