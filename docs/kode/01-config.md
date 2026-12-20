# Bab 1: Pengaturan Proyek

File yang dibahas:
- [manage.py](../../manage.py)
- [config/settings.py](../../config/settings.py)
- [config/urls.py](../../config/urls.py)
- [config/wsgi.py](../../config/wsgi.py), [config/asgi.py](../../config/asgi.py)
- [docker-compose.yml](../../docker-compose.yml)
- [requirements.txt](../../requirements.txt), [.env.example](../../.env.example)

---

## manage.py: pintu masuk semua perintah

```python
def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("Couldn't import Django. ...") from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

| Baris | Arti |
| --- | --- |
| `os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")` | Beri tahu Django bahwa pengaturannya ada di `config/settings.py`. `setdefault` artinya hanya diisi kalau belum ada |
| `try: from django... import ...` | Coba muat Django |
| `except ImportError` | Kalau Django belum terpasang (biasanya lupa `activate` venv), tampilkan pesan yang jelas |
| `execute_from_command_line(sys.argv)` | Jalankan perintah yang diketik. `sys.argv` berisi kata-kata di terminal, misalnya `["manage.py", "runserver"]` |
| `if __name__ == "__main__":` | Hanya jalan kalau file ini dijalankan langsung, bukan di-import |

File ini dibuat otomatis oleh Django dan tidak perlu diubah.

---

## config/settings.py: semua pengaturan

### Membaca .env

```python
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
```

- `__file__` adalah path file ini: `d:\erp\erp-gacor\config\settings.py`.
- `.resolve()` mengubahnya menjadi path lengkap.
- `.parent` naik satu folder (ke `config`), `.parent` sekali lagi naik ke `erp-gacor`. Jadi `BASE_DIR` = folder utama proyek.
- `BASE_DIR / ".env"` menggabungkan path: `d:\erp\erp-gacor\.env`. Operator `/` pada `Path` artinya menyambung path.
- `load_dotenv(...)` membaca isi `.env` (baris `NAMA=nilai`) dan memasukkannya ke environment. Variabel yang sudah ada di environment **tidak ditimpa**.

### env_bool: membaca nilai benar/salah

```python
def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}
```

Dibaca dari dalam ke luar:
1. `str(default)` mengubah `False` menjadi teks `"False"`.
2. `os.environ.get(name, ...)` mengambil variabel. Kalau tidak ada, pakai teks tadi.
3. `.lower()` mengubah ke huruf kecil: `"TRUE"` menjadi `"true"`.
4. `in {...}` mengecek apakah termasuk salah satu dari `"1"`, `"true"`, `"yes"`, `"on"`.

Jadi `DEBUG=True`, `DEBUG=1`, dan `DEBUG=yes` semuanya dianggap benar.

### DEBUG dan SECRET_KEY

```python
DEBUG = env_bool("DEBUG", False)
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY wajib diisi di production. Lihat .env.example.")
    SECRET_KEY = "dev-only-ganti-di-production"
```

- `DEBUG` menyala hanya kalau diisi sendiri. Saat menyala, halaman error menampilkan detail kode untuk membantu developer. Di server ini berbahaya.
- `SECRET_KEY` dipakai Django untuk menandatangani cookie session dan token. Kalau orang lain tahu kuncinya, ia bisa memalsukan login.
- Kalau `SECRET_KEY` kosong di server (bukan mode debug), aplikasi menolak start. Di laptop (mode debug) boleh memakai kunci cadangan.

Penjelasan lengkap perubahan ini ada di [../BELAJAR-MEMBACA-KODE.md](../BELAJAR-MEMBACA-KODE.md).

### Host yang diizinkan

```python
ALLOWED_HOSTS = [h for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o]
```

- `"localhost,127.0.0.1".split(",")` memecah teks menjadi `["localhost", "127.0.0.1"]`.
- `if h` membuang teks kosong. Contoh: `"".split(",")` menghasilkan `[""]`, lalu disaring menjadi `[]`.
- `ALLOWED_HOSTS` adalah daftar nama domain yang boleh mengakses aplikasi. Request ke domain lain ditolak.
- `CSRF_TRUSTED_ORIGINS` adalah daftar alamat HTTPS yang boleh mengirim form, dibutuhkan di server.

### Daftar app

```python
INSTALLED_APPS = [
    "django.contrib.admin",        # panel /admin/
    "django.contrib.auth",         # user, login, password
    "django.contrib.contenttypes", # dibutuhkan admin dan auth
    "django.contrib.sessions",     # session (ingat siapa yang login)
    "django.contrib.messages",     # notifikasi "Faktur disimpan."
    "django.contrib.staticfiles",  # melayani CSS/JS
    "django.contrib.humanize",     # filter template intcomma (1000000 -> 1,000,000)
    "django_htmx",                 # request.htmx
    "django_rq",                   # antrean tugas latar belakang
    "apps.core",
    "apps.master",
    "apps.imports",
    "apps.accounting",
    "apps.inventory",
    "apps.sales",
    "apps.analytics",
]
```

Django hanya mengenali model, template, dan perintah dari app yang terdaftar di sini.

### Middleware

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",          # header keamanan, redirect HTTPS
    "whitenoise.middleware.WhiteNoiseMiddleware",             # melayani file static di production
    "django.contrib.sessions.middleware.SessionMiddleware",   # mengisi request.session
    "django.middleware.common.CommonMiddleware",              # merapikan URL (garis miring di akhir)
    "django.middleware.csrf.CsrfViewMiddleware",              # menolak POST tanpa token CSRF
    "django.contrib.auth.middleware.AuthenticationMiddleware",# mengisi request.user
    "django.contrib.messages.middleware.MessageMiddleware",   # notifikasi
    "django.middleware.clickjacking.XFrameOptionsMiddleware", # melarang halaman dimuat di iframe situs lain
    "django_htmx.middleware.HtmxMiddleware",                  # mengisi request.htmx
    "apps.core.middleware.CurrentCompanyMiddleware",          # mengisi request.company
]
```

**Urutannya penting.** Setiap request melewati daftar ini dari atas ke bawah. `CurrentCompanyMiddleware` ada di paling bawah karena ia butuh `request.user` (dari `AuthenticationMiddleware`) dan `request.session` (dari `SessionMiddleware`).

### Template

```python
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.current_company",
            ],
        },
    },
]
```

- `DIRS`: template dicari di folder `templates/` proyek.
- `APP_DIRS: True`: juga dicari di `templates/` milik tiap app (dipakai panel admin bawaan Django).
- `context_processors`: data yang otomatis tersedia di semua template:
  - `request` (misalnya untuk `request.path`)
  - `user` dan `perms`
  - `messages`
  - `company`, `membership`, `nav_access` (dari app core)

### Database

```python
DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}
```

- `os.environ.get("DATABASE_URL") or ...`: kalau `DATABASE_URL` kosong atau tidak ada, pakai nilai sesudah `or`.
- Nilai sesudahnya adalah alamat SQLite: file `db.sqlite3` di folder proyek.
- `dj_database_url.parse(...)` mengubah alamat seperti `postgres://gacor:gacor@localhost:5432/gacor` menjadi pengaturan database yang dipahami Django (jenis, user, password, host, port, nama database).
- `conn_max_age=60`: koneksi ke database dipakai ulang hingga 60 detik, supaya tidak membuka koneksi baru setiap request.

### Validasi password

```python
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "...UserAttributeSimilarityValidator"},  # tidak boleh mirip username/email
    {"NAME": "...MinimumLengthValidator"},            # minimal 8 karakter
    {"NAME": "...CommonPasswordValidator"},           # bukan password umum ("password123")
    {"NAME": "...NumericPasswordValidator"},          # tidak boleh angka semua
]
```

### Bahasa dan waktu

```python
LANGUAGE_CODE = "id"           # pesan bawaan Django dalam bahasa Indonesia
TIME_ZONE = "Asia/Jakarta"     # zona waktu tampilan (WIB)
USE_I18N = True                # aktifkan terjemahan
USE_TZ = True                  # simpan waktu di database dalam UTC, tampilkan dalam WIB
USE_THOUSAND_SEPARATOR = True  # angka di template diberi pemisah ribuan
```

### File static dan media

```python
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
```

| Istilah | Arti |
| --- | --- |
| **Static** | File yang ditulis developer: CSS, JavaScript, gambar logo |
| `STATICFILES_DIRS` | Lokasi file static saat development |
| `STATIC_ROOT` | Folder tujuan `collectstatic`, yaitu tempat semua file static dikumpulkan untuk server production |
| **Media** | File yang diunggah pengguna. Di proyek ini: file Excel impor, di `media/imports/tahun/bulan/` |

### Lain-lain

```python
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"   # kolom id memakai bilangan besar (64-bit)

LOGIN_URL = "login"                 # tujuan kalau belum login
LOGIN_REDIRECT_URL = "core:home"    # tujuan setelah login berhasil
LOGOUT_REDIRECT_URL = "login"       # tujuan setelah keluar
```

### Antrean analisis

```python
ANALYTICS_ASYNC = bool(os.environ.get("REDIS_URL"))
RQ_QUEUES = {
    "default": {"URL": os.environ.get("REDIS_URL") or "redis://localhost:6379/0", "DEFAULT_TIMEOUT": 600},
}
```

- `bool(...)`: teks berisi menjadi `True`, kosong atau `None` menjadi `False`.
- `ANALYTICS_ASYNC = True` artinya analisis segmentasi dimasukkan ke antrean Redis dan dikerjakan proses terpisah (`python manage.py rqworker default`). Kalau `False`, analisis langsung dikerjakan saat tombol ditekan.
- `DEFAULT_TIMEOUT: 600`: satu tugas dihentikan paksa kalau lebih dari 600 detik (10 menit).

### Pengaturan production

```python
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
```

| Pengaturan | Arti |
| --- | --- |
| `SECURE_PROXY_SSL_HEADER` | Di server, aplikasi biasanya berada di belakang proxy (Nginx, Cloudflare). Proxy memberi tahu lewat header ini bahwa koneksi aslinya HTTPS |
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | Cookie hanya dikirim lewat HTTPS |
| `SECURE_SSL_REDIRECT` | Alamat `http://` dialihkan ke `https://` |

---

## config/urls.py: peta alamat utama

```python
urlpatterns = [
    path("admin/", admin.site.urls),
    path("akun/", include("django.contrib.auth.urls")),
    path("master/", include("apps.master.urls")),
    path("impor/", include("apps.imports.urls")),
    path("penjualan/", include("apps.sales.urls")),
    path("stok/", include("apps.inventory.urls")),
    path("jurnal/", include("apps.accounting.urls")),
    path("analitik/", include("apps.analytics.urls")),
    path("", include("apps.core.urls")),
]
```

- `path("penjualan/", include("apps.sales.urls"))`: semua alamat berawalan `/penjualan/` diteruskan ke `apps/sales/urls.py`. Sisa alamatnya dicocokkan di sana.
- `include("django.contrib.auth.urls")` menyediakan halaman bawaan Django:
  - `/akun/login/`
  - `/akun/logout/`
  - `/akun/password_reset/`
  - dan halaman password lainnya
- `path("", ...)` paling akhir: alamat kosong (`/`) dan sisanya ke app core.

Django mencocokkan dari atas ke bawah dan berhenti di pola pertama yang cocok.

---

## config/wsgi.py dan asgi.py

```python
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()
```

- Server production seperti `gunicorn config.wsgi` mencari variabel `application` di file ini.
- WSGI adalah standar biasa (satu request satu proses).
- ASGI adalah standar untuk server asinkron.

Dibuat otomatis oleh Django dan tidak perlu diubah.

---

## docker-compose.yml: database dan Redis untuk development

```yaml
services:
  db:
    image: postgres:18
    environment:
      POSTGRES_DB: gacor
      POSTGRES_USER: gacor
      POSTGRES_PASSWORD: gacor
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
  redis:
    image: redis:8
    ports:
      - "6379:6379"
volumes:
  pgdata:
```

| Bagian | Arti |
| --- | --- |
| `services:` | Daftar "mesin kecil" (container) yang dijalankan |
| `image: postgres:18` | Pakai PostgreSQL versi 18 dari Docker Hub |
| `environment:` | Nama database, user, dan password yang dibuat saat pertama jalan. Cocok dengan contoh `DATABASE_URL=postgres://gacor:gacor@localhost:5432/gacor` |
| `ports: "5432:5432"` | Port 5432 di laptop diteruskan ke port 5432 di container |
| `volumes: pgdata:...` | Data database disimpan di volume bernama `pgdata`, supaya tidak hilang saat container dimatikan |

Jalankan dengan `docker compose up -d`. Password `gacor` hanya untuk laptop.

---

## requirements.txt: daftar library

| Library | Dipakai untuk |
| --- | --- |
| `Django` | Kerangka aplikasi web |
| `psycopg[binary]` | Penghubung Python ke PostgreSQL |
| `django-htmx` | `request.htmx` |
| `dj-database-url` | Membaca `DATABASE_URL` |
| `python-dotenv` | Membaca file `.env` |
| `whitenoise` | Melayani CSS/JS di production |
| `openpyxl` | Membaca dan menulis file Excel |
| `pandas` | Mengolah tabel (impor, RFM) |
| `scikit-learn` | K-Means, StandardScaler, silhouette |
| `rq`, `django-rq` | Antrean tugas dengan Redis |
| `gunicorn` | Server production |

`numpy` tidak tertulis, tetapi ikut terpasang karena dibutuhkan pandas dan scikit-learn.

Pasang semua dengan `pip install -r requirements.txt`.

---

Lanjut ke [Bab 2: core](02-core.md).
