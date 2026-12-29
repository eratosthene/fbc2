from fbc.sales.archive import ArchivableViewMixin
from fbc.core.forms import CustomModelView
from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_appbuilder import expose
from flask_appbuilder.actions import action
from flask_appbuilder.security.decorators import has_access
from fbc.sales import pos, pricing
from flask_appbuilder.fieldwidgets import BS3TextFieldWidget, Select2Widget
from flask_appbuilder.models.filters import BaseFilter
from flask_appbuilder.models.sqla.interface import SQLAInterface
from sqlalchemy import exists
from sqlalchemy.orm import selectinload
from wtforms import SelectField

from fbc.models.inventory import PurchaseLot, StorageBox, Unit, match_words
from fbc.models.supplies import ADDING_UNIT
from fbc.core.forms import CustomForm
from fbc.sales.widgets import SuppliesUsedField
from markupsafe import Markup
from wtforms import BooleanField, StringField
from wtforms.validators import Length, Optional


# Filters preset on the Units lists by the Rebox and "w/out Master" menu links,
# as FAB list URL args _flt_<n>_<column>: n picks the column's nth filter type
# (boolean 1 is Not Equal to, number 1 is Greater than, string 3 is Equal to).
UNSOLD_UNITS_OVER_2_FILTERS = {"_flt_1_sold": "y", "_flt_1_retail_price": "2"}
UNITS_WITHOUT_MASTER_FILTERS = {"_flt_3_discogs_master": ""}

# discogs_master and sold are NOT NULL, which Flask-AppBuilder would turn into
# required fields; left blank they're stored as '' and False instead.
UNIT_FORM_EXTRA_FIELDS = {
    "discogs_master": StringField(
        "Discogs Master",
        validators=[Optional(), Length(max=21)],
        filters=[lambda value: value or ""],
        widget=BS3TextFieldWidget(),
    ),
    "sold": BooleanField("Sold", default=False),
}


# Adding a Unit can take supplies out of stock, like an inner sleeve to
# replace a missing one; editing it again can't, so it isn't counted twice.
UNIT_ADD_FORM_EXTRA_FIELDS = dict(
    UNIT_FORM_EXTRA_FIELDS,
    supplies_used=SuppliesUsedField(
        "Supplies Used",
        used_for=ADDING_UNIT,
        description="Anything this Unit needed from the Supply List, such as"
        " an inner sleeve to replace a missing one. Saving the Unit takes them"
        " out of stock.",
    ),
)


class FilterHasPictures(BaseFilter):
    """
    Units with (Yes) or without (No) a stored picture. Pictures have no
    relationship on Unit (see fbc/models/pictures.py), so this tests for a
    UnitPicture row. It sits on the Unit's id, and its value is "y" or "n".
    """

    name = "Has Pictures"
    arg_name = "has_pictures"

    def apply(self, query, value):
        from fbc.models.pictures import UnitPicture

        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        has = exists().where(UnitPicture.unit_id == Unit.id).correlate(Unit)
        return query.filter(~has if str(value).lower() in ("n", "no", "false") else has)


NO_ARTIST = "none"


def _artist_choices():
    """No Artist, then every Artist by sort name, for the Artist dropdown."""
    from fbc import db
    from fbc.models.discogs import Artist

    rows = db.session.query(Artist.artist_id, Artist.name, Artist.sort_name).all()
    rows.sort(key=lambda r: (r.sort_name or r.name or "").lower())
    return [(NO_ARTIST, "No Artist")] + [
        (str(r.artist_id), r.sort_name or r.name) for r in rows
    ]


class FilterUnitArtist(BaseFilter):
    """Units by the Artists they keep (Unit.artists), sold or not.

    A Unit can have several Artists; any one of them picks it. "No Artist"
    finds the Units that have none.
    """

    name = "Artist"
    arg_name = "artist"

    def apply(self, query, value):
        from fbc.models.discogs import Artist

        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        if value == NO_ARTIST:
            return query.filter(~Unit.artists.any())
        if not str(value).isdigit():
            return query
        return query.filter(Unit.artists.any(Artist.artist_id == int(value)))


class UnitInterface(SQLAInterface):
    """
    Loads what a page of Units shows in a few queries, not a few for each row:
    their Purchase Lots, Storage Boxes, Discogs releases and eBay listings
    (the Links column), and the Pictures counts.
    """

    def apply_all(self, query, *args, **kwargs):
        # Flask-AppBuilder makes the interfaces of related models from this
        # class too, so only Units get the loading.
        if self.obj is Unit:
            query = query.options(
                selectinload(Unit.purchase_lot),
                selectinload(Unit.storage_box),
                selectinload(Unit.discogs_release),
                selectinload(Unit.ebay_listing),
            )
        return super().apply_all(query, *args, **kwargs)

    def query(self, *args, **kwargs):
        count, lst = super().query(*args, **kwargs)
        # Flask-AppBuilder makes the interfaces of related models from this
        # class too, so only Units get the counts.
        if self.obj is Unit:
            Unit.prime_picture_counts(lst)
        return count, lst


# The Units views share everything but the columns they list. They subclass
# this rather than UnitModelView because Flask-AppBuilder attaches related
# views by isinstance, so a subclass of UnitModelView would also show up on
# every page that lists UnitModelView as related.
class UnitModelBaseView(ArchivableViewMixin, CustomModelView):
    datamodel = UnitInterface(Unit)
    list_columns = [
        "name",
        "artists",
        "unit_type",
        "grades_column",
        "pressing",
        "fmt_retail_price",
        "sold",
        "purchase_lot",
        "storage_box",
        "picture_count",
        "link_column",
    ]
    label_columns = {
        "fmt_retail_price": "Retail Price",
        "grades_column": "Grades",
        "link_column": "Links",
        "picture_count": "Pictures",
        "has_pictures": "Has Pictures",
        "artist": "Artist",
        "artists": "Artist",
    }
    # A Purchase Lot sorts by its date, a Storage Box by its name.
    # Artists list several names, so they sort by the first one alphabetically.
    sort_by = {
        "purchase_lot": "purchase_lot.date",
        "storage_box": "storage_box.name",
        "artists": "first_artist",
        "grades_column": "grades_sort",
    }
    # The Artist dropdown lists every Artist: loaded when its filter is added.
    search_lazy_columns = ("artist",)
    # ... and, with the other big tables, is typed into rather than listed.
    search_remote_columns = ("artist", "discogs_release", "ebay_listing")
    search_form_extra_fields = {
        "has_pictures": SelectField(
            "Has Pictures", choices=[("y", "Yes"), ("n", "No")]
        ),
        "artist": SelectField(
            "Artist", choices=_artist_choices, widget=Select2Widget()
        ),
    }
    # Every column the page showed before it had a list of its own, plus the
    # Links, which are the same cell the list shows.
    show_columns = [
        "name",
        "link_column",
        "unit_type",
        "discogs_release",
        "discogs_instance",
        "discogs_master",
        "ebay_listing",
        "purchase_lot",
        "storage_box",
        "sales_receipt",
        "record_grade",
        "record_note",
        "sleeve_grade",
        "sleeve_note",
        "dust_jacket_grade",
        "dust_jacket_note",
        "extras",
        "pressing",
        "matrix",
        "notes",
        "retail_price",
        "sold",
        "sold_price",
        "archived",
    ]
    search_columns = [
        "name",
        "artist",
        "unit_type",
        "discogs_release",
        "discogs_master",
        "ebay_listing",
        "purchase_lot",
        "storage_box",
        "record_grade",
        "record_note",
        "sleeve_grade",
        "sleeve_note",
        "dust_jacket_grade",
        "dust_jacket_note",
        "extras",
        "pressing",
        "matrix",
        "notes",
        "retail_price",
        "sold",
        "archived",
        "has_pictures",
    ]
    edit_columns = [
        "name",
        "unit_type",
        "discogs_release",
        "discogs_master",
        "ebay_listing",
        "purchase_lot",
        "storage_box",
        "record_grade",
        "record_note",
        "sleeve_grade",
        "sleeve_note",
        "dust_jacket_grade",
        "dust_jacket_note",
        "extras",
        "pressing",
        "matrix",
        "notes",
        "retail_price",
        "sold",
        "sales_receipt",
        "sold_price",
    ]
    description_columns = {
        "sold_price": "Only change this if you need to. It is only for a Sales"
        " Receipt that covers several Units: it says how much of the receipt"
        " this Unit's part of the sale was. Ship This and Combine fill it in."
        " It does nothing for a receipt with one Unit.",
    }
    # Archiving is by the command and the list actions, not the form. Sold
    # Price is only for correcting a sale, so it is on Edit and not on Add
    # (which Identify Record ends in).
    add_exclude_columns = ["archived", "sold_price"]
    add_form_extra_fields = UNIT_ADD_FORM_EXTRA_FIELDS
    # The money fields get a number keypad on a phone.
    input_modes = {"retail_price": "decimal", "sold_price": "decimal"}
    add_template = "pricing/add_unit.html"
    list_template = "unit/list.html"
    edit_template = "unit/edit.html"
    show_template = "unit/show.html"
    edit_form_extra_fields = UNIT_FORM_EXTRA_FIELDS

    def render_template(self, template, **kwargs):
        # The Price Research block loads from pricing() below.
        kwargs.setdefault("pricing_endpoint", self.endpoint + ".pricing")
        if template == self.list_template:
            # The search box above the Search panel (static/js/typeahead.js).
            kwargs.setdefault("typeahead_url", url_for(self.endpoint + ".typeahead"))
            kwargs.setdefault(
                "storage_boxes",
                self.datamodel.session.query(StorageBox).order_by(StorageBox.name),
            )
        return super().render_template(template, **kwargs)

    @action(
        "print_tags",
        "Print Price Tags",
        "",
        "fa-tags",
        single=False,
    )
    def print_tags(self, items):
        """Open the page that prints the chosen Units' tags (fbc/views/tags.py)."""
        if not isinstance(items, list):
            items = [items]
        ids = ",".join(str(unit.id) for unit in items)
        return redirect(url_for("UnitTagsView.index", ids=ids))

    def _card_links(self, unit):
        """
        The buttons on a result: Edit, Pictures and an eBay Draft, each only if
        the person may use it. A Unit already on eBay, or sold, has no Draft
        button, as in the Links column.
        """
        has = self.appbuilder.sm.has_access
        links = {}
        if has("can_edit", self.class_permission_name):
            links["edit_url"] = url_for(self.endpoint + ".edit", pk=unit.id)
        if has("can_show", "UnitPicturesView"):
            links["pictures_url"] = url_for("UnitPicturesView.show", pk=unit.id)
        if (
            not unit.sold
            and not unit.sales_receipt_id
            and not unit.ebay_listing
            and has("can_from_unit", "EbayDraftModelView")
        ):
            links["draft_url"] = url_for("EbayDraftModelView.from_unit", pk=unit.id)
        return links

    @expose("/typeahead")
    @has_access
    def typeahead(self):
        """
        The Units the list's search box finds as you type: any Unit, sold or
        not, whose artist, title or name has each word, optionally in one
        Storage Box. Each card has the link to its page. The list's filters
        in the URL (`_flt_...`, `archived`) narrow it, so a search only finds
        Units the list shows.
        """
        box = request.args.get("box", "")
        text = request.args.get("q", "")
        if not text.split() and not box.isdigit():
            return jsonify(units=[])
        query = self.datamodel.apply_filters(
            self.datamodel.session.query(Unit), self._filters_of_list()
        )
        if box.isdigit():
            query = query.filter(Unit.storage_box_id == int(box))
        units = (
            match_words(query, text)
            .order_by(Unit.name, Unit.id)
            .limit(pos.MAX_RESULTS)
            .all()
        )
        return jsonify(
            units=[
                dict(
                    pos.unit_card(unit),
                    sold=bool(unit.sold or unit.sales_receipt_id),
                    # Copies bought in different lots look alike otherwise.
                    lot=unit.purchase_lot.name if unit.purchase_lot else "",
                    url=url_for(self.endpoint + ".show", pk=unit.id),
                    **self._card_links(unit),
                )
                for unit in units
            ]
        )

    @expose("/pricing")
    @has_access
    def pricing(self):
        """The Price Research block on Add Unit, loaded when it's asked for."""
        name = request.args.get("name", "")
        found = pricing.research(
            request.args.get("release") or None,
            request.args.get("master") or None,
            name,
        )
        return render_template("pricing/result.html", r=found, name=name)

    def _init_properties(self):
        super()._init_properties()
        # Not a column, so Flask-AppBuilder made no filters for it. Each is
        # made on its own name, which the Search panel shows an active filter by.
        for table in (self._filters._search_filters, self._filters._all_filters):
            table["has_pictures"] = [FilterHasPictures("has_pictures", self.datamodel)]
            table["artist"] = [FilterUnitArtist("artist", self.datamodel)]
        self.add_columns = self.add_columns + ["supplies_used"]

    def _init_forms(self):
        super()._init_forms()
        self.add_form = type("CustomForm", (CustomForm, self.add_form), {})

    def pre_add(self, item):
        # The form left {supply: count} on the Unit; the supplies are saved
        # along with it.
        for supply, count in getattr(item, "supplies_used", {}).items():
            supply.use(count, ADDING_UNIT, unit=item)

    def post_add(self, item):
        # A Unit without a price is easy to miss and drops out of the lists
        # filtered on price, but a few really have none, so it still saves.
        if item.retail_price is None:
            flash(
                Markup(
                    '{} has no Retail Price. <a href="{}">Edit it</a> to add one.'
                ).format(item.name, url_for(self.endpoint + ".edit", pk=item.id)),
                "warning",
            )


class UnitModelView(UnitModelBaseView):
    pass


class UnitModelReboxView(UnitModelBaseView):
    """Units with the columns that help decide which box each belongs in."""

    list_columns = [
        "name",
        "unit_type",
        "storage_box",
        "discogs_genre_column",
        "discogs_style_column",
        "link_column",
    ]
    label_columns = {
        "link_column": "Links",
        "discogs_genre_column": "Genres",
        "discogs_style_column": "Styles",
    }
    # What the Releases list sorts these by: the first one alphabetically.
    sort_by = dict(
        UnitModelBaseView.sort_by,
        discogs_genre_column="release_first_genre",
        discogs_style_column="release_first_style",
    )


class PurchaseLotModelView(CustomModelView):
    datamodel = SQLAInterface(PurchaseLot)
    related_views = [UnitModelView]
    list_columns = [
        "name",
        "date",
        "purchase_price",
        "folder",
        "notes",
    ]
    show_columns = [
        "name",
        "date",
        "purchase_price",
        "folder",
        "notes",
    ]
    label_columns = {"folder": "Discogs Folder"}
    sort_by = {"folder": "folder.name"}
    show_template = "crud/purchase_lot_show.html"


class StorageBoxModelView(CustomModelView):
    datamodel = SQLAInterface(StorageBox)
    related_views = [UnitModelView]
    list_columns = ["name"]
