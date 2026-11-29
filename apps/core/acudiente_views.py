"""Consultas de solo lectura para el portal del acudiente.

Todas las consultas se limitan a los estudiantes que ya están relacionados
con el acudiente en acudiente_estudiante. Este módulo no crea ni modifica
relaciones, estudiantes ni registros académicos.
"""

from io import BytesIO
from xml.sax.saxutils import escape

from django.db import connection
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .roles import role_required


def _rows(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _row(sql, params=()):
    result = _rows(sql, params)
    return result[0] if result else None


def _acudiente_id(request):
    correo = (request.user.email or "").strip().lower()
    if not correo:
        return None
    row = _row(
        """SELECT id_usuario FROM usuario
           WHERE LOWER(TRIM(correo)) = %s AND id_rol = 6 LIMIT 1""",
        [correo],
    )
    return row["id_usuario"] if row else None


def _estudiantes(acudiente_id):
    if not acudiente_id:
        return []
    return _rows(
        """SELECT DISTINCT e.id_usuario AS id_estudiante, e.nombre,
                  e.correo
           FROM acudiente_estudiante ae
           INNER JOIN usuario e ON e.id_usuario = ae.id_estudiante
           WHERE ae.id_acudiente = %s AND e.id_rol = 5
           ORDER BY e.nombre""",
        [acudiente_id],
    )


def _contexto(request, seccion):
    acudiente_id = _acudiente_id(request)
    estudiantes = _estudiantes(acudiente_id)
    seleccionado = request.GET.get("estudiante_id")
    estudiante = None
    if estudiantes:
        estudiante = next(
            (e for e in estudiantes if str(e["id_estudiante"]) == str(seleccionado)),
            estudiantes[0],
        )

    context = {
        "acudiente_nombre": request.user.get_full_name() or request.user.get_username(),
        "acudiente_vinculado": bool(acudiente_id),
        "estudiantes": estudiantes,
        "estudiante": estudiante,
        "seccion": seccion,
        "sin_asociaciones": bool(acudiente_id) and not estudiantes,
    }
    return acudiente_id, estudiante, context


def _datos_estudiante(estudiante_id):
    if not estudiante_id:
        return {}
    clases = _rows(
        """SELECT DISTINCT cu.nombre AS curso, pe.nombre AS periodo,
                  pe.anio AS anio
           FROM matricula mt
           INNER JOIN asignacion_academica aa ON aa.id_asignacion = mt.id_asignacion
           INNER JOIN curso cu ON cu.id_curso = aa.id_curso
           INNER JOIN periodo_academico pe ON pe.id_periodo = aa.id_periodo
           WHERE mt.id_estudiante = %s
           ORDER BY pe.anio DESC, pe.nombre, cu.nombre""",
        [estudiante_id],
    )
    return {"clases": clases}


def _notas(estudiante_id, limit=None):
    if not estudiante_id:
        return []
    sql = """SELECT n.id_nota, n.valor, n.tipo, n.porcentaje, n.fecha,
                    ma.nombre AS materia, cu.nombre AS curso,
                    pe.nombre AS periodo, pe.anio AS anio
             FROM nota n
             INNER JOIN matricula mt ON mt.id_matricula = n.id_matricula
             INNER JOIN asignacion_academica aa ON aa.id_asignacion = mt.id_asignacion
             INNER JOIN materia ma ON ma.id_materia = aa.id_materia
             INNER JOIN curso cu ON cu.id_curso = aa.id_curso
             INNER JOIN periodo_academico pe ON pe.id_periodo = aa.id_periodo
             WHERE mt.id_estudiante = %s
             ORDER BY n.fecha DESC, ma.nombre"""
    if limit:
        sql += " LIMIT %s"
        return _rows(sql, [estudiante_id, limit])
    return _rows(sql, [estudiante_id])


def _observaciones(estudiante_id, limit=None):
    if not estudiante_id:
        return []
    sql = """SELECT ob.id_observacion, ob.descripcion, ob.fecha,
                    ma.nombre AS materia, cu.nombre AS curso,
                    docente.nombre AS docente
             FROM observador ob
             INNER JOIN asignacion_academica aa ON aa.id_asignacion = ob.id_asignacion
             INNER JOIN materia ma ON ma.id_materia = aa.id_materia
             INNER JOIN curso cu ON cu.id_curso = aa.id_curso
             LEFT JOIN usuario docente ON docente.id_usuario = aa.id_docente
             WHERE ob.id_estudiante = %s
             ORDER BY ob.fecha DESC, ob.id_observacion DESC"""
    if limit:
        sql += " LIMIT %s"
        return _rows(sql, [estudiante_id, limit])
    return _rows(sql, [estudiante_id])


def _citaciones(estudiante_id, limit=None):
    if not estudiante_id:
        return []
    sql = """SELECT ci.id_citacion, ci.motivo, ci.fecha,
                    ma.nombre AS materia, cu.nombre AS curso,
                    docente.nombre AS docente
             FROM citacion ci
             INNER JOIN asignacion_academica aa ON aa.id_asignacion = ci.id_asignacion
             INNER JOIN materia ma ON ma.id_materia = aa.id_materia
             INNER JOIN curso cu ON cu.id_curso = aa.id_curso
             LEFT JOIN usuario docente ON docente.id_usuario = aa.id_docente
             WHERE ci.id_estudiante = %s
             ORDER BY ci.fecha DESC, ci.id_citacion DESC"""
    if limit:
        sql += " LIMIT %s"
        return _rows(sql, [estudiante_id, limit])
    return _rows(sql, [estudiante_id])


def _boletines(estudiante_id):
    if not estudiante_id:
        return []
    return _rows(
        """SELECT b.id_boletin, b.fecha, p.nombre AS periodo, p.anio AS anio,
                  (SELECT COUNT(*) FROM boletin_detalle bd
                   WHERE bd.id_boletin = b.id_boletin) AS total_notas
           FROM boletin b
           INNER JOIN periodo_academico p ON p.id_periodo = b.id_periodo
           WHERE b.id_estudiante = %s
           ORDER BY p.anio DESC, b.fecha DESC, b.id_boletin DESC""",
        [estudiante_id],
    )


@role_required("acudiente")
@require_GET
def dashboard_acudiente(request):
    acudiente_id, estudiante, context = _contexto(request, "inicio")
    if estudiante:
        student_id = estudiante["id_estudiante"]
        notas = _notas(student_id)
        observaciones = _observaciones(student_id)
        citaciones = _citaciones(student_id)
        boletines = _boletines(student_id)
        context.update(_datos_estudiante(student_id))
        context.update({
            "total_notas": len(notas),
            "promedio_notas": round(sum(float(n["valor"]) for n in notas) / len(notas), 2) if notas else None,
            "total_observaciones": len(observaciones),
            "total_citaciones": len(citaciones),
            "total_boletines": len(boletines),
            "notas_recientes": notas[:5],
            "observaciones_recientes": observaciones[:3],
            "citaciones_recientes": citaciones[:3],
        })
    else:
        context.update({
            "total_notas": 0,
            "promedio_notas": None,
            "total_observaciones": 0,
            "total_citaciones": 0,
            "total_boletines": 0,
            "notas_recientes": [],
            "observaciones_recientes": [],
            "citaciones_recientes": [],
            "clases": [],
        })
    return render(request, "dashboards/acudiente.html", context)


@role_required("acudiente")
@require_GET
def acudiente_notas(request):
    _, estudiante, context = _contexto(request, "notas")
    context["notas"] = _notas(estudiante["id_estudiante"]) if estudiante else []
    return render(request, "dashboards/acudiente_modulo.html", context)


@role_required("acudiente")
@require_GET
def acudiente_observaciones(request):
    _, estudiante, context = _contexto(request, "observaciones")
    context["observaciones"] = _observaciones(estudiante["id_estudiante"]) if estudiante else []
    return render(request, "dashboards/acudiente_modulo.html", context)


@role_required("acudiente")
@require_GET
def acudiente_citaciones(request):
    _, estudiante, context = _contexto(request, "citaciones")
    context["citaciones"] = _citaciones(estudiante["id_estudiante"]) if estudiante else []
    return render(request, "dashboards/acudiente_modulo.html", context)


@role_required("acudiente")
@require_GET
def acudiente_boletines(request):
    _, estudiante, context = _contexto(request, "boletines")
    context["boletines"] = _boletines(estudiante["id_estudiante"]) if estudiante else []
    return render(request, "dashboards/acudiente_modulo.html", context)


@role_required("acudiente")
@require_GET
def acudiente_descargar_boletin(request, boletin_id):
    acudiente_id, _, _ = _contexto(request, "boletines")
    if not acudiente_id:
        raise Http404("No se encontró el acudiente vinculado.")

    boletin = _row(
        """SELECT b.id_boletin, b.id_estudiante, b.fecha,
                  e.nombre AS estudiante, p.nombre AS periodo, p.anio AS anio
           FROM boletin b
           INNER JOIN usuario e ON e.id_usuario = b.id_estudiante
           INNER JOIN periodo_academico p ON p.id_periodo = b.id_periodo
           INNER JOIN acudiente_estudiante ae ON ae.id_estudiante = b.id_estudiante
           WHERE b.id_boletin = %s AND ae.id_acudiente = %s AND e.id_rol = 5""",
        [boletin_id, acudiente_id],
    )
    if not boletin:
        raise Http404("El boletín no existe o no pertenece a un estudiante asociado a este acudiente.")

    detalle = _rows(
        """SELECT n.valor, n.tipo, n.porcentaje, n.fecha,
                  ma.nombre AS materia, cu.nombre AS curso
           FROM boletin_detalle bd
           INNER JOIN nota n ON n.id_nota = bd.id_nota
           INNER JOIN matricula mt ON mt.id_matricula = n.id_matricula
           INNER JOIN asignacion_academica aa ON aa.id_asignacion = mt.id_asignacion
           INNER JOIN materia ma ON ma.id_materia = aa.id_materia
           INNER JOIN curso cu ON cu.id_curso = aa.id_curso
           WHERE bd.id_boletin = %s AND mt.id_estudiante = %s
           ORDER BY ma.nombre, n.fecha, n.tipo""",
        [boletin_id, boletin["id_estudiante"]],
    )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=letter, rightMargin=1.7 * cm, leftMargin=1.7 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("SIDINO - Boletín académico", styles["Title"]),
        Spacer(1, 10),
        Paragraph(f"<b>Estudiante:</b> {escape(str(boletin['estudiante']))}", styles["Normal"]),
        Paragraph(f"<b>Periodo:</b> {escape(str(boletin['periodo']))} - {escape(str(boletin['anio']))}", styles["Normal"]),
        Paragraph(f"<b>Fecha de generación:</b> {boletin['fecha']}", styles["Normal"]),
        Spacer(1, 16),
    ]
    table_data = [["Materia", "Curso", "Actividad", "Nota", "Porcentaje", "Fecha"]]
    for item in detalle:
        table_data.append([
            str(item["materia"]), str(item["curso"]), str(item["tipo"]),
            str(item["valor"]), f"{item['porcentaje']}%", str(item["fecha"]),
        ])
    if len(table_data) == 1:
        table_data.append(["Sin notas vinculadas a este boletín"] + [""] * 5)
    table = Table(table_data, repeatRows=1, colWidths=[3.1*cm, 2.0*cm, 4.0*cm, 1.5*cm, 2.0*cm, 2.2*cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17477f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c7d9")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("SPAN", (0, 1), (-1, 1)) if len(table_data) == 2 and not detalle else ("LEFTPADDING", (0, 1), (-1, -1), 6),
    ]))
    elements.append(table)
    document.build(elements)
    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="boletin-{boletin_id}.pdf"'
    )
    return response
