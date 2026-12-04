# Running fbc in production

How to set up the app and run it on the live server. For working on the app
itself, see [Developing fbc](development.md).

## Setting up

Everything the app needs, apart from its code, is in `config.py`, or in
the environment
([Settings from the environment](#settings-from-the-environment)). It isn't in git, since it holds the live
credentials. Copy `config.py.tpl` to start one, and fill in:

- `SECRET_KEY`: a long random string, such as the output of
  `openssl rand -hex 32`.
- `SQLALCHEMY_DATABASE_URI`: the MariaDB database.
- `EBAY_SETTINGS` and `DISCOGS_SETTINGS`: the eBay and Discogs app keys,
  and the listing defaults. The comments there say where each one comes from.
  Once the app is running, Connect > Connect eBay and Connect > Connect Discogs
  sign in to each site, and keep the tokens in the database. When fbc starts
  asking for a new permission, the owner has to press Connect eBay again once
  after that release is deployed. Until then everything else keeps working and
  only the new feature says eBay refused. The release that added
  `sell.analytics.readonly` (listing views, #208) is one: press Connect eBay
  again after it deploys. So is the one that added `sell.fulfillment.readonly`
  (the eBay orders sync, #287); until it is pressed, **no new eBay orders are
  saved**, so do it right after that release is deployed. The one that added
  `sell.account.readonly` (the business policies on Shipping & Returns, #287)
  is another; only that page is affected until it is pressed.
- `TIMEZONE`: the timezone to show times in, as an IANA name such as
  `America/Chicago` (the default). Use the name, not "CST": it follows daylight
  saving. fbc stores UTC and only converts what it shows. The image carries
  the timezone database (`tzdata`), so no other setup is needed.
- `MILEAGE_RATE`: the IRS standard mileage rate for the year, for expenses
  entered as miles. Without it, each one needs its rate typed in.

The app creates the database's tables, or brings them up to date, with:

```bash
flask --app fbc setup-db
```

and needs an admin user to sign in with:

```bash
flask --app fbc fab create-admin
```

Both run in the app's container too
(`sudo docker compose -f docker/compose.yml exec fbc flask ...`).
The container runs `setup-db` itself each time it starts.

## Running on the live server

The live server runs the app's Docker image with gunicorn, on port 20000.
The recommended way is to run the image CI built and published, with
`docker/live-deploy.sh <tag>`; [Deploying fbc](deploy.md) covers that, and
rolling back. Until that's turned on, build the image on the server instead,
and then start it, both from the repo root:

```bash
docker/build.sh
sudo docker compose -f docker/compose.yml up -d
```

`docker/live-up.sh` does both. With `-n` it skips the build and starts the
image that's already there:

```bash
docker/live-up.sh
```

To follow its logs, from the last 100 lines (`-n` picks another number, or
`all`). Ctrl-C stops following, and leaves the app running:

```bash
docker/live-logs.sh
```

To stop it and remove its container (it never removes volumes):

```bash
docker/live-down.sh
```

To run a `flask` command in the live container without typing the Docker
part, use `docker/live-flask.sh`, such as
`docker/live-flask.sh set-listing-skus --apply`. Redirecting its output to a
file works.

The Docker files are all in `docker/`. The build context is still the repo
root, since the image copies `fbc/` and `migrations/`.

The image holds no settings or secrets. The container mounts `config.py`
from the repo root, read-only, and reads `docker/.env` (see
[Settings from the environment](#settings-from-the-environment)).
`docker/live-up.sh` makes an empty `docker/.env` if there isn't one, since
the container won't start without it. After changing either file, recreate
the container, which needs no rebuild:

```bash
docker/live-up.sh -n
```

`-n` refuses to start an image built from other code than the checkout's,
since it may not read `docker/.env`; run it without `-n` then.

Keep both files readable only by you, since they hold the live credentials:

```bash
chmod 600 config.py docker/.env
```

## Running a sync

Each sync the Sync buttons run can be run from the command line in the live
container. It prints the same log lines as the button's window and exits 1 if
it failed or couldn't start:

```bash
docker/live-flask.sh sync discogs
docker/live-flask.sh sync discogs-listings
docker/live-flask.sh sync discogs-orders
docker/live-flask.sh sync discogs-orders --deep
docker/live-flask.sh sync ebay-listings
docker/live-flask.sh sync ebay-views
docker/live-flask.sh sync ebay-orders
docker/live-flask.sh sync ebay-orders --deep
```

`ebay-orders --update` also refreshes the orders fbc already has, and
`--deep` looks back 88 days, not 10. A sync that is already running, from a
button or another command, makes the new one stop with "... is already
running" and exit 1. Run them in the live container (not a second one), since
that is where the web server and the commands see each other's jobs. Each
sync records when it last finished successfully, which the home page shows for
the eBay listings sync.

## Scheduled syncs

The container runs a scheduler next to the web server. It runs the eBay
orders sync every 15 minutes, the eBay listings sync every 30, the Discogs
listings sync every 30, the eBay views sync every 24 hours (it needs the Analytics permission: press Connect eBay again once) and the Discogs sync every 120, counting from when each last finished, whether the scheduler
or you started it. A sync that is already running is skipped and tried a
minute later. One that failed is tried again after 10 minutes. The scheduler's
messages and each sync's log are in the container's logs:

```bash
docker/live-logs.sh
```

Change the intervals, or turn it off, in `config.py` (see `config.py.tpl`):

```python
SCHEDULER = False                    # off
SCHEDULER_EBAY_ORDERS_MINUTES = 10   # minutes between syncs, at least 1
SCHEDULER_EBAY_LISTINGS_MINUTES = 60
SCHEDULER_DISCOGS_MINUTES = 240
SCHEDULER_DISCOGS_LISTINGS_MINUTES = 60
SCHEDULER_EBAY_VIEWS_MINUTES = 1440
SCHEDULER_DISCOGS_ORDERS_MINUTES = 15
SCHEDULER_RETRY_MINUTES = 30
```

A change to `config.py` needs the container recreated (`docker/live-up.sh -n`).
The same settings can be set in `docker/.env` as `FBC_CONFIG_SCHEDULER=false`
and the like. It does not run in dev mode. There is no migration.

## Pictures

Each Unit's pictures are kept on disk (#140), one folder per Unit, holding
the upload as it came and a copy shrunk to 2048 pixels on the long side.
The folder is a bind mount: `docker/compose.yml` mounts the host folder in
`FBC_PICTURES_DIR` at `/pictures` and points `PICTURES_DIR` at it. Put it
outside the repo, on the NAS's volume, so a checkout or deploy never touches it,
and set it in `docker/.env`:

```bash
mkdir -p /volume1/docker/fbc2-pictures
echo 'FBC_PICTURES_DIR=/volume1/docker/fbc2-pictures' >> docker/.env
docker/live-up.sh -n
```

Left out, it is `pictures/` in the repo root, which Docker makes if it's
missing and git ignores. That works but is easy to lose with the checkout.

The folder holds what the database can't rebuild, so it has to be backed up
with the database. There is no off-site backup today. The NAS's disks are
redundant, which covers a failed disk but not a deleted folder or a lost NAS,
and it covers the folder only because it is on the volume. The `mysqldump` in
[Deploying fbc](deploy.md) doesn't include it, so copy the folder when you
back up before a migration.

Files are never changed in place (a rotation writes new ones and removes the
old), so a copy taken while the app runs is whole, and needn't match the
database to the second. The pictures of a Unit that's deleted stay in the
folder, and are small to keep.

To copy the pictures of existing eBay listings to their Units, once, from
the live container (see "Copying pictures down from eBay listings" in
[Using fbc](using.md)):

```bash
docker/live-flask.sh pictures-import
docker/live-flask.sh pictures-import --apply
```

The first only reads; the second copies. Both ask eBay about each listing, and
the second fetches each picture, so a shop with many listings takes a while;
`--limit 50` does some at a time, and running it again carries on. Take a
backup of the pictures folder first if it already holds pictures you care
about.

The `unit_picture` table and the dropping of the old `ebay_draft.pictures`
column come with migrations, which the container runs when it starts. eBay Drafts use a Unit's stored pictures, and send them to eBay
when the draft is checked or published (see "Pictures on an eBay Draft" in
[Using fbc](using.md)). The old `pictures` column of an eBay Draft, a list of eBay addresses fbc
stopped reading, is dropped; it can't be got back except from a backup. Drafts
made before pictures were stored showed none from then on, and there were none
with any when this was written.

## Artists of sold Units

The `unit_artist` table comes with a migration, which the container runs when
it starts. Units get their Artists from their Release from then on, but a Unit
sold earlier has lost its Release, so fill those in once, after the deploy:

```bash
docker/live-flask.sh backfill-unit-artists
docker/live-flask.sh backfill-unit-artists --apply
```

The first only shows what it would do. For each Unit with no Artists it uses,
in order: its own Release, if it still has one; the release in its Discogs
Master (`r123`), read from Discogs; the master, read from Discogs; or, last,
the part of its name before " - ", matched against the Artists fbc already
has. Discogs is asked once for each release or master, not each Unit, with
`--pause` seconds (1 by default) between calls, and it waits a minute and
tries again after a "slow down". Artists Discogs names that fbc doesn't have
are added. It ends by saying how many Units it filed and how many it could
not. In Dev Mode Discogs is refused, so only the Release and the name can be
used. It is safe to run again: it skips Units that have Artists.

## Dropping the old Unit Grading and Description

A migration drops the `grading` and `description` columns of `unit`, which the
container runs when it starts. **It drops data**, and the columns can't be got
back except from a backup. Take a backup of the database first. Then, just
before deploying, run `flask split-descriptions` one last time from the
previous release, without `--apply`, and read what it lists: anything in a
description that isn't in a note is lost. This release removes that command.

## Archiving

The archive column comes with a migration, which the container runs when it
starts, as with any other. Then archive what is already old, once, and
again whenever you like:

```bash
docker/live-flask.sh archive
docker/live-flask.sh archive --apply
```

The first only counts. The ages are `ARCHIVE_AFTER_DAYS` in `config.py`;
see `config.py.tpl`. It changes only which rows the lists show by default.

## Parking listings ended by hand

Only End this one puts a listing in the Parked Listings Task. Listings you
ended by hand in eBay before that aren't there. `park-ended-listings` adds
them. It only edits fbc's own rows and never calls eBay. The first only shows
what it would do:

```bash
./docker/live-flask.sh park-ended-listings
```

Then save the changes. `--limit N` does only the N that ended first:

```bash
./docker/live-flask.sh park-ended-listings --apply
```

It takes ended listings that are not archived, not mystery boxes or Other
Items, and have exactly one unsold Unit, with no eBay order and no other
active listing for the Unit. It sets the parked date to the listing's end
time, which is when fbc's sync noticed the listing was gone, so it can be a
little later than the true end. For each listing it prints the days since it
ended and whether that is past the re-list window (`EBAY_RELIST_DAYS`, 90
days unless set). A listing past the window still shows in the queue and
re-lists through a new Draft. Running it again does nothing new.

## Updating listing descriptions

`update-listing-descriptions` gives the active listings the description the
Description Template makes now (see Sales > Description Template in
[using.md](using.md)), so old and new listings look alike. It is run in the live
container, and turns `FBC_SKIP_VIEWS` on itself.

It reads fbc's own active listings, not eBay's. For each one linked to exactly
one unsold Unit that has notes or Extras, it builds the description a new eBay
Draft would get and sets it with a revise that sends only the item ID and the
description. It leaves alone a mystery box, a listing with no Unit or several,
and a Unit with no notes yet. A description you wrote by hand on a Draft or on
eBay is replaced. fbc remembers what it set, so a second run skips the listings
already done, and sets one again only if its Unit's notes change.

Run it in this order. The first only shows what it would do:

```bash
docker/live-flask.sh update-listing-descriptions
```

Then change one listing, with an item ID from the list:

```bash
docker/live-flask.sh update-listing-descriptions --item 123456789012 --apply
```

Check that listing in Seller Hub before going on: the description looks right
on a phone and a desktop, and its shipping details, title, price and pictures
are unchanged. Then the rest, a few at a time with `--limit` if you like:

```bash
docker/live-flask.sh update-listing-descriptions --apply
```

It pauses between listings. Run it again after fixing any that failed.

## Setting SKUs on old listings

Listings made from eBay Drafts carry `fbc-<unit id>` as their SKU (Custom
label). Listings from before that don't. `set-listing-skus` sets it on every
active listing linked to exactly one unsold Unit. It's a one-off, run in the
live container. It turns `FBC_SKIP_VIEWS` on itself, so don't set it.

Run it in this order. The first only shows what it would do, and writes
`skipped-listing-skus.csv` inside the container, where it's lost when the
container is recreated. To keep the CSV, have it print to stdout (the rest of
the output goes to stderr) and redirect it to a file on the server:

```bash
docker/live-flask.sh set-listing-skus --csv - > skipped.csv
```

Then change one listing, with an item ID from the dry run:

```bash
docker/live-flask.sh set-listing-skus --item 123456789012 --apply
```

Check that listing in Seller Hub before going on:

- Its Custom label is `fbc-<unit id>`. eBay's docs don't say outright that a
  SKU can be added to a listing this way.
- The revise cost nothing and used no free insertion, and the listing kept
  its shipping details, title, price and pictures. The command sends only the
  item ID and SKU, but eBay's docs warn that a revise can drop shipping
  details that aren't sent again.

Then the rest:

```bash
docker/live-flask.sh set-listing-skus --apply
```

It leaves a listing alone, and lists it in the CSV with the reason, when it
has no Unit linked, several Units or only sold ones, a SKU typed on eBay
(`--overwrite` replaces that), or an `fbc-` SKU naming another Unit. Link
those by hand and run it again: listings already right are skipped.
`--limit N` changes at most N listings. It waits half a second between
changes, and a listing eBay refuses is reported and the run goes on. It
refuses in dev mode.

## Settings from the environment

An environment variable named `FBC_CONFIG_<KEY>` overrides that setting in
`config.py`. It's meant for secrets and anything that differs per deploy,
so they can stay out of `config.py`:

- The value is read as JSON when it can be: `true` is a boolean and `3` a
  number. Anything else is a string.
- A double underscore reaches into a dict, and leaves its other keys alone:
  `FBC_CONFIG_EBAY_SETTINGS__APP_ID` sets only `APP_ID` in `EBAY_SETTINGS`.
- An override can turn dev mode on, but not off when `config.py` sets
  `DEV_MODE = True`. `FBC_DEV_MODE` works as before.

The live container reads them from `docker/.env`, next to
`docker/compose.yml`. Only you should be able to read it:

```bash
FBC_CONFIG_SECRET_KEY='<a long random string>'
FBC_CONFIG_SQLALCHEMY_DATABASE_URI='mysql+pymysql://fbc:<password>@<host>/fbc'
FBC_CONFIG_EBAY_SETTINGS__APP_ID='...'
FBC_CONFIG_EBAY_SETTINGS__CERT_ID='...'
FBC_CONFIG_DISCOGS_SETTINGS__CONSUMER_SECRET='...'
```

Put each value in single quotes, so Compose leaves any `$` or `#` in it
alone. A value that must stay a string but looks like a number needs
double quotes inside those: `'"12345"'`.

### How long a phone stays signed in

A browser or phone stays signed in for 30 days after its last visit. To change
it, set `PERMANENT_SESSION_LIFETIME` in `config.py` (a `timedelta`, such as
`timedelta(days=7)`; the line is in `config.py.tpl`) or give a number of
seconds in the environment: `FBC_CONFIG_PERMANENT_SESSION_LIFETIME='604800'` is
a week. Restart the app for it to apply.

Signing out ends only that browser's sign-in. To end every sign-in at once, such
as when a phone is lost, change `SECRET_KEY` and restart: every browser is
signed out and must sign in again.

### Timing a slow page

`SHOW_TIMING = True` in `config.py` (or `FBC_CONFIG_SHOW_TIMING=true`) puts a
line of timings in every page's footer, for finding out why a page is slow, and
a `Server-Timing` header on every response. Leave it off otherwise, since it
tells whoever is signed in how the server is doing. The home page's log line is
written either way (`docker logs`, lines starting `timing GET /`). See "Timing a
slow page" in `docs/development.md`.

### Log level

The app logs at INFO by default: the image sets `LOG_LEVEL=info`, and with
nothing set the app uses INFO too. The eBay library logs every request and
response at DEBUG, so it stays quiet unless you ask for debug. To change the
level, put `LOG_LEVEL` in `docker/.env` and recreate the container
(`docker/live-up.sh -n`):

```bash
LOG_LEVEL=debug
```

It takes a level name in any case: `debug`, `info`, `warning`, `error` or
`critical`. An empty or unknown value means INFO. Put it back to `info` (or
remove it) when you're done, since debug fills the logs quickly. It is not
an `FBC_CONFIG_` setting and isn't read from `config.py`.

### Moving secrets out of config.py

To move the secrets from an existing `config.py` to `docker/.env`, and
line `config.py` up with `config.py.tpl` at the same time, run this from
the repo root. On its own it only reports what it would change (`--diff`
shows the changes to `config.py`, with the secrets hidden):

```bash
scripts/move_secrets_to_env.py
```

Then make the changes, and recreate the container:

```bash
scripts/move_secrets_to_env.py --apply
docker/live-up.sh
```

Without `-n`, so the image is rebuilt: one built before settings came from
the environment ignores `docker/.env`.

The new `config.py` is `config.py.tpl` with your values in it. Settings
only the template has are left commented out, and settings only your
`config.py` has are kept. Your own comments are dropped. It checks that
the app sees exactly the same settings before and after, and changes
nothing if not. The old `config.py` is kept as `config.py.bak-<time>`; it
still holds the secrets, so delete it once the app runs.
