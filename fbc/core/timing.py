"""
Where a request's time goes (#314), for finding out why the home page is slow.

Code wraps a piece of work in `with timing.piece("name"):`. After the request
the pieces and the total go in a log line, for every request that has pieces
(the home page's). When `SHOW_TIMING` is on in config.py, or in Dev Mode, they
also go in a `Server-Timing` header, which static/js/timing.js reads to put a
line in the page's footer: where a cold open of the app spends its time, split
into the server, the service worker and the network. The timers cost next to
nothing, so they always run.

Server-Timing is also how the browser's network panel shows a response's
timings, so the split is there for a computer too.
"""

import itertools
import logging
import os
import re
import time
from contextlib import contextmanager

from flask import (
    before_render_template,
    current_app,
    g,
    has_request_context,
    request,
    template_rendered,
)
from sqlalchemy import event
from sqlalchemy.engine import Engine

logger = logging.getLogger("fbc.timing")

# When this worker started, and a count of its requests, so a slow first one
# (a cold worker or database connection) shows as such.
STARTED = time.time()
_requests = itertools.count(1)


# A request slower than this is logged even with no pieces of its own.
SLOW_MS = 1000


def enabled():
    """Whether to send timings to the browser, not only to the log."""
    config = current_app.config
    return bool(config.get("SHOW_TIMING") or config.get("DEV_MODE"))


@contextmanager
def piece(name):
    """Time the block under `name`, on the request it runs in (if any)."""
    started = time.perf_counter()
    try:
        yield
    finally:
        if has_request_context():
            g.setdefault("timing_pieces", []).append(
                (name, (time.perf_counter() - started) * 1000)
            )


def note(name, value):
    """A figure to show beside the timings, such as how many Units there are."""
    if has_request_context():
        g.setdefault("timing_notes", []).append((name, str(value)))


def init_database_timing():
    """
    Count and time every statement sent to the database during a request, on
    every engine. A page's time that is neither the database nor the template
    is the framework's own work, so these show which a slow page is.
    """

    @event.listens_for(Engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, executemany):
        if has_request_context():
            conn.info.setdefault("fbc_query_started", []).append(time.perf_counter())

    @event.listens_for(Engine, "after_cursor_execute")
    def after(conn, cursor, statement, parameters, context, executemany):
        started = conn.info.get("fbc_query_started")
        if started and has_request_context():
            ms = (time.perf_counter() - started.pop()) * 1000
            g.setdefault("timing_queries", []).append(
                (ms, " ".join(statement.split())[:120])
            )


def database_summary():
    """(count, total ms, [(ms, statement) slowest three]) for this request."""
    queries = g.get("timing_queries", [])
    slowest = sorted(queries, key=lambda q: -q[0])[:3]
    return len(queries), sum(ms for ms, _ in queries), slowest


def _token(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def header(pieces, notes, total, first, age, database=None):
    """The Server-Timing header's value: each piece, then the worker's facts."""
    parts = [f"{_token(name)};dur={ms:.1f}" for name, ms in pieces]
    parts.append(f"total;dur={total:.1f}")
    if database:
        count, ms, _ = database
        parts.append(f"db;dur={ms:.1f}")
        parts.append(f'db_queries;desc="{count}"')
    parts.append(f"first;dur={1 if first else 0}")
    parts.append(f"worker_age;dur={age * 1000:.0f}")
    parts.extend(f'{_token(name)};desc="{value}"' for name, value in notes)
    return ", ".join(parts)


def line(path, pieces, notes, total, first, age, database=None):
    """The log line, with the slowest piece first."""
    worst = sorted(pieces, key=lambda p: -p[1])
    text = (
        f"timing GET {path} total={total:.0f}ms"
        f" first_request={first} worker_age={age:.0f}s pid={os.getpid()} "
        + " ".join(f"{name}={ms:.0f}ms" for name, ms in worst)
        + "".join(f" {name}={value}" for name, value in notes)
    )
    if database:
        count, ms, slowest = database
        text += f" queries={count} db={ms:.0f}ms"
        text += "".join(f' slow_query="{q_ms:.0f}ms {sql}"' for q_ms, sql in slowest)
    return text


def init_app(app):
    init_database_timing()

    # How long the page's template took to render: Flask signals before and
    # after, so it is timed without touching the views.
    @before_render_template.connect_via(app)
    def render_started(sender, **extra):
        g.timing_render_started = time.perf_counter()

    @template_rendered.connect_via(app)
    def render_done(sender, **extra):
        started = g.get("timing_render_started")
        if started is not None:
            g.setdefault("timing_pieces", []).append(
                ("render", (time.perf_counter() - started) * 1000)
            )

    @app.before_request
    def start_timer():
        g.timing_started = time.perf_counter()
        g.timing_first = next(_requests) == 1

    @app.after_request
    def report(response):
        started = g.get("timing_started")
        if started is None or request.endpoint == "static":
            return response
        total = (time.perf_counter() - started) * 1000
        pieces = g.get("timing_pieces", [])
        notes = g.get("timing_notes", [])
        first = g.get("timing_first", False)
        age = time.time() - STARTED
        database = database_summary()
        # The home page's pieces, and any page slower than SLOW_MS, are logged:
        # a line for every click would drown them.
        own_pieces = any(name != "render" for name, _ in pieces)
        if own_pieces or total > SLOW_MS:
            logger.info(line(request.path, pieces, notes, total, first, age, database))
        if enabled():
            response.headers["Server-Timing"] = header(
                pieces, notes, total, first, age, database
            )
        return response
