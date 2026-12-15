"""File writers shared by pipeline steps."""

import re
import shutil
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

# Fixed workbook timestamp so that a rebuild produces a byte-identical file.
XLSX_TIMESTAMP = datetime(2026, 11, 2)


def _normalize_xlsx_timestamps(path):
    """Rewrite the xlsx zip with fixed entry dates and a fixed 'modified' property (openpyxl sets
    it to the save time); otherwise every rebuild gives a new file hash."""
    with zipfile.ZipFile(path) as source:
        entries = [(info.filename, source.read(info.filename)) for info in source.infolist()]
    stamp = XLSX_TIMESTAMP.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    entries = [
        (
            (name, re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + stamp, content))
            if name == "docProps/core.xml"
            else (name, content)
        )
        for name, content in entries
    ]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for filename, content in entries:
            info = zipfile.ZipInfo(filename, date_time=XLSX_TIMESTAMP.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, content)


def copy_with_retry(source, target, attempts=5, wait_seconds=2):
    """Copy a finished file into the project. The project folder can sit in a synced folder
    (iCloud Desktop), where a file that is being uploaded briefly refuses writes."""
    for attempt in range(1, attempts + 1):
        try:
            shutil.copyfile(source, target)
            return
        except (TimeoutError, OSError):
            if attempt == attempts:
                raise
            time.sleep(wait_seconds)


def write_xlsx(path, sheets):
    """Write {sheet name: dataframe} to a deterministic xlsx file. The workbook is built in a local
    temporary folder and copied into place, so a half-written file never appears in the project."""
    path = Path(path)
    with tempfile.TemporaryDirectory() as folder:
        temporary = Path(folder) / path.name
        with pd.ExcelWriter(temporary, engine="openpyxl") as writer:
            for sheet_name, sheet_df in sheets.items():
                sheet_df.to_excel(writer, sheet_name=sheet_name, index=False)
            writer.book.properties.created = XLSX_TIMESTAMP
        _normalize_xlsx_timestamps(temporary)
        copy_with_retry(temporary, path)
