# ERP GACOR

ERP ringan dengan analitik bawaan (visualisasi, regresi, clustering, forecast) untuk bisnis retail dan small corporate. Admin, finance, dan manajer bekerja di satu aplikasi, tanpa file Excel terpisah.

Dokumen perencanaan:
- PRD MVP
- Arsitektur dan model data
- Prototipe UI

## Stack

Django 6.1, PostgreSQL, HTMX, pandas, scikit-learn, statsmodels, RQ + Redis.

## Menjalankan di laptop (Windows)

Butuh Python 3.12 atau lebih baru dan Git. Docker Desktop opsional (untuk PostgreSQL dan Redis).

```powershell
git clone https://github.com/<akun-anda>/erp-gacor.git
cd erp-gacor
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Cara tercepat mencoba: buka `.env`, kosongkan baris `DATABASE_URL=` dan `REDIS_URL=` (atau beri `#` di depannya) supaya memakai SQLite tanpa Redis. Untuk PostgreSQL, jalankan `docker compose up -d` dulu.

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Buka http://127.0.0.1:8000, klik **Daftar gratis**, lalu isi data perusahaan. Panel admin Django ada di http://127.0.0.1:8000/admin/.

Di macOS/Linux, ganti `.venv\Scripts\activate` dengan `source .venv/bin/activate` dan `copy` dengan `cp`.

## Tes

```powershell
python manage.py test apps
```

## Struktur

| Folder | Isi |
| --- | --- |
| `config/` | Pengaturan, URL utama |
| `apps/core/` | Perusahaan (tenant), keanggotaan dan peran, middleware perusahaan aktif, hak akses |
| `apps/master/` | Produk, kategori, pelanggan, supplier, gudang (daftar, cari, tambah, ubah) |
| `apps/imports/` | Impor Excel/CSV 3 langkah: unggah, petakan kolom (ditebak otomatis), periksa lalu simpan |
| `apps/sales/` | Faktur penjualan: draft, konfirmasi posting (cek stok), pembayaran pelanggan |
| `apps/inventory/` | Saldo stok per gudang (harga pokok rata-rata), mutasi, stok awal |
| `apps/accounting/` | Bagan akun standar, jurnal otomatis, neraca saldo |
| `apps/analytics/` | Dashboard KPI manajer, segmentasi pelanggan (RFM + K-Means) dengan ekspor Excel |
| `templates/` | HTML (Django template + HTMX) |
| `static/` | CSS, htmx |

Setiap tabel bisnis mewarisi `apps.core.models.TenantModel` dan selalu diambil lewat `Model.objects.for_company(request.company)` supaya data antar perusahaan tidak tercampur.

### Alur penjualan

1. Isi produk, pelanggan, dan gudang di Master data (atau impor dari Excel).
2. Catat stok awal di menu Stok.
3. Buat faktur (tersimpan sebagai draft), lalu Posting. Posting mengurangi stok, mencatat harga pokok per baris, dan membuat jurnal Piutang/Penjualan serta HPP/Persediaan dalam satu transaksi database. Kalau stok kurang, tidak ada yang berubah.
4. Finance mencatat pembayaran di halaman faktur. Faktur otomatis menjadi Lunas saat sisa tagihan 0.

### Data contoh

Supaya dashboard langsung terisi saat mencoba:

```powershell
python manage.py seed_demo
```

Perintah ini membuat perusahaan "Toko Contoh" dengan 40 produk, 150 pelanggan, dan sekitar 1.000 faktur selama 6 bulan. Login dengan `owner`, `manajer`, `finance`, atau `admin`, password `demo12345`. Pakai `--reset` untuk membuat ulang. Jangan jalankan di server produksi.

### Analisis di latar belakang (opsional)

Tanpa `REDIS_URL`, analisis dijalankan langsung saat tombol **Jalankan analisis** ditekan. Itu cukup untuk development dan data kecil.

Untuk data besar atau di server, isi `REDIS_URL` (misalnya Redis dari `docker compose up -d`) lalu jalankan worker di terminal terpisah:

```bash
python manage.py rqworker default
```

Halaman analitik menampilkan progres dan memuat ulang otomatis saat selesai. Catatan: worker RQ tidak jalan di Windows biasa. Di Windows pakai mode tanpa Redis, atau jalankan worker lewat WSL/Docker.
