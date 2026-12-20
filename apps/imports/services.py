"""Membaca file Excel/CSV, memvalidasi, lalu menyimpan baris yang valid."""

from pathlib import Path

import pandas as pd
from django.db import transaction

from .importers import IMPORTERS, RowError
from .models import ImportJob

MAX_ROWS = 50_000
FIRST_DATA_ROW = 2  # baris 1 di Excel adalah judul kolom


class FileReadError(ValueError):
    pass


def read_table(path: str, original_name: str) -> pd.DataFrame:
    suffix = Path(original_name).suffix.lower()
    if suffix not in {".xlsx", ".xlsm", ".csv"}:
        raise FileReadError("Format file harus .xlsx atau .csv.")
    try:
        if suffix == ".csv":
            df = pd.read_csv(path, dtype=str, keep_default_na=False, sep=None, engine="python")
        else:
            df = pd.read_excel(path, dtype=str, keep_default_na=False, engine="openpyxl")
    except Exception as exc:  # file rusak atau bukan tabel
        raise FileReadError(f"File tidak bisa dibaca: {exc}") from exc
    df.columns = [str(c).strip() for c in df.columns]
    df = df[[c for c in df.columns if c and not c.startswith("Unnamed")]]
    if len(df) > MAX_ROWS:
        raise FileReadError(f"File berisi {len(df):,} baris. Maksimal {MAX_ROWS:,} baris per impor.")
    return df


def _mapped_rows(job: ImportJob):
    df = read_table(job.file.path, job.original_name)
    for i, record in enumerate(df.to_dict("records")):
        yield i + FIRST_DATA_ROW, {key: str(record.get(col, "")) for key, col in job.mapping.items() if col}


def validate(job: ImportJob) -> ImportJob:
    importer = IMPORTERS[job.target]
    errors, total, valid, seen = [], 0, 0, set()
    for row_no, raw in _mapped_rows(job):
        total += 1
        try:
            data = importer.clean_row(raw)
            key = data[importer.key_field]
            if key in seen:
                raise RowError(f"{importer.key_field.upper()} {key} muncul lebih dari sekali di file")
            seen.add(key)
            valid += 1
        except RowError as e:
            errors.append({"row": row_no, "message": str(e)})
    job.total_rows, job.valid_rows, job.errors = total, valid, errors
    job.status = ImportJob.Status.VALIDATED
    job.save()
    return job


@transaction.atomic
def commit(job: ImportJob, user) -> ImportJob:
    importer = IMPORTERS[job.target]
    bad_rows = {e["row"] for e in job.errors}
    created = updated = 0
    for row_no, raw in _mapped_rows(job):
        if row_no in bad_rows:
            continue
        if importer.save_row(job.company, user, importer.clean_row(raw)):
            created += 1
        else:
            updated += 1
    job.created_count, job.updated_count = created, updated
    job.status = ImportJob.Status.DONE
    job.save()
    return job
