from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase

from .academic_models import AcademicUser
from .roles import ROLE_GROUP_NAMES
from .signals import academic_id


class AcademicSchemaTests(TestCase):
    def test_django_role_assignment_provisions_one_academic_user(self):
        account = get_user_model().objects.create_user(
            username="schema-test-teacher",
            email="schema-test-teacher@example.invalid",
        )
        group = Group.objects.get(name=ROLE_GROUP_NAMES["docente"])
        account.groups.add(group)
        account.save()

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT r.nombre_rol FROM usuario u JOIN rol r ON u.id_rol = r.id_rol "
                "WHERE u.correo = %s",
                [account.email],
            )
            self.assertEqual(cursor.fetchall(), (("Docente",),))

        identity = AcademicUser.objects.get(django_user=account)
        self.assertTrue(identity.password.startswith("!"))
        self.assertEqual(academic_id(account, "docente"), identity.pk)
        self.assertIsNone(academic_id(account, "acudiente"))

    def test_new_account_cannot_claim_existing_academic_record_by_email(self):
        identity = AcademicUser.objects.create(
            name="Existing student", email="existing@example.invalid",
            password="!", role_id=5,
        )
        account = get_user_model().objects.create_user(
            username="unlinked", email=identity.email,
        )
        account.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["estudiante"]))

        self.assertIsNone(academic_id(account, "estudiante"))
        identity.refresh_from_db()
        self.assertIsNone(identity.django_user_id)
