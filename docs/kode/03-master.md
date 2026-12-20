# Bab 3: App master, Data Induk

Folder: [apps/master/](../../apps/master/)

Master data adalah data yang jarang berubah dan dipakai berulang oleh transaksi: produk, kategori, pelanggan, supplier, dan gudang.

Yang menarik dari app ini: **lima jenis data dilayani oleh dua view saja**. Perbedaannya ditulis sebagai data (`ENTITIES`), bukan sebagai kode yang diulang lima kali.

| File | Isi |
| --- | --- |
| `models.py` | 5 tabel + ukuran kolom uang dan qty |
| `forms.py` | `TenantModelForm` dan 5 turunannya |
| `views.py` | Kartu `Entity`, daftar `ENTITIES`, view daftar dan form |
| `urls.py` | 3 alamat |
| `admin.py` | Mendaftarkan 5 model ke panel admin |
| `tests.py` | Tes |

---

## models.py

### Ukuran kolom yang dipakai bersama

```python
MONEY = {"max_digits": 18, "decimal_places": 2}
QTY = {"max_digits": 14, "decimal_places": 3}
```

Dua dict ini dipakai di banyak model dengan `**MONEY`:

```python
cost_price = models.DecimalField("harga pokok", default=Decimal("0"), **MONEY)
# sama dengan
cost_price = models.DecimalField("harga pokok", default=Decimal("0"), max_digits=18, decimal_places=2)
```

- **Uang**: 18 digit total, 2 di belakang koma. Maksimal 9.999.999.999.999.999,99 rupiah.
- **Qty**: 3 desimal, supaya bisa 1,250 kg atau 0,5 meter.

Kalau ukurannya perlu diubah, cukup ubah di satu tempat ini (lalu buat migration).

### Category

```python
class Category(TenantModel):
    name = models.CharField("nama", max_length=100)

    class Meta:
        ...
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="unique_category_name")]
```

Mewarisi `TenantModel`, jadi otomatis punya `company`, `created_at`, `updated_at`, `created_by` (lihat [Bab 2](02-core.md)).

Aturan unik `["company", "name"]` artinya nama kategori tidak boleh kembar **di perusahaan yang sama**. Perusahaan A dan B masing-masing boleh punya kategori "Kaos".

### Product

```python
class Product(TenantModel):
    sku = models.CharField("SKU", max_length=50)
    name = models.CharField("nama produk", max_length=200)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="kategori")
    unit = models.CharField("satuan", max_length=20, default="pcs")
    cost_price = models.DecimalField("harga pokok", default=Decimal("0"), **MONEY)
    sell_price = models.DecimalField("harga jual", default=Decimal("0"), **MONEY)
    min_stock = models.DecimalField("stok minimum", default=Decimal("0"), **QTY)
    is_active = models.BooleanField("aktif", default=True)
    ...
    def __str__(self) -> str:
        return f"{self.name} ({self.sku})"
```

| Kolom | Arti |
| --- | --- |
| `sku` | Kode unik produk (Stock Keeping Unit). Unik per perusahaan |
| `category` | Boleh kosong (`null=True, blank=True`). Kalau kategorinya dihapus, produk tetap ada dan kategorinya dikosongkan (`SET_NULL`) |
| `cost_price` | Harga pokok **standar**, dipakai sebagai harga bawaan saat mencatat stok awal. HPP sebenarnya dihitung dari stok (rata-rata), lihat [Bab 4](04-inventory.md) |
| `sell_price` | Harga jual bawaan di faktur |
| `min_stock` | Batas stok kritis untuk dashboard |
| `is_active` | Produk nonaktif tidak muncul di pilihan faktur dan stok awal |

`__str__` mengembalikan `"Kaos Polos (KAOS-L)"`. Teks inilah yang tampil di dropdown pilihan produk.

### Customer, Supplier, Warehouse

```python
class Customer(TenantModel):
    code = models.CharField("kode", max_length=30)
    name = models.CharField("nama pelanggan", max_length=200)
    phone = models.CharField("telepon", max_length=30, blank=True)
    email = models.EmailField("email", blank=True)
    city = models.CharField("kota", max_length=100, blank=True)
    credit_limit = models.DecimalField("limit kredit", default=Decimal("0"), **MONEY)
```

Pola yang sama: `code` unik per perusahaan, plus kolom informasi.

- `credit_limit` disimpan, tetapi belum dipakai untuk menolak faktur.
- `Supplier` punya `payment_terms_days` (termin bayar). Supplier belum dipakai transaksi karena modul pembelian belum ada.
- `Warehouse` adalah gudang. Stok selalu dicatat per produk **per gudang**.

Telepon disimpan sebagai `CharField`, bukan angka, karena nomor telepon diawali 0 dan bisa berisi `+` atau spasi.

---

## forms.py

### TenantModelForm: induk semua form master

```python
class TenantModelForm(forms.ModelForm):
    unique_field: str | None = None

    def __init__(self, *args, company, **kwargs):
        self.company = company
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            qs = getattr(field, "queryset", None)
            if qs is not None and hasattr(qs.model, "company"):
                field.queryset = qs.filter(company=company)
```

| Bagian | Arti |
| --- | --- |
| `unique_field: str \| None = None` | Atribut kelas. Isinya teks atau `None`. Turunannya mengisi misalnya `"sku"` |
| `*args, company, **kwargs` | `company` ditulis setelah `*args`, jadi **wajib** diberikan dengan nama: `ProductForm(data, company=...)`. Lupa memberi perusahaan langsung error |
| `super().__init__(...)` | Jalankan pembentukan form bawaan Django dulu |
| `for field in self.fields.values():` | Periksa setiap field di form |
| `getattr(field, "queryset", None)` | Field pilihan (dropdown) punya atribut `queryset`, yaitu sumber pilihannya. Field biasa tidak punya, jadi hasilnya `None` |
| `hasattr(qs.model, "company")` | Model sumbernya punya kolom `company`? |
| `field.queryset = qs.filter(company=company)` | Batasi pilihan ke perusahaan aktif |

Contoh: `ProductForm` punya field `category`. Tanpa kode ini, dropdown kategori menampilkan kategori **semua perusahaan**. Dengan kode ini, hanya kategori milik perusahaan aktif yang muncul.

Lebih penting lagi, Django juga memakai `queryset` untuk **memvalidasi** kiriman form. Kalau seseorang mengirim ID kategori milik perusahaan lain lewat POST palsu, form menolaknya sebagai "pilihan tidak valid".

```python
    def clean(self):
        cleaned = super().clean()
        if self.unique_field and cleaned.get(self.unique_field):
            others = self._meta.model.objects.for_company(self.company).filter(
                **{self.unique_field: cleaned[self.unique_field]}
            )
            if self.instance.pk:
                others = others.exclude(pk=self.instance.pk)
            if others.exists():
                self.add_error(self.unique_field, "Sudah dipakai di perusahaan ini.")
        return cleaned
```

Pengecekan kode unik sebelum disimpan, supaya pengguna mendapat pesan yang ramah, bukan error database.

1. `super().clean()` menjalankan pengecekan bawaan dulu.
2. `if self.unique_field and cleaned.get(...)`: hanya kalau form ini punya field unik dan isinya tidak kosong.
3. `self._meta.model` adalah model milik form ini (misalnya `Product`).
4. `.filter(**{self.unique_field: ...})`: kalau `unique_field = "sku"`, ini sama dengan `.filter(sku=...)`. Nama kolom dibuat dinamis dengan dict + `**`.
5. `if self.instance.pk:`: saat **mengubah** data, data itu sendiri dikecualikan, supaya menyimpan tanpa mengganti SKU tidak dianggap kembar.
6. `others.exists()`: ada data lain dengan kode sama? Kalau ada, tempelkan pesan error ke field itu.

### Turunan

```python
class ProductForm(TenantModelForm):
    unique_field = "sku"

    class Meta:
        model = Product
        fields = ("sku", "name", "category", "unit", "cost_price", "sell_price", "min_stock", "is_active")
```

Setiap form master hanya mengisi tiga hal: field unik, model, dan daftar kolom. Semua logika ada di induknya. `WarehouseForm` menambah `widgets` supaya alamat memakai textarea 2 baris.

---

## views.py

### Entity: kartu identitas jenis data

```python
@dataclass(frozen=True)
class Entity:
    slug: str
    title: str
    model: type
    form: type
    columns: tuple[tuple[str, str], ...]  # (atribut, judul kolom)
    search: tuple[str, ...]
    import_target: str | None = None
```

| Atribut | Arti | Contoh produk |
| --- | --- | --- |
| `slug` | Bagian URL | `"produk"`, jadi alamatnya `/master/produk/` |
| `title` | Judul halaman | `"Produk"` |
| `model` | Kelas model | `models.Product` |
| `form` | Kelas form | `forms.ProductForm` |
| `columns` | Kolom tabel: pasangan (nama atribut, judul) | `(("sku", "SKU"), ("name", "Nama"), ...)` |
| `search` | Kolom yang dicari | `("sku", "name")` |
| `import_target` | Jenis impor Excel yang cocok, kalau ada | `"products"` |

`type` artinya isinya adalah **kelas**, bukan objek. `tuple[str, ...]` artinya tuple berisi teks, berapa pun jumlahnya.

### ENTITIES: daftar semua jenis

```python
ENTITIES = {
    e.slug: e
    for e in [
        Entity("produk", "Produk", models.Product, forms.ProductForm, (...), ("sku", "name"), import_target="products"),
        Entity("kategori", "Kategori", models.Category, forms.CategoryForm, (("name", "Nama"),), ("name",)),
        ...
    ]
}
```

Dict comprehension: dari list kartu, dibuat dict `{"produk": Entity(...), "kategori": Entity(...), ...}`, supaya kartu bisa dicari dengan slug.

`(("name", "Nama"),)`: koma di akhir membuat tuple berisi **satu** elemen. Tanpa koma, `(("name", "Nama"))` hanya tuple biasa `("name", "Nama")`.

Menambah jenis master data baru (misalnya "Satuan") cukup dengan tiga langkah: buat model, buat form, dan tambah satu `Entity(...)`. View dan template tidak perlu diubah.

### Fungsi pembantu

```python
def _entity(slug: str) -> Entity:
    try:
        return ENTITIES[slug]
    except KeyError:
        raise Http404


def _can_edit(request) -> bool:
    return can_access(request.membership, "transactions")
```

- Slug yang tidak dikenal (misalnya `/master/xyz/`) membuat `ENTITIES[slug]` error `KeyError`, yang diubah menjadi halaman 404.
- Hanya peran di area `transactions` (Owner, Admin) yang boleh menambah atau mengubah. Peran lain hanya bisa melihat.

### entity_list: daftar + cari + halaman

```python
@company_required
def entity_list(request, slug):
    entity = _entity(slug)
    qs = entity.model.objects.for_company(request.company)
    q = request.GET.get("q", "").strip()
    if q:
        cond = Q()
        for f in entity.search:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    rows = [[getattr(obj, attr) for attr, _ in entity.columns] for obj in page]
    ctx = {"entity": entity, "page": page, "rows": zip(page, rows), "q": q, "can_edit": _can_edit(request),
           "entities": ENTITIES.values()}
    template = "master/_table.html" if request.htmx else "master/list.html"
    return render(request, template, ctx)
```

| Baris | Arti |
| --- | --- |
| `entity.model.objects.for_company(...)` | Ambil data jenis ini, milik perusahaan aktif saja |
| `.strip()` | Buang spasi di awal dan akhir kata kunci |
| `cond = Q()` | Syarat kosong |
| `cond \|= Q(**{f"{f}__icontains": q})` | Untuk setiap kolom cari, tambahkan syarat "**atau** kolom ini mengandung q". Untuk produk hasilnya `Q(sku__icontains=q) \| Q(name__icontains=q)` |
| `Paginator(qs, 25)` | Bagi hasil menjadi halaman berisi 25 baris |
| `.get_page(request.GET.get("page"))` | Ambil halaman `?page=2`. Nomor yang salah atau kosong otomatis jadi halaman terdekat, tidak error |
| `rows = [[getattr(obj, attr) for attr, _ in entity.columns] for obj in page]` | List di dalam list. Untuk setiap objek, ambil nilai setiap kolom. `_` artinya "nilai ini tidak dipakai" (judul kolomnya) |
| `zip(page, rows)` | Pasangkan objek dengan nilai-nilai kolomnya: `[(obj1, [v1, v2]), (obj2, [...])]`. Objek dibutuhkan untuk tautan "Ubah", nilainya untuk isi sel |
| `request.htmx` | Saat mengetik di kotak cari, HTMX meminta ulang halaman ini. Yang dikirim hanya potongan tabel (`_table.html`) |

### entity_form: tambah dan ubah

```python
@company_required
def entity_form(request, slug, pk=None):
    entity = _entity(slug)
    if not _can_edit(request):
        raise PermissionDenied("Peran Anda hanya bisa melihat master data.")
    instance = get_object_or_404(entity.model.objects.for_company(request.company), pk=pk) if pk else None
    form = entity.form(request.POST or None, instance=instance, company=request.company)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.company = request.company
        if not obj.pk:
            obj.created_by = request.user
        obj.save()
        messages.success(request, f"{entity.title} \"{obj}\" disimpan.")
        return redirect("master:list", slug=slug)
    return render(request, "master/form.html", {"entity": entity, "form": form, "object": instance})
```

| Baris | Arti |
| --- | --- |
| `pk=None` | Satu view untuk dua alamat. `/master/produk/baru/` tanpa pk (tambah), `/master/produk/5/` dengan pk (ubah) |
| `get_object_or_404(...for_company(...), pk=pk)` | Ambil data yang mau diubah, **hanya dari perusahaan aktif**. ID milik perusahaan lain menghasilkan 404 |
| `... if pk else None` | Tambah data baru: tidak ada instance |
| `instance=instance` | Form diisi data lama. Saat disimpan, data lama diperbarui, bukan dibuat baru |
| `form.save(commit=False)` | Buat objeknya tetapi **belum** simpan ke database, supaya bisa ditambah `company` dulu |
| `obj.company = request.company` | Pemilik selalu perusahaan aktif, tidak pernah dari isian form |
| `if not obj.pk: obj.created_by = ...` | Pembuat hanya diisi saat data baru |
| `\"{obj}\"` | `\"` adalah tanda kutip di dalam teks berkutip |

---

## urls.py

```python
urlpatterns = [
    path("<slug:slug>/", views.entity_list, name="list"),
    path("<slug:slug>/baru/", views.entity_form, name="create"),
    path("<slug:slug>/<int:pk>/", views.entity_form, name="edit"),
]
```

`<slug:slug>` menangkap teks berisi huruf, angka, dan tanda `-` atau `_`. Di template: `{% url 'master:edit' 'produk' 5 %}` menghasilkan `/master/produk/5/`.

---

## admin.py

```python
for model in (Category, Product, Customer, Supplier, Warehouse):
    admin.site.register(model)
```

Mendaftarkan kelima model ke panel admin dengan tampilan bawaan, memakai loop supaya tidak menulis lima baris yang sama.

---

## tests.py

| Tes | Yang diuji |
| --- | --- |
| `test_create_product_belongs_to_active_company` | Produk baru tercatat milik perusahaan aktif dan pembuatnya |
| `test_duplicate_sku_rejected_within_company_only` | SKU kembar di perusahaan yang sama ditolak. SKU yang sama di perusahaan lain tidak mengganggu |
| `test_list_hides_other_companies_and_searches` | Pencarian "topi" tidak menampilkan produk perusahaan lain |
| `test_htmx_search_returns_table_only` | Permintaan HTMX tidak mengembalikan halaman lengkap (tidak ada `<html`) |
| `test_cannot_edit_other_companys_record` | Membuka form ubah milik perusahaan lain menghasilkan 404 |
| `test_manager_can_view_but_not_edit` | Manajer bisa melihat (200), tidak bisa menambah (403) |
| `test_unknown_entity_is_404` | Slug yang tidak dikenal menghasilkan 404 |

`product_data(self, **kw)` adalah pembantu tes yang mengembalikan data form lengkap. `**kw` di akhir dict menimpa nilai tertentu: `self.product_data(name="Dobel")` sama dengan data biasa tetapi namanya diganti.

---

Lanjut ke [Bab 4: inventory](04-inventory.md).
