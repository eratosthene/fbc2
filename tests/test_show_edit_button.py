"""Every Show page has an Edit button for someone who may edit the record."""

import re

import pytest
from auth import signed_in_client
from flask import g

import fbc
from fbc.models.inventory import StorageBox, Unit


@pytest.fixture
def client(app):
    return signed_in_client(app)


def _edit_links(html):
    return re.findall(r'href="([^"]*/edit/[^"]*)"', html)


def test_a_units_page_has_an_edit_button(client):
    unit = Unit(name="U", retail_price=5.0)
    fbc.db.session.add(unit)
    fbc.db.session.commit()

    html = client.get("/unitmodelview/show/%d" % unit.id).get_data(as_text=True)

    assert _edit_links(html) == ["/unitmodelview/edit/%d" % unit.id]
    assert client.get(_edit_links(html)[0]).status_code == 200


def test_the_button_comes_before_the_details(client):
    unit = Unit(name="U", retail_price=5.0)
    fbc.db.session.add(unit)
    fbc.db.session.commit()

    html = client.get("/unitmodelview/show/%d" % unit.id).get_data(as_text=True)

    assert html.index("/unitmodelview/edit/") < html.index("table-bordered")


def test_other_show_pages_get_it_too(client):
    box = StorageBox(name="Box 1")
    fbc.db.session.add(box)
    fbc.db.session.commit()

    html = client.get("/storageboxmodelview/show/%d" % box.id).get_data(as_text=True)

    assert _edit_links(html) == ["/storageboxmodelview/edit/%d" % box.id]


def test_a_user_who_may_not_edit_gets_no_button(app, client):
    sm = fbc.appbuilder.sm
    role = sm.add_role("Viewer")
    for permission in ("can_show", "can_list"):
        sm.add_permission_role(
            role, sm.find_permission_view_menu(permission, "UnitModelView")
        )
    sm.add_user("viewer", "V", "Iewer", "v@example.com", role, "pw")
    unit = Unit(name="U", retail_price=5.0)
    fbc.db.session.add(unit)
    fbc.db.session.commit()
    # The test's own app context outlives each request, so Flask-Login would
    # still have the admin cached on g.
    g.pop("_login_user", None)
    g.pop("user", None)
    viewer = app.test_client()
    viewer.post("/login/", data={"username": "viewer", "password": "pw"})

    g.pop("_login_user", None)
    g.pop("user", None)
    response = viewer.get("/unitmodelview/show/%d" % unit.id)

    assert response.status_code == 200
    assert _edit_links(response.get_data(as_text=True)) == []
