
from .roles import get_active_role


ROLE_LABELS = {
    "rector": "Rectora",
    "administrativo": "Administrativo",
    "coordinador": "Coordinador",
    "docente": "Docente",
    "estudiante": "Estudiante",
    "acudiente": "Acudiente",
}


def user_identity(request):
    user = request.user

    if not user.is_authenticated:
        return {
            "display_name": "Usuario",
            "display_role": "Usuario",
            "user_initials": "U",
        }

    display_name = user.get_full_name().strip() or user.get_username()
    name_parts = display_name.split()

    initials = "".join(part[0] for part in name_parts[:2]).upper()
    role = get_active_role(user)

    return {
        "display_name": display_name,
        "display_role": ROLE_LABELS.get(role, "Usuario"),
        "user_initials": initials or "U",
    }