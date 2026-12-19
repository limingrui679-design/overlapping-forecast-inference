"""Rebuild hourly projections from public operator endpoints and locked EIA reports."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
EAST = ZoneInfo("America/New_York")
CENTRAL = ZoneInfo("America/Chicago")
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
NE_URL = "https://www.iso-ne.com/ws/wsclient"
TX_URL = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId="
TX_DOC = "https://www.ercot.com/misdownload/servlets/mirDownload?mimic_duns=000000000&doclookupId="
TX_DAYS = [date(2026, 12, 13) + i * DAY for i in range(5)]
NE_START = date(2024, 12, 25)
NE_PAIRS = [NE_START + 2 * i * DAY for i in range(186)]
PARAMS = {
    "_nstmp_twodays": True,
    "_nstmp_twodaysCheckbox": False,
    "_nstmp_requestType": "systemload",
    "_nstmp_forecast": True,
    "_nstmp_actual": True,
    "_nstmp_cleared": False,
    "_nstmp_priorDay": True,
    "_nstmp_inclPumpLoad": True,
    "_nstmp_inclBtmPv": True,
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def utc(text):
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError("Missing UTC offset")
    return dt.astimezone(UTC)


def put(mapping, key, value):
    if key in mapping:
        raise ValueError(f"Duplicate {key}")
    mapping[key] = value


def get(path, url, fetch, params=None):
    if path.exists():
        return path.read_bytes()
    if not fetch:
        raise FileNotFoundError(path)
    import requests

    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            response = requests.request(
                "POST" if params else "GET", url, data=params, timeout=60
            )
            response.raise_for_status()
            content = response.content
            if params and not json.loads(content)[0]["data"]["priorDay"]:
                raise ValueError("Empty forecast response")
            path.write_bytes(content)
            return content
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Download failed")


def texas_docs():
    # The catalogs rotate. Keep the original official metadata, including expiry and PublishDate.
    docs = []
    coverage = {12312: {}, 13101: {}}
    for code in (12312, 13101):
        entries = json.loads(
            gzip.decompress((HERE / f"ercot{code}.json.gz").read_bytes())
        )["ListDocsByRptTypeRes"]["DocumentList"]
        for entry in entries:
            d = entry["Document"]
            if not d["FriendlyName"].endswith("_csv"):
                continue
            published = utc(d["PublishDate"]).astimezone(CENTRAL)
            target = published.date() + DAY if code == 12312 else published.date() - DAY
            coverage[code].setdefault(target, set()).add(published.hour)
            eligible = (
                published.date() + DAY in TX_DAYS
                if code == 12312
                else published.date() - DAY in TX_DAYS
                or published.date() + 6 * DAY in TX_DAYS
            )
            if eligible:
                if (
                    int(d["ReportTypeID"]) != code
                    or d["SecurityStatus"] != "P"
                    or not d["DocID"].isdigit()
                    or Path(d["ConstructedName"]).name != d["ConstructedName"]
                ):
                    raise ValueError("Invalid Texas document")
                docs.append(d)
    # Derive every eligible target from both complete catalogs before reading errors.
    days = sorted(
        d
        for d, issues in coverage[12312].items()
        if len(issues) == 24 and d in coverage[13101] and d - 7 * DAY in coverage[13101]
    )
    if days != TX_DAYS:
        raise ValueError("Forecast and actual catalog intersection changed")
    if len(docs) != 130:
        raise ValueError("Expected 120 forecasts and ten actual files")
    return docs


def texas(folder, fetch, pins):
    forecasts, loads = {}, {}
    for d in texas_docs():
        issued = utc(d["PublishDate"]).astimezone(CENTRAL)
        is_fc = d["ReportTypeID"] == "12312"
        name = d["ConstructedName"]
        raw = get(folder / "ercot" / name, TX_DOC + d["DocID"], fetch)
        if len(raw) != int(d["ContentSize"]):
            raise ValueError(name)
        pins["texas_zip_sha256"][d["DocID"]] = digest(raw)
        with ZipFile(io.BytesIO(raw)) as z:
            (member,) = z.namelist()
            reader = csv.DictReader(io.StringIO(z.read(member).decode()))
            for row in reader:
                dte = datetime.strptime(
                    row["DeliveryDate" if is_fc else "OperDay"], "%m/%d/%Y"
                ).replace(tzinfo=CENTRAL)
                if is_fc and dte.date() != issued.date() + DAY:
                    continue
                if row["DSTFlag"] != "N" or (
                    not is_fc and dte.date() != issued.date() - DAY
                ):
                    raise ValueError(name)
                hour = int(row["HourEnding"].split(":")[0]) - 1
                if not 0 <= hour < 24:
                    raise ValueError(name)
                begin = dte + hour * HOUR
                if is_fc:
                    put(forecasts, (begin, issued), Decimal(row["SystemTotal"]))
                else:
                    put(loads, begin, (Decimal(row["TOTAL"]), issued))
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(
        [
            "begin",
            "published",
            "forecast",
            "load",
            "load_published",
            "week",
            "week_published",
        ]
    )
    for (begin, stamp), v in sorted(forecasts.items()):
        out.writerow([begin, stamp, v, *loads[begin], *loads[begin - 7 * DAY]])
    return stream.getvalue().encode()


def eia_load(folder, fetch):
    eia = {}
    sources = json.loads((HERE.parent / "transfer/sources.json").read_text())
    for item in sources:
        if not item["name"].startswith("2025_"):
            continue
        path = folder / item["name"]
        if fetch and not path.exists():
            get(path, item["url"], True)
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(item["name"])
        with path.open() as file:
            for row in csv.reader(file):
                if row[0] == "ISNE":
                    begin = (
                        datetime.strptime(row[4], "%m/%d/%Y %I:%M:%S %p").replace(
                            tzinfo=UTC
                        )
                        - HOUR
                    )
                    put(eia, begin, (row[5], row[6]))
    return eia


def new_england(folder, eia, fetch, pins):
    prior, now, loads = {}, {}, {}
    for start in NE_PAIRS:
        params = dict(
            PARAMS,
            _nstmp_startDate=start.strftime("%m/%d/%Y"),
            _nstmp_endDate=(start + DAY).strftime("%m/%d/%Y"),
        )
        name = f"{start}.json"
        raw = get(folder / "ne" / name, NE_URL, fetch, params)
        data = json.loads(raw)[0]["data"]
        # Ignore unrelated fields in the public chart (e.g., cleared market positions).
        projected = {}
        for kind, dest in (("priorDay", prior), ("forecast", now), ("actual", loads)):
            rows = []
            for row in data[kind]:
                stamp = utc(row["BeginDate"])
                if stamp.astimezone(EAST).date() not in (start, start + DAY):
                    raise ValueError("Unexpected date")
                if kind == "actual":
                    value = Decimal(str(row["LoadMw"]))
                else:
                    value = (row["Mw"], utc(row["CreationDate"]))
                put(dest, stamp, value)
                rows.append(
                    [
                        str(stamp),
                        str(value) if kind == "actual" else [value[0], str(value[1])],
                    ]
                )
            projected[kind] = sorted(rows)
        pins["new_england_projection_sha256"][name] = digest(
            json.dumps(projected, sort_keys=True, separators=(",", ":")).encode()
        )

    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(
        [
            "begin",
            "prior",
            "created",
            "other",
            "other_created",
            "load",
            "eia_forecast",
            "eia_load",
        ]
    )
    hour = datetime.combine(NE_START, datetime.min.time(), tzinfo=EAST).astimezone(UTC)
    end = datetime(2026, 1, 1, tzinfo=EAST).astimezone(UTC)
    while hour < end:
        intervals = [loads.get(hour + i * timedelta(minutes=5)) for i in range(12)]
        value = "" if None in intervals else sum(intervals) / 12
        reported = (
            ("", "") if hour.astimezone(EAST).year < 2025 else eia.get(hour, ("", ""))
        )
        out.writerow(
            [
                hour,
                *prior.get(hour, ("", "")),
                *now.get(hour, ("", "")),
                value,
                *reported,
            ]
        )
        hour += HOUR
    return stream.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--eia", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--new-england-only", action="store_true")
    args = parser.parse_args()
    if args.new_england_only and not args.check:
        parser.error("A partial replay must use --check")
    lock = HERE / "sources.json"
    expected = json.loads(lock.read_text()) if args.check else {}
    pins = {
        "texas_zip_sha256": {},
        "new_england_projection_sha256": {},
        "federal_manifest_sha256": digest(
            (HERE.parent / "transfer/sources.json").read_bytes()
        ),
    }
    outputs = {
        "texas": (
            gzip.decompress((HERE / "texas.csv.gz").read_bytes())
            if args.new_england_only
            else texas(args.folder, args.fetch, pins)
        ),
        "new_england": new_england(
            args.folder, eia_load(args.eia or args.folder, args.fetch), args.fetch, pins
        ),
    }
    if args.new_england_only:
        pins["texas_zip_sha256"] = expected["texas_zip_sha256"]
        print("Texas: bundled projection only. Source files not checked.")
    pins["ledger_sha256"] = {k: digest(v) for k, v in outputs.items()}
    pins["texas_catalog_sha256"] = {
        TX_URL + str(code): digest(
            gzip.decompress((HERE / f"ercot{code}.json.gz").read_bytes())
        )
        for code in (12312, 13101)
    }
    if args.check:
        if pins != expected:
            raise SystemExit("Source or projection changed")
    else:
        lock.write_text(json.dumps(pins, indent=2, sort_keys=True) + "\n")
    for key, data in outputs.items():
        path = HERE / (key + ".csv.gz")
        if args.check:
            if gzip.decompress(path.read_bytes()) != data:
                raise SystemExit(key)
        else:
            path.write_bytes(gzip.compress(data, mtime=0))
    print(pins["ledger_sha256"])


if __name__ == "__main__":
    main()
