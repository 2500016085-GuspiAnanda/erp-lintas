"""Pembatasan akses berdasarkan peran, sesuai tabel hak akses di dokumen arsitektur."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .models import Role

# Peran yang boleh membuka setiap area aplikasi.
AREA_ROLES = {
    "transactions": {Role.OWNER, Role.ADMIN},
    "imports": {Role.OWNER, Role.ADMIN, Role.FINANCE},
    "finance": {Role.OWNER, Role.FINANCE, Role.MANAGER},
    "analytics": {Role.OWNER, Role.FINANCE, Role.MANAGER},
    "dashboard": {Role.OWNER, Role.MANAGER, Role.FINANCE, Role.ADMIN},
    "settings": {Role.OWNER},
}


def can_access(membership, area: str) -> bool:
    return membership is not None and membership.role in AREA_ROLES[area]


def company_required(view):
    """Pengguna harus login dan punya perusahaan aktif."""

    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.company is None:
            return redirect("core:no_company")
        return view(request, *args, **kwargs)

    return wrapper


def role_required(area: str):
    def decorator(view):
        @wraps(view)
        @company_required
        def wrapper(request, *args, **kwargs):
            if not can_access(request.membership, area):
                raise PermissionDenied("Peran Anda tidak punya akses ke halaman ini.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
