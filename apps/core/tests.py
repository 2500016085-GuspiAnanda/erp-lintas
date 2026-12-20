import os
import subprocess
import sys

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .middleware import SESSION_KEY
from .models import Company, Membership, Role
from .permissions import can_access

User = get_user_model()


class OnboardingTests(TestCase):
    def test_signup_then_create_company_makes_owner(self):
        resp = self.client.post(reverse("core:signup"), {
            "username": "budi", "email": "budi@example.com",
            "password1": "Rahasia-12345", "password2": "Rahasia-12345",
        })
        self.assertRedirects(resp, reverse("core:create_company"))

        resp = self.client.post(reverse("core:create_company"), {"name": "Toko Budi", "npwp": "", "address": ""})
        self.assertRedirects(resp, reverse("core:home"))
        membership = Membership.objects.get(user__username="budi")
        self.assertEqual(membership.role, Role.OWNER)
        self.assertEqual(membership.company.name, "Toko Budi")

    def test_user_without_company_is_sent_to_no_company_page(self):
        user = User.objects.create_user("sendiri", password="x")
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse("core:home")), reverse("core:no_company"))

    def test_anonymous_user_is_sent_to_login(self):
        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("login"), resp["Location"])


class TenantIsolationTests(TestCase):
    def setUp(self):
        self.a = Company.objects.create(name="Perusahaan A")
        self.b = Company.objects.create(name="Perusahaan B")
        self.user = User.objects.create_user("ani", password="x")
        Membership.objects.create(user=self.user, company=self.a, role=Role.ADMIN)
        self.client.force_login(self.user)

    def test_active_company_defaults_to_users_membership(self):
        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["company"], self.a)

    def test_cannot_switch_to_company_without_membership(self):
        resp = self.client.post(reverse("core:switch_company", args=[self.b.id]))
        self.assertEqual(resp.status_code, 404)
        self.assertNotEqual(self.client.session.get(SESSION_KEY), self.b.id)

    def test_forged_session_company_is_ignored(self):
        session = self.client.session
        session[SESSION_KEY] = self.b.id
        session.save()
        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.context["company"], self.a)

    def test_switch_between_own_companies(self):
        Membership.objects.create(user=self.user, company=self.b, role=Role.FINANCE)
        self.client.post(reverse("core:switch_company", args=[self.b.id]))
        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.context["company"], self.b)
        self.assertEqual(resp.context["membership"].role, Role.FINANCE)


class ProductionSettingsTests(SimpleTestCase):
    """Server production tanpa SECRET_KEY harus gagal start, bukan diam-diam memakai kunci bawaan."""

    def _start(self, **env):
        script = "import django; django.setup()"
        environ = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", **env}
        return subprocess.run([sys.executable, "-c", script], cwd=settings.BASE_DIR, env=environ,
                              capture_output=True, text=True, timeout=120)

    def test_production_without_secret_key_refuses_to_start(self):
        result = self._start(DEBUG="false", SECRET_KEY="")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY wajib diisi", result.stderr)

    def test_production_with_secret_key_starts(self):
        result = self._start(DEBUG="false", SECRET_KEY="kunci-acak-untuk-tes")
        self.assertEqual(result.returncode, 0, result.stderr)


class RoleAccessTests(TestCase):
    def test_role_matrix_matches_architecture_doc(self):
        company = Company.objects.create(name="C")
        user = User.objects.create_user("u")
        m = Membership(user=user, company=company)
        expectations = {
            Role.ADMIN: {"transactions": True, "imports": True, "finance": False, "analytics": False, "settings": False},
            Role.FINANCE: {"transactions": False, "imports": True, "finance": True, "analytics": True, "settings": False},
            Role.MANAGER: {"transactions": False, "imports": False, "finance": True, "analytics": True, "settings": False},
            Role.OWNER: {"transactions": True, "imports": True, "finance": True, "analytics": True, "settings": True},
        }
        for role, areas in expectations.items():
            m.role = role
            for area, allowed in areas.items():
                with self.subTest(role=role, area=area):
                    self.assertEqual(can_access(m, area), allowed)
