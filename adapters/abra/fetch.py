"""Download the images ABRA uses, from the public buckets of the Imaging Data Commons. It needs no account.

    python fetch.py <folder> [set]

`series.tsv` lists every series at one fixed version, with a hash over its files. Run it again to go on where it stopped.
"""
import csv
import hashlib
import http.client
import shutil
import sys
import threading
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

HERE, LINKS = Path(__file__).resolve().parent, threading.local()
NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


def get(bucket, path):
    """One file, over a connection each thread keeps open."""
    for n in range(6):
        try:
            links = LINKS.__dict__
            if bucket not in links:
                links[bucket] = http.client.HTTPSConnection(f"{bucket}.s3.amazonaws.com", timeout=120)
            links[bucket].request("GET", "/" + path)
            r = links[bucket].getresponse()
            body = r.read()
            if r.status == 200:
                return body
            raise OSError(f"{path}: {r.status}")
        except (OSError, http.client.HTTPException):
            links.pop(bucket, None)
            if n == 5:
                raise


def names(bucket, folder):
    """Every file of a series. Amazon lists 1,000 at a time."""
    found, after = [], ""
    while True:
        page = ET.fromstring(get(bucket, f"?list-type=2&prefix={folder}/&start-after={quote(after)}"))
        keys = [k.text for k in page.iter(NS + "Key")]
        found += [k for k in keys if k.endswith(".dcm")]
        if page.findtext(NS + "IsTruncated") != "true":
            return found
        after = keys[-1]


def digest(folder):
    """One hash for a series: over the hashes of its files, sorted."""
    return hashlib.sha256("".join(sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob("*.dcm"))).encode()).hexdigest()


def series(row, out, files):
    """Download one series, unless it is here already."""
    to = out / "studies" / row["study"] / row["series"]
    if to.is_dir():
        return
    part = to.with_name(to.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    list(files.map(lambda key: (part / key.rsplit("/", 1)[-1]).write_bytes(get(row["bucket"], key)), names(row["bucket"], row["folder"])))
    got = digest(part)
    if got != row["sha256"]:
        raise SystemExit(f"series {row['series']} is not the one the adapter was written for (sha256 {got})")
    part.rename(to)


def wanted(set_name):
    with open(HERE / "series.tsv") as f:
        return [r for r in csv.DictReader(f, delimiter="\t") if set_name in r["sets"].split(",")]


if __name__ == "__main__":
    out, rows = Path(sys.argv[1]), wanted(sys.argv[2] if len(sys.argv) > 2 else "full")
    with ThreadPoolExecutor(64) as files, ThreadPoolExecutor(8) as pool:
        for n, _ in enumerate(pool.map(lambda r: series(r, out, files), rows), 1):
            print(f"\r{n} of {len(rows)} series", end="", flush=True)
    print()
