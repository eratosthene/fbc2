"""
Price tags: the page that prints them (see fbc/sales/tags.py for the label)
and the `/u/<id>` link their QR codes hold.
"""

from flask import abort, current_app, redirect, request, url_for, Response
from flask_appbuilder import BaseView, expose, has_access

from fbc.sales import tags

MAX_UNITS = 500


def unit_url(unit_id):
    """
    The link a Unit's QR code holds. PUBLIC_URL in config.py is the site's
    address as the phone sees it; without it, the address this page was opened
    at is used, which is wrong behind a proxy or when opened on localhost.
    """
    base = current_app.config.get("PUBLIC_URL") or request.url_root
    return base.rstrip("/") + "/u/%d" % unit_id


class UnitScanView(BaseView):
    """What a tag's QR code opens: the Unit's page, or the Point of Sale cart."""

    route_base = "/u"
    default_view = "unit"

    @expose("/<int:pk>")
    @has_access
    def unit(self, pk):
        from fbc import db
        from fbc.models.events import active_event
        from fbc.models.inventory import Unit
        from fbc.sales.pos import unsold

        unit = db.session.get(Unit, pk)
        if unit is None:
            abort(404)
        # While an Event is active a scan adds an unsold Unit to the cart.
        if active_event() is not None and unsold(unit):
            return redirect(url_for("PointOfSaleView.index", add=pk))
        return redirect(url_for("UnitModelView.show", pk=pk))


def _units(text):
    """The Units for "3,5,9", in that order, and how many ids had none."""
    from fbc import db
    from fbc.models.inventory import Unit

    ids = []
    for part in (text or "").split(","):
        part = part.strip()
        if part.isdigit() and int(part) not in ids:
            ids.append(int(part))
    ids = ids[:MAX_UNITS]
    found = {u.id: u for u in db.session.query(Unit).filter(Unit.id.in_(ids))}
    return [found[i] for i in ids if i in found], len(ids) - len(found)


class UnitTagsView(BaseView):
    """Choose where on the sheet to start, then download the tags as a PDF."""

    route_base = "/unittags"
    default_view = "index"

    @expose("/")
    @has_access
    def index(self):
        units, missing = _units(request.args.get("ids"))
        return self.render_template(
            "unit/tags.html",
            title="Price Tags",
            units=units,
            missing=missing,
            ids=",".join(str(u.id) for u in units),
            columns=tags.COLUMNS,
            rows=tags.ROWS,
            per_sheet=tags.PER_SHEET,
            sheets=-(-len(units) // tags.PER_SHEET),
            max_units=MAX_UNITS,
        )

    @expose("/pdf")
    @has_access
    def pdf(self):
        units, _ = _units(request.args.get("ids"))
        if not units:
            abort(404)
        data = tags.sheets_pdf(
            [tags.tag_for(u, unit_url(u.id)) for u in units],
            request.args.get("start"),
        )
        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": 'inline; filename="price-tags.pdf"'},
        )
