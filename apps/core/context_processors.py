from .permissions import AREA_ROLES, can_access


def current_company(request):
    membership = getattr(request, "membership", None)
    return {
        "company": getattr(request, "company", None),
        "membership": membership,
        "nav_access": {area: can_access(membership, area) for area in AREA_ROLES},
    }
