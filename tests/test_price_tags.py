"""Price tags: the text of a tag, the sheet's layout, the PDF and the pages."""

import re

import pytest
from auth import signed_in_client

import fbc
from fbc.models.discogs import Artist, DiscogsRelease, Genre
from fbc.models.inventory import Unit
from fbc.sales import tags


@pytest.fixture
def client(app):
    return signed_in_client(app)


def _add(*things):
    fbc.db.session.add_all(things)
    fbc.db.session.commit()


def _unit(**kwargs):
    release = DiscogsRelease(release_id=7, title="Blue Train")
    release.artists = [
        Artist(artist_id=1, name="John Coltrane", sort_name="Coltrane, John")
    ]
    release.genres = [Genre(id=5, name="Jazz"), Genre(id=2, name="Blues")]
    fields = dict(
        name="my own name",
        discogs_release=release,
        pressing="US 1957 Original",
        record_grade="VG+",
        sleeve_grade="VG",
        retail_price=24.5,
    )
    fields.update(kwargs)
    unit = Unit(**fields)
    _add(unit)
    return unit


def test_tag_takes_its_text_from_the_release(app):
    tag = tags.tag_for(_unit(), "http://x/u/1")

    assert tag.artist == "John Coltrane"  # the name, not the sort name
    assert tag.title == "Blue Train"
    assert tag.pressing == "US 1957 Original"
    assert tag.genre == "Blues"  # the first, by id
    assert tag.grades == "Disc VG+ / Cover VG"
    assert tag.price == "$24.50"
    assert tag.url == "http://x/u/1"


@pytest.mark.parametrize(
    "grade, letters",
    [
        ("VG+", "VG+"),
        ("NM or M-", "NM"),
        ("Near Mint (NM or M-)", "NM"),
        ("Very Good Plus (VG+)", "VG+"),
        ("M-", "M-"),
        ("", ""),
        (None, ""),
    ],
)
def test_grades_are_just_the_letters(grade, letters):
    assert tags.grade_letters(grade) == letters


def test_tag_without_a_release_uses_the_units_own_names(app):
    artist = Artist(artist_id=3, name="Nirvana (2)")
    unit = Unit(name="Nevermind", artists=[artist], record_grade="NM")
    _add(unit)

    tag = tags.tag_for(unit, "u")

    assert (tag.artist, tag.title, tag.genre) == ("Nirvana", "Nevermind", "")
    assert tag.grades == "Disc NM"
    assert tag.price == "" and tag.pressing == ""


def test_several_artists_are_joined(app):
    unit = _unit()
    unit.discogs_release.artists.append(Artist(artist_id=2, name="Kenny Drew"))

    assert tags.tag_for(unit, "u").artist == "John Coltrane / Kenny Drew"


@pytest.mark.parametrize(
    "text",
    ["Björk", "Łódź", "Борис Гребенщиков", "Μίκης Θεοδωράκης", "Lemonade — “Édition”"],
)
def test_the_font_prints_latin_greek_and_cyrillic(text):
    assert tags.printable(text) == text


def test_what_the_font_hasnt_got_prints_as_a_question_mark():
    assert tags.printable("Sigur 日本 Rós") == "Sigur ?? Rós"
    assert tags.printable(None) == ""


def test_fit_shrinks_then_cuts_short():
    pdf = tags.new_pdf()
    pdf.add_page()

    assert tags._fit(pdf, "Short", 200, 10) == "Short"
    assert pdf.font_size_pt == 10
    long = "A very long title " * 10
    cut = tags._fit(pdf, long, 100, 10)
    assert pdf.font_size_pt == tags.MIN_SIZE
    assert cut.endswith("...") and pdf.get_string_width(cut) <= 100


def test_labels_are_where_avery_5161_has_them():
    assert tags.label_origin(1) == (tags.LEFT_MARGIN, tags.TOP_MARGIN)
    x2, y2 = tags.label_origin(2)
    assert x2 == pytest.approx(0.15625 * 72 + 4.1875 * 72) and y2 == tags.TOP_MARGIN
    assert tags.label_origin(3) == (tags.LEFT_MARGIN, tags.TOP_MARGIN + 72)
    # The last label's right edge keeps the same margin as the first's left.
    x20, y20 = tags.label_origin(20)
    assert tags.PAGE_WIDTH - (x20 + tags.LABEL_WIDTH) == pytest.approx(tags.LEFT_MARGIN)
    assert y20 + tags.LABEL_HEIGHT <= tags.PAGE_HEIGHT


@pytest.mark.parametrize(
    "start, expected",
    [(1, 1), ("7", 7), (20, 20), (0, 1), (21, 1), ("x", 1), (None, 1)],
)
def test_start_is_a_position_on_the_sheet(start, expected):
    assert tags.clamp_start(start) == expected


def _pages(pdf):
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


def test_pdf_has_a_page_per_twenty_labels(app):
    tag = tags.tag_for(_unit(), "http://x/u/1")

    one = tags.sheets_pdf([tag] * 20)
    two = tags.sheets_pdf([tag] * 21)
    pushed = tags.sheets_pdf([tag] * 2, start=20)

    assert one.startswith(b"%PDF") and _pages(one) == 1
    assert _pages(two) == 2
    # Starting on the last label leaves room for one, so the second spills over.
    assert _pages(pushed) == 2


def test_pdf_embeds_the_font_and_draws_greek_and_cyrillic(app):
    tag = tags.Tag("Μίκης Θεοδωράκης", "Радио Африка", "GR 1964", "Folk", "", "$1", "u")

    pdf = tags.sheets_pdf([tag])

    assert b"NotoSans" in pdf and b"Helvetica" not in pdf


def test_pdf_with_long_and_odd_text_still_draws(app):
    tag = tags.Tag(
        "日本 " * 40, "T" * 300, "P" * 200, "G" * 100, "x" * 80, "$1.00", "u"
    )

    assert tags.sheets_pdf([tag]).startswith(b"%PDF")


def test_signed_out_tag_pages_go_to_login(app):
    for path in ("/u/1", "/unittags/", "/unittags/pdf?ids=1"):
        response = app.test_client().get(path)
        assert response.status_code == 302 and "/login/" in response.headers["Location"]


def test_qr_link_opens_the_unit(client):
    unit = _unit()

    response = client.get("/u/%d" % unit.id)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/unitmodelview/show/%d" % unit.id)
    assert client.get("/u/9999").status_code == 404


def test_page_counts_the_units_and_leaves_out_missing_ones(client):
    unit = _unit()

    html = client.get("/unittags/?ids=%d,999" % unit.id).get_data(as_text=True)

    assert "1 tag," in html and "1 sheet" in html
    assert "didn't match a Unit" in html
    assert 'name="start"' in html and "Make PDF" in html


def test_page_with_no_units_says_so(client):
    html = client.get("/unittags/").get_data(as_text=True)

    assert "No Units chosen" in html and "Make PDF" not in html


def test_pdf_route_makes_a_pdf_with_the_qr_link(client, monkeypatch):
    unit = _unit()
    seen = []
    real = tags.sheets_pdf
    monkeypatch.setattr(
        tags, "sheets_pdf", lambda t, start: seen.append((t, start)) or real(t, start)
    )

    response = client.get("/unittags/pdf?ids=%d&start=4" % unit.id)

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    ((made, start),) = seen
    assert start == "4" and made[0].url == "http://localhost/u/%d" % unit.id
    assert client.get("/unittags/pdf?ids=999").status_code == 404


def test_public_url_is_what_the_qr_link_is_built_from(client, app, monkeypatch):
    unit = _unit()
    app.config["PUBLIC_URL"] = "https://fbc.example.com/"
    seen = []
    monkeypatch.setattr(tags, "sheets_pdf", lambda t, start: seen.append(t) or b"%PDF")

    client.get("/unittags/pdf?ids=%d" % unit.id)

    assert seen[0][0].url == "https://fbc.example.com/u/%d" % unit.id


def test_units_list_action_opens_the_page_with_the_chosen_ids(client):
    first = _unit()
    second = Unit(name="b")
    _add(second)

    response = client.post(
        "/unitmodelview/action_post",
        data={"action": "print_tags", "rowid": [first.id, second.id]},
    )

    assert response.status_code == 302
    location = response.headers["Location"].replace("%2C", ",")
    assert "/unittags/?ids=%d,%d" % (first.id, second.id) in location


def test_unit_page_has_a_print_tag_button(client):
    unit = _unit()

    html = client.get("/unitmodelview/show/%d" % unit.id).get_data(as_text=True)

    assert "/unittags/?ids=%d" % unit.id in html and "Print Tag" in html
