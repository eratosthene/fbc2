"""Where a request's time goes (#314): the pieces, the Server-Timing header,
the log line and the footer's script."""

import itertools
import logging
from pathlib import Path

import pytest
from auth import signed_in_client

from fbc.core import timing

ROOT = Path(__file__).resolve().parent.parent / "fbc"


@pytest.fixture
def client(app, monkeypatch):
    monkeypatch.setitem(app.config, "SHOW_TIMING", False)
    monkeypatch.setitem(app.config, "DEV_MODE", False)
    return signed_in_client(app)


def test_the_header_lists_pieces_the_total_and_the_workers_facts():
    value = timing.header(
        [("shared_inventory", 310.04), ("task counts", 12.0)],
        [("units", "5000")],
        400.0,
        True,
        12.5,
    )

    assert value.startswith("shared_inventory;dur=310.0, task_counts;dur=12.0, ")
    assert "total;dur=400.0" in value and "first;dur=1" in value
    assert "worker_age;dur=12500" in value and 'units;desc="5000"' in value


def test_the_log_line_puts_the_slowest_piece_first():
    text = timing.line(
        "/", [("a", 5.0), ("b", 90.0)], [("units", "7")], 120.0, False, 3
    )

    assert "total=120ms" in text and "first_request=False" in text
    assert text.index("b=90ms") < text.index("a=5ms") and text.endswith("units=7")


def test_a_piece_outside_a_request_just_runs(app):
    with timing.piece("anything"):
        done = True

    assert done


def test_the_home_page_logs_its_pieces_even_when_timing_is_off(client, caplog):
    with caplog.at_level(logging.INFO, logger="fbc.timing"):
        response = client.get("/")

    assert response.status_code == 200
    assert "Server-Timing" not in response.headers
    text = " ".join(r.getMessage() for r in caplog.records)
    assert "timing GET / " in text and "task_counts=" in text
    assert "card_" in text and "layout=" in text
    assert 'id="fbc-timing"' not in response.get_data(as_text=True)


def test_with_timing_on_the_header_and_footer_are_there(client, app):
    app.config["SHOW_TIMING"] = True

    response = client.get("/")
    html = response.get_data(as_text=True)

    header = response.headers["Server-Timing"]
    for name in ("total;dur=", "first;dur=", "worker_age;dur=", "task_counts;dur="):
        assert name in header
    assert 'units;desc="0"' in header and 'sales_receipts;desc="0"' in header
    assert 'id="fbc-timing"' in html and "js/timing.js" in html


def test_dev_mode_turns_it_on_too(client, app):
    app.config["DEV_MODE"] = True

    assert "Server-Timing" in client.get("/").headers


def test_the_first_request_of_a_worker_says_so(client, app, monkeypatch):
    app.config["SHOW_TIMING"] = True
    monkeypatch.setattr(timing, "_requests", itertools.count(1))

    first = client.get("/").headers["Server-Timing"]
    second = client.get("/").headers["Server-Timing"]

    assert "first;dur=1" in first and "first;dur=0" in second


def test_static_files_get_no_timing(client, app):
    app.config["SHOW_TIMING"] = True

    assert "Server-Timing" not in client.get("/static/js/busy.js").headers


def test_the_footer_script_reads_the_browsers_timings():
    js = (ROOT / "static/js/timing.js").read_text()

    for name in ("serverTiming", "workerStart", "responseStart", "fbc-timing"):
        assert name in js


# The database, the template and the eBay call (more pieces of a slow page).


def test_the_header_and_log_line_carry_the_database_time():
    database = (42, 310.0, [(120.0, "SELECT 1"), (90.0, "SELECT 2")])

    value = timing.header([], [], 400.0, False, 1.0, database)
    text = timing.line("/units", [], [], 400.0, False, 1.0, database)

    assert "db;dur=310.0" in value and 'db_queries;desc="42"' in value
    assert "queries=42 db=310ms" in text
    assert 'slow_query="120ms SELECT 1"' in text


def test_a_page_reports_how_many_queries_it_made_and_its_render_time(client, app):
    app.config["SHOW_TIMING"] = True

    header = client.get("/unitmodelview/list/").headers["Server-Timing"]

    assert "render;dur=" in header
    count = int(header.split('db_queries;desc="')[1].split('"')[0])
    assert count > 0 and "db;dur=" in header


def test_a_slow_page_is_logged_even_without_pieces_of_its_own(
    client, caplog, monkeypatch
):
    monkeypatch.setattr(timing, "SLOW_MS", -1)

    with caplog.at_level(logging.INFO, logger="fbc.timing"):
        client.get("/unitmodelview/list/")

    text = " ".join(r.getMessage() for r in caplog.records)
    assert "timing GET /unitmodelview/list/" in text and "queries=" in text


def test_an_ordinary_page_is_not_logged(client, caplog):
    with caplog.at_level(logging.INFO, logger="fbc.timing"):
        client.get("/unitmodelview/list/")

    assert not [r for r in caplog.records if r.name == "fbc.timing"]


def test_the_eBay_earnings_call_is_timed(app, monkeypatch):
    from flask import g

    from fbc.ebay import finances

    monkeypatch.setattr(finances, "_shipment_earnings", lambda ids: {"net": 1})
    with app.test_request_context("/"):
        assert finances.shipment_earnings(["1"]) == {"net": 1}
        assert [name for name, _ in g.timing_pieces] == ["ebay_finances"]
