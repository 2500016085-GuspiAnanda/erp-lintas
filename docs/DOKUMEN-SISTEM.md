# Dokumen Sistem ERP GACOR: dari PRD sampai Skema Database

Dokumen ini merangkum ERP GACOR dalam urutan perancangan: kebutuhan produk (PRD), alur bisnis, arsitektur, hak akses, aturan akuntansi, lalu skema database. Semua isi diambil dari kode yang ada di repositori per 18 Desember 2026, bukan rencana.

Daftar isi:

1. [Ringkasan produk](#1-ringkasan-produk)
2. [Pengguna dan peran](#2-pengguna-dan-peran)
3. [Ruang lingkup MVP](#3-ruang-lingkup-mvp)
4. [Kebutuhan fungsional](#4-kebutuhan-fungsional)
5. [Kebutuhan non-fungsional](#5-kebutuhan-non-fungsional)
6. [Alur bisnis](#6-alur-bisnis)
7. [Arsitektur](#7-arsitektur)
8. [Hak akses per peran](#8-hak-akses-per-peran)
9. [Peta halaman](#9-peta-halaman)
10. [Aturan akuntansi](#10-aturan-akuntansi)
11. [Skema database](#11-skema-database)
12. [Status dan pekerjaan berikutnya](#12-status-dan-pekerjaan-berikutnya)

---

## 1. Ringkasan produk

### Latar belakang

Banyak toko retail dan perusahaan kecil mencatat stok, penjualan, dan keuangan di beberapa file Excel terpisah. Akibatnya:

- Stok di catatan gudang tidak sama dengan stok yang dijual.
- Laporan keuangan harus disusun ulang manual setiap akhir bulan.
- Pemilik tidak punya gambaran cepat tentang omzet, laba, dan pelanggan.
- Data sulit dianalisis karena tersebar dan formatnya berbeda-beda.

### Solusi

ERP GACOR adalah aplikasi web ringan yang menyatukan master data, stok, penjualan, jurnal, dan analitik dalam satu tempat. Setiap transaksi penjualan otomatis mengurangi stok dan membuat jurnal, sehingga laporan selalu sesuai dengan transaksi.

### Tujuan

| Tujuan | Cara mengukurnya |
| --- | --- |
| Satu sumber data untuk stok, penjualan, dan keuangan | Faktur yang diposting langsung mengubah stok dan jurnal tanpa input ulang |
| Pembukuan selalu seimbang | Neraca saldo selalu berstatus Seimbang |
| Pindah dari Excel dengan mudah | Data produk dan pelanggan bisa diimpor dari file `.xlsx` atau `.csv` |
| Keputusan berbasis data | Dashboard KPI dan segmentasi pelanggan tersedia tanpa alat tambahan |
| Data tiap perusahaan terpisah | Pengguna hanya melihat data perusahaan tempat ia menjadi anggota |

---

## 2. Pengguna dan peran

Satu akun bisa menjadi anggota beberapa perusahaan, dengan satu peran di tiap perusahaan.

| Peran | Siapa | Kebutuhan utama |
| --- | --- | --- |
| Owner | Pemilik usaha, pembuat perusahaan | Akses penuh, melihat kinerja usaha |
| Admin | Staf operasional, kasir, gudang | Mengisi master data, stok, dan faktur |
| Finance | Staf keuangan | Mencatat pembayaran, melihat jurnal, impor data |
| Manajer | Kepala toko atau manajer penjualan | Melihat dashboard, jurnal, dan analisis pelanggan |

Pengguna yang mendaftar dan membuat perusahaan otomatis menjadi Owner perusahaan itu.

---

## 3. Ruang lingkup MVP

### Termasuk

- Pendaftaran akun dan pembuatan perusahaan (multi-tenant).
- Master data: produk, kategori, pelanggan, supplier, gudang.
- Impor produk dan pelanggan dari Excel/CSV dalam 3 langkah.
- Stok per gudang dengan metode harga pokok rata-rata (average cost).
- Faktur penjualan: draft, posting, pembayaran sebagian atau penuh.
- Jurnal otomatis dan neraca saldo.
- Dashboard KPI: omzet, laba kotor, stok kritis, piutang lewat 30 hari, grafik omzet mingguan, produk terlaris.
- Segmentasi pelanggan RFM + K-Means, dengan ekspor Excel.

### Belum termasuk

- Transaksi pembelian ke supplier dan utang usaha (tabel supplier dan akun utang sudah ada, transaksinya belum).
- Jurnal manual, laporan laba rugi, dan neraca.
- Retur, pembatalan faktur, dan transfer stok antar gudang.
- Regresi dan forecast penjualan (disebut di README, belum dibuat).
- Penulisan log aktivitas (tabel `AuditLog` sudah ada, belum diisi).
- Pengaturan perusahaan dan undangan anggota lewat halaman web (sekarang lewat panel admin).

---

## 4. Kebutuhan fungsional

| Kode | Kebutuhan | Kriteria diterima |
| --- | --- | --- |
| F-01 | Daftar akun dan buat perusahaan | Setelah daftar, pengguna masuk sebagai Owner perusahaan barunya |
| F-02 | Pindah perusahaan aktif | Hanya perusahaan tempat pengguna menjadi anggota yang bisa diaktifkan |
| F-03 | Kelola master data | Kode produk (SKU), pelanggan, supplier, dan gudang unik per perusahaan |
| F-04 | Impor Excel/CSV | Unggah, petakan kolom (ditebak otomatis), periksa, lalu simpan. Baris yang salah ditampilkan dengan nomor barisnya. Data dengan kode yang sama diperbarui, bukan diduplikasi |
| F-05 | Catat stok awal | Stok bertambah dan jurnal Persediaan/Modal dibuat |
| F-06 | Buat faktur penjualan | Faktur tersimpan sebagai draft dan masih bisa diubah |
| F-07 | Posting faktur | Nomor `INV-yymm-0001` diberikan, stok berkurang, HPP dicatat per baris, jurnal penjualan dibuat. Jika stok kurang, tidak ada data yang berubah. Faktur tidak bisa diposting dua kali |
| F-08 | Catat pembayaran | Bisa dibayar sebagian lewat Kas atau Bank. Pembayaran melebihi sisa tagihan ditolak. Status menjadi Lunas saat sisa 0 |
| F-09 | Lihat stok dan mutasi | Saldo per produk per gudang, nilai persediaan, filter stok kritis |
| F-10 | Lihat jurnal dan neraca saldo | Jurnal terbaru dan neraca saldo dengan tanda Seimbang |
| F-11 | Dashboard KPI | Angka dihitung dari faktur yang sudah diposting, dengan pilihan periode |
| F-12 | Segmentasi pelanggan | Butuh minimal 20 pelanggan dan riwayat 90 hari. Hasil berisi 4 segmen dengan saran tindakan dan bisa diekspor ke Excel |

---

## 5. Kebutuhan non-fungsional

| Aspek | Ketentuan | Cara di kode |
| --- | --- | --- |
| Isolasi data | Data antar perusahaan tidak tercampur | Semua tabel bisnis mewarisi `TenantModel` dan dibaca lewat `for_company()`. Middleware memeriksa keanggotaan setiap request |
| Konsistensi transaksi | Stok, faktur, dan jurnal berubah bersamaan atau tidak sama sekali | `transaction.atomic()` dan `select_for_update()` di service layer |
| Pembukuan | Jurnal selalu seimbang | `post_journal` menolak jurnal yang debit dan kreditnya tidak sama |
| Hak akses | Menu dan aksi sesuai peran | Dekorator `role_required(area)` dan tabel `AREA_ROLES` |
| Keamanan unggahan | File besar dan file rusak tidak menumpuk | Batas 10 MB, hanya `.xlsx` dan `.csv`, file gagal dibaca dihapus |
| Keamanan ekspor | File Excel tidak menjalankan rumus dari data | Nilai teks dipaksa bertipe teks saat ekspor |
| Konfigurasi | Server produksi tidak jalan dengan kunci bawaan | Aplikasi berhenti jika `SECRET_KEY` kosong saat `DEBUG` mati |
| Kinerja analisis | Analisis berat tidak menahan halaman | Bisa dijalankan di latar belakang dengan RQ + Redis |
| Pengujian | Alur utama dilindungi tes | 59 tes otomatis (`python manage.py test apps`) |

---

## 6. Alur bisnis

### 6.1 Mulai memakai aplikasi

```mermaid
flowchart LR
    A[Daftar akun] --> B[Buat perusahaan]
    B --> C[Isi master data<br/>atau impor Excel]
    C --> D[Catat stok awal]
    D --> E[Buat faktur]
    E --> F[Dashboard terisi]
```

### 6.2 Penjualan sampai lunas

```mermaid
flowchart TD
    A[Admin buat faktur] --> B[Status: Draft]
    B --> C{Posting}
    C -->|Stok cukup| D[Status: Diposting<br/>stok berkurang<br/>jurnal dibuat]
    C -->|Stok kurang| B
    D --> E[Finance catat pembayaran]
    E --> F{Sisa tagihan = 0?}
    F -->|Belum| D
    F -->|Ya| G[Status: Lunas]
```

### 6.3 Yang terjadi saat posting

```mermaid
sequenceDiagram
    participant U as Pengguna
    participant V as View
    participant S as sales.services
    participant I as inventory.services
    participant A as accounting.services
    participant DB as Database
    U->>V: Klik Posting
    V->>S: post_invoice(invoice)
    S->>DB: Mulai transaksi, kunci faktur
    loop setiap baris
        S->>I: issue(produk, gudang, qty)
        I->>DB: Kunci saldo stok, kurangi qty
        I-->>S: harga pokok rata-rata
    end
    S->>A: post_journal(Piutang/Penjualan, HPP/Persediaan)
    A->>DB: Simpan jurnal seimbang
    S->>DB: Beri nomor INV, status Diposting
    S-->>V: Selesai (atau batal semua jika stok kurang)
```

### 6.4 Impor Excel

```mermaid
flowchart LR
    A[Unggah file] --> B[Petakan kolom<br/>ditebak otomatis]
    B --> C[Periksa<br/>baris salah ditandai]
    C --> D[Simpan<br/>tambah atau perbarui]
```

### 6.5 Segmentasi pelanggan

```mermaid
flowchart LR
    A[Ambil faktur 12 bulan] --> B[Hitung RFM<br/>per pelanggan]
    B --> C[Standarisasi]
    C --> D[K-Means k=4]
    D --> E[Beri nama segmen]
    E --> F[Tampilkan dan<br/>ekspor Excel]
```

RFM artinya:

- **Recency**: berapa hari sejak pelanggan terakhir belanja.
- **Frequency**: berapa kali ia belanja.
- **Monetary**: total nilai belanjanya.

Empat segmen hasilnya:

| Segmen | Ciri | Saran tindakan |
| --- | --- | --- |
| Setia | Sering belanja, nilai besar, baru-baru ini kembali | Program loyalitas dan akses awal produk baru |
| Potensial | Masih aktif, frekuensi dan nilai belum sebesar pelanggan setia | Bundling produk dan voucher |
| Berisiko hilang | Dulu belanja, sudah lama tidak kembali | Hubungi lewat WhatsApp dengan promo khusus |
| Baru | Belanja pertama baru-baru ini | Sapa dan beri alasan untuk pembelian kedua |

---

## 7. Arsitektur

### 7.1 Teknologi

| Lapisan | Teknologi |
| --- | --- |
| Backend | Python 3.12+, Django 6.1 |
| Database | PostgreSQL 18 (produksi), SQLite (coba di laptop) |
| Tampilan | Django template, HTMX, CSS sendiri |
| Olah data | pandas, openpyxl |
| Analitik | scikit-learn (StandardScaler, K-Means) |
| Antrean | RQ + Redis 8 (opsional) |
| Server | gunicorn, whitenoise untuk file statis |

### 7.2 Lapisan aplikasi

```mermaid
flowchart TD
    B[Browser + HTMX] --> M[Middleware<br/>perusahaan aktif]
    M --> V[Views<br/>cek peran, form]
    V --> S[Services<br/>aturan bisnis, transaksi]
    S --> Mo[Models<br/>TenantModel]
    Mo --> DB[(PostgreSQL / SQLite)]
    V --> T[Templates]
    S -.-> Q[RQ + Redis<br/>analisis latar belakang]
```

Prinsipnya: view hanya mengurus request dan tampilan. Aturan bisnis (stok, jurnal, posting, pembayaran) ada di `services.py`, sehingga bisa diuji tanpa browser.

### 7.3 Modul

| App | Tanggung jawab | Bergantung pada |
| --- | --- | --- |
| `core` | Perusahaan, keanggotaan, peran, middleware, dashboard | - |
| `master` | Produk, kategori, pelanggan, supplier, gudang | core |
| `inventory` | Mutasi dan saldo stok | core, master, accounting |
| `accounting` | Bagan akun, jurnal, neraca saldo | core, master |
| `sales` | Faktur dan pembayaran | core, master, inventory, accounting |
| `imports` | Impor Excel/CSV | core, master |
| `analytics` | KPI, segmentasi, ekspor | core, master, sales, inventory |

### 7.4 Multi-tenant

```mermaid
flowchart LR
    R[Request] --> MW{Middleware}
    MW -->|perusahaan di session<br/>dan pengguna anggotanya| OK[request.company diisi]
    MW -->|bukan anggota atau<br/>session kosong| F[Pakai keanggotaan<br/>pertama pengguna]
    F --> OK
    OK --> Q["Model.objects.for_company(request.company)"]
```

---

## 8. Hak akses per peran

| Area | Isi | Owner | Admin | Finance | Manajer |
| --- | --- | --- | --- | --- | --- |
| `dashboard` | Dashboard | Ya | Ya | Ya | Ya |
| `transactions` | Ubah master data, stok awal, buat dan posting faktur | Ya | Ya | - | - |
| `imports` | Impor Excel/CSV | Ya | Ya | Ya | - |
| `finance` | Jurnal, neraca saldo, catat pembayaran | Ya | - | Ya | Ya |
| `analytics` | Segmentasi pelanggan | Ya | - | Ya | Ya |
| `settings` | Pengaturan perusahaan | Ya | - | - | - |

Semua anggota tetap bisa melihat daftar master data, stok, dan faktur.

---

## 9. Peta halaman

| URL | Halaman |
| --- | --- |
| `/` | Dashboard, atau langkah awal jika belum ada penjualan |
| `/daftar/` | Daftar akun |
| `/akun/login/` | Masuk |
| `/perusahaan/baru/` | Buat perusahaan |
| `/perusahaan/<id>/aktifkan/` | Pindah perusahaan aktif |
| `/master/<jenis>/` | Daftar master data (produk, pelanggan, dan lainnya) |
| `/master/<jenis>/baru/` | Tambah master data |
| `/impor/` | Impor langkah 1: unggah |
| `/impor/<id>/kolom/` | Impor langkah 2: petakan kolom |
| `/impor/<id>/periksa/` | Impor langkah 3: periksa |
| `/penjualan/` | Daftar faktur |
| `/penjualan/baru/` | Buat faktur |
| `/penjualan/<id>/` | Detail faktur, posting, dan pembayaran |
| `/stok/` | Saldo stok |
| `/stok/mutasi/` | Mutasi stok |
| `/stok/stok-awal/` | Catat stok awal |
| `/jurnal/` | Jurnal umum |
| `/jurnal/neraca-saldo/` | Neraca saldo |
| `/analitik/segmentasi/` | Segmentasi pelanggan |
| `/admin/` | Panel admin Django |

---

## 10. Aturan akuntansi

### Bagan akun standar

Akun dibuat otomatis untuk setiap perusahaan saat pertama dipakai.

| Kode | Nama | Jenis |
| --- | --- | --- |
| 1101 | Kas | Aset |
| 1102 | Bank | Aset |
| 1201 | Piutang usaha | Aset |
| 1301 | Persediaan barang | Aset |
| 2101 | Utang usaha | Kewajiban |
| 3101 | Modal / saldo awal | Ekuitas |
| 4101 | Penjualan | Pendapatan |
| 5101 | Harga pokok penjualan | Beban |
| 6101 | Beban operasional | Beban |

### Jurnal otomatis

| Kejadian | Debit | Kredit |
| --- | --- | --- |
| Stok awal | Persediaan | Modal / saldo awal |
| Posting faktur | Piutang usaha (total faktur) | Penjualan (total faktur) |
| Posting faktur | Harga pokok penjualan (qty × harga pokok rata-rata) | Persediaan |
| Pembayaran | Kas atau Bank | Piutang usaha |

### Harga pokok rata-rata

Saat barang masuk:

```
harga pokok baru = (qty lama × harga lama + qty masuk × harga masuk) / (qty lama + qty masuk)
```

Saat barang keluar, harga pokok tidak berubah. HPP per baris faktur = qty × harga pokok rata-rata saat posting.

### Penomoran

| Dokumen | Format | Contoh |
| --- | --- | --- |
| Faktur | `INV-yymm-0001` | `INV-2612-0001` |
| Jurnal | `JU-yymm-00001` | `JU-2612-00003` |

Nomor berurutan per perusahaan.

---

## 11. Skema database

### 11.1 Diagram relasi (ERD)

Kolom `company_id`, `created_at`, `updated_at`, dan `created_by_id` ada di semua tabel yang mewarisi `TenantModel`. Kolom itu tidak diulang di diagram agar tetap terbaca.

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : punya
    COMPANY ||--o{ MEMBERSHIP : punya
    COMPANY ||--o{ AUDIT_LOG : mencatat
    COMPANY ||--o{ PRODUCT : memiliki
    COMPANY ||--o{ CUSTOMER : memiliki
    COMPANY ||--o{ WAREHOUSE : memiliki

    CATEGORY |o--o{ PRODUCT : mengelompokkan
    PRODUCT ||--o{ STOCK_BALANCE : "saldo di"
    WAREHOUSE ||--o{ STOCK_BALANCE : menyimpan
    PRODUCT ||--o{ STOCK_MOVEMENT : bergerak
    WAREHOUSE ||--o{ STOCK_MOVEMENT : mencatat

    CUSTOMER ||--o{ SALES_INVOICE : menerima
    WAREHOUSE ||--o{ SALES_INVOICE : "mengirim dari"
    SALES_INVOICE ||--|{ SALES_INVOICE_LINE : berisi
    PRODUCT ||--o{ SALES_INVOICE_LINE : dijual
    SALES_INVOICE ||--o{ CUSTOMER_PAYMENT : dibayar

    ACCOUNT ||--o{ JOURNAL_LINE : dipakai
    JOURNAL_ENTRY ||--|{ JOURNAL_LINE : berisi

    ANALYSIS_RUN ||--o{ CUSTOMER_SEGMENT : menghasilkan
    CUSTOMER ||--o{ CUSTOMER_SEGMENT : masuk

    COMPANY {
        bigint id PK
        varchar name
        varchar npwp
        text address
        varchar currency
        smallint fiscal_year_start
    }
    MEMBERSHIP {
        bigint id PK
        int user_id FK
        bigint company_id FK
        varchar role
    }
    PRODUCT {
        bigint id PK
        varchar sku
        varchar name
        bigint category_id FK
        varchar unit
        decimal cost_price
        decimal sell_price
        decimal min_stock
        bool is_active
    }
    CUSTOMER {
        bigint id PK
        varchar code
        varchar name
        varchar phone
        varchar email
        varchar city
        decimal credit_limit
    }
    WAREHOUSE {
        bigint id PK
        varchar code
        varchar name
    }
    STOCK_BALANCE {
        bigint id PK
        bigint product_id FK
        bigint warehouse_id FK
        decimal qty_on_hand
        decimal avg_cost
    }
    STOCK_MOVEMENT {
        bigint id PK
        bigint product_id FK
        bigint warehouse_id FK
        date date
        decimal qty_in
        decimal qty_out
        decimal unit_cost
        varchar source_type
        bigint source_id
    }
    SALES_INVOICE {
        bigint id PK
        varchar number
        date date
        date due_date
        bigint customer_id FK
        bigint warehouse_id FK
        varchar status
        decimal total
        decimal paid_amount
    }
    SALES_INVOICE_LINE {
        bigint id PK
        bigint invoice_id FK
        bigint product_id FK
        decimal qty
        decimal unit_price
        decimal discount_pct
        decimal cost_at_sale
    }
    CUSTOMER_PAYMENT {
        bigint id PK
        bigint invoice_id FK
        date date
        decimal amount
        varchar method
    }
    ACCOUNT {
        bigint id PK
        varchar code
        varchar name
        varchar type
    }
    JOURNAL_ENTRY {
        bigint id PK
        date date
        varchar number
        varchar description
        varchar source_type
        bigint source_id
    }
    JOURNAL_LINE {
        bigint id PK
        bigint entry_id FK
        bigint account_id FK
        decimal debit
        decimal credit
    }
    ANALYSIS_RUN {
        bigint id PK
        varchar kind
        varchar status
        json params
        json result
        smallint step
    }
    CUSTOMER_SEGMENT {
        bigint id PK
        bigint run_id FK
        bigint customer_id FK
        varchar segment
        int recency_days
        int frequency
        decimal monetary
    }
```

Tabel `category`, `supplier`, dan `import_job` tidak digambar relasinya ke perusahaan agar diagram tidak terlalu padat. Ketiganya juga mewarisi `TenantModel`.

### 11.2 Kolom bersama dari `TenantModel`

| Kolom | Tipe | Keterangan |
| --- | --- | --- |
| `company_id` | FK ke `core_company` | Pemilik data. Hapus perusahaan = hapus datanya |
| `created_at` | datetime | Diisi otomatis saat dibuat |
| `updated_at` | datetime | Diisi otomatis saat diubah |
| `created_by_id` | FK ke `auth_user`, boleh kosong | Pembuat data |

### 11.3 Daftar tabel

Nama tabel di database mengikuti pola `<app>_<model>`, misalnya `sales_salesinvoice`. Tipe angka:

- **Uang**: desimal 18 digit, 2 di belakang koma.
- **Qty**: desimal 14 digit, 3 di belakang koma.

#### Inti (`core`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `core_company` | `name`, `npwp`, `address`, `currency` (bawaan IDR), `fiscal_year_start` (bawaan 1) | - |
| `core_membership` | `user_id`, `company_id`, `role` (owner, manager, finance, admin) | Unik per (`user`, `company`) |
| `core_auditlog` | `company_id`, `user_id`, `action`, `object_type`, `object_id`, `changes` (JSON) | Belum diisi oleh kode |

#### Master (`master`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `master_category` | `name` | Unik per (`company`, `name`) |
| `master_product` | `sku`, `name`, `category_id`, `unit` (bawaan pcs), `cost_price`, `sell_price`, `min_stock`, `is_active` | Unik per (`company`, `sku`). Kategori dihapus = kolom jadi kosong |
| `master_customer` | `code`, `name`, `phone`, `email`, `city`, `credit_limit` | Unik per (`company`, `code`) |
| `master_supplier` | `code`, `name`, `phone`, `email`, `payment_terms_days` (bawaan 30) | Unik per (`company`, `code`) |
| `master_warehouse` | `code`, `name`, `address` | Unik per (`company`, `code`) |

#### Stok (`inventory`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `inventory_stockmovement` | `product_id`, `warehouse_id`, `date`, `qty_in`, `qty_out`, `unit_cost`, `source_type`, `source_id`, `note` | Produk dan gudang tidak bisa dihapus selama punya mutasi |
| `inventory_stockbalance` | `product_id`, `warehouse_id`, `qty_on_hand`, `avg_cost` | Unik per (`product`, `warehouse`). Nilai = qty × harga rata-rata |

#### Penjualan (`sales`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `sales_salesinvoice` | `number`, `date`, `due_date`, `customer_id`, `warehouse_id`, `status` (draft, posted, paid), `total`, `paid_amount`, `notes`, `posted_at` | Nomor kosong selama draft. Sisa tagihan = `total` − `paid_amount` |
| `sales_salesinvoiceline` | `invoice_id`, `product_id`, `qty`, `unit_price`, `discount_pct`, `cost_at_sale` | Jumlah baris = qty × harga − diskon. `cost_at_sale` diisi saat posting |
| `sales_customerpayment` | `invoice_id`, `date`, `amount`, `method` (1101 Kas, 1102 Bank) | Nilai `method` sama dengan kode akun tujuan |

#### Akuntansi (`accounting`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `accounting_account` | `code`, `name`, `type` (asset, liability, equity, income, expense) | Unik per (`company`, `code`) |
| `accounting_journalentry` | `date`, `number`, `description`, `source_type`, `source_id` | `source_*` menunjuk dokumen asal, misalnya faktur |
| `accounting_journalline` | `entry_id`, `account_id`, `debit`, `credit` | Akun tidak bisa dihapus selama dipakai jurnal |

#### Impor (`imports`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `imports_importjob` | `target` (products, customers), `file`, `original_name`, `columns`, `mapping`, `status` (uploaded, validated, done), `total_rows`, `valid_rows`, `errors`, `created_count`, `updated_count` | File disimpan di `media/imports/<tahun>/<bulan>/` |

#### Analitik (`analytics`)

| Tabel | Kolom penting | Aturan |
| --- | --- | --- |
| `analytics_analysisrun` | `kind` (segmentation), `status` (queued, running, done, failed), `params`, `result`, `error`, `step`, `started_at`, `finished_at` | Satu baris per kali analisis |
| `analytics_customersegment` | `run_id`, `customer_id`, `segment`, `recency_days`, `frequency`, `monetary`, `first_purchase`, `last_purchase` | Indeks pada (`run`, `segment`) |

---

## 12. Status dan pekerjaan berikutnya

### Sudah diverifikasi

- 59 tes otomatis lulus.
- Simulasi menyeluruh dari daftar akun sampai faktur lunas berhasil. Hasilnya ada di [SIMULASI.md](SIMULASI.md).
- Tiga temuan keamanan sudah diperbaiki. Rinciannya ada di [CEK-KEAMANAN.md](CEK-KEAMANAN.md).

### Masalah yang diketahui

| Masalah | Dampak |
| --- | --- |
| Form faktur baru tidak mengisi otomatis tanggal, jatuh tempo, dan gudang | Pengguna harus mengisi manual |
| Nomor faktur bisa bentrok di PostgreSQL jika dua faktur diposting bersamaan | Nomor ganda pada beban tinggi |
| `seed_demo` memakai password yang diketahui umum | Berbahaya jika dijalankan di server produksi |
| `AuditLog` belum diisi | Belum ada jejak siapa mengubah apa |

### Pengembangan berikutnya

1. Transaksi pembelian dan utang usaha.
2. Laporan laba rugi dan neraca.
3. Retur dan pembatalan faktur.
4. Forecast penjualan dan analisis regresi.
5. Halaman pengaturan perusahaan dan undangan anggota.
