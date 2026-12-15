from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .academic_models import (
    AcademicClassroom, AcademicCourse, AcademicEnrollment, AcademicGuardianLink,
    AcademicSchedule, AcademicSubject, OriginalAcademicAssignment, OriginalAcademicPeriod,
)
from apps.users.forms import InstitutionalUserForm as AccountForm
from .forms import AcademicPeriodForm, InstitutionalUserForm, SchoolScheduleForm
from .roles import ROLE_GROUP_NAMES
from .signals import academic_id


class SharedAcademicDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        for role in ("rector", "docente", "estudiante", "acudiente", "administrativo", "coordinador"):
            user = User.objects.create_user(username=role, email=f"{role}@example.invalid")
            user.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES[role]))
            setattr(cls, role, user)
        cls.rector.is_superuser = True
        cls.rector.save(update_fields=["is_superuser"])
        cls.outsider = User.objects.create_user(
            username="other-guardian", email="other-guardian@example.invalid",
        )
        cls.outsider.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["acudiente"]))

    def test_academic_changes_cross_role_boundaries(self):
        self.client.force_login(self.rector)
        self.assertRedirects(self.client.post(reverse("rector_materias"), {
            "name": "Materia compartida", "area": "Ciencias", "weekly_hours": 3,
            "is_active": "true",
        }), reverse("rector_materias"), fetch_redirect_response=False)
        self.assertRedirects(self.client.post(reverse("rector_cursos"), {
            "name": "Curso compartido", "grade": 6, "group": "A",
            "shift": "mañana", "school_year": 2026, "is_active": "true",
        }), reverse("rector_cursos"), fetch_redirect_response=False)
        period = OriginalAcademicPeriod.objects.create(name="Primero", level="Básica", kind="Trimestre", school_year=2026)
        classroom = AcademicClassroom.objects.create(name="Aula de pruebas", capacity=20, location="Sede")
        schedule = AcademicSchedule.objects.create(weekday="Lunes", start_time=time(8), end_time=time(9))
        teacher_id = academic_id(self.docente, "docente")
        student_id = academic_id(self.estudiante, "estudiante")
        guardian_id = academic_id(self.acudiente, "acudiente")
        self.assertRedirects(self.client.post(reverse("rector_asignaciones"), {
            "teacher": teacher_id, "subject": AcademicSubject.objects.get().pk,
            "course": AcademicCourse.objects.get().pk,
            "period": period.pk, "classroom": classroom.pk, "schedule": schedule.pk,
        }), reverse("rector_asignaciones"), fetch_redirect_response=False)
        assignment = OriginalAcademicAssignment.objects.get()
        self.assertRedirects(self.client.post(reverse("rector_matriculas"), {
            "student": student_id, "assignment": assignment.pk, "enrolled_at": "2026-02-01", "status": "activa",
        }), reverse("rector_matriculas"), fetch_redirect_response=False)
        enrollment = AcademicEnrollment.objects.get()
        AcademicEnrollment.objects.create(student_id=teacher_id, assignment=assignment)
        self.assertRedirects(self.client.post(reverse("rector_acudientes"), {
            "guardian": guardian_id, "student": student_id, "relationship": "Acudiente",
        }), reverse("rector_acudientes"), fetch_redirect_response=False)
        AcademicGuardianLink.objects.create(guardian_id=guardian_id, student_id=teacher_id)
        self.assertEqual(self.client.get(reverse("dashboard_rector")).context["total_estudiantes"], 1)

        self.client.force_login(self.docente)
        classes = self.client.get(reverse("docente_clases"))
        self.assertContains(classes, "Materia compartida")
        self.assertEqual(classes.context["total_estudiantes"], 1)
        base = {"id_asignacion": assignment.pk, "fecha": "2026-02-06"}
        for route, fields in [
            ("docente_notas", {"id_matricula": enrollment.pk, "valor": "8.50", "porcentaje": "20", "tipo": "Parcial compartido"}),
            ("docente_observaciones", {"id_estudiante": student_id, "descripcion": "Observación compartida"}),
            ("docente_citaciones", {"id_estudiante": student_id, "motivo": "Citación compartida", "fecha": timezone.localdate().isoformat()}),
        ]:
            with self.subTest(route=route):
                self.assertEqual(self.client.post(reverse(route), {**base, **fields}).status_code, 302)

        with connection.cursor() as cursor:
            cursor.execute("SELECT id_nota FROM nota WHERE id_matricula=%s AND tipo=%s", [enrollment.pk, "Parcial compartido"])
            note_id = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO boletin (id_estudiante, id_periodo, fecha) VALUES (%s, %s, %s)",
                [student_id, period.pk, date(2026, 2, 7)],
            )
            report_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO boletin_detalle (id_boletin, id_nota) VALUES (%s, %s)",
                [report_id, note_id],
            )

        csv_template = self.client.get(reverse("docente_plantilla_notas_csv"))
        self.assertContains(csv_template, "nombre_estudiante;tipo;valor;porcentaje;fecha")
        csv_content = csv_template.content + (
            b"estudiante;Nota CSV;9.00;10;2026-02-06\r\n"
            b"estudiante;Nota CSV fuera de rango;11.00;10;2026-02-06\r\n"
        )
        csv_response = self.client.post(reverse("docente_notas"), {
            **base, "accion": "importar_csv",
            "archivo_csv": SimpleUploadedFile("notas.csv", csv_content, content_type="text/csv"),
        })
        self.assertEqual([item["estado"] for item in csv_response.context["informe_importacion"]], ["Importada", "Rechazada"])

        self.client.force_login(self.administrativo)
        self.assertContains(self.client.get(reverse("administrativo_estudiantes")), "Curso compartido")
        self.assertContains(self.client.get(reverse("administrativo_boletines")), "Primero")
        self.client.force_login(self.coordinador)
        self.assertContains(self.client.get(reverse("coordinador_observaciones")), "Observación compartida")
        self.assertContains(self.client.get(reverse("coordinador_citaciones")), "Citación compartida")
        self.client.force_login(self.estudiante)
        self.assertContains(self.client.get(reverse("estudiante_notas")), "Parcial compartido")
        self.client.force_login(self.acudiente)
        for route, content in (
            ("acudiente_notas", "Parcial compartido"),
            ("acudiente_observaciones", "Observación compartida"),
            ("acudiente_citaciones", "Citación compartida"),
        ):
            self.assertContains(self.client.get(reverse(route)), content)
        portal = self.client.get(reverse("dashboard_acudiente"), {"estudiante_id": teacher_id})
        self.assertNotContains(portal, self.docente.email)
        report_url = reverse("acudiente_descargar_boletin", args=[report_id])
        self.assertEqual(self.client.get(report_url)["Content-Type"], "application/pdf")
        self.client.force_login(self.outsider)
        self.assertNotContains(self.client.get(reverse("acudiente_notas"), {"estudiante_id": student_id}), "Parcial compartido")
        self.assertEqual(self.client.get(report_url).status_code, 404)

    def test_rector_navigation_is_shared_and_marks_each_page(self):
        self.client.force_login(self.rector)
        routes = ["dashboard_rector"] + [
            f"rector_{key}" for key in (
                "usuarios", "materias", "cursos", "salones", "horarios", "periodos",
                "asignaciones", "matriculas", "acudientes", "historial", "reportes",
            )
        ]
        for route in routes:
            with self.subTest(route=route):
                path = reverse(route)
                page = self.client.get(path)
                self.assertContains(page, f'href="{path}" class="nav-link active" aria-current="page"')
                for target in routes:
                    self.assertContains(page, f'href="{reverse(target)}" class="nav-link')

    def test_rector_invalid_identifier_and_atomic_save(self):
        self.client.force_login(self.rector)
        url = reverse("rector_usuarios")
        self.assertEqual(self.client.get(url, {"edit": "abc"}).status_code, 404)
        self.assertEqual(self.client.post(url, {"object_id": "9" * 5000}).status_code, 404)
        self.assertEqual(self.client.get(url, {"edit": self.docente.pk}).status_code, 200)
        with patch("apps.core.views._log_rector_activity", side_effect=IntegrityError("interno")):
            response = self.client.post(reverse("rector_materias"), {
                "name": "Arte", "area": "Arte", "weekly_hours": 2, "is_active": "true",
            })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AcademicSubject.objects.filter(name="Arte").exists())
        self.assertNotContains(response, "interno")

    def test_rector_legacy_routes_and_rollback(self):
        self.client.force_login(self.rector)
        for route in ("rector_curso_crear", "rector_materia_crear"):
            response = self.client.post(reverse(route), {"name": "   "})
            self.assertEqual(response.status_code, 302)
            self.assertTrue(list(get_messages(response.wsgi_request)))
        self.assertFalse(AcademicCourse.objects.exists())
        self.assertFalse(AcademicSubject.objects.exists())
        self.client.post(reverse("rector_materia_crear"), {
            "name": "Arte", "area": "Arte", "weekly_hours": 2, "is_active": "true",
        })
        subject = AcademicSubject.objects.get(name="Arte")
        with patch("apps.core.views._log_rector_activity", side_effect=IntegrityError("interno")):
            self.client.post(reverse("rector_usuario_toggle", args=[self.docente.pk]))
            self.client.post(reverse("rector_registro_eliminar", args=["materias", subject.pk]))
        self.docente.refresh_from_db()
        self.assertTrue(self.docente.is_active)
        self.assertTrue(AcademicSubject.objects.filter(pk=subject.pk).exists())

    def test_user_role_error_rolls_back(self):
        self.client.force_login(self.rector)
        with patch("django.contrib.auth.models.Group.objects.get_or_create", side_effect=IntegrityError("interno")):
            response = self.client.post(reverse("users:create"), {
                "username": "valida", "email": "valida@example.org", "first_name": "Ana", "last_name": "Díaz",
                "role": ROLE_GROUP_NAMES["docente"], "password1": "PruebaSegura987!", "password2": "PruebaSegura987!",
            })
        self.assertContains(response, "No se pudo guardar la cuenta")
        self.assertFalse(get_user_model().objects.filter(username="valida").exists())

    def test_period_and_schedule_order(self):
        period = dict(name="Uno", level="Media", kind="Trimestre", school_year=2026, start_date="2026-03-01")
        self.assertIn("end_date", AcademicPeriodForm({**period, "end_date": "2026-02-01"}).errors)
        self.assertTrue(AcademicPeriodForm({**period, "end_date": "2026-04-01"}).is_valid())
        schedule = dict(weekday="Lunes", start_time="08:00")
        self.assertIn("end_time", SchoolScheduleForm({**schedule, "end_time": "08:00"}).errors)
        self.assertTrue(SchoolScheduleForm({**schedule, "end_time": "09:00"}).is_valid())

    def test_account_fields(self):
        data = dict(first_name="Ana", last_name="Díaz", username="ana", document="DOC-2",
                    email="a" * 60 + "@" + "b" * 60 + ".org")
        for form in (AccountForm, InstitutionalUserForm):
            self.assertIn("email", form(data).errors)
            self.assertNotIn("email", form({**data, "email": "ana@example.org"}).errors)
        self.assertIn("username", InstitutionalUserForm({**data, "username": "a b"}).errors)
        self.assertNotIn("username", InstitutionalUserForm(data).errors)


class TeacherValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for role, group in ROLE_GROUP_NAMES.items():
            user = get_user_model().objects.create_user(username=role, email=f"{role}@example.org")
            user.groups.add(Group.objects.get(name=group))
            setattr(cls, role, user)
        cls.student = academic_id(cls.estudiante, "estudiante")
        cls.assignment = OriginalAcademicAssignment.objects.create(
            teacher_id=academic_id(cls.docente, "docente"),
            subject=AcademicSubject.objects.create(name="Arte"),
            course=AcademicCourse.objects.create(name="Sexto"),
            period=OriginalAcademicPeriod.objects.create(name="Uno", level="Media", kind="Trimestre", school_year=2026),
            classroom=AcademicClassroom.objects.create(name="A", capacity=20, location="Sede"),
            schedule=AcademicSchedule.objects.create(weekday="Lunes", start_time=time(8), end_time=time(9)),
        )
        cls.enrollment = AcademicEnrollment.objects.create(student_id=cls.student, assignment=cls.assignment)

    def setUp(self):
        self.client.force_login(self.docente)
        self.url = reverse("docente_citaciones")
        self.today = timezone.localdate()
        self.data = dict(id_asignacion=self.assignment.pk, id_estudiante=self.student,
                         motivo="Revisión", fecha=self.today.isoformat())

    def post(self, **changes):
        return self.client.post(self.url, {**self.data, **changes})

    def meetings(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id_citacion, fecha, motivo FROM citacion WHERE id_asignacion=%s ORDER BY id_citacion",
                           [self.assignment.pk])
            return cursor.fetchall()

    def test_invalid_create_preserves_input(self):
        for value in ("", "ayer", "2026-02-30", "20260301", (self.today - timedelta(days=1)).isoformat()):
            with self.subTest(value=value):
                response = self.post(fecha=value)
                self.assertContains(response, "fecha")
                self.assertContains(response, ">Revisión</textarea>")
                self.assertContains(response, f'min="{self.today}"')
                self.assertContains(response, f'value="{value}" required')
        for reason in ("  ", "a" * 2001):
            self.assertContains(self.post(motivo=reason), "motivo")
        self.assertFalse(self.meetings())

    @patch("django.utils.timezone.now", return_value=datetime(2030, 5, 2, 2, tzinfo=dt_timezone.utc))
    def test_today_in_bogota(self, now):
        self.client.force_login(self.docente)
        self.assertEqual(self.post(fecha="2030-05-01").status_code, 302)
        self.assertEqual(self.meetings()[0][1], timezone.localdate())

    def test_future_and_rescheduling(self):
        tomorrow = self.today + timedelta(days=1)
        self.assertEqual(self.post(fecha=tomorrow.isoformat()).status_code, 302)
        before = self.meetings()
        self.assertEqual(before[0][1], tomorrow)
        edit = dict(accion="editar", id_citacion=before[0][0], motivo="Otro motivo")
        response = self.post(**edit, fecha=(self.today - timedelta(days=1)).isoformat())
        self.assertContains(response, "hoy o posterior")
        self.assertContains(response, "<details open>")
        self.assertContains(response, ">Otro motivo</textarea>")
        self.assertEqual(self.meetings(), before)
        self.assertEqual(self.post(**edit).status_code, 302)
        self.assertEqual(self.meetings()[0][1:], (self.today, "Otro motivo"))

    def test_history_correction_and_delete(self):
        past = self.today - timedelta(days=5)
        with patch("apps.core.docente_views.timezone.localdate", return_value=past):
            self.post(fecha=past.isoformat())
        pk = self.meetings()[0][0]
        self.assertContains(self.client.get(self.url), "Revisión")
        edit = dict(accion="editar", id_citacion=pk, motivo="Corrección")
        self.assertContains(self.post(**edit, fecha=(past + timedelta(days=1)).isoformat()), "hoy o posterior")
        self.assertEqual(self.post(**edit, fecha=past.isoformat()).status_code, 302)
        self.assertEqual(self.meetings()[0][1:], (past, "Corrección"))
        self.assertEqual(self.post(accion="eliminar", id_citacion=pk).status_code, 302)
        self.assertFalse(self.meetings())

    def test_access(self):
        self.assertContains(self.post(id_estudiante=-1), "no está matriculado")
        self.assertEqual(self.post(id_asignacion=-1).status_code, 403)
        self.assertEqual(self.post(accion="editar", id_citacion=-1).status_code, 404)
        for user in (self.rector, self.administrativo, self.coordinador, self.estudiante, self.acudiente):
            self.client.force_login(user)
            self.assertEqual(self.post().status_code, 403)
        self.assertFalse(self.meetings())

    def test_student_and_guardian_cannot_select_unrelated_data(self):
        self.client.post(reverse("docente_observaciones"), {**self.data, "descripcion": "Nota privada"})
        other = get_user_model().objects.create_user(username="otro", email="otro@example.org")
        other.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["estudiante"]))
        for user, route in [(other, "estudiante_observaciones"), (self.acudiente, "acudiente_observaciones")]:
            self.client.force_login(user)
            self.assertNotContains(self.client.get(reverse(route), {"estudiante_id": self.student}), "Nota privada")
        self.client.force_login(self.estudiante)
        self.assertContains(self.client.get(reverse("estudiante_observaciones")), "Nota privada")

    def test_other_teacher_cannot_access_existing_meeting(self):
        self.post()
        before = self.meetings()
        other = get_user_model().objects.create_user(username="otro", email="otro@example.org")
        other.groups.add(Group.objects.get(name=ROLE_GROUP_NAMES["docente"]))
        self.client.force_login(other)
        self.assertNotContains(self.client.get(self.url), "Revisión")
        for action in ("editar", "eliminar"):
            response = self.post(accion=action, id_citacion=before[0][0], motivo="Cambio")
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.meetings(), before)

    def test_teacher_errors_and_rollback(self):
        self.assertNotContains(self.post(id_asignacion="abc"), "invalid literal")
        with patch("apps.core.docente_views._registrar_historial", side_effect=IntegrityError("interno")):
            response = self.post()
        self.assertContains(response, "No se pudieron guardar")
        self.assertNotContains(response, "interno")
        self.assertFalse(self.meetings())

    def test_grades_and_observations(self):
        for value in ("8.001", "NaN", "-1", "11", "10.00"):
            self.client.post(reverse("docente_notas"), {
                **self.data, "valor": value, "porcentaje": "100", "tipo": "Taller",
                "id_matricula": self.enrollment.pk,
            })
        for length in (5001, 5000):
            self.client.post(reverse("docente_observaciones"), {**self.data, "descripcion": "A" * length})
        with connection.cursor() as cursor:
            cursor.execute("SELECT valor FROM nota WHERE id_matricula=%s", [self.enrollment.pk])
            self.assertEqual(list(cursor.fetchall()), [(10,)])
            cursor.execute("SELECT CHAR_LENGTH(descripcion) FROM observador WHERE id_asignacion=%s", [self.assignment.pk])
            self.assertEqual(list(cursor.fetchall()), [(5000,)])

    def test_csv(self):
        header = "nombre_estudiante;tipo;valor;porcentaje;fecha\n"
        row = f"estudiante;Taller;9;20;{self.today}\n"
        for content, expected in [
            ("", ["No procesado"]), (header, ["No procesado"]), ("tipo;tipo\n", ["No procesado"]),
            (header + row + row + row.replace(";9;", ";9.123;") + row.replace("estudiante", "nadie") + '"',
             ["Importada"] + ["Rechazada"] * 4),
        ]:
            response = self.client.post(reverse("docente_notas"), {
                "accion": "importar_csv", "id_asignacion": self.assignment.pk,
                "archivo_csv": SimpleUploadedFile("notas.csv", content.encode()),
            })
            self.assertEqual([r["estado"] for r in response.context["informe_importacion"]], expected)
