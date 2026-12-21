# Nick's Pottery Wares

Each row is one piece. The filenames supply the month, body type, ID and views.
[pieces.yml](pieces.yml) records each piece's clay bodies, stains and glaze.
[materials.yml](materials.yml) holds body type names, studio clay names and links, stain details and glaze versions.

## Edit and preview

From this directory, start the local preview with [uv](https://docs.astral.sh/uv/).

```sh
uv run catalog.py serve
```

Open <http://127.0.0.1:8234/>. Saving `pieces.yml`, `materials.yml`, templates,
styles, JavaScript or photos in `images/` rebuilds the site and refreshes open
preview tabs. Filters stay in the URL. If a build fails, the preview shows the
error until you fix it and save again. The server never edits your YAML.
Use the import or sync commands below when adding new pieces.

Stop the server with Ctrl+C. Run `uv run catalog.py build` for a one-time
static build in `_site/`. Live reload runs only on the local preview server.

## Record a piece

To rename a body type, edit its display name under `body_types` in `materials.yml`.
For example, `MONOCUP: Monochromatic Cup` displays **Monochromatic Cup 001**
while keeping the filenames, piece IDs and shared links like `#body=MONOCUP`
intact. Codes without a mapping display in title case.

For example, a piece with two stains and the first version of a studio glaze
might have this entry in `pieces.yml` with the current glaze list.

```yaml
202612-MONOCUP-001:
  clay_body: Porcelain
  stains: {6026: 0.025, 6600: 0.01}
  glaze: charcoal@v1
```

- Use `clay_body: Porcelain` for one clay or `clay_body: [Porcelain, Smooth Red]`
  for several. The table lists them in the order entered. Filtering by either
  clay shows the piece once. New entries default to `Porcelain`.
  Use the names under `clays` in `materials.yml` for links to
  [Laurel’s Commissary](https://sadfriendsceramics.com/pages/laurels-commissary).
  Other names still work as plain text.
- Divide each stain's weight by the clay's starting weight. Adding 0.25 lb
  of stain to 5 lb of clay gives a 5.25 lb mixture. The calculation is
  `0.25 / 5 = 0.05`, so enter `0.05` to display 5%.
- Enter a fraction from 0 to 1 or `null` for an unknown amount.
  Stains appear in ascending Mason number order regardless
  of the order you enter them. The stain and percentage filters match the same ingredient.
- Use `stains: {}` for no recorded stains. Leave `glaze:` blank when unknown.
  Use `glaze: unglazed` for a known bare piece.
- Filters list materials used on pieces. The Materials page shows all stains
  and glazes, plus the clays used on at least one piece.
  Select a swatch with a piece count to see matching pieces, or use the separate
  Sheffield link for the product page. Copy the filtered URL to share the selection.
  Select any photo to enlarge it or switch views.

## Maintain the materials list

The [2026-12-20 snapshot](snapshots/2026-12-20.md) preserves the 12 receipt
names, swatches, supplier links, historical numbers and available manufacturer
data. It records the two archived blend recipes separately from piece percentages.
Keep dated records in `snapshots/` and add a new one when the evidence changes.
The build only reads local files and never refreshes material data from a supplier.

- **Moved product page** — update only `url` in `materials.yml`. If the listing
  disappears, remove the field. The table will link to the local Materials entry.
- **Confirmed rename or renumbering** — keep the original key and name. Record
  the new label in `alias`. A new number alone cannot establish equivalence.
- **New mix, different lot to track, or uncertain match** — add a separate entry.
  Use its own number if new, or a suffix such as `"6026@v2"` for the same number.
  The bare number always means the first record. It never tracks the latest mix.
  Use `purchased_on` for the purchase date and an optional public `note` for the lot
  or reason for separating it.
  Keep personal receipts, addresses and private label photos out of the public repo.

For example, add this under `stains` alongside the original entry only if you
have a new bag to distinguish. Use `stains: {"6026@v2": 0.025}` on pieces made
with that bag. Each record has its own filter option and only `name` is required.

```yaml
  "6026@v2":
    name: Lobster
    purchased_on: 2027-01-12
    note: Second bag, formula unconfirmed
```

Purchase dates appear under the swatches on the Materials page. Omit the field
when unknown. An optional `archived_blend` maps component numbers to percentages
that total 100. These describe a published reference recipe for the stain itself.
Keep the amount used in each piece in `pieces.yml`.

Use the ID alone for a name-only glaze, e.g. `glaze: clear`. For versioned
glazes, include the version, e.g. `glaze: charcoal@v2`. If you start versioning
an existing glaze, update its earlier pieces to identify their original mix.
The site sorts by display name and keeps each glaze's versions together.
For example, you could later expand Clear in `materials.yml` like this.

```yaml
glazes:
  clear:
    name: Studio Clear
    versions:
      v1: Original bucket
      v2: Reformulated in January 2027
      unknown:
```

Keep the ID and version stable. Add a version when the studio changes the mix.
A short note is optional and appears on the public Materials page. No formula is
needed. Use `clear@unknown` if you know the glaze but cannot identify the version.
The glaze filter offers an all-versions option when multiple versions are in use.
The build rejects references to unknown stain numbers or glaze versions.

## Add photos

Name each side photo `YYYYMM-TYPE-ID-A.JPG` and its optional bottom `YYYYMM-TYPE-ID-B.JPG`.
For example, `202612-TREE-002-A.JPG` and `202612-TREE-002-B.JPG` share a row.
JPG, JPEG, PNG and WebP are supported. Keep the view letter uppercase.

1. Keep the originals backed up outside the repo. Put copies of only the new batch in
   `incoming/` (create it with `mkdir -p incoming` if needed). Git ignores this folder.
2. Run `uv run catalog.py import`. It creates full-dimension, lossy WebP copies at quality
   92 under `images/` and appends new entries to the YAML. Existing views cannot be
   overwritten. Move the batch out of `incoming/` once verified.
3. Fill in `pieces.yml`, build and preview. Commit the new files in `images/` and the YAML together.

If the photos are already in `images/`, run `uv run catalog.py sync` instead.
Sync only appends missing keys and preserves edits and comments. Adding a bottom
later needs no extra record. If you rename or remove a piece, update its YAML key too.

## GitHub Pages

When ready, select **GitHub Actions** as the source in
[Settings → Pages](https://github.com/nicholaspun/pottery/settings/pages).
The [workflow](.github/workflows/pages.yml) builds on pull requests and deploys
from `main` on push or manual dispatch. Only the generated `_site/` is deployed.
No generated HTML or thumbnails need to be committed.

The table loads 480 px thumbnails. The viewer uses 1600 px previews and links to
full-resolution WebP files. Imported WebP files are copied as-is for full resolution.
The original JPGs already in Git history still contribute to clone size.

## Link previews

Both pages use the side photo of Vase 003 for shared links. To change it,
set `SHARE_PIECE` and `SHARE_ALT` in `catalog.py` and rebuild. The build creates
a JPEG for sharing. Update `BASE_URL` if the published site moves.

## TODO

- [ ] Move full-resolution images to external storage and update the viewer links.
  Keep the site, thumbnails and previews on GitHub Pages.
