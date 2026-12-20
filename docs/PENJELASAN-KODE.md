# Penjelasan Kode ERP GACOR

Dokumen ini menjelaskan isi setiap folder dan file, lalu fungsi-fungsi pentingnya satu per satu. Bacalah berurutan: bagian awal menjelaskan pola yang dipakai di semua app.

## 1. Gambaran besar

ERP GACOR dibuat dengan **Django**. Setiap fitur adalah satu "app" di folder `apps/`. Hampir setiap app punya susunan file yang sama:

| File | Isi |
| --- | --- |
| `models.py` | Struktur tabel database (kelas = tabel, atribut = kolom) |
| `forms.py` | Form input beserta validasinya |
| `services.py` | Logika bisnis: posting faktur, mutasi stok, jurnal. View memanggil service, bukan menulis logika sendiri |
| `views.py` | Fungsi yang menerima request dari browser lalu mengembalikan halaman |
| `urls.py` | Alamat URL ke fungsi view |
| `admin.py` | Tampilan tabel di panel `/admin/` |
| `apps.py` | Identitas app untuk Django |
| `migrations/` | Riwayat perubahan struktur database, dibuat otomatis oleh `makemigrations`. Jangan diedit manual |
| `tests.py` | Tes otomatis, dijalankan dengan `python manage.py test apps` |

### Perjalanan satu request

Contoh: pengguna membuka `/penjualan/5/`.

1. `config/urls.py` melihat awalan `penjualan/`, lalu meneruskan ke `apps/sales/urls.py`.
2. `apps/sales/urls.py` mencocokkan `<int:pk>/` ke `views.invoice_detail` dengan `pk=5`.
3. Sebelum view jalan, **middleware** bekerja. `CurrentCompanyMiddleware` mengisi `request.company` (perusahaan aktif) dan `request.membership` (peran pengguna).
4. Dekorator `@company_required` mengecek pengguna sudah login dan punya perusahaan.
5. View mengambil faktur lewat `SalesInvoice.objects.for_company(request.company)`, jadi faktur perusahaan lain tidak akan pernah terbaca.
6. View memanggil `render()` dengan template `sales/detail.html`. **Context processor** menambahkan `company`, `membership`, dan `nav_access` ke template.
7. HTML dikirim ke browser.

### Multi-tenant (banyak perusahaan dalam satu aplikasi)

Satu database dipakai banyak perusahaan. Kuncinya:

- Setiap tabel bisnis mewarisi `TenantModel`, sehingga punya kolom `company`.
- Setiap query memakai `.for_company(company)`.
- Setiap form membatasi pilihan dropdown ke perusahaan aktif.

### Peran pengguna

Ada 4 peran: **Owner**, **Manajer**, **Finance**, dan **Admin**. Area yang boleh dibuka tiap peran ditulis di `apps/core/permissions.py` (`AREA_ROLES`):

| Area | Owner | Manajer | Finance | Admin |
| --- | --- | --- | --- | --- |
| transactions (buat faktur, ubah master, stok awal) | ya | - | - | ya |
| imports (impor Excel) | ya | - | ya | ya |
| finance (jurnal, terima pembayaran) | ya | ya | ya | - |
| analytics (segmentasi) | ya | ya | ya | - |
| dashboard | ya | ya | ya | ya |
| settings | ya | - | - | - |

---

## 2. File di folder utama

| File | Fungsi |
| --- | --- |
| `manage.py` | Pintu masuk perintah Django: `runserver`, `migrate`, `test`, `seed_demo`, dan lainnya |
| `requirements.txt` | Daftar library Python beserta versinya |
| `.env` | Pengaturan rahasia lokal (`SECRET_KEY`, `DEBUG`, `DATABASE_URL`). Jangan di-commit ke git |
| `.gitignore` | File yang tidak ikut ke git |
| `docker-compose.yml` | Menjalankan PostgreSQL dan Redis lewat Docker (opsional) |
| `db.sqlite3` | Database SQLite, dipakai kalau `DATABASE_URL` kosong |
| `README.md` | Cara instal dan menjalankan |

---

## 3. `config/`: pengaturan proyek

### `config/settings.py`

| Bagian | Penjelasan |
| --- | --- |
| `load_dotenv(BASE_DIR / ".env")` | Membaca file `.env` ke environment |
| `env_bool(name, default)` | Mengubah teks `"true"`, `"1"`, `"yes"`, atau `"on"` menjadi `True` |
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` | Diambil dari environment. Lihat catatan keamanan di `CEK-KEAMANAN.md` |
| `INSTALLED_APPS` | Daftar app yang aktif, termasuk 7 app milik proyek ini |
| `MIDDLEWARE` | Lapisan yang dilewati setiap request. Paling bawah ada `CurrentCompanyMiddleware` |
| `TEMPLATES` | Template dicari di folder `templates/`. Context processor `current_company` didaftarkan di sini |
| `DATABASES` | PostgreSQL kalau `DATABASE_URL` diisi, selain itu SQLite |
| `LANGUAGE_CODE = "id"`, `TIME_ZONE = "Asia/Jakarta"` | Bahasa Indonesia dan zona waktu WIB |
| `STATIC_*`, `MEDIA_*` | Lokasi file CSS/JS (static) dan file unggahan (media) |
| `LOGIN_URL`, `LOGIN_REDIRECT_URL` | Halaman login dan tujuan setelah login |
| `ANALYTICS_ASYNC` | `True` kalau `REDIS_URL` diisi. Analisis lalu masuk antrean, tidak dijalankan langsung |
| `RQ_QUEUES` | Alamat Redis untuk antrean |
| `if not DEBUG:` | Pengaturan HTTPS untuk production |

### `config/urls.py`

Membagi alamat utama ke app masing-masing:

| Awalan | App |
| --- | --- |
| `admin/` | Panel admin Django |
| `akun/` | Login, logout, dan reset password bawaan Django |
| `master/` | Master data |
| `impor/` | Impor Excel |
| `penjualan/` | Faktur penjualan |
| `stok/` | Stok |
| `jurnal/` | Akuntansi |
| `analitik/` | Segmentasi |
| (kosong) | Beranda, daftar akun, perusahaan |

### `config/wsgi.py` dan `config/asgi.py`

Titik masuk untuk server production (gunicorn atau uvicorn). Tidak perlu diubah.

---

## 4. `apps/core/`: perusahaan, pengguna, hak akses

### `models.py`

| Kelas | Penjelasan |
| --- | --- |
| `Company` | Satu perusahaan (tenant): nama, NPWP, alamat, mata uang, bulan awal tahun buku |
| `Role` | Pilihan peran: owner, manager, finance, admin |
| `Membership` | Penghubung pengguna dengan perusahaan, beserta perannya. Satu pengguna boleh ikut beberapa perusahaan, tetapi hanya sekali per perusahaan (`unique_user_company`) |
| `TenantQuerySet.for_company(company)` | Filter `company=company`. Dipakai di semua query data bisnis |
| `TenantModel` | Kelas induk abstrak (tidak punya tabel sendiri). Memberi kolom `company`, `created_at`, `updated_at`, dan `created_by` ke setiap tabel bisnis |
| `AuditLog` | Tabel catatan aktivitas. Saat ini belum diisi oleh kode mana pun |

### `middleware.py`

`CurrentCompanyMiddleware.__call__(request)` berjalan di setiap request:

1. Mengisi `request.company` dan `request.membership` dengan `None`.
2. Kalau pengguna sudah login, mencari keanggotaan yang cocok dengan `active_company_id` di session.
3. Kalau tidak ketemu (belum pernah dipilih, atau ID di session palsu), memakai keanggotaan paling lama, lalu menyimpannya ke session.

Karena ID di session selalu dicocokkan dengan `Membership`, pengguna tidak bisa masuk ke perusahaan yang bukan miliknya.

### `permissions.py`

| Fungsi | Penjelasan |
| --- | --- |
| `AREA_ROLES` | Tabel peran mana boleh membuka area mana |
| `can_access(membership, area)` | `True` kalau peran ada di daftar area itu |
| `company_required(view)` | Dekorator: wajib login (kalau belum, diarahkan ke halaman login), dan wajib punya perusahaan (kalau belum, diarahkan ke `core:no_company`) |
| `role_required(area)` | Dekorator: seperti `company_required`, ditambah cek peran. Kalau peran tidak cocok, muncul error 403 |

### `context_processors.py`

`current_company(request)` mengirim `company`, `membership`, dan `nav_access` ke semua template. `nav_access` berisi `{area: True/False}` dan dipakai `base.html` untuk menyembunyikan menu yang tidak boleh dibuka.

### `forms.py`

| Kelas | Penjelasan |
| --- | --- |
| `SignupForm` | Form daftar akun: username, email, password dua kali |
| `CompanyForm` | Form perusahaan baru: nama, NPWP, alamat |

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `signup` | `/daftar/` | Daftar akun. Setelah berhasil, langsung login lalu diarahkan ke pembuatan perusahaan |
| `create_company` | `/perusahaan/baru/` | Membuat perusahaan dan menjadikan pembuatnya Owner, dalam satu transaksi database |
| `no_company` | `/perusahaan/kosong/` | Halaman untuk pengguna yang belum punya perusahaan |
| `home` | `/` | Beranda. Kalau sudah ada penjualan, memanggil `_dashboard`. Kalau belum, memanggil `_getting_started` |
| `_dashboard` | - | Menghitung KPI periode terpilih (`?periode=`), grafik omzet mingguan, dan hasil segmentasi terakhir. Request HTMX hanya menerima potongan isi dashboard |
| `_getting_started` | - | Tiga langkah awal (isi produk, catat stok awal, posting faktur) beserta persentase selesainya |
| `switch_company` | `/perusahaan/<id>/aktifkan/` | Mengganti perusahaan aktif. Hanya menerima POST. Kalau pengguna bukan anggota perusahaan itu, hasilnya 404 |

### `management/commands/seed_demo.py`

Perintah `python manage.py seed_demo` membuat data contoh.

| Fungsi | Penjelasan |
| --- | --- |
| `handle` | Alur utama. Kalau "Toko Contoh" sudah ada, berhenti (atau hapus dulu bila pakai `--reset`). Lalu membuat semuanya dalam satu transaksi |
| `_delete` | Menghapus semua data Toko Contoh. Urutannya diatur agar tidak terhalang `PROTECT` |
| `_company` | Membuat perusahaan dan 4 user demo (password `demo12345`) |
| `_products` | Membuat produk dari `CATALOG`. Kaos, celana, dan kemeja dibuat per ukuran M, L, XL |
| `_customers` | Membuat pelanggan acak. Tiap pelanggan diberi profil perilaku (setia, potensial, berisiko, baru) dari `PROFILES` |
| `_plan_invoices` | Menyusun jadwal belanja tiap pelanggan sesuai profilnya. Bulan Desember belanja 2 kali lipat |
| `_opening_stock` | Mencatat stok awal secukupnya untuk semua penjualan. Sekitar 20% produk sengaja dibuat tipis supaya ada contoh stok kritis |
| `_post` | Memposting semua faktur dan mencatat pembayaran. Faktur lama hampir semua lunas |

`random.Random(42)` membuat hasilnya sama setiap kali dijalankan.

### `tests.py`

Berisi tes pendaftaran, pemisahan data antar perusahaan, ganti perusahaan, dan matriks peran.

---

## 5. `apps/master/`: data induk

### `models.py`

| Nama | Penjelasan |
| --- | --- |
| `MONEY` | Ukuran kolom uang: 18 digit, 2 desimal |
| `QTY` | Ukuran kolom jumlah barang: 14 digit, 3 desimal (bisa kg atau meter) |
| `Category` | Kategori produk. Nama unik per perusahaan |
| `Product` | Produk: SKU (unik per perusahaan), nama, kategori, satuan, harga pokok, harga jual, stok minimum, aktif atau tidak |
| `Customer` | Pelanggan: kode, nama, telepon, email, kota, limit kredit |
| `Supplier` | Supplier: kode, nama, kontak, termin bayar |
| `Warehouse` | Gudang: kode, nama, alamat |

### `forms.py`

`TenantModelForm` adalah induk semua form master:

- `__init__`: setiap field pilihan (misalnya kategori) dibatasi ke data perusahaan aktif.
- `clean`: kalau `unique_field` diisi (misalnya `"sku"`), mengecek nilainya belum dipakai data lain di perusahaan yang sama.

Turunannya, `ProductForm`, `CategoryForm`, `CustomerForm`, `SupplierForm`, dan `WarehouseForm`, hanya menentukan model, kolom, dan `unique_field`.

### `views.py`

| Nama | Penjelasan |
| --- | --- |
| `Entity` | "Kartu identitas" satu jenis master data: slug URL, judul, model, form, kolom tabel, kolom pencarian, target impor |
| `ENTITIES` | Lima kartu (produk, kategori, pelanggan, supplier, gudang). Untuk menambah jenis master data baru, cukup tambah satu kartu |
| `_entity(slug)` | Mengambil kartu. Slug yang tidak dikenal menghasilkan 404 |
| `_can_edit(request)` | Hanya Owner dan Admin yang boleh menambah atau mengubah |
| `entity_list` | Daftar dengan pencarian `?q=` (mencari di semua kolom `search`) dan halaman berisi 25 baris. Request HTMX (ketik di kotak cari) hanya menerima tabelnya |
| `entity_form` | Form tambah (tanpa `pk`) atau ubah (dengan `pk`). Menyimpan `company` dan `created_by` |

### `urls.py`

| URL | Fungsi |
| --- | --- |
| `/master/<slug>/` | Daftar |
| `/master/<slug>/baru/` | Tambah |
| `/master/<slug>/<pk>/` | Ubah |

---

## 6. `apps/inventory/`: stok

### `models.py`

| Kelas | Penjelasan |
| --- | --- |
| `StockMovement` | Satu baris mutasi: produk, gudang, tanggal, qty masuk atau keluar, harga pokok per unit, dan sumbernya (`source_type` seperti `"SalesInvoice"` atau `"OpeningStock"`, plus `source_id`) |
| `StockBalance` | Saldo saat ini per produk per gudang: `qty_on_hand` dan `avg_cost` (harga pokok rata-rata). Property `value` = qty × harga rata-rata |

### `services.py`

Stok memakai metode **rata-rata tertimbang**.

| Fungsi | Penjelasan |
| --- | --- |
| `InsufficientStock` | Error kalau stok kurang. Menyimpan produk, stok yang tersedia, dan jumlah yang diminta |
| `_locked_balance` | Mengambil (atau membuat) saldo lalu **mengunci barisnya** (`select_for_update`), supaya dua transaksi tidak mengubah stok yang sama bersamaan |
| `receive(...)` | Barang masuk. Harga rata-rata baru = (nilai lama + qty × harga) ÷ qty total. Lalu mencatat `StockMovement` |
| `issue(...)` | Barang keluar. Kalau qty melebihi stok, muncul `InsufficientStock`. Mengembalikan harga rata-rata yang dipakai sebagai HPP |
| `opening_stock(...)` | Stok awal: memanggil `receive`, lalu membuat jurnal **Persediaan (debit) / Modal saldo awal (kredit)** |

Contoh rata-rata: stok 10 pcs @ Rp 40.000, lalu masuk 10 pcs @ Rp 50.000. Harga rata-ratanya menjadi (400.000 + 500.000) ÷ 20 = Rp 45.000.

### `forms.py`

`OpeningStockForm`:
- Produk dan gudang dibatasi ke perusahaan aktif.
- Tanggal bawaan hari ini.
- Kalau gudangnya hanya satu, gudang itu dipilih otomatis.
- Kalau harga pokok dikosongkan, dipakai harga pokok produk.

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `stock_list` | `/stok/` | Saldo stok, pencarian, filter `?kritis=1` (stok ≤ minimum), total nilai persediaan. Maksimal 500 baris |
| `movement_list` | `/stok/mutasi/` | 200 mutasi terakhir |
| `opening_stock` | `/stok/stok-awal/` | Form stok awal. Tombol "simpan & lagi" kembali ke form kosong |

---

## 7. `apps/sales/`: penjualan

### `models.py`

| Nama | Penjelasan |
| --- | --- |
| `SalesInvoice` | Faktur. Statusnya **Draft**, lalu **Diposting**, lalu **Lunas**. Menyimpan `total` dan `paid_amount` (sudah dibayar) |
| `SalesInvoice.outstanding` | Sisa tagihan = total − sudah dibayar |
| `SalesInvoice.recalc_total()` | Menjumlah ulang total dari semua baris |
| `SalesInvoiceLine` | Baris faktur: produk, qty, harga, diskon %, dan `cost_at_sale` (HPP per unit saat posting) |
| `SalesInvoiceLine.line_total` | qty × harga − diskon, dibulatkan 2 desimal |
| `CustomerPayment` | Pembayaran: tanggal, jumlah, diterima di Kas (1101) atau Bank (1102). Nilai pilihannya sama dengan kode akun, jadi langsung dipakai di jurnal |

### `forms.py`

| Kelas | Penjelasan |
| --- | --- |
| `InvoiceForm` | Kepala faktur. Tanggal bawaan hari ini, jatuh tempo +30 hari. Jatuh tempo tidak boleh sebelum tanggal faktur |
| `LineForm` | Satu baris produk. Harga kosong diisi harga jual produk, diskon kosong diisi 0, qty wajib > 0. `has_changed` membuat baris kosong diabaikan |
| `BaseLineFormSet` | Kumpulan baris. Minimal harus ada satu baris terisi |
| `LineFormSet` | Formset siap pakai: 5 baris kosong, bisa hapus baris |
| `PaymentForm` | Jumlah, tanggal, dan metode pembayaran |

### `services.py`

| Fungsi | Penjelasan |
| --- | --- |
| `InvoiceError` | Error bisnis faktur, misalnya "sudah diposting" |
| `_next_number(invoice)` | Nomor berikutnya berformat `INV-yymm-0001`, mengulang dari 1 setiap bulan |
| `post_invoice(invoice, user)` | Posting faktur (lihat di bawah) |
| `receive_payment(...)` | Mencatat pembayaran (lihat di bawah) |

`post_invoice` berjalan dalam **satu transaksi**. Kalau satu langkah gagal (misalnya stok kurang), semua langkah dibatalkan:

1. Mengunci faktur. Harus berstatus draft dan punya baris.
2. Untuk setiap baris, memanggil `stock.issue()` untuk mengurangi stok dan menyimpan HPP ke `cost_at_sale`.
3. Menghitung total, memberi nomor, lalu mengubah status menjadi Diposting.
4. Membuat jurnal:
   - Piutang (D) / Penjualan (K) sebesar total
   - HPP (D) / Persediaan (K) sebesar modal barang

`receive_payment`:

1. Mengunci faktur. Jumlah harus > 0 dan ≤ sisa tagihan.
2. Menyimpan `CustomerPayment` dan menambah `paid_amount`. Kalau sisa tagihan 0, status menjadi Lunas.
3. Membuat jurnal Kas/Bank (D) / Piutang (K).

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `_invoice(request, pk)` | - | Mengambil faktur milik perusahaan aktif. Kalau bukan miliknya, hasilnya 404 |
| `invoice_list` | `/penjualan/` | Daftar faktur dengan filter status dan pencarian nomor atau nama pelanggan, 50 per halaman |
| `invoice_form` | `/penjualan/baru/`, `/<pk>/ubah/` | Buat atau ubah draft. Faktur yang sudah diposting tidak bisa diubah |
| `invoice_detail` | `/penjualan/<pk>/` | Detail, baris, pembayaran, dan form bayar (hanya untuk peran finance) |
| `invoice_post` | `/penjualan/<pk>/posting/` | GET: halaman konfirmasi yang membandingkan stok dengan qty tiap baris dan menandai yang kurang. POST: menjalankan `post_invoice` |
| `invoice_payment` | `/penjualan/<pk>/bayar/` | Hanya POST. Menjalankan `receive_payment` |

---

## 8. `apps/accounting/`: akuntansi

### `models.py`

| Nama | Penjelasan |
| --- | --- |
| `AccountType` | Jenis akun: Aset, Kewajiban, Ekuitas, Pendapatan, Beban |
| Konstanta kode akun | `CASH` 1101 Kas, `BANK` 1102, `RECEIVABLE` 1201 Piutang, `INVENTORY` 1301 Persediaan, `PAYABLE` 2101 Utang, `OPENING_EQUITY` 3101 Modal, `SALES` 4101 Penjualan, `COGS` 5101 HPP, `OPEX` 6101 Beban operasional |
| `DEFAULT_ACCOUNTS` | Nama dan jenis untuk setiap kode di atas |
| `Account` | Akun milik perusahaan |
| `Account.get(company, code)` | Mengambil akun standar. Kalau belum ada, dibuat otomatis, sehingga perusahaan baru tidak perlu menyiapkan bagan akun |
| `Account.balance()` | Saldo akun. Untuk aset dan beban: debit − kredit. Untuk lainnya: kredit − debit |
| `JournalEntry` | Kepala jurnal: tanggal, nomor, keterangan, sumber (misalnya faktur nomor sekian) |
| `JournalLine` | Baris jurnal: akun, debit, kredit |

### `services.py`

`post_journal(company, user, date, description, lines, source)` membuat jurnal:

1. `lines` berisi daftar `(kode_akun, debit, kredit)`. Baris bernilai nol dibuang.
2. Kalau total debit ≠ total kredit, muncul error `UnbalancedJournal`.
3. Mengunci baris perusahaan supaya nomor jurnal tidak kembar.
4. Membuat jurnal bernomor `JU-yymm-00001` beserta baris-barisnya.

Semua jurnal dibuat otomatis oleh modul lain (stok awal, posting faktur, pembayaran). Belum ada form jurnal manual.

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `journal_list` | `/jurnal/` | 100 jurnal terakhir beserta barisnya |
| `trial_balance` | `/jurnal/neraca-saldo/` | Neraca saldo: total debit dan kredit per akun. Selisihnya ditaruh di kolom debit atau kredit. Total kedua kolom harus sama |

---

## 9. `apps/imports/`: impor Excel/CSV

Alurnya 3 langkah: **unggah**, lalu **petakan kolom**, lalu **periksa dan simpan**.

### `models.py`

`ImportJob` menyimpan satu proses impor: jenis data, file, daftar kolom di file, pemetaan kolom, status (diunggah, divalidasi, selesai), jumlah baris, daftar error per baris, dan jumlah data yang dibuat atau diperbarui.

### `importers.py`

| Nama | Penjelasan |
| --- | --- |
| `RowError` | Error pada satu baris |
| `parse_number(raw)` | Membaca angka berbagai format: `65.000`, `1.234,50`, `Rp 12.500`, `65000.0`, `1,234.50` |
| `Field` | Satu kolom yang dikenali: key, label, wajib atau tidak, jenis (teks/angka), dan nama lain (`aliases`) |
| `Importer` | Aturan impor satu jenis data |
| `Importer.guess_mapping(columns)` | Menebak kolom Excel mana untuk tiap field. Huruf kecil dan tanda baca diabaikan, jadi "Harga Jual", "harga_jual", dan "HARGA" bisa cocok |
| `Importer.clean_row(raw)` | Memvalidasi satu baris: field wajib tidak boleh kosong, angka harus terbaca. Semua masalah dalam satu baris digabung jadi satu pesan |
| `Importer.save_row(...)` | Menyimpan satu baris secara **upsert**: kalau SKU atau kode sudah ada, datanya diperbarui. Kalau belum, dibuat baru. Kategori yang belum ada dibuat otomatis |
| `IMPORTERS` | Dua aturan: `products` dan `customers` |

### `services.py`

| Fungsi | Penjelasan |
| --- | --- |
| `read_table(path, name)` | Membaca `.xlsx`, `.xlsm`, atau `.csv` (pemisah CSV ditebak otomatis). Semua sel dibaca sebagai teks. Kolom tanpa judul dibuang. Maksimal 50.000 baris |
| `_mapped_rows(job)` | Menghasilkan `(nomor_baris_excel, {field: nilai})` sesuai pemetaan. Nomor baris dimulai dari 2 karena baris 1 adalah judul |
| `validate(job)` | Memeriksa semua baris, termasuk SKU atau kode yang muncul dua kali dalam satu file. Menyimpan daftar error |
| `commit(job, user)` | Menyimpan semua baris yang valid dalam satu transaksi, lalu menghitung data baru dan data yang diperbarui |

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `UploadForm` | - | Pilihan jenis data dan file |
| `upload` | `/impor/` | Langkah 1: simpan file, baca kolomnya, tebak pemetaan. Kalau file rusak, tampilkan error |
| `mapping` | `/impor/<pk>/kolom/` | Langkah 2: pengguna mengoreksi pemetaan. Field wajib harus dipetakan. Setelah itu langsung divalidasi |
| `review` | `/impor/<pk>/periksa/` | Langkah 3: jumlah baris valid dan daftar error (maksimal 100 ditampilkan) |
| `commit` | `/impor/<pk>/simpan/` | Hanya POST. Menyimpan data, hanya untuk job berstatus "divalidasi" agar tidak tersimpan dua kali |

---

## 10. `apps/analytics/`: dashboard dan segmentasi

### `kpis.py`: angka dashboard

| Fungsi | Penjelasan |
| --- | --- |
| `BOOKED` | Status yang dihitung sebagai penjualan: Diposting dan Lunas |
| `PERIODS` | Pilihan periode: bulan ini, bulan lalu, kuartal ini |
| `Period` | Tanggal awal dan akhir periode, plus periode pembandingnya |
| `_month_start`, `_add_months` | Bantuan tanggal: awal bulan, maju atau mundur n bulan |
| `resolve_period(key, today)` | Menghitung tanggal periode. Untuk "bulan ini", pembandingnya adalah **rentang tanggal yang sama** di bulan lalu (tanggal 1–18 dibandingkan dengan 1–18), supaya adil di tengah bulan |
| `_invoices` | Faktur terposting dalam rentang tanggal |
| `_revenue` | Jumlah omzet |
| `_cogs` | Jumlah HPP (`cost_at_sale` × qty) |
| `growth(current, previous)` | Pertumbuhan dalam persen. `None` kalau periode lalu 0 |
| `critical_stock(company)` | Produk aktif yang total stok di semua gudang ≤ minimum, diurutkan dari yang paling kurang. `shortfall` = jumlah yang perlu dibeli supaya stok jadi 2× minimum |
| `overdue_receivables(company, today)` | Total dan jumlah faktur yang lewat jatuh tempo lebih dari 30 hari dan belum lunas |
| `weekly_revenue(company, today)` | Omzet per minggu (Senin–Minggu) selama 12 minggu. Minggu tanpa penjualan tetap muncul dengan nilai 0 |
| `top_products(...)` | 5 produk dengan omzet terbesar |
| `dashboard(...)` | Menggabungkan semua angka di atas menjadi satu dictionary untuk template |
| `has_sales(company)` | Apakah perusahaan sudah punya penjualan. Menentukan tampilan beranda |
| `bar_chart(points)` | Menghitung koordinat SVG grafik batang: posisi tiap batang, sudut membulat, dan garis bantu sumbu Y |

### `charts.py`: geometri grafik

| Fungsi | Penjelasan |
| --- | --- |
| `nice_ticks(peak, count)` | Memilih angka sumbu yang "bulat": langkah 1, 2, 2,5, 5, atau 10 × 10ⁿ. Contoh: nilai tertinggi 873 menghasilkan sumbu 0, 250, 500, 750, 1000 |
| `scatter(points, highlight)` | Koordinat grafik titik untuk segmentasi. Sumbu datar = hari sejak belanja terakhir, sumbu tegak = total belanja. Maksimal 600 titik (sisanya diambil acak). Segmen terpilih digambar paling atas |

Grafik dihitung di server lalu digambar sebagai `<svg>` di template, jadi tidak perlu library JavaScript.

### `segmentation.py`: pengelompokan pelanggan

**RFM** singkatan dari:
- **R**ecency: berapa hari sejak belanja terakhir
- **F**requency: berapa kali belanja
- **M**onetary: total nilai belanja

| Nama | Penjelasan |
| --- | --- |
| `SEGMENTS` | Empat segmen: **Setia**, **Potensial**, **Berisiko hilang**, **Baru**. Masing-masing punya label, saran tindakan, dan alasan |
| `MIN_CUSTOMERS = 20`, `MIN_HISTORY_DAYS = 90` | Syarat data minimal. Di bawah itu hasilnya tidak bermakna |
| `NotEnoughData` | Error kalau syarat di atas tidak terpenuhi |
| `rfm_table(company, today, months)` | Tabel per pelanggan: jumlah faktur, total belanja, belanja pertama dan terakhir, recency, dan `tenure` (hari sejak belanja pertama) |
| `segment(df, k)` | Langkah inti (lihat di bawah) |
| `_name_clusters(df, labels)` | Memberi nama bisnis ke setiap kelompok (lihat di bawah) |
| `insights(summary)` | Kalimat saran sehari-hari, misalnya "Pelanggan setia hanya 18% dari total, tetapi menyumbang 45% omzet" |
| `_num(x)` | Format angka dengan koma desimal |
| `to_decimal(x)` | Mengubah float menjadi Decimal 2 desimal untuk disimpan |

Langkah di `segment(df, k)`:

1. Cek syarat data minimal.
2. F dan M di-`log` dulu, karena segelintir pelanggan besar bisa mendominasi.
3. Semua fitur distandarkan (`StandardScaler`) supaya skalanya setara.
4. **K-Means** membagi pelanggan menjadi k kelompok (bawaan 4). `random_state=42` membuat hasilnya bisa diulang.
5. Setiap kelompok diberi nama oleh `_name_clusters`.
6. Menghitung ringkasan per segmen dan skor **silhouette** (seberapa jelas kelompoknya terpisah: mendekati 1 bagus, mendekati 0 kabur).

Cara `_name_clusters` memberi nama, berurutan:
- Kelompok dengan recency rata-rata terbesar menjadi **Berisiko hilang**.
- Dari sisanya, F + M tertinggi menjadi **Setia**.
- Dari sisanya, tenure terpendek menjadi **Baru**.
- Sisanya menjadi **Potensial**.

### `tasks.py`: menjalankan analisis

| Fungsi | Penjelasan |
| --- | --- |
| `enqueue(run)` | Kalau Redis aktif, masukkan ke antrean RQ setelah transaksi selesai (`on_commit`). Kalau tidak, jalankan langsung |
| `_step(run, n)` | Menyimpan nomor langkah supaya halaman bisa menampilkan progres |
| `run_analysis(run_id)` | Status menjadi "berjalan". Lalu: langkah 1 hitung RFM, langkah 2 K-Means, langkah 3 simpan `CustomerSegment` per pelanggan dan ringkasan. Kalau data kurang, pesan errornya ditampilkan ke pengguna. Kalau ada error lain, dicatat di log dan pengguna mendapat pesan umum |

### `models.py`

| Kelas | Penjelasan |
| --- | --- |
| `AnalysisRun` | Satu kali analisis: jenis, status (menunggu, berjalan, selesai, gagal), parameter (`months`, `k`), hasil ringkasan (JSON), error, langkah, waktu mulai dan selesai |
| `AnalysisRun.in_progress` | `True` kalau masih menunggu atau berjalan |
| `CustomerSegment` | Hasil per pelanggan untuk satu analisis: segmen, R, F, M, tanggal belanja pertama dan terakhir |

### `views.py`

| Fungsi | URL | Penjelasan |
| --- | --- | --- |
| `_runs(company)` | - | Analisis segmentasi milik perusahaan aktif |
| `segmentation` | `/analitik/segmentasi/` | Menampilkan hasil analisis terakhir yang selesai. `?segmen=` memilih segmen (bawaan: Berisiko hilang). Berisi 50 pelanggan teratas dan grafik titik. Saat analisis berjalan, HTMX mengecek setiap 2 detik dan memuat ulang halaman setelah selesai |
| `run_segmentation` | `/analitik/segmentasi/jalankan/` | Hanya POST. Menolak kalau masih ada analisis berjalan. Rentang data dibatasi ke 3, 6, 12, atau 24 bulan |
| `export_segments` | `/analitik/segmentasi/<pk>/ekspor/` | Membuat file Excel daftar pelanggan per segmen beserta saran tindakan. Lihat temuan 1 di `CEK-KEAMANAN.md` |

### `templatetags/rupiah.py`

Filter yang dipakai di template:

| Filter | Penjelasan |
| --- | --- |
| `_id_number(value, digits)` | Format angka Indonesia: titik untuk ribuan, koma untuk desimal |
| `rp_short` | `{{ x\|rp_short }}`: 412500000 menjadi "Rp 412,5 jt". Satuannya rb, jt, M, dan T |
| `pct` | `{{ x\|pct }}`: 12.34 menjadi "12,3%" |

---

## 11. `templates/`: tampilan HTML

File berawalan `_` adalah **potongan** halaman. Potongan ini dipakai ulang atau dikirim sendiri sebagai jawaban request HTMX.

| File | Isi |
| --- | --- |
| `base.html` | Kerangka semua halaman: sidebar menu (disembunyikan sesuai `nav_access`), nama perusahaan dan peran, tombol keluar, pesan notifikasi. Header CSRF untuk HTMX dipasang di `<body>` |
| `auth_base.html` | Kerangka halaman login dan daftar (tanpa sidebar) |
| `_form_fields.html` | Potongan yang menampilkan semua field form beserta label, petunjuk, dan error |
| `registration/login.html`, `signup.html` | Halaman masuk dan daftar |
| `core/home.html` | Langkah awal untuk perusahaan yang belum punya penjualan |
| `core/create_company.html`, `no_company.html` | Buat perusahaan, dan halaman "belum punya perusahaan" |
| `analytics/dashboard.html` + `_dashboard_body.html` | Dashboard. Mengganti periode memuat ulang `_dashboard_body` lewat HTMX tanpa memuat ulang seluruh halaman |
| `analytics/segmentation.html` + `_run_status.html` | Hasil segmentasi, dan kotak progres yang memeriksa status setiap 2 detik |
| `master/list.html` + `_table.html` | Daftar master data. Kotak cari memuat ulang `_table` lewat HTMX |
| `master/form.html` | Form tambah atau ubah master |
| `sales/list.html`, `form.html`, `detail.html`, `confirm_post.html` | Daftar faktur, form faktur dan baris, detail dan pembayaran, konfirmasi posting |
| `sales/_status.html` | Label status faktur |
| `inventory/list.html`, `movements.html`, `opening.html`, `_tabs.html` | Saldo stok, mutasi, form stok awal, tab navigasi |
| `accounting/journal.html`, `trial_balance.html`, `_tabs.html` | Jurnal, neraca saldo, tab navigasi |
| `imports/upload.html`, `mapping.html`, `review.html`, `_steps.html` | Tiga langkah impor, dan penanda langkah |

## 12. `static/`

| File | Isi |
| --- | --- |
| `css/app.css` | Seluruh gaya tampilan |
| `js/htmx.min.js` | Library HTMX. Atribut `hx-get` dan `hx-trigger` di HTML bisa memuat potongan halaman tanpa menulis JavaScript |

---

## 13. Contoh alur lengkap: dari produk sampai dashboard

1. Admin mengimpor produk (`imports`), lalu terbentuk `Product` dan `Category`.
2. Admin mencatat stok awal (`inventory.opening_stock`). Hasilnya: `StockBalance`, `StockMovement`, dan jurnal Persediaan/Modal.
3. Admin membuat faktur draft (`sales.invoice_form`), lalu memposting (`sales.post_invoice`). Stok berkurang, HPP tercatat, dan terbentuk jurnal Piutang/Penjualan dan HPP/Persediaan.
4. Finance mencatat pembayaran (`sales.receive_payment`). Terbentuk jurnal Kas/Piutang. Faktur menjadi Lunas.
5. Manajer membuka beranda (`core.home` → `kpis.dashboard`) dan melihat omzet, laba kotor, stok kritis, dan piutang.
6. Manajer menjalankan segmentasi (`analytics.run_segmentation` → `tasks.run_analysis` → `segmentation.segment`) lalu mengekspor daftar pelanggan berisiko ke Excel.
