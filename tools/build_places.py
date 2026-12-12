"""Build assets/places.tsv.gz from the GeoNames cities1000.zip file.

GeoNames data (https://www.geonames.org/) is licensed under CC BY 4.0.
Download: https://download.geonames.org/export/dump/cities1000.zip

Usage (from the project folder):
    python tools/build_places.py path/to/cities1000.zip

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


def build(zip_path, output_path):
    count = 0

    with zipfile.ZipFile(zip_path) as archive, archive.open("cities1000.txt") as raw:
        rows = io.TextIOWrapper(raw, encoding="utf-8")

        with gzip.open(output_path, "wt", encoding="utf-8", newline="\n") as output:
            for line in rows:
                fields = line.rstrip("\n").split("\t")
                if len(fields) < 15 or fields[7] in SKIPPED_FEATURES:
                    continue

                name = fields[1].replace("\t", " ").strip()
                latitude = round(float(fields[4]), 4)
                longitude = round(float(fields[5]), 4)
                country = fields[8]
                population = int(fields[14] or 0)
                output.write(f"{name}\t{latitude}\t{longitude}\t{country}\t{population}\n")
                count += 1

    return count


if __name__ == "__main__":
    project = Path(__file__).resolve().parent.parent
    target = project / "assets" / "places.tsv.gz"
    written = build(sys.argv[1], target)
    print(f"{written} places written to {target} ({target.stat().st_size / 1024 / 1024:.1f} MB)")
