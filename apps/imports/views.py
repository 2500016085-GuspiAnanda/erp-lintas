from django import forms
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.permissions import role_required

from . import services
from .importers import IMPORTERS
from .models import ImportJob

TARGET_LIST = {"products": "produk", "customers": "pelanggan"}

# 50.000 baris Excel biasa jauh di bawah ini. Batas ini mencegah file raksasa memenuhi disk
# atau memori server sebelum jumlah barisnya sempat dicek.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class UploadForm(forms.Form):
    target = forms.ChoiceField(label="Jenis data", choices=[(k, v.title) for k, v in IMPORTERS.items()])
    file = forms.FileField(label="File Excel atau CSV",
                           help_text="Baris pertama harus berisi judul kolom. Maksimal 50.000 baris dan 10 MB.")

    def clean_file(self):
        f = self.cleaned_data["file"]
        if f.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError(f"Ukuran file maksimal {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        return f


def _job(request, pk):
    return get_object_or_404(ImportJob.objects.for_company(request.company), pk=pk)


@role_required("imports")
def upload(request):
    form = UploadForm(request.POST or None, request.FILES or None, initial={"target": request.GET.get("target")})
    if request.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        job = ImportJob(company=request.company, created_by=request.user, target=form.cleaned_data["target"],
                        file=f, original_name=f.name)
        job.save()
        try:
            df = services.read_table(job.file.path, job.original_name)
        except services.FileReadError as e:
            job.file.delete(save=False)  # job.delete() hanya menghapus baris database, bukan filenya
            job.delete()
            form.add_error("file", str(e))
        else:
            job.columns = list(df.columns)
            job.mapping = IMPORTERS[job.target].guess_mapping(job.columns)
            job.total_rows = len(df)
            job.save()
            return redirect("imports:mapping", pk=job.pk)
    recent = ImportJob.objects.for_company(request.company)[:5]
    return render(request, "imports/upload.html", {"form": form, "recent": recent, "step": 1})


@role_required("imports")
def mapping(request, pk):
    job = _job(request, pk)
    importer = IMPORTERS[job.target]
    if request.method == "POST":
        job.mapping = {f.key: request.POST.get(f.key, "") for f in importer.fields if request.POST.get(f.key)}
        missing = [f.label for f in importer.fields if f.required and f.key not in job.mapping]
        if missing:
            messages.error(request, "Pilih kolom untuk: " + ", ".join(missing) + ".")
        else:
            job.save()
            services.validate(job)
            return redirect("imports:review", pk=job.pk)
    rows = [{"field": f, "selected": job.mapping.get(f.key, "")} for f in importer.fields]
    return render(request, "imports/mapping.html", {"job": job, "importer": importer, "rows": rows, "step": 2})


@role_required("imports")
def review(request, pk):
    job = _job(request, pk)
    return render(request, "imports/review.html", {
        "job": job, "importer": IMPORTERS[job.target], "errors": job.errors[:100], "step": 3,
        "list_slug": TARGET_LIST.get(job.target),
    })


@require_POST
@role_required("imports")
def commit(request, pk):
    job = _job(request, pk)
    if job.status != ImportJob.Status.VALIDATED:
        messages.error(request, "Impor ini sudah diproses atau belum divalidasi.")
        return redirect("imports:review", pk=job.pk)
    services.commit(job, request.user)
    messages.success(request, f"{job.created_count} data baru dan {job.updated_count} data diperbarui.")
    return redirect("imports:review", pk=job.pk)
