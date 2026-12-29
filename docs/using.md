# Using fbc

fbc keeps track of a record shop's stock and sales, and keeps them in step
with Discogs and eBay. This is what each part of the app does. To set it up,
see [Running fbc in production](production.md).

Before syncing, sign in to each site once: Connect > Connect eBay and
Connect > Connect Discogs. The app keeps the tokens in the database.

Connect eBay asks eBay for permission to manage your listings and pictures,
read your orders, read what an order earned, and read how many views each
listing had. When a release adds a permission, press Connect eBay again once;
until you do, the rest of fbc works as before and only the part that needs the
new permission says eBay refused. The orders permission
(`sell.fulfillment.readonly`) is one: until you press Connect eBay again, the
eBay orders sync fails and no new orders come in. The latest, for reading your
business policies (`sell.account.readonly`), only affects the Shipping & Returns
page, which says eBay refused until you do.

## Searching by id

Every list can be searched by its id (for eBay Listings and Orders, the item
or order id; for Discogs Releases, the release id). Where the id is a plain
number, "Matches id" is the first choice, and it takes a single id (`42`), a
range (`100-200`) or a mix (`5, 100-200`).

## Dropdowns in a list's Search

A Search dropdown on a big table (Artists, Genres, Styles, Discogs Releases and
Instances, eBay Listings, Units, Sales Receipts, eBay and Discogs orders) is a
box you type into. Add the filter, click the box and the first 50 choices show;
scroll for more, or type part of a name (capitals don't matter) to narrow them. A filter already in the address still opens
with its name. The lists of the big tables are kept for up to a minute, so a
brand-new Artist, Release or Listing can take up to a minute to turn up in
them. Small ones (Purchase Lots, Storage Boxes, Folders and the like) still
list every choice at once.

## Sorting a list

Click a column heading to sort by it, and again to reverse. A row with
nothing in that column, such as a Unit with no Retail Price or no Purchase
Lot, comes last, whichever way you sort.

Some columns sort by something other than what they show:

- A Purchase Lot sorts by its date, and a Release's Purchase Lot by the date of
  the lot its first Unit is in. A Storage Box, a Discogs Folder, a Supply and
  a Unit sort by name.
- Artists, Genres and Styles list several names, so they sort by the first one
  alphabetically (a Unit's Artists too). An Artist counts as its sort name when it has one, as the
  list shows it. On the Units Rebox list, Genres and Styles are the Release's.
- Grades on the Units list sorts by the text it shows, so `NM/VG+/None` comes
  before `NM/VG+/VG`.
- A price or amount sorts as a number, so $9.00 comes before $10.00. An
  Expense's Category and a Supply Use's For sort by the stored name, not the
  label.
- Out For and Unit on Parked listings, Pictures on the Units and eBay Drafts lists,
  and the Title on Discogs Orders (an order's items have the titles) don't
  sort. Neither do link and button columns.

## The home page

It has the alerts first (supplies to reorder, a To do banner, and free
insertions close to or over the limit). They stay at the top. Below them are
cards, in this order:

- **Listings**: the active listings, this month's free insertions, the room
  left and the Units waiting (see below). Before the first listings sync it
  says "No data yet" and links to that sync.
- **Stock**: the Units in stock.
- **Year to date**: this calendar year's net sold, Sales Receipts and Units
  sold, and profit and margin (cost of goods, as in Profit & Loss), with links
  to every report.
- **All time: Sales by marketplace**: Sales Receipts, Sold Price and Net Sold
  for eBay, Discogs and sales not linked to an order, over every date.
- **All Time: Profit & Breakeven**: the profit and margin over every date,
  the breakeven price per Unit, then Profit Details to open: a table by
  Purchase Lot and one by Storage Box, each with its Units, Units Sold and
  Stock.
- **Other items**: shown once an Other Item has sold (see below): how many
  sold and their sales, and profit for those that have a cost. It's apart
  from everything else here.
- **Money**: supply cost and other expenses, with Expense Details to open.

The page draws at once with the alerts, and each card says "Loading..." until
its figures come in, a moment later: the cards fill in as they arrive, not all
together. If one can't be loaded (the connection dropped, or the server had an
error) it says "Couldn't load, tap to retry"; tap it to ask again. Other items
leaves the page again if nothing has sold.

Every page has the shop's name in small type at the bottom.

### Customizing the home page

Each person arranges the cards for themselves. Press **Customize** above the
cards. Each card then has a handle to drag it to a new place and a **Hide**
button; hidden cards wait in a **Hidden cards** box below, each with a
**Show** button. Changes save as you make them. **Done** goes back to the
normal page, and **Reset to default** (it asks first) puts the cards back in
the order above with none hidden. A hidden card isn't worked out, so hiding
what you don't read makes the page faster.

The alerts at the top can't be moved or hidden. Someone who has never
customized gets the default order. When a new card is added to fbc it shows
for everyone, in the place the default puts it (after the card before it in
the default order), even if they have customized. A card that has no data yet
still shows, saying so.

Changing the layout needs four permissions on `MyIndexView`
(`can_layoutorder`, `can_layouthide`, `can_layoutshow`, `can_layoutreset`),
and filling the cards needs a fifth, `can_homecards`. Admin gets them the first
time the app starts after the update; give them to any other role that uses the
home page, or its Customize button will fail with a message and its cards will
say "Couldn't load".

### Dates and times

Times show in your timezone (the `TIMEZONE` setting, Central by default), as
`2026-11-13 5:45 PM`; a date taken from a time is `2026-11-13`. That covers
the eBay Listings and Orders lists, Discogs Listings, Supply Use, the Ship This
page, the Connect eBay and Connect Discogs pages, the home page's last sync
and the log lines. The Start Time and Created Time on the eBay Listing and
eBay Order forms are in your timezone too. Dates you type, such as a Sales
Receipt's, an Expense's or a Purchase Lot's, show as typed. Searching a time
column still compares against UTC, which is how the times are stored.

Every list of synced data (Releases, Folders, eBay Listings, eBay Orders, the
Tasks lists and the like) has a small line above it saying when each sync
behind it last finished, or "Never synced". Click the name to run that sync.

A Sales Receipt made by Ship This takes its date from the order's UTC date, so
an order placed at 8 PM Central on the 13th gets the 14th. It is left that way
because the monthly reports count by that date.

### Reordering columns

Every list has a **Columns** button above it. It opens a small panel with each
column and an up and a down arrow; press them to move a column. **Reset** puts
the columns back in the order the app gives. The checkbox and the Show, Edit
and Delete buttons always stay at the left, and clicking a heading still sorts.

The order is saved in the browser, for each list, so your phone and your
computer keep their own. It is not saved on the server and doesn't follow you
to another browser. A column added in a later version shows at the end. If the
browser blocks its storage, the order holds only until the page reloads.

### Tasks

The shop keeps the Discogs and eBay syncs up to date by itself, every few
minutes to a couple of hours (see "Scheduled syncs" in
[Running fbc in production](production.md)). What they bring in becomes a task.
The To do banner on the home page counts each kind and links to its list, and
the Tasks menu has the same lists. A task leaves its list as soon as the
work is done, so there is nothing to tick off:

Finishing the last step on an item you opened from a list takes you back to
that list, with its filters and page kept, so the next one is there: Publish on
an eBay Draft, Make it For Sale on a Discogs Draft, Ship This (eBay or Discogs),
Re-list, and Archive. Check with eBay and the other steps stay on the item,
since you need their result. If a step fails, or needs a second go (Publish
anyway), you stay on the item. Opened without a list first, you land on the
plain list.

- **Orders to Ship (eBay)**: eBay Orders that have no Sales Receipt yet. Use Ship This
  on each. Archived orders are left out.

- **Orders to Ship (Discogs)**: Discogs Orders that aren't cancelled and have no
  Sales Receipt yet. Use Ship This on each.

- **Listings to End by Hand**: a listing fbc tried to end and couldn't, after its
  Unit sold on the other marketplace (see "Selling on both eBay and Discogs").
  The home page shows these in a red banner of their own. The task clears
  when the listing is gone.

- **Releases to Make Units**: Discogs Releases with more copies in your Discogs
  collection than unsold Units. Add a Unit for the new copy and price it. A
  copy that sold leaves the collection, so its sold Unit doesn't count.

- **Units to Draft (eBay)**: unsold Units priced over $2, with no eBay Listing
  and no eBay Draft. (Cheaper Units go in the discount boxes.) Make an eBay
  Draft from the Unit.

- **Parked Listings**: listings that End this one ended to make room (see
  "Active listings and free insertions" below), whose Unit hasn't sold and has no
  other listing. They are in the order they should be listed again: the one
  that has been off eBay longest first, so every Unit gets its turn. Each row
  shows the title, price, when it ended, how many days it has been out, the
  Unit, and **Re-list By**, the last day eBay lets it be re-listed. A row
  within a week of that date, or past it, says "re-list soon"; that doesn't
  change the order. The re-list window is `EBAY_RELIST_DAYS` in `config.py`
  (90 days unless set, which is what eBay's docs say; eBay accepted a
  re-list of a listing that ended 83 days before).

  Each row has a **Re-list** button, which asks to confirm. Inside the window
  it re-lists the old listing on eBay (this uses a free insertion, like any new
  listing), and fbc links the new listing to the Unit and its last eBay Draft
  at once. Past the window, or if eBay refuses, it makes a new eBay Draft for the
  Unit instead and opens it, starting from the title, description, item
  specifics and price of the Unit's last Draft (or built from the Unit if it
  has none), for you to finish and publish. In Dev Mode the re-list is refused.
  fbc never re-lists by itself.

  Listings you ended by hand in eBay are not here, because only End this one
  parks a listing. `flask park-ended-listings` adds them (see
  `docs/production.md`). It uses the listing's end time, which is when fbc's
  sync noticed it was gone, so it can be a little late. Listings that ended
  long ago show first, and re-list through a new Draft.

  When the home page's Listings block shows more free insertions left than
  Units waiting, it also names the listing that has been off eBay longest, as
  "Nothing better to list". New stock always comes first: with as many Units
  waiting as free insertions, it says nothing.

- **Drafts to List (eBay)**: eBay Drafts that aren't published yet. Take the
  pictures and publish.

- **Units to Draft (Discogs)**: unsold Units priced over $2 that are in your
  Discogs collection and have no Discogs Draft or For Sale listing. Press List
  on Discogs on the Unit. A Unit that is on eBay shows here too, since it can
  be sold in both places; List on Discogs warns you about it.

- **Drafts to List (Discogs)**: Discogs listings that are still a Draft. Add
  the pictures on Discogs, then press Make it For Sale. It leaves the list
  once Sync Discogs Listings sees it is For Sale.

## Inventory

Units (one copy of a record each), the Purchase Lots they came in and the
Storage Boxes they're kept in.

A Purchase Lot can be linked to a Discogs Folder (the Discogs Folder field on
its form, chosen from the folders synced from Discogs). It's optional, and
several lots may share a folder. The link is only a starting choice: Identify
Record chooses that folder for you on its add-to-Discogs form, and nothing is
added or moved on Discogs until you press that form's button. Run Sync Discogs
first if a folder you made on Discogs isn't offered.

The Purchase Lots list and a lot's page show no money figures. Reports >
Lots has them for every lot (price, Units, sold, profit, ROI and two forecasts),
and a lot's page links to it. A Sales Receipt's money is split between its
Units, and a lot's price evenly between its Units.

Adding a Unit without a Retail Price still saves it, but warns, with a link to
edit the Unit and add one.

A Unit's page has a **Links** row with the same links as the Links column of the
Units list: its Discogs release and master, its eBay Listing or List on eBay, its
Discogs listing or List on Discogs, Pictures, and its Sales Receipt with that
receipt's orders.

### Finding a Unit as you type

The Units list has a search box above its Search panel, so a quick look-up
doesn't mean opening the panel. Type any words of the artist, title or the
Unit's name, in any order, and the matching Units appear as you type, sold ones
too (marked "sold"). Pick a Storage Box to look in one box, or with no words to
list that box. Each result opens that Unit's page, which has an **Edit**
button above its details (every Show page has one, for anyone who may edit it). It shows up to 20, so add a
word to narrow it. It is the same search as the Point of Sale's, and the
Search panel still has every other filter. To give another role the box, give
it the `can_typeahead` permission on the Units views (Admin has it).

The search box works inside the list's own filters. With a filter set in the
Search panel, or on a list such as Units needing eBay Drafts, it only finds
Units that list shows, and says so under the box. Archived Units are left out
unless the list is showing them (**Show archived**). Change a filter and the
page reloads, so the next search uses the new one.

Under each result are buttons for **Edit**, **Pictures** and **eBay Draft**, each
only if you may use it. eBay Draft is the same as List on eBay in the Links
column: it opens the Unit's draft, making one if there isn't one yet. A Unit
that is sold or already on eBay has no eBay Draft button.

On a phone the Units lists show only the name, with its Storage Box printed
under it for filing, and the price, so they fit the screen without swiping. The show, edit and delete icons are bigger, with Show
and Edit side by side and Delete on a row of its own. The other columns are
still there on a computer. A search result shows the Storage Box too, and has
the Pictures and eBay Draft links the Links column had.

### Price tags

Print price tags for the boxes: Units list > select Units > **Print Price
Tags**, or **Print Tag** on a Unit's page. Choose the first free label on the
sheet (so a sheet that's partly used can be used up), then **Make PDF** and print
it at actual size, not "fit to page". The labels are Avery 5161, 1" x 4", 20 to a
sheet, for a laser printer.

A tag has the Artist and Title from the Unit's Discogs Release (a Unit with no
Release uses its own Artists and name), its Pressing, the Disc and Cover grades
as letters only ("VG+", and "NM" for "NM or M-"), its Retail Price, and the Release's first Genre if there is room. Long text is
made smaller, then cut short. The font is Noto Sans, so Latin, Greek
and Cyrillic letters print as they are; others, such as Japanese, print as "?". A tag with no Retail Price prints no price.

The QR code holds a link to the Unit, `/u/<id>`, which opens the Unit's page
after you sign in, or, while an Event is active and the Unit is unsold, adds
the Unit to the Point of Sale cart. Set `PUBLIC_URL` in `config.py` to the address a phone uses to
reach the site, such as `https://fbc.example.com`, before you print: tags keep
the link they were printed with, and without it the link is built from the
address you had the page open at.

### Grades and notes

A Unit has a grade and a note for each of its parts, and Extras:

- **Record Grade** and **Record Note**: the disc.
- **Sleeve Grade** and **Sleeve Note**: the record sleeve.
- **Dust Jacket Grade** and **Dust Jacket Note**: the paper or plastic sleeve
  that holds the disc inside the record sleeve. Leave them blank when there
  isn't one. eBay calls its grade Inlay Condition.

The Units list shows the three grades in one Grades column, record, sleeve and
dust jacket, like `VG+/VG/None`. A grade that isn't set shows as `None`.

- **Extras**: anything else that comes with it.

A grade is the short Goldmine abbreviation (`VG+`, `NM or M-`). A note is a
sentence for buyers, such as "Disc is in great shape, plays well." The grades
are used for eBay's Record Grading, Sleeve Grading and Inlay Condition, for
Discogs's Media and Sleeve Condition, and for the end of an eBay Draft's title.
The notes and Extras go in a new eBay Draft's description (below). Inlay Condition is the Dust Jacket Grade,
or the Sleeve Grade when there is no dust jacket grade.

Identify Record's add-to-Discogs form and the Add Unit link on a synced release
fill in the Record and Sleeve Grades from the copy's Media Condition and Sleeve
Condition, and the Dust Jacket Note from its Dust Jacket Condition (free text
there, like "Original"). You write the other notes. Discogs numbers a
collection's custom fields per account, so `COLLECTION_FIELD_IDS` in
`DISCOGS_SETTINGS` in `config.py` says which are yours; the defaults are 1, 2
and 4. They are the `field_id`s in a synced release's Notes.

A Unit used to have one Grading field (like `VG+/VG`) and one free-text
Description. Both are gone: their text was split into the grades, notes and
Extras above before they were dropped.

#### The eBay Draft's description

A new eBay Draft's description is built from the Unit by a template. The
built-in one makes a Condition list with the Sleeve, Dust Jacket and Record
grade and note, then the Extras, then a short list of the Unit's Pressing, Unit
Type (as Format) and Matrix, then the line "All records are ultrasonically
cleaned." A part with nothing to say is left out. It has plain tags only, no
links or styles, and nothing from Discogs. You can still edit any Draft's
description by hand.

The Draft's page shows the description as buyers will see it, in a frame with no
scripts (eBay strips them too). **Phone** and **Desktop** buttons above it set
its width to about 375 px or the full width, since eBay shows descriptions
narrow on phones; fbc remembers your choice in the browser. **Show HTML** under
it has the raw text to copy. **Edit** has the same preview under the
Description box, and it updates as you type.

**Sales > Description Template** edits the template. It is HTML with a few marks
in braces:

- `{record_note}` is replaced by the Unit's value, with anything special
  escaped, and is blank when there isn't one. The page lists every value:
  the three grades (in full, like "Very Good Plus (VG+)") and notes, Extras,
  Pressing, Unit Type and Matrix.
- `{if sleeve_note}...{end}` keeps what is between only when the Unit has that
  value, and `{if a or b}...{end}` when either has one. They can be nested.
- Line breaks and the spaces at the start of a line are ignored, so lay the
  template out to read well and use `<p>`, `<br>` and `<li>` for the breaks
  buyers see.

**Preview** shows the template, as it is on the page and not yet saved, for any
Unit you name, with the HTML it would send. **Save** keeps it, and refuses a
template with a mistake, saying what it is. **Reset to built-in** throws your
template away. Only new eBay Drafts use it; Drafts you've made keep their text.
eBay doesn't allow scripts, forms, or links to other sites except images and
videos, so stick to plain tags.

A Unit with no notes and no Extras gets a description with its grades and
fixed text only.

### Archiving

Old, finished records can be archived so the long lists leave them out. It
only changes the lists. The home page, the Lots report and earnings
totals still count archived records, so no money figure changes.

The Units, eBay Listings, eBay Orders, Discogs Orders and Sales Receipts lists
hide archived
records by default. Above each list, **Show archived** shows everything and
**Hide archived** goes back. To see only the archived ones, search Archived
equal to Yes. Related lists, such as the Units on a Purchase Lot, always
show everything.

`flask --app fbc archive` archives what has aged out, and only shows what it
would do until you add `--apply`. Each age is in days in `config.py`
(`ARCHIVE_AFTER_DAYS`, 365 by default; 0 turns one off):

- **Units** that are Sold, from when their Sales Receipt is dated. A Unit
  with no receipt uses the date of the first eBay Order on its listing, and
  with neither it can't be dated, so it's never archived by the command.
- **eBay Listings** whose Units are all Sold, from when the listing started.
- **eBay Orders** that have shipped (are on a Sales Receipt) and have no
  return or refund open, from when the order was placed. An open return or
  dispute is read from the Sales Receipt's earnings lines (eBay holding the
  money back), so an order with no earnings lines counts as clear.
- **Discogs Orders** whose status is Shipped, Refund Sent or Cancelled, from
  when the order was placed.
- **Sales Receipts**, from their date.

To archive or unarchive by hand, select rows in a list and choose Archive or
Unarchive. The command only archives, never unarchives, so it archives an
unarchived record again on the next run if it still qualifies. Run it now
and then, such as monthly.

## Discogs

The Discogs collection, synced in, with Add Unit for releases that have none
yet.

### Identify Record

Inventory > Identify Record finds the Discogs release a record in hand is.
Give what you know: artist, title, catalogue number, barcode or matrix (at
least one), the country (US to start with), and the Purchase Lot it came in.
Only vinyl is searched. Type is LP unless you choose 7" (45 RPM), 12" or Any
vinyl. Reissue is blank for either, or Reissue or Not a reissue to filter on
that. Color is optional, like red or clear: a release whose format notes list
it ranks higher, and none is hidden for lacking it.

The best way in is the master, as on Discogs. If you know it, type its number
or address into Master. If not, fill in Artist and Title and press **Find
master from Artist and Title**: it lists the masters Discogs finds, and **Use
this master** fills in the Master field (keeping what else you typed). Then
press **Search Discogs**. With a Master it lists that master's versions,
filtered by Country, Type and Reissue, instead of searching on Artist, Title,
Catalogue Number and Barcode, so no version is missed because of how Discogs
ranks a search. It checks the matrix of 20 versions at a time. With a matrix
typed in it carries on to the next 20 by itself until a batch has an exact
match, checking at most 40 versions in one search; otherwise, or to go on past
that, press "Check more versions". It looks through at most 500 versions of
one master. Discogs has no matrix filter for a master's versions, so each
version is a call to read its matrix, and Discogs allows 60 calls a minute.

Without a Master, it searches Discogs, then reads the matrix of each release
it finds. Discogs documents no way to search on a matrix, so that's a call per
release. It checks the first 12 releases, or 20 when you give a matrix (Discogs allows 60
calls a minute). When you give a matrix it also asks Discogs's own text search
for it, and what that finds is checked first and marked "Found by matrix". If
a release you expect isn't listed, give more to narrow the search (the artist
and title, or a catalogue number), or paste its Release ID.

Releases are listed best match first, with every picture (click one to see it
full size, and use the arrows to step through them), format, label, catalogue
number, year and the matrix text with the part that matched highlighted. A
closed "Notes, barcode and other identifiers" section under each shows the
release's notes and every identifier Discogs lists, such as the full barcode.

How the matrix is scored: case, spaces and punctuation are ignored. An
**exact** match is the same text as a matrix listed on the release. A
**partial** match shares a run of at least 4 letters and digits that covers at
least 60% of the shorter one, and scores higher the more it covers. A release
that lists **no matrix** is kept, with a note to look at its pictures. One that
lists matrices and none close is a **mismatch** and goes last. The matrix
counts for most: an exact match outranks a release that only has the right
country. A matching country and a matching color move a release up too.

Each result has two buttons.

- **This one: add to Discogs** opens a form for a copy of the release in your
  Discogs collection: Folder (the Discogs Folder set on the Purchase Lot, if it
  has one, is chosen to start with; change it if you like), Media Condition, Sleeve Condition, Notes, Dust
  Jacket Condition and Extras Included (any of those not set up as custom
  fields on your Discogs account are left off, and it says which). Only its
  button, "Add to my Discogs collection and add the Unit", **writes to your
  Discogs account**: it adds the copy, sets the fields, saves the release in
  fbc as Sync Discogs would, and opens Add Unit with the release, Purchase Lot,
  matrix and instance chosen, the Media and Sleeve Conditions as the Record
  and Sleeve Grades (like "NM or M-"), the Dust Jacket Condition as the Dust
  Jacket Note, and the Notes. Extras Included only goes to Discogs. If a field fails to set, the copy is still added and it says
  which. If the copy is added but fbc can't save it, run Sync Discogs.
- **Just add the Unit** saves the release in fbc only and adds nothing to
  Discogs, so the Unit has no collection copy (Ship This has nothing to remove
  for it).

Each result also has a small **Not it** button ("This is definitely NOT it").
It leaves that release out of later searches for the record you're identifying
now: after you change a field and press Search Discogs again, after Use this
master, and after Check more versions. The releases are left out before the
results are ranked and before their matrix is read, so the ones shown are all
candidates, and Check more versions neither skips nor repeats one. A line above
the results says how many are left out and gives their Discogs ids, with a
**Show them** link that brings them all back. If every release found is marked,
the page says so and offers Show them. Nothing is saved: the marks live only in
the page's address, so they're gone when you start Identify Record again, and
never carry over to another record (a release that's wrong for one copy can be
right for another). Up to 100 can be marked. The Dev Mode sample obeys them too.

To rule out several at once, tick **Not it** on each result you want gone (or
**Tick all**) and press **Mark ticked as Not it** above the results. The search
runs again with all of them left out, and they count toward the same limit.

Results are kept for five minutes. If Discogs isn't connected, says no or
asks for fewer requests, the page says so; when the rate limit hits part way,
the releases not yet checked are listed unchecked. In Dev Mode it says "Not
available in dev mode." and offers "Try the sample data", which ranks a made-up
list so the matching can be tried without Discogs.

If you've already found the release on Discogs, paste its number, [r123456] or
address into Release ID. That replaces the other fields: Search Discogs
fetches just that release (one call) and shows it as the only result. Country
and Matrix still rank it, so you can see whether they match.

Add Unit from here, and from the Add Unit link on the Releases list, names the Unit with the master's year, "Artist - Title
(1970)", and fills in Pressing as the country code, the release's year and
Original or Reissue, like "US 1970 Original" or "UK 1990 Reissue". It's a
Reissue if Discogs lists the release as a Reissue or Repress. Countries Discogs
spells out are shortened for the common ones (Germany is DE); any other is used
as Discogs spells it.

### Price Research on Add Unit

Under the Add Unit form is a closed Price Research block. Nothing is fetched
until you open it and click Look up prices, so the page opens as fast as
before. It starts with links to the release on Discogs and to its sold
history there, to open in another tab (the sold history needs you signed in
to Discogs; fbc doesn't read it), then shows, each labelled with where it comes from:

- **Your own sales of this master**: the average sold price of your Units of
  the same Discogs master. This is also what pre-fills the Retail Price when
  you come from a Discogs release.
- **Discogs, asking prices**: the release's Genre and Style on Discogs, and
  its master's if it has one, to help you choose a Storage Box, then Discogs's suggested price for each condition
  (Mint to Poor), the lowest price now for sale and how many are, and how many
  collections and wantlists have the release. Suggested prices need seller
  settings filled in on your Discogs account; without them the rest still
  shows.
- **eBay, asking prices**: active Buy It Now listings in eBay's Records
  category that match the Unit's name, grouped by condition, with the lowest,
  median and highest price. They match on words, so some may be other
  pressings. Only the first page of results is used.

None of these are sold prices. Discogs's API has no sold history (its "Last
sold" figures are only on discogs.com), and eBay gives sold prices only to
approved partners. Under the eBay figures is a link to eBay's own sold-items
search for the Unit's name, which opens on eBay.

Each figure has a Use button that puts it in the Retail Price field. Results
are kept for ten minutes, so looking again doesn't call the sites again, and
a site that fails or isn't connected shows its message without stopping the
other or the form. In Dev Mode the block says "Not available in Dev Mode."

## Sales

eBay listings and orders, and Discogs listings and orders, synced in. eBay Drafts turn a Unit into a listing,
and Ship This turns an order into a Sales Receipt.

### Discogs Listings

Discogs keeps what you have **for sale** (the Marketplace inventory) apart from
your collection. The Discogs Listings list (Sales menu) shows that
inventory as fbc last read it, with each listing's release, price,
condition, sleeve condition, status, location and when it was posted. Press
Sync on that list, run `flask sync discogs-listings`, or let the scheduler do
it every 30 minutes.

The sync only reads from Discogs. It never lists, changes or deletes
anything there, so a listing is changed on Discogs and the next sync shows it.
(Listing a Unit, below, is the only thing fbc writes to Discogs.)
It reads every status, not just For Sale, so Drafts and Expired items show
too. A listing made by hand on the Discogs site shows up as well.

- A listing links to its Unit when its External ID (the Private Comments on
  Discogs) is `fbc-<Unit ID>`, as eBay's SKU is. Listings made by hand
  usually have none, so they have no Unit. That is fine; nothing is lost.
- A listing is marked Ended when it is Sold (or Deleted, Violation or
  Suspended, which Discogs won't let you edit again), or is no longer in the
  Discogs inventory because you deleted it there. A listing that comes back
  stops being Ended. Draft and Expired listings aren't Ended, since you can
  still put them up for sale. Only a listing with status For Sale that isn't
  Ended is on the Marketplace.
- To clear a listing out of fbc, for test data say, delete it on Discogs, run
  Sync Discogs Listings so it is marked Ended, then press the delete button on
  its row (or its page). Only an Ended listing has one, and it removes fbc's
  row only; nothing changes on Discogs. If Discogs still reports the listing
  with the status Deleted, the next sync brings the row back, so check the
  list after a sync.
- If a page of the inventory doesn't come back, or the listings don't add up
  to the count Discogs reports, the sync fails and changes nothing, so a bad
  answer can't mark listings ended. Run it again.
- Pictures can't be sent to Discogs from fbc. Add them on the Discogs site
  (Add Photos on the listing). See "The Discogs Marketplace" in
  `docs/development.md`.

### Discogs Orders

The Discogs Orders list (Sales menu) shows what has been bought from you on
the Discogs Marketplace, as fbc last read it: when, the order number (a link
to the order on Discogs), the first item's title, the buyer, Discogs's status
for it (New Order, Invoice Sent, Payment Received, Shipped and so on), the total
and Discogs's selling fee. Press Sync on that list, run
`flask sync discogs-orders`, or let the scheduler do it every 15 minutes.

- The sync only reads from Discogs. You invoice the buyer, mark the order
  shipped and message them on the Discogs site; the next sync shows the new
  status.
- A plain sync reads the last 30 days of orders and brings each up to date,
  since Discogs changes the status as you work through an order. **Deep Sync**
  (or `flask sync discogs-orders --deep`) reads every order Discogs has.
- Each item links to its Unit when its listing is one fbc has linked to a
  Unit (see Discogs Listings), so run the listings sync first for a new
  listing. An order of something you listed by hand has no Unit.
- Discogs gives the total (items, shipping and any tax) and its selling fee,
  but not what payment processing took or what the label cost, so fbc can't
  know what you earned. Wherever a Discogs sale's earnings show (Ship This,
  the Sales Receipt and the home page) they are the total less Discogs's fee,
  and say so. Enter the label cost on Ship This, and correct Net Sold to what
  you really kept.
- Once a tracking number is on an order (a Discogs label, Pirate Ship or you
  on the Discogs site), the next sync shows it in the Tracking column (see
  "Shipment tracking").
- The list has a Ship This link on each order not shipped yet, and a link to
  its Sales Receipt after (see "Ship This for a Discogs order").
- Old finished orders can be archived (see Archiving).

### List on Discogs

A Unit that is in your Discogs collection and not sold has a **List on
Discogs** link in its Links column (Units list and Unit page), next to List on
eBay. Nothing is posted until you press the button, and posting makes a
**Draft**, which buyers can't see. In order:

1. Press List on Discogs. A form opens, filled in from the Unit. Check it:
   - **Media and Sleeve Condition** come from the Unit's Record Grade and
     Sleeve Grade, like `NM` and `VG+`. M is Mint (M); NM, M- and NM or M- are
     Near Mint (NM or M-); VG+, VG, G+, G, F and P are the same words in full
     (Very Good Plus (VG+) and so on). A grade Discogs has no word for, such
     as EX, or a Unit with no Sleeve Grade, leaves that box on "(choose)".
   - **Price** is the Unit's retail price.
   - **Comments** are shown to buyers, in plain text (Discogs takes no
     formatting there). They are built from the Unit: a line each for the
     Sleeve, Dust jacket and Record, like `Sleeve (VG+): Light ring wear.`,
     then the Extras, then "All records are ultrasonically cleaned." Anything
     the Unit doesn't have is left out. Tags, links and forum codes in a note
     are removed. Edit the text in the form if you like. fbc keeps it short,
     as I couldn't confirm Discogs's limit on a comment. Nothing from Discogs
     goes in it.
   - **Allow offers** starts ticked. Set `'ALLOW_OFFERS': False` in
     `DISCOGS_SETTINGS` in `config.py` to start it unticked.
   - **Weight (grams)** is eBay Drafts' package weight (by record size and
     number of discs), which is in ounces, times 28.35. Discogs works out
     shipping from it.
   - **External ID** is `fbc-<Unit ID>` and **Location** is the Unit's Storage
     Box. fbc sets External ID so the sync can find the Unit.
2. Press **Post to Discogs as a Draft**. fbc saves the listing at once, so it
   shows in Discogs Listings without a sync, and opens it.
3. On the listing page, press **Open on Discogs** and **add pictures there**.
   Discogs's API can't take pictures, so this has to be done by hand.
4. Back on the listing page, press **Make it For Sale (goes live)**. That is
   the only step that makes it live, and fbc never does it for you. Only a
   Draft that is still a Draft on Discogs is changed.

If a Unit has an eBay listing that is active, or an eBay Draft that hasn't
been published, the form and listing page say so with a link. You can go on:
fbc ends the other listing when the Unit sells (see "Selling on both eBay and
Discogs").

fbc won't list a Unit that:

- already has a Draft or For Sale listing on Discogs (it opens that listing
  instead);
- is sold; or
- isn't in your Discogs collection. A Unit made with "Just add the Unit" has no
  collection copy, so it has nothing to list. The collection stays a record
  of what you have. Add it to the collection on Discogs first and run Sync
  Discogs, or use "Add to Discogs" in Identify Record.

If Discogs refuses the Draft, its message is shown and nothing is saved in
fbc. If Discogs doesn't answer, the Draft may or may not have been made. Press
the button again: fbc first reads the newest 100 items in your Discogs
inventory for one with this Unit's External ID, and saves that one instead of
posting a second. A later sync of the same listing updates fbc's row rather
than adding another.

In Dev Mode the button shows "Dev Mode is turned on, listing on Discogs
disabled." and nothing is posted.

### Active listings and free insertions

The eBay listings sync reads eBay's whole active list. Any listing fbc has
that isn't in it is marked Ended (the eBay Listings list shows a column, and
can filter on it), and fbc remembers when the sync last finished. If a page
doesn't come back, or the listings don't add up to the count eBay reports, the
sync fails and changes nothing, so a bad answer can't mark listings ended.
Run it again.

The home page shows one line: the active listings as of that sync, and this
month's free insertions used so far, how many of the limit are left, the
renewals still due before the month ends, the projected total, and when the
sync last finished (in your timezone, not Pacific like the month's count). The limit is 250
unless `EBAY_SETTINGS['LISTING']['FREE_INSERTIONS']` in `config.py` says
otherwise; a Store subscription raises it. The page warns when the projected total
is within 10 of the limit. Nothing shows until the first listings sync, as
every listing looks active before it. After a sync, the Ended flags are right
for the listings fbc already had, so the first one after an upgrade ends all
the old listings that aren't on eBay now.

Under it, a second line says how many free insertions are left this month
(the limit less the projected total, so the renewals still due are already
taken off), and how many Units are waiting for a listing: the Units with no
eBay listing and no eBay Draft (the To do list's Units needing eBay Drafts),
plus the Units whose eBay Draft isn't published yet, each counted once. Other
Items and mystery boxes aren't Units, so they never count. It also says how
many renewals next month already has, from the active listings' start days and
the dates eBay gave, and how many free insertions that leaves. That is the most
next month starts with: a listing that ends before then takes its renewal with
it, and new listings aren't known yet. It shows once the listings sync has
run, like the rest of the block.

The count is fbc's estimate, from these assumptions:

- Each new listing, and each Good 'Til Cancelled renewal, uses one. A
  listing renews once a month, on the day of the month and the Pacific clock
  time it started, so every active listing uses one insertion a month. That
  matches eBay's Time Left on the three listings I checked. A listing that
  started on the 29th to 31st is taken to renew on the last day of a shorter
  month, which is a guess. The listings sync saves the date eBay's Time Left
  gives, and when it falls in the month, fbc uses that date instead. Ending
  a listing early doesn't give the insertion back.
- The month is a calendar month in US Pacific time.
- A listing that ended is counted up to the last sync that saw it active.
  One fbc never saw before it ended is missed, so the count may be a little
  low. eBay has no call for the exact number, so the home page has a box for
  the free listings left that the eBay app (or Seller Hub) shows.

To calibrate, run the listings sync, then open Calibrate with the eBay app on
the home page and enter the app's number. fbc works out how far its own count was from it and adds that to the
month's used count; its own count carries on from there. Enter it again any
time, and the new number replaces the old one. A number applies to its month
only: on the 1st the count starts from fbc's own again, so it's worth
entering the app's number once early in each month to check.

Publishing an eBay Draft that would take the projected count past the limit
shows a warning and needs Publish anyway ticked, but still goes ahead. If the
last Check with eBay reported an insertion fee that no discount covered, the
draft page says so too: that is eBay saying the free ones are used up.

When that warning shows, the draft page also lists up to 5 active listings you
could end first, in place of the bare warning. The pool is every active
listing whose renewal is still due this month, since ending one saves that
renewal and nothing else. Mystery boxes, Other Items, listings with more than
one Unit, archived ones and ones whose Unit has sold are left out. The 5 shown
are the ones with the fewest views in the last 30 days, fewest first, and a
tie goes to the sooner renewal. Each row shows the title, price, the listing's
age in days (a young listing has had little time to be seen), when it renews
(your timezone), whether the Unit is also on Discogs, its views and how old
that count is ("checked 6 hours ago"), and **End this one**.

Views come from eBay's Sell Analytics API, kept on each listing by the
**eBay views sync**: the Sync views button on the eBay Listings list,
`flask sync ebay-views`, or the scheduler once a day. It reads views for the
pool above, 100 listings to a call, and only reads. The Listings list says
when it last ran. A listing eBay has no views for, or whose count is more than
3 days old, shows "unknown": it is never read as 0, and it comes after every
listing with a count. A listing with no views at all is a real 0 and comes
first. If views are unknown for the whole pool, the 5 renewing soonest are
shown and the page says so. The views need the permission Connect eBay asks
for (see the top of this page); until it is pressed again, the sync logs
eBay's refusal and the page shows views as unknown.

**End this one** asks to confirm, reads that listing's views again from eBay
and tells you if they changed since the list was made (it never stops the
ending, and says so if it couldn't read them), ends the listing on eBay and
marks it Parked (the date is kept in `parked_at`). A listing ended by a sale or by hand is never parked. fbc
never ends a listing on its own. In Dev Mode the end is refused with the Dev
Mode message. With no such listing, the page shows the warning and Publish
anyway as before.

### Pictures on a Unit

Every Unit has a **Pictures** page (#140): the Pictures link in the Units list's
Links column, the Pictures button on Edit Unit, or the link on an eBay Draft. It
is where to add pictures before there is a draft, and where to take them to
Discogs. They are the same pictures an eBay Draft uses, so what you add here
shows on the draft and what you add there shows here. The page has the same
add, Make main, Remove and Rotate left and right as the draft page; see
[Pictures on an eBay Draft](#pictures-on-an-ebay-draft) for what each does.

**Replacing the pictures.** **Delete all pictures**, near the top of the page,
removes every picture of the Unit, for every marketplace, after a confirmation
that says how many will go. Then add the newer ones. A live eBay listing keeps
its old pictures until you press Revise pictures on eBay. A role other than
Admin needs the new `can_clear` permission on Unit Pictures View to see it
work. Remove asks first too.

**On a phone,** each picture is scaled to the screen instead of shown at its
real size (it is still the full file, and a tap opens it), and the buttons are
at least 44 pixels high.

**Finding Units with pictures.** Every Units list, including the Units to
Draft lists, has a **Pictures** column before Links that counts each Unit's
pictures; a Unit with none shows a bold 0. The column can't be sorted. In the
list's Search, **Has Pictures** set to Yes shows only Units with pictures, and
No only those without. It adds to the list's own filters, so on Units to Draft
(Discogs) it narrows that list to the Units that are ready to draft.

**Finding Units by artist.** Every Units list, including the Units to Draft and
Rebox lists, has an **Artist** filter in its Search, just under Name. Pick an
artist from the dropdown to see only the Units by that artist, sold or not;
"Various" and every other Discogs Artist is in the list. **No Artist** shows
the Units that have none. A Unit with several artists shows under each of them.

A Unit's Artists are copied from its Discogs Release when it is linked to one
(Add Unit, Identify Record, Sync Discogs), and follow the Release if its
Artists change or the Unit is linked to another Release. They are kept when a
sale takes the Release away, which is why a sold Unit can still be found. The
Units list has an **Artist** column after Name; it sorts by the first artist
alphabetically. Units sold before this existed get theirs from the
`backfill-unit-artists` command (see [production.md](production.md)).

**Taking them to Discogs.** fbc can't send pictures to Discogs, because its API
has no photo upload, so they go in by hand, on the Discogs listing: Edit Details,
then Add Photos. The Pictures page helps two ways:

- Each picture is shown at its real size (not a thumbnail, which would upload
  a thumbnail), the right way up, and under a real name such as
  `unit-123-1.jpg`. The number is its place, so `-1` is the main picture. Drag
  one onto Add Photos, or press its Download button.
- **Download all (zip)** gives `unit-123-pictures.zip` with every picture under
  those names, in order. Unzip it and drag the files onto Add Photos from a
  folder, which every browser accepts.

Dragging a picture straight from the page onto Add Photos was tried on a real
Discogs listing: it works in Chrome and not in Firefox, and Safari hasn't been
tried. As far as I can tell this is a limit of Firefox, not something the page
can change. Chrome lets a page offer a dragged picture as a file (a
non-standard feature Firefox hasn't built; Mozilla's bug 570164 asks for it),
and Firefox doesn't let a page attach a file to a drag. I haven't tested a
workaround in Firefox. There, use Download or the zip and drag the files from a
folder, or press Add Photos and choose them, which every browser accepts. The
zip and the page use the shrunk 2048 pixel copies, not the originals.

### The title and item specifics of an eBay Draft

A new eBay Draft's title and item specifics are built from the Unit and its
Discogs release. You can edit both on the draft before publishing: the
**Edit** button on the draft page opens the form, for a Draft of any status, if
you are allowed to edit. What fbc
doesn't know is left out rather than guessed.

The title is Artist - Title, the year, the edition, Vinyl, the type, the
styles and the record's grade, cut to eBay's 80 characters:
"Spyro Gyra - Carnaval 1980 First Edition Vinyl LP Fusion Jazz-Funk VG+".

- Several artists are joined with "/", like "Sonny/Cher". The Artist item
  specific lists them separately.
- A Reissue (the Unit's Pressing says Reissue) shows the master's year, when
  Discogs has one that differs, and then the release's own year after the word
  Reissue: "Artist - Title 1960 Vinyl LP Reissue 1975 VG".
- Over 80 characters, fbc shortens the edition first: "First Edition" becomes
  "1st Edition", "1st Ed." and then "1stEd", and "Reissue" becomes "RE". Then
  it drops the styles, then the year after Reissue, then the edition, and cuts
  what is left.
- A grade of "NM or M-" is "NM" in the title. The Record Grading item specific
  keeps the full wording.
- Release Year is the release's year, or the master's when the release has none.
- eBay takes at most 65 characters in an item specific's value (Release Title
  is the usual one to go over). fbc cuts a longer value at a word when it
  builds the specifics, so a long Release Title is shortened, not refused. The
  Edit form won't save a value over 65 characters, and Check with eBay and
  Publish name the specific that is too long, so a Draft made earlier can be
  shortened by hand.

Releases Discogs files under the Classical genre (or the Opera style) also get
Composer, Conductor and Performer Orchestra item specifics, and a title that
starts with the composer's and conductor's surnames: "Strauss/Karajan - Also
Sprach Zarathustra 1975 Vinyl LP VG". They come from the credits on the
Discogs release. fbc uses credits with a role (Composed By, Written-By, Music
By, Conductor, Orchestra, Ensemble), and a main artist with no role only when
its name says it is an orchestra. If Discogs doesn't say who composed or
conducted, or lists several composers or conductors, that name is left out
of the title and the specific is left blank or lists them all. With neither
name, the title uses the artists as usual. Check these against the record,
since credits on Discogs are inconsistent.

fbc keeps the credits with the release: a sync saves them, and a classical
release synced before that gets them from Discogs once, when its first eBay
Draft is made. Nothing from Discogs goes in the description. A sync only reads
releases it hasn't seen, so to fetch the credits of every classical release
now, run this once after updating, and again if some couldn't be read:

```bash
flask --app fbc backfill-credits
flask --app fbc backfill-credits --apply
```

It lists the classical releases with no credits, and with `--apply` fetches
each from Discogs (one call each, so use `--limit` to do some at a time).
To read again the releases that already have credits and replace them, such
as after a fix to how credits are kept, add `--overwrite` (and don't use
`--limit` with it, since each run starts from the first release).

### Pictures on an eBay Draft

A Unit's pictures are kept by fbc, on the server, not only on eBay (#140).
They belong to the Unit, so a Discogs listing can use the same ones later;
an eBay Draft shows and uses its Unit's pictures. For each picture fbc
keeps the file you added and a copy shrunk to 2048 pixels on the long side,
which is what goes to eBay. The folder they're in is `PICTURES_DIR`; without
it the draft page says pictures can't be kept (see
[Running fbc in production](production.md)).

**Replacing the pictures.** While a Draft is still a draft, **Delete all
pictures** above the pictures removes every picture of its Unit, for every
marketplace, after a confirmation that says how many will go. Remove asks first
too. On a phone each picture fills the screen width and the buttons are 44
pixels high. A role other than Admin needs the new `can_clear_pictures`
permission on eBay Draft Model View to use the button.

Add pictures with the file chooser on the draft page and Add pictures. On a
phone, **Take photo** opens the camera; each shot is added to the list, so you
can take one after another. The file chooser picks from the photo library, and
you can choose several at once. Choosing or taking more adds to the pictures
already shown; a picture that is already there is ignored. The button says how
many are waiting ("Add 3 pictures"). Pictures show as small previews with
Rotate left, Rotate right and Remove buttons, and **Clear all** empties the
list. A sideways or upside down photo can be turned first. The turning happens
in your browser when you press Add pictures. A file the browser can't show has
no Rotate buttons and is added as it is. A photo that is only upright through its phone's
orientation tag is turned upright when it's kept, so it doesn't come out
sideways. A file that isn't a picture is refused with a message and the others
are still added. There can be up to 24.

Nothing goes to eBay when you add a picture. **Check with eBay** and **Publish
to eBay** first send eBay any picture it doesn't have, and then list the
draft. A picture that fails to send stops the check or publish, with eBay's
reason, and the ones that did send aren't sent again next time. fbc remembers
the address eBay gives each picture, but only for 30 days, because it isn't known
how long eBay keeps a picture no listing uses; an older one is sent
again, which is harmless.

**Revising the pictures on a live listing.** Changing a Unit's pictures
doesn't change a listing that is already on eBay (#274). On the Unit's
Pictures page, a Unit with a live eBay listing has **Revise pictures on
eBay**. It first says how many pictures eBay shows now and how many the
listing will have, then **Send the pictures to eBay** uploads any eBay doesn't
have and sets the listing's pictures to the Unit's, in the same order. The
title, price and description aren't touched. The same link is in the Links
column of the eBay Listings list, next to the listing, its Unit and its
Pictures; it isn't shown for an ended listing or a mystery box. It refuses, saying why, for a
Unit that is sold, a listing that has ended or a mystery box, a Unit with no
pictures, or when eBay won't allow the change. In Dev Mode nothing is sent.

Each picture has Make main, Remove and Rotate left and Rotate right buttons.
Rotate turns the stored files 90 degrees (each turn is saved again at high
quality, so a picture turned many times loses a little), and the turned
picture is sent to eBay next time. Remove deletes the picture from the Unit,
for every marketplace, and its files from the folder. These change drafts
only, not listings that are already published. Adding, turning and removing
pictures all work in Dev Mode, since they stay on this machine; only sending
to eBay is turned off.

#### Copying pictures down from eBay listings

Units listed before fbc kept pictures have none stored. `flask pictures-import`
copies each eBay listing's pictures down to the Units linked to it, active
or ended, so they can be used again, such as for a Discogs listing (see
[Running fbc in production](production.md#pictures) for running it on the live
server). It reads each listing's pictures from eBay, fetches the files, and
keeps them as the Unit's own, in the listing's order:

```bash
flask --app fbc pictures-import
flask --app fbc pictures-import --apply
```

The first only reads the listings and says what it would do. Things to know:

- A Unit that already has pictures is left alone, so it is safe to run again
  and a second run only does what the first couldn't. Every Unit of a listing
  with several gets the same pictures.
- Sold Units are left out, since they can't be listed again; `--include-sold`
  adds them. Mystery boxes have no Units linked, so they have nothing to copy
  to.
- A listing is all or nothing. If eBay can't be read for one, or one of its
  pictures can't be fetched or isn't a picture, that listing is skipped with
  the reason and nothing of it is kept, so the next run tries it again.
  eBay only tells about an ended listing for a while after it ends, so an old
  ended one may be unreadable.
- `--limit 20` reads at most that many listings, and `--item 123456789012` does
  one. It is one eBay call for each listing, and one for each picture.
- The copies have no eBay address saved, so publishing a draft for the Unit
  sends eBay the stored file, not the old listing's address.
- The pictures come from the address eBay gives, which may not be the largest
  size the seller originally uploaded.
- Dev Mode refuses, as it does for every eBay call.

### Ship This

Once the label is bought on eBay, Ship This on an order records its Sales
Receipt, marks its Units sold, takes the supplies used out of stock and
removes each Unit's own copy from Discogs. An order can have several items:
it finds every Unit on the order's listings, as many as were bought from
each. Order syncs keep every item; an order synced before fbc did only knows
its first, so Sync the orders again if Ship This says eBay has more. When
it can't tell which Units an order sold, it says why and links to adding
the Sales Receipt by hand.

The order list has a Ship This button for each order not shipped yet, and a
button to its Sales Receipt once it is. On a phone the order lists (eBay and
Discogs, and Orders to Ship) show only the Title, the price and that button, so
Ship This is on screen without swiping; the other columns are still there on a
computer. The Title shows every item on an order
of several. When the buyer has other orders without a Sales Receipt from the
same week, Ship This lists them; tick the ones going in the package.
They get one Sales Receipt, dated the first order, with every order's
earnings, and the supplies for one package.

eBay charges shipping on each order. Buy one label, on any of the orders,
for the package. Ship This shows what the buyer paid for shipping, what the
label cost, and how much to refund on one of the orders on eBay to pass on
the saving. Reload the page once it's refunded, so the refund is in the
earnings.

On a phone the Ship This pages (eBay, Discogs and Other Item) show each order,
Unit and supply as a small card with its labels instead of a wide table.
Buttons and fields are bigger, Net Sold and the counts bring up a number
keypad, and **Ship** and **Cancel** stay at the bottom of the screen, so
Ship is always in reach however long the page is.

### Ship This for a Discogs order

The Ship This link on a Discogs Order (the Discogs Orders list, or Orders to
Ship (Discogs)) does for it what Ship This does for an eBay order, in one
Sales Receipt for the order:

- It finds the Units from the order's items. Every item must link to a Unit
  that isn't sold yet; if not, it says which and links to adding the Sales
  Receipt by hand. A cancelled order can't be shipped.
- **Label cost** is optional: what the label cost, from its receipt (Pirate
  Ship, or Discogs's own labels). Discogs's API doesn't give it. The buyer's
  shipping charge is on the page, and as you type, it says how far over or
  short of the label that is. The Sales Receipt gets a shipping label line for
  the cost, which counts under Shipping labels in the earnings totals.
- **Net Sold** starts as Discogs's total (items, shipping and any tax) less its
  selling fee and the label cost, and follows the label cost as you type it
  until you change Net Sold yourself. Discogs's API has no payment processing
  fee, so change it to what you really kept. The Sales Receipt shows the sale,
  Discogs's fee and the label as lines, and any difference as a manual
  adjustment.
- Sold Price is the items' prices, without shipping, as for eBay.
- It takes the supplies you used out of stock and can remove each Unit's own
  copy from the Discogs collection, as for eBay.
- It marks the Units sold. It does **not** change the order on Discogs:
  invoice it and mark it shipped there, and the next sync shows the status.
- Discogs orders aren't combined: Discogs already puts everything one buyer
  bought in one order.
- If a Unit on the order is still listed on the other marketplace (or fbc
  couldn't end it), the page warns you at the top. The eBay Ship This page
  does the same for a Discogs listing.

Sales Receipts, the Sales Receipts list, a Unit's page and the home page's
Sales by marketplace table all show Discogs sales next to eBay's. A Sales
Receipt of a Discogs order has no Refresh Earnings: there is nothing more to
ask Discogs.

### Sales in person, and Notes on a Sales Receipt

A sale in person has no eBay or Discogs order, so add its Sales Receipt by hand
(Sales Receipts, then Add) and link its Units to it. A Sales Receipt has a free
text Notes field on its forms, its page and in the search, for what the receipt
can't say itself, such as "sold in person to a friend".

The home page's Sales by marketplace table always has eBay and Discogs rows,
even with no sales. Its "Other" row counts the Sales Receipts with no
order of either kind, and shows only when there are some. Each row links to the
Sales Receipts list filtered to it, archived ones included, as the table counts
them. In the search those filters are "Has an order" under eBay Orders, "Has an
order" under Discogs Orders and "Has no order" under eBay Orders. A Sales
Receipt is for one marketplace: the form refuses one with both an eBay order
and a Discogs order.

### Payment methods and their fees

For a sale in person, Sales > Payment Methods lists how a buyer can pay: Cash,
PayPal, Venmo, Cash App and Zelle to begin with. Each has a Fee Percent and a
Fixed Fee, such as 2.29 and 0.09 for 2.29% + $0.09, and an Active box; untick
it to stop offering a method on new receipts. All start with no fee, so type in
what each really charges. Add a row to take another system. fbc doesn't take
the payment: it records how it was paid and works out the fee.

A Sales Receipt has a Payment Method, a Payment Reference (the payment app's
transaction ID) and a Payment Fee (if different). When you save it with a
method, fbc works out the fee from Sold Price, and saves it as a "Payment fee"
line, like eBay's fees. Type Net Sold before the fee: fbc takes the fee off,
so Net Sold, the receipt's Earnings and the reports (as "Payment fees")
include it. A receipt with no other lines gets a sale line too, so the lines
still add up. If the real fee differs, type it in Payment Fee (if different);
it replaces the worked-out one. A method with no fee adds no line, and
changing the method or fee later moves Net Sold by the difference. Receipts
saved before this show no change.

### Selling on both eBay and Discogs

A Unit can be listed on eBay and Discogs at once. When it sells on one, fbc
ends the other listing by itself, right after an orders sync saves the sale
(the scheduler runs them every 10 minutes for eBay and 15 for Discogs):

- **Sold on eBay**: the Unit's Discogs listing is deleted, whether it is For
  Sale or a Draft.
- **Sold on Discogs**: the Unit's eBay listing is ended, and an eBay Draft that
  hasn't been published is deleted.
- Every try is kept in the Ended Listings list (Sales menu): the Unit, the
  order that sold it, what was ended and what happened. Ended Listings is
  also where to look to see what fbc did.
- It only counts a sale made while the other listing was up, so an old order
  never ends a listing you made after a return. An order cancelled on Discogs
  ends nothing.
- A listing with several Units on it (an eBay listing with a quantity) is left
  alone until every one of its Units has sold, since the order doesn't say
  which Unit went. Mystery boxes pick their Units at Ship This, so they
  aren't ended either.
- If Discogs or eBay refuses, or fbc isn't connected, the sale is still
  recorded as usual. The failure shows as a row in Ended Listings with
  status failed, a red "Sold twice?" banner on the home page, and Listings to
  End by Hand under Tasks. fbc tries again after every orders sync, and the
  task clears once the listing is gone (ended by fbc, by you, or on its own).
- A listing that is already gone counts as ended.
- In Dev Mode nothing is ended, and the log says so.
- A Unit sold at the Point of Sale ends both listings too (see Point of Sale).

This can't be airtight. Both sites can sell the Unit between two syncs, so it
shrinks the chance of selling a Unit twice and doesn't close it. If an eBay
order comes in, run Sync on eBay Orders by hand, as before, to end the
Discogs listing sooner. Discogs allows far more requests than the orders sync uses, so
its interval can be cut with the scheduler settings in [Running fbc in production](production.md) if the
window matters.

### Mystery boxes

Some listings sell several random Units from one Storage Box with each sale,
like "5 albums selected at random". On the listing's edit page, set Mystery
Box: Pick From Storage Box and Mystery Box: Units Per Sale. Set both, or
neither. No Unit is linked to such a listing. When eBay relists it, fbc keeps
both settings.

Ship This on a mystery box order picks the Units, as many as the sale's Units
per sale times the boxes bought, from the Storage Box's unsold Units. It
leaves out Units with a listing of their own that is still active, and
prefers records whose release or master this buyer didn't get on an earlier
Sales Receipt. The picks show as a pull list:

- Re-roll replaces one pick with another random one, for a record that's
  damaged or missing.
- To swap one for a Unit you choose, type that Unit's id in its Swap in Unit
  box and press Apply swaps.
- The picks stay on the page, so posting it again doesn't re-roll them. Reloading
  the page after Ship This first opens it does. Nothing is saved until Ship.
- If the box has too few unsold Units, Ship This says how many are missing and
  can't ship. Restock the box, or pick the rest from another Storage Box with
  Pick from it.

Ship records one Sales Receipt for the order, linked to every picked Unit,
and marks them sold, takes out supplies for all of them and removes each
Unit's own copy from Discogs. The receipt's price is split evenly over the
Units.

Sales > Mystery Boxes shows how many
more boxes the Storage Box can fill: its unsold Units without a listing of
their own, divided by the Units per sale, rounded down. eBay keeps selling as
many boxes as the listing's quantity says, so lower the quantity on eBay when
it runs out. fbc doesn't set it for you. Listings that have ended aren't on
the Mystery Boxes page.

### Other Items

Not everything sold on eBay is a record: your own things and estate-sale finds
sell there too. The eBay listings sync reads each listing's eBay category.
Music > Vinyl Records is a record's, which gets a Unit as always. Any other
category makes an **Other Item** (Sales > Other Items), with the listing's
title as its name. Other Items are kept apart from records:

- Their listings and orders leave the eBay Listings and eBay Orders lists. An
  order for one still shows on Orders to Ship (eBay), until it's shipped.
- They are never in record stock, cost or profit, or in the Sales by
  marketplace table on the home page. The Other items line has what they sold:
  how many, the Sold Price and Net Sold of their Sales Receipts, and a profit.
- Cost is blank, and stays blank unless you enter it on the Item. With no cost
  an Item has no profit. Enter a cost later and its sale joins the profit.
  A Sales Receipt for several Items has a profit once every Item on it has a
  cost.
- Shipping supplies used on an Other Item's sale come out of the home page's
  Supply cost and are taken off that sale's profit, so they don't lower record
  profit. This only works for supplies with a Cost Per Use on the Supply List:
  one without stays in the shop-wide supply cost.
- Lot costs aren't split between records and Other Items. An Other Item can
  also be added by hand.

A listing that has a Unit, an eBay Draft or is a mystery box stays a record's
whatever its category, so a record listed in the wrong category doesn't vanish.
The sync only needs eBay's category for a new listing. If it can't be read, the
listing stays a record's until `flask --app fbc sort-other-items` reads it.

**Ship This** on an Other Item's order records its Sales Receipt, marks the
Item sold and takes the supplies out of stock, with no Units and no Discogs
step. It offers every supply set as Used For shipping (the label roll, packing
tape), with none filled in: enter how many were used, since a record's size
doesn't apply. Other packaging can be added as ordinary Supplies. An order that
mixes records and Other Items can't be shipped this way: Ship This says so and
links to adding the Sales Receipt by hand. Orders of Other Items aren't
combined into one package.

An order whose listing has no Unit, no eBay Draft and isn't a mystery box, and
isn't an Other Item yet (an old order that was left alone, even if eBay's listing is long gone), gets a page on Ship
This that offers to make an Other Item of it, with no cost (and adds the listing back, ended and archived, if fbc no longer has it; an order from before fbc kept items, which knows no listing, gets one made for it from the order), and then ship it.
If it is a record, it links to adding the Sales Receipt by hand instead.

#### Sorting the listings already there

Run this once after updating, and again if a listing couldn't be read:

```bash
flask --app fbc sort-other-items
flask --app fbc sort-other-items --apply
```

It reads the category of each listing that has none (one eBay call each, so
use `--limit` to do some at a time), and with `--apply` makes an Other Item
for each one outside Vinyl Records. Orders for them are already in fbc, and
now show on Other Items. An order that already has a Sales Receipt, made by
hand, marks its Item sold with that receipt, unless a Unit is on the receipt
too. Without `--apply` it only says what it would do. It is safe to run again:
a listing that is sorted is skipped, and no listing gets two Items. It does
nothing in Dev Mode, since it reaches eBay.

### Shipment tracking

Each Discogs Order shows its carrier and tracking number too, linked to the
page Discogs gives for it. fbc only reads them from Discogs with the orders
sync. It never sets the tracking number or the order's status, so the
number comes from your Discogs label, Pirate Ship (which also marks the order
shipped) or you on the Discogs site. The Ship This page shows it, and the
orders list can search on it.

Each eBay Order shows its carrier and tracking number, linked to the
carrier's own tracking page (USPS, UPS, FedEx and DHL; any other carrier
shows as text). They come from eBay with the orders sync, so an order shows
them after the first Sync (or Sync New) that runs once its label is bought.
The list's Tracking column is blank until then.

fbc doesn't show whether a package has moved or been delivered. eBay only
gives the number and carrier, and the progress is the carrier's to give, which
needs a carrier account and keys. Click the link to see it. fbc can't print a
label again either: eBay has no way to do that for a label bought on eBay, so
open the order's Order Id link and use the label link there.

In Dev Mode nothing is fetched, so orders only show tracking that was already
synced.

### Combining old Sales Receipts

Before Ship This handled several Units, such shipments were recorded by hand,
as a Sales Receipt per Unit of one order, or a receipt per order of one
package. Each is one Sales Receipt now. To find them and put them together:

```bash
flask --app fbc combine-receipts
```

It finds receipts that share an order, and orders that went in another
order's package: eBay's lines show their sale but no label of their own,
and the buyer has an order with a label within three days. It shows each
group and how the home page's numbers change, and only saves with
`--apply`. `--receipts 516,517` combines just those receipts. To combine
receipts it doesn't find, select them in the Sales Receipts list and choose
Combine.

A combined receipt covers every order and Unit, and the supplies used. Its
Sold Price is the orders' prices and its Net Sold the receipts' added up.
It keeps the receipts' earnings lines when all of them had lines. Otherwise
it has none: Refresh earnings, or run `backfill-earnings`, to get them from
eBay.

The home page splits a receipt of several Units between them by what each
sold for, rather than evenly. That's the price on the order, or for a
combined receipt the Unit's share of its old receipt. Failing that, it's the
listing's asking price, then its Retail Price, and last the average of the
receipt's other Units.

**Sold Price on a Unit.** The first thing the split looks at is the Unit's own
Sold Price, on Edit Unit (it isn't on Add Unit). Ship This and Combine fill it
in. Change it only when the split of a receipt is wrong, for example a sale in
person of several Units whose Retail Prices don't show what each one sold for.
It only changes how the receipt's money is shared between its Units, so each
Unit's sold-for figure and the profit by Purchase Lot and Storage Box. The
receipt's own totals stay the same. On a receipt with one Unit it does
nothing.

### SKUs on old listings

Listings made from eBay Drafts get `fbc-<unit id>` as their SKU (Custom
label), so fbc can tell which Unit they are. For older listings, `flask --app fbc set-listing-skus` sets it from the Unit linked to each listing. It
only shows what it would do until you add `--apply`, and lists the listings
it can't set, with why, in a CSV. See
[Running fbc in production](production.md) for the live run.

### Earnings

A Sales Receipt keeps how its order's earnings add up to Net Sold, as eBay's
Finances API gives them: the sale, each fee eBay took out of it (final value
fee, regulatory fee and so on), the shipping label, refunds and other
charges such as ad fees. A refund is the whole amount given back to the
buyer, with any fees eBay credited back as lines of their own. Ship This
saves them with the receipt, and the receipt's page shows them.

The lines always add up to Net Sold. When Net Sold is typed in, or edited
later, and differs from eBay's lines, a manual adjustment line makes up the
difference. A receipt with no lines from eBay (dev mode, eBay unreachable, or
added by hand) has none at all, and reports count its fees as not broken
down.

So does a receipt whose eBay order is on other receipts too, from splitting
an order of several Units into a receipt per Unit by hand. eBay's earnings
are for the whole order and can't be split between them, so Refresh earnings
and the backfill leave those receipts alone until they're combined (see
Combining old Sales Receipts). Their page says so.

A receipt of several orders keeps the earnings of all of them, and each
line says which order it came from.

A refund or a label bought after shipping changes an order's earnings. Refresh
earnings from eBay, on the receipt's page, reads them again and shows what
would change. Saving replaces the lines, and changes Net Sold to eBay's total
unless you untick that. It's off in dev mode.

While a return request or a payment dispute is open, eBay holds the sale's
money, so its total is low until it closes. If the buyer never sends the item
back, eBay releases the money and doesn't charge for the unused return label.
Refresh earnings says when eBay is holding money, and leaves the Net Sold
change unticked. Refresh again once it's closed.

Receipts from before this was added have no lines. To fill them in from eBay,
newest first:

```bash
flask --app fbc backfill-earnings
```

It only shows what it would do. Add `--apply` to save. Where eBay's total
differs from Net Sold, often a refund that wasn't recorded, it keeps Net Sold
and adds a manual adjustment; check those receipts with Refresh earnings, or
add `--update-net` to take eBay's total for all of them. `--since 2025-01-01`
and `--limit 50` run it in parts. eBay may no longer have older orders' sales,
and those receipts are left as they are. So are receipts eBay is holding money
on, until a later run. Run it in the live container like
`setup-db` (see [Running fbc in production](production.md)).

## Supplies

The packing supplies sales use up, and Purchase Orders to restock them.

A Purchase Order is one order, with its whole price. It can restock any
number of supplies: save the order, then add each supply from the order's
page, under Supplies On Purchase Order, with how many came. That many are
added to the supply's Quantity (count packs, like rolls, not the uses in
each). Changing or removing one takes the difference back out. Orders
from before this have no quantity, since the Supply List already counted
them. Anything else on it, like record crates, is an Expense
on the order: add it from the order's page, under Expenses. Those come out
of the order's price, and the rest is the order's Supply Cost. The
Expenses on an order can't come to more than its price.

Supply Use records each time stock changes, with its date: Ship This, Add
Unit, Purchase Orders (counted below 0, as Purchase Order), edits to Quantity
on the Supply List (a stock-take, which can count below 0) and Reconcile
Supplies. Each supply's page lists its own. It
starts from when this was added, with nothing before.

Cost Per Use on a supply, set by hand, is what one use costs, for costing
each sale's supplies.

### Reconcile Supplies

Ship This and Add Unit take supplies out of stock by estimate, so the Supply
List drifts from what's on hand. Under Supplies > Reconcile Supplies, count
what's on hand and enter it for any supplies, then check the differences and
save them all at once. For a roll, enter how many are on hand, counting the
one in use, and about how many uses are left on it.

Supply Use keeps each difference apart from Supply List edits, so you can
see which estimates drift. Purchase Orders aren't changed. Ship This's and
Add Unit's "There aren't enough" messages and the home page's reorder banner
link here.

## Expenses

Business costs that aren't Purchase Lots or Purchase Orders, like an eBay
Store subscription, equipment, booth fees or mileage, under Supplies >
Expenses. Each has a date, category and amount, and optionally a vendor, a
note and a link to the receipt.

The categories follow Schedule C's lines, so a year's totals map onto the
tax form. `EXPENSE_CATEGORIES` in `config.py` changes them.

For mileage, enter Miles and leave Amount blank: it's Miles × `MILEAGE_RATE`
from `config.py`, or the Rate Per Mile typed in. Each expense keeps the rate
it was entered with, since the IRS changes it every year.

Packing supplies still go on a Purchase Order, so the Supply List stays
right. Something bought on a Purchase Order along with supplies is an
Expense on that order (see [Supplies](#supplies)), so its cost isn't counted
twice. Deleting the order keeps its Expenses.

Equipment is recorded when it's bought; depreciating it is left to the
accountant.

The home page takes expenses off the total net profit, with a total per
category. Its total supply cost leaves out the Expenses on Purchase Orders.

## Events

An Event is one pop-up or show where you sell in person, under Supplies >
Events. It has a name, a start date, an end date (the same day for a
one-day Event; recurring Events are a new Event each time), an entry fee and
a sales tax rate. There's no venue.

- **Entry Fee.** Saving an Event with a fee makes an Expense in Fees, dated
  on the start date and linked to the Event. Change the fee, the name or the
  start date and the Expense follows; clear the fee and it goes. Deleting
  the Event deletes it too. Edit the entry fee on the Event, not on the
  Expense: the Event puts it back on its next save.
- **Other costs.** An Expense has an optional Event field, for a cost that
  belongs to one Event, like a table. Shared costs stay unlinked. Deleting
  an Event keeps those Expenses, unlinked.
- **Sales Tax Rate.** A percent you type in, like 8.25: the rate where the
  Event is. A new Event starts with `EVENT_SALES_TAX_RATE` from `config.py`.
  FBC doesn't look rates up. Sales tax is money you owe, so it's kept out of
  sales and profit.
- **Active.** One Event at a time can be marked Active. That's the one the
  Point of Sale and tag scans use. Marking an Event Active clears the
  others.

## Adding fbc to your phone's home screen

fbc can be installed like an app: an "FBC" icon on the home screen that opens
full screen, without the browser's address bar. It is the same site, so
it needs the address to be HTTPS (the live address is). What it saves on the
phone is under [What stays on the phone](#what-stays-on-the-phone).

- **iPhone** (Safari or Chrome): open the site, tap Share, then Add to Home
  Screen. In Chrome the Share button is in the address bar, and it needs
  iOS 16.4 or later. Chrome is checked to work; other iPhone browsers aren't.
- **Android** (Chrome): open the site, tap the menu (three dots), then Install
  app (or Add to Home screen).

The icon is plain, FBC in the app's colours, until there is a logo. A dev copy
is named "FBC dev", so the two can't be mixed up.

Pages always come from the server, so there is nothing to go out of date. With
no signal, you get a page saying "You're offline" and a Try again button; the
installed app doesn't work offline yet.

After a new version is deployed, a bar at the bottom of the screen says "New
version. Tap to refresh" the next time the app is opened. Nothing reloads until
you tap it, so a page you are in the middle of isn't replaced. Tap it when
you're ready.

### What stays on the phone

- **Signed in for 30 days.** A phone stays signed in for 30 days after its last
  visit, even when the app or browser is closed. The phone's own screen lock is
  what protects it, so use one. To sign a lost phone out, the person who runs
  the server changes `SECRET_KEY`, which signs every phone and browser out (see
  [production.md](production.md)).
- **What is saved.** Only what a price tag or a table sign already shows: a
  Unit's number, artist, title, pressing, grades, Storage Box and Retail
  Price, and, once the Point of Sale can work with no signal, sales waiting
  to send. Today that is the Point of Sale's cart. Never a cost, a purchase
  price, a buyer, a receipt, or anything from eBay or Discogs. The pages
  themselves always come from the server.
- **Signing out clears it.** Logout removes the saved cart (and later the saved
  Units) from that phone. Your preferences, such as which columns a list
  shows, stay. If sales are waiting to send, Logout says so and doesn't sign
  you out until they are sent, so none is lost. A phone whose sign-in simply
  runs out keeps its saved data until you sign in again or sign out, because
  a waiting sale must still be sent.

### Taps and waiting

A button, and the links that work like one, dip a little when you press them,
so you can tell the tap landed. After a tap on a link or a form's button, a
thin blue bar creeps across the top and the page dims until the next page
arrives. A quick page doesn't show either. Pressing a form's button again
while it is still sending does nothing, so a slow Ship This can't be sent
twice. If a page never answers, the bar and dimming go away after 15 seconds
and you can press again.

### Add and Edit forms on a phone

On a narrow screen each row of an Add or Edit form is stacked, with its label
above the field, so every field is the width of the screen. Price fields (a
Unit's retail and sold price, an eBay Draft's price) and the draft's weight
bring up a number keypad. Other number fields keep the full keyboard, because
the iPhone's number keypad has no minus sign.

## Point of Sale

Sales > Point of Sale is the screen for the table, built for a phone or tablet.
It needs an Event marked Active (see Events). Everything you do on it is a
cart of Units; **Save sale** turns the cart into one Sales Receipt. It's for
records only: Other Items are never on it.

**Adding a Unit.** Only an unsold Unit can be added, by any of these:

- **Scan a tag.** The phone's camera app opens the tag's `/u/<id>` link, and
  while an Event is active that adds the Unit to the cart. The page's own
  **Scan** button reads a tag in the page itself: with Chrome's own QR reader
  where there is one, and with a bundled one (jsQR) in Firefox and Safari. The
  camera only works when the site is opened over `https`; otherwise use the
  phone's camera app.
- **Type to search.** For a Unit with no tag, such as a discount bin record.
  Type part of the artist or title, in any order ("train coltrane"). It looks
  at the Discogs artist and title the tags use and at the Unit's own name.
  Each result shows artist, title, pressing, grades, Storage Box and Retail
  Price, so you can pick the right copy.
- **Storage Box.** Pick a box to limit the search to it. With a box and
  nothing typed, it lists what's in the box.
- **Unit #.** Type a Unit's number and press Add.

**Prices.** Each Unit starts at its Retail Price. Set a final price per item
for a haggled sale, or type a **Total for the cart** and it's spread over the
items in proportion to their Retail Prices (the weighting a combined Sales
Receipt uses), to the cent. Each Unit keeps its own Sold Price.

**Sales tax.** The rate starts as the Event's and can be changed for this
sale. The tax is worked out on the items' prices and saved on the Sales Receipt
as Sales Tax, apart from Sold Price. It isn't part of Sold Price, Net Sold or
profit, since it's money you owe. The page shows what the buyer pays.

**Payment.** Choose the Payment Method and type its reference (the payment
app's transaction ID), if any. The method's fee is taken off as a fee line on
the receipt, as in Payment methods and their fees above, worked out on the
items' prices. If the fee really came to something else, type it in **Fee, if
not the usual**.

**Saving.** The receipt is dated today and shows the Event as where it sold.
The Units are marked sold, each with its Sold Price. The cart is kept in the
phone, so reloading the page or losing signal doesn't lose it. Each cart has
an ID made by the page, so pressing Save twice, or again after a lost
reply, saves one receipt. If a Unit sold meanwhile (on eBay, say), Save
refuses the cart and says which.

**Online listings.** Once the sale is saved, fbc ends each Unit's eBay and
Discogs listings and deletes an unpublished eBay Draft, the same as when a
Unit sells on the other site (see "Selling on both eBay and Discogs"). Nothing
comes down when a Unit is only in the cart or an Event is marked active. It
happens in the background, right after Save, so the page answers at once even
if eBay or Discogs is slow or down; the result shows in Ended Listings, with
Sold On "In person" and the receipt. If an end fails, the sale is still saved,
and the failure shows in the To do banner and under Tasks until the listing is
gone. fbc tries again after every orders sync, or you can end it by hand. In
Dev Mode nothing is ended, and the log says so.

## Reports

The Reports menu shows money for a chosen period, where the home page shows
all time: Profit & Loss, Inventory, Lots, Sales, Aging, Supplies and Events, with
break-even figures, charts and CSV downloads.

### The period

Pick a preset (this month, last month, quarter to date, year to date, last
year, last 12 months or all time) or a From and To date, both included, and
group the columns by month or quarter. The period is in the page's address
(`?period=ytd`, or `?from=2026-01-01&to=2026-06-30&group=quarter`), so a
report can be bookmarked. The year is the calendar year. A date that isn't
understood falls back to year to date, with a note.

### Profit & Loss

- **Sales** for the period, split into eBay, Discogs and Other (Sales Receipts
  with no order): how many, Sold For, Fees, Fee % and Net Sold, and the cost
  of the Units sold.
- **Profit**, worked out two ways side by side. **Cost of goods** is Net Sold
  less the cost of the Units sold in the period (each Unit's share of its
  Purchase Lot's price, shared evenly), supplies and Expenses. It leads,
  because it asks whether what sold, sold at a profit, so buying a big Lot in
  December doesn't make the year look like a loss. **Cash** is Net Sold less
  Purchase Lots bought, supplies bought and Expenses, each on its own date.
  Over all time, cash profit is the home page's net profit.
- **Expenses** by category, and the figures **by month or quarter**.
- **Other Items** are never in the record figures. Their sales are shown apart,
  with a profit only for those that have a cost.
- **Break-even** (see below).
- **Download every record as CSV** gives one row for each Sales Receipt (Other
  Items' marked as such), Purchase Lot, supply order (its price less its
  Expenses) and Expense dated in the period, for an accountant.

A Sales Receipt with no Units still counts in the sales, as in the home
page's Sales by marketplace, so the report can differ from the home page's
Net profit (which adds up Units) by that receipt's Net Sold.

A Unit's cost is recomputed from its Lot as it is now, so adding a Unit to an
old Lot changes the past periods' cost of goods. Archived records count.

### Events

Is each Event profitable? One row for each Event that starts in the period,
or pick one Event (it ignores the period), best profit per day first, green
for a profit and red for a loss. Each row has Units sold, Sold For, payment
fees, Net Sold, the cost of the Units sold (their share of their Purchase
Lot's price, as in Profit & Loss), the Event's entry fee, other Expenses
linked to it, and profit worked out two ways side by side. **Cost of goods**
is Net Sold less the Units' cost and the Event's Expenses, and leads. **Cash**
is Net Sold less the Event's Expenses only, since Lots aren't bought for an
Event. Sold For and profit are also shown per day, counting every day of a
multi-day Event, so Events of different lengths compare.

Sales tax collected is shown on its own and is in neither sales nor profit:
it is money to remit. Other Items never count. There is no sell-through
figure, as every Event gets the whole collection. An Event with no sales
still shows its entry fee as a loss. Download CSV gives the same table.

### Inventory

Stock for the period, in Units, cost and retail price: **opening stock**,
what was **bought** (Units on Purchase Lots dated in the period), what was
**sold** (Units on Sales Receipts dated in the period) and **closing stock**,
for the whole period and for each month or quarter. A Unit's cost is its share
of its Purchase Lot's price, shared evenly, so the Sold line is the cost of
goods sold in Profit & Loss. Retail is the Units' listed prices as they are
now. Archived Units count; Other Items never do. A Purchase Lot with no Units
adds nothing here, though it's in Profit & Loss's Lots bought.

For a period that ends today or later, closing stock is the home page's Units in
stock. A note under the table counts the Units that don't fit and how they're
treated:

- A Unit with no Purchase Lot is in stock from the beginning, at no cost.
- A Unit marked sold with no Sales Receipt has no date to leave stock on, so
  it's left out.
- A Unit sold before its Purchase Lot's date still counts, so stock can dip
  below zero for a while. Check those dates.

### Lots

The Purchase Lots bought in the period, newest first, with the same
figures the home page uses: price, Units, cost per Unit, sold, in stock, the cost of what's
still in stock, Sold For, Net Sold, profit and ROI, and a totals row. Their
sales are all the sales so far, not just the period's, because a Lot's result
isn't known until it's sold. Click a heading to sort.

Two forecasts sit side by side. Both start from the Lot's **profit so far**
(Net Sold less the Lot's price), so neither is profit *still to come*: it is
the Lot's whole result, past and future.

**Best case** (the CSV calls it "Forecast profit (if all sells)") is what the
Lot makes if every Unit in stock sells: profit so far, plus what the Units in
stock are expected to net. A Unit in stock is expected to
net its retail price times a *realization rate*, the net the Lot's sold Units
brought in per dollar of their retail price. The Lot's rate is blended toward
the shop-wide rate (all sold Units, in all Lots, all time) by how many Units
the Lot has sold: (Units sold × Lot rate + 5 × shop rate) ÷ (Units sold + 5).
A Lot with no sales yet uses the shop rate alone, and its cell carries a small
`*`. A Unit in stock with no retail price is expected to net the Lot's average
net per Unit sold, or the shop's if the Lot has none sold. Only sold Units
with a retail price count toward a rate, and a Unit marked sold with no Sales
Receipt counts nowhere. The column is blank when the Lot has nothing in
stock, or when no Unit with a retail price has sold anywhere. It assumes every
Unit in stock sells, which the shop's history says is optimistic.

**12 months** (the CSV's "12-month forecast") is more cautious. It counts only
the share of the stock's expected value that has historically sold within 12
months:

> 12 months = profit so far + share × the net expected from the Units in stock

The share comes from the shop's own history, so it changes as the shop's sales
do. Take the date 12 months ago. For every Lot dated at least 30 days before
it, work out the Best case forecast as it would have been then: only sales on
or before that date count, for the Lot's rate and the shop's, and the Units in
stock then are those unsold or sold after it. Add up the net that forecast
expected from those Units, and the net they actually brought in since (each
Unit's share of its Sales Receipt, as everywhere else). Share = brought in ÷
expected, pooled across all the Lots, so one share is used for every Lot, old
or new. Units sold with no dated Sales Receipt are left out, and so are Other
Items.

The share is shown above the table, for example "Over the last 12 months,
about 25% of the expected value of stock sold." The column is blank, and the
page says why, when there is too little history: fewer than 5 Lots with stock
at that date, or less than $250 of expected net between them. It is also blank
for a Lot with nothing in stock. The share is worked out from every Lot, not
just the ones in the period shown. The totals row adds each column up, a blank
adding nothing.

The table's headings are short to keep it narrow: **Stock cost** is Stock at
cost and **To B/E** is Units to break even. Hover over a heading to see its
full meaning. The Lots CSV has the long names.

### Sales

Sales Receipts dated in the period (Other Items' are never here): how many,
Units sold, Sold For, Fees, Fee % and Net Sold, for the whole period and by
month or quarter. A Sales Receipt's money is split between its Units, and a
Purchase Lot's price is split evenly over its Units, as on the home page.

- **Averages:** the average sale per Sales Receipt and per Unit, and the
  average net and profit per Unit. Profit per Unit is its share of Net Sold
  less its share of its Lot's price, before supplies and Expenses (those are in
  Profit & Loss).
- **Days to sell:** the days from a Unit's Purchase Lot's date to its Sales
  Receipt's date, as the median, the quartiles (the middle half of Units), the
  fastest and the slowest. Units with no Lot, or sold before their Lot's date,
  are left out and counted under the table.
- **Gross by year**, for checking eBay's 1099-K: every calendar year with sales,
  whatever the period, by eBay, Discogs and Other. Sold For leaves out the
  shipping a buyer paid and the sales tax eBay collected. Sale lines are the
  Sale lines of the receipts' earnings, which have the taxes taken out (a
  receipt with no lines counts its Sold For). fbc doesn't keep the sales tax,
  so eBay's figure, which counts it, will still be higher.

### Aging

The Units in stock at the end of the period (today, if the period ends later or
has no end), by how long before then their Purchase Lot was bought: 0-3 months,
3-6, 6-12, and a year or more, with their Units, cost and retail price. Units
with no Purchase Lot have no age and are on a row of their own. The Units are
Inventory's closing stock and, for a period ending today, the home page's Units
in stock.

Under it are the ten Purchase Lots bought six months or more before then that
have the most cost still in stock: older stock is where money is tied up, and
where a price drop is worth trying. Change "Old is ... months or more" above
that list to use another age (`?old=9`, from 1 to 120).

### Supplies

What packing supplies cost and how many are used, for the whole period and by
month or quarter.

- **Bought** is the Purchase Orders' prices less the Expenses on them (those
  are counted as Expenses), by the order's date. Supplies used on Other Items'
  sales come off it, so "Supplies in Profit & Loss" is the supplies figure
  there. **Per Unit sold** divides that by the Units sold in the period.
- **Used** is Ship This and Add Unit taking supplies out of stock for record
  sales, from Supply Use (so only since it was recorded; restocks and Supply
  List edits aren't uses). Its **cost** needs a Cost Per Use on the Supply, so it
  is partial while some have none; a row counts the uses that had none.
- **By Supply:** for each Supply ordered or used in the period, how many were
  ordered (packs, as on the Supply List), used and what that cost, and how many
  are in stock now.

### Break-even

On Profit & Loss and Supplies. **Break-even per Unit** is the least an average
Unit can sell for to cover its cost and its supplies, after fees: cost per Unit
÷ (1 − fee %) + supplies per Unit. It's shown for all time, which is
the home page's figure, and for the period, which uses the cost of the Units
sold in it, that period's fee % and supplies. A short period can swing, so all
time is the steadier one.

It also says how many more Units the shop has to sell to break even as a
whole: what all time has spent (Lots, supplies and Expenses) beyond its net
sales, over the average net per Unit sold in the period (or in all time, if the
period sold none). The Lots report has the same sum for each Lot, as "To break
even": the Units still to sell to cover that Lot's price.

### Charts

Charts sit above the tables they come from (the numbers are always in the
table too), and follow the period and the group:

- **Profit & Loss:** net sold and spending (Lots, supplies and Expenses) as
  bars with cash profit as a line, and the **cumulative cash position**. It
  starts from what the shop had made or spent before the period, so it's the
  whole run, and where it crosses the dashed zero line is when the shop as a
  whole broke even.
- **Inventory:** stock at cost at the end of each month or quarter, and Units
  sold.
- **Lots:** how fast the five dearest Lots in the period paid back: net sold so
  far as a % of the Lot's price, at the end of each month, from the Lot's own
  month. The dashed line at 100% is where a Lot has paid for itself.

Hover a chart for the figures. The charts need no internet: Chart.js is kept
with the app. A report prints without its menu and period buttons.

### Downloading a report

Every report has a **Download CSV** button for the period shown: the same
table (for the reports with a column per month or quarter, a column for the
total and one for each), with plain numbers (no $ or thousands commas).
