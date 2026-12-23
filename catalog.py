# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = ["jinja2==3.1.6", "pillow==12.2.0", "ruamel.yaml==0.19.1"]
# ///
"""Sync pottery notes, build the static catalog or serve a live local preview."""

import argparse
import re
import shutil
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image, ImageOps
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

ROOT = Path(__file__).resolve().parent
NOTES = ROOT / "pieces.yml"
OUTPUT = ROOT / "_site"
BASE_URL = "https://nicholaspun.github.io/pottery/"
SHARE_PIECE = "202612-VASE-003"
SHARE_ALT = "Vase 003, a porcelain vase with swirling bands of blue, coral and gold."
PHOTO = re.compile(r"(\d{4}(?:0[1-9]|1[0-2]))-([A-Za-z0-9_-]+)-([A-Za-z0-9]+)-([AB])")
HEADER = """# Run 'uv run catalog.py sync' after adding photos. Keep the keys as written.
# See materials.yml for IDs. Example only: stains: {6026: 0.05, 6600: 0.2}
# Enter fractions (0.05 = 5%, 0.2 = 20%). Use null for an unknown amount.
# Glaze examples: clear, charcoal@v2, unglazed. Leave blank if unknown.
"""


def scan(folder, *, require_side=True):
    photos = {}
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):
            continue
        match = PHOTO.fullmatch(path.stem)
        if not match or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise ValueError(
                f"Unexpected photo {path.name}. Expected YYYYMM-TYPE-ID-A/B and JPG, PNG or WebP."
            )
        key, view = path.stem.rsplit("-", 1)
        views = photos.setdefault(key, {})
        if view in views:
            raise ValueError(f"Duplicate view {key}-{view}")
        views[view] = path
    for key, views in photos.items():
        if require_side and "A" not in views:
            raise ValueError(f"{key} needs a side photo (-A).")
    if not photos:
        raise ValueError(f"No photos found in {folder}/")
    return photos


def read_notes(path):
    data = YAML(typ="safe").load(path) if path.exists() else None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise TypeError("Expected a mapping of piece IDs in pieces.yml")
    return data


def sync(path, photos, notes):
    missing = [key for key in photos if key not in notes]
    if missing:
        # Append only. Even comments and whitespace in existing entries survive.
        with path.open("a", encoding="utf-8") as file:
            if not file.tell():
                file.write(HEADER)
            for key in missing:
                file.write(f"\n{key}:\n  clay_body: Porcelain\n  stains: {{}}\n  glaze:\n")
    print(f"Added {len(missing)} new pieces to {path.name}")


def label(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def read_materials(path):
    data = YAML(typ="safe").load(path)
    if not isinstance(data, dict) or data.keys() - {"body_types"} != {"stains", "glazes", "clays"}:
        raise ValueError("Expected stains, glazes, clays and optional body_types in materials.yml.")
    if not all(isinstance(group, dict) for group in data.values()):
        raise TypeError("Each section of materials.yml must be a mapping.")

    body_types = data.get("body_types", {})
    for code, name in body_types.items():
        if not label(code) or not re.fullmatch(r"[A-Za-z0-9_-]+", code) or not label(name):
            raise ValueError(f"Expected a filename code and display name for body type {code!r}.")

    stains = {}
    for number, item in data["stains"].items():
        code = str(number)
        if not re.fullmatch(r"[0-9]{4}(?:@[a-z0-9][a-z0-9.-]*)?", code) or code in stains:
            raise ValueError(f"Invalid or duplicate Mason number {number!r}")
        if not isinstance(item, dict) or not label(item.get("name")):
            raise ValueError(f"Missing name for stain {code}")
        if item.keys() - {
            "name",
            "color",
            "url",
            "alias",
            "note",
            "purchased_on",
            "archived_blend",
        }:
            raise ValueError(f"Unexpected field for stain {code}")
        if "purchased_on" in item:
            try:
                item["purchased_on"] = date.fromisoformat(str(item["purchased_on"]))
            except ValueError as exc:
                raise ValueError(f"Use YYYY-MM-DD for the purchase date of stain {code}") from exc
        if "archived_blend" in item:
            blend = item["archived_blend"]
            if (
                not isinstance(blend, dict)
                or any(
                    type(component) is not int
                    or not 1000 <= component <= 9999
                    or type(amount) not in (int, float)
                    or not 0 < amount <= 100
                    for component, amount in blend.items()
                )
                or abs(sum(blend.values()) - 100) > 0.00001
            ):
                raise ValueError(
                    f"Archived blend for {code} needs four-digit numbers and percentages totaling 100."
                )
        for field in ("alias", "note"):
            if field in item and not label(item[field]):
                raise ValueError(f"Invalid {field} for stain {code}")
        if "color" in item and not re.fullmatch(r"#[a-fA-F0-9]{6}", str(item["color"])):
            raise ValueError(f"Use a quoted hex color for stain {code}")
        if "url" in item and not re.fullmatch(r"https://[^/\s]+/\S*", str(item["url"])):
            raise ValueError(f"Expected an HTTPS product URL for stain {code}")
        number, _, version = code.partition("@")
        suffix = f" · {version}" if version else ""
        stains[code] = {
            **item,
            "number": number,
            "suffix": suffix,
            "display": f"#{number} {item['name']}{suffix}",
        }

    glazes = {}
    for slug, item in data["glazes"].items():
        if not label(slug) or not re.fullmatch(r"[a-z][a-z0-9-]*", slug) or slug == "unglazed":
            raise ValueError(f"Use a lowercase glaze ID such as studio-clear, got {slug!r}")
        if (
            not isinstance(item, dict)
            or item.keys() - {"name", "versions"}
            or not label(item.get("name"))
        ):
            raise ValueError(f"Glaze {slug} needs a name and optional versions.")
        if "versions" not in item:
            glazes[slug] = {"name": item["name"], "display": item["name"], "note": None}
            continue
        if not isinstance(item["versions"], dict) or not item["versions"]:
            raise ValueError(f"Define at least one version for {slug}.")
        for version, note in item["versions"].items():
            if not label(version) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", version):
                raise ValueError(f"Use a version such as v1 or unknown for {slug}.")
            if note is not None and not label(note):
                raise ValueError(f"Expected a short note or blank for {slug}@{version}")
            glazes[f"{slug}@{version}"] = {
                "name": item["name"],
                "display": f"{item['name']} · {version}",
                "note": note,
            }

    for name, item in data["clays"].items():
        if not label(name) or not isinstance(item, dict) or item.keys() - {"url", "note"}:
            raise ValueError(f"Invalid clay entry for {name!r} in materials.yml")
        if "note" in item and not label(item["note"]):
            raise ValueError(f"Invalid note for clay {name}")
        if "url" in item and not re.fullmatch(r"https://[^/\s]+/\S*", str(item["url"])):
            raise ValueError(f"Expected an HTTPS product URL for clay {name}")
    glazes = dict(sorted(glazes.items(), key=lambda pair: pair[1]["name"].casefold()))
    return stains, glazes, data["clays"], body_types


def glaze_options(glazes, used):
    groups = {}
    for ref in glazes:
        if ref in used:
            groups.setdefault(ref.split("@")[0], []).append(ref)
    options = []
    for slug, refs in groups.items():
        name = glazes[refs[0]]["name"]
        if len(refs) > 1:
            options.append((slug, f"{name} (all versions)"))
        for ref in refs:
            options.append((ref, glazes[ref]["display"]))
    if "unglazed" in used:
        options.append(("unglazed", "Unglazed"))
    return options


def piece(key, views, note, stain_catalog, glazes):
    month, rest = key.split("-", 1)
    body, number = rest.rsplit("-", 1)
    if not isinstance(note, dict) or note.keys() != {"clay_body", "stains", "glaze"}:
        raise ValueError(f"{key} needs clay_body, stains and glaze fields.")
    clays = note["clay_body"]
    if isinstance(clays, str):
        clays = [clays]
    if not isinstance(clays, list) or not clays or not all(label(c) for c in clays):
        raise ValueError(f"{key} needs a clay body name or a nonempty list of names.")
    if len(set(clays)) != len(clays):
        raise ValueError(f"{key} lists the same clay body more than once.")
    glaze = note["glaze"]
    if glaze is not None and glaze != "unglazed" and (not label(glaze) or glaze not in glazes):
        raise ValueError(
            f"{key} refers to unknown glaze {glaze!r}. Use an ID or ID@version from materials.yml."
        )
    if not isinstance(note["stains"], dict):
        raise TypeError(f"{key} stains must map Mason numbers to fractions, or be {{}}.")
    stains = {}
    for number_key, fraction in note["stains"].items():
        code = str(number_key)
        if code not in stain_catalog or code in stains:
            raise ValueError(
                f"{key} has an unknown or duplicate stain {code!r}. Check materials.yml."
            )
        if fraction is None:
            stains[code] = None
            continue
        if type(fraction) not in (float, int) or not 0 <= fraction <= 1:
            raise ValueError(f"{key} {code} needs a fraction from 0 to 1 (0.05 for 5%), or null.")
        percent = Decimal(str(fraction)) * 100
        stains[code] = int(percent) if percent == int(percent) else float(percent)
    return {
        "key": key,
        "month": month,
        "body": body,
        "number": number,
        "views": views,
        "clays": clays,
        "glaze": note["glaze"],
        "stains": dict(sorted(stains.items())),
    }


def compress(source, target):
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image)
        image.save(target, format="WEBP", quality=92, icc_profile=image.info.get("icc_profile"))


def import_photos(incoming, folder):
    batch = scan(incoming, require_side=False)
    current = {p.stem for p in folder.iterdir()}
    for key, views in batch.items():
        if "A" not in views and f"{key}-A" not in current:
            raise ValueError(f"{key} needs a side photo (-A).")
        for source in views.values():
            if source.stem in current:
                raise ValueError(f"{source.stem} already exists. No photos imported.")
    # Convert the entire batch before writing anything to the catalog.
    with TemporaryDirectory(dir=incoming) as staging:
        for views in batch.values():
            for source in views.values():
                compress(source, Path(staging) / f"{source.stem}.webp")
        for staged in sorted(Path(staging).iterdir()):
            target = folder / staged.name
            with staged.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            print(f"{target.name} ({target.stat().st_size:,} bytes)")


def export_photo(source, dest):
    full = dest / f"{source.stem}-full.webp"
    # Editing notes should not require another round of image encoding.
    outputs = (full, dest / f"{source.stem}.webp", dest / f"{source.stem}-thumb.webp")
    if all(p.exists() and p.stat().st_mtime_ns >= source.stat().st_mtime_ns for p in outputs):
        return
    if source.suffix.lower() == ".webp":
        shutil.copyfile(source, full)
    else:
        compress(source, full)
    with Image.open(source) as image:
        image.draft("RGB", (1600, 1600))
        image = ImageOps.exif_transpose(image)
        for suffix, size, quality in [("", 1600, 88), ("-thumb", 480, 82)]:
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            image.save(
                dest / f"{source.stem}{suffix}.webp",
                quality=quality,
                icc_profile=image.info.get("icc_profile"),
            )


def export_share_image(source):
    target = OUTPUT / "images" / f"{source.stem}-share.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.stat().st_mtime_ns < source.stat().st_mtime_ns:
        with Image.open(source) as image:
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            image.convert("RGB").save(target, quality=90, icc_profile=image.info.get("icc_profile"))
    with Image.open(target) as image:
        return target.relative_to(OUTPUT).as_posix(), image.width, image.height


def build(photos, notes):
    missing = photos.keys() - notes.keys()
    if missing:
        raise ValueError("Run 'uv run catalog.py sync' for " + ", ".join(sorted(missing)))
    stains, glazes, clays, body_types = read_materials(ROOT / "materials.yml")
    pieces = [piece(key, views, notes[key], stains, glazes) for key, views in photos.items()]
    pieces.sort(key=lambda p: p["month"], reverse=True)
    body_codes = sorted({p["body"] for p in pieces})
    body_names = {code: body_types.get(code, code.title()) for code in body_codes}
    stain_counts = Counter(code for p in pieces for code in p["stains"])
    clay_counts = Counter(clay for p in pieces for clay in p["clays"])
    used_glazes = {p["glaze"] for p in pieces if p["glaze"]}
    amounts = sorted({n for p in pieces for n in p["stains"].values() if n is not None})
    filters = [
        ("body", "Body type", sorted(body_names.items(), key=lambda pair: pair[1].casefold())),
        ("stain", "Mason stain", [(c, stains[c]["display"]) for c in sorted(stain_counts)]),
        ("percent", "Stain %", [(n, f"{n}%") for n in amounts]),
        ("glaze", "Glaze", glaze_options(glazes, used_glazes)),
        ("clay", "Clay body", [(c, c) for c in sorted(clay_counts)]),
    ]
    templates = Environment(
        loader=FileSystemLoader(ROOT / "site"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    if SHARE_PIECE not in photos:
        raise ValueError(
            f"Missing sharing photo for {SHARE_PIECE}. Update SHARE_PIECE in catalog.py."
        )
    share_image, width, height = export_share_image(photos[SHARE_PIECE]["A"])
    pages = {
        name: templates.get_template(name).render(
            base_url=BASE_URL,
            page_path="" if name == "index.html" else name,
            share_image=share_image,
            share_width=width,
            share_height=height,
            share_alt=SHARE_ALT,
            pieces=pieces,
            body_names=body_names,
            filters=filters,
            stains=dict(sorted(stains.items())),
            glazes=glazes,
            used_glazes=used_glazes,
            stain_counts=stain_counts,
            clays=clays,
            clay_counts=clay_counts,
        )
        for name in ["index.html", "materials.html"]
    }
    dest = OUTPUT / "images"
    dest.mkdir(parents=True, exist_ok=True)
    for views in photos.values():
        for source in views.values():
            export_photo(source, dest)
    for asset in ["style.css", "catalog.js"]:
        shutil.copyfile(ROOT / "site" / asset, OUTPUT / asset)
    for name, html in pages.items():
        (OUTPUT / name).write_text(html, encoding="utf-8")
    print(f"Built {len(pieces)} pieces in _site/index.html")


def run(command):
    notes = read_notes(NOTES)
    if command == "import":
        import_photos(ROOT / "incoming", ROOT / "images")
    photos = scan(ROOT / "images")
    stale = notes.keys() - photos.keys()
    if stale:
        raise ValueError("Notes without photos, check IDs: " + ", ".join(map(str, stale)))
    if command == "build":
        build(photos, notes)
    else:
        sync(NOTES, photos, notes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["sync", "import", "build", "serve"])
    args = parser.parse_args()
    try:
        if args.command == "serve":
            from preview import serve

            serve(ROOT, OUTPUT, lambda: run("build"))
        else:
            run(args.command)
    except (TypeError, ValueError, OSError, YAMLError) as error:
        parser.exit(1, f"Catalog error: {error}\n")
