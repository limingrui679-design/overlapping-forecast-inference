"""Fetch only the public archives listed in the local release manifest."""

import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent


def sources(spec):
    items = {}
    for release in spec["releases"]:
        for item in release["files"]:
            name = item["file"]
            match = re.fullmatch(r"(\d+)-(20\d\dhalf[12]\.zip)", name)
            if not match:
                raise ValueError(name)
            identifier, filename = match.groups()
            expected = f"https://zenodo.org/api/records/{identifier}/files/eia930-{filename}/content"
            if (
                item["url"] != expected
                or release["doi"] != f"10.5281/zenodo.{identifier}"
                or items.setdefault(name, item) != item
            ):
                raise ValueError(name)
    return items


def fetch(folder):
    folder.mkdir(exist_ok=True, parents=True)
    files = sources(json.loads((HERE / "releases.json").read_text()))
    for i, (name, item) in enumerate(files.items(), 1):
        path = folder / name
        print(f"{i}/{len(files)} {name}", flush=True)
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Unexpected local file: {path}")
            continue
        # Verify before creating the cache entry; rerun to resume at file boundaries.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            staged = Path(tmp) / name
            with urlopen(item["url"], timeout=90) as response, staged.open("xb") as out:
                shutil.copyfileobj(response, out)
            if hashlib.sha256(staged.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Archive differs: {name}")
            path.hardlink_to(staged)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
