"""Build an eight-zone next-day panel from the union of two public ERCOT snapshots."""

import argparse
import csv
import gzip
import io
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from operator_clocks.build import (
    CENTRAL,
    DAY,
    HERE,
    TX_DOC,
    TX_URL,
    digest,
    get,
    put,
    utc,
)

ZONES = (
    "Coast",
    "East",
    "FarWest",
    "North",
    "NorthCentral",
    "SouthCentral",
    "Southern",
    "West",
)
ACTUAL = (
    "COAST",
    "EAST",
    "FAR_WEST",
    "NORTH",
    "NORTH_C",
    "SOUTH_C",
    "SOUTHERN",
    "WEST",
)
# Files reverse the order of Southern and SouthCentral. Never join by column position.
COLUMNS = ("date", "published", "kind", "id", "ending", *ZONES, "system")
LOCK = HERE / "zone_sources.json"
DATA = HERE / "zone_hours.csv.gz"
FORECAST = "12312"
LOAD = "13101"


def catalog():
    histories, docs = {}, {}
    for prefix in ("ercot", "next-"):
        for code in (FORECAST, LOAD):
            path = HERE / f"{prefix}{code}.json.gz"
            raw = gzip.decompress(path.read_bytes())
            histories[path.name] = {"url": TX_URL + code, "sha256": digest(raw)}
            for e in json.loads(raw)["ListDocsByRptTypeRes"]["DocumentList"]:
                d = e["Document"]
                if not d["FriendlyName"].endswith("_csv"):
                    continue
                doc = d["DocID"]
                name = d["ConstructedName"]
                if (
                    d["ReportTypeID"] != code
                    or not doc.isdigit()
                    or d["SecurityStatus"] != "P"
                    or Path(name).name != name
                ):
                    raise ValueError("Not a public report")
                if docs.setdefault(doc, d) != d:
                    raise ValueError(f"Conflicting metadata for {doc}")
    # The sampling rule only uses catalog coverage. Do not inspect the measured loads here.
    forecasts, loads = {}, {}
    for doc, d in docs.items():
        stamp = utc(d["PublishDate"]).astimezone(CENTRAL)
        if d["ReportTypeID"] == FORECAST:
            put(forecasts.setdefault(stamp.date() + DAY, {}), stamp.hour, doc)
        else:
            put(loads, stamp.date() - DAY, doc)
    days = {}
    for day in sorted(forecasts.keys() & loads.keys()):
        if set(forecasts[day]) == set(range(24)):
            days[str(day)] = [docs[forecasts[day][h]] for h in range(24)] + [
                docs[loads[day]]
            ]
    if len(days) != 6:
        raise ValueError("Unexpected coverage of locked catalogs")
    return histories, days


def fixed(decimal):
    scaled = Decimal(decimal) * 10000
    if scaled != int(scaled) or scaled <= 0:
        raise ValueError("Nonpositive load or more than four decimals")
    return int(scaled)


def extract(archive, spec, day):
    if len(archive) != int(spec["ContentSize"]):
        raise ValueError("Different archive size")
    is_fc = spec["ReportTypeID"] == FORECAST
    with ZipFile(io.BytesIO(archive)) as z:
        (only,) = z.infolist()
        if only.file_size > 1_000_000:
            raise ValueError("Unexpected report length")
        content = z.read(only).decode("utf-8-sig")
    rows = {}
    for row in csv.DictReader(io.StringIO(content)):
        target = (
            datetime.strptime(row["DeliveryDate" if is_fc else "OperDay"], "%m/%d/%Y")
            .replace(tzinfo=CENTRAL)
            .date()
        )
        if str(target) != day:
            if is_fc:
                continue
            raise ValueError("Wrong actual day")
        hour = int(row["HourEnding"].split(":")[0])
        if row["DSTFlag"] != "N" or not 1 <= hour <= 24:
            raise ValueError("Only regular days in this panel")
        put(
            rows,
            hour,
            [row[k] for k in (ZONES if is_fc else ACTUAL)]
            + [row["SystemTotal" if is_fc else "TOTAL"]],
        )
    if set(rows) != set(range(1, 25)):
        raise ValueError("Missing delivery hour")
    return rows


def rebuild(cache, fetch=False):
    meta, days = catalog()
    old = json.loads((HERE / "sources.json").read_bytes())["texas_zip_sha256"]
    pins = {}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for day, specs in days.items():
        for spec in specs:
            key = spec["DocID"]
            raw = get(cache / spec["ConstructedName"], TX_DOC + key, fetch)
            put(pins, key, digest(raw))
            if key in old and old[key] != pins[key]:
                raise ValueError("Archive changed since the first Texas study")
            records = extract(raw, spec, day)
            for h in range(1, 25):
                writer.writerow(
                    [
                        day,
                        spec["PublishDate"],
                        spec["ReportTypeID"],
                        key,
                        h,
                        *records[h],
                    ]
                )
    body = out.getvalue().encode()
    locks = {"catalogs": meta, "archives": pins, "projection_sha256": digest(body)}
    return locks, body


def read():
    """Independently check every projected row against the frozen public clocks."""
    lock = json.loads(LOCK.read_bytes())
    meta, days = catalog()
    body = gzip.decompress(DATA.read_bytes())
    if digest(body) != lock["projection_sha256"] or meta != lock["catalogs"]:
        raise ValueError("Source lock mismatch")
    registry = {d["DocID"]: (day, d) for day, specs in days.items() for d in specs}
    if set(registry) != set(lock["archives"]) or len(registry) != 150:
        raise ValueError("Document set changed")
    reader = csv.DictReader(io.StringIO(body.decode()))
    if tuple(reader.fieldnames) != COLUMNS:
        raise ValueError("Unexpected column order")
    panels = {d: {} for d in days}
    for row in reader:
        day, d = registry[row["id"]]
        if (day, d["PublishDate"], d["ReportTypeID"]) != (
            row["date"],
            row["published"],
            row["kind"],
        ):
            raise ValueError("Mismatched public clock")
        timestamp = utc(row["published"]).astimezone(CENTRAL)
        start = datetime.fromisoformat(day).replace(tzinfo=CENTRAL)
        fc = row["kind"] == FORECAST
        if fc and (timestamp.minute, timestamp.second) != (30, 0):
            raise ValueError("Unexpected matched issue clock")
        if fc and timestamp >= start or not fc and timestamp < start + DAY:
            raise ValueError("Reversed clock")
        vals = tuple(fixed(row[name]) for name in ZONES)
        if abs(sum(vals) - fixed(row["system"])) > (0 if fc else 200):
            raise ValueError("Totals disagree beyond the rounding tolerance")
        put(
            panels[day].setdefault(timestamp.hour if fc else 24, {}),
            int(row["ending"]),
            vals,
        )
    for panel in panels.values():
        if set(panel) != set(range(25)) or any(
            set(v) != set(range(1, 25)) for v in panel.values()
        ):
            raise ValueError("Incomplete matched panel")
    return panels


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument(
        "--initialize",
        action="store_true",
        help="Write an initial projection into an empty destination",
    )
    args = cli.parse_args()
    locks, body = rebuild(args.cache, args.fetch)
    if args.initialize:
        if DATA.exists() or LOCK.exists():
            raise SystemExit("The published projection already exists")
        DATA.write_bytes(gzip.compress(body, mtime=0))
        LOCK.write_text(json.dumps(locks, sort_keys=True, indent=2) + "\n")
    if json.loads(LOCK.read_bytes()) != locks or body != gzip.decompress(
        DATA.read_bytes()
    ):
        raise SystemExit("Rebuild disagrees with the frozen files")
    print(f"{len(read())} delivery dates, {len(locks['archives'])} verified archives")
