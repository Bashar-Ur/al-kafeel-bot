"""Append real university information to data/faqs.xlsx.

Workflow (run from the project root, with the project's Python):
  1. Fill data/new_info.xlsx (sheet "معلومات"): one row per fact.
  2. python scripts/add_faqs.py --dry-run     (shows what would change)
  3. python scripts/add_faqs.py               (backs up faqs.xlsx, then adds rows)
  4. python scripts/ingest.py                 (rebuild the search index)

Each row of the info sheet has: category, questions (one per line, or separated
by "|"), answer, and an optional source note (documentation only).
Rows whose category starts with "مثال" are examples and are skipped.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
FAQ_SHEET = "FAQ"
INFO_SHEET = "معلومات"
DEFAULT_STATUS = "معتمد من الجامعة"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def norm(text: object) -> str:
    """Light normalization used only for matching headers and comparing questions."""
    s = str(text or "").strip()
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ئ", "ي"),
                 ("ؤ", "و"), ("ة", "ه")):
        s = s.replace(a, b)
    s = re.sub(r"[ً-ٟـ]", "", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def clean(text: object) -> str:
    return re.sub(r"[ \t]+", " ", str(text or "")).strip()


def find_col(headers: list, wanted: str) -> int | None:
    """1-based column index whose normalized header starts with the wanted name."""
    w = norm(wanted)
    for i, h in enumerate(headers, start=1):
        if norm(h).startswith(w):
            return i
    return None


def read_info(path: Path) -> tuple[list[dict], list[str]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    if INFO_SHEET not in wb.sheetnames:
        raise SystemExit(f"Sheet '{INFO_SHEET}' not found in {path}. Found: {wb.sheetnames}")
    ws = wb[INFO_SHEET]
    headers = [c.value for c in ws[1]]
    c_cat = find_col(headers, "الفئة")
    c_q = find_col(headers, "الأسئلة")
    c_a = find_col(headers, "الإجابة")
    if not (c_cat and c_q and c_a):
        raise SystemExit("Info sheet must have columns: الفئة | الأسئلة | الإجابة")
    rows, notes = [], []
    for r in range(2, ws.max_row + 1):
        cat = clean(ws.cell(r, c_cat).value)
        raw_q = str(ws.cell(r, c_q).value or "")
        ans = clean(ws.cell(r, c_a).value)
        if not (cat or raw_q.strip() or ans):
            continue
        if cat.startswith("مثال"):
            notes.append(f"row {r}: example row skipped")
            continue
        questions, seen = [], set()
        for q in re.split(r"[\n|]+", raw_q):
            q = clean(q)
            if q and norm(q) not in seen:
                seen.add(norm(q))
                questions.append(q)
        if not cat or not questions or not ans:
            notes.append(f"row {r}: SKIPPED (needs category, at least one question and an answer)")
            continue
        if len(ans) < 15:
            notes.append(f"row {r}: warning, the answer is very short")
        rows.append({"row": r, "category": cat, "questions": questions, "answer": ans})
    return rows, notes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", default=str(ROOT / "data" / "new_info.xlsx"))
    ap.add_argument("--faqs", default=str(ROOT / "data" / "faqs.xlsx"))
    ap.add_argument("--status", default=DEFAULT_STATUS, help="value for the content-status column")
    ap.add_argument("--drop-draft", action="store_true",
                    help="also delete old draft rows (status contains 'مسودة') in the categories being added")
    ap.add_argument("--dry-run", action="store_true", help="show the plan, change nothing")
    args = ap.parse_args()

    info_path, faq_path = Path(args.info), Path(args.faqs)
    for p in (info_path, faq_path):
        if not p.exists():
            raise SystemExit(f"File not found: {p}")

    new_rows, notes = read_info(info_path)
    wb = openpyxl.load_workbook(faq_path)
    if FAQ_SHEET not in wb.sheetnames:
        raise SystemExit(f"Sheet '{FAQ_SHEET}' not found in {faq_path}. Found: {wb.sheetnames}")
    ws = wb[FAQ_SHEET]
    headers = [c.value for c in ws[1]]
    c_id = find_col(headers, "ID")
    c_cat = find_col(headers, "الفئة")
    c_q = find_col(headers, "السؤال")
    c_a = find_col(headers, "الإجابة")
    c_st = find_col(headers, "حالة المحتوى")
    if not (c_id and c_cat and c_q and c_a):
        raise SystemExit(f"FAQ sheet columns not recognised: {headers}")

    last_row, max_num = 1, 0
    existing_q: dict[str, int] = {}
    existing_pairs: set[tuple[str, str]] = set()
    draft_rows_by_cat: dict[str, list[int]] = {}
    for r in range(2, ws.max_row + 1):
        rid = ws.cell(r, c_id).value
        if rid in (None, ""):
            continue
        last_row = r
        m = re.search(r"(\d+)\s*$", str(rid))
        if m:
            max_num = max(max_num, int(m.group(1)))
        existing_q.setdefault(norm(ws.cell(r, c_q).value), r)
        existing_pairs.add((norm(ws.cell(r, c_q).value), norm(ws.cell(r, c_a).value)))
        status = str(ws.cell(r, c_st).value or "") if c_st else ""
        if "مسودة" in status:
            draft_rows_by_cat.setdefault(norm(ws.cell(r, c_cat).value), []).append(r)

    cats_added = {norm(x["category"]) for x in new_rows}
    to_delete: list[int] = []
    if args.drop_draft:
        for cat in cats_added:
            to_delete += draft_rows_by_cat.get(cat, [])

    for x in new_rows:
        keep = []
        for q in x["questions"]:
            if (norm(q), norm(x["answer"])) in existing_pairs:
                notes.append(f"already present, skipped: {q}")
            else:
                keep.append(q)
        x["questions"] = keep
    new_rows = [x for x in new_rows if x["questions"]]

    total_new = sum(len(x["questions"]) for x in new_rows)
    print(f"Info file:  {info_path}")
    print(f"FAQ file:   {faq_path}  (last data row: {last_row}, highest ID number: {max_num})")
    for n in notes:
        print("  note:", n)
    for x in new_rows:
        print(f"  + [{x['category']}] {len(x['questions'])} question(s), answer {len(x['answer'])} chars (row {x['row']})")
        for q in x["questions"]:
            if norm(q) in existing_q:
                print(f"      warning: question already exists in FAQ row {existing_q[norm(q)]}: {q}")
    print(f"Rows to add: {total_new} | draft rows to delete: {len(to_delete)}")

    if args.dry_run:
        print("Dry run only. Nothing was changed.")
        return
    if total_new == 0:
        raise SystemExit("Nothing to add.")

    backup_dir = faq_path.parent / "backups"
    backup_dir.mkdir(exist_ok=True)
    backup = backup_dir / f"faqs_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    shutil.copy2(faq_path, backup)
    print("Backup saved:", backup)

    for r in sorted(set(to_delete), reverse=True):
        ws.delete_rows(r)
    last_row -= len(set(to_delete))

    n = max_num
    r = last_row
    for x in new_rows:
        for q in x["questions"]:
            n += 1
            r += 1
            ws.cell(r, c_id, f"FAQ-{n:04d}")
            ws.cell(r, c_cat, x["category"])
            ws.cell(r, c_q, q)
            ws.cell(r, c_a, x["answer"])
            if c_st:
                ws.cell(r, c_st, args.status)
    wb.save(faq_path)
    print(f"Done. Added {total_new} rows (IDs up to FAQ-{n:04d}).")
    print("Next step: python scripts/ingest.py   (rebuilds the search index)")


if __name__ == "__main__":
    main()
