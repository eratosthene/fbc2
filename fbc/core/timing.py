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

from flask import current_app, g, has_request_context, request

logger = logging.getLogger("fbc.timing")

# When this worker started, and a count of its requests, so a slow first one
# (a cold worker or database connection) shows as such.
STARTED = time.time()
_requests = itertools.count(1)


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


def _token(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def header(pieces, notes, total, first, age):
    """The Server-Timing header's value: each piece, then the worker's facts."""
    parts = [f"{_token(name)};dur={ms:.1f}" for name, ms in pieces]
    parts.append(f"total;dur={total:.1f}")
    parts.append(f"first;dur={1 if first else 0}")
    parts.append(f"worker_age;dur={age * 1000:.0f}")
    parts.extend(f'{_token(name)};desc="{value}"' for name, value in notes)
    return ", ".join(parts)


def line(path, pieces, notes, total, first, age):
    """The log line, with the slowest piece first."""
    worst = sorted(pieces, key=lambda p: -p[1])
    return (
        f"timing GET {path} total={total:.0f}ms"
        f" first_request={first} worker_age={age:.0f}s pid={os.getpid()} "
        + " ".join(f"{name}={ms:.0f}ms" for name, ms in worst)
        + "".join(f" {name}={value}" for name, value in notes)
    )


def init_app(app):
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
        if pieces:
            logger.info(line(request.path, pieces, notes, total, first, age))
        if enabled():
            response.headers["Server-Timing"] = header(pieces, notes, total, first, age)
        return response
