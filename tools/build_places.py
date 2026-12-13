"""Build assets/places.tsv.gz from GeoNames files.

GeoNames data (https://www.geonames.org/) is licensed under CC BY 4.0.
Downloads (https://download.geonames.org/export/dump/):
    cities1000.zip - towns and villages with at least 1000 inhabitants (whole world)
    CZ.zip, SK.zip - all places of one country, also small villages and hamlets

Usage (from the project folder):
    python tools/build_places.py path/to/cities1000.zip [path/to/CZ.zip path/to/SK.zip ...]

From a country file only populated places are taken (feature class P).
Output columns: name, latitude, longitude, country code, population.
"""

import gzip
import io
import sys
import zipfile
from pathlib import Path

# Feature codes that are not real towns/villages: parts of a city,
# historical, abandoned or destroyed places.
SKIPPED_FEATURES = {"PPLX", "PPLH", "PPLQ", "PPLW", "PPLCH"}


def _read_places(zip_path):
    """Yield GeoNames rows (lists of fields) of populated places from a zip file."""
    zip_path = Path(zip_path)
    member = zip_path.stem + ".txt"   # cities1000.zip -> cities1000.txt, CZ.zip -> CZ.txt

    with zipfile.ZipFile(zip_path) as archive, archive.open(member) as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 15 or fields[6] != "P" or fields[7] in SKIPPED_FEATURES:
                continue
            yield fields


def build(zip_paths, output_path):
    seen = set()   # GeoNames ids: a place is in cities1000 and in its country file
    count = 0

    with gzip.open(output_path, "wt", encoding="utf-8", newline="\n") as output:
        for zip_path in zip_paths:
            for fields in _read_places(zip_path):
                if fields[0] in seen:
                    continue
                seen.add(fields[0])

                name = fields[1].replace("\t", " ").strip()
                latitude = round(float(fields[4]), 4)
                longitude = round(float(fields[5]), 4)
                country = fields[8]
                population = int(fields[14] or 0)
                output.write(f"{name}\t{latitude}\t{longitude}\t{country}\t{population}\n")
                count += 1

    return count


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    project = Path(__file__).resolve().parent.parent
    target = Path(project / "assets" / "places.tsv.gz")
    written = build(sys.argv[1:], target)
    print(f"{written} places written to {target} ({target.stat().st_size / 1024 / 1024:.1f} MB)")
