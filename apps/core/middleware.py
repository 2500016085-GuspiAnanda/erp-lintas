"""Menentukan perusahaan aktif untuk setiap request.

Perusahaan aktif disimpan di session. Jika belum ada (atau pengguna sudah tidak
menjadi anggota), dipakai keanggotaan pertama milik pengguna.
"""

from .models import Membership

SESSION_KEY = "active_company_id"


class CurrentCompanyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        request.membership = None
        if request.user.is_authenticated:
            memberships = Membership.objects.select_related("company").filter(user=request.user)
            active_id = request.session.get(SESSION_KEY)
            membership = memberships.filter(company_id=active_id).first() if active_id else None
            if membership is None:
                membership = memberships.order_by("created_at").first()
                if membership:
                    request.session[SESSION_KEY] = membership.company_id
            if membership:
                request.membership = membership
                request.company = membership.company
        return self.get_response(request)
