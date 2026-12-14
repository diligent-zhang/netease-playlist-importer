"""Parse playlist documents into (title, artist) tuples.

Supported formats:
  - .xlsx : first column = title, second column = artist (header row auto-detected)
  - .docx : paragraphs or table rows; separator in paragraphs: " - ", " | ", " —— ", " by "
  - .md / .txt : one song per line, same separators as docx; list markers (-, *, 1.) stripped
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

Song = Tuple[str, str]

_SEPARATORS = [" —— ", " -- ", " - ", " – ", " — ", " | ", "\t", " by ", "——", "|"]
_HEADER_HINTS = {"歌", "song", "title", "name", "track", "曲"}


def parse_playlist_file(path: Path) -> List[Song]:
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        return _parse_xlsx(path)
    if suffix == ".docx":
        return _parse_docx(path)
    if suffix in {".md", ".markdown", ".txt"}:
        return _parse_text(path)
    raise ValueError(f"Unsupported file type: {suffix}")


def _parse_xlsx(path: Path) -> List[Song]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = [r for r in ws.iter_rows(values_only=True) if r and any(c is not None for c in r)]
    if not rows:
        return []

    first_cell = str(rows[0][0] or "").lower()
    start = 1 if any(h in first_cell for h in _HEADER_HINTS) else 0

    songs: List[Song] = []
    for row in rows[start:]:
        title = str(row[0]).strip() if row[0] else ""
        artist = str(row[1]).strip() if len(row) > 1 and row[1] else ""
        if title:
            songs.append((title, artist))
    return songs


def _parse_docx(path: Path) -> List[Song]:
    from docx import Document

    doc = Document(str(path))
    songs: List[Song] = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name if para.style is not None else "") or ""
        if style.startswith(("Heading", "Title", "标题")):
            continue
        song = _split_line(text)
        if song:
            songs.append(song)

    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not cells[0]:
                continue
            if cells[0].lower() in {"歌名", "title", "song", "曲名"}:
                continue
            title = cells[0]
            artist = cells[1] if len(cells) > 1 else ""
            songs.append((title, artist))

    return songs


def _parse_text(path: Path) -> List[Song]:
    songs: List[Song] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("|") and line.count("|") >= 2:
            song = _parse_table_row(line)
            if song:
                songs.append(song)
            continue
        line = re.sub(r"^[-*+]\s+", "", line)
        line = re.sub(r"^\d+[.、]\s*", "", line)
        if not line:
            continue
        song = _split_line(line)
        if song:
            songs.append(song)
    return songs


def _parse_table_row(line: str) -> Song | None:
    cells = [c.strip() for c in line.strip("|").split("|")]
    if not cells or all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) and any(cells):
        return None
    if any(k in cells for k in ("歌曲", "歌名", "歌手", "序号", "title", "song")):
        return None
    if cells[0].isdigit():
        title = cells[1] if len(cells) > 1 else ""
        artist = cells[2] if len(cells) > 2 else ""
    else:
        title = cells[0]
        artist = cells[1] if len(cells) > 1 else ""
    if not title:
        return None
    return (title, artist)


def _split_line(text: str) -> Song | None:
    text = text.strip()
    if not text:
        return None
    for sep in _SEPARATORS:
        if sep in text:
            title, artist = text.split(sep, 1)
            return (title.strip(), artist.strip())
    return (text, "")
