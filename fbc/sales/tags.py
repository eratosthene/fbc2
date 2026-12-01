"""
Price tags: Avery 5161 labels (1" x 4", 20 to a sheet) for the laser printer.

A tag has the Artist and Title (from the Unit's Discogs Release, as the owner's
own Unit names are for their own use), the Pressing, the Disc and Cover grades,
the Retail Price, the Release's first Genre if there is room, and a QR code.
The QR code is a link to the Unit (the `/u/<id>` route, fbc/views/tags.py).

The PDF is drawn in Noto Sans (fonts/, SIL Open Font License), which covers
Latin, Greek and Cyrillic; a character it hasn't got, such as Japanese, prints
as "?". The QR code is drawn as squares, so it stays sharp at any print
resolution.

The layout is the constants below and `_draw_label`; another label size would
be a change to those.
"""

import dataclasses
import re
import functools
import pathlib

import segno
from fontTools.ttLib import TTFont
from fpdf import FPDF

from fbc.ebay import vocab


POINT = 72  # points to the inch

# Avery 5161 on US Letter: two columns by ten rows.
PAGE_WIDTH = 8.5 * POINT
PAGE_HEIGHT = 11 * POINT
LABEL_WIDTH = 4 * POINT
LABEL_HEIGHT = 1 * POINT
COLUMNS = 2
ROWS = 10
PER_SHEET = COLUMNS * ROWS
LEFT_MARGIN = 0.15625 * POINT
TOP_MARGIN = 0.5 * POINT
COLUMN_PITCH = 4.1875 * POINT
ROW_PITCH = 1 * POINT

PADDING = 5
QR_SIZE = 62  # the code with its quiet zone, so it can't touch the text
QR_QUIET = 2  # modules of quiet zone on each side

FONT = "Noto"
FONT_FILES = {
    "": pathlib.Path(__file__).parent / "fonts" / "NotoSans-Regular.ttf",
    "B": pathlib.Path(__file__).parent / "fonts" / "NotoSans-Bold.ttf",
}
MIN_SIZE = 5.5

# Discogs tells artists with the same name apart by "(2)" after the name.
DISAMBIGUATION = re.compile(r"\s*\(\d+\)$")


@dataclasses.dataclass
class Tag:
    artist: str
    title: str
    pressing: str
    genre: str
    grades: str
    price: str
    url: str


def _artist_names(unit):
    """The Release's artists as Discogs names them, else the Unit's own."""
    release = unit.discogs_release
    artists = release.artists if release is not None and release.artists else None
    artists = artists or unit.artists
    names = [DISAMBIGUATION.sub("", a.name) for a in artists]
    return " / ".join(names)


def grade_letters(grade):
    """
    Just the letters of a grade: "VG+" stays, "NM or M-" is "NM" (as in an
    eBay title), and a full name such as "Very Good Plus (VG+)" is its
    abbreviation.
    """
    grade = (grade or "").strip()
    named = re.search(r"\(([^)]*)\)\s*$", grade)
    if named:
        grade = named.group(1).strip()
    return vocab.TITLE_GRADES.get(grade, grade)


def grades_text(unit):
    """ "Disc VG+ / Cover VG"; a grade the Unit doesn't have is left out."""
    parts = []
    if unit.record_grade:
        parts.append("Disc " + grade_letters(unit.record_grade))
    if unit.sleeve_grade:
        parts.append("Cover " + grade_letters(unit.sleeve_grade))
    return " / ".join(parts)


def price_text(unit):
    return "" if unit.retail_price is None else "$%.2f" % unit.retail_price


def tag_for(unit, url):
    """The text of `unit`'s tag, with `url` for its QR code."""
    release = unit.discogs_release
    genre = ""
    if release is not None and release.genres:
        genre = min(release.genres, key=lambda g: g.id).name
    return Tag(
        artist=_artist_names(unit),
        title=release.title if release is not None else unit.name,
        pressing=unit.pressing or "",
        genre=genre,
        grades=grades_text(unit),
        price=price_text(unit),
        url=url,
    )


@functools.cache
def _glyphs():
    """The characters the regular font has a glyph for."""
    with TTFont(FONT_FILES[""]) as font:
        return frozenset(font.getBestCmap())


def printable(text):
    """`text` with each character the font hasn't got swapped for "?"."""
    glyphs = _glyphs()
    return "".join(c if ord(c) in glyphs else "?" for c in text or "")


def new_pdf(**kwargs):
    """An fpdf2 document in points with the tag fonts loaded."""
    pdf = FPDF(unit="pt", **kwargs)
    for style, path in FONT_FILES.items():
        pdf.add_font(FONT, style, str(path))
    return pdf


def _fit(pdf, text, width, size, bold=False, minimum=MIN_SIZE):
    """
    Set the font to the largest size, from `size` down to `minimum`, that
    puts `text` in `width`, and return the text, cut short with "..." if it
    still doesn't fit.
    """
    text = printable(text)
    style = "B" if bold else ""
    while True:
        pdf.set_font(FONT, style, size)
        if pdf.get_string_width(text) <= width or size <= minimum:
            break
        size = max(minimum, size - 0.5)
    if pdf.get_string_width(text) <= width:
        return text
    while text and pdf.get_string_width(text + "...") > width:
        text = text[:-1]
    return text.rstrip() + "..."


def _text(pdf, x, top, text, width, size, bold=False, minimum=MIN_SIZE):
    """Draw `text` fitted to `width` with its top at `top`; return its width."""
    text = _fit(pdf, text, width, size, bold, minimum)
    pdf.text(x, top + pdf.font_size_pt * 0.8, text)
    return pdf.get_string_width(text)


def _draw_qr(pdf, x, y, url):
    code = segno.make(url, error="m", micro=False)
    modules = code.symbol_size(border=0)[0]
    cell = QR_SIZE / (modules + 2 * QR_QUIET)
    pdf.set_fill_color(0, 0, 0)
    for row, line in enumerate(code.matrix):
        for column, dark in enumerate(line):
            if dark:
                pdf.rect(
                    x + (column + QR_QUIET) * cell,
                    y + (row + QR_QUIET) * cell,
                    cell,
                    cell,
                    style="F",
                )


def _draw_label(pdf, x, y, tag):
    pdf.set_text_color(0, 0, 0)
    qr_left = x + LABEL_WIDTH - QR_SIZE
    _draw_qr(pdf, qr_left, y + (LABEL_HEIGHT - QR_SIZE) / 2, tag.url)
    left = x + PADDING + 1
    width = qr_left - left - PADDING
    _text(pdf, left, y + 5, tag.artist, width, 10.5, bold=True)
    _text(pdf, left, y + 18, tag.title, width, 9.5, minimum=7)
    # The Genre only goes on if the Pressing leaves room for it.
    line = tag.pressing
    if tag.genre:
        both = (line + "  |  " if line else "") + tag.genre
        pdf.set_font(FONT, "", 7.5)
        if pdf.get_string_width(printable(both)) <= width:
            line = both
    _text(pdf, left, y + 31, line, width, 7.5)
    price_width = 0
    if tag.price:
        price_width = _text(pdf, left, y + 45, tag.price, width, 17, bold=True)
        price_width += PADDING * 2
    _text(pdf, left + price_width, y + 52, tag.grades, width - price_width, 8)


def label_origin(position):
    """The top-left corner, in points, of the label at `position` (1 to 20)."""
    index = (position - 1) % PER_SHEET
    row, column = divmod(index, COLUMNS)
    return (
        LEFT_MARGIN + column * COLUMN_PITCH,
        TOP_MARGIN + row * ROW_PITCH,
    )


def clamp_start(start):
    """`start` as a position on the first sheet, 1 to 20; 1 if it isn't one."""
    try:
        start = int(start)
    except (TypeError, ValueError):
        return 1
    return start if 1 <= start <= PER_SHEET else 1


def sheets_pdf(tags, start=1):
    """
    The PDF of `tags`, one label each, as bytes. The first label goes at
    position `start` (1 to 20, across then down) of the first sheet, for a
    sheet that's partly used; later sheets start at the top.
    """
    pdf = new_pdf(format=(PAGE_WIDTH, PAGE_HEIGHT))
    pdf.set_auto_page_break(False)
    pdf.set_margins(0, 0, 0)
    pdf.set_title("Price tags")
    position = clamp_start(start)
    pdf.add_page()
    for tag in tags:
        if position > PER_SHEET:
            pdf.add_page()
            position = 1
        _draw_label(pdf, *label_origin(position), tag)
        position += 1
    return bytes(pdf.output())
