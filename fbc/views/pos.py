"""
The Point of Sale page and the small JSON routes behind it (the logic is in
fbc/sales/pos.py). Everything the page shows is rendered here; its script only
keeps the cart (fbc/static/js/pos.js).
"""

from flask import jsonify, request, url_for
from flask_appbuilder import BaseView, expose, has_access

from fbc.models.events import active_event
from fbc.sales import pos


def _error(message, status=400):
    return jsonify(error=message), status


def _number(value):
    """`value` as a float, or None when blank. ValueError for junk."""
    if value is None or value == "":
        return None
    return float(value)


class PointOfSaleView(BaseView):
    route_base = "/pos"
    default_view = "index"

    @expose("/")
    @has_access
    def index(self):
        from fbc import db
        from fbc.models.inventory import StorageBox
        from fbc.models.sales import PaymentMethod

        event = active_event()
        return self.render_template(
            "pos/index.html",
            title="Point of Sale",
            event=event,
            methods=db.session.query(PaymentMethod)
            .filter(PaymentMethod.active.is_(True))
            .order_by(PaymentMethod.name)
            .all(),
            boxes=db.session.query(StorageBox).order_by(StorageBox.name).all(),
            urls={
                "search": url_for("PointOfSaleView.search"),
                "unit": url_for("PointOfSaleView.unit", pk=0),
                "spread": url_for("PointOfSaleView.spread"),
                "sale": url_for("PointOfSaleView.sale"),
            },
        )

    @expose("/search")
    @has_access
    def search(self):
        box = request.args.get("box", "")
        return jsonify(
            units=pos.search(request.args.get("q"), int(box) if box.isdigit() else None)
        )

    @expose("/unit/<int:pk>")
    @has_access
    def unit(self, pk):
        try:
            return jsonify(unit=pos.unit_card(pos.find_unit(pk)))
        except pos.SaleError as e:
            return _error(str(e), 404)

    @expose("/spread", methods=["POST"])
    @has_access
    def spread(self):
        """{"ids": [...], "total": 40} -> {"prices": {id: price}}."""
        from fbc import db
        from fbc.models.inventory import Unit

        data = request.get_json(silent=True) or {}
        try:
            ids = [int(i) for i in data.get("ids") or []]
            units = [db.session.get(Unit, i) for i in ids]
            if None in units:
                raise pos.SaleError("A Unit in the cart is gone.")
            prices = pos.spread_total(units, _number(data.get("total")) or 0)
        except (pos.SaleError, ValueError, TypeError) as e:
            return _error(str(e))
        return jsonify(prices={str(i): p for i, p in prices.items()})

    @expose("/sale", methods=["POST"])
    @has_access
    def sale(self):
        """
        Save the cart: {"sale_id", "prices": {unit id: price}, "tax_rate",
        "payment_method_id", "reference", "fee"}. Sending it again with the
        same sale_id gives the first receipt back.
        """
        from fbc import db
        from fbc.models.sales import PaymentMethod

        data = request.get_json(silent=True) or {}
        try:
            prices = {int(k): float(v) for k, v in (data.get("prices") or {}).items()}
            method_id = data.get("payment_method_id")
            method = (
                db.session.get(PaymentMethod, int(method_id)) if method_id else None
            )
            if method is None:
                raise pos.SaleError("Choose how the buyer paid.")
            receipt, again = pos.sell(
                str(data.get("sale_id") or "")[:36],
                prices,
                active_event(),
                payment_method=method,
                payment_reference=(data.get("reference") or "").strip()[:100],
                tax_rate=_number(data.get("tax_rate")),
                fee_override=_number(data.get("fee")),
            )
        except (pos.SaleError, ValueError, TypeError) as e:
            db.session.rollback()
            return _error(str(e))
        return jsonify(
            receipt=receipt.id,
            again=again,
            sold_price=receipt.sold_price,
            sales_tax=receipt.sales_tax,
            net_sold=receipt.net_sold,
            url=url_for("SalesReceiptModelView.show", pk=receipt.id),
        )
