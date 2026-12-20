# Bab 5: App accounting, Akun dan Jurnal

Folder: [apps/accounting/](../../apps/accounting/)

Di MVP ini jurnal **tidak diketik manual**. Jurnal dibuat otomatis oleh modul lain:

| Kejadian | Pembuat jurnal |
| --- | --- |
| Stok awal | `inventory.services.opening_stock` |
| Posting faktur | `sales.services.post_invoice` |
| Pembayaran | `sales.services.receive_payment` |

| File | Isi |
| --- | --- |
| `models.py` | Jenis akun, kode akun standar, `Account`, `JournalEntry`, `JournalLine` |
| `services.py` | `post_journal`: satu-satunya pintu pembuatan jurnal |
| `views.py` | Daftar jurnal dan neraca saldo |
| `urls.py`, `admin.py` | Alamat dan panel admin |

App ini belum punya `tests.py` sendiri. Jurnalnya diuji lewat tes penjualan ([Bab 6](06-sales.md)).

---

## Sekilas akuntansi

Setiap transaksi dicatat **dua sisi** (double entry): debit dan kredit, dengan jumlah yang **harus sama**.

| Jenis akun | Bertambah di | Contoh |
| --- | --- | --- |
| Aset | Debit | Kas, Bank, Piutang, Persediaan |
| Beban | Debit | HPP, Beban operasional |
| Kewajiban | Kredit | Utang usaha |
| Ekuitas | Kredit | Modal |
| Pendapatan | Kredit | Penjualan |

Contoh menjual barang Rp 100.000 secara kredit, dengan modal barangnya Rp 60.000:

| Akun | Debit | Kredit |
| --- | --- | --- |
| Piutang usaha | 100.000 | |
| Penjualan | | 100.000 |
| Harga pokok penjualan | 60.000 | |
| Persediaan barang | | 60.000 |
| **Total** | **160.000** | **160.000** |

---

## models.py

### Jenis akun

```python
class AccountType(models.TextChoices):
    ASSET = "asset", "Aset"
    LIABILITY = "liability", "Kewajiban"
    EQUITY = "equity", "Ekuitas"
    INCOME = "income", "Pendapatan"
    EXPENSE = "expense", "Beban"
```

### Kode akun standar

```python
CASH, BANK, RECEIVABLE, INVENTORY = "1101", "1102", "1201", "1301"
PAYABLE, OPENING_EQUITY, SALES, COGS, OPEX = "2101", "3101", "4101", "5101", "6101"
```

Penugasan berganda: `CASH = "1101"`, `BANK = "1102"`, dan seterusnya. Digit pertama kode mengikuti kebiasaan akuntansi Indonesia: 1 aset, 2 kewajiban, 3 ekuitas, 4 pendapatan, 5 HPP, 6 beban.

Modul lain memakai nama konstanta, misalnya `acc.RECEIVABLE`, bukan `"1201"`. Kalau salah ketik nama konstanta, Python langsung error. Kalau salah ketik kode berupa teks, kesalahannya diam-diam lolos.

```python
DEFAULT_ACCOUNTS = {
    CASH: ("Kas", AccountType.ASSET),
    BANK: ("Bank", AccountType.ASSET),
    RECEIVABLE: ("Piutang usaha", AccountType.ASSET),
    ...
}
```

Dict dari kode ke pasangan (nama, jenis). Dipakai untuk membuat akun otomatis.

### Account

```python
class Account(TenantModel):
    code = models.CharField("kode", max_length=20)
    name = models.CharField("nama akun", max_length=120)
    type = models.CharField("jenis", max_length=20, choices=AccountType.choices)
    ...

    @classmethod
    def get(cls, company, code: str) -> "Account":
        """Ambil akun standar; dibuat otomatis jika perusahaan belum punya."""
        name, type_ = DEFAULT_ACCOUNTS[code]
        account, _ = cls.objects.get_or_create(company=company, code=code, defaults={"name": name, "type": type_})
        return account
```

| Bagian | Arti |
| --- | --- |
| Akun milik perusahaan | Setiap perusahaan punya bagan akun sendiri (mewarisi `TenantModel`) |
| `@classmethod` | Dipanggil lewat kelas: `Account.get(company, "1101")`. `cls` berisi kelas `Account` |
| `-> "Account"` | Tipe ditulis sebagai teks, karena saat baris ini dibaca Python, kelas `Account` belum selesai dibuat |
| `name, type_ = DEFAULT_ACCOUNTS[code]` | Bongkar tuple menjadi dua variabel. Garis bawah di `type_` karena `type` adalah nama fungsi bawaan Python |
| `get_or_create(..., defaults=...)` | Cari akun dengan perusahaan + kode. Kalau belum ada, buat dengan nama dan jenis dari `defaults` |

Perusahaan baru tidak perlu menyiapkan bagan akun. Akun terbentuk sendiri saat pertama kali dipakai.

```python
    def balance(self) -> Decimal:
        totals = self.lines.aggregate(d=Sum("debit"), c=Sum("credit"))
        debit, credit = totals["d"] or Decimal("0"), totals["c"] or Decimal("0")
        normal_debit = self.type in {AccountType.ASSET, AccountType.EXPENSE}
        return debit - credit if normal_debit else credit - debit
```

- `self.lines` adalah semua baris jurnal akun ini (dari `related_name="lines"` di `JournalLine`).
- `aggregate(d=Sum("debit"), c=Sum("credit"))` menghasilkan `{"d": total_debit, "c": total_kredit}`.
- `or Decimal("0")`: kalau belum ada baris, hasil Sum adalah `None`, jadi diganti 0.
- Aset dan beban bersaldo normal debit (debit − kredit). Lainnya kredit − debit. Dengan begitu saldo Penjualan tampil positif.

Method ini belum dipakai view mana pun, tetapi siap untuk laporan berikutnya.

### JournalEntry dan JournalLine

```python
class JournalEntry(TenantModel):
    date = models.DateField("tanggal")
    number = models.CharField("nomor", max_length=30)
    description = models.CharField("keterangan", max_length=255)
    source_type = models.CharField(max_length=40, blank=True)
    source_id = models.PositiveBigIntegerField(null=True, blank=True)


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="lines")
    debit = models.DecimalField(default=Decimal("0"), **MONEY)
    credit = models.DecimalField(default=Decimal("0"), **MONEY)
```

- **JournalEntry** adalah kepala jurnal: tanggal, nomor, keterangan, asal.
- **JournalLine** adalah barisnya. Satu jurnal punya minimal dua baris.
- `JournalLine` mewarisi `models.Model`, bukan `TenantModel`. Ia tidak perlu kolom `company` sendiri karena perusahaannya bisa diketahui dari `entry`.
- `entry` dengan `CASCADE`: kalau kepala jurnal dihapus, barisnya ikut terhapus.
- `account` dengan `PROTECT`: akun yang sudah dipakai tidak bisa dihapus.
- `source_type` dan `source_id` menunjukkan asal jurnal, misalnya `"SalesInvoice"` + 12.

---

## services.py: post_journal

```python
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
```

Contoh pemanggilan (dari penjualan):

```python
post_journal(company, user, date=..., description="Penjualan INV-2612-0001 - Budi", source=invoice,
             lines=[(acc.RECEIVABLE, 100000, 0), (acc.SALES, 0, 100000),
                    (acc.COGS, 60000, 0), (acc.INVENTORY, 0, 60000)])
```

Baris per baris:

| Baris | Arti |
| --- | --- |
| `class UnbalancedJournal(ValueError): pass` | Error khusus. `pass` artinya isi kelasnya kosong, cukup punya nama sendiri |
| `[(code, Decimal(d), Decimal(c)) for code, d, c in lines if d or c]` | Ubah semua angka ke Decimal, dan **buang baris yang debit dan kreditnya 0**. Contoh: faktur dengan HPP 0 tidak membuat baris HPP kosong |
| `sum(d for _, d, _ in lines)` | Jumlah semua debit. `_` dipakai untuk bagian tuple yang diabaikan |
| `if total_debit != total_credit: raise` | **Penjaga utama**: jurnal yang tidak seimbang tidak pernah tersimpan. Karena ada di dalam transaksi, perubahan stok dan faktur yang memanggilnya ikut batal |
| `Company.objects.select_for_update().get(...)` | Kunci baris perusahaan. Dua posting bersamaan di perusahaan yang sama harus antre, supaya nomor jurnal tidak kembar |
| `count() + 1` | Nomor urut = jumlah jurnal perusahaan + 1 |
| `f"JU-{date:%y%m}-{count:05d}"` | Contoh: `JU-2612-00042`. Bagian tahun-bulan mengikuti tanggal jurnal, tetapi nomor urutnya terus naik (tidak mulai dari 1 tiap bulan) |
| `type(source).__name__` | Nama kelas objek sumber: `"SalesInvoice"` atau `"CustomerPayment"` |
| `... if source is not None else ""` | Stok awal tidak punya objek sumber, jadi kosong |
| `bulk_create(...)` | Simpan semua baris dengan **satu** perintah ke database, lebih cepat daripada satu per satu |
| `Account.get(company, code)` | Ambil akun, buat kalau belum ada |

---

## views.py

### journal_list

```python
@role_required("finance")
def journal_list(request):
    entries = (JournalEntry.objects.for_company(request.company)
               .prefetch_related("lines__account")[:100])
    return render(request, "accounting/journal.html", {"entries": entries})
```

- Hanya Owner, Manajer, dan Finance.
- `prefetch_related("lines__account")`: template menampilkan setiap jurnal beserta baris dan nama akunnya. Tanpa prefetch, 100 jurnal butuh lebih dari 100 query. Dengan prefetch, cukup 3 query: jurnal, semua barisnya, semua akunnya.
- `[:100]` adalah 100 jurnal terbaru.

### trial_balance: neraca saldo

```python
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
```

**Neraca saldo** adalah daftar semua akun beserta saldonya. Kalau pencatatan benar, total debit = total kredit.

| Baris | Arti |
| --- | --- |
| `.annotate(d=Sum("lines__debit"), ...)` | Tambahkan ke setiap akun dua angka: total debit dan total kredit semua barisnya. Hasilnya bisa dibaca sebagai `a.d` dan `a.c` |
| `rows, total_d, total_c = [], 0, 0` | Tiga variabel diisi sekaligus |
| `net = debit − kredit` | Saldo bersih |
| `(net, 0) if net >= 0 else (0, -net)` | Saldo positif ditaruh di kolom debit. Saldo negatif dibalik tandanya dan ditaruh di kolom kredit |
| `rows.append({...})` | Satu baris tabel |

Template menampilkan label "Seimbang" kalau `total_debit == total_credit`.

---

## urls.py

```python
urlpatterns = [
    path("", views.journal_list, name="journal"),                    # /jurnal/
    path("neraca-saldo/", views.trial_balance, name="trial_balance"),# /jurnal/neraca-saldo/
]
```

## admin.py

`JournalEntryAdmin` menampilkan baris-baris jurnal langsung di halaman jurnalnya (`inlines = [JournalLineInline]`). `AccountAdmin` menampilkan kode, nama, jenis, dan perusahaan.

---

Lanjut ke [Bab 6: sales](06-sales.md).
