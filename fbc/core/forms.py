import copy
import logging
import time

from flask import abort, jsonify, redirect, request, session, url_for
from flask_wtf import FlaskForm
from flask_appbuilder import ModelView, expose, has_access
from flask_appbuilder.security.decorators import permission_name
from flask_appbuilder.models.filters import BaseFilter
from flask_appbuilder.models.sqla.filters import get_field_setup_query
from sqlalchemy import asc, case, desc, or_
from sqlalchemy.sql.elements import ColumnElement

from fbc.core.widgets import LazySearchWidget

logger = logging.getLogger()


# How long a column's full list of search options is kept, per process. A
# row added in that time shows in the dropdown only after it.
SEARCH_OPTIONS_SECONDS = 60
SEARCH_PAGE_SIZE = 50
_search_options_cache = {}


def clear_search_options_cache():
    _search_options_cache.clear()


class CustomForm(FlaskForm):
    """
    A custom FlaskForm which reads data from request params
    """

    @classmethod
    def refresh(cls, obj=None):
        kw = dict(obj=obj)
        if request.method == "GET":
            kw["formdata"] = request.args
            logger.info(request.args)
        form = cls(**kw)
        return form


class NullsLastMixin:
    """
    Sorts rows with nothing in the sort column last, in both directions.
    MariaDB and SQLite put them first when sorting up and last when sorting
    down, so a list sorted by Retail Price would start with the Units that
    have none. The flag is a CASE rather than NULLS LAST, which MariaDB
    doesn't have.
    """

    def apply_order_by(self, query, order_column, order_direction, *args, **kwargs):
        # Look through @renders to the column it names, as Flask-AppBuilder does.
        shown = getattr(self.obj, order_column, None) if order_column else None
        order_column = getattr(shown, "_col_name", order_column)
        worked_out = getattr(self.obj, order_column, None) if order_column else None
        if isinstance(worked_out, ColumnElement):
            # A value worked out in SQL, set on the model as a plain
            # expression. Flask-AppBuilder tests it for truth, which SQLAlchemy
            # refuses, so it is ordered by here.
            query = query.order_by(
                (asc if order_direction == "asc" else desc)(worked_out)
            )
        else:
            query = super().apply_order_by(
                query, order_column, order_direction, *args, **kwargs
            )
        clauses = tuple(getattr(query, "_order_by_clauses", ()))
        element = getattr(clauses[0], "element", None) if clauses else None
        if element is None:
            return query
        empty = case((element.is_(None), 1), else_=0)
        return query.order_by(None).order_by(empty, *clauses)


def nulls_last(datamodel):
    """
    A copy of a view's datamodel that sorts empty values last. A copy, since
    the Units views share one datamodel and sort differently.
    """
    if isinstance(datamodel, NullsLastMixin):
        return datamodel
    sorted_model = copy.copy(datamodel)
    sorted_model.__class__ = type(
        "NullsLast" + type(datamodel).__name__,
        (NullsLastMixin, type(datamodel)),
        {},
    )
    return sorted_model


class CustomModelView(ModelView):
    """
    A custom ModelView which overrides the various CRUD templates
    """

    search_widget = LazySearchWidget

    # List columns Flask-AppBuilder can't sort, mapped to what to sort them by:
    # a column of a related model ("purchase_lot.date"), or a column of this
    # model worked out in SQL. The list column keeps its name; only the sort
    # link and the ORDER BY change. A column that is a method over a real
    # column is marked @renders on the model instead.
    sort_by = {}

    # Fields of the Add and Edit forms that are never negative, mapped to the
    # keypad a phone should show: "decimal" or "numeric" (see
    # InputModeTextWidget). Left out: any field that may take a minus sign.
    input_modes = {}

    def _get_list_widget(self, *args, **kwargs):
        # Flask-AppBuilder passes the sort column on by name.
        column = kwargs.get("order_column")
        if column in self.sort_by:
            kwargs["order_column"] = self.sort_by[column]
        return super()._get_list_widget(*args, **kwargs)

    # Search columns, besides the relationships, whose dropdown is filled when
    # its filter is added, not drawn with the page (see LazySearchWidget).
    search_lazy_columns = ()

    def lazy_search_columns(self):
        """The search columns whose dropdowns load when asked for."""
        from flask_appbuilder.fields import QuerySelectField, QuerySelectMultipleField

        columns = []
        for column in self.search_columns:
            field_class = getattr(
                getattr(self.search_form, column, None), "field_class", None
            )
            if column in self.search_lazy_columns or (
                field_class
                and issubclass(
                    field_class, (QuerySelectField, QuerySelectMultipleField)
                )
            ):
                columns.append(column)
        return columns

    # The search columns, a subset of the lazy ones, whose dropdown is a
    # search-as-you-type box (Select2 with AJAX) rather than a list of every
    # option. For the big tables; the rest keep the plain lazy load.
    search_remote_columns = ()

    def remote_search_columns(self):
        """The search columns whose dropdowns are typed into."""
        lazy = self.lazy_search_columns()
        return [column for column in self.search_remote_columns if column in lazy]

    def _get_search_widget(self, form=None, exclude_cols=None, widgets=None):
        # Flask-AppBuilder's own, with the URLs the lazy dropdowns load from.
        widgets = widgets or {}
        remote = self.remote_search_columns()
        widgets["search"] = self.search_widget(
            route_base=self.route_base,
            form=form,
            include_cols=self.search_columns,
            exclude_cols=exclude_cols or [],
            filters=self._filters,
            lazy={
                column: url_for(self.endpoint + ".searchoptions", column=column)
                for column in self.lazy_search_columns()
            },
            remote=remote,
        )
        return widgets

    def _search_options(self, column, reload=False):
        """
        Every (value, label, lowercase label) of the search dropdown for
        `column`, in the order the dropdown lists them. Kept for a minute, so
        typing in the box filters a list in memory rather than reading the
        table on each key.
        """
        key = (self.endpoint, column)
        cached = _search_options_cache.get(key)
        now = time.monotonic()
        if cached and not reload and now - cached[0] < SEARCH_OPTIONS_SECONDS:
            return cached[1]
        field = self.search_form(formdata=None)[column]
        options = []
        for choice in field.iter_choices():
            value, label = str(choice[0]), str(choice[1])
            options.append((value, label, label.lower()))
        _search_options_cache[key] = (now, options)
        return options

    @expose("/searchoptions/<column>/")
    @has_access
    @permission_name("list")
    def searchoptions(self, column):
        """
        The search form's dropdown for `column`. A column that is typed into
        gets Select2's AJAX JSON: `q` (substring of the label) and `page`
        (from 1; 50 a page), or `ids` for the labels of the values already
        chosen. Any other lazy column gets the <select> with every option.
        """
        if column in self.remote_search_columns():
            return self._remote_search_options(column)
        if column not in self.lazy_search_columns():
            abort(404)
        return str(self.search_form.refresh()[column]())

    def _remote_search_options(self, column):
        ids = request.args.getlist("ids")
        if ids:
            options = self._search_options(column)
            labels = {value: label for value, label, _ in options}
            if any(value not in labels for value in ids):
                # Added since the list was kept.
                labels = {
                    value: label
                    for value, label, _ in self._search_options(column, reload=True)
                }
            return jsonify(
                results=[
                    {"id": value, "text": labels[value]}
                    for value in ids
                    if value in labels
                ],
                pagination={"more": False},
            )
        query = (request.args.get("q") or "").strip().lower()
        try:
            page = max(int(request.args.get("page", 1)), 1)
        except ValueError:
            page = 1
        matches = [
            option for option in self._search_options(column) if query in option[2]
        ]
        start = (page - 1) * SEARCH_PAGE_SIZE
        end = start + SEARCH_PAGE_SIZE
        return jsonify(
            results=[
                {"id": value, "text": label} for value, label, _ in matches[start:end]
            ],
            pagination={"more": end < len(matches)},
        )

    list_template = "crud/list.html"
    edit_template = "crud/edit.html"
    add_template = "crud/add.html"
    show_template = "crud/show.html"

    def list_url_came_from(self, kind=None, fallback=None):
        """
        The list this view, or a view built on it, was last opened at in this
        session, with its filters and page, as a relative URL; the plain list if there is none.

        Flask-AppBuilder pushes every list and Show page it renders onto a
        short per-session history. get_redirect() isn't used because it
        returns the entry below the newest, which is the list only for one
        Show page: with Show open in two tabs it is the other Show. So this
        looks back through the history for this view's own list (`kind`, if
        given, is a view class whose lists count instead, and `fallback` the
        endpoint of the list to use when there is none). Only the
        path and query are kept, so it can never leave the site.
        """
        from urllib.parse import urlsplit

        kind = kind or type(self)
        plain = url_for((fallback or self.endpoint) + ".list")
        # A page like Ship This is reached by a link to the plain view, even
        # from a view built on it (Orders to Ship), so those lists count too.
        lists = {plain}
        for other in self.appbuilder.baseviews:
            if isinstance(other, kind) and hasattr(other, "list"):
                lists.add(url_for(other.endpoint + ".list"))
        for url in reversed(session.get("page_history") or []):
            if not isinstance(url, str):
                continue
            parts = urlsplit(url)
            if parts.path in lists:
                return parts.path + ("?" + parts.query if parts.query else "")
        return plain

    def back_to_list(self):
        """Redirect to the list the owner came from: for the last step on an item."""
        return redirect(self.list_url_came_from())

    def _init_forms(self):
        super()._init_forms()
        from fbc.core.widgets import InputModeTextWidget

        for form in (self.add_form, self.edit_form):
            for column, mode in self.input_modes.items():
                field = getattr(form, column, None)
                # An UnboundField, until the form is made; its widget is
                # what renders the input.
                if field is not None and "widget" in getattr(field, "kwargs", {}):
                    field.kwargs["widget"] = InputModeTextWidget(mode)

    def _init_properties(self):
        """
        Makes every view searchable by its primary key. Flask-AppBuilder
        leaves primary keys out of the default search, and views that list
        their own search_columns mostly forgot the id. An integer id also
        gets FilterIdMatches, so a range like 100-200 works.
        """
        self.datamodel = nulls_last(self.datamodel)
        super()._init_properties()
        self.order_columns = list(self.order_columns) + [
            c for c in self.sort_by if c in self.list_columns
        ]
        pk = self.datamodel.get_pk_name()
        if not isinstance(pk, str) or pk not in self.datamodel.list_columns:
            return
        if pk not in self.search_columns:
            self.search_columns = [pk] + list(self.search_columns)
            self._filters = self.datamodel.get_filters(self.search_columns)
        if self.datamodel.is_integer(pk):
            # The tables hold filter instances, not classes.
            mine = FilterIdMatches(pk, self.datamodel)
            for table in (self._filters._search_filters, self._filters._all_filters):
                table[pk] = [mine] + [
                    f for f in table[pk] if not isinstance(f, FilterIdMatches)
                ]


class FilterIdMatches(BaseFilter):
    """
    Matches an integer id typed as "42", a range "100-200", or a
    comma-separated mix of both ("5, 100-200"). Anything that doesn't parse
    matches nothing, the same as Flask-AppBuilder's own integer filters.
    """

    name = "Matches id"
    arg_name = "idm"

    @staticmethod
    def parse(text):
        """Returns [(low, high), ...], or None if the text isn't valid."""
        spans = []
        for part in str(text).split(","):
            bounds = [b.strip() for b in part.split("-")]
            if len(bounds) > 2 or not all(b.isdigit() for b in bounds):
                return None
            low, high = int(bounds[0]), int(bounds[-1])
            spans.append((min(low, high), max(low, high)))
        return spans

    def apply(self, query, value):
        query, field = get_field_setup_query(query, self.model, self.column_name)
        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        spans = self.parse(value)
        if not spans:
            return query.filter(False)
        return query.filter(
            or_(
                *[
                    field == low if low == high else field.between(low, high)
                    for low, high in spans
                ]
            )
        )
