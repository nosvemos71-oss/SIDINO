import csv
from decimal import Decimal
from io import StringIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.permissions.roles import (
    ROLE_ACUDIENTE,
    ROLE_COORDINADOR,
    ROLE_DOCENTE,
    ROLE_ESTUDIANTE,
)

from .models import (
    ActividadAcademica,
    AsignacionDocente,
    Asignatura,
    Calificacion,
    Grupo,
    MatriculaGrupo,
    MAX_ACTIVITY_PDF_SIZE,
    Observacion,
    VinculoAcudiente,
)


User = get_user_model()


class TeacherAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.coordinator_group = Group.objects.get_or_create(
            name=ROLE_COORDINADOR
        )[0]
        cls.teacher_group = Group.objects.get_or_create(
            name=ROLE_DOCENTE
        )[0]
        cls.student_group = Group.objects.get_or_create(
            name="Estudiante"
        )[0]

        cls.coordinator = User.objects.create_user(
            username="coordinador_asignaciones",
            password="TestPassword123!",
        )
        cls.coordinator.groups.add(cls.coordinator_group)

        cls.teacher = User.objects.create_user(
            username="docente_asignaciones",
            password="TestPassword123!",
            first_name="Ana",
            last_name="Docente",
        )
        cls.teacher.groups.add(cls.teacher_group)

        cls.other_teacher = User.objects.create_user(
            username="otro_docente",
            password="TestPassword123!",
        )
        cls.other_teacher.groups.add(cls.teacher_group)

        cls.student = User.objects.create_user(
            username="estudiante_observaciones",
            password="TestPassword123!",
            first_name="Luis",
            last_name="Estudiante",
        )
        cls.student.groups.add(cls.student_group)

        cls.group = Grupo.objects.create(grado="6", nombre="A")
        cls.subject = Asignatura.objects.create(
            nombre="Matematicas",
            codigo="MAT-6",
        )

    def test_coordinator_can_create_assignment(self):
        self.client.force_login(self.coordinator)
        response = self.client.post(
            reverse("academics:assignment_create"),
            {
                "docente": self.teacher.pk,
                "grupo": self.group.pk,
                "asignatura": self.subject.pk,
            },
        )

        self.assertRedirects(
            response,
            reverse("academics:assignment_list"),
            fetch_redirect_response=False,
        )
        self.assertTrue(
            AsignacionDocente.objects.filter(
                docente=self.teacher,
                grupo=self.group,
                asignatura=self.subject,
                activa=True,
            ).exists()
        )

    def test_duplicate_assignment_is_rejected(self):
        AsignacionDocente.objects.create(
            docente=self.teacher,
            grupo=self.group,
            asignatura=self.subject,
        )

        with self.assertRaises(ValidationError):
            AsignacionDocente.objects.create(
                docente=self.teacher,
                grupo=self.group,
                asignatura=self.subject,
            )

    def test_assignment_only_accepts_teacher_role(self):
        student = User.objects.create_user(
            username="usuario_sin_rol_docente",
            password="TestPassword123!",
        )

        with self.assertRaises(ValidationError):
            AsignacionDocente.objects.create(
                docente=student,
                grupo=self.group,
                asignatura=self.subject,
            )

    def test_coordinator_can_retirar_assignment(self):
        assignment = AsignacionDocente.objects.create(
            docente=self.teacher,
            grupo=self.group,
            asignatura=self.subject,
        )
        self.client.force_login(self.coordinator)

        response = self.client.post(
            reverse(
                "academics:assignment_retirar",
                args=[assignment.pk],
            )
        )

        self.assertRedirects(
            response,
            reverse("academics:assignment_list"),
            fetch_redirect_response=False,
        )
        assignment.refresh_from_db()
        self.assertFalse(assignment.activa)

    def test_teacher_only_sees_own_assignments(self):
        own = AsignacionDocente.objects.create(
            docente=self.teacher,
            grupo=self.group,
            asignatura=self.subject,
        )
        other = AsignacionDocente.objects.create(
            docente=self.other_teacher,
            grupo=self.group,
            asignatura=Asignatura.objects.create(
                nombre="Lengua",
                codigo="LEN-6",
            ),
        )

        self.client.force_login(self.teacher)
        response = self.client.get(
            reverse("academics:teacher_assignments")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own.asignatura.nombre)
        self.assertNotContains(response, other.asignatura.nombre)

    def test_teacher_cannot_open_coordinator_assignment_management(self):
        self.client.force_login(self.teacher)

        self.assertEqual(
            self.client.get(
                reverse("academics:assignment_list")
            ).status_code,
            403,
        )

    def test_teacher_can_create_observation_for_assigned_group(self):
        AsignacionDocente.objects.create(
            docente=self.teacher,
            grupo=self.group,
            asignatura=self.subject,
        )
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("docente_observation_create"),
            {
                "estudiante": self.student.pk,
                "grupo": self.group.pk,
                "tipo": Observacion.TIPO_ACADEMICA,
                "descripcion": "Requiere acompañamiento académico.",
            },
        )

        self.assertRedirects(
            response,
            reverse("docente_observaciones"),
            fetch_redirect_response=False,
        )
        observacion = Observacion.objects.get(
            estudiante=self.student,
            docente=self.teacher,
            grupo=self.group,
        )
        self.assertEqual(observacion.estado, Observacion.ESTADO_PENDIENTE)

    def test_teacher_cannot_create_observation_for_unassigned_group(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("docente_observation_create"),
            {
                "estudiante": self.student.pk,
                "grupo": self.group.pk,
                "tipo": Observacion.TIPO_ACADEMICA,
                "descripcion": "Observación sin asignación.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Observacion.objects.exists())


class AcademicReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        coordinator_group = Group.objects.get_or_create(
            name=ROLE_COORDINADOR
        )[0]
        student_group = Group.objects.get_or_create(
            name=ROLE_ESTUDIANTE
        )[0]

        cls.coordinator = User.objects.create_user(
            username="coordinador_reporte",
            password="TestPassword123!",
        )
        cls.coordinator.groups.add(coordinator_group)

        cls.students = []
        for username in ("alumna_uno", "alumno_dos", "alumna_tres"):
            student = User.objects.create_user(
                username=username,
                first_name=username,
                password="TestPassword123!",
            )
            student.groups.add(student_group)
            cls.students.append(student)

        cls.group_a = Grupo.objects.create(grado="10", nombre="A")
        cls.group_b = Grupo.objects.create(grado="10", nombre="B")
        cls.math = Asignatura.objects.create(
            nombre="Matemáticas",
            codigo="MAT-10",
        )
        cls.language = Asignatura.objects.create(
            nombre="Lengua",
            codigo="LEN-10",
        )
        for student in cls.students:
            MatriculaGrupo.objects.create(
                estudiante=student,
                grupo=cls.group_a,
            )
        MatriculaGrupo.objects.create(
            estudiante=cls.students[0],
            grupo=cls.group_b,
        )
        MatriculaGrupo.objects.create(
            estudiante=cls.students[2],
            grupo=cls.group_b,
        )

        Calificacion.objects.create(
            estudiante=cls.students[0],
            grupo=cls.group_a,
            asignatura=cls.math,
            periodo=Calificacion.PERIODO_I,
            nota=Decimal("4.50"),
        )
        Calificacion.objects.create(
            estudiante=cls.students[1],
            grupo=cls.group_a,
            asignatura=cls.math,
            periodo=Calificacion.PERIODO_I,
            nota=Decimal("3.00"),
        )
        Calificacion.objects.create(
            estudiante=cls.students[2],
            grupo=cls.group_a,
            asignatura=cls.math,
            periodo=Calificacion.PERIODO_I,
            nota=None,
        )
        Calificacion.objects.create(
            estudiante=cls.students[0],
            grupo=cls.group_a,
            asignatura=cls.language,
            periodo=Calificacion.PERIODO_I,
            nota=None,
        )
        Calificacion.objects.create(
            estudiante=cls.students[0],
            grupo=cls.group_b,
            asignatura=cls.math,
            periodo=Calificacion.PERIODO_II,
            nota=Decimal("5.00"),
        )

    def test_report_filters_and_calculates_average_and_pending_count(self):
        self.client.force_login(self.coordinator)

        response = self.client.get(
            reverse("coordinador_reportes"),
            {
                "grupo": self.group_a.pk,
                "asignatura": self.math.pk,
                "periodo": Calificacion.PERIODO_I,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["module"]["stats"],
            [
                ("Registros totales", "3"),
                ("Calificaciones registradas", "2"),
                ("Pendientes", "1"),
                ("Promedio", "3.75"),
            ],
        )
        self.assertEqual(len(response.context["module"]["rows"]), 3)

    def test_unfiltered_report_summarizes_all_grade_records(self):
        self.client.force_login(self.coordinator)

        response = self.client.get(reverse("coordinador_reportes"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["module"]["stats"],
            [
                ("Registros totales", "5"),
                ("Calificaciones registradas", "3"),
                ("Pendientes", "2"),
                ("Promedio", "4.17"),
            ],
        )

    def test_group_subject_and_period_filters_work_independently(self):
        self.client.force_login(self.coordinator)
        report_url = reverse("coordinador_reportes")

        filters_and_expected_counts = (
            ({"grupo": self.group_b.pk}, "1"),
            ({"asignatura": self.language.pk}, "1"),
            ({"periodo": Calificacion.PERIODO_II}, "1"),
        )
        for filters, expected_count in filters_and_expected_counts:
            with self.subTest(filters=filters):
                response = self.client.get(report_url, filters)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.context["module"]["stats"][0][1],
                    expected_count,
                )

    def test_invalid_filter_is_reported_without_returning_unfiltered_data(self):
        self.client.force_login(self.coordinator)

        response = self.client.get(
            reverse("coordinador_reportes"),
            {"grupo": "no-es-un-grupo"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["report_filter"].errors)
        self.assertEqual(response.context["module"]["stats"][0][1], "0")

    def test_csv_export_contains_filtered_summary_and_records(self):
        self.client.force_login(self.coordinator)

        response = self.client.get(
            reverse("coordinador_reportes"),
            {
                "grupo": self.group_a.pk,
                "asignatura": self.math.pk,
                "periodo": Calificacion.PERIODO_I,
                "export": "csv",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment;", response["Content-Disposition"])
        csv_rows = list(
            csv.reader(StringIO(response.content.decode("utf-8-sig")))
        )
        self.assertIn(["Registros totales", "3"], csv_rows)
        self.assertIn(["Pendientes", "1"], csv_rows)
        self.assertIn(["Promedio", "3.75"], csv_rows)
        self.assertIn(
            [
                "alumna_uno",
                "10 A",
                "Matemáticas",
                "Calificación general",
                "Periodo I",
                "4.50",
                "Registrada",
            ],
            csv_rows,
        )

    def test_non_coordinator_cannot_view_or_export_report(self):
        self.client.force_login(self.students[0])

        self.assertEqual(
            self.client.get(reverse("coordinador_reportes")).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                reverse("coordinador_reportes"),
                {"export": "csv"},
            ).status_code,
            403,
        )

    def test_grade_rejects_out_of_range_value_and_duplicate_record(self):
        with self.assertRaises(ValidationError):
            Calificacion.objects.create(
                estudiante=self.students[2],
                grupo=self.group_b,
                asignatura=self.language,
                periodo=Calificacion.PERIODO_III,
                nota=Decimal("5.01"),
            )

        with self.assertRaises(ValidationError):
            Calificacion.objects.create(
                estudiante=self.students[0],
                grupo=self.group_a,
                asignatura=self.math,
                periodo=Calificacion.PERIODO_I,
                nota=Decimal("4.00"),
            )


class AcademicGradeAndActivityWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        teacher_group = Group.objects.get_or_create(name=ROLE_DOCENTE)[0]
        student_group = Group.objects.get_or_create(name=ROLE_ESTUDIANTE)[0]
        guardian_group = Group.objects.get_or_create(name=ROLE_ACUDIENTE)[0]

        cls.teacher = User.objects.create_user(
            username="docente_workflow",
            password="TestPassword123!",
            first_name="Diana",
            last_name="Docente",
        )
        cls.teacher.groups.add(teacher_group)

        cls.student = User.objects.create_user(
            username="estudiante_vinculado",
            password="TestPassword123!",
            first_name="Ana",
            last_name="Estudiante",
        )
        cls.student.groups.add(student_group)

        cls.other_student = User.objects.create_user(
            username="estudiante_no_vinculado",
            password="TestPassword123!",
            first_name="Bruno",
            last_name="Estudiante",
        )
        cls.other_student.groups.add(student_group)

        cls.unenrolled_student = User.objects.create_user(
            username="estudiante_sin_matricula",
            password="TestPassword123!",
        )
        cls.unenrolled_student.groups.add(student_group)

        cls.guardian = User.objects.create_user(
            username="acudiente_vinculado",
            password="TestPassword123!",
        )
        cls.guardian.groups.add(guardian_group)

        cls.other_guardian = User.objects.create_user(
            username="acudiente_no_vinculado",
            password="TestPassword123!",
        )
        cls.other_guardian.groups.add(guardian_group)

        cls.outsider_guardian = User.objects.create_user(
            username="acudiente_sin_vinculo",
            password="TestPassword123!",
        )
        cls.outsider_guardian.groups.add(guardian_group)

        cls.group = Grupo.objects.create(grado="7", nombre="A")
        cls.other_group = Grupo.objects.create(grado="7", nombre="B")
        cls.subject = Asignatura.objects.create(
            nombre="Ciencias",
            codigo="CIE-7",
        )
        cls.assignment = AsignacionDocente.objects.create(
            docente=cls.teacher,
            grupo=cls.group,
            asignatura=cls.subject,
        )
        MatriculaGrupo.objects.create(
            estudiante=cls.student,
            grupo=cls.group,
        )
        MatriculaGrupo.objects.create(
            estudiante=cls.other_student,
            grupo=cls.group,
        )
        MatriculaGrupo.objects.create(
            estudiante=cls.unenrolled_student,
            grupo=cls.other_group,
        )
        VinculoAcudiente.objects.create(
            acudiente=cls.guardian,
            estudiante=cls.student,
        )
        VinculoAcudiente.objects.create(
            acudiente=cls.other_guardian,
            estudiante=cls.other_student,
        )
        Calificacion.objects.create(
            estudiante=cls.student,
            docente=cls.teacher,
            grupo=cls.group,
            asignatura=cls.subject,
            periodo=Calificacion.PERIODO_I,
            actividad="Control propio",
            nota=Decimal("4.25"),
        )
        Calificacion.objects.create(
            estudiante=cls.other_student,
            grupo=cls.group,
            asignatura=cls.subject,
            periodo=Calificacion.PERIODO_I,
            actividad="Control de otro estudiante",
            nota=Decimal("3.50"),
        )

    def test_teacher_can_enter_multiple_grades_for_same_student(self):
        self.client.force_login(self.teacher)
        url = reverse("docente_grade_create")

        for activity, grade in (
            ("Taller 1", "4.50"),
            ("Evaluación 1", "3.75"),
        ):
            response = self.client.post(
                url,
                {
                    "asignacion": self.assignment.pk,
                    "estudiante": self.student.pk,
                    "actividad": activity,
                    "periodo": Calificacion.PERIODO_I,
                    "nota": grade,
                },
            )
            self.assertRedirects(
                response,
                reverse("docente_notas"),
                fetch_redirect_response=False,
            )

        self.assertEqual(
            Calificacion.objects.filter(
                docente=self.teacher,
                estudiante=self.student,
                grupo=self.group,
                asignatura=self.subject,
                periodo=Calificacion.PERIODO_I,
            ).count(),
            3,
        )

    def test_teacher_cannot_grade_student_outside_assigned_group(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("docente_grade_create"),
            {
                "asignacion": self.assignment.pk,
                "estudiante": self.unenrolled_student.pk,
                "actividad": "Prueba",
                "periodo": Calificacion.PERIODO_I,
                "nota": "4.00",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Calificacion.objects.filter(actividad="Prueba").exists()
        )

    def test_teacher_cannot_use_another_teachers_assignment(self):
        other_teacher = User.objects.create_user(
            username="otro_docente_workflow",
            password="TestPassword123!",
        )
        other_teacher.groups.add(Group.objects.get(name=ROLE_DOCENTE))
        other_assignment = AsignacionDocente.objects.create(
            docente=other_teacher,
            grupo=self.other_group,
            asignatura=self.subject,
        )
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("docente_grade_create"),
            {
                "asignacion": other_assignment.pk,
                "estudiante": self.unenrolled_student.pk,
                "actividad": "Prueba ajena",
                "periodo": Calificacion.PERIODO_I,
                "nota": "4.00",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Calificacion.objects.filter(actividad="Prueba ajena").exists()
        )

    def test_student_only_sees_own_grades(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("estudiante_notas"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Control propio")
        self.assertNotContains(response, "Control de otro estudiante")

    def test_guardian_only_sees_grades_for_linked_student(self):
        self.client.force_login(self.guardian)
        response = self.client.get(reverse("acudiente_notas"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ana Estudiante")
        self.assertNotContains(response, "Bruno Estudiante")

    def test_activity_upload_requires_a_real_pdf(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("docente_activity_create"),
            {
                "asignacion": self.assignment.pk,
                "titulo": "Guía de ciencias",
                "comentarios": "Resolver los ejercicios indicados.",
                "archivo_pdf": SimpleUploadedFile(
                    "guia.pdf",
                    b"not a pdf",
                    content_type="application/pdf",
                ),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ActividadAcademica.objects.exists())

    def test_activity_upload_rejects_files_over_ten_megabytes(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("docente_activity_create"),
            {
                "asignacion": self.assignment.pk,
                "titulo": "PDF demasiado grande",
                "comentarios": "Archivo de prueba.",
                "archivo_pdf": SimpleUploadedFile(
                    "grande.pdf",
                    b"%PDF-" + b"x" * MAX_ACTIVITY_PDF_SIZE,
                    content_type="application/pdf",
                ),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ActividadAcademica.objects.exists())

    def test_teacher_can_publish_pdf_activity_for_assigned_group(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.client.force_login(self.teacher)
                response = self.client.post(
                    reverse("docente_activity_create"),
                    {
                        "asignacion": self.assignment.pk,
                        "titulo": "Guía de ciencias",
                        "comentarios": "Resolver los ejercicios indicados.",
                        "archivo_pdf": SimpleUploadedFile(
                            "guia.pdf",
                            b"%PDF-1.4 documento de prueba",
                            content_type="application/pdf",
                        ),
                    },
                )

                self.assertRedirects(
                    response,
                    reverse("docente_contenido"),
                    fetch_redirect_response=False,
                )
                activity = ActividadAcademica.objects.get(
                    titulo="Guía de ciencias",
                )
                self.assertEqual(
                    activity.comentarios,
                    "Resolver los ejercicios indicados.",
                )

    def test_student_and_linked_guardian_can_download_activity(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                activity = ActividadAcademica.objects.create(
                    asignacion=self.assignment,
                    titulo="Guía de ciencias",
                    comentarios="Resolver los ejercicios.",
                    archivo_pdf=SimpleUploadedFile(
                        "guia.pdf",
                        b"%PDF-1.4 documento de prueba",
                        content_type="application/pdf",
                    ),
                )
                url = reverse("activity_download", args=[activity.pk])

                for user in (self.student, self.guardian):
                    with self.subTest(user=user.username):
                        self.client.force_login(user)
                        response = self.client.get(url)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response["Content-Type"], "application/pdf")
                        self.assertEqual(
                            b"".join(response.streaming_content),
                            b"%PDF-1.4 documento de prueba",
                        )

                self.client.force_login(self.outsider_guardian)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.client.force_login(self.unenrolled_student)
                self.assertEqual(self.client.get(url).status_code, 403)
