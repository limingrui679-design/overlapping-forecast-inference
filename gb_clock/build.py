"""Pin Elexon publication windows and reconstruct the GB 2025 delivery calendar."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
GB = ZoneInfo("Europe/London")
DAY = timedelta(days=1)
HALF = timedelta(minutes=30)
START = date(2025, 1, 1)
DAYS = [START + i * DAY for i in range(365)]
LABEL = "Contains BMRS data © Elexon Limited copyright and database right 2024–2025."
LICENCE = "https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clock(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError("Missing UTC offset")
    return t.astimezone(UTC)


def local(day, hour=0):
    return datetime(day.year, day.month, day.day, hour, tzinfo=GB).astimezone(UTC)


def periods(day):
    return (local(day + DAY) - local(day)) // HALF


def windows():
    for j in range(54):
        d = START - 8 * DAY + j * 7 * DAY
        yield "INDO", d, f"{d}T00:00Z", f"{d + 7 * DAY}T00:00Z"
    for delivery in DAYS:
        d = delivery - DAY
        yield "NDF", d, f"{d}T12:00Z", f"{d}T22:00Z"


def source_url(kind, from_time, to_time):
    return f"https://data.elexon.co.uk/bmrs/api/v1/datasets/{kind}?publishDateTimeFrom={from_time}&publishDateTimeTo={to_time}&format=csv"


def source(path, url, fetch):
    if path.exists():
        return path.read_bytes()
    if not fetch:
        raise FileNotFoundError(path)
    import requests

    path.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(4):
        try:
            response = requests.get(url, timeout=45)
            response.raise_for_status()
            if not response.content.startswith(b"Dataset,"):
                raise ValueError("Expected BMRS CSV")
            path.write_bytes(response.content)
            return response.content
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Download failed")


def put(table, key, mw):
    if table.setdefault(key, mw) != mw:
        raise ValueError(f"Conflicting values at {key}")


def csv_bytes(columns, rows):
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(columns)
    out.writerows(rows)
    return stream.getvalue().encode()


def project(folder, fetch, expected):
    forecasts = {}
    actuals = {}
    pins = {"attribution": LABEL, "licence": LICENCE, "files": {}}
    for kind, day, first, last in windows():
        name = f"{kind}-{day}.csv"
        url = source_url(kind, first, last)
        raw = source(folder / name, url, fetch)
        pin = {"url": url, "sha256": sha(raw)}
        if expected and pin != expected["files"][name]:
            raise ValueError(f"Source changed: {name}")
        pins["files"][name] = pin
        left, right = clock(first), clock(last)
        for row in csv.DictReader(io.StringIO(raw.decode())):
            issued = clock(row["PublishTime"])
            if row["Dataset"] != kind or not left <= issued <= right:
                raise ValueError(name)
            d = date.fromisoformat(row["SettlementDate"])
            if kind == "NDF" and d != day + DAY:
                continue
            if kind == "INDO" and not START - 7 * DAY <= d <= DAYS[-1]:
                continue
            p = int(row["SettlementPeriod"])
            begin = clock(row["StartTime"])
            if not 1 <= p <= periods(d) or begin != local(d) + (p - 1) * HALF:
                raise ValueError(
                    f"Settlement date or period mismatch: {name} / {begin}"
                )
            mw = int(row["Demand"])
            if mw <= 0:
                raise ValueError(name)
            if kind == "NDF":
                if row["Boundary"] != "N" or issued >= begin:
                    raise ValueError("Wrong forecast boundary or clock")
                put(forecasts.setdefault((d, issued), {}), p, mw)
            else:
                if issued < begin + HALF:
                    raise ValueError("Outturn precedes delivery")
                # Adjacent inclusive windows repeat their shared endpoint.
                put(actuals.setdefault(begin, {}), issued, mw)
    editions = csv_bytes(
        ["delivery", "published_utc", *[f"sp{i}" for i in range(1, 51)]],
        (
            [d, issued, *[v.get(p, "") for p in range(1, 51)]]
            for (d, issued), v in sorted(forecasts.items())
        ),
    )
    loads = csv_bytes(
        ["start_utc", "published_utc", "mw"],
        (
            [begin, issue, value]
            for begin, versions in sorted(actuals.items())
            for issue, value in sorted(versions.items())
        ),
    )
    ledgers = {"editions": editions, "outturn": loads}
    pins["projection_sha256"] = {k: sha(v) for k, v in ledgers.items()}
    return ledgers, pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    lock = HERE / "sources.json"
    expected = json.loads(lock.read_text()) if args.check else None
    ledgers, pins = project(args.folder, args.fetch, expected)
    if args.check:
        if pins != expected:
            raise SystemExit("Source lock changed")
    else:
        lock.write_text(json.dumps(pins, sort_keys=True, indent=2) + "\n")
    for key, content in ledgers.items():
        target = HERE / (key + ".csv.gz")
        if args.check:
            if gzip.decompress(target.read_bytes()) != content:
                raise SystemExit(f"Projection differs: {key}")
        else:
            target.write_bytes(gzip.compress(content, mtime=0))
    print(pins["projection_sha256"])


if __name__ == "__main__":
    main()
