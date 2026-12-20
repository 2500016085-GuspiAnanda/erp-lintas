from decimal import Decimal

from django.db import transaction

from apps.core.models import Company

from .models import Account, JournalEntry, JournalLine


class UnbalancedJournal(ValueError):
    pass


@transaction.atomic
def post_journal(company, user, *, date, description, lines, source=None) -> JournalEntry:
    """Buat jurnal berimbang.

    `lines` berisi tuple (kode_akun, debit, kredit). Baris bernilai nol dilewati.
    """
    lines = [(code, Decimal(d), Decimal(c)) for code, d, c in lines if d or c]
    total_debit = sum(d for _, d, _ in lines)
    total_credit = sum(c for _, _, c in lines)
    if total_debit != total_credit:
        raise UnbalancedJournal(f"Debit {total_debit} tidak sama dengan kredit {total_credit}")
    # Kunci baris perusahaan supaya dua posting bersamaan tidak mendapat nomor yang sama.
    Company.objects.select_for_update().get(pk=company.pk)
    count = JournalEntry.objects.for_company(company).count() + 1
    entry = JournalEntry.objects.create(
        company=company, created_by=user, date=date, number=f"JU-{date:%y%m}-{count:05d}",
        description=description,
        source_type=type(source).__name__ if source is not None else "",
        source_id=source.pk if source is not None else None,
    )
    JournalLine.objects.bulk_create(
        JournalLine(entry=entry, account=Account.get(company, code), debit=d, credit=c) for code, d, c in lines
    )
    return entry
