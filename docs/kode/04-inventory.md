# Bab 4: App inventory, Stok

Folder: [apps/inventory/](../../apps/inventory/)

App ini mencatat barang masuk dan keluar, lalu menghitung **harga pokok rata-rata** setiap produk di setiap gudang.

| File | Isi |
| --- | --- |
| `models.py` | `StockMovement` (riwayat) dan `StockBalance` (saldo saat ini) |
| `services.py` | `receive`, `issue`, `opening_stock`: semua perubahan stok lewat sini |
| `forms.py` | Form stok awal |
| `views.py` | Daftar saldo, daftar mutasi, form stok awal |
| `urls.py`, `admin.py` | Alamat dan panel admin |

App ini belum punya `tests.py` sendiri. Perilakunya diuji lewat tes penjualan di [Bab 6](06-sales.md).

---

## Dua tabel: riwayat dan saldo

Kenapa ada dua tabel?

- **StockMovement** adalah buku catatan: setiap barang masuk atau keluar ditulis satu baris dan tidak pernah diubah. Dari sini bisa dilacak "kenapa stoknya segini".
- **StockBalance** adalah ringkasan: stok sekarang dan harga rata-ratanya. Sebenarnya bisa dihitung ulang dari semua mutasi, tetapi itu lambat. Jadi saldo diperbarui setiap ada mutasi.

Dengan demikian halaman stok cepat (cukup baca saldo), dan riwayat tetap lengkap.

## models.py

```python
class StockMovement(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="movements")
    date = models.DateField("tanggal")
    qty_in = models.DecimalField(default=Decimal("0"), **QTY)
    qty_out = models.DecimalField(default=Decimal("0"), **QTY)
    unit_cost = models.DecimalField(default=Decimal("0"), **MONEY)
    source_type = models.CharField(max_length=40)
    source_id = models.PositiveBigIntegerField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
```

| Kolom | Arti |
| --- | --- |
| `on_delete=models.PROTECT` | Produk atau gudang yang punya riwayat mutasi **tidak bisa dihapus**. Riwayat stok tidak boleh hilang |
| `qty_in`, `qty_out` | Salah satu terisi, yang lain 0 |
| `unit_cost` | Harga per unit. Untuk barang masuk: harga belinya. Untuk barang keluar: harga rata-rata saat keluar |
| `source_type`, `source_id` | Asal mutasi: `"SalesInvoice"` + ID faktur, atau `"OpeningStock"`. Template mutasi memakainya untuk membuat tautan ke faktur |
| `ordering = ["-date", "-id"]` | Tanggal terbaru dulu. Kalau tanggalnya sama, yang terakhir dibuat dulu |

```python
class StockBalance(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="balances")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="balances")
    qty_on_hand = models.DecimalField(default=Decimal("0"), **QTY)
    avg_cost = models.DecimalField(default=Decimal("0"), **MONEY)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "warehouse"], name="unique_balance")]

    @property
    def value(self) -> Decimal:
        return self.qty_on_hand * self.avg_cost
```

- Aturan unik `["product", "warehouse"]` artinya satu produk di satu gudang hanya punya **satu** baris saldo.
- `related_name="balances"` membuat `product.balances` bisa dipakai. Dashboard memakainya untuk menjumlah stok produk di semua gudang.
- `value` adalah nilai persediaan = qty × harga rata-rata. Karena memakai `@property`, di template cukup ditulis `{{ b.value }}`.

---

## services.py: semua perubahan stok

Aturannya: **view tidak pernah mengubah `StockBalance` langsung**. Semua lewat fungsi di file ini, supaya saldo dan mutasi selalu sejalan.

### InsufficientStock

```python
class InsufficientStock(ValueError):
    def __init__(self, product, available, requested):
        self.product, self.available, self.requested = product, available, requested
        super().__init__(f"Stok {product.name} tinggal {available:g}, diminta {requested:g}")
```

- Error khusus "stok kurang", turunan dari `ValueError`.
- `self.product, self.available, self.requested = product, available, requested` adalah **penugasan berganda**: tiga variabel diisi sekaligus.
- Data stoknya disimpan di objek error, supaya pemanggil bisa membacanya kalau perlu.
- `super().__init__(teks)` menetapkan pesan error. `str(e)` akan mengembalikan teks ini.
- `{available:g}` membuang nol berlebih: `5.000` ditampilkan `5`.

### CENT

```python
CENT = Decimal("0.01")
```

Satuan pembulatan ke sen (2 desimal), dipakai di `.quantize(CENT, ROUND_HALF_UP)`:
- `Decimal("45000.005").quantize(CENT, ROUND_HALF_UP)` = `45000.01`
- `ROUND_HALF_UP` adalah pembulatan biasa yang diajarkan di sekolah: 5 ke atas.

### _locked_balance: ambil saldo dan kunci

```python
def _locked_balance(company, product, warehouse) -> StockBalance:
    balance, _ = StockBalance.objects.get_or_create(company=company, product=product, warehouse=warehouse)
    return StockBalance.objects.select_for_update().get(pk=balance.pk)
```

1. `get_or_create` mengambil saldo. Kalau produk ini belum pernah ada di gudang ini, saldo baru dibuat (qty 0).
2. `balance, _ = ...`: hasil kedua (`created`) tidak dipakai, jadi ditampung di `_`.
3. `select_for_update().get(...)` membaca ulang baris itu sambil **menguncinya** sampai transaksi selesai.

**Kenapa perlu dikunci?** Misalnya dua kasir memposting faktur bersamaan, sementara stok tinggal 5:

```
Tanpa kunci:
  Kasir A baca stok = 5          Kasir B baca stok = 5
  A: 5 - 3 = 2, simpan           B: 5 - 4 = 1, simpan
  Hasil: stok tercatat 1, padahal terjual 7 dari 5.

Dengan kunci:
  Kasir A baca + kunci = 5       Kasir B menunggu...
  A: 5 - 3 = 2, simpan, lepas    B baca = 2. Diminta 4 > 2: InsufficientStock
```

Di SQLite kunci per baris ini tidak berlaku, tetapi SQLite memang hanya mengizinkan satu penulisan dalam satu waktu. Di PostgreSQL kuncinya bekerja per baris.

### receive: barang masuk

```python
@transaction.atomic
def receive(company, user, *, product, warehouse, qty, unit_cost, date, source_type, source_id=None, note=""):
    qty, unit_cost = Decimal(qty), Decimal(unit_cost)
    if qty <= 0:
        raise ValueError("Jumlah harus lebih dari 0")
    bal = _locked_balance(company, product, warehouse)
    total_value = bal.qty_on_hand * bal.avg_cost + qty * unit_cost
    bal.qty_on_hand += qty
    bal.avg_cost = (total_value / bal.qty_on_hand).quantize(CENT, ROUND_HALF_UP)
    bal.save()
    StockMovement.objects.create(company=company, created_by=user, product=product, warehouse=warehouse, date=date,
                                 qty_in=qty, unit_cost=unit_cost, source_type=source_type, source_id=source_id,
                                 note=note)
    return bal
```

| Baris | Arti |
| --- | --- |
| `@transaction.atomic` | Saldo dan mutasi diperbarui bersama. Kalau satu gagal, keduanya batal |
| `Decimal(qty)` | Pastikan angkanya Decimal, walaupun yang diberikan int atau teks |
| `if qty <= 0: raise` | Barang masuk harus positif |
| `total_value = ...` | Nilai lama (stok × rata-rata) + nilai masuk (qty × harga) |
| `bal.qty_on_hand += qty` | Singkatan dari `bal.qty_on_hand = bal.qty_on_hand + qty` |
| `bal.avg_cost = total_value / qty baru` | **Rata-rata tertimbang**, dibulatkan ke sen |
| `StockMovement.objects.create(...)` | Catat riwayat |

Contoh hitungan:

| | Qty | Harga | Nilai |
| --- | --- | --- | --- |
| Saldo lama | 10 | 40.000 | 400.000 |
| Masuk | 10 | 50.000 | 500.000 |
| **Saldo baru** | **20** | **45.000** | **900.000** |

### issue: barang keluar

```python
@transaction.atomic
def issue(company, user, *, product, warehouse, qty, date, source_type, source_id=None) -> Decimal:
    """Kurangi stok. Mengembalikan harga pokok per unit yang dipakai."""
    qty = Decimal(qty)
    bal = _locked_balance(company, product, warehouse)
    if qty > bal.qty_on_hand:
        raise InsufficientStock(product, bal.qty_on_hand, qty)
    bal.qty_on_hand -= qty
    bal.save()
    StockMovement.objects.create(..., qty_out=qty, unit_cost=bal.avg_cost, ...)
    return bal.avg_cost
```

- Stok tidak boleh minus. Kalau qty melebihi stok, muncul `InsufficientStock` dan tidak ada yang berubah.
- Barang keluar **tidak mengubah harga rata-rata**. Hanya qty yang berkurang.
- Fungsi ini mengembalikan `avg_cost`. Faktur penjualan menyimpannya sebagai HPP per unit (`cost_at_sale`).

### opening_stock: stok awal

```python
@transaction.atomic
def opening_stock(company, user, *, product, warehouse, qty, unit_cost, date):
    """Stok awal saat mulai memakai aplikasi: Persediaan (D) vs Modal/saldo awal (K)."""
    bal = receive(company, user, product=product, warehouse=warehouse, qty=qty, unit_cost=unit_cost, date=date,
                  source_type="OpeningStock", note="Stok awal")
    value = (Decimal(qty) * Decimal(unit_cost)).quantize(CENT, ROUND_HALF_UP)
    post_journal(company, user, date=date, description=f"Stok awal {product.name}",
                 lines=[(acc.INVENTORY, value, 0), (acc.OPENING_EQUITY, 0, value)])
    return bal
```

Stok awal adalah barang yang sudah ada di gudang saat mulai memakai aplikasi. Dua hal terjadi:
1. Stok bertambah (`receive`).
2. Jurnal dibuat. Barang itu adalah aset (Persediaan bertambah di **debit**), dan sumbernya adalah modal pemilik (Modal saldo awal bertambah di **kredit**).

Kedua langkah ada di satu transaksi. `receive` juga punya `@transaction.atomic`. Kalau transaksi bersarang, Django menggabungkannya, jadi kalau `post_journal` gagal, `receive` ikut batal.

Format `lines` dijelaskan di [Bab 5](05-accounting.md).

---

## forms.py

```python
class OpeningStockForm(forms.Form):
    product = forms.ModelChoiceField(Product.objects.none(), label="Produk")
    warehouse = forms.ModelChoiceField(Warehouse.objects.none(), label="Gudang")
    qty = forms.DecimalField(label="Qty", min_value=0.001, max_digits=14, decimal_places=3)
    unit_cost = forms.DecimalField(label="Harga pokok per unit", min_value=0, max_digits=16, decimal_places=2,
                                   required=False, help_text="Kosongkan untuk memakai harga pokok di data produk.")
    date = forms.DateField(label="Tanggal", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
```

| Field | Arti |
| --- | --- |
| `forms.Form` | Form biasa, bukan ModelForm, karena tidak langsung menyimpan satu model. Hasilnya diproses `services.opening_stock` |
| `ModelChoiceField(Product.objects.none())` | Dropdown pilihan produk. Mula-mula **kosong** (`none()`), lalu diisi di `__init__` sesuai perusahaan. Dengan begitu, lupa memfilter tidak akan pernah menampilkan produk perusahaan lain |
| `min_value=0.001` | Qty minimal 0,001 |
| `required=False` | Harga boleh kosong |
| `DateInput(attrs={"type": "date"})` | Membuat `<input type="date">`, sehingga browser menampilkan kalender |
| `format="%Y-%m-%d"` | Input tanggal HTML hanya menerima format 2026-12-18 |

```python
    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.for_company(company).filter(is_active=True)
        warehouses = Warehouse.objects.for_company(company)
        self.fields["warehouse"].queryset = warehouses
        self.initial.setdefault("date", timezone.localdate())
        if warehouses.count() == 1:
            self.initial.setdefault("warehouse", warehouses.first())
```

- Pilihan produk: hanya milik perusahaan aktif dan yang aktif.
- `self.initial` adalah nilai awal yang tampil di form. `setdefault` hanya mengisi kalau belum diisi.
- Kalau gudangnya hanya satu, gudang itu langsung terpilih, supaya pengguna tidak perlu memilih.

```python
    def clean(self):
        cleaned = super().clean()
        if cleaned.get("product") and cleaned.get("unit_cost") is None:
            cleaned["unit_cost"] = cleaned["product"].cost_price
        return cleaned
```

Kalau harga dikosongkan, isi dengan harga pokok standar produk. `is None` dipakai, bukan `not`, karena harga **0** adalah isian yang sah dan tidak boleh diganti.

---

## views.py

### stock_list: saldo stok

```python
@company_required
def stock_list(request):
    qs = (StockBalance.objects.for_company(request.company).select_related("product", "warehouse")
          .order_by("product__name", "warehouse__name"))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(product__name__icontains=q) | Q(product__sku__icontains=q))
    critical_only = request.GET.get("kritis") == "1"
    if critical_only:
        qs = qs.filter(qty_on_hand__lte=F("product__min_stock"))
    rows = list(qs[:500])
    return render(request, "inventory/list.html", {
        "rows": rows, "q": q, "critical_only": critical_only,
        "total_value": sum((r.value for r in rows), 0),
        "critical_count": sum(1 for r in rows if r.qty_on_hand <= r.product.min_stock),
        "can_edit": can_access(request.membership, "transactions"),
    })
```

| Baris | Arti |
| --- | --- |
| `select_related("product", "warehouse")` | Ambil data produk dan gudang sekaligus. Tanpa ini, setiap baris tabel memicu 2 query tambahan |
| `order_by("product__name", "warehouse__name")` | Urut nama produk, lalu nama gudang |
| `Q(...) \| Q(...)` | Cari di nama **atau** SKU |
| `request.GET.get("kritis") == "1"` | Centang "Hanya stok kritis" mengirim `?kritis=1` |
| `F("product__min_stock")` | Bandingkan dengan stok minimum produk di baris yang sama |
| `qs[:500]` | Maksimal 500 baris (menjadi `LIMIT 500` di SQL) |
| `list(...)` | Jalankan query sekarang, karena `rows` dipakai tiga kali (tabel, total, hitung kritis). Tanpa `list`, database ditanya tiga kali |
| `sum((r.value for r in rows), 0)` | Total nilai persediaan. Angka `0` adalah nilai awal penjumlahan |
| `sum(1 for r in rows if ...)` | Hitung baris yang kritis |

### movement_list: mutasi

```python
@company_required
def movement_list(request):
    moves = (StockMovement.objects.for_company(request.company).select_related("product", "warehouse")[:200])
    return render(request, "inventory/movements.html", {"moves": moves})
```

200 mutasi terakhir. Urutannya dari `Meta.ordering`, jadi yang terbaru tampil paling atas.

### opening_stock: form stok awal

```python
@role_required("transactions")
def opening_stock(request):
    form = OpeningStockForm(request.POST or None, company=request.company)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        services.opening_stock(request.company, request.user, product=d["product"], warehouse=d["warehouse"],
                               qty=d["qty"], unit_cost=d["unit_cost"], date=d["date"])
        messages.success(request, f"Stok awal {d['product'].name} dicatat: {d['qty']:g} {d['product'].unit}.")
        if "lagi" in request.POST:
            return redirect("inventory:opening")
        return redirect("inventory:list")
    return render(request, "inventory/opening.html", {"form": form})
```

- Hanya Owner dan Admin.
- View hanya menyambungkan form ke service. Logika stok dan jurnal ada di `services.py`.
- `d['product']` memakai kutip tunggal di dalam f-string berkutip ganda.
- Form punya dua tombol. Tombol "Simpan dan tambah lagi" punya `name="lagi"`, jadi saat tombol itu yang ditekan, `"lagi"` ada di `request.POST`, dan pengguna dikembalikan ke form kosong.

---

## urls.py

```python
urlpatterns = [
    path("", views.stock_list, name="list"),                 # /stok/
    path("mutasi/", views.movement_list, name="movements"),  # /stok/mutasi/
    path("stok-awal/", views.opening_stock, name="opening"), # /stok/stok-awal/
]
```

## admin.py

Mendaftarkan `StockBalance` dan `StockMovement` dengan kolom pilihan (`list_display`) dan filter jenis sumber (`list_filter`).

---

Lanjut ke [Bab 5: accounting](05-accounting.md).
