"""Generate playlist.xlsx and playlist.docx sample files for testing."""
from pathlib import Path

SONGS = [
    ("晴天", "周杰伦"),
    ("七里香", "周杰伦"),
    ("后来", "刘若英"),
    ("光年之外", "邓紫棋"),
    ("夜空中最亮的星", "逃跑计划"),
    ("平凡之路", "朴树"),
    ("海阔天空", "Beyond"),
    ("小幸运", "田馥甄"),
]


def make_xlsx(path: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["歌名", "歌手"])
    for title, artist in SONGS:
        ws.append([title, artist])
    wb.save(path)


def make_docx(path: Path) -> None:
    from docx import Document

    doc = Document()
    doc.add_heading("我的歌单", level=1)
    for title, artist in SONGS:
        doc.add_paragraph(f"{title} - {artist}")
    doc.save(path)


if __name__ == "__main__":
    here = Path(__file__).parent
    make_xlsx(here / "playlist.xlsx")
    make_docx(here / "playlist.docx")
    print("已生成 samples/playlist.xlsx 和 samples/playlist.docx")
