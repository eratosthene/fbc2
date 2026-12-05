"""A Unit's Artists (#263): kept in step with its Release, kept when the
Release is forgotten, filtered and sorted on the Units list, and backfilled."""

import re

import pytest
from auth import signed_in_client
from click.testing import CliRunner
from fake_discogs import FakeDiscogs, api_error, collection_item

import fbc
from fbc.commands.data import backfill_unit_artists
from fbc.discogs import client as discogs_client
from fbc.discogs import unit_artists
from fbc.discogs.saving import add_discogs_release, forget_discogs_instance
from fbc.models.discogs import Artist, DiscogsInstance, DiscogsRelease
from fbc.models.inventory import Unit

db = fbc.db


@pytest.fixture
def client(app):
    return signed_in_client(app)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(unit_artists.time, "sleep", lambda s: None)


def _artist(i, name, sort_name=None):
    a = Artist(artist_id=i, name=name, sort_name=sort_name)
    db.session.add(a)
    return a


def _release(rid, *artists):
    r = DiscogsRelease(release_id=rid, title="T%d" % rid, artists=list(artists))
    db.session.add(r)
    return r


def _unit(name, release=None, **fields):
    fields.setdefault("unit_type", '12" LP')
    fields.setdefault("pressing", "")
    u = Unit(name=name, retail_price=10.0, discogs_release=release, **fields)
    db.session.add(u)
    return u


def _names(u):
    return sorted(a.name for a in u.artists)


# Kept in step with the Release.


def test_unit_gets_the_artists_of_the_release_it_is_linked_to(app):
    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    unit = _unit("LP", _release(10, abba, bee))
    db.session.commit()
    assert _names(unit) == ["ABBA", "Bee"]


def test_linking_by_release_id_alone_fills_them_too(app):
    abba = _artist(1, "ABBA")
    _release(10, abba)
    db.session.commit()
    unit = Unit(name="LP", retail_price=1.0, discogs_release_id=10)
    db.session.add(unit)
    db.session.commit()
    assert _names(unit) == ["ABBA"]


def test_unit_linked_to_a_different_release_gets_that_ones_artists(app):
    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    unit = _unit("LP", _release(10, abba))
    other = _release(11, bee)
    db.session.commit()
    unit.discogs_release = other
    db.session.commit()
    assert _names(unit) == ["Bee"]


def test_changing_the_release_id_replaces_them(app):
    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    unit = _unit("LP", _release(10, abba))
    _release(11, bee)
    db.session.commit()
    unit.discogs_release_id = 11
    db.session.commit()
    db.session.expire_all()
    assert _names(unit) == ["Bee"]


def test_units_follow_their_releases_artists_when_those_change(app):
    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    release = _release(10, abba)
    unit = _unit("LP", release)
    other = _unit("Other LP", release)
    db.session.commit()
    release.artists = [bee]
    db.session.commit()
    assert _names(unit) == ["Bee"] and _names(other) == ["Bee"]


def test_a_sync_that_changes_the_releases_artists_moves_the_units(app, monkeypatch):
    FakeDiscogs(releases={9: {"country": "US"}}, masters={}).install(monkeypatch)
    add_discogs_release(collection_item(9, 5, artists=((1, "Old"),)))
    release = db.session.get(DiscogsRelease, 9)
    unit = _unit("LP", release)
    db.session.commit()
    assert _names(unit) == ["Old"]
    add_discogs_release(collection_item(9, 5, artists=((2, "New"),)))
    db.session.expire_all()
    assert _names(unit) == ["New"]


def test_editing_something_else_leaves_the_artists_alone(app):
    abba = _artist(1, "ABBA")
    unit = _unit("LP", _release(10, abba))
    db.session.commit()
    unit.artists = []  # filed by hand, say
    db.session.commit()
    unit.name = "Renamed"
    db.session.commit()
    assert unit.artists == []


# Kept when the Release goes.


def test_unit_keeps_its_artists_when_its_release_is_forgotten(app):
    abba = _artist(1, "ABBA")
    release = _release(10, abba)
    instance = DiscogsInstance(instance_id=77)
    release.discogs_instances = [instance]
    unit = _unit("LP", release, discogs_instance=instance)
    db.session.commit()

    forget_discogs_instance(instance)

    db.session.expire_all()
    assert db.session.get(DiscogsRelease, 10) is None
    assert unit.discogs_release_id is None
    assert _names(unit) == ["ABBA"]
    assert db.session.get(Artist, 1) is not None


# The filter.


def _listed(client, url):
    html = client.get(url).get_data(as_text=True)
    html = html[html.index("table-bordered") :]
    return {
        n for n in ("Abba LP", "Duo LP", "Other LP", "Loose") if ">" + n + "<" in html
    }


@pytest.fixture
def stock(app):
    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    various = _artist(3, "Various")
    _unit("Abba LP", _release(10, abba))
    _unit("Duo LP", _release(11, abba, bee))
    sold = _unit("Other LP", sold=True)
    sold.artists = [bee, various]
    _unit("Loose")
    db.session.commit()


def test_artist_is_offered_in_search_just_under_name(client, stock):
    html = client.get("/unitmodelview/list/").get_data(as_text=True)
    # The Artists are loaded when the filter is added, not with the page.
    assert "No Artist" not in html
    options = client.get("/unitmodelview/searchoptions/artist/").get_data(as_text=True)
    assert "No Artist" in options
    # The Search menu lists its filters in order.
    anchors = re.findall(r'<a href="#" name="(\w+)" class="filter"', html)
    assert anchors.index("artist") == anchors.index("name") + 1
    assert "Discogs Artist" not in html


def test_filter_finds_a_sold_unit_by_artist(client, stock):
    assert _listed(client, "/unitmodelview/list/?_flt_0_artist=2") == {
        "Duo LP",
        "Other LP",
    }
    assert _listed(client, "/unitmodelview/list/?_flt_0_artist=3") == {"Other LP"}


def test_filter_matches_each_artist_of_a_unit(client, stock):
    assert "Duo LP" in _listed(client, "/unitmodelview/list/?_flt_0_artist=1")
    assert "Duo LP" in _listed(client, "/unitmodelview/list/?_flt_0_artist=2")


def test_no_artist_finds_units_that_have_none(client, stock):
    assert _listed(client, "/unitmodelview/list/?_flt_0_artist=none") == {"Loose"}


def test_task_list_has_it_too(client, stock):
    url = "/unitsneedingdraftsview/list/?_flt_0_artist=2"
    assert _listed(client, url) <= {"Duo LP", "Other LP"}


# The column.


def test_units_list_shows_and_sorts_by_artist(client):
    zed, amy = _artist(1, "Zed"), _artist(2, "Amy")
    the = _artist(3, "The Middle", "Middle, The")
    _unit("U-zed", sold=True).artists = [zed]
    _unit("U-amy-zed", sold=True).artists = [zed, amy]
    _unit("U-middle").artists = [the]
    _unit("U-none")
    db.session.commit()

    def order(direction):
        resp = client.get(
            "/unitmodelview/list/",
            query_string={
                "_oc_UnitModelView": "artists",
                "_od_UnitModelView": direction,
            },
        )
        html = resp.get_data(as_text=True)
        html = html[html.index("table-bordered") :]
        names = ["U-zed", "U-amy-zed", "U-middle", "U-none"]
        return sorted(names, key=lambda n: html.find(">" + n + "<"))

    assert "_oc_UnitModelView=artists" in client.get("/unitmodelview/list/").get_data(
        as_text=True
    )
    assert order("asc") == ["U-amy-zed", "U-middle", "U-zed", "U-none"]
    assert order("desc") == ["U-zed", "U-middle", "U-amy-zed", "U-none"]


# The backfill.


def _sold(name, master="", release=None):
    return _unit(name, release, sold=True, discogs_master=master)


def _run(apply, *args):
    result = CliRunner().invoke(
        backfill_unit_artists, (["--apply"] if apply else []) + list(args)
    )
    assert result.exit_code == 0, result.output
    return result.output


def test_backfill_uses_the_units_own_release_first(app, monkeypatch):
    fake = FakeDiscogs().install(monkeypatch)
    abba = _artist(1, "ABBA")
    unit = _sold("ABBA - Arrival", master="123", release=_release(10, abba))
    db.session.commit()
    unit.artists = []
    db.session.commit()

    counts = unit_artists.backfill(apply=True, echo=lambda m: None)

    assert counts["release"] == 1 and fake.calls == []
    assert _names(unit) == ["ABBA"]


def test_backfill_reads_an_r_master_as_a_release_once_for_all_its_units(
    app, monkeypatch
):
    fake = FakeDiscogs(
        releases={55: {"artists": [{"id": 9, "name": "The Band"}]}}
    ).install(monkeypatch)
    one, two = _sold("x", master="r55"), _sold("y", master="r55")
    db.session.commit()

    counts = unit_artists.backfill(apply=True, echo=lambda m: None)

    assert fake.calls_to("release") == [(55,)]
    assert counts["discogs"] == 2 and counts["reads"] == 1
    assert _names(one) == _names(two) == ["The Band"]
    added = db.session.get(Artist, 9)
    assert added.sort_name == "Band, The"


def test_backfill_reads_a_master_id_as_a_master(app, monkeypatch):
    fake = FakeDiscogs(
        masters={77: {"artists": [{"id": 3, "name": "Various"}]}}
    ).install(monkeypatch)
    unit = _sold("Comp", master="77")
    db.session.commit()

    unit_artists.backfill(apply=True, echo=lambda m: None)

    assert fake.calls_to("master") == [(77,)] and fake.calls_to("release") == []
    assert _names(unit) == ["Various"]


def test_backfill_falls_back_to_the_name_before_the_dash(app, monkeypatch):
    FakeDiscogs(fail=lambda *a: api_error(404)).install(monkeypatch)
    _artist(1, "Sonny")
    _artist(2, "Cher")
    _artist(3, "The Beatles", "Beatles, The")
    duo = _sold("Sonny / Cher - Look at Us (1965)", master="r1")
    beatles = _sold("Beatles, The - Help!")
    stranger = _sold("Nobody Known - Record")
    plain = _sold("No dash at all")
    db.session.commit()

    counts = unit_artists.backfill(apply=True, echo=lambda m: None)

    assert _names(duo) == ["Cher", "Sonny"]
    assert _names(beatles) == ["The Beatles"]
    assert stranger.artists == [] and plain.artists == []
    assert counts["name"] == 2 and counts["unfiled"] == 2


def test_backfill_dry_run_changes_nothing_and_adds_no_artists(app, monkeypatch):
    FakeDiscogs(releases={55: {"artists": [{"id": 9, "name": "New"}]}}).install(
        monkeypatch
    )
    unit = _sold("U", master="r55")
    db.session.commit()

    out = _run(False)

    assert "Would file 1 of 1" in out and "dry run" in out
    assert unit.artists == [] and db.session.get(Artist, 9) is None


def test_backfill_command_reports_filed_and_unfiled(app, monkeypatch):
    FakeDiscogs(releases={55: {"artists": [{"id": 9, "name": "New"}]}}).install(
        monkeypatch
    )
    _sold("U", master="r55")
    _sold("V")
    db.session.commit()

    out = _run(True)

    assert "Filed 1 of 2" in out and "Could not file 1" in out


def test_backfill_waits_after_a_rate_limit_and_tries_again(app, monkeypatch):
    fake = FakeDiscogs(releases={55: {"artists": [{"id": 9, "name": "New"}]}})
    fake.install(monkeypatch)
    errors = [api_error(429)]
    fake.fail = lambda name, a, k: errors.pop() if errors else None
    waits = []
    monkeypatch.setattr(unit_artists.time, "sleep", waits.append)
    unit = _sold("U", master="r55")
    db.session.commit()

    unit_artists.backfill(apply=True, pause=0.5, echo=lambda m: None)

    assert unit_artists.RATE_LIMIT_WAIT in waits and 0.5 in waits
    assert _names(unit) == ["New"]


def test_backfill_in_dev_mode_asks_discogs_nothing(app, monkeypatch):
    fake = FakeDiscogs().install(monkeypatch)
    monkeypatch.setitem(app.config, "DEV_MODE", True)
    _artist(1, "ABBA")
    byname = _sold("ABBA - Arrival", master="r55")
    other = _sold("Q", master="r56")
    db.session.commit()

    out = _run(True)

    assert fake.calls == []
    assert "Dev Mode" in out
    assert _names(byname) == ["ABBA"] and other.artists == []


def test_backfill_leaves_units_that_have_artists_alone(app, monkeypatch):
    fake = FakeDiscogs().install(monkeypatch)
    abba = _artist(1, "ABBA")
    unit = _sold("U", master="r55")
    unit.artists = [abba]
    db.session.commit()

    counts = unit_artists.backfill(apply=True, echo=lambda m: None)

    assert counts["units"] == 0 and fake.calls == []
    assert discogs_client  # the module the fake replaces


def test_search_shows_the_artist_filter_that_is_set(client, stock):
    html = client.get("/unitmodelview/list/?_flt_0_artist=2").get_data(as_text=True)
    assert '["artist", "Artist", ["2"]]' in html
    assert '["id", "Matches id", ["2"]]' not in html


def test_backfill_files_an_artist_once_when_discogs_names_it_twice(app, monkeypatch):
    FakeDiscogs(
        masters={
            77: {
                "artists": [
                    {"id": 1, "name": "Entremont"},
                    {"id": 2, "name": "Ormandy"},
                    {"id": 1, "name": "Entremont"},
                ]
            }
        }
    ).install(monkeypatch)
    unit = _sold("Concerto", master="77")
    db.session.commit()

    unit_artists.backfill(apply=True, echo=lambda m: None)

    assert _names(unit) == ["Entremont", "Ormandy"]


def test_a_release_that_lists_an_artist_twice_gives_the_unit_it_once(app):
    abba = _artist(1, "ABBA")
    release = _release(10, abba, abba)
    unit = _unit("LP", release)
    db.session.commit()
    assert _names(unit) == ["ABBA"]
    release.artists = [abba, abba]
    db.session.commit()
    assert _names(unit) == ["ABBA"]


def test_backfill_files_an_artist_once_when_the_release_lists_it_twice(app):
    abba = _artist(1, "ABBA")
    unit = _sold("U", release=_release(10, abba, abba))
    db.session.commit()
    unit.artists = []
    db.session.commit()

    unit_artists.backfill(apply=True, echo=lambda m: None)

    assert _names(unit) == ["ABBA"]


def test_add_unit_from_a_release_starts_with_its_artists_selected(client):
    from fbc.discogs import naming

    abba, bee = _artist(1, "ABBA"), _artist(2, "Bee")
    release = _release(10, abba, bee)
    release.notes = "[]"
    _artist(3, "Other")
    db.session.commit()
    from flask import url_for

    for params in (
        naming.unit_add_params(release),
        {"artists": [1, 2], "discogs_release": 10},
    ):
        html = client.get(url_for("UnitModelView.add", **params)).get_data(as_text=True)
        selected = re.findall(r'<option selected value="(\d+)">(\w+)', html)
        assert {n for _, n in selected} >= {"ABBA", "Bee"}
        assert "Other" not in {n for _, n in selected}
    assert "artists" in release.unit_add(instance_id=1, markup=False)
