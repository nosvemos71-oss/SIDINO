"""Read the institutional modules from the academic schema."""

from django.db import connection

from .academic_models import AcademicActivity, AcademicEnrollment, AcademicUser


def _rows(sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def _table(columns, rows, total_label):
    return {"columns": columns, "rows": rows, "stats": [(total_label, len(rows))], "live": True}


def academic_module(role, module):
    if role not in {"administrativo", "coordinador"}:
        return {}
    if module == "historial":
        role_id = 3 if role == "administrativo" else 2
        events = AcademicActivity.objects.filter(actor__role_id=role_id).select_related("actor")
        return _table(
            ["Actividad", "Usuario", "Fecha"],
            [(event.description, event.display_actor, event.created_at) for event in events],
            "Movimientos",
        )
    if (role, module) == ("administrativo", "estudiantes"):
        enrollments = AcademicEnrollment.valid().order_by("student__name", "assignment__course__name")
        rows = list(enrollments.values_list("student_id", "student__name", "assignment__course__name").distinct())
        result = _table(["Código", "Estudiante", "Curso"], rows, "Estudiantes matriculados")
        result["stats"] = [("Estudiantes matriculados", len({row[0] for row in rows}))]
        return result
    if (role, module) == ("administrativo", "boletines"):
        return _table(
            ["Estudiante", "Periodo", "Año", "Fecha"],
            _rows("""SELECT u.nombre, p.nombre, p.anio, b.fecha
                     FROM boletin b JOIN usuario u ON u.id_usuario=b.id_estudiante AND u.id_rol=5
                     JOIN periodo_academico p ON p.id_periodo=b.id_periodo
                     ORDER BY b.fecha DESC, b.id_boletin DESC"""),
            "Boletines generados",
        )
    if (role, module) == ("coordinador", "docentes"):
        teachers = AcademicUser.objects.filter(role_id=4).order_by("name", "pk")
        return _table(["Código", "Docente", "Correo"], list(teachers.values_list("pk", "name", "email")), "Docentes")
    if (role, module) == ("coordinador", "observaciones"):
        return _table(
            ["Estudiante", "Curso", "Docente", "Observación", "Fecha"],
            _rows("""SELECT e.nombre, c.nombre, d.nombre, o.descripcion, o.fecha
                     FROM observador o JOIN usuario e ON e.id_usuario=o.id_estudiante AND e.id_rol=5
                     JOIN asignacion_academica a ON a.id_asignacion=o.id_asignacion
                     JOIN curso c ON c.id_curso=a.id_curso
                     JOIN usuario d ON d.id_usuario=a.id_docente AND d.id_rol=4
                     ORDER BY o.fecha DESC, o.id_observacion DESC"""),
            "Observaciones",
        )
    if (role, module) == ("coordinador", "citaciones"):
        return _table(
            ["Estudiante", "Curso", "Motivo", "Fecha"],
            _rows("""SELECT e.nombre, c.nombre, ci.motivo, ci.fecha
                     FROM citacion ci JOIN usuario e ON e.id_usuario=ci.id_estudiante AND e.id_rol=5
                     JOIN asignacion_academica a ON a.id_asignacion=ci.id_asignacion
                     JOIN curso c ON c.id_curso=a.id_curso
                     ORDER BY ci.fecha DESC, ci.id_citacion DESC"""),
            "Citaciones registradas",
        )
    return {}
