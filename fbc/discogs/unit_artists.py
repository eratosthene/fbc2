"""
Fill in the Artists of Units that were sold before Unit.artists existed (#263).

A sold Unit has lost its Release, so its Artists come from, in order:

1. its own Release, if it still has one (no Discogs call);
2. Unit.discogs_master "r<id>": that release, read from Discogs;
3. Unit.discogs_master, a master id: that master, read from Discogs;
4. the part of its name before " - ", matched against the Artist names.

Each distinct release or master is read once, however many Units share it.
In dev mode Discogs refuses every call, so only steps 1 and 4 can work.
"""

import logging
import re
import time

from fbc.core import devmode
from fbc.discogs import client
from fbc.discogs.saving import get_or_add_artist

logger = logging.getLogger()

# Seconds between two Discogs calls, and how long to wait after a 429.
PAUSE = 1.0
RATE_LIMIT_WAIT = 60


def _read(kind, number, pause, echo):
    """
    The artists [{"id", "name"}] of a release or master from Discogs, or None
    when it can't be read. Waits once and tries again after a 429.
    """
    fetch = client.release if kind == "release" else client.master
    for attempt in (1, 2):
        try:
            body = fetch(number)
        except client.DiscogsAuthError as e:
            echo("Discogs is not available: " + str(e))
            return None
        except client.ApiError as e:
            if e.rate_limited and attempt == 1:
                echo("Discogs says slow down; waiting %d seconds." % RATE_LIMIT_WAIT)
                time.sleep(RATE_LIMIT_WAIT)
                continue
            echo("Couldn't read %s %s: %s" % (kind, number, e))
            return None
        time.sleep(pause)
        # Discogs can name an artist twice on one record; a Unit has each once.
        unique = {}
        for a in (body or {}).get("artists") or []:
            if a.get("id") and a.get("name"):
                unique.setdefault(a["id"], a)
        return list(unique.values())
    return None


def _by_name(unit, by_name):
    """Artists whose names are the parts of the Unit's name before " - "."""
    head, sep, _ = (unit.name or "").partition(" - ")
    if not sep:
        return []
    found = []
    for part in head.split(" / "):
        artist = by_name.get(part.strip().lower())
        if not artist:
            return []
        found.append(artist)
    return found


def backfill(apply=False, pause=PAUSE, echo=print):
    """
    Give every Unit with no Artists the Artists the sources above find. Without
    `apply`, only count. Returns {"units", "filed", "unfiled", "reads",
    "release", "discogs", "name"}: Units looked at, filed and not filed, Discogs
    calls made, and how many were filed from their own Release, from Discogs
    and from their name.
    """
    from fbc import db
    from fbc.models.discogs import Artist
    from fbc.models.inventory import Unit

    units = db.session.query(Unit).filter(~Unit.artists.any()).order_by(Unit.id).all()
    counts = dict.fromkeys(
        ("units", "filed", "unfiled", "reads", "release", "discogs", "name"), 0
    )
    counts["units"] = len(units)
    if devmode.on():
        echo(
            "Dev Mode is on, so Discogs is refused: only Units with a Release"
            " and Units found by name can be filed."
        )

    by_name = {}
    for artist in db.session.query(Artist):
        for n in (artist.name, artist.sort_name):
            if n:
                by_name.setdefault(n.lower(), artist)

    read = {}  # ("release" | "master", number) -> [{"id", "name"}] or None
    for unit in units:
        artists, source = [], None
        if unit.discogs_release is not None and unit.discogs_release.artists:
            artists, source = list(unit.discogs_release.artists), "release"
        else:
            key = _discogs_key(unit.discogs_master)
            if key and not devmode.on():
                if key not in read:
                    counts["reads"] += 1
                    read[key] = _read(*key, pause, echo)
                found = read[key]
                if found:
                    if apply:
                        artists = [get_or_add_artist(a["id"], a["name"]) for a in found]
                    else:
                        artists = [by_name.get(a["name"].lower()) or a for a in found]
                    source = "discogs"
        if not artists:
            artists = _by_name(unit, by_name)
            source = "name" if artists else None
        # A Release can list one Artist twice; a Unit has each once. (A dry
        # run may hold Discogs's own dicts instead of Artists.)
        artists = list(
            {getattr(a, "artist_id", None) or a["id"]: a for a in artists}.values()
        )
        if not artists:
            counts["unfiled"] += 1
            continue
        counts["filed"] += 1
        counts[source] += 1
        echo(
            "%s Unit %d %s: %s"
            % (
                "Filed" if apply else "Would file",
                unit.id,
                unit.name,
                ", ".join(str(getattr(a, "name", None) or a["name"]) for a in artists),
            )
        )
        if apply:
            unit.artists = artists
            db.session.commit()
    return counts


def _discogs_key(master):
    """("release", id) for "r123", ("master", id) for "456", else None."""
    master = (master or "").strip()
    if re.fullmatch(r"r\d+", master):
        return ("release", int(master[1:]))
    if master.isdigit() and int(master) > 0:
        return ("master", int(master))
    return None
