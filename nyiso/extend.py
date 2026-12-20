"""Rebuild the 2026 test ledger from 24 pinned NYISO archives, without EIA fields."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import shutil
import subprocess
import tempfile
from datetime import date
from http.client import HTTPException
from pathlib import Path

from nyiso.build import DAY, FIELDS, HERE, HOUR, download, ingest_operator, verify
from nyiso.replay import midnight

BEGIN = date(2026, 1, 1)
END = date(2026, 12, 1)
LEDGER = HERE / "heldout.csv.gz"
MANIFEST = HERE / "heldout_sources.json"


def sources():
    pins = json.loads(MANIFEST.read_bytes())["files"]
    old = {
        r["name"]: r["sha256"] for r in json.loads((HERE / "sources.json").read_bytes())
    }
    expected = []
    for month in [202512, *range(202601, 202612)]:
        for kind in ("isolf", "palIntegrated"):
            name = f"{month}01{kind}_csv.zip"
            expected.append((name, f"https://mis.nyiso.com/public/csv/{kind}/{name}"))
    if [(r["name"], r["url"]) for r in pins] != expected:
        raise ValueError("Unexpected NYISO sources")
    if any(r["sha256"] != old[r["name"]] for r in pins[:2]):
        raise ValueError("December boundary changed")
    return pins


def fetch_archive(path, entry):
    """Retry a broken HTTP stream with a second client under the same content lock."""
    try:
        download(path, entry)
    except (OSError, HTTPException):
        curl = shutil.which("curl")
        if not curl or path.exists():
            raise
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            staged = Path(temp) / path.name
            subprocess.run(
                [
                    curl,
                    "--disable",
                    "--proto",
                    "=https",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--retry",
                    "2",
                    "--max-time",
                    "90",
                    "--output",
                    str(staged),
                    entry["url"],
                ],
                check=True,
            )
            verify(staged, entry["sha256"])
            path.hardlink_to(staged)


def project(folder, fetch=False):
    forecasts, actuals = {}, {}
    for entry in sources():
        path = folder / entry["name"]
        if fetch and not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            fetch_archive(path, entry)
        verify(path, entry["sha256"])
        ingest_operator(path, forecasts, actuals)
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(FIELDS[:7])
    t = midnight(BEGIN) - 7 * DAY
    while t < midnight(END):
        if t < midnight(BEGIN):
            out.writerow([t, "", "", "", "", *actuals[t]])
        else:
            out.writerow([t, *forecasts[t, 0], *forecasts[t, 1], *actuals[t]])
        t += HOUR
    return buf.getvalue().encode()


def check(data):
    if (
        hashlib.sha256(data).hexdigest()
        != json.loads(MANIFEST.read_bytes())["ledger_sha256"]
    ):
        raise ValueError("NYISO 2026 ledger hash mismatch")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    raw = project(args.folder, args.fetch)
    check(raw)
    if args.check:
        if gzip.decompress(LEDGER.read_bytes()) != raw:
            raise SystemExit("2026 projection differs")
    else:
        LEDGER.write_bytes(gzip.compress(raw, mtime=0))
    print(f"NYISO 2026 verified {len(sources())} archives")
