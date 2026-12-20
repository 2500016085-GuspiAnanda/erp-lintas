# Bab 2: App core, Perusahaan, Pengguna, Hak Akses

Folder: [apps/core/](../../apps/core/)

App ini adalah **fondasi**. Semua app lain bergantung padanya untuk tiga hal:
1. Siapa perusahaannya (tenant).
2. Apa peran pengguna di perusahaan itu.
3. Halaman mana yang boleh dibuka.

| File | Isi |
| --- | --- |
| `models.py` | Tabel perusahaan, keanggotaan, kelas induk `TenantModel`, log aktivitas |
| `middleware.py` | Menentukan perusahaan aktif di setiap request |
| `permissions.py` | Tabel hak akses dan dekorator penjaga view |
| `context_processors.py` | Data yang tersedia di semua template |
| `forms.py` | Form daftar akun dan form perusahaan |
| `views.py` | Daftar, buat perusahaan, beranda, ganti perusahaan |
| `urls.py` | Alamat halaman |
| `admin.py` | Tampilan di panel `/admin/` |
| `management/commands/seed_demo.py` | Perintah pembuat data contoh |
| `tests.py` | Tes |

---

## models.py

### Company: satu perusahaan

```python
class Company(models.Model):
    name = models.CharField("nama perusahaan", max_length=150)
    npwp = models.CharField("NPWP", max_length=30, blank=True)
    address = models.TextField("alamat", blank=True)
    currency = models.CharField("mata uang", max_length=3, default="IDR")
    fiscal_year_start = models.PositiveSmallIntegerField("awal tahun buku (bulan)", default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "perusahaan"
        verbose_name_plural = "perusahaan"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
```

| Bagian | Arti |
| --- | --- |
| `models.Model` | Kelas induk dasar dari Django. Company **tidak** mewarisi `TenantModel`, karena ia sendiri adalah tenant-nya |
| `blank=True` | NPWP dan alamat boleh kosong |
| `default="IDR"` | Mata uang bawaan Rupiah |
| `fiscal_year_start` | Bulan awal tahun buku (1 = Januari). Disimpan, tetapi belum dipakai di perhitungan |
| `verbose_name_plural` | Bahasa Indonesia tidak punya bentuk jamak, jadi sama |
| `__str__` | Teks yang tampil saat objek dicetak, misalnya di dropdown atau di admin |

### Role: daftar peran

```python
class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    MANAGER = "manager", "Manajer"
    FINANCE = "finance", "Finance"
    ADMIN = "admin", "Admin"
```

Nilai kiri disimpan di database (`"manager"`), nilai kanan tampil di layar (`"Manajer"`). Di kode, tulis `Role.MANAGER`, bukan teks `"manager"`, supaya salah ketik langsung ketahuan.

### Membership: pengguna di perusahaan

```python
class Membership(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField("peran", max_length=20, choices=Role.choices, default=Role.ADMIN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ...
        constraints = [models.UniqueConstraint(fields=["user", "company"], name="unique_user_company")]
```

| Bagian | Arti |
| --- | --- |
| `settings.AUTH_USER_MODEL` | Model user bawaan Django. Ditulis lewat settings supaya bisa diganti tanpa mengubah kode ini |
| `on_delete=models.CASCADE` | Kalau user atau perusahaan dihapus, keanggotaannya ikut terhapus |
| `choices=Role.choices` | Hanya boleh owner, manager, finance, atau admin |
| `UniqueConstraint(fields=["user", "company"])` | Satu user hanya boleh punya satu peran di satu perusahaan. Ditegakkan oleh database |

Satu user boleh ikut beberapa perusahaan, misalnya Owner di "Toko A" dan Finance di "Toko B". Masing-masing perusahaan punya satu baris Membership.

### TenantQuerySet dan TenantModel: kunci pemisahan data

```python
class TenantQuerySet(models.QuerySet):
    def for_company(self, company):
        return self.filter(company=company)


class TenantModel(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
```

Ini bagian **terpenting** di seluruh proyek.

| Bagian | Arti |
| --- | --- |
| `TenantQuerySet(models.QuerySet)` | Menambah method baru ke QuerySet |
| `for_company(company)` | Singkatan untuk `.filter(company=company)`. Nama yang jelas membuat lupa memfilter mudah ketahuan saat membaca kode |
| `abstract = True` | `TenantModel` tidak punya tabel sendiri. Kolom-kolomnya disalin ke setiap model yang mewarisinya |
| `company` | Setiap baris data bisnis punya pemilik |
| `related_name="+"` | Tidak membuat `company.product_set`. Data selalu diambil dari sisi model, lewat `for_company` |
| `created_by` + `SET_NULL` | Pembuat data. Kalau user dihapus, data tetap ada dan kolom ini dikosongkan |
| `objects = TenantQuerySet.as_manager()` | Membuat `Product.objects.for_company(...)` bisa dipakai |

Contoh: `class Product(TenantModel)` otomatis punya kolom `company`, `created_at`, `updated_at`, `created_by`, dan method `Product.objects.for_company(...)`.

### AuditLog

```python
class AuditLog(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="audit_logs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=30)
    object_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40)
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
```

Tabel untuk mencatat "siapa mengubah apa". Strukturnya sudah ada, tetapi **belum ada kode yang mengisinya**. Lihat catatan 6 di [CEK-KEAMANAN.md](../CEK-KEAMANAN.md).

---

## middleware.py: perusahaan aktif

```python
SESSION_KEY = "active_company_id"


class CurrentCompanyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        request.membership = None
        if request.user.is_authenticated:
            memberships = Membership.objects.select_related("company").filter(user=request.user)
            active_id = request.session.get(SESSION_KEY)
            membership = memberships.filter(company_id=active_id).first() if active_id else None
            if membership is None:
                membership = memberships.order_by("created_at").first()
                if membership:
                    request.session[SESSION_KEY] = membership.company_id
            if membership:
                request.membership = membership
                request.company = membership.company
        return self.get_response(request)
```

Middleware Django berbentuk kelas dengan dua method:
- `__init__(get_response)`: dijalankan **sekali** saat server start. `get_response` adalah "langkah berikutnya" (middleware selanjutnya atau view).
- `__call__(request)`: dijalankan di **setiap request**.

Alur `__call__`:

1. Isi `request.company` dan `request.membership` dengan `None`, supaya view selalu bisa membaca atribut ini walaupun pengguna belum login.
2. `if request.user.is_authenticated:` artinya hanya untuk pengguna yang sudah login.
3. `memberships = ...filter(user=request.user)` adalah semua keanggotaan pengguna ini. `select_related("company")` mengambil data perusahaannya sekaligus.
4. `active_id = request.session.get(SESSION_KEY)` adalah ID perusahaan yang terakhir dipilih, disimpan di session.
5. `memberships.filter(company_id=active_id).first() if active_id else None` adalah **ekspresi kondisional**: kalau `active_id` ada, cari keanggotaan dengan perusahaan itu. Kalau tidak ada, `None`.
6. Kalau tidak ketemu (belum pernah memilih, atau ID di session palsu), ambil keanggotaan paling lama (`order_by("created_at").first()`), lalu simpan ID-nya ke session.
7. Kalau ada keanggotaan, isi `request.membership` dan `request.company`.
8. `return self.get_response(request)` lanjut ke view.

**Kenapa aman:** ID perusahaan di session tidak langsung dipercaya. Ia selalu dicari di antara keanggotaan milik pengguna sendiri (`memberships.filter(...)`). Kalau session diubah menjadi ID perusahaan orang lain, hasil pencariannya `None`, lalu dipakai keanggotaan pengguna sendiri.

---

## permissions.py: siapa boleh apa

```python
AREA_ROLES = {
    "transactions": {Role.OWNER, Role.ADMIN},
    "imports": {Role.OWNER, Role.ADMIN, Role.FINANCE},
    "finance": {Role.OWNER, Role.FINANCE, Role.MANAGER},
    "analytics": {Role.OWNER, Role.FINANCE, Role.MANAGER},
    "dashboard": {Role.OWNER, Role.MANAGER, Role.FINANCE, Role.ADMIN},
    "settings": {Role.OWNER},
}
```

Dict dengan nilai berupa **set**. Untuk mengubah hak akses, cukup ubah di sini, tidak perlu mencari di semua view.

```python
def can_access(membership, area: str) -> bool:
    return membership is not None and membership.role in AREA_ROLES[area]
```

- `membership is not None` artinya pengguna punya perusahaan.
- `and` artinya kedua syarat harus benar. Kalau syarat pertama salah, syarat kedua tidak dicek, sehingga tidak error membaca `.role` dari `None`.
- `membership.role in AREA_ROLES[area]` artinya peran termasuk dalam set area itu.

```python
def company_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.company is None:
            return redirect("core:no_company")
        return view(request, *args, **kwargs)

    return wrapper
```

Ini cara membuat dekorator sendiri:

1. `company_required` menerima `view` (fungsi aslinya).
2. Di dalamnya dibuat fungsi baru `wrapper` yang:
   - mengecek perusahaan;
   - kalau tidak ada, redirect ke halaman "belum punya perusahaan";
   - kalau ada, memanggil `view` asli dengan semua parameternya (`*args, **kwargs`).
3. `@login_required` membungkus `wrapper`, jadi cek login dijalankan **lebih dulu**. Kalau belum login, diarahkan ke halaman login.
4. `@wraps(view)` menyalin nama dan docstring fungsi asli ke `wrapper`, supaya mudah dikenali saat debugging.
5. `return wrapper` mengembalikan fungsi baru yang menggantikan view asli.

```python
def role_required(area: str):
    def decorator(view):
        @wraps(view)
        @company_required
        def wrapper(request, *args, **kwargs):
            if not can_access(request.membership, area):
                raise PermissionDenied("Peran Anda tidak punya akses ke halaman ini.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
```

Dekorator **dengan parameter** butuh satu lapis fungsi lagi:

1. `role_required("finance")` dipanggil dulu dan mengembalikan `decorator`.
2. `decorator(view)` membungkus view.
3. `wrapper` menjalankan `company_required` (login + perusahaan), lalu cek peran. Kalau tidak boleh, muncul `PermissionDenied`, yang ditampilkan Django sebagai halaman 403.

Urutan pengecekan saat membuka view berdekorator `@role_required("finance")`:

```
login_required  ->  ada perusahaan?  ->  peran cocok?  ->  view asli
   (ke login)       (ke no_company)       (403)
```

---

## context_processors.py

```python
def current_company(request):
    membership = getattr(request, "membership", None)
    return {
        "company": getattr(request, "company", None),
        "membership": membership,
        "nav_access": {area: can_access(membership, area) for area in AREA_ROLES},
    }
```

- Context processor adalah fungsi yang menerima `request` dan mengembalikan dict. Isi dict itu otomatis tersedia di **semua** template.
- `getattr(request, "membership", None)` artinya ambil atribut `membership`, atau `None` kalau tidak ada. Ini dibutuhkan karena halaman error tertentu bisa dirender tanpa melewati middleware.
- `nav_access` adalah dict comprehension. Hasilnya misalnya `{"transactions": True, "imports": True, "finance": False, ...}`.

Di template, menu disembunyikan dengan `{% if nav_access.finance %}`.

**Penting:** menyembunyikan menu hanya untuk kenyamanan. Keamanan yang sebenarnya ada di dekorator view. Kalau pengguna mengetik alamatnya langsung, ia tetap mendapat 403.

---

## forms.py

```python
class SignupForm(UserCreationForm):
    email = forms.EmailField(label="Email")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")
```

- `UserCreationForm` adalah form bawaan Django untuk membuat user. Form ini sudah punya field `password1` dan `password2` beserta pengecekan bahwa keduanya sama dan cukup kuat.
- `email = forms.EmailField(...)` menambah field email yang **wajib** (di model user bawaan, email boleh kosong).
- `class Meta(UserCreationForm.Meta)` mewarisi pengaturan Meta induknya, lalu mengganti daftar field.

```python
class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name", "npwp", "address")
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}
```

- `widgets` menentukan elemen HTML yang dipakai. Alamat memakai `<textarea>` setinggi 3 baris.
- `currency` dan `fiscal_year_start` tidak ada di form, jadi memakai nilai bawaannya.

---

## views.py

### signup: daftar akun

```python
def signup(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("core:create_company")
    return render(request, "registration/signup.html", {"form": form})
```

1. Sudah login? Langsung ke beranda.
2. Pola Post/Redirect/Get (lihat [Bab 0](00-dasar.md)).
3. `form.save()` membuat user, dengan password yang sudah di-hash. Password tidak pernah disimpan dalam bentuk asli.
4. `login(request, user)` langsung memasukkan user ke session, jadi tidak perlu login ulang.
5. Lanjut ke pembuatan perusahaan.

View ini **tanpa dekorator**, karena memang untuk orang yang belum login.

### create_company: buat perusahaan

```python
@login_required
def create_company(request):
    form = CompanyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            company = form.save()
            Membership.objects.create(user=request.user, company=company, role=Role.OWNER)
        request.session[SESSION_KEY] = company.id
        messages.success(request, f"Perusahaan {company.name} dibuat. Selamat datang!")
        return redirect("core:home")
    return render(request, "core/create_company.html", {"form": form})
```

- `with transaction.atomic():` adalah bentuk **blok** dari `@transaction.atomic`. Perusahaan dan keanggotaan dibuat bersama. Kalau pembuatan keanggotaan gagal, perusahaan juga batal dibuat, sehingga tidak ada perusahaan tanpa pemilik.
- Pembuatnya otomatis menjadi **Owner**.
- `request.session[SESSION_KEY] = company.id` langsung menjadikannya perusahaan aktif.
- `messages.success(...)` menyiapkan notifikasi hijau di halaman berikutnya.

### no_company

```python
@login_required
def no_company(request):
    if request.company is not None:
        return redirect("core:home")
    return render(request, "core/no_company.html")
```

Halaman untuk user yang belum punya perusahaan. Kalau ternyata sudah punya, dialihkan ke beranda.

### home, _dashboard, _getting_started: beranda

```python
@company_required
def home(request):
    if kpis.has_sales(request.company):
        return _dashboard(request)
    return _getting_started(request)
```

Beranda punya dua wajah:
- Sudah ada penjualan: tampilkan dashboard.
- Belum ada: tampilkan langkah awal.

```python
def _dashboard(request):
    company = request.company
    today = timezone.localdate()
    period = kpis.resolve_period(request.GET.get("periode", ""), today)
    data = kpis.dashboard(company, period, today)
    seg_run = (AnalysisRun.objects.for_company(company)
               .filter(kind=AnalysisRun.Kind.SEGMENTATION, status=AnalysisRun.Status.DONE).first())
    ctx = {"period": period, "periods": kpis.PERIODS, "chart": kpis.bar_chart(data["weekly"]),
           "seg_run": seg_run, **data}
    template = "analytics/_dashboard_body.html" if request.htmx else "analytics/dashboard.html"
    return render(request, template, ctx)
```

| Baris | Arti |
| --- | --- |
| `timezone.localdate()` | Tanggal hari ini menurut zona waktu WIB |
| `request.GET.get("periode", "")` | Ambil `?periode=bulan-lalu` dari URL. Kalau tidak ada, teks kosong |
| `kpis.resolve_period(...)` | Hitung tanggal awal dan akhir periode (dijelaskan di [Bab 8](08-analytics.md)) |
| `kpis.dashboard(...)` | Semua angka KPI dalam satu dict |
| `seg_run = ...first()` | Hasil segmentasi terakhir yang selesai, untuk kartu "Segmen pelanggan". Urutan terbaru dulu sudah diatur di `Meta.ordering` model |
| `**data` | Membongkar dict `data` ke dalam `ctx`. Semua kunci di `data` (revenue, margin, dan lainnya) menjadi variabel template |
| `if request.htmx` | Kalau permintaan datang dari HTMX (pengguna mengganti periode), kirim **potongan** isinya saja. Kalau tidak, kirim halaman lengkap |

Fungsi berawalan `_` tidak punya dekorator karena hanya dipanggil dari `home`, yang sudah dijaga `@company_required`.

```python
def _getting_started(request):
    company = request.company
    steps = [
        {"title": "Isi daftar produk", "done": Product.objects.for_company(company).exists(),
         "url": reverse("master:list", args=["produk"]), "hint": "..."},
        {"title": "Catat stok awal", "done": StockBalance.objects.for_company(company).exists(),
         "url": reverse("inventory:opening"), "hint": "..."},
        {"title": "Posting faktur penjualan pertama", "done": False, "url": reverse("sales:create"),
         "hint": "..."},
    ]
    done = sum(s["done"] for s in steps)
    return render(request, "core/home.html",
                  {"steps": steps, "steps_done": done, "steps_pct": round(done / len(steps) * 100)})
```

- `steps` adalah list berisi 3 dict. Setiap dict adalah satu langkah.
- `.exists()` mengecek apakah sudah ada produk atau saldo stok. Ini cara paling cepat menanyakan "ada atau tidak" ke database.
- `reverse("master:list", args=["produk"])` membuat alamat dari nama URL: `/master/produk/`. Ini versi Python dari `{% url %}` di template.
- Langkah ketiga selalu `False`, karena kalau sudah ada penjualan, fungsi ini tidak dipanggil (yang tampil dashboard).
- `sum(s["done"] for s in steps)`: di Python `True` dihitung 1 dan `False` dihitung 0, jadi hasilnya jumlah langkah yang selesai.
- `round(done / len(steps) * 100)` adalah persentase untuk progress bar.

### switch_company: ganti perusahaan aktif

```python
@require_POST
@login_required
def switch_company(request, company_id: int):
    if not Membership.objects.filter(user=request.user, company_id=company_id).exists():
        raise Http404
    request.session[SESSION_KEY] = company_id
    return redirect("core:home")
```

- `@require_POST`: mengubah data (session) harus lewat POST, supaya tidak bisa dipicu lewat tautan biasa. POST juga wajib membawa token CSRF.
- Pengguna yang bukan anggota mendapat **404**, bukan 403. Dengan begitu, pengguna tidak bisa menebak ID perusahaan mana saja yang ada.

---

## urls.py

```python
app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("daftar/", views.signup, name="signup"),
    path("perusahaan/baru/", views.create_company, name="create_company"),
    path("perusahaan/kosong/", views.no_company, name="no_company"),
    path("perusahaan/<int:company_id>/aktifkan/", views.switch_company, name="switch_company"),
]
```

`app_name = "core"` membuat nama URL diawali `core:`, misalnya `core:home`, supaya tidak bentrok dengan nama yang sama di app lain.

---

## admin.py

```python
class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "npwp", "currency", "created_at")
    search_fields = ("name", "npwp")
    inlines = [MembershipInline]
```

| Bagian | Arti |
| --- | --- |
| `@admin.register(Company)` | Tampilkan tabel Company di `/admin/` |
| `list_display` | Kolom yang tampil di daftar |
| `search_fields` | Kotak cari mencari di kolom ini |
| `inlines` | Di halaman perusahaan, tampilkan juga tabel anggotanya dan bisa diedit langsung |
| `extra = 0` | Tidak menampilkan baris kosong tambahan |

Panel admin hanya untuk superuser (`python manage.py createsuperuser`) dan **bisa melihat semua perusahaan**.

---

## management/commands/seed_demo.py: pembuat data contoh

File di `management/commands/` otomatis menjadi perintah `python manage.py <nama_file>`.

### Data mentah

```python
DEMO_NAME = "Toko Contoh"
PASSWORD = "demo12345"
USERS = [("owner", Role.OWNER), ("manajer", Role.MANAGER), ("finance", Role.FINANCE), ("admin", Role.ADMIN)]

CATALOG = {
    "Kaos": [("Kaos Polos Hitam", 40000, 65000), ...],   # (nama, harga pokok, harga jual)
    ...
}
SIZES = ["M", "L", "XL"]
PROFILES = [
    ("setia", 0.18, 3.0, (180, 0), (2, 6)),
    ("potensial", 0.35, 1.0, (150, 0), (1, 3)),
    ("berisiko", 0.27, 1.5, (180, 75), (1, 4)),
    ("baru", 0.20, 1.2, (30, 0), (1, 3)),
]
```

Satu baris `PROFILES` berisi: nama, porsi pelanggan, belanja per bulan, rentang aktif (dari sekian hari lalu sampai sekian hari lalu), dan rentang qty per baris.

Contoh: "berisiko" adalah 27% pelanggan. Mereka belanja 1,5 kali per bulan, aktif dari 180 hari lalu sampai 75 hari lalu, lalu **berhenti**. Pola inilah yang nanti ditemukan kembali oleh K-Means.

### Command.handle: alur utama

```python
class Command(BaseCommand):
    help = "Buat perusahaan contoh dengan data penjualan 6 bulan."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Hapus perusahaan contoh dulu.")
        parser.add_argument("--customers", type=int, default=150)

    def handle(self, *args, reset=False, customers=150, **opts):
        existing = Company.objects.filter(name=DEMO_NAME)
        if existing.exists():
            if not reset:
                self.stdout.write("Perusahaan contoh sudah ada. Pakai --reset untuk membuat ulang.")
                return
            self._delete(existing.get())
        rng = random.Random(42)
        today = timezone.localdate()
        with transaction.atomic():
            company, owner = self._company()
            wh = Warehouse.objects.create(company=company, code="UTM", name="Gudang Utama")
            products = self._products(company, rng)
            custs = self._customers(company, rng, customers)
            plans = self._plan_invoices(custs, products, rng, today)
            self._opening_stock(company, owner, wh, products, plans, rng, today)
            n = self._post(company, owner, wh, plans, rng, today)
        self.stdout.write(self.style.SUCCESS(...))
```

| Bagian | Arti |
| --- | --- |
| `BaseCommand` | Kelas induk untuk perintah manage.py |
| `add_arguments` | Mendaftarkan opsi. `--reset` adalah saklar (`store_true` = ada berarti True). `--customers 300` mengubah jumlah pelanggan |
| `handle` | Isi perintahnya |
| `random.Random(42)` | Pembuat angka acak dengan **benih** 42. Benih yang sama selalu menghasilkan urutan acak yang sama, jadi datanya selalu identik |
| `with transaction.atomic():` | Kalau ada yang gagal di tengah, tidak ada data setengah jadi |
| `self.stdout.write(...)` | Cetak ke terminal. `self.style.SUCCESS` membuatnya berwarna hijau |

### Fungsi pembantu

**`_delete(company)`** menghapus data dalam urutan tertentu. Tabel yang memakai `PROTECT` (misalnya mutasi stok menunjuk produk) harus dihapus lebih dulu, baru produknya.

**`_company()`**

```python
user, created = User.objects.get_or_create(username=username)
if created:
    user.set_password(PASSWORD)
    user.save()
Membership.objects.get_or_create(user=user, company=company, defaults={"role": role})
owner = owner or user
```

- `get_or_create` mengembalikan dua nilai: objeknya dan `created` (True kalau baru dibuat).
- Password hanya diset untuk user baru, supaya password user lama tidak tertimpa.
- `owner = owner or user` mengisi `owner` hanya sekali, dengan user pertama di daftar.

**`_products(company, rng)`**

```python
sizes = SIZES if cat_name in {"Kaos", "Celana", "Kemeja"} else [""]
for size in sizes:
    sku = "-".join(w[:3].upper() for w in name.split()) + (f"-{size}" if size else "")
```

- Pakaian dibuat per ukuran. Aksesoris tanpa ukuran (list berisi satu teks kosong).
- SKU dibuat dari 3 huruf awal setiap kata. Contoh: "Kaos Polos Hitam" ukuran L menjadi `KAO-POL-HIT-L`.

**`_customers(company, rng, count)`**

```python
profile = rng.choices(PROFILES, weights=[p[1] for p in PROFILES])[0]
c.profile = profile
```

- `rng.choices(..., weights=...)` memilih acak dengan bobot. Profil "potensial" (0,35) lebih sering terpilih daripada "setia" (0,18).
- `c.profile` adalah atribut sementara di objek Python. Tidak disimpan ke database, hanya dipakai `_plan_invoices`.

**`_plan_invoices(...)`** menyusun jadwal belanja setiap pelanggan:

```python
day = from_days - rng.randint(0, 10)
while day > to_days:
    day -= max(1, int(rng.expovariate(per_month / 30)))
    if day < to_days:
        break
    d = today - timedelta(days=day)
    boost = 2 if d.month == 12 else 1
    ...
```

- Mulai dari `from_days` hari lalu, lalu maju ke hari ini.
- `rng.expovariate(per_month / 30)` menghasilkan jarak acak antar kunjungan. Distribusi eksponensial adalah model umum untuk "kapan kejadian berikutnya". Rata-ratanya 30 ÷ per_month hari.
- `max(1, ...)` memastikan maju minimal 1 hari, supaya loop tidak macet.
- Desember: qty dikali 2 (musim liburan).
- `plans.sort(key=lambda x: x[0])` mengurutkan jadwal berdasarkan tanggal. `lambda x: x[0]` adalah fungsi kecil tanpa nama: "ambil elemen pertama", yaitu tanggal.

**`_opening_stock(...)`** menghitung total permintaan setiap produk dari semua jadwal (`defaultdict(int)` adalah dict yang nilai awalnya otomatis 0), lalu mencatat stok awal sebesar permintaan + sisa. Sekitar 20% produk diberi sisa di bawah stok minimum, supaya dashboard punya contoh stok kritis.

**`_post(...)`** membuat faktur, memposting dengan `sales.post_invoice`, lalu mencatat pembayaran:

```python
if (age > 45 and rng.random() < 0.9) or (age > 20 and rng.random() < 0.6):
```

- Faktur berumur lebih dari 45 hari: 90% peluang lunas.
- Faktur berumur lebih dari 20 hari: 60% peluang lunas.
- Sisanya menjadi contoh piutang.

`seed_demo` memakai service yang sama dengan aplikasi (`post_invoice`, `opening_stock`, `receive_payment`). Jadi stok, HPP, dan jurnalnya sama persis dengan data yang dibuat lewat layar.

---

## tests.py

| Kelas tes | Yang diuji |
| --- | --- |
| `OnboardingTests` | Daftar akun, buat perusahaan, menjadi Owner. Pengguna tanpa perusahaan dialihkan. Pengguna yang belum login dialihkan ke halaman login |
| `TenantIsolationTests` | Perusahaan aktif bawaan. Tidak bisa pindah ke perusahaan bukan miliknya. Session palsu diabaikan. Bisa pindah antar perusahaan sendiri |
| `ProductionSettingsTests` | Server tanpa `SECRET_KEY` menolak start |
| `RoleAccessTests` | Matriks peran × area sesuai `AREA_ROLES` |

Contoh tes session palsu:

```python
def test_forged_session_company_is_ignored(self):
    session = self.client.session
    session[SESSION_KEY] = self.b.id          # ubah session ke perusahaan B (bukan miliknya)
    session.save()
    resp = self.client.get(reverse("core:home"))
    self.assertEqual(resp.context["company"], self.a)   # tetap perusahaan A
```

`resp.context` berisi data yang dikirim view ke template, jadi tes bisa memeriksa isinya.

---

Lanjut ke [Bab 3: master](03-master.md).
