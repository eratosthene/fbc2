"""The menu's access checks cost one query a role, not one per entry."""

from auth import signed_in_client
from sqlalchemy import event
from sqlalchemy.engine import Engine

import fbc


def _permission_queries(client, path):
    statements = []

    def record(conn, cursor, statement, *args):
        if "ab_permission_view" in statement:
            statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        client.get(path)
    finally:
        event.remove(Engine, "before_cursor_execute", record)
    return len(statements)


def test_a_page_looks_up_the_roles_permissions_once_not_per_menu_entry(app):
    client = signed_in_client(app)
    client.get("/")

    assert _permission_queries(client, "/") <= 3


def test_the_cached_answer_is_the_roles_own(app):
    # Asked directly: a page's g.user can outlive a request under the test
    # client, so a second user's page wouldn't prove anything here.
    sm = fbc.appbuilder.sm
    signed_in_client(app)
    sm.add_role("Empty")
    admin, empty = sm.find_role("Admin"), sm.find_role("Empty")

    with app.test_request_context("/"):
        assert sm.exist_permission_on_roles("UnitModelView", "can_list", [admin.id])
        assert not sm.exist_permission_on_roles("UnitModelView", "can_list", [empty.id])
        # Asked again, from what the request already loaded.
        assert sm.exist_permission_on_roles("UnitModelView", "can_list", [admin.id])
        assert not sm.exist_permission_on_roles("Nothing", "can_list", [admin.id])
        assert sm.exist_permission_on_roles(
            "UnitModelView", "can_list", [empty.id, admin.id]
        )

    # Another request starts from the database again.
    with app.test_request_context("/"):
        assert sm.exist_permission_on_roles("UnitModelView", "can_list", [admin.id])


def test_outside_a_request_the_check_still_works(app):
    sm = fbc.appbuilder.sm
    signed_in_client(app)

    assert sm.exist_permission_on_roles(
        "UnitModelView", "can_list", [sm.find_role("Admin").id]
    )
