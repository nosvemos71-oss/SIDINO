"""Institutional reports available only in the Rector dashboard."""
from collections import Counter, defaultdict

from django import forms
from django.db import connection
from django.db.models.expressions import RawSQL
from django.http import HttpResponse
from django.utils import timezone

from .academic_models import (
    AcademicActivity, AcademicClassroom, AcademicCourse, AcademicEnrollment,
    AcademicGuardianLink, AcademicSchedule, AcademicSubject, AcademicUser,
    OriginalAcademicAssignment, OriginalAcademicPeriod,
)
from .roles import ROLE_GROUP_NAMES
from .signals import ROLE_IDS
from .statistical_reports import TITLES, _average, _export, _label


ACADEMIC = ("curso", "docente", "estudiante", "materia", "anio", "periodo")
DATES = ("desde", "hasta")
GRADES = ("tipo", "minima", "maxima")
REPORTS = {
    "notas": ("Calificaciones", ACADEMIC + GRADES + DATES),
    "rendimiento": (TITLES["notas"], ACADEMIC + GRADES + DATES),
    "estudiantes": ("Estudiantes y trayectoria de matrícula", ACADEMIC),
    "docentes": ("Carga y seguimiento docente", ACADEMIC + ("salon",)),
    "cursos": ("Composición y rendimiento de cursos", ACADEMIC + ("salon",)),
    "matriculas": ("Matrículas", ACADEMIC + ("estado",) + DATES),
    "materias": ("Oferta de materias", ACADEMIC + ("area",)),
    "asignaciones": ("Asignaciones académicas", ACADEMIC + ("salon", "dia")),
    "periodos": ("Cobertura de periodos académicos", ACADEMIC + DATES),
    "horarios": ("Horario de clases", ACADEMIC + ("salon", "dia")),
    "salones": ("Capacidad y uso de salones", ACADEMIC + ("salon", "dia")),
    "acudientes": ("Vínculos de acudientes", ACADEMIC + ("acudiente", "parentesco")),
    "observaciones": (TITLES["observaciones"], ACADEMIC + DATES),
    "citaciones": (TITLES["citaciones"], ACADEMIC + DATES),
    "boletines": ("Emisión de boletines", ("curso", "estudiante", "anio", "periodo") + DATES),
    "historial": ("Historial de acciones", ("actor", "modulo", "accion") + DATES),
}
RELATIONS = {
    "curso": ("course", AcademicCourse, "Curso"),
    "docente": ("teacher", AcademicUser, "Docente"),
    "materia": ("subject", AcademicSubject, "Materia"),
    "periodo": ("period", OriginalAcademicPeriod, "Periodo académico"),
    "salon": ("classroom", AcademicClassroom, "Salón"),
}
DEPENDENCIES = (*RELATIONS, "estudiante", "anio")
INCIDENT_SOURCES = {"observaciones": "observador", "citaciones": "citacion"}
STATES = {"vigente": "Vigentes (según regla de matrícula)", "activa": "Activa", "retirada": "Retirada", "sin_estado": "Sin estado registrado"}
ACTIONS = {"create": "Creación", "update": "Edición", "delete": "Eliminación"}
ROLE_LABELS = {role_id: ROLE_GROUP_NAMES[role] for role, role_id in ROLE_IDS.items()}


def _entity_label(obj):
    if isinstance(obj, AcademicUser):
        return _label(obj.name, obj.email)
    if isinstance(obj, AcademicCourse):
        return _label(obj.name, obj.school_year, obj.shift)
    if isinstance(obj, OriginalAcademicPeriod):
        return _label(obj.name, obj.school_year, obj.level, obj.kind)
    if isinstance(obj, AcademicSubject):
        return _label(obj.name, obj.area)
    if isinstance(obj, AcademicClassroom):
        return _label(obj.name, obj.location)
    return str(obj)


def _assignments(data, omit=None):
    queryset = OriginalAcademicAssignment.objects.filter(teacher__role_id=4)
    options = {key: f"{relation}_id" for key, (relation, _, _) in RELATIONS.items()}
    options.update(anio="period__school_year", area="subject__area__icontains", dia="schedule__weekday")
    for key, lookup in options.items():
        if key != omit and data.get(key) not in (None, ""):
            value = data[key]
            queryset = queryset.filter(**{lookup: getattr(value, "pk", value)})
    if omit != "estudiante" and data.get("estudiante"):
        student = data["estudiante"]
        student_id = getattr(student, "pk", student)
        table = INCIDENT_SOURCES.get(data.get("reporte"))
        if table:
            related = RawSQL(f"SELECT id_asignacion FROM {table} WHERE id_estudiante=%s", (student_id,))
        else:
            related = AcademicEnrollment.objects.filter(student_id=student_id).values("assignment_id")
        queryset = queryset.filter(pk__in=related)
    return queryset


def _choices(key, selected, report_type):
    related = _assignments({**selected, "reporte": report_type}, omit=key)
    if key == "estudiante":
        students = AcademicUser.objects.filter(role_id=5)
        if any(selected.get(item) for item in DEPENDENCIES if item != key):
            table = INCIDENT_SOURCES.get(report_type)
            if table:
                scope, params = related.order_by().values("pk").query.sql_with_params()
                student_ids = RawSQL(f"SELECT id_estudiante FROM {table} WHERE id_asignacion IN ({scope})", params)
            elif report_type == "boletines" and not selected.get("curso"):
                clauses, params = [], []
                if selected.get("periodo"):
                    clauses.append("b.id_periodo=%s")
                    params.append(selected["periodo"])
                if selected.get("anio"):
                    clauses.append("p.anio=%s")
                    params.append(selected["anio"])
                conditions = " AND ".join(clauses)
                student_ids = RawSQL(
                    f"SELECT b.id_estudiante FROM boletin b JOIN periodo_academico p ON p.id_periodo=b.id_periodo WHERE {conditions}",
                    params,
                )
            else:
                student_ids = AcademicEnrollment.objects.filter(assignment__in=related).values("student_id")
            students = students.filter(pk__in=student_ids)
        return students.order_by("name", "pk")
    relation, model, _ = RELATIONS[key]
    options = model.objects.all()
    if key == "docente":
        options = options.filter(role_id=4)
    if key == "periodo" and selected.get("anio"):
        options = options.filter(school_year=selected["anio"])
    relevant = set(DEPENDENCIES) - {key}
    if key == "periodo":
        relevant.remove("anio")
    if key == "periodo" and report_type == "boletines" and selected.get("estudiante") and not selected.get("curso"):
        options = options.filter(pk__in=RawSQL(
            "SELECT id_periodo FROM boletin WHERE id_estudiante=%s", (selected["estudiante"],),
        ))
    elif any(selected.get(item) for item in relevant):
        options = options.filter(pk__in=related.values(f"{relation}_id"))
    return options.order_by("name", "pk")


class RectorReportForm(forms.Form):
    reporte = forms.ChoiceField(label="Tipo de reporte", choices=[(key, spec[0]) for key, spec in REPORTS.items()])
    anio = forms.TypedChoiceField(label="Año académico", coerce=int, required=False)
    desde = forms.DateField(label="Fecha inicial", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), required=False)
    hasta = forms.DateField(label="Fecha final", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), required=False)
    tipo = forms.CharField(label="Tipo de calificación", max_length=60, required=False)
    minima = forms.DecimalField(label="Calificación desde", min_value=0, max_value=10, decimal_places=2, required=False)
    maxima = forms.DecimalField(label="Calificación hasta", min_value=0, max_value=10, decimal_places=2, required=False)
    area = forms.CharField(label="Área", max_length=100, required=False)
    parentesco = forms.CharField(label="Parentesco", max_length=20, required=False)
    modulo = forms.CharField(label="Módulo o registro afectado", max_length=100, required=False)
    estado = forms.ChoiceField(label="Estado de matrícula", choices=[("", "Todos"), *STATES.items()], required=False)
    accion = forms.ChoiceField(label="Tipo de acción", choices=[("", "Todas"), *ACTIONS.items()], required=False)
    dia = forms.ChoiceField(label="Día de la semana", required=False)

    def __init__(self, data=None, *, refresh=None):
        super().__init__(data)
        report_type = data.get("reporte", "notas") if data else "notas"
        valid_fields = REPORTS.get(report_type, REPORTS["notas"])[1]
        self.initial["reporte"] = "notas"
        for key in set(self.fields) - {"reporte", *valid_fields}:
            del self.fields[key]
        selected = {}
        if data:
            for key in DEPENDENCIES:
                value = data.get(key, "")
                if key in valid_fields and value.isascii() and value.isdecimal() and len(value) <= 10:
                    number = int(value)
                    if 0 < number <= 2147483647 and (key != "anio" or 1901 <= number <= 2155):
                        selected[key] = number

        if refresh:
            self.data = data.copy()
            if refresh == "reporte":
                for key in valid_fields:
                    self.data.pop(key, None)
                selected.clear()
            else:
                # Preserve the newly changed criterion and keep compatible selections.
                compatible = {"anio": selected["anio"]} if "anio" in selected else {}
                keys = [refresh, *RELATIONS, "estudiante"]
                for key in dict.fromkeys(keys):
                    if key in selected and key != "anio":
                        if _choices(key, compatible, report_type).filter(pk=selected[key]).exists():
                            compatible[key] = selected[key]
                        else:
                            self.data.pop(key, None)
                selected = compatible

        for key in valid_fields:
            if key in RELATIONS or key == "estudiante":
                label = RELATIONS[key][2] if key in RELATIONS else "Estudiante"
                field = forms.ModelChoiceField(queryset=_choices(key, selected, report_type), label=label, required=False, empty_label="Cualquiera")
                field.label_from_instance = _entity_label
                self.fields[key] = field
            if key in DEPENDENCIES:
                self.fields[key].widget.attrs["data-report-dependency"] = "true"
        self.fields["reporte"].widget.attrs["data-report-dependency"] = "true"
        for key, role_id, label in (("acudiente", 6, "Acudiente"), ("actor", None, "Responsable")):
            if key in valid_fields:
                users = AcademicUser.objects.order_by("name", "pk")
                if role_id:
                    users = users.filter(role_id=role_id)
                field = forms.ModelChoiceField(queryset=users, label=label, required=False, empty_label="Cualquiera")
                field.label_from_instance = _entity_label
                self.fields[key] = field
        if "anio" in self.fields:
            years = OriginalAcademicPeriod.objects.filter(school_year__gte=1901).order_by("-school_year").values_list("school_year", flat=True).distinct()
            self.fields["anio"].choices = [("", "Cualquiera"), *((year, year) for year in years)]
        if "dia" in self.fields:
            days = AcademicSchedule.objects.order_by("weekday").values_list("weekday", flat=True).distinct()
            self.fields["dia"].choices = [("", "Cualquiera"), *((day, day) for day in days)]
        if report_type == "periodos":
            self.fields["desde"].label = "Vigencia desde"
            self.fields["hasta"].label = "Vigencia hasta"
        self.order_fields(("reporte", *valid_fields))

    def clean(self):
        data = super().clean()
        for lower, upper in (("desde", "hasta"), ("minima", "maxima")):
            if data.get(lower) is not None and data.get(upper) is not None and data[lower] > data[upper]:
                self.add_error(upper, "El final del rango debe ser igual o posterior al inicio.")
        return data


def _section(title, columns, rows):
    return {"title": title, "columns": columns, "rows": list(rows)}


def _date_filters(queryset, data, field):
    for key, comparison in (("desde", "gte"), ("hasta", "lte")):
        if data.get(key):
            queryset = queryset.filter(**{f"{field}__{comparison}": data[key]})
    return queryset


def _date_clauses(data, column):
    clauses, params = [], []
    for key, operator in (("desde", ">="), ("hasta", "<=")):
        if data.get(key):
            clauses.append(f"{column}{operator}%s")
            params.append(data[key])
    return clauses, params


def _legacy_rows(data, assignments, source):
    assignment_sql, assignment_params = assignments.order_by().values("pk").query.sql_with_params()
    clauses, params = _date_clauses(data, "r.fecha")
    if source == "notas":
        origin = "nota r JOIN matricula m ON m.id_matricula=r.id_matricula"
        student, assignment = "m.id_estudiante", "m.id_asignacion"
        detail, record_id = "r.tipo, r.valor, r.porcentaje", "r.id_nota"
        for key, operator, column in (("tipo", "=", "tipo"), ("minima", ">=", "valor"), ("maxima", "<=", "valor")):
            if data.get(key) not in (None, ""):
                clauses.append(f"r.{column}{operator}%s")
                params.append(data[key])
    else:
        student, assignment = "r.id_estudiante", "r.id_asignacion"
        origin, detail, record_id = {
            "observaciones": ("observador r", "r.descripcion", "r.id_observacion"),
            "citaciones": ("citacion r", "r.motivo", "r.id_citacion"),
        }[source]
    if data.get("estudiante"):
        clauses.append("e.id_usuario=%s")
        params.append(data["estudiante"].pk)
    filters = "".join(f" AND {clause}" for clause in clauses)
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT a.id_asignacion, e.id_usuario, e.nombre, c.id_curso, c.nombre,
                   s.id_materia, s.nombre, d.nombre, p.id_periodo, p.nombre, p.anio,
                   r.fecha, {detail}
            FROM {origin}
            JOIN usuario e ON e.id_usuario={student} AND e.id_rol=5
            JOIN asignacion_academica a ON a.id_asignacion={assignment}
            JOIN usuario d ON d.id_usuario=a.id_docente
            JOIN curso c ON c.id_curso=a.id_curso
            JOIN materia s ON s.id_materia=a.id_materia
            JOIN periodo_academico p ON p.id_periodo=a.id_periodo
            WHERE a.id_asignacion IN ({assignment_sql}){filters}
            ORDER BY s.nombre, p.anio, p.id_periodo, r.fecha, e.nombre, a.id_asignacion, {record_id}
        """, (*assignment_params, *params))
        return cursor.fetchall()


def _grade_sections(grades, *, detailed=False, by_assignment=False):
    stats = _grade_stats(grades)
    sections = []
    for title, index, columns, labels in (
        ("Rendimiento por materia y periodo", (5, 8), ("Materia", "Periodo", "Año"), (6, 9, 10)),
        ("Comparación entre periodos", (8,), ("Periodo", "Año"), (9, 10)),
        ("Rendimiento por curso", (3,), ("Curso",), (4,)),
        ("Rendimiento por estudiante", (1,), ("Estudiante",), (2,)),
    ):
        groups = defaultdict(list)
        for row in grades:
            groups[tuple(row[i] for i in index)].append(row)
        sections.append(_section(title, (*columns, "Calificaciones", "Promedio simple"), (
            (*(group[0][i] for i in labels), len(group), _grade_stats(group)[1][1])
            for group in groups.values()
        )))
    if by_assignment:
        groups = defaultdict(list)
        for row in grades:
            groups[row[0]].append(row)
        sections.append(_section("Rendimiento por asignación", (
            "Materia", "Curso", "Docente", "Periodo", "Año", "Calificaciones", "Promedio simple",
        ), ((group[0][6], group[0][4], group[0][7], group[0][9], group[0][10],
             len(group), _grade_stats(group)[1][1]) for group in groups.values())))
    if detailed:
        sections.append(_section("Detalle de calificaciones por materia y periodo", (
            "Materia", "Periodo", "Año", "Estudiante", "Curso", "Docente",
            "Tipo de nota", "Calificación", "Porcentaje (%)", "Fecha",
        ), ((row[6], row[9], row[10], row[2], row[4], row[7], *row[12:], row[11]) for row in grades)))
    elif grades:
        sections.append(_section("Distribución de calificaciones", ("Rango", "Calificaciones"), (
            (label, sum(low <= row[13] < high and row[13] <= 10 for row in grades))
            for label, low, high in (("0 a menos de 2", 0, 2), ("2 a menos de 4", 2, 4),
                                     ("4 a menos de 6", 4, 6), ("6 a menos de 8", 6, 8), ("8 a 10", 8, 11))
        )))
    return stats, sections


def _grade_stats(rows):
    scores = [row[13] for row in rows]
    return [("Calificaciones registradas", len(scores)), ("Promedio simple", _average(sum(scores), len(scores))),
            ("Calificación mínima", min(scores, default=None)), ("Calificación máxima", max(scores, default=None))]


def _incident_section(rows, source):
    return _section(TITLES[source], (
        "Estudiante", "Curso", "Materia", "Docente", "Periodo", "Año",
        "Fecha", "Descripción" if source == "observaciones" else "Motivo",
    ), ((row[2], row[4], row[6], row[7], row[9], row[10], row[11], row[12]) for row in rows))


def _enrollments(data, assignments, *, valid_only=False):
    enrollments = AcademicEnrollment.valid() if valid_only else AcademicEnrollment.objects.filter(student__role_id=5)
    enrollments = enrollments.filter(assignment__in=assignments)
    if data.get("estudiante"):
        enrollments = enrollments.filter(student=data["estudiante"])
    if data.get("estado"):
        status = data["estado"]
        if status == "vigente":
            enrollments = enrollments.exclude(status="retirada")
        elif status == "sin_estado":
            enrollments = enrollments.filter(status__isnull=True)
        else:
            enrollments = enrollments.filter(status=status)
    return _date_filters(enrollments, data, "enrolled_at").select_related(
        "student", "assignment__course", "assignment__subject", "assignment__teacher", "assignment__period",
    ).order_by("student__name", "assignment__course__name", "assignment__subject__name", "pk")


def _roster_section(rows, *, include_status=False):
    if include_status:
        return _section("Detalle de matrículas", (
            "Estudiante", "Curso", "Materia", "Docente", "Periodo", "Año", "Fecha de matrícula", "Estado",
        ), ((m.student.name, m.assignment.course.name, m.assignment.subject.name, m.assignment.teacher.name,
             m.assignment.period.name, m.assignment.period.school_year, m.enrolled_at,
             STATES.get(m.status, m.status or STATES["sin_estado"])) for m in rows))
    roster = {}
    for record in rows:
        a = record.assignment
        roster[(record.student_id, a.course_id, a.period_id)] = (
            record.student.name, a.course.name, a.period.name, a.period.school_year,
        )
    return _section("Estudiantes matriculados por curso y periodo", ("Estudiante", "Curso", "Periodo", "Año"), roster.values())


def _assignment_rows(assignments, enrollments):
    pupils = defaultdict(set)
    for enrollment in enrollments:
        pupils[enrollment.assignment_id].add(enrollment.student_id)
    return _section("Detalle de asignaciones académicas", (
        "Docente", "Curso", "Materia", "Periodo", "Año", "Horario", "Salón", "Estudiantes",
    ), ((a.teacher.name, a.course.name, a.subject.name, a.period.name, a.period.school_year,
         str(a.schedule), a.classroom.name, len(pupils[a.pk])) for a in assignments))


def _academic_overview(key, data, assignments):
    periods = OriginalAcademicPeriod.objects.all()
    if key == "periodos":
        if data.get("desde"):
            periods = periods.filter(end_date__gte=data["desde"])
        if data.get("hasta"):
            periods = periods.filter(start_date__lte=data["hasta"])
        assignments = assignments.filter(period__in=periods)
    assigned = list(assignments.select_related("teacher", "course", "subject", "period", "classroom", "schedule")
                    .order_by("teacher__name", "course__name", "subject__name", "period__school_year", "pk"))
    roster = list(_enrollments({k: v for k, v in data.items() if k not in DATES}, assignments, valid_only=True))
    stats = [("Asignaciones académicas", len(assigned)),
             ("Estudiantes matriculados distintos", len({m.student_id for m in roster})),
             ("Docentes con asignación", len({a.teacher_id for a in assigned}))]
    sections = [_assignment_rows(assigned, roster)]
    catalogue = {
        "docentes": ("docente", "teacher_id", ("Docente", "Asignaciones", "Cursos", "Materias", "Estudiantes distintos")),
        "cursos": ("curso", "course_id", ("Curso", "Jornada", "Grado", "Año del curso", "Director", "Asignaciones", "Estudiantes distintos")),
        "materias": ("materia", "subject_id", ("Materia", "Área", "Horas semanales", "Estado", "Cursos", "Docentes")),
        "periodos": ("periodo", "period_id", ("Periodo", "Año", "Nivel", "Tipo", "Inicio", "Fin", "Estado", "Asignaciones")),
        "horarios": ("horario", "schedule_id", ("Día", "Inicio", "Fin", "Asignaciones", "Salones utilizados")),
        "salones": ("salon", "classroom_id", ("Salón", "Ubicación", "Capacidad", "Estado", "Asignaciones", "Cursos")),
    }
    if key in catalogue:
        dimension, attr, columns = catalogue[key]
        groups = defaultdict(list)
        for a in assigned:
            groups[getattr(a, attr)].append(a)
        selected_scope = any(data.get(field) for field in (*DEPENDENCIES, "dia", "area") if field != dimension)
        model = AcademicSchedule if dimension == "horario" else RELATIONS[dimension][1]
        records = model.objects.all()
        if key == "docentes":
            records = records.filter(role_id=4)
        if data.get(dimension):
            records = records.filter(pk=data[dimension].pk)
        if key == "periodos":
            if data.get("anio"):
                records = records.filter(school_year=data["anio"])
                selected_scope = any(data.get(field) for field in DEPENDENCIES if field not in {"anio", dimension})
            records = records.filter(pk__in=periods)
        if key == "materias" and data.get("area"):
            records = records.filter(area__icontains=data["area"])
            selected_scope = any(data.get(field) for field in DEPENDENCIES if field != dimension)
        if key == "horarios" and data.get("dia"):
            records = records.filter(weekday=data["dia"])
            selected_scope = any(data.get(field) for field in DEPENDENCIES)
        if selected_scope:
            records = records.filter(pk__in=groups.keys())
        if key == "cursos":
            records = records.select_related("director")
        roster_by_entity = defaultdict(set)
        for enrollment in roster:
            roster_by_entity[getattr(enrollment.assignment, attr)].add(enrollment.student_id)
        rows = []
        for item in records:
            related = groups[item.pk]
            courses = len({a.course_id for a in related})
            teachers = len({a.teacher_id for a in related})
            counts = (len(related), len(roster_by_entity[item.pk]))
            if key == "docentes":
                row = (item.name, len(related), courses, len({a.subject_id for a in related}), counts[1])
            elif key == "cursos":
                row = (item.name, item.shift, item.grade, item.school_year, item.director.name if item.director else None, *counts)
            elif key == "materias":
                row = (item.name, item.area, item.weekly_hours, _active(item.is_active), courses, teachers)
            elif key == "periodos":
                row = _period_row(item, len(related))
            elif key == "horarios":
                row = (item.weekday, item.start_time, item.end_time, len(related), len({a.classroom_id for a in related}))
            else:
                row = (item.name, item.location, item.capacity, _active(item.is_active), len(related), courses)
            rows.append(row)
        section_titles = {
            "docentes": "Carga por docente", "cursos": "Composición y dirección de cursos",
            "materias": "Cobertura por materia", "periodos": "Calendario y cobertura por periodo",
            "horarios": "Uso de franjas horarias", "salones": "Capacidad y uso por salón",
        }
        sections.insert(0, _section(section_titles[key], columns, rows))
        if key == "materias":
            stats.append(("Áreas representadas", len({row[1] for row in rows if row[1]})))
        elif key == "horarios":
            stats.append(("Días con franjas registradas", len({row[0] for row in rows})))
        elif key == "salones":
            stats.append(("Capacidad total registrada", sum(row[2] for row in rows)))
        elif key == "periodos":
            stats.append(("Periodos con asignaciones", sum(bool(row[-1]) for row in rows)))
        summary_labels = {"docentes": "Docentes incluidos", "cursos": "Cursos incluidos", "materias": "Materias incluidas",
                          "periodos": "Periodos incluidos", "horarios": "Franjas de horario", "salones": "Salones incluidos"}
        stats.insert(0, (summary_labels[key], len(rows)))
    if key in {"cursos", "docentes"}:
        sections.append(_roster_section(roster))
        grades = _legacy_rows(data, assignments, "notas")
        grade_stats, grade_sections = _grade_sections(grades, by_assignment=True, detailed=key == "docentes")
        stats.extend(grade_stats)
        sections.extend(grade_sections)
        for source in ("observaciones", "citaciones"):
            incidents = _legacy_rows(data, assignments, source)
            stats.append((TITLES[source], len(incidents)))
            sections.append(_incident_section(incidents, source))
    return stats, sections


def _active(value):
    return None if value is None else ("Activo" if value else "Inactivo")


def _period_row(period, count):
    return (period.name, period.school_year, period.level, period.kind,
            period.start_date, period.end_date, _active(period.is_active), count)


def _student_report(key, data, assignments):
    enrollments = list(_enrollments(data, assignments))
    valid = [record for record in enrollments if record.status != "retirada"]
    students = {m.student_id for m in valid}
    if key == "matriculas":
        return [
            ("Matrículas por asignación", len(enrollments)),
            ("Estudiantes distintos", len({m.student_id for m in enrollments})),
            ("Matrículas activas", sum(m.status == "activa" for m in enrollments)),
            ("Matrículas retiradas", sum(m.status == "retirada" for m in enrollments)),
            ("Matrículas sin estado", sum(not m.status for m in enrollments)),
        ], [_roster_section(enrollments, include_status=True)]

    people = AcademicUser.objects.filter(role_id=5).order_by("name", "pk")
    if data.get("estudiante"):
        people = people.filter(pk=data["estudiante"].pk)
    if any(data.get(key) for key in DEPENDENCIES if key != "estudiante"):
        people = people.filter(pk__in=students)
    by_student = defaultdict(list)
    for enrollment in valid:
        by_student[enrollment.student_id].append(enrollment.assignment)
    roster = [
        (student.name, len({a.course_id for a in by_student[student.pk]}),
         len({a.subject_id for a in by_student[student.pk]}),
         len({a.period_id for a in by_student[student.pk]}))
        for student in people
    ]
    return [
        ("Estudiantes incluidos", len(roster)), ("Estudiantes con matrícula vigente", len(students)),
        ("Cursos con estudiantes matriculados", len({m.assignment.course_id for m in valid})),
    ], [
        _section("Trayectoria de estudiantes", ("Estudiante", "Cursos", "Materias", "Periodos"), roster),
        _roster_section(valid),
    ]


def _guardians(data, assignments):
    links = AcademicGuardianLink.objects.filter(guardian__role_id=6, student__role_id=5)
    if data.get("acudiente"):
        links = links.filter(guardian=data["acudiente"])
    if data.get("estudiante"):
        links = links.filter(student=data["estudiante"])
    if data.get("parentesco"):
        links = links.filter(relationship__icontains=data["parentesco"])
    if any(data.get(key) for key in DEPENDENCIES if key != "estudiante"):
        roster = _enrollments(data, assignments).order_by()
        links = links.filter(student_id__in=roster.values("student_id"))
    links = list(links.select_related("guardian", "student").order_by("guardian__name", "student__name"))
    distribution = Counter(link.relationship or "Sin parentesco registrado" for link in links)
    return [
        ("Vínculos registrados", len(links)), ("Acudientes distintos", len({r.guardian_id for r in links})),
        ("Estudiantes vinculados distintos", len({r.student_id for r in links})),
    ], [
        _section("Distribución por parentesco", ("Parentesco", "Vínculos"), sorted(distribution.items())),
        _section("Estudiantes y acudientes vinculados", ("Acudiente", "Estudiante", "Parentesco"),
                 ((r.guardian.name, r.student.name, r.relationship) for r in links)),
    ]


def _bulletins(data):
    clauses, params = _date_clauses(data, "b.fecha")
    for key, column in (("estudiante", "b.id_estudiante"), ("periodo", "b.id_periodo"), ("anio", "p.anio")):
        if data.get(key):
            value = data[key]
            clauses.append(f"{column}=%s")
            params.append(getattr(value, "pk", value))
    if data.get("curso"):
        clauses.append("""EXISTS (
            SELECT 1 FROM matricula me JOIN asignacion_academica ae ON ae.id_asignacion=me.id_asignacion
            WHERE me.id_estudiante=b.id_estudiante AND ae.id_periodo=b.id_periodo AND ae.id_curso=%s
        )""")
        params.append(data["curso"].pk)
    extra = "".join(f" AND {clause}" for clause in clauses)
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT e.id_usuario, e.nombre, p.id_periodo, p.nombre, p.anio, b.fecha,
                   (SELECT COUNT(DISTINCT bd.id_nota)
                    FROM boletin_detalle bd
                    JOIN nota n ON n.id_nota=bd.id_nota
                    JOIN matricula m ON m.id_matricula=n.id_matricula
                    JOIN asignacion_academica a ON a.id_asignacion=m.id_asignacion
                    WHERE bd.id_boletin=b.id_boletin AND m.id_estudiante=b.id_estudiante
                    AND a.id_periodo=b.id_periodo)
            FROM boletin b JOIN usuario e ON e.id_usuario=b.id_estudiante AND e.id_rol=5
            JOIN periodo_academico p ON p.id_periodo=b.id_periodo
            WHERE 1=1{extra}
            ORDER BY p.anio DESC, b.fecha DESC, b.id_boletin
        """, params)
        rows = cursor.fetchall()
    periods = defaultdict(list)
    for row in rows:
        periods[row[2]].append(row)
    return [
        ("Boletines emitidos", len(rows)), ("Estudiantes con boletín", len({row[0] for row in rows})),
        ("Boletines con notas vinculadas", sum(bool(row[6]) for row in rows)),
    ], [
        _section("Emisión por periodo", ("Periodo", "Año", "Boletines", "Estudiantes distintos"),
                 ((group[0][3], group[0][4], len(group), len({row[0] for row in group})) for group in periods.values())),
        _section("Detalle de boletines emitidos", ("Estudiante", "Periodo", "Año", "Fecha de emisión", "Calificaciones vinculadas"),
                 ((row[1], *row[3:]) for row in rows)),
    ]


def _history(data):
    records = _date_filters(AcademicActivity.objects.select_related("actor"), data, "created_at__date")
    for key, field in (("actor", "actor"), ("modulo", "module__icontains"), ("accion", "action")):
        if data.get(key):
            records = records.filter(**{field: data[key]})
    entries = list(records)
    modules = Counter(record.module for record in entries)
    return [
        ("Acciones registradas", len(entries)), ("Responsables identificados", len({r.actor_id for r in entries if r.actor_id})),
        ("Módulos afectados distintos", len(modules)),
    ], [
        _section("Actividad por módulo", ("Módulo o registro afectado", "Acciones"), modules.most_common()),
        _section("Detalle cronológico", ("Fecha y hora", "Responsable", "Rol actual", "Módulo o registro afectado", "Tipo de acción", "Descripción"),
                 ((timezone.localtime(r.created_at).strftime("%Y-%m-%d %H:%M"), r.display_actor,
                   ROLE_LABELS.get(r.actor.role_id) if r.actor else None, r.module,
                   ACTIONS.get(r.action, r.action), r.description) for r in entries)),
    ]


def _generate(data):
    key = data["reporte"]
    assignments = _assignments(data)
    if key in {"notas", "rendimiento"}:
        grades = _legacy_rows(data, assignments, "notas")
        return _grade_sections(grades, detailed=key == "notas")
    if key in {"observaciones", "citaciones"}:
        rows = _legacy_rows(data, assignments, key)
        recurring = defaultdict(list)
        for row in rows:
            recurring[(row[3], row[8])].append(row)
        return [
            (TITLES[key], len(rows)), ("Estudiantes distintos", len({row[1] for row in rows})),
            ("Cursos involucrados", len({row[3] for row in rows})),
        ], [
            _section("Frecuencia por curso y periodo", ("Curso", "Periodo", "Año", TITLES[key]),
                     ((group[0][4], group[0][9], group[0][10], len(group)) for group in recurring.values())),
            _incident_section(rows, key),
        ]
    if key in {"estudiantes", "matriculas"}:
        return _student_report(key, data, assignments)
    if key == "acudientes":
        return _guardians(data, assignments)
    if key == "boletines":
        return _bulletins(data)
    if key == "historial":
        return _history(data)
    return _academic_overview(key, data, assignments)


def rector_report_context(request):
    """Build the Rector report after its existing role check."""
    query = request.GET
    kind = query.get("formato")
    refresh = query.get("actualizar")
    form = RectorReportForm(query or None, refresh=refresh if refresh in (*DEPENDENCIES, "reporte", "1") else None)
    generated = query.get("generar") == "1" and not refresh
    if kind is not None and (kind not in {"pdf", "csv"} or not generated):
        return HttpResponse("Revisa los filtros y el formato de descarga.", status=400)
    report, links = None, {}
    if generated and form.is_valid():
        data = form.cleaned_data
        stats, sections = _generate(data)
        filters, context = [], []
        for key, item in data.items():
            if key == "reporte" or item in (None, ""):
                continue
            field = form.fields[key]
            if isinstance(field, forms.ModelChoiceField):
                label = _entity_label(item)
                context.append((field.label, label))
            else:
                label = dict(field.choices).get(item, item) if isinstance(field, forms.ChoiceField) else item
                filters.append((field.label, label))
        if data["reporte"] == "notas" and data.get("estudiante"):
            detail = sections[-1]["rows"]
            if detail:
                scope = sorted({_label(row[4], row[1], row[2]) for row in detail})
                sections.insert(0, _section("Cursos y periodos del estudiante", ("Curso, periodo y año",), ((label,) for label in scope)))
        report = {"title": REPORTS[data["reporte"]][0], "stats": stats, "sections": sections,
                  "filters": filters, "context": context}
        if kind:
            return _export(report, kind)
        for extension in ("pdf", "csv"):
            params = query.copy()
            params["formato"] = extension
            links[extension] = "?" + params.urlencode()
    elif kind:
        return HttpResponse("Revisa los filtros y el formato de descarga.", status=400)
    return {"report_form": form, "report": report, "export_links": links}

