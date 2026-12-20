from django.db.models import Sum
from django.shortcuts import render

from apps.core.permissions import role_required

from .models import Account, JournalEntry


@role_required("finance")
def journal_list(request):
    entries = (JournalEntry.objects.for_company(request.company)
               .prefetch_related("lines__account")[:100])
    return render(request, "accounting/journal.html", {"entries": entries})


@role_required("finance")
def trial_balance(request):
    accounts = (Account.objects.for_company(request.company)
                .annotate(d=Sum("lines__debit"), c=Sum("lines__credit")).order_by("code"))
    rows, total_d, total_c = [], 0, 0
    for a in accounts:
        net = (a.d or 0) - (a.c or 0)
        debit, credit = (net, 0) if net >= 0 else (0, -net)
        total_d += debit
        total_c += credit
        rows.append({"account": a, "debit": debit, "credit": credit})
    return render(request, "accounting/trial_balance.html",
                  {"rows": rows, "total_debit": total_d, "total_credit": total_c})
