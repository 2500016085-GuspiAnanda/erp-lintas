from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Company, Membership, Role

from .models import Product

User = get_user_model()


class MasterDataTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="A")
        self.other = Company.objects.create(name="B")
        self.user = User.objects.create_user("admin", password="x")
        Membership.objects.create(user=self.user, company=self.company, role=Role.ADMIN)
        self.client.force_login(self.user)

    def product_data(self, **kw):
        return {"sku": "KAOS-L", "name": "Kaos Polos L", "unit": "pcs", "cost_price": "40000",
                "sell_price": "65000", "min_stock": "60", "is_active": "on", **kw}

    def test_create_product_belongs_to_active_company(self):
        resp = self.client.post(reverse("master:create", args=["produk"]), self.product_data())
        self.assertRedirects(resp, reverse("master:list", args=["produk"]))
        product = Product.objects.get(sku="KAOS-L")
        self.assertEqual(product.company, self.company)
        self.assertEqual(product.created_by, self.user)

    def test_duplicate_sku_rejected_within_company_only(self):
        Product.objects.create(company=self.other, sku="KAOS-L", name="Milik B")
        self.client.post(reverse("master:create", args=["produk"]), self.product_data())
        resp = self.client.post(reverse("master:create", args=["produk"]), self.product_data(name="Dobel"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Sudah dipakai di perusahaan ini.")
        self.assertEqual(Product.objects.filter(company=self.company).count(), 1)

    def test_list_hides_other_companies_and_searches(self):
        Product.objects.create(company=self.company, sku="A1", name="Topi Navy")
        Product.objects.create(company=self.company, sku="A2", name="Kemeja Flanel")
        Product.objects.create(company=self.other, sku="B1", name="Topi Rahasia B")
        resp = self.client.get(reverse("master:list", args=["produk"]), {"q": "topi"})
        self.assertContains(resp, "Topi Navy")
        self.assertNotContains(resp, "Kemeja Flanel")
        self.assertNotContains(resp, "Topi Rahasia B")

    def test_htmx_search_returns_table_only(self):
        resp = self.client.get(reverse("master:list", args=["produk"]), {"q": "x"}, headers={"HX-Request": "true"})
        self.assertNotContains(resp, "<html")

    def test_cannot_edit_other_companys_record(self):
        theirs = Product.objects.create(company=self.other, sku="B1", name="Milik B")
        resp = self.client.get(reverse("master:edit", args=["produk", theirs.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_manager_can_view_but_not_edit(self):
        manager = User.objects.create_user("mgr", password="x")
        Membership.objects.create(user=manager, company=self.company, role=Role.MANAGER)
        self.client.force_login(manager)
        self.assertEqual(self.client.get(reverse("master:list", args=["produk"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("master:create", args=["produk"])).status_code, 403)

    def test_unknown_entity_is_404(self):
        self.assertEqual(self.client.get(reverse("master:list", args=["tidak-ada"])).status_code, 404)
