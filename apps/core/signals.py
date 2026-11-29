"""Sincroniza únicamente usuarios nuevos de Django con la tabla institucional usuario."""

import logging

from django.contrib.auth import get_user_model
from django.db import connections
from django.db.models.signals import m2m_changed, post_save
from django.dispatch import receiver

from .roles import get_active_role

logger = logging.getLogger(__name__)
User = get_user_model()

# Los nombres de grupo son los definidos por SIDINO; los IDs corresponden
# a los registros de la tabla `rol` del SQL entregado.
ROLE_IDS = {
    "rector": 1,
    "coordinador": 2,
    "administrativo": 3,
    "docente": 4,
    "estudiante": 5,
    "acudiente": 6,
}


def _sync_new_user(user, using="default"):
    """Crea el registro legado si todavía no existe; nunca importa usuarios antiguos."""
    if not user.pk or not user.email:
        return

    role = get_active_role(user)
    role_id = ROLE_IDS.get(role)
    if role_id is None:
        # El usuario aún no tiene exactamente un grupo institucional.
        return

    nombre = user.get_full_name().strip() or user.get_username()
    correo = user.email.strip().lower()
    if not correo:
        return

    try:
        with connections[using].cursor() as cursor:
            cursor.execute(
                "SELECT id_usuario FROM usuario WHERE correo = %s LIMIT 1",
                [correo],
            )
            if cursor.fetchone():
                # No actualizar ni sincronizar registros preexistentes.
                return

            cursor.execute(
                """INSERT INTO usuario (nombre, correo, contrasena, id_rol)
                   VALUES (%s, %s, %s, %s)""",
                [nombre, correo, user.password, role_id],
            )
    except Exception:
        # No ocultamos el error: queda registrado para diagnóstico, pero no
        # impedimos que el administrador de Django cree la cuenta auth_user.
        logger.exception(
            "No fue posible crear el registro institucional para el usuario Django %s",
            user.pk,
        )


@receiver(post_save, sender=User)
def sync_user_after_save(sender, instance, created, using, **kwargs):
    # Si ya tiene grupo (por ejemplo, creación desde código), se sincroniza.
    # En el admin normalmente el grupo se asigna después y lo cubre m2m_changed.
    if created or instance.groups.exists():
        _sync_new_user(instance, using=using)


@receiver(m2m_changed, sender=User.groups.through)
def sync_user_after_group_change(sender, instance, action, reverse, model, pk_set, using, **kwargs):
    if reverse:
        # La modificación se inició desde un Group; sincronizar cada usuario afectado.
        if action == "post_add" and pk_set:
            for user in User.objects.using(using).filter(pk__in=pk_set):
                _sync_new_user(user, using=using)
        return

    if action in {"post_add", "post_remove", "post_clear"}:
        _sync_new_user(instance, using=using)
