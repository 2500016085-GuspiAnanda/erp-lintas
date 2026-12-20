"""Isi perusahaan contoh "Toko Contoh" dengan data 6 bulan supaya dashboard dan analitik bisa dicoba.

    python manage.py seed_demo            # buat (sekali saja)
    python manage.py seed_demo --reset    # hapus perusahaan contoh lalu buat ulang

Login: owner / manajer / finance / admin, semua dengan password "demo12345".
"""

import random
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.core.models import Company, Membership, Role
from apps.inventory import services as stock
from apps.master.models import Category, Customer, Product, Warehouse
from apps.sales import services as sales
from apps.sales.models import SalesInvoice, SalesInvoiceLine

DEMO_NAME = "Toko Contoh"
PASSWORD = "demo12345"
USERS = [("owner", Role.OWNER), ("manajer", Role.MANAGER), ("finance", Role.FINANCE), ("admin", Role.ADMIN)]

CATALOG = {
    "Kaos": [("Kaos Polos Hitam", 40000, 65000), ("Kaos Polos Putih", 38000, 62000), ("Kaos Oversize", 52000, 89000),
             ("Kaos Polo", 60000, 99000), ("Kaos Anak", 25000, 45000)],
    "Celana": [("Celana Chino Krem", 95000, 159000), ("Celana Jeans Slim", 120000, 199000),
               ("Celana Pendek Cargo", 70000, 119000), ("Jogger Abu", 80000, 135000)],
    "Kemeja": [("Kemeja Flanel", 85000, 145000), ("Kemeja Oxford Putih", 90000, 155000),
               ("Kemeja Batik Pria", 110000, 189000)],
    "Aksesoris": [("Topi Baseball Navy", 30000, 55000), ("Kaos Kaki 3 Pasang", 18000, 35000),
                  ("Tas Selempang", 75000, 129000), ("Ikat Pinggang Kulit", 60000, 99000)],
}
SIZES = ["M", "L", "XL"]
CITIES = ["Pekanbaru", "Batam", "Tanjungpinang", "Dumai", "Bengkalis", "Padang", "Medan"]
FIRST = ["Budi", "Sari", "Andi", "Dewi", "Rina", "Agus", "Fitri", "Hendra", "Lina", "Yusuf", "Maya", "Rizky", "Nur",
         "Bayu", "Wati", "Joko", "Indah", "Fajar", "Putri", "Dimas"]
LAST = ["Santoso", "Lestari", "Pratama", "Siregar", "Nasution", "Hidayat", "Wijaya", "Saputra", "Harahap",
        "Kurniawan"]
# Pola pelanggan: (porsi, kunjungan per bulan, rentang aktif dari-sampai dalam hari lalu, qty per baris)
PROFILES = [
    ("setia", 0.18, 3.0, (180, 0), (2, 6)),
    ("potensial", 0.35, 1.0, (150, 0), (1, 3)),
    ("berisiko", 0.27, 1.5, (180, 75), (1, 4)),
    ("baru", 0.20, 1.2, (30, 0), (1, 3)),
]


class Command(BaseCommand):
    help = "Buat perusahaan contoh dengan data penjualan 6 bulan."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Hapus perusahaan contoh dulu.")
        parser.add_argument("--customers", type=int, default=150)

    def handle(self, *args, reset=False, customers=150, **opts):
        existing = Company.objects.filter(name=DEMO_NAME)
        if existing.exists():
            if not reset:
                self.stdout.write("Perusahaan contoh sudah ada. Pakai --reset untuk membuat ulang.")
                return
            self._delete(existing.get())
        rng = random.Random(42)
        today = timezone.localdate()
        with transaction.atomic():
            company, owner = self._company()
            wh = Warehouse.objects.create(company=company, code="UTM", name="Gudang Utama")
            products = self._products(company, rng)
            custs = self._customers(company, rng, customers)
            plans = self._plan_invoices(custs, products, rng, today)
            self._opening_stock(company, owner, wh, products, plans, rng, today)
            n = self._post(company, owner, wh, plans, rng, today)
        self.stdout.write(self.style.SUCCESS(
            f"Selesai: {len(products)} produk, {len(custs)} pelanggan, {n} faktur. "
            f"Login sebagai owner / manajer / finance / admin dengan password {PASSWORD}."))

    def _delete(self, company):
        from apps.accounting.models import Account, JournalEntry
        from apps.inventory.models import StockBalance, StockMovement
        from apps.sales.models import CustomerPayment

        for model in (CustomerPayment, SalesInvoice, StockMovement, StockBalance, JournalEntry, Account, Product,
                      Category, Customer, Warehouse):
            model.objects.filter(company=company).delete()
        company.delete()

    def _company(self):
        User = get_user_model()
        company = Company.objects.create(name=DEMO_NAME)
        owner = None
        for username, role in USERS:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(PASSWORD)
                user.save()
            Membership.objects.get_or_create(user=user, company=company, defaults={"role": role})
            owner = owner or user
        return company, owner

    def _products(self, company, rng):
        products = []
        for cat_name, items in CATALOG.items():
            cat = Category.objects.create(company=company, name=cat_name)
            for name, cost, price in items:
                sizes = SIZES if cat_name in {"Kaos", "Celana", "Kemeja"} else [""]
                for size in sizes:
                    sku = "-".join(w[:3].upper() for w in name.split()) + (f"-{size}" if size else "")
                    products.append(Product.objects.create(
                        company=company, category=cat, sku=sku, name=f"{name} {size}".strip(),
                        cost_price=cost, sell_price=price, min_stock=rng.choice([10, 15, 20, 30])))
        return products

    def _customers(self, company, rng, count):
        custs = []
        for i in range(count):
            profile = rng.choices(PROFILES, weights=[p[1] for p in PROFILES])[0]
            c = Customer.objects.create(company=company, code=f"P{i + 1:04d}",
                                        name=f"{rng.choice(FIRST)} {rng.choice(LAST)}", city=rng.choice(CITIES))
            c.profile = profile
            custs.append(c)
        return custs

    def _plan_invoices(self, custs, products, rng, today):
        weights = [rng.uniform(0.3, 3) for _ in products]
        plans = []
        for c in custs:
            _, _, per_month, (from_days, to_days), (qmin, qmax) = c.profile
            day = from_days - rng.randint(0, 10)
            while day > to_days:
                day -= max(1, int(rng.expovariate(per_month / 30)))
                if day < to_days:
                    break
                d = today - timedelta(days=day)
                # Musim liburan akhir tahun: belanja lebih banyak di Desember.
                boost = 2 if d.month == 12 else 1
                lines = {}
                for p in rng.choices(products, weights=weights, k=rng.randint(1, 3)):
                    lines[p] = lines.get(p, 0) + rng.randint(qmin, qmax) * boost
                plans.append((d, c, lines))
        plans.sort(key=lambda x: x[0])
        return plans

    def _opening_stock(self, company, user, wh, products, plans, rng, today):
        demand = defaultdict(int)
        for _, _, lines in plans:
            for p, q in lines.items():
                demand[p] += q
        start = plans[0][0] - timedelta(days=1) if plans else today
        for p in products:
            # Sebagian produk sengaja dibuat tipis supaya ada stok kritis.
            remaining = rng.randint(0, int(p.min_stock)) if rng.random() < 0.2 else rng.randint(
                int(p.min_stock) + 5, int(p.min_stock) * 4)
            stock.opening_stock(company, user, product=p, warehouse=wh, qty=demand[p] + remaining,
                                unit_cost=p.cost_price, date=start)

    def _post(self, company, user, wh, plans, rng, today):
        for d, c, lines in plans:
            inv = SalesInvoice.objects.create(company=company, created_by=user, date=d, due_date=d + timedelta(days=30),
                                              customer=c, warehouse=wh)
            SalesInvoiceLine.objects.bulk_create(
                SalesInvoiceLine(invoice=inv, product=p, qty=q, unit_price=p.sell_price,
                                 discount_pct=Decimal(rng.choice([0, 0, 0, 5, 10]))) for p, q in lines.items())
            inv = sales.post_invoice(inv, user)
            age = (today - d).days
            # Faktur lama hampir semua lunas; sebagian kecil menunggak untuk contoh piutang.
            if (age > 45 and rng.random() < 0.9) or (age > 20 and rng.random() < 0.6):
                sales.receive_payment(inv, user, amount=inv.total, date=min(d + timedelta(days=rng.randint(3, 40)),
                                                                            today), method=rng.choice(["1101", "1102"]))
        return len(plans)
