# Bab 0: Bekal Python dan Django

Bab ini menjelaskan istilah yang akan muncul terus di bab-bab berikutnya. Kalau sudah paham, lompat ke [Bab 1](01-config.md).

## 1. Python dasar yang dipakai di proyek ini

### Variabel, teks, angka

```python
nama = "Kaos Polos"          # teks (string, str)
qty = 5                      # bilangan bulat (int)
harga = Decimal("65000.00")  # angka desimal yang tepat, untuk uang
aktif = True                 # benar/salah (bool)
kosong = None                # "tidak ada nilai"
```

Kenapa uang memakai `Decimal`, bukan `float`? `float` menyimpan angka dalam bentuk biner, sehingga `0.1 + 0.2` hasilnya `0.30000000000000004`. Untuk uang, selisih sekecil apa pun bisa membuat neraca tidak seimbang. `Decimal("0.1") + Decimal("0.2")` hasilnya tepat `0.3`.

### f-string: menyisipkan nilai ke dalam teks

```python
f"Stok {product.name} tinggal {available:g}"
f"INV-{date:%y%m}-{seq:04d}"
```

- `{product.name}` diganti isi variabel.
- `{available:g}` artinya format angka tanpa nol berlebih (`5.000` menjadi `5`).
- `{date:%y%m}` artinya format tanggal: tahun 2 digit + bulan 2 digit (`2612`).
- `{seq:04d}` artinya bilangan bulat, minimal 4 digit, diisi nol di depan (`7` menjadi `0007`).
- `{x:,.0f}` artinya pemisah ribuan koma, tanpa desimal (`1234567` menjadi `1,234,567`).

### List, dict, tuple, set

```python
daftar = [1, 2, 3]                    # list: urutan, bisa diubah
kamus = {"sku": "KAOS-L", "qty": 5}   # dict: pasangan kunci -> nilai
pasangan = ("1101", 100, 0)           # tuple: urutan, tidak bisa diubah
himpunan = {"owner", "admin"}         # set: tanpa urutan, tanpa duplikat, cek "ada/tidak" cepat
```

### List comprehension: membuat list dengan satu baris

```python
[line.product for line in lines]
```

Artinya "untuk setiap `line` di `lines`, ambil `line.product`, kumpulkan jadi list". Sama dengan:

```python
hasil = []
for line in lines:
    hasil.append(line.product)
```

Dengan syarat:

```python
[h for h in "a,b,,c".split(",") if h]   # ["a", "b", "c"], teks kosong dibuang
```

Dict comprehension memakai kurung kurawal:

```python
{b.product_id: b.qty_on_hand for b in balances}   # {produk_id: stok, ...}
```

### Fungsi

```python
def growth(current: Decimal, previous: Decimal):
    if not previous:
        return None
    return (current - previous) / previous * 100
```

- `def nama(parameter):` membuat fungsi.
- `current: Decimal` adalah **petunjuk tipe** (type hint): parameter ini seharusnya Decimal. Python tidak memaksanya, tapi membantu pembaca.
- `-> Decimal` setelah tanda kurung artinya fungsi mengembalikan Decimal.
- `return` mengembalikan nilai dan menghentikan fungsi.
- `if not previous:` bernilai benar kalau `previous` adalah `0`, `None`, teks kosong, atau list kosong.

Parameter dengan tanda `*`:

```python
def receive(company, user, *, product, warehouse, qty, ...):
```

Semua parameter setelah `*` **wajib ditulis dengan nama**: `receive(c, u, product=p, warehouse=w, qty=5)`. Ini mencegah tertukar urutan antara `qty` dan `unit_cost`, yang sama-sama angka.

`**kwargs` artinya "terima parameter bernama apa pun, kumpulkan jadi dict". Sebaliknya, `fungsi(**kamus)` artinya "isi parameter dari dict".

### Kelas dan objek

```python
class InsufficientStock(ValueError):
    def __init__(self, product, available, requested):
        self.product = product
        super().__init__(f"Stok {product.name} tinggal ...")
```

- `class A(B):` membuat kelas `A` yang **mewarisi** `B`. Semua kemampuan `B` dimiliki `A`.
- `__init__` dijalankan saat objek dibuat.
- `self` adalah objek itu sendiri.
- `super().__init__(...)` menjalankan `__init__` milik kelas induk.

`@property` membuat method bisa dibaca seperti atribut biasa:

```python
@property
def outstanding(self):
    return self.total - self.paid_amount

invoice.outstanding    # tanpa tanda kurung ()
```

`@classmethod` adalah method milik kelas, bukan objek. Dipanggil `Account.get(...)`, bukan `account.get(...)`.

`@dataclass` membuat kelas penampung data tanpa perlu menulis `__init__` sendiri:

```python
@dataclass(frozen=True)
class Field:
    key: str
    label: str
    required: bool = False
```

`Field("sku", "SKU", True)` langsung jadi objek. `frozen=True` artinya nilainya tidak bisa diubah setelah dibuat.

### Error: raise, try, except

```python
try:
    services.post_invoice(invoice, request.user)
except (services.InvoiceError, InsufficientStock) as e:
    messages.error(request, f"Faktur belum diposting: {e}.")
else:
    messages.success(request, "...")
```

- `raise X(...)` memunculkan error dan menghentikan fungsi.
- `try:` mencoba menjalankan.
- `except X as e:` dijalankan kalau muncul error jenis X. `e` berisi error-nya.
- `else:` dijalankan kalau **tidak** ada error.

### Dekorator

```python
@role_required("finance")
def journal_list(request):
    ...
```

Dekorator "membungkus" fungsi. Saat `journal_list` dipanggil, yang sebenarnya jalan adalah pembungkusnya dulu (cek peran). Kalau lolos, barulah `journal_list` asli dijalankan. Dekorator ditulis dari atas ke bawah, tetapi pembungkus terluar adalah yang paling atas.

### Import

```python
from decimal import Decimal              # dari library bawaan Python
from django.db import models             # dari library Django
from apps.core.models import TenantModel # dari app lain di proyek ini
from .models import StockBalance         # titik = dari folder yang sama
from . import services                   # import seluruh file services.py di folder yang sama
```

## 2. Django dasar

### Proyek dan app

- **Proyek** adalah keseluruhan aplikasi. Pengaturannya di `config/`.
- **App** adalah satu fitur (penjualan, stok, dan lainnya) di `apps/<nama>/`.

### Model: kelas = tabel database

```python
class Product(TenantModel):
    sku = models.CharField("SKU", max_length=50)
    sell_price = models.DecimalField("harga jual", max_digits=18, decimal_places=2)
```

- Satu kelas model = satu tabel. Satu atribut = satu kolom. Satu objek = satu baris.
- Teks pertama (`"SKU"`) adalah label yang tampil di form dan admin.
- Django otomatis menambah kolom `id` sebagai nomor unik setiap baris. `pk` (primary key) adalah nama lain untuk `id`.

Jenis kolom yang dipakai:

| Jenis | Isi |
| --- | --- |
| `CharField(max_length=n)` | Teks pendek, maksimal n huruf |
| `TextField` | Teks panjang |
| `DecimalField(max_digits, decimal_places)` | Angka desimal tepat |
| `PositiveIntegerField` | Bilangan bulat ≥ 0 |
| `BooleanField` | Benar/salah |
| `DateField`, `DateTimeField` | Tanggal, tanggal + jam |
| `EmailField` | Teks yang divalidasi sebagai email |
| `JSONField` | Data bebas (list/dict) disimpan sebagai JSON |
| `FileField` | Path file unggahan |
| `ForeignKey(Model)` | Penunjuk ke baris di tabel lain |

Pilihan yang sering muncul:

| Pilihan | Arti |
| --- | --- |
| `blank=True` | Boleh kosong di form |
| `null=True` | Boleh `NULL` di database |
| `default=...` | Nilai awal |
| `auto_now_add=True` | Diisi waktu saat baris dibuat |
| `auto_now=True` | Diisi waktu setiap kali disimpan |
| `choices=...` | Hanya boleh nilai dari daftar |

`on_delete` di ForeignKey menentukan apa yang terjadi saat baris yang ditunjuk dihapus:

| Nilai | Arti |
| --- | --- |
| `CASCADE` | Ikut dihapus |
| `PROTECT` | Penghapusan ditolak (error) |
| `SET_NULL` | Penunjuknya dikosongkan |

`related_name="invoices"` memberi nama untuk arah sebaliknya: dari pelanggan, `customer.invoices.all()` mengambil semua fakturnya. `related_name="+"` artinya arah sebaliknya tidak dibuat.

`class Meta:` di dalam model berisi pengaturan tabel:

| Isi Meta | Arti |
| --- | --- |
| `ordering = ["name"]` | Urutan bawaan saat diambil. `"-date"` = terbaru dulu |
| `verbose_name` | Nama tampilan model |
| `constraints = [UniqueConstraint(...)]` | Aturan database, misalnya kombinasi kolom harus unik |
| `indexes = [...]` | Indeks untuk mempercepat pencarian |
| `abstract = True` | Kelas ini hanya induk, tidak punya tabel sendiri |

`TextChoices` membuat daftar pilihan:

```python
class Status(models.TextChoices):
    DRAFT = "draft", "Draft"        # nilai di database, label tampilan
    POSTED = "posted", "Diposting"
```

`invoice.get_status_display()` mengembalikan labelnya ("Diposting").

### ORM: mengambil data tanpa menulis SQL

```python
Product.objects.all()                          # semua produk
Product.objects.filter(is_active=True)         # yang aktif
Product.objects.filter(sell_price__gt=100000)  # harga > 100.000
Product.objects.get(pk=5)                      # tepat satu, error kalau tidak ada
Product.objects.filter(...).first()            # satu pertama, atau None
Product.objects.filter(...).exists()           # True/False
Product.objects.filter(...).count()            # jumlah
Product.objects.create(sku="A", name="B")      # buat dan simpan
Product.objects.get_or_create(...)             # ambil, atau buat kalau belum ada
Product.objects.update_or_create(...)          # perbarui, atau buat kalau belum ada
```

Akhiran setelah `__` (dua garis bawah) adalah **operator pencarian**:

| Akhiran | Arti |
| --- | --- |
| `__gt`, `__gte`, `__lt`, `__lte` | >, ≥, <, ≤ |
| `__icontains` | Mengandung teks, tanpa peduli huruf besar/kecil |
| `__startswith` | Diawali teks |
| `__in` | Termasuk dalam daftar |
| `__range` | Di antara dua nilai (inklusif) |
| `customer__name` | Menyeberang ke tabel lain: nama dari pelanggan |

`Q` menggabungkan syarat dengan "atau":

```python
qs.filter(Q(number__icontains=q) | Q(customer__name__icontains=q))
```

`F` merujuk kolom lain di baris yang sama:

```python
qs.filter(qty_on_hand__lte=F("product__min_stock"))   # stok <= stok minimum produknya
```

Agregasi (menjumlah):

```python
qs.aggregate(total=Sum("total"))          # {"total": Decimal(...)} untuk semua baris
qs.values("customer_id").annotate(n=Count("id"))   # per pelanggan: jumlah faktur
```

`.aggregate()` menghasilkan satu angka. `.values(...).annotate(...)` menghasilkan satu angka **per kelompok** (seperti GROUP BY di SQL).

`Coalesce(Sum(...), Value(ZERO))` artinya "kalau hasil Sum kosong (tidak ada baris), pakai 0".

Mempercepat query:
- `select_related("customer")` mengambil data pelanggan sekaligus dalam satu query.
- `prefetch_related("lines__account")` mengambil semua baris jurnal dan akunnya dalam beberapa query sekaligus, bukan satu query per jurnal.

QuerySet itu **malas**: `Product.objects.filter(...)` belum menyentuh database. Database baru dibaca saat datanya dipakai (di-loop, `list()`, `count()`, ditampilkan di template).

### Migration

Setiap kali model berubah, jalankan:

```powershell
python manage.py makemigrations   # buat file perubahan di migrations/
python manage.py migrate          # terapkan ke database
```

File di folder `migrations/` dibuat otomatis. Jangan diedit manual.

### Transaksi

```python
@transaction.atomic
def post_invoice(...):
```

Semua perubahan database di dalam fungsi ini **berhasil semua atau batal semua**. Kalau di tengah jalan muncul error, semua yang sudah diubah dikembalikan seperti semula.

`select_for_update()` mengunci baris sampai transaksi selesai. Kalau ada proses lain yang ingin mengubah baris yang sama, proses itu menunggu.

### Request dan view

**View** adalah fungsi yang menerima `request` (permintaan dari browser) dan mengembalikan halaman.

```python
def invoice_list(request):
    q = request.GET.get("q", "")       # parameter di URL: /penjualan/?q=budi
    if request.method == "POST":       # form dikirim
        data = request.POST            # isi form
    return render(request, "sales/list.html", {"invoices": ...})
```

| Isi request | Arti |
| --- | --- |
| `request.GET` | Parameter di URL (setelah tanda `?`) |
| `request.POST` | Isi form yang dikirim |
| `request.FILES` | File yang diunggah |
| `request.method` | `"GET"` (buka halaman) atau `"POST"` (kirim form) |
| `request.user` | Pengguna yang login |
| `request.session` | Penyimpanan per pengguna antar halaman |
| `request.path` | Alamat halaman, misalnya `/penjualan/` |
| `request.htmx` | `True` kalau permintaan datang dari HTMX |
| `request.company`, `request.membership` | Ditambahkan oleh middleware proyek ini |

Jawaban view:

| Fungsi | Arti |
| --- | --- |
| `render(request, "file.html", context)` | Tampilkan template dengan data `context` |
| `redirect("app:nama", pk=5)` | Pindah ke halaman lain |
| `HttpResponse(isi)` | Jawaban mentah, misalnya file Excel |
| `get_object_or_404(qs, pk=5)` | Ambil satu data. Kalau tidak ada, halaman 404 |
| `raise Http404` | Tampilkan halaman 404 |
| `raise PermissionDenied` | Tampilkan halaman 403 (dilarang) |

### Pola Post/Redirect/Get

Hampir semua form di proyek ini memakai pola yang sama:

```python
form = SomeForm(request.POST or None)
if request.method == "POST" and form.is_valid():
    form.save()
    return redirect(...)        # sukses: pindah halaman
return render(request, ..., {"form": form})   # pertama buka, atau ada error
```

1. Pertama kali dibuka (GET): `request.POST` kosong, jadi `request.POST or None` = `None`. Form kosong ditampilkan.
2. Form dikirim (POST): form diisi data kiriman, lalu dicek `is_valid()`.
3. Valid: simpan, lalu **redirect**. Redirect mencegah data terkirim dua kali kalau pengguna menekan refresh.
4. Tidak valid: tampilkan form lagi lengkap dengan pesan error.

### Form

```python
class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name", "npwp", "address")
```

- `forms.Form` adalah form biasa.
- `forms.ModelForm` adalah form yang dibuat otomatis dari model. `form.save()` langsung menyimpan ke database.
- `form.is_valid()` menjalankan semua pengecekan.
- `form.cleaned_data` berisi data yang sudah dicek dan diubah ke tipe yang benar (teks "5" menjadi angka 5).
- `clean_<field>()` adalah pengecekan tambahan untuk satu field.
- `clean()` adalah pengecekan yang melibatkan beberapa field sekaligus.
- `self.add_error("field", "pesan")` menempelkan pesan error ke field tertentu.

**Formset** adalah sekumpulan form yang sama, misalnya 5 baris produk di satu faktur.

### URL

```python
app_name = "sales"
urlpatterns = [
    path("<int:pk>/", views.invoice_detail, name="detail"),
]
```

- `<int:pk>` menangkap angka dari URL dan mengirimnya ke view sebagai `pk`.
- `name="detail"` memberi nama. Di kode, `redirect("sales:detail", pk=5)`. Di template, `{% url 'sales:detail' 5 %}`. Kalau alamatnya diubah, kode yang memakai nama tidak perlu diubah.

### Middleware dan context processor

- **Middleware** dijalankan di setiap request, sebelum view. Contoh di proyek ini: menentukan perusahaan aktif.
- **Context processor** menambahkan data ke setiap template. Contoh: `company` dan `nav_access`.

### Tes

```python
class MyTests(TestCase):
    def setUp(self):              # dijalankan sebelum setiap tes
        self.company = Company.objects.create(name="A")

    def test_sesuatu(self):       # nama harus diawali test_
        resp = self.client.get("/penjualan/")
        self.assertEqual(resp.status_code, 200)
```

- `TestCase` memakai database sementara yang dikosongkan setelah setiap tes.
- `SimpleTestCase` dipakai untuk tes yang tidak menyentuh database.
- `self.client` berpura-pura menjadi browser.
- `self.client.force_login(user)` login tanpa password.

Jalankan dengan `python manage.py test apps`.

---

Lanjut ke [Bab 1: config](01-config.md).
