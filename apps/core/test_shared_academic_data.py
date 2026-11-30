from datetime import date, time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .academic_models import (
    AcademicClassroom, AcademicCourse, AcademicEnrollment, AcademicGuardianLink,
    AcademicSchedule, AcademicSubject, OriginalAcademicAssignment, OriginalAcademicPeriod,
)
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
            ("docente_citaciones", {"id_estudiante": student_id, "motivo": "Citación compartida"}),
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
