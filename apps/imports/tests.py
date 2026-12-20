import io
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook

from apps.core.models import Company, Membership, Role
from apps.master.models import Category, Customer, Product

from .importers import IMPORTERS, RowError, parse_number
from .models import ImportJob

User = get_user_model()
MEDIA = tempfile.mkdtemp()


def xlsx(rows) -> bytes:
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class ParseNumberTests(SimpleTestCase):
    def test_indonesian_and_excel_formats(self):
        cases = {"65.000": "65000", "1.234.567": "1234567", "1.234,50": "1234.50", "Rp 12.500": "12500",
                 "65000.0": "65000.0", "2,5": "2.5", "1,234,567": "1234567", "12.5": "12.5"}
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_number(raw), Decimal(expected))

    def test_rejects_text(self):
        with self.assertRaises(RowError):
            parse_number("dua ribu")

    def test_guess_mapping_from_common_indonesian_headers(self):
        cols = ["Kode Barang", "Nama Barang", "Harga Satuan", "Kategori", "Catatan"]
        mapping = IMPORTERS["products"].guess_mapping(cols)
        self.assertEqual(mapping, {"sku": "Kode Barang", "name": "Nama Barang", "category": "Kategori",
                                   "sell_price": "Harga Satuan"})


@override_settings(MEDIA_ROOT=MEDIA)
class ImportFlowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.company = Company.objects.create(name="A")
        self.user = User.objects.create_user("admin", password="x")
        Membership.objects.create(user=self.user, company=self.company, role=Role.ADMIN)
        self.client.force_login(self.user)

    def upload(self, rows, name="produk.xlsx", target="products"):
        f = SimpleUploadedFile(name, xlsx(rows))
        return self.client.post(reverse("imports:upload"), {"target": target, "file": f})

    def test_full_product_import_with_bad_rows_and_upsert(self):
        Product.objects.create(company=self.company, sku="TOPI", name="Nama lama", sell_price=1)
        resp = self.upload([
            ["Kode Barang", "Nama Barang", "Kategori", "Harga Satuan"],
            ["KAOS-L", "Kaos Polos L", "Kaos", "65.000"],
            ["TOPI", "Topi Baseball Navy", "Aksesoris", "45000"],
            ["", "Tanpa kode", "Kaos", "10.000"],
            ["CHINO", "Celana Chino", "Celana", "seratus"],
            ["KAOS-L", "Kaos dobel", "Kaos", "1"],
        ])
        job = ImportJob.objects.get()
        self.assertRedirects(resp, reverse("imports:mapping", args=[job.pk]))
        self.assertEqual(job.mapping["sku"], "Kode Barang")

        resp = self.client.post(reverse("imports:mapping", args=[job.pk]), job.mapping)
        self.assertRedirects(resp, reverse("imports:review", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual((job.total_rows, job.valid_rows), (5, 2))
        self.assertEqual([e["row"] for e in job.errors], [4, 5, 6])

        self.client.post(reverse("imports:commit", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual((job.created_count, job.updated_count), (1, 1))
        topi = Product.objects.get(sku="TOPI")
        self.assertEqual(topi.name, "Topi Baseball Navy")
        self.assertEqual(Product.objects.get(sku="KAOS-L").sell_price, Decimal("65000"))
        self.assertEqual(Category.objects.filter(company=self.company).count(), 2)

        # Menyimpan dua kali tidak menggandakan data.
        self.client.post(reverse("imports:commit", args=[job.pk]))
        self.assertEqual(Product.objects.count(), 2)

    def test_customer_csv_import(self):
        csv = "Kode Pelanggan;Nama Customer;No HP;Kota\nC001;CV Maju Jaya;0812;Pekanbaru\n".encode()
        self.client.post(reverse("imports:upload"),
                         {"target": "customers", "file": SimpleUploadedFile("pelanggan.csv", csv)})
        job = ImportJob.objects.get()
        self.client.post(reverse("imports:mapping", args=[job.pk]), job.mapping)
        self.client.post(reverse("imports:commit", args=[job.pk]))
        c = Customer.objects.get(code="C001")
        self.assertEqual((c.name, c.phone, c.city, c.company), ("CV Maju Jaya", "0812", "Pekanbaru", self.company))

    def test_missing_required_mapping_is_reported(self):
        self.upload([["Nama Barang"], ["Kaos"]])
        job = ImportJob.objects.get()
        resp = self.client.post(reverse("imports:mapping", args=[job.pk]), {"name": "Nama Barang"}, follow=True)
        self.assertContains(resp, "Pilih kolom untuk: SKU.")

    def test_unsupported_file_type_rejected(self):
        resp = self.client.post(reverse("imports:upload"),
                                {"target": "products", "file": SimpleUploadedFile("a.pdf", b"%PDF")})
        self.assertContains(resp, "Format file harus .xlsx atau .csv.")
        self.assertFalse(ImportJob.objects.exists())

    def test_file_over_size_limit_is_rejected_before_saving(self):
        with mock.patch("apps.imports.views.MAX_UPLOAD_BYTES", 10):
            resp = self.upload([["SKU", "Nama"], ["A", "Kaos"]])
        self.assertContains(resp, "Ukuran file maksimal")
        self.assertFalse(ImportJob.objects.exists())

    def test_unreadable_file_is_removed_from_disk(self):
        resp = self.client.post(reverse("imports:upload"),
                                {"target": "products", "file": SimpleUploadedFile("rusak.xlsx", b"bukan excel")})
        self.assertContains(resp, "File tidak bisa dibaca")
        self.assertFalse(ImportJob.objects.exists())
        leftovers = [p.name for p in Path(MEDIA).rglob("rusak*")]
        self.assertEqual(leftovers, [])

    def test_jobs_of_other_company_are_hidden(self):
        other = Company.objects.create(name="B")
        job = ImportJob.objects.create(company=other, target="products", original_name="x.xlsx")
        self.assertEqual(self.client.get(reverse("imports:review", args=[job.pk])).status_code, 404)

    def test_manager_cannot_import(self):
        mgr = User.objects.create_user("mgr")
        Membership.objects.create(user=mgr, company=self.company, role=Role.MANAGER)
        self.client.force_login(mgr)
        self.assertEqual(self.client.get(reverse("imports:upload")).status_code, 403)
