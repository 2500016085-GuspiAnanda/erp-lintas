"""Bagan akun dan jurnal. Jurnal di MVP dibuat otomatis oleh modul transaksi."""

from decimal import Decimal

from django.db import models
from django.db.models import Sum

from apps.core.models import TenantModel
from apps.master.models import MONEY


class AccountType(models.TextChoices):
    ASSET = "asset", "Aset"
    LIABILITY = "liability", "Kewajiban"
    EQUITY = "equity", "Ekuitas"
    INCOME = "income", "Pendapatan"
    EXPENSE = "expense", "Beban"


# Kode akun standar yang dipakai posting otomatis.
CASH, BANK, RECEIVABLE, INVENTORY = "1101", "1102", "1201", "1301"
PAYABLE, OPENING_EQUITY, SALES, COGS, OPEX = "2101", "3101", "4101", "5101", "6101"

DEFAULT_ACCOUNTS = {
    CASH: ("Kas", AccountType.ASSET),
    BANK: ("Bank", AccountType.ASSET),
    RECEIVABLE: ("Piutang usaha", AccountType.ASSET),
    INVENTORY: ("Persediaan barang", AccountType.ASSET),
    PAYABLE: ("Utang usaha", AccountType.LIABILITY),
    OPENING_EQUITY: ("Modal / saldo awal", AccountType.EQUITY),
    SALES: ("Penjualan", AccountType.INCOME),
    COGS: ("Harga pokok penjualan", AccountType.EXPENSE),
    OPEX: ("Beban operasional", AccountType.EXPENSE),
}


class Account(TenantModel):
    code = models.CharField("kode", max_length=20)
    name = models.CharField("nama akun", max_length=120)
    type = models.CharField("jenis", max_length=20, choices=AccountType.choices)

    class Meta:
        verbose_name = "akun"
        verbose_name_plural = "akun"
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="unique_account_code")]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"

    @classmethod
    def get(cls, company, code: str) -> "Account":
        """Ambil akun standar; dibuat otomatis jika perusahaan belum punya."""
        name, type_ = DEFAULT_ACCOUNTS[code]
        account, _ = cls.objects.get_or_create(company=company, code=code, defaults={"name": name, "type": type_})
        return account

    def balance(self) -> Decimal:
        totals = self.lines.aggregate(d=Sum("debit"), c=Sum("credit"))
        debit, credit = totals["d"] or Decimal("0"), totals["c"] or Decimal("0")
        normal_debit = self.type in {AccountType.ASSET, AccountType.EXPENSE}
        return debit - credit if normal_debit else credit - debit


class JournalEntry(TenantModel):
    date = models.DateField("tanggal")
    number = models.CharField("nomor", max_length=30)
    description = models.CharField("keterangan", max_length=255)
    source_type = models.CharField(max_length=40, blank=True)
    source_id = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "jurnal"
        verbose_name_plural = "jurnal"
        ordering = ["-date", "-id"]

    def __str__(self) -> str:
        return f"{self.number} {self.description}"


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="lines")
    debit = models.DecimalField(default=Decimal("0"), **MONEY)
    credit = models.DecimalField(default=Decimal("0"), **MONEY)

    def __str__(self) -> str:
        return f"{self.account} D{self.debit} K{self.credit}"
