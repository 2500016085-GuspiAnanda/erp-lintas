# Simulasi: Daftar Akun sampai Transaksi

Simulasi dijalankan di server lokal (http://127.0.0.1:8000) dengan data uji berikut. Data ini hanya untuk laptop development.

## Akun uji

| Isian | Nilai |
| --- | --- |
| Username | `simulasi` |
| Email | `simulasi@contoh.test` |
| Password | `Gacor-Uji-2026` |
| Perusahaan | Toko Simulasi |
| Peran | Owner (otomatis, karena pembuat perusahaan) |

## Data master yang diisi

| Jenis | Isi |
| --- | --- |
| Gudang | `GDG1` Gudang Pusat |
| Produk | `SIM-KAOS` Kaos Simulasi, harga pokok 40.000, harga jual 75.000, stok minimum 5 |
| Produk | `SIM-TOPI` Topi Simulasi, harga pokok 25.000, harga jual 50.000, stok minimum 5 |
| Pelanggan | `PLG1` Budi Simulasi, Pekanbaru |

## Hasil

Simulasi selesai pada 18 Desember 2026. Semua angka sesuai perhitungan manual.

### Langkah dan hasil

| No | Langkah | Hasil di aplikasi |
| --- | --- | --- |
| 1 | Daftar akun `simulasi` dan buat perusahaan Toko Simulasi | Masuk sebagai Owner. Data master perusahaan lain tidak terlihat (kategori kosong). |
| 2 | Tambah gudang, 2 produk, 1 pelanggan | Tersimpan di Master data |
| 3 | Stok awal Kaos 20 pcs @ 40.000 dan Topi 10 pcs @ 25.000 | Nilai persediaan Rp 1.050.000 |
| 4 | Buat faktur: Kaos 3 × 75.000, Topi 2 × 50.000 diskon 10% | Draft, total Rp 315.000 |
| 5 | Posting faktur | Nomor `INV-2612-0001`, status Diposting |
| 6 | Bayar Rp 115.000 lewat Kas | Sisa tagihan Rp 200.000, status tetap Diposting |
| 7 | Bayar Rp 200.000 lewat Bank | Sisa Rp 0, status Lunas |

### Stok setelah penjualan

| Produk | Qty | Harga pokok rata-rata | Nilai |
| --- | --- | --- | --- |
| Kaos Simulasi | 17 pcs | 40.000 | 680.000 |
| Topi Simulasi | 8 pcs | 25.000 | 200.000 |
| Total | | | 880.000 |

### Jurnal yang dibuat otomatis

| Nomor | Keterangan | Debit | Kredit |
| --- | --- | --- | --- |
| JU-2612-00001 | Stok awal Kaos | Persediaan 800.000 | Modal / saldo awal 800.000 |
| JU-2612-00002 | Stok awal Topi | Persediaan 250.000 | Modal / saldo awal 250.000 |
| JU-2612-00003 | Penjualan INV-2612-0001 | Piutang 315.000, HPP 170.000 | Penjualan 315.000, Persediaan 170.000 |
| JU-2612-00004 | Pembayaran (Kas) | Kas 115.000 | Piutang 115.000 |
| JU-2612-00005 | Pembayaran (Bank) | Bank 200.000 | Piutang 200.000 |

Neraca saldo: total debit 1.365.000 dan total kredit 1.365.000, berstatus **Seimbang**.

### Dashboard

- Omzet bulan ini Rp 315 rb, dari 1 faktur.
- Laba kotor Rp 145 rb (315.000 − 170.000), margin 46,0%.
- Stok kritis 0 produk, piutang lewat 30 hari Rp 0.
- Produk terlaris: Kaos Simulasi 3 pcs, Topi Simulasi 2 pcs.

### Temuan

Form faktur baru tidak mengisi otomatis Tanggal, Jatuh tempo, dan Gudang, padahal kode di `apps/sales/forms.py` bermaksud mengisinya. Penyebab yang paling mungkin: `ModelForm` sudah mengisi `self.initial` dengan nilai `None` untuk ketiga kolom itu, sehingga `setdefault` tidak mengubah apa-apa. Selama belum diperbaiki, isi ketiga kolom itu secara manual.

## Latihan mandiri

Ulangi alur di atas sendiri dengan data baru supaya angkanya berbeda dari contoh. Saran:

1. Keluar dari akun, lalu daftar akun baru dengan perusahaan baru.
2. Buat 1 gudang, 2 produk, dan 1 pelanggan dengan kode sendiri.
3. Catat stok awal, lalu hitung dulu di kertas nilai persediaannya.
4. Buat faktur, hitung total dan HPP di kertas, lalu posting.
5. Bayar sebagian, lalu lunasi.
6. Cocokkan hasil hitungan kertas dengan halaman Stok, Jurnal, Neraca saldo, dan Dashboard.
7. Coba juga kasus gagal: buat faktur dengan qty lebih besar dari stok, lalu posting. Faktur harus ditolak dan stok tidak berubah.
