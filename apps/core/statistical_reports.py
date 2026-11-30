"""Institutional aggregates over the original academic tables."""
import csv
import unicodedata
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django import forms
from django.db import connection
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from .academic_models import (
    AcademicCourse, AcademicEnrollment, AcademicSubject, AcademicUser, OriginalAcademicAssignment, OriginalAcademicPeriod,
)

TITLES = {
    "notas": "Rendimiento académico",
    "matriculas": "Matrículas vigentes",
    "observaciones": "Observaciones registradas",
    "citaciones": "Citaciones registradas",
}
REPORTS_BY_ROLE = {
    "coordinador": ("notas", "matriculas", "observaciones", "citaciones"),
}
SOURCES = {
    "notas": ("nota r JOIN matricula m ON m.id_matricula=r.id_matricula", "m", "r.fecha"),
    "observaciones": ("observador r", "r", "r.fecha"),
    "citaciones": ("citacion r", "r", "r.fecha"),
}
DIMENSIONS = {
    "curso": ("Curso", "a.id_curso, c.nombre, c.school_year, c.shift"),
    "materia": ("Materia", "a.id_materia, s.nombre"),
    "periodo": ("Periodo académico", "a.id_periodo, p.nombre, p.anio, p.nivel, p.tipo"),
}


class ReportForm(forms.Form):
    reporte = forms.ChoiceField(label="Tipo de reporte")
    agrupar = forms.ChoiceField(
        label="Agrupar por", choices=[(key, value[0]) for key, value in DIMENSIONS.items()], required=False,
    )
    curso = forms.ModelChoiceField(label="Curso", queryset=AcademicCourse.objects.none(), required=False)
    materia = forms.ModelChoiceField(label="Materia", queryset=AcademicSubject.objects.none(), required=False)
    docente = forms.ModelChoiceField(label="Docente", queryset=AcademicUser.objects.none(), required=False)
    periodo = forms.ModelChoiceField(label="Periodo académico", queryset=OriginalAcademicPeriod.objects.none(), required=False)
    estudiante = forms.CharField(label="Nombre del estudiante", max_length=120, required=False)
    anio = forms.IntegerField(label="Año académico", min_value=1901, max_value=2155, required=False)
    desde = forms.DateField(label="Fecha inicial", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), required=False)
    hasta = forms.DateField(label="Fecha final", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), required=False)
    tipo = forms.CharField(label="Tipo de nota", max_length=60, required=False)
    minima = forms.DecimalField(label="Calificación desde", min_value=0, max_value=10, decimal_places=2, required=False)
    maxima = forms.DecimalField(label="Calificación hasta", min_value=0, max_value=10, decimal_places=2, required=False)

    def __init__(self, role, data=None):
        super().__init__(data)
        allowed = REPORTS_BY_ROLE[role]
        self.fields["reporte"].choices = [(key, TITLES[key]) for key in allowed]
        self.initial.update(reporte=allowed[0], agrupar="curso")
        if (data.get("reporte") if data else allowed[0]) != "notas":
            for key in ("tipo", "minima", "maxima"):
                del self.fields[key]
        assignments = OriginalAcademicAssignment.objects.filter(teacher__role_id=4)
        self.fields["curso"].queryset = AcademicCourse.objects.filter(pk__in=assignments.values("course_id"))
        selected_course = data.get("curso", "") if data else ""
        if selected_course.isascii() and selected_course.isdecimal() and len(selected_course) <= 10:
            assignments = assignments.filter(course_id=int(selected_course))
        for field, model in (("materia", AcademicSubject), ("docente", AcademicUser), ("periodo", OriginalAcademicPeriod)):
            relation = {"materia": "subject", "docente": "teacher", "periodo": "period"}[field]
            self.fields[field].queryset = model.objects.filter(
                pk__in=assignments.values(f"{relation}_id"),
            ).order_by("name", "pk")
        self.fields["curso"].label_from_instance = lambda item: _label(item.name, item.school_year, item.shift)
        self.fields["docente"].label_from_instance = lambda item: _label(item.name, item.email)
        self.fields["periodo"].label_from_instance = lambda item: _label(item.name, item.school_year, item.level, item.kind)
        self.fields["materia"].label_from_instance = lambda item: _label(item.name, item.area)
        for key in ("curso", "materia", "docente", "periodo"):
            self.fields[key].empty_label = "Cualquiera"

    def clean(self):
        data = super().clean()
        for lower, upper in (("desde", "hasta"), ("minima", "maxima")):
            if data.get(lower) is not None and data.get(upper) is not None and data[lower] > data[upper]:
                self.add_error(upper, "El final del rango debe ser igual o posterior al inicio.")
        return data


def _label(*parts):
    return " · ".join(str(part) for part in parts if part is not None and part != "")


def _enrollment_report(data):
    records = AcademicEnrollment.valid().filter(assignment__teacher__role_id=4)
    for field, lookup in {
        "curso": "assignment__course", "materia": "assignment__subject",
        "docente": "assignment__teacher", "periodo": "assignment__period",
        "anio": "assignment__period__school_year", "estudiante": "student__name__icontains",
        "desde": "enrolled_at__gte", "hasta": "enrolled_at__lte",
    }.items():
        if data[field] is not None and data[field] != "":
            records = records.filter(**{lookup: data[field]})
    dimension = data["agrupar"] or "curso"
    relation, extras = {
        "curso": ("course", ("school_year", "shift")),
        "materia": ("subject", ()),
        "periodo": ("period", ("school_year", "level", "kind")),
    }[dimension]
    prefix = f"assignment__{relation}"
    names = [f"{prefix}__{field}" for field in ("name", *extras)]
    groups = records.values(f"{prefix}_id", *names).annotate(
        total=Count("pk"), students=Count("student_id", distinct=True),
    ).order_by(names[0], f"{prefix}_id")
    rows = [(_label(*(row[field] for field in names)), row["total"], row["students"]) for row in groups]
    distinct_students = records.aggregate(total=Count("student_id", distinct=True))["total"]
    return (
        [DIMENSIONS[dimension][0], "Registros", "Estudiantes distintos"],
        rows, [("Registros", sum(row[1] for row in rows)), ("Estudiantes distintos", distinct_students)],
    )


def _report_data(data):
    key = data["reporte"]
    if key == "matriculas":
        return _enrollment_report(data)
    source, enrollment, date_field = SOURCES[key]
    group_label, group_fields = DIMENSIONS[data["agrupar"] or "curso"]
    where = ["e.id_rol=5", "d.id_rol=4"]
    params = []
    for field, column in {
        "curso": "a.id_curso", "materia": "a.id_materia", "docente": "a.id_docente",
        "periodo": "a.id_periodo", "anio": "p.anio", "tipo": "r.tipo",
    }.items():
        value = data.get(field)
        if value is not None and value != "":
            where.append(f"{column}=%s")
            params.append(value.pk if hasattr(value, "pk") else value)
    if data["estudiante"]:
        where.append("LOCATE(LOWER(%s), LOWER(e.nombre)) > 0")
        params.append(data["estudiante"])
    for field, column, operator in (
        ("desde", date_field, ">="), ("hasta", date_field, "<="),
        ("minima", "r.valor", ">="), ("maxima", "r.valor", "<="),
    ):
        if data.get(field) is not None:
            where.append(f"{column}{operator}%s")
            params.append(data[field])

    # These tables for grades and incidents have no Django model. Each join is
    # many-to-one, so it preserves the count of source records.
    relations = f"""FROM {source}
        JOIN usuario e ON e.id_usuario={enrollment}.id_estudiante
        JOIN asignacion_academica a ON a.id_asignacion={enrollment}.id_asignacion
        JOIN usuario d ON d.id_usuario=a.id_docente
        JOIN curso c ON c.id_curso=a.id_curso
        JOIN materia s ON s.id_materia=a.id_materia
        JOIN periodo_academico p ON p.id_periodo=a.id_periodo
        WHERE {" AND ".join(where)}"""
    metrics = "COUNT(*)"
    if key == "notas":
        metrics += ", SUM(r.valor), MIN(r.valor), MAX(r.valor)"
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT {group_fields}, {metrics} {relations} GROUP BY {group_fields} ORDER BY 2, 1",
            params,
        )
        records = cursor.fetchall()
    dimensions = len(group_fields.split(", "))
    groups = [(_label(*record[1:dimensions]), record[dimensions:]) for record in records]
    total = sum(values[0] for _, values in groups)
    columns = [group_label, "Registros"]
    stats = [("Registros", total)]
    if key == "notas":
        columns += ["Promedio", "Mínima", "Máxima"]
        summed = sum(values[1] for _, values in groups)
        minimum = min((values[2] for _, values in groups), default=None)
        maximum = max((values[3] for _, values in groups), default=None)
        stats += [("Promedio", _average(summed, total)), ("Mínima", minimum), ("Máxima", maximum)]
        rows = [(name, count, _average(score, count), low, high) for name, (count, score, low, high) in groups]
    else:
        rows = [(name, *values) for name, values in groups]
    return columns, rows, stats


def _average(total, count):
    return (total / count).quantize(Decimal("0.01")) if count else None


def _value(value):
    return "Sin datos" if value is None else str(value)


def _csv_cell(value):
    if isinstance(value, Decimal):
        return format(value, "f").replace(".", ",")
    if isinstance(value, str):
        normalized = unicodedata.normalize("NFKC", value)
        if normalized.lstrip().startswith(("=", "+", "-", "@")) or normalized.startswith(("\t", "\r", "\n")):
            return "'" + value
    return _value(value)


def _export(report, kind):
    sections = report.get("sections")
    institutional = sections is not None
    filters = report["filters"]
    context = report.get("context", [])
    metadata = [
        ["SIDINO", report["title"]],
        ["Fecha de generación", timezone.localtime().strftime("%Y-%m-%d %H:%M %Z")],
    ]
    if institutional and context:
        metadata.extend([["Información general", ""], *context])
    metadata.extend([["Filtros aplicados", ""], *filters, ["Indicadores", ""], *report["stats"]])
    if not institutional:
        sections = [{"title": "", "columns": report["columns"], "rows": report["rows"]}]
    empty = "No hay resultados para los filtros seleccionados."
    if kind == "csv":
        response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
        writer = csv.writer(response, delimiter=";", lineterminator="\r\n")
        for row in metadata:
            writer.writerow([_csv_cell(value) for value in row])
        for section in sections:
            writer.writerow([])
            if section["title"]:
                writer.writerow([_csv_cell(section["title"])])
            writer.writerow(section["columns"])
            for row in section["rows"]:
                writer.writerow([_csv_cell(value) for value in row])
            if institutional and not section["rows"]:
                writer.writerow([empty])
    else:
        output = BytesIO()
        document = SimpleDocTemplate(output, pagesize=landscape(A4))
        styles = getSampleStyleSheet()
        body = styles["BodyText"]
        story = [Paragraph(escape(f"SIDINO · {report['title']}"), styles["Title"])]
        story.extend(Paragraph(escape(f"{label} · {_value(value)}" if value != "" else label), body) for label, value in metadata[1:])
        for section in sections:
            story.append(Spacer(1, 12))
            if section["title"]:
                story.append(Paragraph(escape(section["title"]), styles["Heading2"]))
            if not section["rows"]:
                story.append(Paragraph(empty, body))
                continue
            columns = section["columns"]
            if institutional:
                narrative = {"Descripción", "Motivo"}
                weights = [3 if column in narrative else 1 for column in columns]
                widths = [document.width * weight / sum(weights) for weight in weights]
            else:
                widths = [document.width * 0.4] + [document.width * 0.6 / (len(columns) - 1)] * (len(columns) - 1)
            table = LongTable(
                [[Paragraph(escape(_value(value)), body) for value in row]
                 for row in [columns, *section["rows"]]],
                colWidths=widths, repeatRows=1, splitInRow=int(institutional),
            )
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ]))
            story.append(table)
        document.build(story)
        response = HttpResponse(output.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="sidino-reporte.{kind}"'
    add_never_cache_headers(response)
    return response


def report_context(request, role):
    """Called after the dashboard has checked the user's institutional role."""
    kind = request.GET.get("formato")
    refresh = "actualizar" in request.GET and not kind
    filters = request.GET
    if refresh:
        filters = request.GET.copy()
        for key in ("materia", "docente", "periodo"):
            filters.pop(key, None)
    form = ReportForm(role, filters or None)
    valid = not refresh and form.is_bound and form.is_valid()
    report = None
    if valid:
        columns, rows, stats = _report_data(form.cleaned_data)
        applied = []
        for key, value in form.cleaned_data.items():
            if key not in {"reporte", "agrupar"} and value is not None and value != "":
                field = form.fields[key]
                label = field.label_from_instance(value) if isinstance(field, forms.ModelChoiceField) else value
                applied.append((field.label, label))
        applied.append(("Agrupación", DIMENSIONS[form.cleaned_data["agrupar"] or "curso"][0]))
        report = {
            "title": TITLES[form.cleaned_data["reporte"]], "columns": columns,
            "rows": rows, "stats": stats, "filters": applied,
        }
    if kind is not None:
        if not valid or kind not in {"pdf", "csv"}:
            return HttpResponse("Revisa los filtros y el formato de descarga.", status=400)
        return _export(report, kind)
    links = {}
    if valid:
        for format_name in ("pdf", "csv"):
            params = request.GET.copy()
            params["formato"] = format_name
            links[format_name] = "?" + params.urlencode()
    return {"report_form": form, "report": report, "export_links": links}
