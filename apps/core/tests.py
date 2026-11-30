from io import StringIO

from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Course, Enrollment, UserProfile
from .roles import ROLE_GROUP_NAMES


class AuthenticationTests(TestCase):
    def setUp(self):
        self.username = "institution-admin"
        self.password = "A-secure-test-password-2026"
        self.user = get_user_model().objects.create_user(
            username=self.username,
            password=self.password,
        )

    def assign_role(self, role, user=None):
        group = Group.objects.get(name=ROLE_GROUP_NAMES[role])
        (user or self.user).groups.add(group)

    def test_login_page_is_public_and_has_no_registration_link(self):
        response = self.client.get("/login/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="password"')
        self.assertNotContains(response, "Crear cuenta")
        self.assertEqual(self.client.get("/register/").status_code, 404)

    def test_site_root_always_shows_login_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="password"')

    def test_root_still_shows_login_when_user_has_an_active_session(self):
        self.client.login(username=self.username, password=self.password)

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="password"')

    def test_valid_credentials_log_in(self):
        response = self.client.post(
            "/",
            {"username": self.username, "password": self.password},
        )

        self.assertRedirects(response, "/inicio/", fetch_redirect_response=False)

    def test_logout_ends_session(self):
        self.client.login(username=self.username, password=self.password)

        response = self.client.post("/logout/")

        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.assertRedirects(
            self.client.get("/dashboard/rector/"),
            "/login/?next=/dashboard/rector/",
            fetch_redirect_response=False,
        )

    def test_authenticated_page_is_not_cached(self):
        self.client.login(username=self.username, password=self.password)

        response = self.client.get("/dashboard/rector/")

        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_invalid_credentials_do_not_log_in(self):
        response = self.client.post(
            "/login/",
            {"username": self.username, "password": "incorrecta"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Usuario o contraseña incorrectos")

    def test_dashboard_requires_authentication(self):
        response = self.client.get("/dashboard/rector/")

        self.assertRedirects(
            response,
            "/login/?next=/dashboard/rector/",
            fetch_redirect_response=False,
        )

    def test_dashboard_redirects_to_the_assigned_role(self):
        self.assign_role("docente")
        self.client.force_login(self.user)

        response = self.client.get("/inicio/")

        self.assertRedirects(
            response,
            "/dashboard/docente/",
            fetch_redirect_response=False,
        )

    def test_dashboard_is_forbidden_without_one_active_role(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/inicio/").status_code, 403)

        self.assign_role("docente")
        self.assign_role("estudiante")
        self.assertEqual(self.client.get("/inicio/").status_code, 403)

    def test_role_dashboard_shows_only_its_navigation(self):
        self.assign_role("docente")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/docente/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/dashboard/docente/notas/")
        self.assertNotContains(response, "/dashboard/estudiante/notas/")

<<<<<<< HEAD
    def test_coordinator_observation_actions_open_observations_module(self):
        self.assign_role("coordinador")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/coordinador/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'href="/dashboard/coordinador/observaciones/"',
            count=4,
        )

    def test_guardian_dashboard_actions_open_their_modules(self):
        self.assign_role("acudiente")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/acudiente/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'href="/dashboard/acudiente/notas/"',
            count=4,
        )
        self.assertContains(
            response,
            'href="/dashboard/acudiente/citaciones/"',
            count=3,
        )
        self.assertContains(
            response,
            'href="/dashboard/acudiente/observaciones/"',
            count=3,
        )
        for path in (
            "/dashboard/acudiente/notas/",
            "/dashboard/acudiente/citaciones/",
            "/dashboard/acudiente/observaciones/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_student_notes_and_observation_actions_open_modules(self):
        self.assign_role("estudiante")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/estudiante/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'href="/dashboard/estudiante/notas/"',
            count=4,
        )
        self.assertEqual(
            self.client.get("/dashboard/estudiante/notas/").status_code,
            200,
        )
        self.assertContains(
            response,
            'href="/dashboard/estudiante/observaciones/"',
            count=3,
        )
        self.assertEqual(
            self.client.get("/dashboard/estudiante/observaciones/").status_code,
            200,
        )

    def test_rector_user_management_link_is_admin_only(self):
=======
    def test_rector_with_permission_can_see_user_management_link(self):
        call_command("create_roles", stdout=StringIO())
>>>>>>> 7d68a884326e7d16be27399e113cec92b3e90521
        self.assign_role("rector")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/rector/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/dashboard/rector/usuarios/")

    def test_staff_without_user_admin_permission_cannot_open_user_management(self):
        call_command("create_roles", stdout=StringIO())
        rector_group = Group.objects.get(name=ROLE_GROUP_NAMES["rector"])
        rector_group.permissions.remove(
            Permission.objects.get(
                codename="manage_users",
                content_type__app_label="permissions",
            )
        )
        self.assign_role("rector")
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.force_login(self.user)

        self.assertEqual(
            self.client.get("/dashboard/rector/usuarios/").status_code,
            403,
        )

    def test_role_cannot_open_another_roles_dashboard_or_module(self):
        self.assign_role("docente")
        self.client.force_login(self.user)

        self.assertEqual(self.client.get("/dashboard/docente/notas/").status_code, 200)
        self.assertEqual(self.client.get("/dashboard/estudiante/").status_code, 403)
        self.assertEqual(
            self.client.get("/dashboard/estudiante/notas/").status_code,
            403,
        )

    def test_each_role_can_open_only_its_own_dashboard(self):
        self.client.force_login(self.user)

        for role in ROLE_GROUP_NAMES:
            with self.subTest(role=role):
                self.user.groups.clear()
                self.assign_role(role)

                own_response = self.client.get(f"/dashboard/{role}/")
                self.assertEqual(own_response.status_code, 200)

                for other_role in ROLE_GROUP_NAMES:
                    if other_role == role:
                        continue
                    response = self.client.get(f"/dashboard/{other_role}/")
                    self.assertEqual(response.status_code, 403)

    def test_configuration_returns_only_to_the_active_role_dashboard(self):
        self.assign_role("acudiente")
        self.client.force_login(self.user)

        response = self.client.get("/dashboard/configuracion/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/dashboard/acudiente/")
        self.assertNotContains(response, "/dashboard/docente/")

    def test_unassigned_superuser_is_sent_to_custom_admin_dashboard(self):
        admin = get_user_model().objects.create_superuser(
            username="unassigned-admin",
            password="Another-secure-test-password-2026",
        )
        self.client.force_login(admin)

        self.assertRedirects(
            self.client.get("/inicio/"),
            "/dashboard/admin/",
            fetch_redirect_response=False,
        )

    def test_superuser_can_open_custom_admin_dashboard(self):
        admin = get_user_model().objects.create_superuser(
            username="dashboard-admin",
            password="Another-secure-test-password-2026",
        )
        self.client.force_login(admin)

        response = self.client.get("/dashboard/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Panel de administración")
        self.assertContains(response, "/admin/")

    def test_staff_without_superuser_status_cannot_open_admin_dashboard(self):
        staff_user = get_user_model().objects.create_user(
            username="staff-user",
            password="Another-secure-test-password-2026",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        self.assertEqual(self.client.get("/dashboard/admin/").status_code, 403)

    def test_staff_without_role_still_opens_django_admin(self):
        staff_user = get_user_model().objects.create_user(
            username="staff-without-role",
            password="Another-secure-test-password-2026",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        self.assertRedirects(
            self.client.get("/inicio/"),
            "/admin/",
            fetch_redirect_response=False,
        )

    def test_admin_login_is_available_without_authentication(self):
        response = self.client.get("/admin/login/")

        self.assertEqual(response.status_code, 200)

    def test_regular_user_cannot_manage_accounts(self):
        self.client.login(username=self.username, password=self.password)

        response = self.client.get("/dashboard/rector/usuarios/")

        self.assertEqual(response.status_code, 403)

    def test_admin_user_management_stays_inside_sidino(self):
        admin = get_user_model().objects.create_superuser(
            username="sidino-superuser",
            password="Another-secure-test-password-2026",
        )
        self.assign_role("rector", admin)
        self.client.force_login(admin)

        response = self.client.get("/dashboard/rector/usuarios/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "dashboards/modules/rector/module.html",
        )


class RectorUserManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_roles", stdout=StringIO())
        User = get_user_model()
        cls.rector = User.objects.create_user(
            username="rector_crud_test",
            password="Test-Password-2026!",
        )
        cls.rector.groups.add(
            Group.objects.get(name=ROLE_GROUP_NAMES["rector"])
        )
        cls.target = User.objects.create_user(
            username="usuario_crud_test",
            password="Old-Password-2026!",
            first_name="Usuario",
            last_name="Prueba",
            email="usuario.crud@example.test",
        )
        cls.target.groups.add(
            Group.objects.get(name=ROLE_GROUP_NAMES["docente"])
        )
        UserProfile.objects.create(
            user=cls.target,
            document="DOC-CRUD-01",
            phone="3000000000",
        )

    def setUp(self):
        self.client.force_login(self.rector)

    def user_data(self, **overrides):
        data = {
            "first_name": "Nuevo",
            "last_name": "Usuario",
            "username": "nuevo_crud_test",
            "email": "nuevo.crud@example.test",
            "document": "DOC-CRUD-02",
            "phone": "3110000000",
            "role": "estudiante",
            "is_active": "on",
            "password1": "SIDINO-Secure-Password-2047!",
            "password2": "SIDINO-Secure-Password-2047!",
        }
        data.update(overrides)
        return data

    def test_user_form_uses_the_six_defined_roles_as_a_select(self):
        response = self.client.get(reverse("rector_usuarios"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<select name="role"', html=False)
        for role_name in ROLE_GROUP_NAMES.values():
            self.assertContains(response, role_name)

    def test_create_user_hashes_password_and_assigns_role(self):
        response = self.client.post(
            reverse("rector_usuarios"),
            self.user_data(),
        )

        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="nuevo_crud_test")
        self.assertTrue(user.check_password("SIDINO-Secure-Password-2047!"))
        self.assertTrue(user.is_active)
        self.assertTrue(user.groups.filter(name="Estudiante").exists())
        self.assertEqual(user.institutional_profile.document, "DOC-CRUD-02")

    def test_duplicate_username_is_rejected(self):
        response = self.client.post(
            reverse("rector_usuarios"),
            self.user_data(username=self.target.username),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "nombre de usuario ya existe")

    def test_edit_changes_role_without_replacing_blank_password(self):
        old_password_hash = self.target.password
        response = self.client.post(
            reverse("rector_usuarios"),
            self.user_data(
                object_id=self.target.pk,
                username=self.target.username,
                email=self.target.email,
                document="DOC-CRUD-01",
                role="coordinador",
                password1="",
                password2="",
            ),
        )

        self.assertEqual(response.status_code, 302)
        self.target.refresh_from_db()
        self.assertEqual(self.target.password, old_password_hash)
        self.assertTrue(self.target.groups.filter(name="Coordinador").exists())
        self.assertFalse(self.target.groups.filter(name="Docente").exists())

    def test_user_can_be_deactivated_and_reactivated(self):
        url = reverse("rector_usuario_toggle", args=[self.target.pk])
        self.client.post(url)
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_active)

        self.client.post(url)
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

    def test_rector_cannot_delete_own_account(self):
        response = self.client.post(
            reverse(
                "rector_registro_eliminar",
                kwargs={"module": "usuarios", "pk": self.rector.pk},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(get_user_model().objects.filter(pk=self.rector.pk).exists())

    def test_enrolled_student_cannot_be_deleted(self):
        course = Course.objects.create(
            grade=6,
            group="A",
            shift="mañana",
            school_year=2026,
        )
        student = get_user_model().objects.create_user(
            username="estudiante_protegido",
            password="Test-Password-2026!",
        )
        student.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["estudiante"]))
        Enrollment.objects.create(
            student=student,
            course=course,
            school_year=2026,
            enrolled_at=date(2026, 1, 20),
        )

        self.client.post(
            reverse(
                "rector_registro_eliminar",
                kwargs={"module": "usuarios", "pk": student.pk},
            )
        )

        self.assertTrue(get_user_model().objects.filter(pk=student.pk).exists())

    def test_non_rector_cannot_manage_users(self):
        teacher = get_user_model().objects.create_user(
            username="docente_sin_permiso",
            password="Test-Password-2026!",
        )
        teacher.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["docente"]))
        self.client.force_login(teacher)

        response = self.client.get(reverse("rector_usuarios"))

        self.assertEqual(response.status_code, 403)

