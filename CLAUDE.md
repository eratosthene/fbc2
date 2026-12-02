# fbc

A Flask-AppBuilder app on MariaDB that keeps a record shop's stock and sales
in step with Discogs and eBay. One person runs it and works on it; most
changes start from a GitHub issue and arrive as a PR from a `claude/` branch
in its own worktree. `README.md` and `docs/` are the user-facing guide; this
file is what they don't say.

## Commands

- Tests: `pipenv run pytest -n auto` (parallel, about 30 s; add `-q`, or drop
  `-n auto` and give a path to run one test).
- Format and lint: Ruff for Python (`ruff-format`, then `ruff --fix`) and
  mdformat for Markdown, both through pre-commit, which pins them; neither is
  in the Pipfile. Commits run those and the file checks. The test suite runs
  before each push, not each commit, so run it yourself before committing.
- New migration: `pipenv run flask --app fbc db migrate -m "..."`, then read
  it over: autogenerate misses data changes and renames.
- Run the app: `dev-scripts/run-local.sh` (127.0.0.1:5556, needs
  `config.py`), or `dev-scripts/compose-up.sh` for the app on :5555 with its
  own MariaDB (`docker/compose.dev.yml`).

## Layout

- `fbc/__init__.py` builds the app and the database, attaches the `flask`
  commands and adds every view and menu entry **at import time**, from the
  top-level `config` module. The commands are in `fbc/commands/`
  (`register.py` attaches them), the menu in `fbc/views/menu.py`.
- `fbc/core/`: settings, `devmode`, `localtime`, `pwa` (the manifest, service
  worker and static-file versions), price formatting, the base
  form and view classes and the widgets. It imports nothing from the other
  areas. The areas are packages, lowest layer first: `core`, `models`, `ebay`
  and `discogs`, `sync`, `sales`, `views`, then `commands`; a module imports only from its
  own layer or lower (`docs/development.md` has the detail).
- `fbc/models/`: one module per area (inventory, discogs, ebay, sales,
  supplies, other). Other Items (`other.py`) are non-record eBay sales and must
  never reach record stock, cost or profit: anything that totals Sales Receipts
  leaves out `other.receipt_ids()`. `fbc/views/` matches it.
- `fbc/ebay/`: everything that talks to eBay or builds for it. `oauth.py`,
  `api.py` (Trading API), `describe.py` and `drafts.py` (an eBay Draft's title,
  specifics and item), `credits.py` (composer, conductor and orchestra of a
  classical release), `publish.py`, `pictures.py`, `vocab.py` (lookup tables),
  `skus.py`, `insertions.py`, `traffic.py` (listing views, Sell Analytics), `tracking.py`, `mystery.py`, `sorting.py` (records
  or Other Items, by eBay category), `finances.py`
  (Finances API), and `listings.py` and `orders.py` (saving what a sync reads
  from eBay).
- `fbc/discogs/`: Discogs. `client.py` (every call to Discogs, and the only
  module that imports its library), `identify.py` (Identify Record's search and
  ranking), `collect.py`, `saving.py` (what a sync or Identify reads from
  Discogs), `listing.py` (List on Discogs), `removal.py`, `naming.py` and
  `samples.py`.
- `fbc/sync/`: `state.py` (syncs run in a thread, their state in files, since
  gunicorn workers don't share memory), `jobs.py` (what each sync does, shared
  by the buttons and `flask sync`), `scheduler.py` and `notes.py` (the "last
  synced" note on a list).
- `fbc/sales/`: `ship.py` (Ship This) and `stock.py` (the supplies it uses),
  `combine.py`, `archive.py`, `finance.py`, `pricing.py`, `tasks.py`,
  `index.py` (the home page) and `widgets.py`.
- `migrations/`: Alembic, through Flask-Migrate. `flask setup-db` builds a new
  database from the models and stamps it, or migrates an existing one.
- `scripts/`: one-off and admin scripts. `scripts/deprecated_*` is history;
  leave it alone. `dev-scripts/`: local-only helpers and the fake-data
  scripts.

## Things that aren't obvious

- `tests/conftest.py` puts a fake `config` module (in-memory SQLite) in
  `sys.modules` before `fbc` is imported. Tests never read `config.py`.
- SQLite passing proves little about the schema. Live is MariaDB 10.11 with
  `utf8mb3` tables, and MySQL refuses foreign keys between columns whose types
  or character sets differ (`tests/test_models_schema.py` checks the types).
  The Migrations workflow runs new migrations against MariaDB and checks the
  result matches the models with `flask db check`.
- Dev mode (`DEV_MODE` in `config.py` or `FBC_DEV_MODE=1`) blanks the eBay and
  Discogs keys and refuses every request to their hosts. Anything new that
  reaches eBay or Discogs has to go through the guarded functions in
  `fbc/core/devmode.py`'s docstring, or check `devmode` itself.
- Tests of anything that uses Discogs fake `fbc.discogs.client` (`tests/fake_discogs.py`),
  not the library; only `tests/test_discogs_seam.py` fakes the library. New
  Discogs calls go in `fbc/discogs/client.py` (see `docs/development.md`).
- `tests/test_layers.py` keeps the package layers (see Layout): a new import
  from a module in a higher layer fails it, with no exceptions but the two leaf
  modules `models/` may import (`LEAVES` in the test). Fix the import. Below
  the top level, use `flask.current_app`, not `from fbc import app`; the test
  fails on that too (`db` may still be imported).
- Custom form fields and list widgets live in `fbc/core/widgets.py`, and the
  base `CustomModelView` and `CustomForm` in `fbc/core/forms.py`. Menu entries
  for a filtered list ("Units w/out Listings") are links built in
  `fbc/__init__.py` from filter dicts the views export, not cloned views.

## Safety

- `config.py` holds the live database, eBay and Discogs credentials and isn't
  in git; `config.py.tpl` is its template, and any new setting goes there with
  a comment. Don't read `config.py`, `docker/.env` or `docker/dev-db/`.
- Never touch the live server, the live database or the live eBay and Discogs
  accounts. Run the app here with `FBC_DEV_MODE=1`.
- `docker/compose.dev.yml`'s `fbc2-dev` project holds a copy of live data:
  never `down -v` it, never commit or paste anything from it. For a throwaway
  database, use another project name (`-p fbc2-something`).
- A worktree has no `config.py`. To run the app from one, symlink the main
  checkout's: `ln -s "$(git rev-parse --git-common-dir)/../config.py" .`

## Writing

- Docs, comments, UI text and PR descriptions are plain English, short
  sentences, in the app's own names: Units, Purchase Lots, Storage Boxes,
  eBay Drafts, Ship This, Sales Receipts. Comments say why, not what.
- When behaviour or setup changes, update the doc it belongs in, in the same
  PR: `docs/using.md` for what the app does, `docs/development.md` for
  working on it, `docs/production.md` for the live server. `README.md` is an
  overview with links; change it only when that changes, such as a new area
  of the app. Docs are Markdown, with commands in fenced `bash` blocks.
- GitHub closes an issue on merge if a PR description has a closing word
  (close, closes, fix, fixes, resolve, resolves) before an issue number,
  anywhere, even in a quote or an explanation. So write one only in the
  `Closes #N.` line of a PR that finishes its issue. For one slice of a
  multi-slice issue, write `Refs #N` and no closing word at all.
- PR descriptions follow this shape: `Closes #N.`, a one-line summary, then
  sections as needed: How it works, Differences from the issue, and Testing,
  which says what was run, against what, and what *wasn't* run. CI writes its
  results into the description, so don't add them by hand.
