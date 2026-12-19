"""Project locked NYISO delivery files and matching EIA-930 reports onto UTC hours."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
import tempfile
import time
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
EAST = ZoneInfo("America/New_York")
HOUR = timedelta(hours=1)
DAY = 24 * HOUR
START = datetime(2024, 1, 1, tzinfo=EAST)
END = datetime(2026, 1, 1, tzinfo=EAST)
ZONES = {
    "CAPITL",
    "CENTRL",
    "DUNWOD",
    "GENESE",
    "HUD VL",
    "LONGIL",
    "MHK VL",
    "MILLWD",
    "N.Y.C.",
    "NORTH",
    "WEST",
}
FIELDS = [
    "utc",
    "forecast",
    "file_clock",
    "prior",
    "prior_clock",
    "load",
    "load_clock",
    "eia_forecast",
    "eia_load",
]


def utc(local):
    return local.astimezone(UTC)


def sources():
    items = json.loads((HERE / "sources.json").read_text())
    for item in items:
        name = item["name"]
        cat = re.fullmatch(r"\d{6}01(isolf|palIntegrated)_csv.zip", name)
        if (
            not cat
            or item["url"] != f"https://mis.nyiso.com/public/csv/{cat[1]}/{name}"
        ):
            raise ValueError(name)
    other = json.loads((HERE.parent / "transfer/sources.json").read_text())
    selected = [x for x in other if x["name"][:4] in ("2024", "2025")]
    for entry in selected:
        name = entry["name"]
        if (
            not re.fullmatch(r"202[45]_(Jan_Jun|Jul_Dec)\.csv", name)
            or entry["url"]
            != f"https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_{name}"
        ):
            raise ValueError(name)
    return items + selected


def verify(path, expected):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != expected:
            raise ValueError(f"Source changed: {path.name}")


def download(path, item):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        request = Request(
            item["url"],
            headers={
                "User-Agent": "overlapping-forecast-inference/1.0",
                "Accept": "*/*",
            },
        )
        for attempt in range(4):
            try:
                with (
                    urlopen(request, timeout=90) as response,
                    staged.open("wb") as out,
                ):
                    shutil.copyfileobj(response, out, length=8192)
                    expected = response.headers.get("Content-Length")
                    if expected and out.tell() != int(expected):
                        raise OSError("Truncated source")
                break
            except (HTTPException, OSError):
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        verify(staged, item["sha256"])
        path.hardlink_to(staged)


def files(folder, eia, fetch):
    for item in sources():
        name = item["name"]
        path = (eia if name.endswith(".csv") else folder) / name
        if fetch and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            download(path, item)
        verify(path, item["sha256"])
        yield path


def put(table, key, value):
    if key in table:
        raise ValueError(f"Duplicate hour: {key}")
    table[key] = value


def ingest_operator(path, forecasts, actuals):
    with ZipFile(path) as z:
        for info in z.infolist():
            target = datetime.strptime(info.filename[:8], "%Y%m%d").replace(tzinfo=EAST)
            stamp = datetime(*info.date_time, tzinfo=EAST)
            rows = csv.reader(io.StringIO(z.read(info).decode()))
            header = next(rows)
            if info.filename.endswith("isolf.csv"):
                if header[-1] != "NYISO":
                    raise ValueError(header)
                # Advance by UTC hours. Fall-back has two 01:00 rows in source order.
                for j, row in enumerate(rows):
                    hour = utc(target) + j * HOUR
                    local = hour.astimezone(EAST)
                    if local.strftime("%m/%d/%Y %H:%M") != row[0]:
                        raise ValueError((info.filename, row[0]))
                    lead = (local.date() - target.date()).days
                    if lead in (0, 1):
                        put(forecasts, (hour, lead), (int(row[-1]), stamp))
            else:
                if header[-1] != "Integrated Load":
                    raise ValueError(header)
                zones = {}
                for label, tz, name, _, mw in rows:
                    offset = timezone({"EST": -5, "EDT": -4}[tz] * HOUR)
                    wall = datetime.strptime(label, "%m/%d/%Y %H:%M:%S").replace(
                        tzinfo=offset
                    )
                    hour = utc(wall)
                    local = hour.astimezone(EAST)
                    if local.tzname() != tz or local.date() != target.date():
                        raise ValueError((label, tz))
                    put(zones.setdefault(hour, {}), name, Decimal(mw))
                for hour, values in zones.items():
                    if set(values) != ZONES:
                        raise ValueError((hour, list(values)))
                    put(actuals, hour, (sum(values.values()), stamp))


def build(paths):
    forecasts, actuals, reports = {}, {}, {}
    for path in paths:
        if path.suffix == ".zip":
            ingest_operator(path, forecasts, actuals)
            continue
        with path.open() as file:
            for row in csv.reader(file):
                if row[0] != "NYIS":
                    continue
                hour = (
                    datetime.strptime(row[4], "%m/%d/%Y %I:%M:%S %p").replace(
                        tzinfo=UTC
                    )
                    - HOUR
                )
                put(reports, hour, (row[5], row[6]))
    data = io.StringIO()
    out = csv.writer(data, lineterminator="\n")
    out.writerow(FIELDS)
    hour = utc(START) - 7 * DAY
    while hour < utc(END):
        if hour < utc(START):
            out.writerow([hour, "", "", "", "", *actuals[hour], "", ""])
        else:
            out.writerow(
                [
                    hour,
                    *forecasts[hour, 0],
                    *forecasts[hour, 1],
                    *actuals[hour],
                    *reports[hour],
                ]
            )
        hour += HOUR
    return data.getvalue().encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--eia", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    csv_bytes = build(files(args.folder, args.eia or args.folder, args.fetch))
    dest = HERE / "hours.csv.gz"
    if args.check:
        if gzip.decompress(dest.read_bytes()) != csv_bytes:
            raise SystemExit("hourly ledger differs")
    else:
        dest.write_bytes(gzip.compress(csv_bytes, mtime=0))
    print(hashlib.sha256(csv_bytes).hexdigest())
