# Panduan Kode ERP GACOR, Baris per Baris

Folder ini menjelaskan **seluruh kode** proyek, dari pengaturan, setiap app di `apps/`, sampai tampilan (template HTML dan CSS). Kode asli dikutip, lalu dijelaskan bagian per bagian.

## Urutan baca

Baca berurutan. Setiap bab memakai konsep dari bab sebelumnya.

| No | File | Isi | Kode yang dibahas |
| --- | --- | --- | --- |
| 0 | [00-dasar.md](00-dasar.md) | Bekal Python dan Django sebelum membaca kode | - |
| 1 | [01-config.md](01-config.md) | Pengaturan proyek, alamat URL utama, Docker | `config/`, `manage.py`, `docker-compose.yml` |
| 2 | [02-core.md](02-core.md) | Perusahaan, pengguna, peran, hak akses, data demo | `apps/core/` |
| 3 | [03-master.md](03-master.md) | Produk, pelanggan, supplier, gudang | `apps/master/` |
| 4 | [04-inventory.md](04-inventory.md) | Stok dan harga pokok rata-rata | `apps/inventory/` |
| 5 | [05-accounting.md](05-accounting.md) | Bagan akun dan jurnal | `apps/accounting/` |
| 6 | [06-sales.md](06-sales.md) | Faktur, posting, pembayaran | `apps/sales/` |
| 7 | [07-imports.md](07-imports.md) | Impor Excel/CSV 3 langkah | `apps/imports/` |
| 8 | [08-analytics.md](08-analytics.md) | Dashboard KPI, segmentasi RFM + K-Means, grafik | `apps/analytics/` |
| 9 | [09-tampilan.md](09-tampilan.md) | Bahasa template Django, HTMX, semua halaman | `templates/` |
| 10 | [10-css.md](10-css.md) | Gaya tampilan | `static/css/app.css` |

Urutan app di atas mengikuti **ketergantungan**: `master` memakai `core`, `inventory` memakai `master` dan `accounting`, `sales` memakai semuanya, dan `analytics` membaca hasil `sales`.

```
core  <-  master  <-  inventory  <-  sales  <-  analytics
                          |            |
                          v            v
                       accounting  <---+
imports -> master
```

Tanda panah berarti "memakai". Contoh: `sales -> accounting` artinya kode sales memanggil kode accounting untuk membuat jurnal.

## Cara memakai panduan ini

1. Buka file kode aslinya di VS Code, berdampingan dengan dokumen ini.
2. Baca penjelasan satu bagian, lalu cocokkan dengan kodenya.
3. Coba sendiri di `python manage.py shell` atau di browser (`python manage.py runserver`, login `owner` / `demo12345` setelah `python manage.py seed_demo`).
4. Kerjakan latihan di [../BELAJAR-MEMBACA-KODE.md](../BELAJAR-MEMBACA-KODE.md).

## Dokumen lain

- [../PENJELASAN-KODE.md](../PENJELASAN-KODE.md): ringkasan semua file dalam bentuk tabel.
- [../CEK-KEAMANAN.md](../CEK-KEAMANAN.md): hasil pemeriksaan keamanan.
- [../BELAJAR-MEMBACA-KODE.md](../BELAJAR-MEMBACA-KODE.md): tiga perbaikan keamanan, cara membaca kode, dan latihan.
