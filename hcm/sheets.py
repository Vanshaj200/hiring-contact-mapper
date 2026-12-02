"""Optional Google Sheets sync. Requires `pip install gspread` and a service-account JSON
path in GOOGLE_APPLICATION_CREDENTIALS (never commit it). The sheet must be shared with the
service account's address."""

from __future__ import annotations

import os

from .verify import COLUMNS, load_tracker, save_tracker


def _worksheet(sheet_id: str, tab: str):
    import gspread  # lazy import: optional dependency

    gc = gspread.service_account(filename=os.environ["GOOGLE_APPLICATION_CREDENTIALS"])
    return gc.open_by_key(sheet_id).worksheet(tab)


def push(csv_path: str, sheet_id: str, tab: str = "tracker", ws=None) -> int:
    rows = load_tracker(csv_path)
    ws = ws or _worksheet(sheet_id, tab)
    ws.clear()
    ws.update([COLUMNS] + [[r.get(c, "") for c in COLUMNS] for r in rows])
    return len(rows)


def pull(csv_path: str, sheet_id: str, tab: str = "tracker", ws=None) -> int:
    ws = ws or _worksheet(sheet_id, tab)
    rows = ws.get_all_records()
    save_tracker(csv_path, [{k: str(v) for k, v in r.items()} for r in rows])
    return len(rows)
