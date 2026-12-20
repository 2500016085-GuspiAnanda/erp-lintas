from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse

from apps.accounting import models as acc
from apps.accounting.models import Account, JournalEntry, JournalLine
from apps.core.models import Company, Membership, Role
from apps.inventory import services as stock
from apps.inventory.models import StockBalance, StockMovement
from apps.inventory.services import InsufficientStock
from apps.master.models import Customer, Product, Warehouse

from . import services
from .models import SalesInvoice, SalesInvoiceLine

User = get_user_model()
D = Decimal
TODAY = date(2026, 12, 17)


class SalesFlowBase(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Toko A")
        self.admin = User.objects.create_user("admin", password="x")
        Membership.objects.create(user=self.admin, company=self.company, role=Role.ADMIN)
        self.wh = Warehouse.objects.create(company=self.company, code="UTM", name="Gudang Utama")
        self.cust = Customer.objects.create(company=self.company, code="C1", name="Budi")
        self.kaos = Product.objects.create(company=self.company, sku="KAOS", name="Kaos", cost_price=40000,
                                           sell_price=65000, min_stock=5)
        stock.opening_stock(self.company, self.admin, product=self.kaos, warehouse=self.wh, qty=10,
                            unit_cost=40000, date=TODAY)

    def make_invoice(self, qty=3, price=65000, discount=0, company=None):
        company = company or self.company
        inv = SalesInvoice.objects.create(company=company, date=TODAY, due_date=TODAY, customer=self.cust,
                                          warehouse=self.wh)
        SalesInvoiceLine.objects.create(invoice=inv, product=self.kaos, qty=qty, unit_price=price,
                                        discount_pct=discount)
        return inv

    def balance(self, code):
        return Account.get(self.company, code).balance()

    def assert_books_balanced(self):
        totals = JournalLine.objects.filter(entry__company=self.company).aggregate(d=Sum("debit"), c=Sum("credit"))
        self.assertEqual(totals["d"], totals["c"])


class AverageCostTests(SalesFlowBase):
    def test_receive_recalculates_average_cost(self):
        stock.receive(self.company, self.admin, product=self.kaos, warehouse=self.wh, qty=10, unit_cost=46000,
                      date=TODAY, source_type="Test")
        bal = StockBalance.objects.get(product=self.kaos)
        self.assertEqual(bal.qty_on_hand, D("20"))
        self.assertEqual(bal.avg_cost, D("43000.00"))

    def test_opening_stock_journal(self):
        self.assertEqual(self.balance(acc.INVENTORY), D("400000"))
        self.assertEqual(self.balance(acc.OPENING_EQUITY), D("400000"))


class PostInvoiceTests(SalesFlowBase):
    def test_post_reduces_stock_and_creates_balanced_journal(self):
        inv = services.post_invoice(self.make_invoice(qty=3, discount=10), self.admin)
        self.assertEqual(inv.status, SalesInvoice.Status.POSTED)
        self.assertTrue(inv.number.startswith("INV-2612-"))
        self.assertEqual(inv.total, D("175500.00"))  # 3 x 65.000 - 10%
        self.assertEqual(StockBalance.objects.get(product=self.kaos).qty_on_hand, D("7"))
        self.assertEqual(inv.lines.get().cost_at_sale, D("40000.00"))
        self.assertEqual(self.balance(acc.RECEIVABLE), D("175500"))
        self.assertEqual(self.balance(acc.SALES), D("175500"))
        self.assertEqual(self.balance(acc.COGS), D("120000"))
        self.assertEqual(self.balance(acc.INVENTORY), D("280000"))
        self.assert_books_balanced()

    def test_insufficient_stock_rolls_back_everything(self):
        inv = self.make_invoice(qty=11)
        journals_before = JournalEntry.objects.count()
        with self.assertRaises(InsufficientStock):
            services.post_invoice(inv, self.admin)
        inv.refresh_from_db()
        self.assertEqual(inv.status, SalesInvoice.Status.DRAFT)
        self.assertEqual(StockBalance.objects.get(product=self.kaos).qty_on_hand, D("10"))
        self.assertEqual(StockMovement.objects.filter(source_type="SalesInvoice").count(), 0)
        self.assertEqual(JournalEntry.objects.count(), journals_before)

    def test_cannot_post_twice(self):
        inv = services.post_invoice(self.make_invoice(), self.admin)
        with self.assertRaises(services.InvoiceError):
            services.post_invoice(inv, self.admin)

    def test_numbers_are_sequential(self):
        a = services.post_invoice(self.make_invoice(qty=1), self.admin)
        b = services.post_invoice(self.make_invoice(qty=1), self.admin)
        self.assertEqual((a.number, b.number), ("INV-2612-0001", "INV-2612-0002"))

    def test_payment_in_full_marks_paid(self):
        inv = services.post_invoice(self.make_invoice(qty=2), self.admin)
        services.receive_payment(inv, self.admin, amount=D("100000"), date=TODAY, method=acc.BANK)
        inv.refresh_from_db()
        self.assertEqual(inv.status, SalesInvoice.Status.POSTED)
        services.receive_payment(inv, self.admin, amount=D("30000"), date=TODAY, method=acc.CASH)
        inv.refresh_from_db()
        self.assertEqual(inv.status, SalesInvoice.Status.PAID)
        self.assertEqual(self.balance(acc.RECEIVABLE), D("0"))
        self.assertEqual(self.balance(acc.BANK), D("100000"))
        self.assertEqual(self.balance(acc.CASH), D("30000"))
        self.assert_books_balanced()

    def test_overpayment_rejected(self):
        inv = services.post_invoice(self.make_invoice(qty=1), self.admin)
        with self.assertRaises(services.InvoiceError):
            services.receive_payment(inv, self.admin, amount=D("65001"), date=TODAY, method=acc.BANK)


class SalesViewTests(SalesFlowBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def form_data(self, **lines):
        data = {"customer": self.cust.pk, "date": "2026-12-17", "due_date": "2027-01-16", "warehouse": self.wh.pk,
                "notes": "", "lines-TOTAL_FORMS": "5", "lines-INITIAL_FORMS": "0",
                "lines-MIN_NUM_FORMS": "0", "lines-MAX_NUM_FORMS": "1000"}
        data.update(lines)
        return data

    def test_create_draft_uses_sell_price_when_empty(self):
        resp = self.client.post(reverse("sales:create"),
                                self.form_data(**{"lines-0-product": self.kaos.pk, "lines-0-qty": "2"}))
        inv = SalesInvoice.objects.get()
        self.assertRedirects(resp, reverse("sales:detail", args=[inv.pk]))
        self.assertEqual(inv.total, D("130000.00"))
        self.assertEqual(inv.status, SalesInvoice.Status.DRAFT)

    def test_empty_lines_rejected(self):
        resp = self.client.post(reverse("sales:create"), self.form_data())
        self.assertContains(resp, "Isi minimal satu baris produk.")

    def test_confirm_page_warns_on_short_stock_then_post(self):
        inv = self.make_invoice(qty=12)
        resp = self.client.get(reverse("sales:post", args=[inv.pk]))
        self.assertContains(resp, "Stok kurang")
        line = inv.lines.get()
        line.qty = 4
        line.save()
        resp = self.client.post(reverse("sales:post", args=[inv.pk]))
        self.assertRedirects(resp, reverse("sales:detail", args=[inv.pk]))
        inv.refresh_from_db()
        self.assertEqual(inv.status, SalesInvoice.Status.POSTED)

    def test_other_company_invoice_is_404(self):
        other = Company.objects.create(name="Toko B")
        inv = self.make_invoice(company=other)
        self.assertEqual(self.client.get(reverse("sales:detail", args=[inv.pk])).status_code, 404)

    def test_admin_cannot_record_payment_but_finance_can(self):
        inv = services.post_invoice(self.make_invoice(qty=1), self.admin)
        url = reverse("sales:payment", args=[inv.pk])
        data = {"amount": "65000", "date": "2026-12-18", "method": acc.BANK}
        self.assertEqual(self.client.post(url, data).status_code, 403)
        fin = User.objects.create_user("fin", password="x")
        Membership.objects.create(user=fin, company=self.company, role=Role.FINANCE)
        self.client.force_login(fin)
        self.client.post(url, data)
        inv.refresh_from_db()
        self.assertEqual(inv.status, SalesInvoice.Status.PAID)

    def test_manager_can_view_but_not_create(self):
        mgr = User.objects.create_user("mgr", password="x")
        Membership.objects.create(user=mgr, company=self.company, role=Role.MANAGER)
        self.client.force_login(mgr)
        self.assertEqual(self.client.get(reverse("sales:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("sales:create")).status_code, 403)

    def test_pages_render(self):
        inv = services.post_invoice(self.make_invoice(qty=1), self.admin)
        owner = User.objects.create_user("own", password="x")
        Membership.objects.create(user=owner, company=self.company, role=Role.OWNER)
        self.client.force_login(owner)
        for name, args in [("sales:list", []), ("sales:detail", [inv.pk]), ("inventory:list", []),
                           ("inventory:movements", []), ("inventory:opening", []),
                           ("accounting:journal", []), ("accounting:trial_balance", [])]:
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)
        self.assertContains(self.client.get(reverse("accounting:trial_balance")), "Seimbang")

    def test_opening_stock_view(self):
        resp = self.client.post(reverse("inventory:opening"), {"product": self.kaos.pk, "warehouse": self.wh.pk,
                                                               "qty": "5", "unit_cost": "", "date": "2026-12-17"})
        self.assertRedirects(resp, reverse("inventory:list"))
        self.assertEqual(StockBalance.objects.get(product=self.kaos).qty_on_hand, D("15"))
