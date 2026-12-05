from flask_appbuilder.fieldwidgets import BS3TextFieldWidget
from flask_appbuilder.widgets import FormWidget, ListWidget, SearchWidget
from markupsafe import Markup
from fbc.core import localtime
from wtforms.fields import DateTimeLocalField as WTFDateTimeLocalField
from wtforms.widgets import DateTimeLocalInput, TextArea


class InputModeTextWidget(BS3TextFieldWidget):
    """
    Flask-AppBuilder's text input, asking a phone for a number keypad
    (inputmode="decimal" or "numeric"). It stays a text input, so nothing
    about what is accepted changes. The decimal keypad has no minus sign, so
    only fields that are never negative use it (see CustomModelView.input_modes).
    """

    def __init__(self, inputmode):
        self.inputmode = inputmode

    def __call__(self, field, **kwargs):
        kwargs.setdefault("inputmode", self.inputmode)
        return super().__call__(field, **kwargs)


class BS3DateTimeLocalFieldWidget(DateTimeLocalInput):
    """
    Renders a native HTML5 datetime-local input.

    Flask-AppBuilder's own DateTimePickerWidget wires datetime columns up to
    a date-only bootstrap-datepicker (see appbuilder/js/ab.js), so a value
    picked through it never has a time component and fails the field's
    "%Y-%m-%d %H:%M:%S" validation. The browser's native picker captures
    both, so we use that instead.
    """

    def __call__(self, field, **kwargs):
        kwargs["class"] = "form-control"
        return super().__call__(field, **kwargs)


class DateTimeLocalField(WTFDateTimeLocalField):
    """DateTimeLocalField that treats a blank submission as no value."""

    widget = BS3DateTimeLocalFieldWidget()

    def process_formdata(self, valuelist):
        if valuelist and not valuelist[0].strip():
            valuelist = []
        super().process_formdata(valuelist)


class LocalDateTimeField(DateTimeLocalField):
    """
    A DateTimeLocalField for a naive UTC column: it shows and takes the owner's
    local time (see fbc/core/localtime.py), and saves UTC. `data` stays the local
    time, so a form shown again after an error keeps what was typed.
    """

    def process_data(self, value):
        super().process_data(None if value is None else localtime.local_naive(value))

    def populate_obj(self, obj, name):
        value = self.data
        setattr(obj, name, None if value is None else localtime.to_utc(value))


class TallTextAreaWidget(TextArea):
    """
    A textarea with room for many lines. Flask-AppBuilder's own
    BS3TextAreaFieldWidget always renders 3 rows.
    """

    def __init__(self, rows):
        self.rows = rows

    def __call__(self, field, **kwargs):
        kwargs["class"] = "form-control"
        kwargs["rows"] = self.rows
        return super().__call__(field, **kwargs)


class DiscogsReleaseListWidget(ListWidget):
    template = "widgets/d_r_list.html"


class DiscogsListingListWidget(ListWidget):
    template = "widgets/d_l_list.html"


class DiscogsOrderListWidget(ListWidget):
    template = "widgets/d_o_list.html"


class EbayListingListWidget(ListWidget):
    template = "widgets/e_l_list.html"


class EbayOrderListWidget(ListWidget):
    template = "widgets/e_o_list.html"


class EbayDraftListWidget(ListWidget):
    template = "widgets/e_d_list.html"


class LazySearchWidget(SearchWidget):
    """
    Flask-AppBuilder's search form, with the options of its dropdowns left
    out until a filter on one is added.

    The stock widget renders every field up front, so a list's search drew
    every eBay listing, Discogs release and Artist (and ran a query for each)
    on every page view, however often the search was used. A column named in
    `lazy` (column -> URL of the view's searchoptions) gets an empty select
    instead; static/js/lazy-search.js fills it from that URL when its filter
    row appears. The values of filters already applied are kept as options, so
    the page still opens with them selected.
    """

    def __call__(self, **kwargs):
        lazy = self.template_args.get("lazy") or {}
        remote = self.template_args.get("remote") or []
        active = {}
        for column, _op, value in self.filters.get_filters_values_tojson():
            active.setdefault(column, []).extend(
                value if isinstance(value, list) else [value]
            )
        label_columns = {}
        form_fields = {}
        search_filters = {}
        dict_filters = self.filters.get_search_filters()
        form = self.template_args["form"]
        for col in self.template_args["include_cols"]:
            label_columns[col] = str(form[col].label.text)
            if col in lazy:
                form_fields[col] = lazy_select(
                    form[col], lazy[col], active.get(col, []), col in remote
                )
            else:
                form_fields[col] = form[col]()
            search_filters[col] = [str(flt.name) for flt in dict_filters[col]]
        kwargs["label_columns"] = label_columns
        kwargs["form_fields"] = form_fields
        kwargs["search_filters"] = search_filters
        kwargs["active_filters"] = self.filters.get_filters_values_tojson()
        # Past SearchWidget, which would render every field again.
        return FormWidget.__call__(self, **kwargs)


def lazy_select(field, url, selected, remote=False):
    """
    The <select> `field` would draw, with no options but `selected` values (so
    a filter being applied keeps its choice) and the URL to fill it from.

    With `remote`, the URL is for search-as-you-type (Select2 AJAX) instead of
    one request for every option; the selected values are drawn as their
    value until the script has asked for their labels.
    """
    options = "".join(
        Markup('<option value="{}" selected>{}</option>').format(value, value)
        for value in selected
    )
    return Markup(
        '<select class="my_select2 form-control" data-placeholder="Select Value"'
        ' id="{id}" name="{id}"{multiple} {attribute}="{url}">{options}</select>'
    ).format(
        attribute=Markup("data-remote-options" if remote else "data-lazy-options"),
        id=field.id,
        multiple=Markup(' multiple="true"') if _many(field) else "",
        url=url,
        options=Markup(options),
    )


def _many(field):
    return type(field).__name__.endswith("MultipleField")
