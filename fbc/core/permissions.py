"""
Flask-AppBuilder's access checks, with one database query a role per request.

Every page draws the menu, and for each of its entries (over sixty here)
Flask-AppBuilder asks the database whether the signed-in user's role may see
it. On the live server that was most of a page's queries and a good part of
its render time. This loads a role's permissions once per request instead and
answers each check from them. Nothing is kept between requests, so a change to
a role shows on the next page.
"""

from flask import has_request_context, request


def install(security_manager):
    """
    Make `security_manager` answer from one load of each role per request.
    Done on the instance, not by subclassing: Flask-AppBuilder's security
    module creates its tables in the metadata when it is imported, which has
    to wait until AppBuilder starts (see tests/test_models_sync.py).
    """
    original = security_manager.exist_permission_on_roles

    def exist_permission_on_roles(view_name, permission_name, role_ids):
        if not has_request_context():
            return original(view_name, permission_name, role_ids)
        # On the request's environ, not flask.g: g can outlive one request
        # when something holds an application context open around several.
        loaded = request.environ.setdefault("fbc.role_permissions", {})
        for role_id in role_ids:
            if role_id not in loaded:
                loaded[role_id] = {
                    (pv.permission.name, pv.view_menu.name)
                    for pv in security_manager.get_db_role_permissions(role_id)
                }
            if (permission_name, view_name) in loaded[role_id]:
                return True
        return False

    security_manager.exist_permission_on_roles = exist_permission_on_roles
