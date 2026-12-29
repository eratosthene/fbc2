# Developing fbc

How to work on the app: run it on this machine, test it, and try it against
a copy of live data. For the live server, see
[Running fbc in production](production.md).

## How `fbc/` is laid out

`fbc/__init__.py` builds the app, `models/` and `views/` hold one module per
area, and everything else is in a package by area (#157). The `flask` commands
are in `commands/`, and the menu is built by `views/menu.py`:

- `fbc/core/`: what every area uses and that knows nothing about eBay or
  Discogs. `settings.py`, `devmode.py`, `localtime.py`, `formatting.py` (price
  and percent), `forms.py` (`CustomForm`, `CustomModelView` and
  `FilterIdMatches`, the base classes for every view) and `widgets.py`.
- `fbc/ebay/`: eBay. `oauth.py` (consent, tokens) is the bottom layer, then
  `client.py` (every call to eBay's REST APIs that reads orders, see below),
  `api.py` (Trading API calls and reading their replies), `describe.py` (a
  Unit's title, description and item specifics, no network), `drafts.py`
  (an eBay Draft's item), `publish.py` (verify and publish), `pictures.py`,
  `vocab.py` (the lookup tables), `skus.py`, `insertions.py`, `tracking.py`,
  `mystery.py`, `picture_import.py` (`flask pictures-import`: copies listings'
  pictures down to their Units), `sorting.py` (sorts listings into records and Other Items by
  eBay category), `finances.py` (an order's transactions, fees and earnings from
  the Finances API), and `listings.py` and `orders.py` (saving the listings and
  orders a sync reads from eBay). Each module refers to the others by module name
  (`oauth.oauth_token()`), not by importing the function, so a test patches
  `fbc.ebay.oauth.oauth_token` once and every caller sees it.
- `fbc/discogs/`: Discogs. `client.py` is every call to Discogs. `identify.py`
  searches and ranks for Identify Record, `collect.py` adds a release to the
  collection, `saving.py` saves the listings, releases and instances a sync or
  Identify reads, `listing.py` is List on Discogs, `removal.py` takes a shipped
  Unit's copy out of the collection, `naming.py` names a Unit from a release
  (models import it, so it loads nothing from `fbc`) and `samples.py` is the dev
  mode sample data. Modules refer to each other by module name, as in `ebay/`.
- `fbc/sync/`: syncing. `state.py` runs a sync in a thread and keeps its state
  in job files, `jobs.py` is what each sync does (the buttons and `flask sync`
  call the same functions), `ending.py` ends a Unit's listing on one
  marketplace when it sells on the other (both orders syncs call it last; it
  keeps each try as a `ListingEnd`, and only logs in dev mode), `scheduler.py`
  is `flask scheduler`, and `notes.py` is the "last synced" note on a list. A sync's state module is imported as
  `state` (`from fbc.sync import state`).
- `fbc/commands/`: the `flask` commands, the top layer. `data.py` is
  `setup-db` and the data fixes and backfills, `syncing.py` is the `sync` group
  (with `_run_sync`) and `scheduler`, and `listings.py` changes live eBay
  listings. `register.py`'s `register(app)` attaches every command to
  `app.cli`; `fbc/__init__.py` calls it. A new command goes in one of these
  modules and in that list, and `tests/test_commands.py` has the names. A
  command that needs no views is also added to `SKIP_VIEWS_COMMANDS` in
  `fbc/__init__.py`.
- `fbc/pictures/`: a Unit's pictures, kept for every marketplace (#140). The
  Unit's Pictures page is `views/pictures.py`; it and the eBay Draft page share
  `templates/pictures/upload_form.html` and `store.add_files`.
  `images.py` is Pillow only: it straightens, rotates and shrinks, and knows
  nothing of the disk or the database. `store.py` keeps them in the
  `PICTURES_DIR` folder, one folder per Unit, and in the `UnitPicture` rows.
  It sits beside `ebay/` and `discogs/`. `ebay/pictures.py`'s
  `ensure_uploaded` sends the working copies eBay doesn't have yet, and caches
  the address on the row (`ebay_url`, `ebay_uploaded_at`); `ebay/publish.py` calls
  it before every Check with eBay and Publish. `store.py` imports its model
  inside a function: it is reached while `fbc` is importing, and a model whose
  foreign key names `unit` can't load before the others.
- `fbc/sales/`: what the owner does with stock and sales, using both eBay and
  Discogs. `ship.py` is Ship This (eBay orders, and Discogs orders in `discogs_*`
  functions), `stock.py` is the supplies it takes out of
  the Supply List, `combine.py` combines receipts, `archive.py`, `finance.py`
  (Purchase Lot money), `pricing.py` (what to ask), `tasks.py`, `index.py`
  and `cards.py` (the home page), and `widgets.py` (the Supplies Used field).
- `fbc/views/`: one module per area, and `menu.py`, whose
  `register_views(app, appbuilder)` adds every view and menu entry, in menu
  order. `fbc/__init__.py` calls it unless views are skipped.

The packages sit in layers, lowest first: `core`, `models`, `ebay`,
`discogs` and `pictures`, `sync`, `sales`, `views`, then `commands`. A module only imports from its own
layer or lower, and within a layer the modules don't import each other in a
circle. Package `__init__.py` files are empty, so importing one module never
imports its neighbours. `models/` may import `core/` and modules that import
nothing from `fbc` when they load (`discogs/naming.py`, `ebay/tracking.py`).
Nothing below the top level imports `app` from `fbc`: it reads the app's
settings through Flask's `current_app`, so it needs an app context (a request,
a `flask` command, or the one a sync thread is given). `db` may still be
imported.

`tests/test_layers.py` checks all of this, so an import that goes the wrong
way fails the suite, with no exceptions.

**Where new code goes.** Something that calls eBay is in `ebay/`, and
something that calls Discogs is in `discogs/`; a new call to Discogs goes in
`discogs/client.py` (see [Calling Discogs](#calling-discogs)). A new sync is a
function in `sync/jobs.py`. A screen or report that uses both eBay and Discogs
data is in `sales/`. A form field, filter or helper that doesn't know about
either is in `core/`. A new table is a module in `models/`, with its screens
in `views/`.

## The Reports' charts

The charts are Chart.js 4.4.7, kept in `fbc/static/js/` (with its licence), so
they work offline on the LAN. A report's function in `fbc/sales/reports.py`
returns each chart's data as `{labels, unit, series: [{label, kind, data}]}`
(kind is `bar`, `line` or `baseline`), a template draws it with the `draw`
macro in `reports/_macros.html`, and `report-charts.js` does the styling. To
update Chart.js, replace the two files and look at each chart in a browser.

## Setting up

The app reads its settings from `config.py`, which isn't in git. Copy
`config.py.tpl` to start one; [Setting up](production.md#setting-up) says
what goes in it. A worktree has none, so link the main checkout's:

```bash
ln -s "$(git rev-parse --git-common-dir)/../config.py" .
```

- Install the dependencies (including the dev ones) from `Pipfile.lock`:

  ```bash
  pipenv install --dev
  ```

- Install the git hooks, once per clone. They run Ruff, mdformat and the
  file checks on every commit, and the test suite before every push:

  ```bash
  pre-commit install
  ```

- To run the app on this machine, with Flask's reloading dev server and the
  database in `config.py`, then open http://127.0.0.1:5556:

  ```bash
  dev-scripts/run-local.sh
  ```

  `-H` picks the address to listen on (a LAN address, or `0.0.0.0`, to
  reach it from other machines) and `-p` the port; `FBC_HOST` and
  `FBC_PORT` do the same. Its port isn't 5555, so it can run alongside the
  Docker setup below.

- Run the tests:

  ```bash
  pipenv run pytest -n auto
  ```

  `-n auto` runs them in parallel, one worker per CPU (pytest-xdist), which is
  about three times faster. Leave it off for one test or a failure you want to
  read in order, since starting the workers costs a couple of seconds.

- After changing a model, generate a migration for it, and check it over
  before committing it. The Migrations workflow runs it against MariaDB on
  the PR, and checks the result matches the models:

  ```bash
  pipenv run flask --app fbc db migrate -m "Describe the change"
  ```

## Writing scripts

`import fbc` builds the whole web app: Flask-AppBuilder sets up its security
tables and registers every view, which is the pile of `Registering route ...`
lines. That is about 550 database queries, and it takes most of the startup
time. A script that only reads or writes the database, or calls the sync code,
doesn't need any of it.

Set `FBC_SKIP_VIEWS=1` and `import fbc` skips the views. `app`, `db`, the
models and everything outside `fbc/views/` still work; `fbc.appbuilder` and
the pages don't exist. The scripts in `scripts/` and `dev-scripts/`, and the
`combine-receipts`, `backfill-earnings` and `sync` commands, already turn it on (a
value in the environment, such as `FBC_SKIP_VIEWS=0`, wins). A new script
sets it before importing `fbc`:

```python
os.environ.setdefault("FBC_SKIP_VIEWS", "1")
from fbc import app, db
```

A new `flask` command that doesn't need the views goes in
`SKIP_VIEWS_COMMANDS` in `fbc/__init__.py`; it can't set the variable itself,
as the app is imported first.

Timings, in dev mode on a Mac against SQLite, with extra delay per query to
stand in for a database over a network:

| Delay per query | Full import | `FBC_SKIP_VIEWS=1` |
| --------------- | ----------- | ------------------ |
| none            | 0.6 s       | 0.3 s              |
| 1 ms            | 1.5 s       | 0.3 s              |
| 3 ms            | 3.2 s       | 0.3 s              |

So the saving is the queries: more on the live server's MariaDB than here.
What is left is importing Flask, SQLAlchemy and Flask-AppBuilder.

Leave it off for the web server, `flask setup-db` (it refuses; it needs
Flask-AppBuilder's tables) or `flask db migrate` (it needs them to compare).
New command-line jobs, such as sync commands and `flask set-listing-skus`,
should use it: take `app` and `db` from `fbc`, and don't touch
`appbuilder`. A script that needs the web app, such as a test client, leaves
it off.

## Running the syncs from the command line

Each sync the Sync buttons run has a `flask sync` command. The command and
the button call the same function in `fbc/sync/jobs.py`, so they do the same
thing. A new sync goes there too, with a command beside the others in
`fbc/__init__.py`.

| Command                            | Button                                                                          |
| ---------------------------------- | ------------------------------------------------------------------------------- |
| `flask sync discogs`               | Sync Discogs                                                                    |
| `flask sync discogs-listings`      | Sync on the Discogs Listings list (reads the Marketplace inventory)             |
| `flask sync discogs-orders`        | Sync on the Discogs Orders list (reads the Marketplace orders)                  |
| `flask sync discogs-orders --deep` | Deep Sync on that list: every order, not the last 30 days                       |
| `flask sync ebay-listings`         | Sync eBay listings                                                              |
| `flask sync ebay-views`            | Sync views on the eBay Listings list (reads Sell Analytics; read only)          |
| `flask sync ebay-orders`           | Sync eBay orders (adds new orders, and checks ones without items or tracking)   |
| `flask sync ebay-orders --update`  | Sync eBay orders with `?doupdate=True`, which also refreshes the orders fbc has |
| `flask sync ebay-orders --deep`    | Deep sync, looking back 88 days, not 10                                         |

```bash
pipenv run flask --app fbc sync ebay-orders --deep
```

The command prints the log lines the button's window shows, and exits 1 if
the sync failed, logged an error and carried on (some syncs do, such as eBay
not being connected), or couldn't start. It couldn't start when the same sync
is already running, from a button or another command, even in another
process: a command and a button for the same sync never run together. The
two order syncs count as one sync, so `ebay-orders` and
`ebay-orders --deep` also keep out of each other's way. A command's job shows
up to the Sync buttons the same way, so a button pressed meanwhile joins its
log.

The job files (`fbc/sync/state.py`) are in `SYNC_JOB_FOLDER`, which defaults to a
folder in the system temp folder. A command and the web server have to use the
same folder to see each other, so run commands in the same container as the
web server.

Each sync records when it last finished successfully: `discogs`,
`discogs-listings`, `discogs-orders` (either Discogs order sync), `ebay-orders` (either eBay order sync) and `ebay-listings`, in the `sync_record`
table. `sync.last_finished(name)` reads it. A sync that fails records
nothing.

In dev mode a command logs "Dev Mode is turned on, external syncing
disabled" and finishes without reaching eBay or Discogs, as the buttons do.
The commands skip view registration (see Writing scripts), so they start in
about a second.

## The scheduler and the tasks lists

`flask scheduler` (`fbc/sync/scheduler.py`) runs the syncs on intervals. It's a
Flask command rather than cron or a shell loop because it reuses the app's
settings and dev mode check, runs the same jobs as the buttons (`fbc/sync/jobs.py`)
and logs to the container's output. `docker/docker-entrypoint.sh` starts it in
the background, next to gunicorn, only when the container is running gunicorn:
the jobs' lock is in that container's job files and PIDs. The entrypoint
starts it again 30 seconds after a crash. The scheduler exits 0 when it's off,
which ends that loop.

Every minute it asks `sync.last_finished` what is due. A sync is due when it
has never finished, or finished more than its interval ago, so a sync run by
hand counts. Each runs in the scheduler's process, one at a time, orders
first. A sync that is already running (`sync.Busy`) is skipped until the next
minute. A sync that failed records nothing, so the scheduler remembers the
failure in memory and waits `SCHEDULER_RETRY_MINUTES` before trying it again.
The scheduler runs `ebay-orders` without `--update`; refreshing old orders
stays a manual job.

The settings are in `config.py.tpl`: `SCHEDULER` (`False` turns it off), and
`SCHEDULER_EBAY_ORDERS_MINUTES`, `SCHEDULER_EBAY_LISTINGS_MINUTES`,
`SCHEDULER_DISCOGS_MINUTES`, `SCHEDULER_DISCOGS_LISTINGS_MINUTES`,
`SCHEDULER_DISCOGS_ORDERS_MINUTES` and `SCHEDULER_RETRY_MINUTES`. In dev mode it logs
that scheduled syncs are off and exits, so it never reaches eBay or Discogs,
and `docker/compose.dev.yml` runs `flask run`, so it doesn't start one at all.
To try it by hand, run `flask scheduler` with a short interval in a throwaway
setup; with `FBC_DEV_MODE=1` it does nothing.

The Tasks menu and the home page's To do banner (`fbc/sales/tasks.py`) have no table
of their own: each task is a query that stops matching once the work is done.
The lists are the existing ones with a filter (`fbc/views/tasks.py`), and eBay
Drafts to List (eBay) and Drafts to List (Discogs) are filter links on the eBay Drafts and Discogs Listings lists. `fbc/sales/tasks.py` says
what each one means. A new kind of task is a new function there, a view or
filter link, and a count for the banner.

## The home page's cards

Under the alerts (the To do banner and the others, which aren't cards), the home
page is a list of cards. `fbc/sales/cards.py` has `CARDS`, in the default
order; `index.html` loops over the ones `page_context()` gives it. A `Card` has
a key, a title, a template piece in `fbc/templates/home/` (which reads its
figures as `f`), a function that works out the figures, and, if a sync fills
it, `sync` (a view endpoint) with `sync_label` and `sync_why`. When its
`empty(figures)` is true the card shows "No data yet", with a link to the sync,
or nothing at all with `hide_when_empty`.

The page doesn't work the cards' figures out (#314: on the live server that was
most of two seconds before anything drew). `MyIndexView.index` renders the
alerts and a placeholder for each card the user's layout shows, in their order,
and `fbc/static/js/home-cards.js` then asks `/homecards?cards=key,key`
(`MyIndexView.homecards`, `@has_access`, so it is the permission
`can_homecards`) for the cards' HTML and puts each in its placeholder. The
answer is `home/fragment.html`: a `div data-card=key` for each card, holding
`home/card_content.html` (the title, and "No data yet" or the card's piece).
`data-visible="0"` tells the script to remove the card, which is how
`hide_when_empty` works now. It is sent `Cache-Control: no-store`, and the
service worker (`pwa/service-worker.js`) only answers static files and pages,
so a card is never a cached copy. A card that fails shows "Couldn't load, tap
to retry"; a tap asks for its group again. With JavaScript off a card says so.

Not one request per card: each card's `group` says which request it goes in,
and the script makes one request for each group, side by side, each with its
own `Shared`. Stock, Profit & Breakeven and Money read the Units (`units`);
Year to date and Sales by marketplace read the Sales Receipts (`receipts`);
Listings and Other Items are cheap (`light`). Put a new card in the group whose
figures it reads. Year to date also loads the Units, which the `units` request
loads too, so they are loaded twice, once in each request, side by side.
`home_context()` and `home_totals()` still work every figure out in one go, for
reports and tests. In tests, `tests/home_page.py`'s `home_html(client)` is the
page followed by every card's fragment.

To add a card: write the piece, the figures function and the `Card` entry. A
card's figures are only worked out when it is shown. Figures that several
cards read go through `Shared`: write a function that takes the `Shared` and
call it with `shared.get(fn)`, so one page works it out once (see `inventory`,
`money` and `all_time`). `tests/test_home_cards.py` checks the order, that a
hidden card does no work, and that the page and its fragments together do no
more queries than before.

### Timing a slow page

`fbc/core/timing.py` says where a request's time goes (#314). Wrap work in
`with timing.piece("name"):`; the home page already times its task counts, its
layout, each card (`card_<key>`) and each `Shared` figure (`shared_<name>`). A
card's time includes the shared figures it was the first to need, so read the
`shared_` lines for the real cost. The timers always run, and the home page
writes one log line (`fbc.timing`, at INFO) with the pieces, slowest first, and
whether this was the first request of its worker. The cards come in their own
requests, so each `/homecards` request writes a line too, with its cards'
pieces and a `cards=` note: the home page's line is the quick shell, and the
cards' lines are where the time is.

Every request also counts and times the statements it sends to the database
(`queries=` and `db=` in the log line, with the three slowest statements as
`slow_query=`; table names only, no values), the page's template (`render`)
and Ship This's wait on eBay (`ebay_finances`). Time that is none of these is
the framework's own work. Any request slower than a second (`SLOW_MS`) is
logged, not only the home page. If `db` is most of a page's time, look at the
statements; if `queries` is large but each is fast, the cost is the round trip
to the database server, so fewer queries is the fix.

With `SHOW_TIMING = True` in `config.py` (or in Dev Mode) each response also
has a `Server-Timing` header, and every page's footer says where a load went:
the first byte's wait split into the server, the service worker waking up and
the network, then how long the page took to finish, the number of Units and
Sales Receipts, and the slowest pieces. On the home page the footer is worked
out again as each group of cards arrives, and adds when the last card came in
(from the start of the page's request) and, for each card request, its server
time and its time in the browser. A cold open of the installed app and a
tap on Home can then be compared. The time is mostly in the sums over every Unit
and Sales Receipt, so it grows with the data: time it on a copy of the live
data (`compose.dev.yml`, "A copy of live data"), not on a few fake records, and
never turn `SHOW_TIMING` on for a copy that holds live data on the internet.

### Per-user layouts

A user's layout is a row of `home_layout` (`fbc/models/home.py`): `user_id`
(unique, a foreign key to `ab_user.id`) and `layout` JSON, `{"order": [every card key], "hidden": [keys]}`. No row means the default order from `CARDS`;
Reset to default deletes the row. `fbc/sales/layout.py` reads and writes it:
`resolve` drops keys that are no longer cards and puts a card the layout has
never seen after the card before it in the default order, visible. `home_context( user_id=...)` takes the layout's visible cards and works out only those.

Customize mode is `/?customize=1`, rendered by the server, so out of it the page
has no handles or buttons. `MyIndexView` has four POST routes that take JSON and
change only `g.user`'s row: `/layout/order` (`{"order": [visible keys in the new order]}`; the cards take the places those cards had), `/layout/hide/<key>`,
`/layout/show/<key>` and `/layout/reset`. Every key is checked against the
registry (400 if not). Each is a permission (`can_layoutorder`, `can_layouthide`,
`can_layoutshow`, `can_layoutreset`; see Signing in). The script is
`fbc/static/js/home-layout.js`; it sends the CSRF token in `X-CSRFToken`.

Dragging uses SortableJS 1.15.7 (MIT), `fbc/static/js/Sortable.min.js` with its
licence beside it as `Sortable.LICENSE.md`. It is `Sortable.min.js` from the
`sortablejs@1.15.7` package on npm (published 2026-02-11), unchanged, and is
served from the app, not a CDN, so it works offline. To update it, take a
release at least two weeks old from npm, replace both files, update this
paragraph, and try drag, hide, show and reset in a browser, with touch.

## Signing in

Every page needs signing in, the home page and the Sync buttons' routes
included (`MyIndexView` in `fbc/sales/index.py`, whose routes use `has_access`;
Flask-AppBuilder's own home page is public). Signed out, they redirect to the
login page and start nothing. Each route is a permission on `MyIndexView`
(`can_index`, `can_syncdiscogs`, `can_syncdiscogslistings`,
`can_syncdiscogsorders`, `can_syncdiscogsordersdeep`,
`can_syncebaylistings`, `can_syncebayorders`, `can_syncebayordersdeep`,
`can_syncjob`, `can_calibrateinsertions`, `can_layoutorder`, `can_layouthide`,
`can_layoutshow`, `can_layoutreset`, `can_homecards`). Admin gets them on the next start;
give them to any other role that needs the home page or the buttons. In tests,
`tests/auth.py`'s `signed_in_client()` is an Admin's client.

## Calling Discogs

`fbc/discogs/client.py` is the only module that imports `python3-discogs-client`, and
every call fbc makes to Discogs is a function or an `Account` method in it:
`release()`, `master()`, `search()`, `account().collection_items()`,
`account().create_listing()` and so on. They take plain values and return the
JSON Discogs sent, as dicts and lists, so nothing else in fbc sees the
library's objects. Errors come out as `discogs.ApiError` (with `status_code`,
and `refused` and `rate_limited` for the common cases), and a list that wasn't
read in full as `discogs.IncompleteRead`. Anything else, such as a timeout, is
passed on as it is.

To call Discogs from new code, add a function there, with a test in
`tests/test_discogs_seam.py`, which fakes the library and checks what is sent.
Every other test fakes `fbc.discogs.client` itself with `tests/fake_discogs.py`
(`FakeDiscogs` and `FakeAccount`), so a test never knows which library is
behind it. That also makes it a single place to change if fbc ever moves to
another library.

## The Discogs Marketplace

Notes for selling on Discogs (issue #63), found while building the Discogs
listings sync. They come from the `discogs_client` 2.10 source and a mirror of
Discogs's Marketplace OpenAPI spec
(`artifacts.apis.io/discogs/openapi/discogs-marketplace-api-openapi.yml`).
The official docs (`discogs.com/developers`) refuse automated requests, and
nothing here was run against Discogs, so check anything that matters against
a real response before building on it.

**Pictures.** A listing can't have pictures set through the API. The listing
fields to create or edit are release, condition, sleeve condition, price,
comments, allow offers, status, external ID, location, weight and format
quantity. There is no photo field, and no endpoint for one among the
Marketplace operations. The website's Add Photos button on a seller's item has
no API behind it. Pictures for a Discogs listing are added by hand on the
site, so a local copy of a Unit's pictures (#140) can't be pushed to Discogs.

**Inventory.** `GET /users/{username}/inventory`, which is
`Account.inventory()` in `fbc/discogs/client.py`. It returns `pagination` and `listings`.
The `status` filter defaults to **For Sale**, so Drafts and Expired items don't
come back unless it's asked for. Its values are For Sale, All, Draft, Expired,
Sold, Violation, Suspended and Deleted. (The sync asks for All.) It pages from
page 1, up to 100 a page, and `pagination.items` is the item count (the read
fails with `IncompleteRead` if fewer items come back). It sorts by listed, price, item, artist, label, catno, audio, status or location.
Someone other than the owner sees only For Sale items.

**Listings.** A listing's JSON has `id` (a big number), `status`, `price`
(`value` and `currency`), `condition`, `sleeve_condition`, `posted`
(ISO 8601 with a zone), `uri`, `release` (`id` and a `description` like
"Artist - Title"), `comments`, `allow_offers`, `ships_from`, `weight` (grams),
`format_quantity`, `external_id` and `location`. The release can be one that
isn't in your collection. Only For Sale, Draft and Expired listings can be
edited; others can only be deleted. A new listing's status is For Sale or
Draft.

**`external_id` and `location`.** Both are free text set by the seller. The
spec describes `external_id` as the seller's private comments, which is where
Discogs shows it, so someone can type over it by hand. fbc will write
`fbc-<Unit ID>` there, the same as eBay's SKU (`skus.sku`,
`skus.unit_id_from_sku`), and treat anything else as "no Unit". `location`
is the Storage Box's place for the Unit.

**Fees and earnings.** `client.fee_for(price)` gives Discogs's selling fee
for a price (`GET /marketplace/fee/{price}`, as a `Price`). An order has `fee`
(Discogs's fee), `total`, `shipping`, `items`, `status`, `next_status`,
`created`, `last_activity`, `buyer`, `additional_instructions` and messages.
Nothing in it says what payment processing took, so Net Sold from a Discogs
order is the total less that fee, and the payment fee has to be typed in or
left out. Order statuses are New Order, Buyer Contacted, Invoice Sent, Payment
Pending, Payment Received, In Progress, Shipped, Refund Sent and Cancelled.

**What the sync does.** `syncjobs.sync_discogs_listings` reads the whole
inventory (checking it got as many items as `len(inventory)` says), saves each
as a `DiscogsListing` (`saving.save_discogs_listing`), links it to its Unit by
`external_id` if the Unit exists, and then marks every listing not in that read
as ended (`saving.mark_ended_discogs_listings`). A listing whose status is Sold,
Deleted, Violation or Suspended is ended too (`saving.DISCOGS_ENDED_STATUSES`):
Discogs lets only For Sale, Draft and Expired listings be edited. It only
reads, and it goes through `fbc/discogs/client.py`, so dev mode stops it. The `sync_record` name is `discogs-listings`. There's no Task for it
yet.

**Orders.** `sync_discogs_orders` reads `GET /marketplace/orders` through
`Account.orders` (every page, 100 a page, newest first, checked against
Discogs's count; `created_after` limits it to the last 30 days unless the sync
is deep) and saves each with `saving.save_discogs_order` as a `DiscogsOrder` and
its `DiscogsOrderItem`s. An order's fields are rewritten on every sync, since its
status moves on; its items are written once. An item's `unit_id` comes from its
listing's. Money is stored in the order's currency (`fee`, `total`, `shipping`).
The name is `discogs-orders` in `sync_record`, one job for both the plain and
deep syncs. Nothing writes to Discogs. Not built yet, for slice 4: Ship This,
Sales Receipts, the home page, and ending the other marketplace's listing.

**Listing a Unit.** `fbc/discogs/listing.py` holds the only writes to Discogs's
Marketplace, and `DiscogsListingModelView` (`from_unit`, `make_for_sale`) has
the pages. `discogs_client` 2.10 does have `identity().inventory.add_listing(...)`, but it
throws away Discogs's answer, so the new listing's ID is lost. fbc needs the
ID to save the row, so `Account.create_listing` posts to
`/marketplace/listings` with the library's private `_post`, which returns it,
as `Account.add_to_collection` does for the collection. Only `fbc/discogs/client.py`
does that, so a library that returns the ID would be a change there. The POST
fields are `release_id`,
`condition`, `sleeve_condition`, `price`, `comments`, `allow_offers`, `status`,
`external_id`, `location` and `weight` (grams), and it answers `listing_id`.
Like the rest of the notes above, this comes from the spec, and wasn't run
against Discogs, so check it on the first real Draft. Notes:

- A Draft first, then `make_for_sale`, which reads the listing, checks it's
  still a Draft and POSTs `release_id`, `condition`, `price` and
  `status: For Sale` to `/marketplace/listings/{id}` (the edit call wants the
  first three again).
- Every write goes through `fbc/discogs/client.py`, which raises in dev mode, and
  the views check `devmode.on()` first as well.
- After a create, the row is saved from what was posted
  (`saving.save_discogs_listing`, the same function the sync uses), so a later
  sync updates it by `listing_id`. `external_id` is `skus.sku(unit.id)` and
  is read back with `skus.unit_id_from_sku`, as for eBay.
- A 4xx from Discogs (not 429) is a refusal: nothing is saved. A timeout, a
  dropped connection, a 5xx or an answer with no `listing_id` raises
  `PostUncertain`. The create always reads the newest `RECENT_ITEMS` items of
  the inventory first (`find_existing`), so a retry adopts a listing a
  timed-out post made. An older listing is found through the database
  (`DiscogsListing.open_for`) instead.
- A Unit needs a collection instance (`discogs_instance_id`) to be listed.
- `Unit.record_grade` and `Unit.sleeve_grade` map to Discogs's condition names in
  `CONDITION_FOR_GRADE`; EX isn't mapped, because Discogs has no EX.
- `DISCOGS_SETTINGS["ALLOW_OFFERS"]` (default on) sets the form's start.
- The two new permissions (`can_from_unit`, `can_make_for_sale`) go to Admin
  on the next start; give them to any other role that needs them.
- The Discogs account's currency is assumed to be USD.

## The eBay client

eBay is retiring the Trading API in pieces (#287). The Trading API's
`GetOrders` goes on 2027-06-30, so the orders sync reads orders from the
Fulfillment API instead (`GET /sell/fulfillment/v1/order`, and
`/order/{id}/shipping_fulfillment` for tracking), with the
`sell.fulfillment.readonly` scope.

`fbc/ebay/client.py` is the one module that makes these calls. It knows the
addresses, headers and paging, takes its token from `oauth.oauth_token` (so dev
mode refuses it) and raises `EbayError` for a failure, or `OAuthError` when fbc
isn't connected. It returns eBay's JSON as plain dicts and lists, and does
nothing else; `orders.py` reads them (`from_ebay`) and saves them. Keep it that
way: nothing else should import `requests` for these calls or know eBay's
addresses, so that moving to an eBay SDK, if one comes, changes only this
module. If it starts to model eBay's data, adopt a library instead. Tests of
anything that reads orders fake `fbc.ebay.client`; `tests/test_ebay_orders.py`
is the one that fakes `requests`, to check the client itself.

What the sync keeps from an order: only paid orders that weren't cancelled
(`is_sale`); the subtotal less any price discount, and shipping as delivery
cost less any delivery discount; and for each line item its listing (`legacyItemId`) and the price of
one unit (eBay gives the line's whole cost). Order IDs are eBay's `orderId`,
the same ID the Finances API uses.

The business policies on the Shipping & Returns page (`api.seller_profiles`)
come from the Account API (`GET /sell/account/v1/fulfillment_policy`,
`return_policy` and `payment_policy`, with `sell.account.readonly`) through
`client.get_business_policies`, replacing `GetUserPreferences`.

The calls still on the Trading API (listings) are listed in #287.

## Shipment tracking

`fbc/ebay/tracking.py` reads each order's carrier and tracking number from the
order's shipping fulfillments (the Fulfillment API's
`shipmentTrackingNumber` and `shippingCarrierCode`) and links to the
carrier's page. It doesn't ask for tracking progress: eBay
doesn't give it, and a carrier's API would. USPS's Tracking API was tried and
dropped, because it needs a credit card on file with USPS; the
[Tracking 3.2 spec](https://developers.usps.com/sites/default/files/apidoc_specs/tracking-v3r2_7.yaml)
is `POST /tracking/v3r2/tracking` with a list of tracking numbers, if that
changes. Any such client would keep its state on `EbayOrder` and go through
`fbc/core/devmode.py`'s guards.

## Active listings and free insertions

`EbayListing.ended` and `end_time` are set only by the listings sync, through
`listings.mark_ended_listings`, after `api.fetch_active_items` has read the
whole active list (it raises unless every page came back and the items match
eBay's `TotalNumberOfEntries`, and a failed sync records nothing).
`sync.record_finished` and `sync.last_finished` keep when a sync last
finished in the `sync_record` table, by name; the listings sync's is
`sync.LISTINGS_SYNC`. Unlike the job files, it lasts.

`fbc/ebay/insertions.py` holds the free-insertions maths in one place, with its
assumptions in the docstring (Pacific calendar month, a renewal each month on the start's Pacific day and time, with
`EbayListing.renews_at` (the listings sync sets it from eBay's `TimeLeft`) winning when it falls in the month, ended
listings counted up to `end_time`). Change them there and in
`tests/test_insertions.py`. Pacific time is worked out by hand there, on
purpose: it must not change with the `TIMEZONE` setting.

## Times

fbc stores naive UTC. `fbc/core/localtime.py` turns that into the `TIMEZONE`
setting's zone (`America/Chicago` by default) for display, in one format:
`2026-11-13 5:45 PM`, or `2026-11-13` for a date. Use it for anything new that
shows a time:

- templates: `{{ value | localtime }}` and `{{ value | localdate }}`;
- a view's DateTime columns: `formatters_columns = localtime.formatters("col")`;
- a form field on a UTC column: `fbc.core.widgets.LocalDateTimeField`, which shows
  local time and saves UTC;
- code: `localtime.fmt_datetime` and `localtime.fmt_date`.

Don't use it for a `Date` column the owner types. It also sets the log
timestamps. The image has `tzdata` (`apk add`, in `docker/Dockerfile`), as
Alpine has none; tests call `localtime.set_zone("America/Chicago")` so they
don't depend on the machine's zone.

`insertions.calibrate` stores the eBay app's number as an adjustment in
`insertion_calibration`, one row per month keyed by the month's start, so a
new month ignores last month's row. `count_insertions` adds it to `used`.

Nothing here reaches eBay except the listings sync, which dev mode skips like
the other syncs. There is no quick count refresh on the home page: the page
only reads the database.

## Testing with Docker

`docker/compose.dev.yml` runs the app from this checkout's code, with
Flask's reloading dev server, against its own MariaDB 10.11 like the live
server's. It works the same on a Mac as on Linux; the image it builds is for
the machine it runs on, so build the live server's image there with
`docker/build.sh`. Its `.env` and `dev-db/` are in `docker/`, next to
it, since Compose reads `.env` from the compose file's folder.

- Copy `config.py.tpl` to `config.py` if there isn't one. The app uses it
  for everything but the database. `FBC_CONFIG_*` overrides in
  `docker/.env` work here too.

- Logging is at DEBUG here: `dev-scripts/run-local.sh` and
  `docker/compose.dev.yml` set `LOG_LEVEL=debug`. Set `LOG_LEVEL` yourself
  (`info`, `warning`) to quiet it; live runs at INFO. The eBay library's own
  logger (`ebaysdk`) stays at WARNING unless the level is debug.

- The app runs in dev mode here, with a banner on every page saying so. It
  doesn't use the eBay and Discogs keys in `config.py` or the tokens saved
  in the database, so a copy of live data can't reach the live accounts.
  Syncs log "Dev Mode is turned on, external syncing disabled" and finish
  without doing anything, and sending pictures to eBay, Check with eBay, Publish,
  Shipping & Returns and Connect eBay/Discogs are turned off. Ship This
  records the Sales Receipt as usual, but takes Net Sold from you and only
  removes the Discogs copy from fbc. To reach the real sites on purpose, put
  `FBC_DEV_MODE=0` in `docker/.env` (and leave `DEV_MODE` out of
  `config.py`, or set it to `False`).

- Put a password for the database in `docker/.env`:

  ```bash
  echo "FBC_DEV_DB_PASSWORD=$(openssl rand -hex 16)" > docker/.env
  ```

  To use the database from `flask` on this machine as well, point
  `config.py`'s `SQLALCHEMY_DATABASE_URI` at
  `mysql+pymysql://fbc:<that password>@127.0.0.1:3307/fbc`.

- Optionally, put dumps (`.sql` or `.sql.gz`) in `docker/dev-db/`, such
  as a copy of live data (below). They are loaded the first time the database
  starts. Without one the app builds an empty database, and needs an admin
  user:

  ```bash
  docker compose -f docker/compose.dev.yml exec app flask fab create-admin
  ```

- Pictures are kept in `docker/dev-pictures/` (git ignores it), mounted at
  `/pictures`. Put `FBC_PICTURES_DIR=<a folder>` in `docker/.env` to use another.
  Running from a checkout with `dev-scripts/run-local.sh` needs `PICTURES_DIR`
  in `config.py` (see `config.py.tpl`). Dev mode doesn't stop keeping pictures,
  since that's all on this machine; `ensure_uploaded` refuses to send them to
  eBay, as Check and Publish do.

- Start it, then open http://127.0.0.1:5555:

  ```bash
  dev-scripts/compose-up.sh
  ```

  It runs in the foreground, with the logs, until Ctrl-C. With `-d` it
  starts in the background, and says how to follow the logs and stop it.

  To try it on a phone over HTTPS, see "Trying the app on a phone" below.

- To stop it and remove its containers:

  ```bash
  dev-scripts/compose-down.sh
  ```

The database is kept in the `fbc2-dev_db` volume between sessions, and
`compose-down.sh` never removes it. To start again from the dumps in
`docker/dev-db/`, empty the database and load them into it. It asks first,
since it deletes the database you had; `-y` skips that:

```bash
dev-scripts/compose-reset-db.sh
```

It drops and recreates the database inside the dev MariaDB, so the volume
stays. If the app is running, it stops it first and starts it again after.
`compose-down.sh` and `compose-reset-db.sh` only act on a compose project of
`docker/compose.dev.yml` on this machine: they refuse a remote `DOCKER_HOST`
or docker context. `-p` points them at a throwaway project instead of
`fbc2-dev`, such as `fbc2-test`.

### Trying the app on a phone

The camera, the service worker and installing to the home screen all need
HTTPS with a trusted certificate, and the dev app above is plain HTTP on
127.0.0.1, which a phone can't reach. So a second dev copy runs on the
Synology NAS, at its own address, such as
`https://fbc-dev.gribblegronk.i234.me`. It is a copy of the app and nothing
else: no live data, no phone app to install, and a real certificate, which
the NAS already has for `*.gribblegronk.i234.me`.

`docker/compose.nas-dev.yml` runs it, as the `fbc2-nasdev` project:

- Its own MariaDB 10.11 (same character set as live), on its own volume with
  no published port, filled only by the fake-data scripts (below). Never
  load a copy of live data into it, since it is on the internet.
- Dev mode is forced on, so eBay and Discogs are refused, and `docker/.env`
  can't turn it off.
- It uses `config.py.tpl` as its `config.py`: placeholders only, with the
  database and secrets from the environment. The live `config.py` isn't
  involved.
- The reloader is on and the debugger is off: Werkzeug's debugger runs code,
  and this is public.
- The app's port is bound to 127.0.0.1 on the NAS. Only DSM's reverse proxy
  reaches it, and adds HTTPS.

Set it up once:

1. On the NAS, make a new folder for it, apart from the live server's
   checkout, and clone the repository there. Mount the folder on your Mac
   (SMB) to edit it, or let a Claude session do it there. The app's code is
   mounted into the container, so edits show up on their own.

2. Make `docker/.env` in that checkout:

   ```bash
   cat > docker/.env <<EOF
   FBC_DEV_DB_PASSWORD=$(openssl rand -hex 16)
   FBC_CONFIG_SECRET_KEY=$(openssl rand -hex 32)
   FBC_CONFIG_PUBLIC_URL=https://fbc-dev.gribblegronk.i234.me
   EOF
   ```

3. Start it, and make an admin user (`PUBLIC_URL` is what the QR codes on
   price tags hold, so tags printed here point at the dev app):

   ```bash
   docker compose -f docker/compose.nas-dev.yml up -d --build
   docker compose -f docker/compose.nas-dev.yml exec app flask fab create-admin
   ```

4. In DSM, open Control Panel > Login Portal > Advanced > Reverse Proxy, and
   add a rule from `HTTPS`, `fbc-dev.gribblegronk.i234.me`, port `443` to
   `HTTP`, `localhost`, port `25555`. Then, in Control Panel > Security >
   Certificate > Settings, give that rule the `*.gribblegronk.i234.me`
   certificate. If you want the dev app closed to others, add an access
   control profile to the rule that allows only your addresses.

5. Add some fake records:

   ```bash
   docker compose -f docker/compose.nas-dev.yml exec app python dev-scripts/fake_ebay.py orders 5
   ```

   See "Fake eBay and Discogs records" below for the rest of the scripts.

Then open the address on a phone and sign in. After a change to the code,
the reloader restarts the app by itself, and edited templates show on the
next page load. Static files (JS and CSS) may need a hard refresh on the
phone. If the app doesn't pick up a change (some network mounts don't report
changes), restart it:

```bash
docker compose -f docker/compose.nas-dev.yml restart app
```

A change to `docker/.env`, or to the Dockerfile or `Pipfile.lock`, needs
`up -d --build`. To stop it, run `docker compose -f docker/compose.nas-dev.yml stop`. `down` removes its containers and keeps the database; `down -v` also
deletes the fake data, which is fine here, but use the `-f docker/compose.nas-dev.yml` every time so the live project is never named.

What a desktop browser can check, at `http://localhost:5555` from the local
dev app (which counts as secure): the manifest, the service worker and its
caching, the offline switch in the browser's developer tools, and
installability. What needs the phone: installing to the home screen, the
camera, how the iPhone behaves (Safari clears site data for an app not
opened for a while), and weak signal.

### The installable shell

`fbc/core/pwa.py` makes the site installable (#298): a manifest
(`/manifest.webmanifest`), a service worker (`/service-worker.js`, from the
template `fbc/templates/pwa/service-worker.js`) and a plain `/offline` page.
They are ordinary Flask routes, so they need no sign-in, and hold nothing from
the database. `fbc/templates/layout.html` links them on every page, and
`fbc/static/js/pwa.js` registers the worker where it works (HTTPS or
localhost) and shows the "New version" bar.

- The worker is served from the root so its scope is the whole site, and with
  `Cache-Control: no-cache` so a browser notices a new one. It caches only our
  own static files (`/static/` and `/appbuilder/static/`) and `/offline`. Every
  page comes from the network; if it can't be reached, the offline page is
  shown. Nothing else (the JSON routes, Save, syncs) is touched.
- Updates: the cache is named for the deploy id (`FBC_REVISION`, built into the
  image by CI) and every static URL gets `?v=<deploy id>`, from a `url_defaults`
  hook in `pwa.py`, so a new deploy can't mix old and new files. A new worker
  waits until someone taps the bar (it asks it to `skipWaiting`), then takes over
  and deletes the old cache. It never reloads a page by itself.
- A run with no `FBC_REVISION` (local, compose) uses `dev-<start time>`. Its
  worker gets static files from the network first, so edits show at once, and
  the cache only fills in without signal. Each restart is a new version, so
  the bar appears after one. To see the deploy behaviour (cache first), set
  `FBC_REVISION=anything` in the environment.
- The icons are in `fbc/static/img/`. `dev-scripts/make_icons.py` makes them
  from the name; to use a logo, replace the four files with ones of the same
  names and sizes (192, 512, maskable 512 and the 180 px Apple icon).

To check it in a desktop browser, open `http://localhost:5556` (localhost counts
as secure) with `dev-scripts/run-local.sh`, and use the browser's developer
tools: Application > Manifest (name, icons and the installability check),
Application > Service Workers (it should be activated, with scope `/`) and
Cache Storage (static files and `/offline`, no pages). The Network tab's
Offline switch should show the offline page when you reload. To try an update,
restart the app and reload: the bar should appear, and the page should stay
as it is until you tap it.

What needs a phone: adding it to the home screen and its full-screen look,
how the iPhone's Safari treats a home screen app (it clears site data for an
app not opened for a while), the status bar, and weak signal. Try it on the NAS
dev copy above.

### A proxy that re-signs HTTPS

Some company networks (Zscaler, for one) re-sign every HTTPS request, so
`pip install` and `apk add` fail while the image builds, with certificate
errors. To fix that in the dev image only, put the proxy's root CA in
`docker/dev-certs/` as a `.pem` or `.crt` file. On a Mac, if the CA is in the
System keychain:

```bash
security find-certificate -a -c Zscaler -p /Library/Keychains/System.keychain > docker/dev-certs/zscaler.pem
```

Copy the file into the folder; don't symlink it. The build can't follow a
symlink out of the folder, and fails with a message if it finds one. A
worktree has its own `docker/dev-certs/`, so copy it there too:
`cp <main checkout>/docker/dev-certs/zscaler.pem docker/dev-certs/`.

Then rebuild: `docker compose -f docker/compose.dev.yml build app`. The image
trusts the CA in its system store, in pip's settings and in certifi's bundle
(which `requests` uses). The files are ignored by git. `docker/build.sh` and
the CI image don't read the folder, so the live image is the same as before.

Docker pulling `python` and `mariadb` is the Docker daemon's job, not the
image's, so the CA also has to be trusted by Docker Desktop itself.

### A copy of live data

`scripts/dump_for_dev.py` makes a dump of the live database to load here,
with what's sensitive taken out:

- The eBay and Discogs tokens, Flask-AppBuilder's API keys and pending
  sign-ups, and the app's users (`ab_user`, `ab_user_role` and
  `ab_user_group`) have their tables but no rows.
- Buyers' eBay usernames on eBay orders become `buyer-1`, `buyer-2` and so
  on, each buyer keeping the same one.

Everything else is kept, roles and permissions and `alembic_version` too,
so `flask setup-db` brings it up to date when the app starts.

1. On the live server, from the repo root:

   ```bash
   scripts/dump_for_dev.py --admin-user fbc_dump
   ```

   It dumps the database the app uses, `FBC_CONFIG_SQLALCHEMY_DATABASE_URI`
   from `docker/.env` if it's there, or else `config.py`'s
   `SQLALCHEMY_DATABASE_URI`, to `fbc-dev-<date>.sql.gz`. The eBay orders, whose buyers it changes, are
   first copied into a scratch database (`fbc_dev_scrub`) on the same
   server and scrubbed there; everything else comes straight from live, in
   one snapshot taken just after. Each step says how long it took, and the
   long ones show which table they're on and how many MB they've done so
   far. The fbc user can't create databases, so `--admin-user` names a
   MariaDB user that can, and asks for its password. `-o` picks the folder to write to. It needs
   Python 3 and the MariaDB client (`mariadb` and `mariadb-dump`, or
   MariaDB's `mysql` and `mysqldump` where it only has those names), but not
   the app's packages.

   The first time, make the `fbc_dump` user it signs in as. It can do
   anything to the scratch database and nothing else, so it can't read or
   change the live one. As root on the live server (`mysql -u root -p`):

   ```sql
   CREATE USER 'fbc_dump'@'<address>' IDENTIFIED BY '<password>';
   GRANT ALL PRIVILEGES ON `fbc_dev_scrub`.* TO 'fbc_dump'@'<address>';
   ```

   `<address>` is where MariaDB sees the script connect from: the server's
   own address, when `SQLALCHEMY_DATABASE_URI` connects to it, or
   `localhost` when it uses the socket. If it's wrong, the script says
   "Access denied for user 'fbc_dump'@'…'", with the address to use.

   The live server's password policy wants mixed case, digits and a symbol,
   which `openssl rand -hex` doesn't give. This makes a password with all
   of them, using only symbols that need no quoting in the SQL above:

   ```bash
   python3 -c 'import secrets, string
   symbols = "-_.+"
   chars = string.ascii_letters + string.digits + symbols
   while True:
       p = "".join(secrets.choice(chars) for _ in range(24))
       if (any(c.islower() for c in p) and any(c.isupper() for c in p)
               and sum(c.isdigit() for c in p) >= 2 and any(c in symbols for c in p)):
           print(p)
           break'
   ```

   Before finishing, it checks the dump has every table once, no rows of the
   emptied tables, and none of the live tokens, password hashes, API keys
   and user emails, and deletes it if not.

2. Copy it into `docker/dev-db/` here, and remove any older dumps there,
   since they'd all be loaded:

   ```bash
   scp <live server>:fbc-dev-<date>.sql.gz docker/dev-db/
   ```

3. Empty the database and load the dump into it. This removes the
   database you had, and any changes made in it. Then start the app, if it
   isn't running, to bring the dump up to date:

   ```bash
   dev-scripts/compose-reset-db.sh
   dev-scripts/compose-up.sh
   ```

4. The dump has no users, so create an admin to sign in with:

   ```bash
   docker compose -f docker/compose.dev.yml exec app flask fab create-admin
   ```

The app runs in dev mode, and the dump has no tokens, so syncs and the eBay
and Discogs actions do nothing.

The Dev dump workflow runs the script on a PR that changes it, against a
MariaDB seeded with tokens, users and buyers, and checks the dump it makes.

### Fake eBay and Discogs records

The `fake_*.py` scripts in `dev-scripts/` add fake records in place of a sync from eBay
or Discogs, to try things like Ship This and Add Unit without the real sites.
They only run when `config.py` sets `ALLOW_FAKE_DATA = True` and the
database is on this machine or in `docker/compose.dev.yml`, and they aren't
in the Docker image. Run them from the repo root with `pipenv run python`,
or in the app container:

```bash
docker compose -f docker/compose.dev.yml exec app python dev-scripts/fake_ebay.py orders 5
```

- `fake_ebay.py orders N`: orders that each offer Ship This, with a listing
  and an unsold Unit of a fake Discogs release. `--items 3` puts three
  items on each order, and `--buyer someone` gives every order the same
  buyer, so Ship This offers to ship them combined.
- `fake_ebay.py listings N`: listings with an unsold Unit and no order.
- `fake_discogs.py releases N`: releases in the collection with no Units,
  each with an Add Unit link.
- `clear_fake.py`: removes every fake record, along with the Units, Sales
  Receipts and drafts made from them.

Each takes `--help`. With eBay and Discogs not connected, Ship This can't
look up the order's earnings, so enter Net Sold yourself.

## Search dropdowns that load when asked for

A list's Search form used to draw every option of every dropdown with the
page: all the eBay listings, Discogs releases and Artists, whether or not the
search was opened. Now a dropdown on a table (and any column named in a view's
`search_lazy_columns`, such as the Units' Artist) is drawn empty. When its
filter is added, `static/js/lazy-search.js` fetches the options from the
view's `searchoptions/<column>/` page and keeps whatever was selected. A
filter already applied still opens with its choice.

A new view that extends `CustomModelView` gets this for free. The page needs
the `can list` permission, like the list. `LazySearchWidget` in
`fbc/core/widgets.py` and `tests/test_lazy_search.py` have the detail.

### Big tables: search as you type

Thousands of options are slow to build and to draw, so a view lists its big
tables in `search_remote_columns` (a subset of its lazy columns; the Units'
`artist`, `discogs_release` and `ebay_listing`, a release's `artists`,
`genres`, `styles` and `discogs_instances`, and so on). Decide each column by
hand: small lists (Purchase Lots, Storage Boxes, Folders, payment methods)
stay as they are. Only Search forms do this; Add and Edit keep their dropdowns.

Such a column is drawn as an empty `<select data-remote-options="...">`, and
`lazy-search.js` makes it a Select2 box with `ajax`, 250 ms debounced. The same
`searchoptions/<column>/` page then answers with Select2 JSON,
`{"results": [{"id", "text"}], "pagination": {"more": bool}}`:

- `q` and `page` (from 1, 50 a page): `q` is a case-insensitive substring of
  the label. The order and labels are the old dropdown's, with its pinned
  entries ("No Artist", the blank `__None` of a single select) first.
- `ids` (repeatable): the labels of values already applied, so a filter in the
  address shows its name, not its id. The script asks once per row.

`CustomModelView._search_options` builds a column's whole option list from the
form field (`iter_choices`) and keeps it **per process for 60 seconds**
(`SEARCH_OPTIONS_SECONDS`); typing then filters and pages that list in Python.
The first open after a pause pays the full table load, and a row added in the
last minute shows only after it (an `ids` lookup that misses reloads, so an
applied filter always gets its label). Tests call `clear_search_options_cache`
(an autouse fixture in `tests/conftest.py`).

The rows of one column are copies of one field and so share an id, and Select2
keeps its state by id; the script gives each remote select its own id, and
rebuilds a box that Flask-AppBuilder's own `.select2()` call took down.
Submitting still sends `_flt_<n>_<column>`, so URLs and saved filters work.

Two other things keep every page to a few queries, which matters because the
live server's database is on another machine: `fbc/core/permissions.py` loads
a role's permissions once per request (the menu used to ask for each entry),
and `UnitInterface` loads a page of Units' lots, boxes, releases and listings
together. `tests/test_permissions_cache.py` and `tests/test_lazy_search.py`
count the queries.

## Number keypads on phone forms

A `CustomModelView` can set `input_modes`, a dict of column name to `"decimal"`
or `"numeric"`. Those fields get `inputmode` on their text input, so a phone
shows a number keypad. Only list a column that is never negative: the iOS
keypad has no minus sign. The stacked layout of Add and Edit forms below 768px
is in `fbc/static/css/fbc.css`, under `form#model_form`.

## Feedback for a tap

`static/js/busy.js` (loaded by `layout.html`) shows the busy bar and ignores a
second submit of a form, for every link and form that replaces the page (#314).
It doesn't disable the button, because a disabled button leaves its name and
value out of the form. Put `data-no-busy` on a link or form that downloads a
file or opens somewhere else without a `target`, or the bar waits out its 15
seconds. The press effect is plain CSS (`:active`) at the end of `fbc.css`.

## What a phone keeps

A phone can be lost, so what the browser saves on it is kept small and is
cleared at sign-out (#304).

- **What may be saved:** only what a price tag or a table sign shows: Unit id,
  artist, title, pressing, grades, Storage Box and Retail Price, plus sales
  waiting to send. **Never** a cost, a purchase price, a buyer, a receipt, an
  address, or anything from eBay or Discogs. A Unit's page has fields that
  must stay off: build the saved copy from a short list of fields, not from the
  whole record.
- **Names:** `localStorage` keys start `fbc-data-` (the Point of Sale's
  `fbc-pos-` also counts), and IndexedDB databases start `fbc-data-`.
  `static/js/phone-data.js` deletes those at Logout. A preference (which columns
  a list shows) uses another name and stays.
- **Work not yet sent:** a feature that queues something (such as #284's cash
  sales) calls `fbcPhoneData.waiting(function () { return count; })`. While
  the count is above zero, Logout refuses and says why.
- **The service worker's caches hold only the app's files** (see "The
  installable shell"), never data.
- **A test keeps it that way:** `tests/test_phone_data.py` lists every file that
  uses `localStorage`, `sessionStorage` or `indexedDB`. A new one fails it until
  you have read this section and added the file, with what it saves.
- **How long a phone stays signed in** is `PERMANENT_SESSION_LIFETIME`, 30
  days by default (`fbc/core/phone_data.py`). Browsers that don't have
  `indexedDB.databases()` (Firefox before 126) can't list databases, so an
  IndexedDB copy has to be cleared by name there; do that when one exists.
