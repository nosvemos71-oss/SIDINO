"""Provision academic identities for new accounts without using emails as authorization."""

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models.functions import Lower, Trim
from django.db.models.signals import m2m_changed, post_save
from django.dispatch import receiver

from .academic_models import AcademicUser, PendingAcademicIdentity
from .roles import get_active_role


ROLE_IDS = {
    "rector": 1,
    "coordinador": 2,
    "administrativo": 3,
    "docente": 4,
    "estudiante": 5,
    "acudiente": 6,
}
User = get_user_model()


def academic_id(user, role):
    if not user.is_authenticated or not user.is_active:
        return None
    return AcademicUser.objects.filter(
        django_user=user,
        role_id=ROLE_IDS[role],
    ).values_list("pk", flat=True).first()


def _provision(user, using):
    email = user.email.strip().lower()
    role_id = ROLE_IDS.get(get_active_role(user))
    if not email or len(email) > 120 or role_id is None:
        return

    with transaction.atomic(using=using):
        pending = PendingAcademicIdentity.objects.using(using).select_for_update().filter(
            django_user=user,
        ).first()
        if pending is None:
            return
        users = AcademicUser.objects.using(using)
        if users.alias(normalized_email=Lower(Trim("email"))).filter(normalized_email=email).exists():
            return
        users.create(
            name=(user.get_full_name().strip() or user.get_username())[:120],
            email=email,
            password=make_password(None),
            role_id=role_id,
            django_user=user,
        )
        pending.delete()


@receiver(post_save, sender=User)
def provision_user_after_save(sender, instance, created, raw, using, **kwargs):
    if raw:
        return
    if created:
        PendingAcademicIdentity.objects.using(using).create(django_user=instance)
    _provision(instance, using)


@receiver(m2m_changed, sender=User.groups.through)
def provision_user_after_group_change(sender, instance, action, reverse, pk_set, using, **kwargs):
    if action != "post_add":
        return
    if reverse:
        for user in User.objects.using(using).filter(pk__in=pk_set):
            _provision(user, using)
    else:
        _provision(instance, using)
