import csv
import io
import json
from datetime import time
from decimal import Decimal
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from .academic_models import (
    AcademicActivity, AcademicGuardianLink, AcademicClassroom, AcademicCourse, AcademicEnrollment, AcademicSchedule, AcademicSubject,
    AcademicUser, OriginalAcademicAssignment, OriginalAcademicPeriod,
)
from .open_library import BookSearchForm, LibraryUnavailable, search_books
from .rector_reports import REPORTS
from .roles import ROLE_GROUP_NAMES
from .signals import academic_id


class LibraryServiceTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def filters(self, **values):
        form = BookSearchForm(values)
        self.assertTrue(form.is_valid(), form.errors)
        return form.cleaned_data

    @patch("apps.core.open_library.urlopen")
    def test_title_author_and_combined_queries(self, request):
        for filters, expected in (
            ({"title": "Don Quijote"}, 'title:"Don Quijote"'),
            ({"author": "Cervantes"}, 'author:"Cervantes"'),
            ({"title": "Don Quijote", "author": "Cervantes", "subject": "Ficción",
              "isbn": "978-0-06-018870-2", "language": "spa", "publish_year": 1605},
             'title:"Don Quijote" AND author:"Cervantes" AND subject:"Ficción" AND '
             'isbn:"9780060188702" AND language:"spa" AND publish_year:"1605"'),
        ):
            with self.subTest(filters=filters):
                cache.clear()
                request.return_value = io.BytesIO(b'{"numFound":0,"docs":[]}')
                self.assertEqual(search_books(self.filters(**filters))["books"], [])
                url = urlsplit(request.call_args.args[0].full_url)
                self.assertEqual((url.scheme, url.netloc, url.path), ("https", "openlibrary.org", "/search.json"))
                self.assertEqual(parse_qs(url.query)["q"], [expected])
                self.assertEqual(request.call_args.kwargs["timeout"], 5)

    @patch("apps.core.open_library.urlopen")
    def test_books_pagination_availability_and_cache(self, request):
        request.return_value = io.BytesIO(json.dumps({
            "num_found": 38, "docs": [
                {"title": "Don Quijote", "key": "/works/OL12W", "cover_i": 12, "language": ["spa"],
                 "ia": ["quijote00"], "availability": {"identifier": "quijote00", "is_readable": True}},
                {"key": "https://example.invalid", "availability": {"identifier": "other", "is_lendable": True}},
            ],
        }).encode())
        filters = self.filters(title="Don Quijote", page=2)
        result = search_books(filters)
        self.assertEqual((result["previous"], result["next"]), (1, 3))
        self.assertEqual(parse_qs(urlsplit(request.call_args.args[0].full_url).query)["page"], ["2"])
        first, second = result["books"]
        self.assertEqual(first["url"], "https://openlibrary.org/works/OL12W")
        self.assertEqual(first["cover"], "https://covers.openlibrary.org/b/id/12-M.jpg")
        self.assertEqual(first["languages"], ["Español"])
        self.assertEqual(first["access_url"], "https://archive.org/details/quijote00")
        self.assertEqual((second["title"], second["url"], second["access_url"], second["authors"]), ("", "", "", []))
        self.assertEqual(search_books(filters), result)
        request.assert_called_once()

    @patch("apps.core.open_library.urlopen")
    def test_invalid_responses_and_connection_failures(self, request):
        for response, error in (
            (b"invalid JSON", None), (b'{"docs":false,"numFound":0}', None),
            (b"", TimeoutError()), (b"", URLError("offline")),
            (b"", HTTPError("", 503, "Unavailable", {}, None)),
        ):
            with self.subTest(error=error, response=response):
                cache.clear()
                request.return_value = io.BytesIO(response)
                request.side_effect = error
                with self.assertRaises(LibraryUnavailable):
                    search_books(self.filters(author="Cervantes"))

    @patch("apps.core.open_library.urlopen")
    def test_rate_limit_backoff_and_parameter_validation(self, request):
        request.side_effect = HTTPError("", 429, "Too Many Requests", {"Retry-After": "120"}, None)
        with self.assertRaisesMessage(LibraryUnavailable, "limitó"):
            search_books(self.filters(author="Cervantes"))
        with self.assertRaises(LibraryUnavailable):
            search_books(self.filters(title="Don Quijote"))
        request.assert_called_once()
        self.assertFalse(BookSearchForm({"isbn": "20", "page": 101, "language": "xx"}).is_valid())


class DashboardFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        for role, name in ROLE_GROUP_NAMES.items():
            user = User.objects.create_user(username=role, email=f"{role}@example.invalid")
            user.groups.add(Group.objects.get(name=name))
            setattr(cls, role, user)
        cls.other_teacher = User.objects.create_user(username="otro", email="otro@example.invalid")
        cls.other_teacher.groups.add(Group.objects.get(name="Docente"))
        cls.estudiante_id = academic_id(cls.estudiante, "estudiante")
        cls.course = AcademicCourse.objects.create(name="=Curso A", school_year=2026)
        cls.other_course = AcademicCourse.objects.create(name="Curso B", school_year=2026)
        cls.subject = AcademicSubject.objects.create(name="Matemáticas")
        cls.other_subject = AcademicSubject.objects.create(name="Literatura")
        cls.period = OriginalAcademicPeriod.objects.create(name="Primero", level="Básica", kind="Trimestre", school_year=2026)
        second = OriginalAcademicPeriod.objects.create(name="Segundo", level="Básica", kind="Trimestre", school_year=2026)
        room = AcademicClassroom.objects.create(name="Aula", capacity=20)
        schedule = AcademicSchedule.objects.create(weekday="Lunes", start_time=time(8), end_time=time(9))
        cls.assignment = OriginalAcademicAssignment.objects.create(
            teacher_id=academic_id(cls.docente, "docente"),
            course=cls.course, subject=cls.subject, period=cls.period, classroom=room, schedule=schedule,
        )
        cls.other_assignment = OriginalAcademicAssignment.objects.create(
            teacher_id=academic_id(cls.other_teacher, "docente"),
            course=cls.other_course, subject=cls.other_subject, period=second, classroom=room, schedule=schedule,
        )
        cls.enrollment = AcademicEnrollment.objects.create(student_id=cls.estudiante_id, assignment=cls.assignment, status="activa")
        other_enrollment = AcademicEnrollment.objects.create(student_id=cls.estudiante_id, assignment=cls.other_assignment, status="activa")
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO nota (id_matricula, valor, tipo, porcentaje, fecha) VALUES (%s,%s,%s,%s,%s)",
                [(cls.enrollment.pk, score, kind, 20, day) for score, kind, day in
                 ((0, "Parcial", "2026-03-01"), (8, "Parcial", "2026-03-02"), (10, "Taller", "2026-04-01"))]
                + [(other_enrollment.pk, 9, "Parcial", 20, "2026-03-03")],
            )
            cursor.execute("INSERT INTO observador (id_estudiante,id_asignacion,descripcion,fecha) VALUES (%s,%s,%s,%s)",
                           [cls.estudiante_id, cls.assignment.pk, "Observación de prueba", "2026-03-01"])
            cursor.execute("INSERT INTO citacion (id_estudiante,id_asignacion,motivo,fecha) VALUES (%s,%s,%s,%s)",
                           [cls.estudiante_id, cls.assignment.pk, "Citación de prueba", "2026-03-01"])

    @patch("apps.core.docente_views.search_books")
    def test_library_permission_and_read_only_routes(self, search):
        path = reverse("docente_contenido")
        for role in ("rector", "coordinador", "administrativo", "estudiante", "acudiente"):
            self.client.force_login(getattr(self, role))
            self.assertEqual(self.client.get(path, {"title": "Quijote"}).status_code, 403)
        search.assert_not_called()
        self.client.force_login(self.docente)
        search.return_value = {"books": [{"title": "<script>Quijote</script>"}], "page": 1, "previous": None, "next": 2}
        response = self.client.get(path, {"title": "Quijote"})
        self.assertContains(response, "&lt;script&gt;Quijote&lt;/script&gt;")
        self.assertContains(response, "title=Quijote&amp;page=2")
        self.assertEqual(self.client.post(path, {"accion": "eliminar"}).status_code, 405)
        search.side_effect = LibraryUnavailable("Servicio temporalmente fuera de línea.")
        self.assertContains(self.client.get(path, {"title": "Quijote"}), "Servicio temporalmente fuera de línea.")

    def test_grades_filters_statistics_and_exports(self):
        self.client.force_login(self.coordinador)
        path = reverse("coordinador_reportes")
        report = self.client.get(path, {"reporte": "notas", "materia": self.subject.pk}).context["report"]
        self.assertEqual(dict(report["stats"])["Registros"], 3)
        filters = {"reporte": "notas", "curso": self.course.pk, "materia": self.subject.pk,
                   "periodo": self.period.pk, "anio": 2026, "estudiante": "estudiante",
                   "desde": "2026-03-01", "hasta": "2026-03-31", "tipo": "Parcial", "minima": "0", "maxima": "8"}
        response = self.client.get(path, filters)
        report = response.context["report"]
        self.assertEqual(dict(report["stats"]), {
            "Registros": 2, "Promedio": Decimal("4.00"), "Mínima": Decimal("0.00"), "Máxima": Decimal("8.00"),
        })
        self.assertContains(response, "=Curso A")
        download = self.client.get(path, {**filters, "formato": "csv"})
        self.assertIn("no-store", download["Cache-Control"])
        csv_rows = list(csv.reader(io.StringIO(download.content.decode("utf-8-sig")), delimiter=";"))
        self.assertIn(report["columns"], csv_rows)
        name, count, average, minimum, maximum = report["rows"][0]
        self.assertIn(["'" + name, str(count), "4,00", "0,00", "8,00"], csv_rows)
        self.assertEqual((average, minimum, maximum), (Decimal("4"), Decimal("0"), Decimal("8")))
        with patch("reportlab.rl_config.pageCompression", 0):
            pdf = self.client.get(path, {**filters, "formato": "pdf"})
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        for text in (b"SIDINO", b"=Curso A", b"Parcial", b"4.00", b"8.00"):
            self.assertIn(text, pdf.content)
        self.assertEqual(self.client.get(path, {**filters, "minima": 9, "formato": "pdf"}).status_code, 400)

    def test_report_empty_enrollment_distinct_and_dependent_choices(self):
        self.client.force_login(self.coordinador)
        path = reverse("coordinador_reportes")
        enrollments = self.client.get(path, {"reporte": "matriculas"}).context["report"]
        self.assertEqual(dict(enrollments["stats"]), {"Registros": 2, "Estudiantes distintos": 1})
        for report in ("observaciones", "citaciones"):
            result = self.client.get(path, {"reporte": report, "curso": self.course.pk}).context["report"]
            self.assertEqual(dict(result["stats"]), {"Registros": 1})
        empty = self.client.get(path, {"reporte": "notas", "estudiante": "ausente"})
        self.assertContains(empty, "No hay resultados")
        self.assertIsNone(dict(empty.context["report"]["stats"])["Promedio"])
        updated = self.client.get(path, {"reporte": "matriculas", "curso": self.course.pk, "actualizar": 1})
        self.assertEqual(list(updated.context["report_form"].fields["materia"].queryset), [self.subject])
        self.assertNotIn("minima", updated.context["report_form"].fields)
        invalid = self.client.get(path, {"reporte": "notas", "curso": self.course.pk, "materia": self.other_subject.pk})
        self.assertIn("materia", invalid.context["report_form"].errors)

    def test_report_access_and_report_types(self):
        for role in ("rector", "coordinador", "administrativo", "docente", "estudiante", "acudiente"):
            self.client.force_login(getattr(self, role))
            for target in ("rector", "coordinador"):
                path = reverse(f"{target}_reportes")
                for output in ("pdf", "csv"):
                    status = self.client.get(path, {"reporte": "notas", "formato": output, "generar": "1"}).status_code
                    self.assertEqual(status, 200 if role == target else 403)
        self.client.force_login(self.rector)
        self.assertEqual(self.client.get(reverse("rector_reportes"), {"reporte": "citaciones", "formato": "csv", "generar": "1"}).status_code, 200)

    def test_existing_grade_import_validation_duplicates_and_access(self):
        path = reverse("docente_notas")
        self.client.force_login(self.docente)
        header = b"nombre_estudiante;tipo;valor;porcentaje;fecha\n"
        valid = b"estudiante;CSV;8,5;20;2026-03-02\n"
        contents = header + valid + valid + (
            b"estudiante;CSV 2;0;20;2026-03-02\n"
            b"estudiante;CSV;11;20;2026-03-02\n"
            b"estudiante;CSV;NaN;20;2026-03-02\n"
            b"estudiante;CSV;0,001;20;2026-03-02\n"
            b"estudiante;CSV;7;20;fecha-invalida\n"
            b"estudiante;;7;20;2026-03-02\n"
            b'"archivo mal cerrado\n'
        )

        def upload(assignment, payload):
            return self.client.post(path, {
                "accion": "importar_csv", "id_asignacion": assignment.pk,
                "archivo_csv": SimpleUploadedFile("notas.csv", payload),
            })

        template = self.client.get(reverse("docente_plantilla_notas_csv"))
        self.assertEqual(template.content.decode("utf-8-sig").splitlines()[0], header.decode().strip())
        self.assertEqual(upload(self.other_assignment, header + valid).status_code, 403)
        protected_client = Client(enforce_csrf_checks=True)
        protected_client.force_login(self.docente)
        self.assertEqual(protected_client.post(path, {"accion": "importar_csv"}).status_code, 403)
        result = upload(self.assignment, contents)
        self.assertEqual([row["estado"] for row in result.context["informe_importacion"]],
                         ["Importada", "Rechazada", "Importada"] + ["Rechazada"] * 6)
        self.assertContains(result, "ya aparece en el mismo archivo")
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM nota WHERE id_matricula=%s AND tipo IN ('CSV','CSV 2')", [self.enrollment.pk])
            self.assertEqual(cursor.fetchone()[0], 2)
        self.client.force_login(self.estudiante)
        self.assertEqual(self.client.get(reverse("docente_plantilla_notas_csv")).status_code, 403)
        self.assertEqual(upload(self.assignment, header + valid).status_code, 403)


    def test_rector_report_selection_and_dependencies(self):
        self.client.force_login(self.rector)
        path = reverse("rector_reportes")
        initial = self.client.get(path)
        self.assertIsNone(initial.context["report"])
        self.assertNotContains(initial, "Descargar CSV")
        self.assertEqual(len(initial.context["report_form"].fields["reporte"].choices), 16)
        changed = self.client.get(path, {"reporte": "historial", "actualizar": "reporte", "minima": 0})
        self.assertIsNone(changed.context["report"])
        self.assertEqual(set(changed.context["report_form"].fields), {"reporte", "actor", "modulo", "accion", "desde", "hasta"})

        for field, value, dependent, expected in (
            ("curso", self.course.pk, "estudiante", [self.estudiante_id]),
            ("docente", self.assignment.teacher_id, "materia", [self.subject.pk]),
            ("docente", self.assignment.teacher_id, "curso", [self.course.pk]),
            ("estudiante", self.estudiante_id, "materia", [self.subject.pk, self.other_subject.pk]),
            ("estudiante", self.estudiante_id, "periodo", [self.period.pk, self.other_assignment.period_id]),
            ("anio", 2026, "periodo", [self.period.pk, self.other_assignment.period_id]),
        ):
            with self.subTest(field=field, dependent=dependent):
                response = self.client.get(path, {"reporte": "notas", field: value, "actualizar": field})
                self.assertIsNone(response.context["report"])
                self.assertCountEqual(response.context["report_form"].fields[dependent].queryset.values_list("pk", flat=True), expected)

        self.assertIsNone(self.client.get(path, {"reporte": "notas", "curso": self.course.pk}).context["report"])
        incompatible = self.client.get(path, {
            "reporte": "notas", "generar": "1", "curso": self.course.pk, "materia": self.other_subject.pk,
        })
        self.assertIsNone(incompatible.context["report"])
        self.assertIn("materia", incompatible.context["report_form"].errors)
        self.assertEqual(self.client.get(path, {"reporte": "no-existe", "generar": "1", "formato": "pdf"}).status_code, 400)
        self.assertEqual(self.client.get(path, {"reporte": "notas", "formato": "pdf"}).status_code, 400)

    def test_rector_report_catalog_has_specific_sections(self):
        self.client.force_login(self.rector)
        path = reverse("rector_reportes")
        AcademicGuardianLink.objects.create(guardian_id=academic_id(self.acudiente, "acudiente"),
                                            student_id=self.estudiante_id, relationship="Madre")
        AcademicActivity.objects.create(actor_id=academic_id(self.rector, "rector"), action="update",
                                        module="matricula", description="Actualizó una matrícula")
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO boletin (id_estudiante,id_periodo,fecha) VALUES (%s,%s,%s)",
                           [self.estudiante_id, self.period.pk, "2026-04-01"])
            bulletin = cursor.lastrowid
            cursor.execute("SELECT id_nota FROM nota WHERE id_matricula=%s ORDER BY id_nota LIMIT 1", [self.enrollment.pk])
            note = cursor.fetchone()[0]
            cursor.execute("INSERT INTO boletin_detalle (id_boletin,id_nota) VALUES (%s,%s)", [bulletin, note])
        expected = {
            "rendimiento": ("Distribución de calificaciones", "Promedio simple", Decimal("6.75")),
            "notas": ("Detalle de calificaciones por materia y periodo", "Calificaciones registradas", 4),
            "estudiantes": ("Trayectoria de estudiantes", "Estudiantes incluidos", 1),
            "docentes": ("Rendimiento por asignación", "Docentes incluidos", 2),
            "cursos": ("Estudiantes matriculados por curso y periodo", "Cursos incluidos", 2),
            "matriculas": ("Detalle de matrículas", "Estudiantes distintos", 1),
            "materias": ("Cobertura por materia", "Materias incluidas", 2),
            "asignaciones": ("Detalle de asignaciones académicas", "Asignaciones académicas", 2),
            "periodos": ("Calendario y cobertura por periodo", "Periodos incluidos", 2),
            "horarios": ("Uso de franjas horarias", "Franjas de horario", 1),
            "salones": ("Capacidad y uso por salón", "Salones incluidos", 1),
            "acudientes": ("Estudiantes y acudientes vinculados", "Estudiantes vinculados distintos", 1),
            "observaciones": ("Observaciones registradas", "Estudiantes distintos", 1),
            "citaciones": ("Citaciones registradas", "Estudiantes distintos", 1),
            "boletines": ("Detalle de boletines emitidos", "Boletines con notas vinculadas", 1),
            "historial": ("Detalle cronológico", "Módulos afectados distintos", 1),
        }
        self.assertEqual(set(expected), set(REPORTS))
        for key, (section, stat, value) in expected.items():
            with self.subTest(report=key):
                response = self.client.get(path, {"reporte": key, "generar": "1"})
                self.assertEqual(response.status_code, 200)
                report = response.context["report"]
                self.assertEqual(dict(report["stats"])[stat], value)
                self.assertTrue(next(detail for detail in report["sections"] if detail["title"] == section)["rows"])

    def test_rector_student_grade_detail_and_export_match(self):
        self.client.force_login(self.rector)
        path = reverse("rector_reportes")
        query = {"reporte": "notas", "generar": "1", "estudiante": self.estudiante_id,
                 "curso": self.course.pk, "docente": self.assignment.teacher_id, "anio": 2026,
                 "periodo": self.period.pk, "tipo": "Parcial", "minima": 0, "maxima": 8,
                 "desde": "2026-03-01", "hasta": "2026-03-31"}
        response = self.client.get(path, query)
        report = response.context["report"]
        self.assertEqual(dict(report["stats"]), {
            "Calificaciones registradas": 2, "Promedio simple": Decimal("4"),
            "Calificación mínima": Decimal("0"), "Calificación máxima": Decimal("8"),
        })
        detail = report["sections"][-1]
        self.assertEqual(detail["rows"][0][:3], ("Matemáticas", "Primero", 2026))
        self.assertEqual([row[7] for row in detail["rows"]], [Decimal("0"), Decimal("8")])
        self.assertEqual(detail["rows"][1][8], Decimal("20"))
        self.assertContains(response, "Información general")
        csv_response = self.client.get(path, {**query, "formato": "csv"})
        raw_rows = list(csv.reader(io.StringIO(csv_response.content.decode("utf-8-sig")), delimiter=";"))
        self.assertIn(list(detail["columns"]), raw_rows)
        self.assertIn(["Matemáticas", "Primero", "2026", "estudiante", "'=Curso A", "docente",
                       "Parcial", "0,00", "20,00", "2026-03-01"], raw_rows)
        self.assertIn(["Promedio simple", "4,00"], raw_rows)
        with patch("reportlab.rl_config.pageCompression", 0):
            pdf = self.client.get(path, {**query, "formato": "pdf"})
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        for token in (b"SIDINO", b"Primero", b"Parcial", b"Promedio simple", b"4.00"):
            self.assertIn(token, pdf.content)
        empty = self.client.get(path, {**query, "tipo": "Sin coincidencias"})
        self.assertIsNone(dict(empty.context["report"]["stats"])["Promedio simple"])
        self.assertContains(empty, "No hay resultados")
        self.assertEqual(self.client.get(path, {**query, "minima": 9, "formato": "csv"}).status_code, 400)



    def test_rector_uses_direct_incident_and_bulletin_relationships(self):
        student = get_user_model().objects.create_user(username="exalumno", email="exalumno@example.invalid")
        student.groups.add(Group.objects.get(name="Estudiante"))
        student_id = academic_id(student, "estudiante")
        AcademicUser.objects.filter(pk=student_id).update(name=self.estudiante.username)
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO observador (id_estudiante,id_asignacion,descripcion,fecha) VALUES (%s,%s,%s,%s)",
                           [student_id, self.assignment.pk, "Observación histórica", "2026-03-01"])
            cursor.execute("INSERT INTO boletin (id_estudiante,id_periodo,fecha) VALUES (%s,%s,%s)",
                           [student_id, self.period.pk, "2026-03-01"])
        self.client.force_login(self.rector)
        path = reverse("rector_reportes")
        choices = self.client.get(path).context["report_form"].fields["estudiante"].choices
        labels = [label for _, label in choices]
        self.assertIn("estudiante · exalumno@example.invalid", labels)
        self.assertIn("estudiante · estudiante@example.invalid", labels)
        observations = self.client.get(path, {"reporte": "observaciones", "curso": self.course.pk,
                                                "estudiante": student_id, "generar": 1})
        self.assertContains(observations, "Observación histórica")
        self.assertEqual(dict(observations.context["report"]["stats"])["Observaciones registradas"], 1)
        bulletins = self.client.get(path, {"reporte": "boletines", "periodo": self.period.pk,
                                             "estudiante": student_id, "generar": 1})
        self.assertEqual(dict(bulletins.context["report"]["stats"])["Boletines emitidos"], 1)

