<<<<<<< HEAD
import csv

from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render

from apps.academics.forms import AcademicReportFilterForm
from apps.academics.models import Calificacion, Observacion

from .roles import (
    ROLE_GROUP_NAMES,
    any_role_required,
    get_active_role,
    role_required,
)


def dashboard(request):
    role = get_active_role(request.user)
    if role is None:
        if request.user.is_superuser:
            return redirect("dashboard_admin")
        if request.user.is_staff:
            return redirect("admin:index")
        raise PermissionDenied
    return redirect(f"dashboard_{role}")


@staff_member_required
def dashboard_admin(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    return render(request, "dashboards/admin.html")


@role_required("rector")
def dashboard_rector(request):
    return render(request, "dashboard_preview.html")


@role_required("administrativo")
def dashboard_administrativo(request):
    return render(request, "dashboards/administrativo.html")


@role_required("coordinador")
def dashboard_coordinador(request):
    return render(request, "dashboards/coordinador.html")


@role_required("docente")
def dashboard_docente(request):
    return render(request, "dashboards/docente.html")


@role_required("estudiante")
def dashboard_estudiante(request):
    return render(request, "dashboards/estudiante.html")


@role_required("acudiente")
def dashboard_acudiente(request):
    return render(request, "dashboards/acudiente.html")

RECTOR_MODULES = {
    "usuarios": {
        "title": "Gestión de usuarios",
        "subtitle": "Administra los usuarios de la institución y sus roles de acceso.",
        "icon": "fa-users",
        "button": "Nuevo usuario",
        "stats": [
            {"label": "Usuarios registrados", "value": "248", "icon": "fa-users"},
            {"label": "Administrativos", "value": "12", "icon": "fa-user-tie"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Estudiantes", "value": "196", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Nombre", "Correo", "Rol", "Estado"],
        "rows": [
            ["Laura Méndez", "laura@sidino.edu.co", "Docente", "Activo"],
            ["Carlos Rodríguez", "carlos@sidino.edu.co", "Coordinador", "Activo"],
            ["María Torres", "maria@sidino.edu.co", "Administrativo", "Activo"],
            ["Andrés Gómez", "andres@sidino.edu.co", "Estudiante", "Activo"],
            ["Paula Ramírez", "paula@sidino.edu.co", "Acudiente", "Activo"],
        ],
        "fields": ["Nombre completo", "Correo electrónico", "Documento", "Rol", "Teléfono"],
    },

    "materias": {
        "title": "Gestión de materias",
        "subtitle": "Organiza las asignaturas que forman parte del plan académico.",
        "icon": "fa-book",
        "button": "Nueva materia",
        "stats": [
            {"label": "Total materias", "value": "18", "icon": "fa-book"},
            {"label": "Área básica", "value": "8", "icon": "fa-book-open"},
            {"label": "Área complementaria", "value": "6", "icon": "fa-puzzle-piece"},
            {"label": "Otras áreas", "value": "4", "icon": "fa-layer-group"},
        ],
        "columns": ["Materia", "Área", "Intensidad horaria", "Estado"],
        "rows": [
            ["Matemáticas", "Ciencias exactas", "5 horas", "Activa"],
            ["Lengua castellana", "Humanidades", "4 horas", "Activa"],
            ["Ciencias naturales", "Ciencias naturales", "3 horas", "Activa"],
            ["Inglés", "Idiomas", "3 horas", "Activa"],
            ["Tecnología", "Tecnología", "2 horas", "Activa"],
        ],
        "fields": ["Nombre de la materia", "Área", "Intensidad horaria", "Descripción"],
    },

    "cursos": {
        "title": "Gestión de cursos",
        "subtitle": "Administra los grados, grupos y cursos de la institución.",
        "icon": "fa-graduation-cap",
        "button": "Nuevo curso",
        "stats": [
            {"label": "Cursos registrados", "value": "12", "icon": "fa-graduation-cap"},
            {"label": "Primaria", "value": "5", "icon": "fa-child"},
            {"label": "Secundaria", "value": "5", "icon": "fa-school"},
            {"label": "Media", "value": "2", "icon": "fa-user-graduate"},
        ],
        "columns": ["Curso", "Grado", "Grupo", "Director de grupo", "Estado"],
        "rows": [
            ["Primero A", "1°", "A", "Laura Méndez", "Activo"],
            ["Segundo A", "2°", "A", "Carlos Pérez", "Activo"],
            ["Sexto A", "6°", "A", "Ana Gómez", "Activo"],
            ["Séptimo B", "7°", "B", "María Torres", "Activo"],
            ["Décimo A", "10°", "A", "Andrés Ruiz", "Activo"],
        ],
        "fields": ["Grado", "Grupo", "Director de grupo", "Jornada", "Año lectivo"],
    },

    "salones": {
        "title": "Gestión de salones",
        "subtitle": "Consulta y organiza los espacios físicos de la institución.",
        "icon": "fa-door-open",
        "button": "Nuevo salón",
        "stats": [
            {"label": "Salones registrados", "value": "20", "icon": "fa-door-open"},
            {"label": "Disponibles", "value": "5", "icon": "fa-check-circle"},
            {"label": "En uso", "value": "13", "icon": "fa-school"},
            {"label": "Especializados", "value": "2", "icon": "fa-computer"},
        ],
        "columns": ["Salón", "Capacidad", "Tipo", "Ubicación", "Estado"],
        "rows": [
            ["Aula 101", "35", "Académico", "Bloque A", "Disponible"],
            ["Aula 102", "30", "Académico", "Bloque A", "Disponible"],
            ["Laboratorio 1", "25", "Informática", "Bloque B", "En uso"],
            ["Aula 201", "40", "Académico", "Bloque B", "Disponible"],
            ["Laboratorio 2", "20", "Especializado", "Bloque C", "En uso"],
        ],
        "fields": ["Nombre del salón", "Capacidad", "Tipo de salón", "Ubicación", "Descripción"],
    },

    "horarios": {
        "title": "Gestión de horarios",
        "subtitle": "Organiza la distribución de clases, docentes, cursos y salones.",
        "icon": "fa-calendar",
        "button": "Nuevo horario",
        "stats": [
            {"label": "Horarios creados", "value": "86", "icon": "fa-calendar"},
            {"label": "Jornada mañana", "value": "48", "icon": "fa-sun"},
            {"label": "Jornada tarde", "value": "38", "icon": "fa-cloud-sun"},
            {"label": "Conflictos", "value": "2", "icon": "fa-triangle-exclamation"},
        ],
        "columns": ["Curso", "Materia", "Docente", "Día", "Hora", "Salón"],
        "rows": [
            ["6° A", "Matemáticas", "Laura Méndez", "Lunes", "7:00 - 8:00", "Aula 101"],
            ["6° A", "Inglés", "Carlos Pérez", "Lunes", "8:00 - 9:00", "Aula 102"],
            ["7° B", "Ciencias", "Ana Gómez", "Martes", "9:00 - 10:00", "Laboratorio 1"],
            ["10° A", "Tecnología", "Andrés Ruiz", "Miércoles", "10:00 - 11:00", "Laboratorio 2"],
        ],
        "fields": ["Curso", "Materia", "Docente", "Día", "Hora de inicio", "Hora de finalización", "Salón"],
    },

    "periodos": {
        "title": "Periodos académicos",
        "subtitle": "Administra los periodos, fechas y etapas del calendario escolar.",
        "icon": "fa-calendar-days",
        "button": "Nuevo periodo",
        "stats": [
            {"label": "Periodos del año", "value": "4", "icon": "fa-calendar"},
            {"label": "Periodo actual", "value": "II", "icon": "fa-clock"},
            {"label": "Finalizados", "value": "1", "icon": "fa-check-circle"},
            {"label": "Pendientes", "value": "2", "icon": "fa-hourglass"},
        ],
        "columns": ["Periodo", "Fecha de inicio", "Fecha de finalización", "Estado"],
        "rows": [
            ["Periodo I", "20/01/2026", "27/03/2026", "Finalizado"],
            ["Periodo II", "06/04/2026", "19/06/2026", "Activo"],
            ["Periodo III", "06/07/2026", "11/09/2026", "Pendiente"],
            ["Periodo IV", "14/09/2026", "27/11/2026", "Pendiente"],
        ],
        "fields": ["Nombre del periodo", "Fecha de inicio", "Fecha de finalización", "Descripción"],
    },

    "asignaciones": {
        "title": "Asignaciones académicas",
        "subtitle": "Consulta la distribución de docentes, materias y cursos.",
        "icon": "fa-clipboard-list",
        "button": "Nueva asignación",
        "stats": [
            {"label": "Asignaciones", "value": "64", "icon": "fa-clipboard-list"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Materias", "value": "18", "icon": "fa-book"},
            {"label": "Cursos", "value": "12", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Docente", "Materia", "Curso", "Horas semanales", "Estado"],
        "rows": [
            ["Laura Méndez", "Matemáticas", "6° A", "5", "Activa"],
            ["Carlos Pérez", "Inglés", "6° A", "3", "Activa"],
            ["Ana Gómez", "Ciencias naturales", "7° B", "4", "Activa"],
            ["Andrés Ruiz", "Tecnología", "10° A", "2", "Activa"],
            ["María Torres", "Lengua castellana", "8° A", "4", "Activa"],
        ],
        "fields": ["Docente", "Materia", "Curso", "Horas semanales", "Periodo"],
    },

    "matriculas": {
        "title": "Gestión de matrículas",
        "subtitle": "Consulta los procesos de matrícula y registro de estudiantes.",
        "icon": "fa-file-lines",
        "button": "Nueva matrícula",
        "stats": [
            {"label": "Matrículas", "value": "196", "icon": "fa-users"},
            {"label": "Matriculados", "value": "184", "icon": "fa-check-circle"},
            {"label": "En proceso", "value": "8", "icon": "fa-clock"},
            {"label": "Pendientes", "value": "4", "icon": "fa-file-circle-exclamation"},
        ],
        "columns": ["Estudiante", "Documento", "Curso", "Fecha de matrícula", "Estado"],
        "rows": [
            ["Andrés Gómez", "1001234567", "6° A", "20/01/2026", "Matriculado"],
            ["Sofía Ramírez", "1002345678", "7° B", "21/01/2026", "Matriculado"],
            ["Juan Martínez", "1003456789", "8° A", "22/01/2026", "En proceso"],
            ["Valentina López", "1004567890", "10° A", "23/01/2026", "Matriculado"],
        ],
        "fields": ["Nombre del estudiante", "Documento", "Curso", "Fecha", "Acudiente", "Estado"],
    },

    "acudientes": {
        "title": "Gestión de acudientes",
        "subtitle": "Administra la información de responsables y vínculos familiares.",
        "icon": "fa-user-group",
        "button": "Nuevo acudiente",
        "stats": [
            {"label": "Acudientes", "value": "173", "icon": "fa-users"},
            {"label": "Registrados", "value": "160", "icon": "fa-check-circle"},
            {"label": "Pendientes", "value": "13", "icon": "fa-clock"},
            {"label": "Estudiantes vinculados", "value": "196", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Acudiente", "Documento", "Estudiante", "Parentesco", "Teléfono"],
        "rows": [
            ["Paula Ramírez", "52345678", "Andrés Gómez", "Madre", "3001234567"],
            ["Carlos López", "80123456", "Sofía Ramírez", "Padre", "3102345678"],
            ["María Torres", "52345679", "Juan Martínez", "Madre", "3203456789"],
            ["Pedro Gómez", "80123457", "Valentina López", "Padre", "3154567890"],
        ],
        "fields": ["Nombre completo", "Documento", "Teléfono", "Correo", "Parentesco", "Estudiante"],
    },

    "historial": {
        "title": "Historial institucional",
        "subtitle": "Consulta el registro de actividades y movimientos del sistema.",
        "icon": "fa-clock-rotate-left",
        "button": "",
        "stats": [
            {"label": "Movimientos", "value": "1.248", "icon": "fa-clock"},
            {"label": "Hoy", "value": "36", "icon": "fa-calendar"},
            {"label": "Usuarios activos", "value": "18", "icon": "fa-users"},
            {"label": "Eventos registrados", "value": "100%", "icon": "fa-shield"},
        ],
        "columns": ["Usuario", "Actividad", "Módulo", "Fecha", "Estado"],
        "rows": [
            ["Carol Trujillo", "Creación de usuario", "Usuarios", "25/11/2026 08:30", "Registrado"],
            ["Laura Méndez", "Actualización de horario", "Horarios", "25/11/2026 09:10", "Registrado"],
            ["Carlos Rodríguez", "Consulta de reporte", "Reportes", "25/11/2026 10:15", "Registrado"],
            ["María Torres", "Registro de matrícula", "Matrículas", "25/11/2026 11:00", "Registrado"],
        ],
        "fields": [],
    },

    "reportes": {
        "title": "Reportes institucionales",
        "subtitle": "Visualiza información general y estadísticas académicas.",
        "icon": "fa-chart-column",
        "button": "Generar reporte",
        "stats": [
            {"label": "Estudiantes", "value": "196", "icon": "fa-graduation-cap"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Cursos", "value": "12", "icon": "fa-school"},
            {"label": "Materias", "value": "18", "icon": "fa-book"},
        ],
        "columns": ["Reporte", "Categoría", "Descripción", "Disponibilidad"],
        "rows": [
            ["Reporte de estudiantes", "Académico", "Listado general de estudiantes", "Disponible"],
            ["Reporte de docentes", "Personal", "Información del cuerpo docente", "Disponible"],
            ["Reporte de matrículas", "Administrativo", "Estado de matrículas", "Disponible"],
            ["Reporte de cursos", "Académico", "Distribución de cursos y grupos", "Disponible"],
            ["Reporte de horarios", "Académico", "Distribución de horarios", "Disponible"],
        ],
        "fields": ["Tipo de reporte", "Periodo", "Curso", "Fecha"],
    },
}


@role_required("rector")
def rector_module(request, module):
    data = RECTOR_MODULES.get(module)

    if data is None:
        return render(request, "404.html", status=404)

    context = {
        "module_key": module,
        "module": data,
    }

    return render(
        request,
        "dashboards/modules/rector/module.html",
        context,
    )


@staff_member_required
@role_required("rector")
def rector_usuarios(request):
    if not (
        request.user.is_superuser
        or request.user.has_perm("auth.view_user")
        or request.user.has_perm("auth.change_user")
    ):
        raise PermissionDenied
    return redirect("admin:auth_user_changelist")


def rector_materias(request):
    return rector_module(request, "materias")


def rector_cursos(request):
    return rector_module(request, "cursos")


def rector_salones(request):
    return rector_module(request, "salones")


def rector_horarios(request):
    return rector_module(request, "horarios")


def rector_periodos(request):
    return rector_module(request, "periodos")


def rector_asignaciones(request):
    return rector_module(request, "asignaciones")


def rector_matriculas(request):
    return rector_module(request, "matriculas")


def rector_acudientes(request):
    return rector_module(request, "acudientes")


def rector_historial(request):
    return rector_module(request, "historial")


def rector_reportes(request):
    return rector_module(request, "reportes")


# ==========================================
# MÓDULOS ADMINISTRATIVO Y COORDINADOR
# ==========================================

PANEL_MODULES = {
    "administrativo": {
        "role": "Administrativo",
        "role_description": "Gestión administrativa",
        "navigation": [
            ("Inicio", "/dashboard/administrativo/", "fa-house"),
            ("Estudiantes", "/dashboard/administrativo/estudiantes/", "fa-user-graduate"),
            ("Boletines", "/dashboard/administrativo/boletines/", "fa-file-lines"),
            ("Historial", "/dashboard/administrativo/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "estudiantes": {
                "title": "Gestión de estudiantes",
                "description": "Consulta y administra la información de los estudiantes.",
                "stats": [("Estudiantes registrados", "120"), ("Activos", "115"), ("Inactivos", "5")],
                "columns": ["Código", "Nombre", "Documento", "Curso", "Estado"],
                "rows": [
                    ["EST001", "Laura Gómez", "1001001001", "10-A", "Activo"],
                    ["EST002", "Andrés Pérez", "1001001002", "9-B", "Activo"],
                    ["EST003", "Sofía Rodríguez", "1001001003", "8-A", "Activo"],
                    ["EST004", "Daniel Martínez", "1001001004", "11-A", "Inactivo"],
                ],
            },
            "boletines": {
                "title": "Gestión de boletines",
                "description": "Consulta el estado de los boletines académicos.",
                "stats": [("Boletines generados", "95"), ("Pendientes", "12"), ("Periodos", "4")],
                "columns": ["Estudiante", "Curso", "Periodo", "Fecha", "Estado"],
                "rows": [
                    ["Laura Gómez", "10-A", "Primero", "20/03/2026", "Generado"],
                    ["Andrés Pérez", "9-B", "Primero", "20/03/2026", "Pendiente"],
                    ["Sofía Rodríguez", "8-A", "Primero", "21/03/2026", "Generado"],
                ],
            },
            "historial": {
                "title": "Historial administrativo",
                "description": "Consulta los movimientos realizados en el área administrativa.",
                "stats": [("Movimientos", "28"), ("Usuarios", "8"), ("Hoy", "3")],
                "columns": ["Actividad", "Usuario", "Fecha", "Descripción"],
                "rows": [
                    ["Registro", "Administrativo", "25/11/2026", "Registro de estudiante"],
                    ["Boletín", "Administrativo", "24/11/2026", "Generación de boletín"],
                    ["Actualización", "Administrativo", "23/11/2026", "Actualización de datos"],
                ],
            },
        },
    },

    "coordinador": {
        "role": "Coordinador",
        "role_description": "Coordinación académica",
        "navigation": [
            ("Inicio", "/dashboard/coordinador/", "fa-house"),
            ("Observaciones", "/dashboard/coordinador/observaciones/", "fa-comment-dots"),
            ("Citaciones", "/dashboard/coordinador/citaciones/", "fa-calendar-check"),
            ("Docentes", "/dashboard/coordinador/docentes/", "fa-chalkboard-user"),
            ("Asignaciones", "/dashboard/coordinador/asignaciones/", "fa-link"),
            ("Reportes", "/dashboard/coordinador/reportes/", "fa-chart-pie"),
            ("Historial", "/dashboard/coordinador/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "observaciones": {
                "title": "Observaciones académicas",
                "description": "Registra y consulta observaciones de estudiantes.",
                "stats": [("Observaciones", "32"), ("Pendientes", "8"), ("Atendidas", "24")],
                "columns": ["Estudiante", "Curso", "Docente", "Observación", "Estado"],
                "rows": [
                    ["Laura Gómez", "10-A", "Carlos Ruiz", "Seguimiento académico", "Pendiente"],
                    ["Andrés Pérez", "9-B", "Ana Torres", "Mejora en convivencia", "Atendida"],
                    ["Sofía Rodríguez", "8-A", "Luis Díaz", "Refuerzo académico", "Pendiente"],
                ],
            },
            "citaciones": {
                "title": "Citaciones",
                "description": "Consulta y organiza las citaciones institucionales.",
                "stats": [("Citaciones", "18"), ("Programadas", "10"), ("Realizadas", "8")],
                "columns": ["Estudiante", "Acudiente", "Motivo", "Fecha", "Estado"],
                "rows": [
                    ["Laura Gómez", "María Gómez", "Seguimiento académico", "28/11/2026", "Programada"],
                    ["Andrés Pérez", "Juan Pérez", "Convivencia", "29/11/2026", "Programada"],
                    ["Sofía Rodríguez", "Diana Rodríguez", "Rendimiento", "20/11/2026", "Realizada"],
                ],
            },
            "docentes": {
                "title": "Gestión de docentes",
                "description": "Consulta la información del equipo docente.",
                "stats": [("Docentes", "24"), ("Activos", "23"), ("Áreas", "8")],
                "columns": ["Código", "Nombre", "Área", "Correo", "Estado"],
                "rows": [
                    ["DOC001", "Carlos Ruiz", "Matemáticas", "carlos@sidino.edu", "Activo"],
                    ["DOC002", "Ana Torres", "Ciencias", "ana@sidino.edu", "Activo"],
                    ["DOC003", "Luis Díaz", "Lenguaje", "luis@sidino.edu", "Activo"],
                ],
            },
            "reportes": {
                "title": "Reportes académicos",
                "description": (
                    "Consulta calificaciones registradas y pendientes por "
                    "grupo, asignatura y periodo."
                ),
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "historial": {
                "title": "Historial de coordinación",
                "description": "Consulta las actividades realizadas por coordinación.",
                "stats": [("Movimientos", "42"), ("Esta semana", "12"), ("Hoy", "4")],
                "columns": ["Actividad", "Responsable", "Fecha", "Descripción"],
                "rows": [
                    ["Observación", "Coordinador", "25/11/2026", "Registro de observación"],
                    ["Citación", "Coordinador", "24/11/2026", "Programación de citación"],
                    ["Reporte", "Coordinador", "23/11/2026", "Consulta de reporte"],
                ],
            },
        },
    },
}


def _safe_csv_cell(value):
    value = str(value or "")
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


def coordinator_academic_report(request, panel):
    report_filter = AcademicReportFilterForm(request.GET)
    filters_valid = report_filter.is_valid()
    records = Calificacion.objects.select_related(
        "estudiante",
        "grupo",
        "asignatura",
    )
    selected_filters = report_filter.cleaned_data if filters_valid else {}

    if filters_valid:
        if selected_filters["grupo"]:
            records = records.filter(grupo=selected_filters["grupo"])
        if selected_filters["asignatura"]:
            records = records.filter(asignatura=selected_filters["asignatura"])
        if selected_filters["periodo"]:
            records = records.filter(periodo=selected_filters["periodo"])
    else:
        records = records.none()

    summary = records.aggregate(
        total=Count("pk"),
        registradas=Count("nota"),
        pendientes=Count("pk", filter=Q(nota__isnull=True)),
        promedio=Avg("nota"),
    )

    if request.GET.get("export") == "csv":
        if not filters_valid:
            return HttpResponseBadRequest("Los filtros del reporte no son válidos.")

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            'attachment; filename="resumen-academico.csv"'
        )
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["Resumen académico esencial"])
        writer.writerow([
            "Grupo",
            _safe_csv_cell(
                selected_filters["grupo"].etiqueta
                if selected_filters["grupo"]
                else "Todos",
            ),
        ])
        writer.writerow([
            "Asignatura",
            _safe_csv_cell(
                selected_filters["asignatura"].nombre
                if selected_filters["asignatura"]
                else "Todas",
            ),
        ])
        writer.writerow([
            "Periodo",
            _safe_csv_cell(
                selected_filters["periodo"]
                if selected_filters["periodo"]
                else "Todos",
            ),
        ])
        writer.writerow(["Registros totales", summary["total"]])
        writer.writerow(["Calificaciones registradas", summary["registradas"]])
        writer.writerow(["Pendientes", summary["pendientes"]])
        writer.writerow([
            "Promedio",
            (
                format(summary["promedio"], ".2f")
                if summary["promedio"] is not None
                else "Sin datos"
            ),
        ])
        writer.writerow([])
        writer.writerow([
            "Estudiante",
            "Grupo",
            "Asignatura",
            "Evaluación",
            "Periodo",
            "Calificación",
            "Estado",
        ])
        for record in records.order_by(
            "grupo__grado",
            "grupo__nombre",
            "asignatura__nombre",
            "actividad",
            "estudiante__last_name",
            "estudiante__first_name",
            "estudiante__username",
        ):
            writer.writerow([
                _safe_csv_cell(
                    record.estudiante.get_full_name()
                    or record.estudiante.get_username()
                ),
                _safe_csv_cell(record.grupo.etiqueta),
                _safe_csv_cell(record.asignatura.nombre),
                _safe_csv_cell(record.actividad),
                _safe_csv_cell(record.get_periodo_display()),
                format(record.nota, ".2f") if record.nota is not None else "",
                "Registrada" if record.nota is not None else "Pendiente",
            ])
        return response

    data = dict(panel["modules"]["reportes"])
    data["stats"] = [
        ("Registros totales", str(summary["total"])),
        ("Calificaciones registradas", str(summary["registradas"])),
        ("Pendientes", str(summary["pendientes"])),
        (
            "Promedio",
            (
                format(summary["promedio"], ".2f")
                if summary["promedio"] is not None
                else "Sin datos"
            ),
        ),
    ]
    data["columns"] = [
        "Estudiante",
        "Grupo",
        "Asignatura",
        "Evaluación",
        "Periodo",
        "Calificación",
        "Estado",
    ]
    data["rows"] = [
        [
            record.estudiante.get_full_name()
            or record.estudiante.get_username(),
            record.grupo.etiqueta,
            record.asignatura.nombre,
            record.actividad,
            record.get_periodo_display(),
            format(record.nota, ".2f") if record.nota is not None else "—",
            "Registrada" if record.nota is not None else "Pendiente",
        ]
        for record in records.order_by(
            "grupo__grado",
            "grupo__nombre",
            "asignatura__nombre",
            "actividad",
            "estudiante__last_name",
            "estudiante__first_name",
            "estudiante__username",
        )
    ]

    return render(request, "dashboards/modules/shared/module.html", {
        "role": panel["role"],
        "role_description": panel["role_description"],
        "navigation": panel["navigation"],
        "module": data,
        "module_key": "reportes",
        "active_url": request.path,
        "report_filter": report_filter,
    })


def panel_module(request, role, module):
    panel = PANEL_MODULES.get(role)

    if not panel:
        from django.http import Http404
        raise Http404("Módulo no encontrado")

    if get_active_role(request.user) != role:
        raise PermissionDenied

    if module not in panel["modules"]:
        from django.http import Http404
        raise Http404("Módulo no encontrado")

    if role == "coordinador" and module == "reportes":
        return coordinator_academic_report(request, panel)

    data = dict(panel["modules"][module])
    if role == "docente" and module == "observaciones":
        observaciones = Observacion.objects.filter(
            docente=request.user,
        ).select_related("estudiante", "grupo")
        data["rows"] = [
            [
                observacion.estudiante.get_full_name()
                or observacion.estudiante.get_username(),
                observacion.grupo.etiqueta,
                observacion.get_tipo_display(),
                observacion.descripcion,
                observacion.get_estado_display(),
            ]
            for observacion in observaciones
        ]
        data["stats"] = [
            ("Observaciones", str(observaciones.count())),
            (
                "Pendientes",
                str(
                    observaciones.filter(
                        estado=Observacion.ESTADO_PENDIENTE,
                    ).count()
                ),
            ),
            (
                "Atendidas",
                str(
                    observaciones.filter(
                        estado=Observacion.ESTADO_ATENDIDA,
                    ).count()
                ),
            ),
        ]

    return render(request, "dashboards/modules/shared/module.html", {
        "role": panel["role"],
        "role_description": panel["role_description"],
        "navigation": panel["navigation"],
        "module": data,
        "module_key": module,
        "active_url": request.path,
    })

# ==========================================
# MÓDULOS DOCENTE, ESTUDIANTE Y ACUDIENTE
# ==========================================

PANEL_MODULES.update({

    # ======================================
    # DOCENTE
    # ======================================
    "docente": {
        "role": "Docente",
        "role_description": "Gestión académica docente",
        "navigation": [
            ("Inicio", "/dashboard/docente/", "fa-house"),
            ("Mis clases", "/dashboard/docente/clases/", "fa-chalkboard"),
            ("Mis asignaciones", "/dashboard/docente/asignaciones/", "fa-link"),
            ("Notas", "/dashboard/docente/notas/", "fa-clipboard-list"),
            ("Observaciones", "/dashboard/docente/observaciones/", "fa-comment-dots"),
            ("Contenido", "/dashboard/docente/contenido/", "fa-book-open"),
            ("Historial", "/dashboard/docente/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "clases": {
                "title": "Mis clases",
                "description": "Consulta los cursos y asignaturas que tienes asignados.",
                "stats": [
                    ("Clases asignadas", "8"),
                    ("Cursos", "4"),
                    ("Estudiantes", "120"),
                ],
                "columns": ["Asignatura", "Curso", "Horario", "Salón", "Estado"],
                "rows": [
                    ["Matemáticas", "10-A", "Lunes 7:00 AM", "101", "Activa"],
                    ["Matemáticas", "10-B", "Martes 8:00 AM", "102", "Activa"],
                    ["Álgebra", "9-A", "Miércoles 9:00 AM", "103", "Activa"],
                ],
            },
            "notas": {
                "title": "Gestión de notas",
                "description": "Registra y consulta calificaciones por asignatura, grupo y periodo.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "observaciones": {
                "title": "Observaciones de estudiantes",
                "description": "Registra y consulta observaciones académicas y de convivencia.",
                "stats": [
                    ("Observaciones", "25"),
                    ("Pendientes", "7"),
                    ("Atendidas", "18"),
                ],
                "columns": ["Estudiante", "Curso", "Tipo", "Descripción", "Estado"],
                "rows": [
                    ["Laura Gómez", "10-A", "Académica", "Buen desempeño", "Registrada"],
                    ["Andrés Pérez", "10-A", "Convivencia", "Debe mejorar la participación", "Pendiente"],
                    ["Sofía Rodríguez", "10-B", "Académica", "Requiere refuerzo", "Registrada"],
                ],
            },
            "contenido": {
                "title": "Contenido académico",
                "description": "Publica actividades en PDF para tus grupos asignados.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "historial": {
                "title": "Historial docente",
                "description": "Consulta las actividades realizadas dentro del sistema.",
                "stats": [
                    ("Actividades", "35"),
                    ("Esta semana", "12"),
                    ("Hoy", "3"),
                ],
                "columns": ["Actividad", "Curso", "Fecha", "Descripción"],
                "rows": [
                    ["Registro de notas", "10-A", "25/11/2026", "Actualización de calificaciones"],
                    ["Observación", "10-B", "24/11/2026", "Registro de observación"],
                    ["Contenido", "9-A", "23/11/2026", "Publicación de material"],
                ],
            },
        },
    },

    # ======================================
    # ESTUDIANTE
    # ======================================
    "estudiante": {
        "role": "Estudiante",
        "role_description": "Portal académico estudiantil",
        "navigation": [
            ("Inicio", "/dashboard/estudiante/", "fa-house"),
            ("Mis notas", "/dashboard/estudiante/notas/", "fa-clipboard-list"),
            ("Contenido", "/dashboard/estudiante/contenido/", "fa-book-open"),
            ("Horarios", "/dashboard/estudiante/horarios/", "fa-calendar-days"),
            ("Boletines", "/dashboard/estudiante/boletines/", "fa-file-lines"),
            ("Observaciones", "/dashboard/estudiante/observaciones/", "fa-comment-dots"),
            ("Historial", "/dashboard/estudiante/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "notas": {
                "title": "Mis notas",
                "description": "Consulta tus calificaciones por asignatura y periodo.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "contenido": {
                "title": "Actividades",
                "description": "Consulta las actividades y archivos PDF publicados para tus grupos.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "horarios": {
                "title": "Mi horario académico",
                "description": "Consulta tus clases, horarios y salones asignados.",
                "stats": [
                    ("Asignaturas", "8"),
                    ("Días de clase", "5"),
                    ("Jornada", "Mañana"),
                ],
                "columns": ["Día", "Asignatura", "Hora", "Salón", "Docente"],
                "rows": [
                    ["Lunes", "Matemáticas", "7:00 - 8:00 AM", "101", "Carlos Ruiz"],
                    ["Martes", "Ciencias", "8:00 - 9:00 AM", "102", "Ana Torres"],
                    ["Miércoles", "Lenguaje", "9:00 - 10:00 AM", "103", "Luis Díaz"],
                ],
            },
            "boletines": {
                "title": "Mis boletines",
                "description": "Consulta el estado de tus boletines académicos.",
                "stats": [
                    ("Boletines", "2"),
                    ("Disponibles", "1"),
                    ("Pendientes", "1"),
                ],
                "columns": ["Periodo", "Fecha", "Promedio", "Estado"],
                "rows": [
                    ["Primero", "20/03/2026", "4.2", "Disponible"],
                    ["Segundo", "Pendiente", "—", "En proceso"],
                ],
            },
            "observaciones": {
                "title": "Mis observaciones",
                "description": "Consulta las observaciones registradas sobre tu proceso académico.",
                "stats": [
                    ("Observaciones", "3"),
                    ("Académicas", "2"),
                    ("Convivencia", "1"),
                ],
                "columns": ["Fecha", "Docente", "Tipo", "Descripción", "Estado"],
                "rows": [
                    ["20/11/2026", "Carlos Ruiz", "Académica", "Buen desempeño", "Registrada"],
                    ["22/11/2026", "Ana Torres", "Académica", "Participación en clase", "Registrada"],
                    ["24/11/2026", "Luis Díaz", "Convivencia", "Recomendación de mejora", "Registrada"],
                ],
            },
            "historial": {
                "title": "Mi historial académico",
                "description": "Consulta el registro de tus actividades académicas.",
                "stats": [
                    ("Registros", "12"),
                    ("Este mes", "5"),
                    ("Año lectivo", "2026"),
                ],
                "columns": ["Actividad", "Asignatura", "Fecha", "Descripción"],
                "rows": [
                    ["Calificación", "Matemáticas", "25/11/2026", "Consulta de nota"],
                    ["Boletín", "General", "20/11/2026", "Boletín disponible"],
                    ["Observación", "Ciencias", "18/11/2026", "Nueva observación"],
                ],
            },
        },
    },

    # ======================================
    # ACUDIENTE
    # ======================================
    "acudiente": {
        "role": "Acudiente",
        "role_description": "Seguimiento académico familiar",
        "navigation": [
            ("Inicio", "/dashboard/acudiente/", "fa-house"),
            ("Notas de mi hijo", "/dashboard/acudiente/notas/", "fa-clipboard-list"),
            ("Contenido", "/dashboard/acudiente/contenido/", "fa-book-open"),
            ("Observaciones", "/dashboard/acudiente/observaciones/", "fa-comment-dots"),
            ("Citaciones", "/dashboard/acudiente/citaciones/", "fa-calendar-check"),
            ("Boletines", "/dashboard/acudiente/boletines/", "fa-file-lines"),
        ],
        "modules": {
            "notas": {
                "title": "Notas de mi hijo",
                "description": "Consulta las calificaciones y el rendimiento académico.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "contenido": {
                "title": "Actividades",
                "description": "Consulta las actividades y archivos PDF de tus estudiantes vinculados.",
                "stats": [],
                "columns": [],
                "rows": [],
            },
            "observaciones": {
                "title": "Observaciones",
                "description": "Consulta las observaciones académicas y de convivencia.",
                "stats": [
                    ("Observaciones", "3"),
                    ("Académicas", "2"),
                    ("Convivencia", "1"),
                ],
                "columns": ["Fecha", "Docente", "Tipo", "Descripción", "Estado"],
                "rows": [
                    ["20/11/2026", "Carlos Ruiz", "Académica", "Buen desempeño", "Registrada"],
                    ["22/11/2026", "Ana Torres", "Académica", "Requiere refuerzo", "Registrada"],
                    ["24/11/2026", "Luis Díaz", "Convivencia", "Recomendación de mejora", "Registrada"],
                ],
            },
            "citaciones": {
                "title": "Citaciones",
                "description": "Consulta las reuniones y citaciones programadas por la institución.",
                "stats": [
                    ("Citaciones", "3"),
                    ("Pendientes", "2"),
                    ("Realizadas", "1"),
                ],
                "columns": ["Motivo", "Fecha", "Hora", "Responsable", "Estado"],
                "rows": [
                    ["Seguimiento académico", "28/11/2026", "8:00 AM", "Coordinación", "Programada"],
                    ["Reunión con docente", "30/11/2026", "9:00 AM", "Carlos Ruiz", "Programada"],
                    ["Convivencia escolar", "20/11/2026", "10:00 AM", "Coordinación", "Realizada"],
                ],
            },
            "boletines": {
                "title": "Boletines académicos",
                "description": "Consulta los boletines y resultados de cada periodo escolar.",
                "stats": [
                    ("Boletines", "2"),
                    ("Disponibles", "1"),
                    ("Pendientes", "1"),
                ],
                "columns": ["Periodo", "Fecha", "Promedio", "Estado"],
                "rows": [
                    ["Primero", "20/03/2026", "4.2", "Disponible"],
                    ["Segundo", "Pendiente", "—", "En proceso"],
                ],
            },
        },
    },

})

# ==========================================
# CONFIGURACIÓN GENERAL SIDINO
# ==========================================

@any_role_required
def configuracion(request):
    role = get_active_role(request.user)
    return render(request, "dashboards/modules/shared/configuracion.html", {
        "dashboard_url": f"/dashboard/{role}/",
        "dashboard_role": ROLE_GROUP_NAMES[role],
    })

=======
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from .forms import (InstitutionalUserForm, SubjectForm, CourseForm, ClassroomForm, AcademicPeriodForm,
                    AcademicAssignmentForm, SchoolScheduleForm, EnrollmentForm,
                    GuardianLinkForm)

from .academic_models import (
    AcademicActivity as ActivityLog,
    AcademicClassroom as Classroom,
    AcademicCourse as Course,
    AcademicEnrollment as Enrollment,
    AcademicGuardianLink as GuardianLink,
    AcademicSchedule as SchoolSchedule,
    AcademicSubject as Subject,
    AcademicUser,
    OriginalAcademicAssignment as AcademicAssignment,
    OriginalAcademicPeriod as AcademicPeriod,
)

from .roles import (
    ROLE_GROUP_NAMES,
    any_role_required,
    get_active_role,
    role_required,
)

from .academic_reporting import academic_module
from .signals import academic_id

def _log_rector_activity(request, action, module, description):
    actor = request.user

    ActivityLog.objects.create(
        actor_id=academic_id(actor, "rector"),
        actor_name=actor.get_full_name().strip() or actor.get_username(),
        action=action,
        module=module,
        description=description,
    )


def dashboard(request):
    role = get_active_role(request.user)
    if role is None:
        if request.user.is_staff:
            return redirect("admin:index")
        raise PermissionDenied
    return redirect(f"dashboard_{role}")


def _rector_indicators():
    return {
        "total_estudiantes": Enrollment.valid().values("student_id").distinct().count(),
        "total_docentes": AcademicUser.objects.filter(role_id=4).count(),
        "total_cursos": Course.objects.count(),
        "total_materias": Subject.objects.count(),
    }


@role_required("rector")
def dashboard_rector(request):
    context = {
        **_rector_indicators(),
        "module_key": "inicio",
        "recent_activity": ActivityLog.objects.select_related("actor")[:5],
        "total_asignaciones": AcademicAssignment.objects.count(),
        "total_matriculas": Enrollment.valid().count(),
        "total_periodos": AcademicPeriod.objects.count(),
        "periodos_calendario": AcademicPeriod.objects.filter(
            start_date__isnull=False, end_date__isnull=False,
        ).exclude(is_active=False),
    }
    return render(request, "dashboard_preview.html", context)


@role_required("administrativo")
def dashboard_administrativo(request):
    modules = {key: academic_module("administrativo", key) for key in ("estudiantes", "boletines", "historial")}
    return render(request, "dashboards/administrativo.html", {
        "student_count": modules["estudiantes"]["stats"][0][1],
        "report_count": len(modules["boletines"]["rows"]),
        "enrollment_count": Enrollment.valid().count(),
        "admin_activity_count": len(modules["historial"]["rows"]),
    })


@role_required("coordinador")
def dashboard_coordinador(request):
    return render(request, "dashboards/coordinador.html", {
        "observation_count": len(academic_module("coordinador", "observaciones")["rows"]),
        "meeting_count": len(academic_module("coordinador", "citaciones")["rows"]),
        "teacher_count": AcademicUser.objects.filter(role_id=4).count(),
        "assigned_course_count": AcademicAssignment.objects.values("course_id").distinct().count(),
    })


@role_required("docente")
def dashboard_docente(request):
    from .docente_views import docente_dashboard
    return docente_dashboard(request)


@role_required("estudiante")
def dashboard_estudiante(request):
    from .acudiente_views import _boletines, _notas, _observaciones

    student_id = academic_id(request.user, "estudiante")
    notes = _notas(student_id)
    classes = _student_schedule(student_id)
    return render(request, "dashboards/estudiante.html", {
        "mean_grade": sum(note["valor"] for note in notes) / len(notes) if notes else None,
        "recent_grades": notes[:5],
        "subject_count": len({row.assignment.subject_id for row in classes}),
        "report_count": len(_boletines(student_id)) if student_id else 0,
        "scheduled_classes": classes[:3],
        "recent_observations": _observaciones(student_id, limit=2),
    })


@role_required("acudiente")
def dashboard_acudiente(request):
    from .acudiente_views import dashboard_acudiente as portal_acudiente
    return portal_acudiente(request)

RECTOR_MODULES = {
    "usuarios": {
        "title": "Gestión de usuarios",
        "subtitle": "Administra los usuarios de la institución y sus roles de acceso.",
        "icon": "fa-users",
        "button": "Nuevo usuario",
        "stats": [
            {"label": "Usuarios registrados", "value": "248", "icon": "fa-users"},
            {"label": "Administrativos", "value": "12", "icon": "fa-user-tie"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Estudiantes", "value": "196", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Nombre", "Correo", "Rol", "Estado"],
        "rows": [
            ["Laura Méndez", "laura@sidino.edu.co", "Docente", "Activo"],
            ["Carlos Rodríguez", "carlos@sidino.edu.co", "Coordinador", "Activo"],
            ["María Torres", "maria@sidino.edu.co", "Administrativo", "Activo"],
            ["Andrés Gómez", "andres@sidino.edu.co", "Estudiante", "Activo"],
            ["Paula Ramírez", "paula@sidino.edu.co", "Acudiente", "Activo"],
        ],
        "fields": ["Nombre completo", "Correo electrónico", "Documento", "Rol", "Teléfono"],
    },

    "materias": {
        "title": "Gestión de materias",
        "subtitle": "Organiza las asignaturas que forman parte del plan académico.",
        "icon": "fa-book",
        "button": "Nueva materia",
        "stats": [
            {"label": "Total materias", "value": "18", "icon": "fa-book"},
            {"label": "Área básica", "value": "8", "icon": "fa-book-open"},
            {"label": "Área complementaria", "value": "6", "icon": "fa-puzzle-piece"},
            {"label": "Otras áreas", "value": "4", "icon": "fa-layer-group"},
        ],
        "columns": ["Materia", "Área", "Intensidad horaria", "Estado"],
        "rows": [
            ["Matemáticas", "Ciencias exactas", "5 horas", "Activa"],
            ["Lengua castellana", "Humanidades", "4 horas", "Activa"],
            ["Ciencias naturales", "Ciencias naturales", "3 horas", "Activa"],
            ["Inglés", "Idiomas", "3 horas", "Activa"],
            ["Tecnología", "Tecnología", "2 horas", "Activa"],
        ],
        "fields": ["Nombre de la materia", "Área", "Intensidad horaria", "Descripción"],
    },

    "cursos": {
        "title": "Gestión de cursos",
        "subtitle": "Administra los grados, grupos y cursos de la institución.",
        "icon": "fa-graduation-cap",
        "button": "Nuevo curso",
        "stats": [
            {"label": "Cursos registrados", "value": "12", "icon": "fa-graduation-cap"},
            {"label": "Primaria", "value": "5", "icon": "fa-child"},
            {"label": "Secundaria", "value": "5", "icon": "fa-school"},
            {"label": "Media", "value": "2", "icon": "fa-user-graduate"},
        ],
        "columns": ["Curso", "Grado", "Grupo", "Director de grupo", "Estado"],
        "rows": [
            ["Primero A", "1°", "A", "Laura Méndez", "Activo"],
            ["Segundo A", "2°", "A", "Carlos Pérez", "Activo"],
            ["Sexto A", "6°", "A", "Ana Gómez", "Activo"],
            ["Séptimo B", "7°", "B", "María Torres", "Activo"],
            ["Décimo A", "10°", "A", "Andrés Ruiz", "Activo"],
        ],
        "fields": ["Grado", "Grupo", "Director de grupo", "Jornada", "Año lectivo"],
    },

    "salones": {
        "title": "Gestión de salones",
        "subtitle": "Consulta y organiza los espacios físicos de la institución.",
        "icon": "fa-door-open",
        "button": "Nuevo salón",
        "stats": [
            {"label": "Salones registrados", "value": "20", "icon": "fa-door-open"},
            {"label": "Disponibles", "value": "5", "icon": "fa-check-circle"},
            {"label": "En uso", "value": "13", "icon": "fa-school"},
            {"label": "Especializados", "value": "2", "icon": "fa-computer"},
        ],
        "columns": ["Salón", "Capacidad", "Tipo", "Ubicación", "Estado"],
        "rows": [
            ["Aula 101", "35", "Académico", "Bloque A", "Disponible"],
            ["Aula 102", "30", "Académico", "Bloque A", "Disponible"],
            ["Laboratorio 1", "25", "Informática", "Bloque B", "En uso"],
            ["Aula 201", "40", "Académico", "Bloque B", "Disponible"],
            ["Laboratorio 2", "20", "Especializado", "Bloque C", "En uso"],
        ],
        "fields": ["Nombre del salón", "Capacidad", "Tipo de salón", "Ubicación", "Descripción"],
    },

    "horarios": {
        "title": "Gestión de horarios",
        "subtitle": "Organiza la distribución de clases, docentes, cursos y salones.",
        "icon": "fa-calendar",
        "button": "Nuevo horario",
        "stats": [
            {"label": "Horarios creados", "value": "86", "icon": "fa-calendar"},
            {"label": "Jornada mañana", "value": "48", "icon": "fa-sun"},
            {"label": "Jornada tarde", "value": "38", "icon": "fa-cloud-sun"},
            {"label": "Conflictos", "value": "2", "icon": "fa-triangle-exclamation"},
        ],
        "columns": ["Curso", "Materia", "Docente", "Día", "Hora", "Salón"],
        "rows": [
            ["6° A", "Matemáticas", "Laura Méndez", "Lunes", "7:00 - 8:00", "Aula 101"],
            ["6° A", "Inglés", "Carlos Pérez", "Lunes", "8:00 - 9:00", "Aula 102"],
            ["7° B", "Ciencias", "Ana Gómez", "Martes", "9:00 - 10:00", "Laboratorio 1"],
            ["10° A", "Tecnología", "Andrés Ruiz", "Miércoles", "10:00 - 11:00", "Laboratorio 2"],
        ],
        "fields": ["Curso", "Materia", "Docente", "Día", "Hora de inicio", "Hora de finalización", "Salón"],
    },

    "periodos": {
        "title": "Periodos académicos",
        "subtitle": "Administra los periodos, fechas y etapas del calendario escolar.",
        "icon": "fa-calendar-days",
        "button": "Nuevo periodo",
        "stats": [
            {"label": "Periodos del año", "value": "4", "icon": "fa-calendar"},
            {"label": "Periodo actual", "value": "II", "icon": "fa-clock"},
            {"label": "Finalizados", "value": "1", "icon": "fa-check-circle"},
            {"label": "Pendientes", "value": "2", "icon": "fa-hourglass"},
        ],
        "columns": ["Periodo", "Fecha de inicio", "Fecha de finalización", "Estado"],
        "rows": [
            ["Periodo I", "20/01/2026", "27/03/2026", "Finalizado"],
            ["Periodo II", "06/04/2026", "19/06/2026", "Activo"],
            ["Periodo III", "06/07/2026", "11/09/2026", "Pendiente"],
            ["Periodo IV", "14/09/2026", "27/11/2026", "Pendiente"],
        ],
        "fields": ["Nombre del periodo", "Fecha de inicio", "Fecha de finalización", "Descripción"],
    },

    "asignaciones": {
        "title": "Asignaciones académicas",
        "subtitle": "Consulta la distribución de docentes, materias y cursos.",
        "icon": "fa-clipboard-list",
        "button": "Nueva asignación",
        "stats": [
            {"label": "Asignaciones", "value": "64", "icon": "fa-clipboard-list"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Materias", "value": "18", "icon": "fa-book"},
            {"label": "Cursos", "value": "12", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Docente", "Materia", "Curso", "Horas semanales", "Estado"],
        "rows": [
            ["Laura Méndez", "Matemáticas", "6° A", "5", "Activa"],
            ["Carlos Pérez", "Inglés", "6° A", "3", "Activa"],
            ["Ana Gómez", "Ciencias naturales", "7° B", "4", "Activa"],
            ["Andrés Ruiz", "Tecnología", "10° A", "2", "Activa"],
            ["María Torres", "Lengua castellana", "8° A", "4", "Activa"],
        ],
        "fields": ["Docente", "Materia", "Curso", "Horas semanales", "Periodo"],
    },

    "matriculas": {
        "title": "Gestión de matrículas",
        "subtitle": "Consulta los procesos de matrícula y registro de estudiantes.",
        "icon": "fa-file-lines",
        "button": "Nueva matrícula",
        "stats": [
            {"label": "Matrículas", "value": "196", "icon": "fa-users"},
            {"label": "Matriculados", "value": "184", "icon": "fa-check-circle"},
            {"label": "En proceso", "value": "8", "icon": "fa-clock"},
            {"label": "Pendientes", "value": "4", "icon": "fa-file-circle-exclamation"},
        ],
        "columns": ["Estudiante", "Documento", "Curso", "Fecha de matrícula", "Estado"],
        "rows": [
            ["Andrés Gómez", "1001234567", "6° A", "20/01/2026", "Matriculado"],
            ["Sofía Ramírez", "1002345678", "7° B", "21/01/2026", "Matriculado"],
            ["Juan Martínez", "1003456789", "8° A", "22/01/2026", "En proceso"],
            ["Valentina López", "1004567890", "10° A", "23/01/2026", "Matriculado"],
        ],
        "fields": ["Nombre del estudiante", "Documento", "Curso", "Fecha", "Acudiente", "Estado"],
    },

    "acudientes": {
        "title": "Gestión de acudientes",
        "subtitle": "Administra la información de responsables y vínculos familiares.",
        "icon": "fa-user-group",
        "button": "Nuevo acudiente",
        "stats": [
            {"label": "Acudientes", "value": "173", "icon": "fa-users"},
            {"label": "Registrados", "value": "160", "icon": "fa-check-circle"},
            {"label": "Pendientes", "value": "13", "icon": "fa-clock"},
            {"label": "Estudiantes vinculados", "value": "196", "icon": "fa-graduation-cap"},
        ],
        "columns": ["Acudiente", "Documento", "Estudiante", "Parentesco", "Teléfono"],
        "rows": [
            ["Paula Ramírez", "52345678", "Andrés Gómez", "Madre", "3001234567"],
            ["Carlos López", "80123456", "Sofía Ramírez", "Padre", "3102345678"],
            ["María Torres", "52345679", "Juan Martínez", "Madre", "3203456789"],
            ["Pedro Gómez", "80123457", "Valentina López", "Padre", "3154567890"],
        ],
        "fields": ["Nombre completo", "Documento", "Teléfono", "Correo", "Parentesco", "Estudiante"],
    },

    "historial": {
        "title": "Historial institucional",
        "subtitle": "Consulta el registro de actividades y movimientos del sistema.",
        "icon": "fa-clock-rotate-left",
        "button": "",
        "stats": [
            {"label": "Movimientos", "value": "1.248", "icon": "fa-clock"},
            {"label": "Hoy", "value": "36", "icon": "fa-calendar"},
            {"label": "Usuarios activos", "value": "18", "icon": "fa-users"},
            {"label": "Eventos registrados", "value": "100%", "icon": "fa-shield"},
        ],
        "columns": ["Usuario", "Actividad", "Módulo", "Fecha", "Estado"],
        "rows": [
            ["Carol Trujillo", "Creación de usuario", "Usuarios", "25/11/2026 08:30", "Registrado"],
            ["Laura Méndez", "Actualización de horario", "Horarios", "25/11/2026 09:10", "Registrado"],
            ["Carlos Rodríguez", "Consulta de reporte", "Reportes", "25/11/2026 10:15", "Registrado"],
            ["María Torres", "Registro de matrícula", "Matrículas", "25/11/2026 11:00", "Registrado"],
        ],
        "fields": [],
    },

    "reportes": {
        "title": "Reportes institucionales",
        "subtitle": "Visualiza información general y estadísticas académicas.",
        "icon": "fa-chart-column",
        "button": "Generar reporte",
        "stats": [
            {"label": "Estudiantes", "value": "196", "icon": "fa-graduation-cap"},
            {"label": "Docentes", "value": "32", "icon": "fa-chalkboard-user"},
            {"label": "Cursos", "value": "12", "icon": "fa-school"},
            {"label": "Materias", "value": "18", "icon": "fa-book"},
        ],
        "columns": ["Reporte", "Categoría", "Descripción", "Disponibilidad"],
        "rows": [
            ["Reporte de estudiantes", "Académico", "Listado general de estudiantes", "Disponible"],
            ["Reporte de docentes", "Personal", "Información del cuerpo docente", "Disponible"],
            ["Reporte de matrículas", "Administrativo", "Estado de matrículas", "Disponible"],
            ["Reporte de cursos", "Académico", "Distribución de cursos y grupos", "Disponible"],
            ["Reporte de horarios", "Académico", "Distribución de horarios", "Disponible"],
        ],
        "fields": ["Tipo de reporte", "Periodo", "Curso", "Fecha"],
    },
}


def _active_status(value, active="Activo", inactive="Inactivo"):
    if value is None:
        return "Sin estado registrado"
    return active if value else inactive


def _rector_record(model, identifier):
    if model is GuardianLink:
        parts = str(identifier).split("-")
        if len(parts) != 2 or not all(part.isascii() and part.isdigit() for part in parts):
            raise Http404
        return get_object_or_404(model, pk=tuple(map(int, parts)), guardian__role_id=6, student__role_id=5)
    key = str(identifier)
    if not key.isascii() or not key.isdigit():
        raise Http404
    if model is Enrollment:
        return get_object_or_404(model, pk=int(key), student__role_id=5)
    return get_object_or_404(model, pk=int(key))


@role_required("rector")
def rector_module(request, module):
    data = RECTOR_MODULES.get(module)

    if data is None:
        raise Http404("Módulo no encontrado")
    if module == "usuarios" and not request.user.has_perm("permissions.manage_users"):
        raise PermissionDenied
    data = data.copy()
    CRUD = {
        "materias": (Subject, SubjectForm),
        "cursos": (Course, CourseForm),
        "salones": (Classroom, ClassroomForm),
        "periodos": (AcademicPeriod, AcademicPeriodForm),
        "asignaciones": (AcademicAssignment, AcademicAssignmentForm),
        "horarios": (SchoolSchedule, SchoolScheduleForm),
        "matriculas": (Enrollment, EnrollmentForm),
        "acudientes": (GuardianLink, GuardianLinkForm),
    }
    if module == "usuarios":
        User = get_user_model()
        edit_id = request.POST.get("object_id") if request.method == "POST" else request.GET.get("edit")
        instance = get_object_or_404(User, pk=edit_id) if edit_id else None
        form = InstitutionalUserForm(
            request.POST or None,
            instance=instance,
            request=request,
        )
        if request.method == "POST" and form.is_valid():
            action = "update" if instance else "create"

            user = form.save()

            target_name = user.get_full_name().strip() or user.get_username()

            description = (
                f"Editó el usuario {target_name}"
                if action == "update"
                else f"Creó el usuario {target_name}"
            )

            _log_rector_activity(
                request,
                action,
                "usuarios",
                description,
            )

            messages.success(request, "Usuario guardado correctamente.")
            return redirect(request.path)

        data["form"] = form
        data["editing"] = bool(instance)
        data["button"] = "Editar usuario" if instance else "Nuevo usuario"

    model_form = CRUD.get(module)
    instance = None
    if model_form:
        model, form_class = model_form
        edit_id = request.POST.get("object_id") if request.method == "POST" else request.GET.get("edit")
        if edit_id:
            instance = _rector_record(model, edit_id)
        form = form_class(request.POST or None, instance=instance)
        if request.method == "POST" and form.is_valid():
            action = "update" if instance else "create"

            record = form.save()

            description = (
                f"Editó el registro: {record}"
                if action == "update"
                else f"Creó el registro: {record}"
            )

            _log_rector_activity(
                request,
                action,
                module,
                description,
            )

            return redirect(request.path)

        data["form"] = form
        data["editing"] = bool(instance)
        data["edit_id"] = edit_id
        data["button"] = "Editar registro" if instance else data.get("button")

    # Datos mostrados en los módulos que ya cuentan con modelo.
    if module == "usuarios":
        User = get_user_model()
        users = User.objects.prefetch_related("groups").order_by(
            "first_name", "last_name"
        )
        rows = []
        role_counts = {name: 0 for name in ROLE_GROUP_NAMES.values()}
        for user in users:
            role = next((g.name for g in user.groups.all() if g.name in role_counts), "Sin rol")
            if role in role_counts:
                role_counts[role] += 1
            rows.append({
                "id": user.pk,
                "is_self": user.pk == request.user.pk,
                "is_active": user.is_active,
                "values": [user.get_full_name().strip() or user.username,
                    user.email or "Sin correo", role,
                    "Activo" if user.is_active else "Inactivo"],
            })
        data["rows"] = rows
        data["stats"] = [
            {"label": "Usuarios", "value": users.count(), "icon": "fa-users"},
            {"label": "Administrativos", "value": role_counts["Administrativo"], "icon": "fa-user-tie"},
            {"label": "Docentes", "value": role_counts["Docente"], "icon": "fa-chalkboard-user"},
            {"label": "Estudiantes", "value": role_counts["Estudiante"], "icon": "fa-graduation-cap"},
        ]
    elif module == "materias":
        records = Subject.objects.all()
        data["columns"] = ["Materia", "Área", "Horas semanales", "Estado"]
        data["rows"] = [
            {"id": x.pk, "values": [x.name, x.area or "—", x.weekly_hours, _active_status(x.is_active, "Activa", "Inactiva")]}
            for x in records
        ]
        data["stats"] = [{"label": "Materias", "value": records.count(), "icon": "fa-book"},
                         {"label": "Activas", "value": records.filter(is_active=True).count(), "icon": "fa-check-circle"}]
    elif module == "cursos":
        records = Course.objects.select_related("director")
        data["columns"] = ["Curso", "Grado", "Grupo", "Director", "Jornada", "Año", "Estado"]
        data["rows"] = [
            {"id": x.pk, "values": [x.name, x.grade, x.group, x.director, x.shift, x.school_year, _active_status(x.is_active)]}
            for x in records
        ]
        data["stats"] = [{"label": "Cursos", "value": records.count(), "icon": "fa-school"},
                         {"label": "Activos", "value": records.filter(is_active=True).count(), "icon": "fa-check-circle"}]
    elif module == "salones":
        records = Classroom.objects.all()
        data["columns"] = ["Salón", "Capacidad", "Ubicación", "Estado"]
        data["rows"] = [
            {"id": x.pk, "values": [x.name, x.capacity, x.location, _active_status(x.is_active)]}
            for x in records
        ]
        data["stats"] = [{"label": "Salones", "value": records.count(), "icon": "fa-door-open"},
                         {"label": "Activos", "value": records.filter(is_active=True).count(), "icon": "fa-check-circle"}]
    elif module == "periodos":
        records = AcademicPeriod.objects.all()
        data["columns"] = ["Periodo", "Nivel", "Tipo", "Año", "Inicio", "Fin", "Estado"]
        data["rows"] = [
            {"id": x.pk, "values": [x.name, x.level, x.kind, x.school_year, x.start_date, x.end_date, _active_status(x.is_active)]}
            for x in records
        ]
        data["stats"] = [{"label": "Periodos", "value": records.count(), "icon": "fa-calendar"},
                         {"label": "Activos", "value": records.filter(is_active=True).count(), "icon": "fa-check-circle"}]
    elif module == "asignaciones":
        records = AcademicAssignment.objects.select_related("teacher", "subject", "course", "period", "classroom", "schedule")
        data["columns"] = ["Docente", "Materia", "Curso", "Periodo", "Salón", "Horario"]
        data["rows"] = [
            {"id": x.pk, "values": [x.teacher, x.subject, x.course, x.period, x.classroom, x.schedule]}
            for x in records
        ]
        data["stats"] = [{"label": "Asignaciones", "value": records.count(), "icon": "fa-clipboard-list"}]
    elif module == "horarios":
        records = SchoolSchedule.objects.all()
        data["columns"] = ["Día", "Hora de inicio", "Hora de finalización"]
        data["rows"] = [{"id": x.pk, "values": [x.weekday, x.start_time, x.end_time]} for x in records]
        data["stats"] = [{"label": "Horarios", "value": records.count(), "icon": "fa-calendar"}]
    elif module == "matriculas":
        records = Enrollment.objects.filter(student__role_id=5).select_related(
            "student", "assignment__course", "assignment__period", "assignment__subject",
        )
        data["columns"] = ["Estudiante", "Curso", "Materia", "Año", "Fecha", "Estado"]
        data["rows"] = [
            {"id": x.pk, "values": [x.student, x.assignment.course, x.assignment.subject,
             x.assignment.period.school_year, x.enrolled_at,
             {"activa": "Activa", "retirada": "Retirada"}.get(x.status, "Sin estado registrado")]}
            for x in records
        ]
        data["stats"] = [{"label": "Matrículas", "value": records.count(), "icon": "fa-users"},
                         {"label": "Vigentes", "value": records.exclude(status="retirada").count(), "icon": "fa-check-circle"}]
    elif module == "acudientes":
        records = GuardianLink.objects.filter(guardian__role_id=6, student__role_id=5).select_related("guardian", "student")
        data["columns"] = ["Acudiente", "Estudiante", "Parentesco"]
        data["rows"] = [{"id": x.url_id, "values": [x.guardian, x.student, x.relationship]} for x in records]
        data["stats"] = [{"label": "Vínculos registrados", "value": records.count(), "icon": "fa-user-group"}]
    elif module == "historial":
        logs = ActivityLog.objects.select_related("actor")

        data["columns"] = ["Fecha", "Usuario", "Actividad"]

        data["rows"] = [
            {
                "values": [
                    log.created_at.strftime("%d/%m/%Y %H:%M"),
                    log.display_actor,
                    log.description,
                ]
            }
            for log in logs
        ]

        data["stats"] = [
            {
                "label": "Movimientos",
                "value": logs.count(),
                "icon": "fa-clock-rotate-left",
            },
            {
                "label": "Creaciones",
                "value": logs.filter(action="create").count(),
                "icon": "fa-plus-circle",
            },
            {
                "label": "Ediciones",
                "value": logs.filter(action="update").count(),
                "icon": "fa-pen",
            },
            {
                "label": "Eliminaciones",
                "value": logs.filter(action="delete").count(),
                "icon": "fa-trash",
            },
        ]

        data["button"] = ""
        data.pop("notice", None)
    elif module == "reportes":
        totals = _rector_indicators()
        data["stats"] = [
            {"label": label, "value": totals[key], "icon": icon}
            for key, label, icon in (
                ("total_estudiantes", "Estudiantes matriculados", "fa-graduation-cap"),
                ("total_docentes", "Docentes", "fa-chalkboard-user"),
                ("total_cursos", "Cursos", "fa-school"),
                ("total_materias", "Materias", "fa-book"),
            )
        ]
        data["columns"] = ["Indicador", "Cantidad"]
        data["rows"] = [{"values": [item["label"], item["value"]]} for item in data["stats"]]
        data["button"] = ""
    context = {"module_key": module, "module": data}
    return render(request, "dashboards/modules/rector/module.html", context)

@role_required("rector")
def rector_curso_crear(request):
    if request.method == "POST":
        form = CourseForm(request.POST)
        if form.is_valid():
            form.save()
    return redirect("rector_cursos")


@role_required("rector")
def rector_materia_crear(request):
    if request.method == "POST":
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
    return redirect("rector_materias")


@role_required("rector")
def rector_registro_eliminar(request, module, pk):
    models = {"materias": Subject, "cursos": Course, "salones": Classroom,
        "periodos": AcademicPeriod, "asignaciones": AcademicAssignment,
        "horarios": SchoolSchedule, "matriculas": Enrollment, "acudientes": GuardianLink}
    if module == "usuarios":
        if not request.user.has_perm("permissions.manage_users"):
            raise PermissionDenied
        models[module] = get_user_model()
    model = models.get(module)
    if model is None:
        raise Http404("Módulo no encontrado")
    if request.method == "POST":
        record = _rector_record(model, pk)
        if module == "usuarios" and record.pk == request.user.pk:
            messages.error(request, "No puedes eliminar tu propia cuenta.")
        else:
            try:
                target_name = (
                    record.get_full_name().strip() or record.get_username()
                    if module == "usuarios"
                    else str(record)
                )

                record.delete()

                _log_rector_activity(
                    request,
                    "delete",
                    module,
                    f"Eliminó el registro: {target_name}",
                )

                messages.success(request, "Registro eliminado correctamente.")

            except (ProtectedError, IntegrityError):
                messages.error(request, "No se puede eliminar porque hay registros relacionados.")
    return redirect(f"rector_{module}")


@role_required("rector")
def rector_usuario_toggle(request, pk):
    if not request.user.has_perm("permissions.manage_users"):
        raise PermissionDenied
    User = get_user_model()
    user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        if user.pk == request.user.pk:
            messages.error(request, "No puedes cambiar el estado de tu propia cuenta.")
        else:
            user.is_active = not user.is_active
            user.save(update_fields=["is_active"])

            action = "activate" if user.is_active else "deactivate"
            estado = "activada" if user.is_active else "desactivada"

            _log_rector_activity(
                request,
                action,
                "usuarios",
                f"Cuenta de {user.get_full_name().strip() or user.get_username()} {estado}",
            )

            messages.success(request, f"Cuenta {estado} correctamente.")
    return redirect("rector_usuarios")

# ==========================================
# MÓDULOS DEL RECTOR
# ==========================================

@role_required("rector")
def rector_usuarios(request):
    return rector_module(request, "usuarios")


def rector_materias(request):
    return rector_module(request, "materias")


def rector_cursos(request):
    return rector_module(request, "cursos")


def rector_salones(request):
    return rector_module(request, "salones")


def rector_horarios(request):
    return rector_module(request, "horarios")


def rector_periodos(request):
    return rector_module(request, "periodos")


def rector_asignaciones(request):
    return rector_module(request, "asignaciones")


def rector_matriculas(request):
    return rector_module(request, "matriculas")


def rector_acudientes(request):
    return rector_module(request, "acudientes")


def rector_historial(request):
    return rector_module(request, "historial")


def rector_reportes(request):
    return rector_module(request, "reportes")


# ==========================================
# MÓDULOS ADMINISTRATIVO Y COORDINADOR
# ==========================================

PANEL_MODULES = {
    "administrativo": {
        "role": "Administrativo",
        "role_description": "Gestión administrativa",
        "navigation": [
            ("Inicio", "/dashboard/administrativo/", "fa-house"),
            ("Estudiantes", "/dashboard/administrativo/estudiantes/", "fa-user-graduate"),
            ("Boletines", "/dashboard/administrativo/boletines/", "fa-file-lines"),
            ("Historial", "/dashboard/administrativo/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "estudiantes": {
                "title": "Gestión de estudiantes",
                "description": "Consulta y administra la información de los estudiantes.",
            },
            "boletines": {
                "title": "Gestión de boletines",
                "description": "Consulta el estado de los boletines académicos.",
            },
            "historial": {
                "title": "Historial administrativo",
                "description": "Consulta los movimientos realizados en el área administrativa.",
            },
        },
    },

    "coordinador": {
        "role": "Coordinador",
        "role_description": "Coordinación académica",
        "navigation": [
            ("Inicio", "/dashboard/coordinador/", "fa-house"),
            ("Observaciones", "/dashboard/coordinador/observaciones/", "fa-comment-dots"),
            ("Citaciones", "/dashboard/coordinador/citaciones/", "fa-calendar-check"),
            ("Docentes", "/dashboard/coordinador/docentes/", "fa-chalkboard-user"),
            ("Reportes", "/dashboard/coordinador/reportes/", "fa-chart-pie"),
            ("Historial", "/dashboard/coordinador/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "observaciones": {
                "title": "Observaciones académicas",
                "description": "Registra y consulta observaciones de estudiantes.",
            },
            "citaciones": {
                "title": "Citaciones",
                "description": "Consulta y organiza las citaciones institucionales.",
            },
            "docentes": {
                "title": "Gestión de docentes",
                "description": "Consulta la información del equipo docente.",
            },
            "reportes": {
                "title": "Reportes académicos",
                "description": "Consulta los reportes generales de coordinación.",
            },
            "historial": {
                "title": "Historial de coordinación",
                "description": "Consulta las actividades realizadas por coordinación.",
            },
        },
    },
}


@role_required("docente")
def docente_clases(request):
    """Consulta únicamente las clases asignadas al docente autenticado y sus matrículas."""
    from .docente_views import _asignaciones, _estudiantes

    docente_id = academic_id(request.user, "docente")
    clases = []
    for asignacion in _asignaciones(docente_id):
        estudiantes = [
            {"id": row["id_usuario"], "nombre": row["nombre"], "correo": row["correo"]}
            for row in _estudiantes(asignacion["id_asignacion"])
        ]
        clases.append({
            **asignacion,
            "id": asignacion["id_asignacion"],
            "estudiantes": estudiantes,
            "total_estudiantes": len(estudiantes),
        })

    return render(request, "dashboards/docente/clases.html", {
        "clases": clases,
        "total_clases": len(clases),
        "total_estudiantes": sum(clase["total_estudiantes"] for clase in clases),
        "sin_vinculo": docente_id is None,
    })


def _student_schedule(student_id):
    if student_id is None:
        return Enrollment.objects.none()
    return Enrollment.valid().filter(student_id=student_id).select_related(
        "assignment__schedule", "assignment__classroom", "assignment__subject",
        "assignment__course", "assignment__period",
    ).order_by("assignment__schedule__weekday", "assignment__schedule__start_time")


def _student_module(module, student_id):
    from .acudiente_views import _boletines, _notas, _observaciones

    if module == "notas":
        records = _notas(student_id)
        keys = ("materia", "curso", "periodo", "tipo", "valor", "fecha")
        columns = ["Materia", "Curso", "Periodo", "Tipo", "Nota", "Fecha"]
        rows = [[record[key] for key in keys] for record in records]
        label = "Notas registradas"
    elif module == "horarios":
        columns = ["Materia", "Curso", "Periodo", "Horario", "Salón"]
        rows = [[row.assignment.subject, row.assignment.course, row.assignment.period,
                 row.assignment.schedule, row.assignment.classroom]
                for row in _student_schedule(student_id)]
        label = "Clases programadas"
    elif module == "boletines":
        keys = ("periodo", "anio", "fecha")
        columns = ["Periodo", "Año", "Fecha"]
        rows = [[record[key] for key in keys]
                for record in (_boletines(student_id) if student_id else [])]
        label = "Boletines generados"
    elif module == "observaciones":
        keys = ("materia", "docente", "descripcion", "fecha")
        columns = ["Materia", "Docente", "Descripción", "Fecha"]
        rows = [[record[key] for key in keys] for record in _observaciones(student_id)]
        label = "Observaciones"
    else:
        columns = ["Actividad", "Materia", "Fecha"]
        rows = [["Nota", row["materia"], row["fecha"]] for row in _notas(student_id)]
        rows += [["Observación", row["materia"], row["fecha"]] for row in _observaciones(student_id)]
        rows.sort(key=lambda row: row[2], reverse=True)
        label = "Movimientos"
    return {"columns": columns, "rows": rows, "stats": [(label, len(rows))], "live": True}


def panel_module(request, role, module):
    panel = PANEL_MODULES.get(role)

    if not panel:
        from django.http import Http404
        raise Http404("Módulo no encontrado")

    if get_active_role(request.user) != role:
        raise PermissionDenied

    if module not in panel["modules"]:
        from django.http import Http404
        raise Http404("Módulo no encontrado")

    data = {**panel["modules"][module], **academic_module(role, module)}
    if (role, module) == ("coordinador", "reportes"):
        totals = _rector_indicators()
        data = {**data, "live": True, "columns": ["Indicador", "Cantidad"], "stats": [],
                "rows": [[label, totals[key]] for key, label in (
                    ("total_estudiantes", "Estudiantes matriculados"), ("total_docentes", "Docentes"),
                    ("total_cursos", "Cursos"), ("total_materias", "Materias"),
                )]}
    if role == "estudiante":
        data.update(_student_module(module, academic_id(request.user, "estudiante")))

    return render(request, "dashboards/modules/shared/module.html", {
        "role": panel["role"],
        "role_description": panel["role_description"],
        "navigation": panel["navigation"],
        "module": data,
        "module_key": module,
        "active_url": request.path,
    })

# ==========================================
# MÓDULOS DOCENTE, ESTUDIANTE Y ACUDIENTE
# ==========================================

PANEL_MODULES.update({

    # ======================================
    # DOCENTE
    # ======================================
    "docente": {
        "role": "Docente",
        "role_description": "Gestión académica docente",
        "navigation": [
            ("Inicio", "/dashboard/docente/", "fa-house"),
            ("Mis clases", "/dashboard/docente/clases/", "fa-chalkboard"),
            ("Notas", "/dashboard/docente/notas/", "fa-clipboard-list"),
            ("Observaciones", "/dashboard/docente/observaciones/", "fa-comment-dots"),
            ("Contenido", "/dashboard/docente/contenido/", "fa-book-open"),
            ("Historial", "/dashboard/docente/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "clases": {
                "title": "Mis clases",
                "description": "Consulta los cursos y asignaturas que tienes asignados.",
                "stats": [
                    ("Clases asignadas", "8"),
                    ("Cursos", "4"),
                    ("Estudiantes", "120"),
                ],
                "columns": ["Asignatura", "Curso", "Horario", "Salón", "Estado"],
                "rows": [
                    ["Matemáticas", "10-A", "Lunes 7:00 AM", "101", "Activa"],
                    ["Matemáticas", "10-B", "Martes 8:00 AM", "102", "Activa"],
                    ["Álgebra", "9-A", "Miércoles 9:00 AM", "103", "Activa"],
                ],
            },
            "notas": {
                "title": "Gestión de notas",
                "description": "Consulta las calificaciones registradas por asignatura y curso.",
                "stats": [
                    ("Notas registradas", "180"),
                    ("Estudiantes", "120"),
                    ("Periodos", "4"),
                ],
                "columns": ["Estudiante", "Curso", "Asignatura", "Calificación", "Periodo"],
                "rows": [
                    ["Laura Gómez", "10-A", "Matemáticas", "4.5", "Primero"],
                    ["Andrés Pérez", "10-A", "Matemáticas", "3.8", "Primero"],
                    ["Sofía Rodríguez", "10-B", "Matemáticas", "4.2", "Primero"],
                ],
            },
            "observaciones": {
                "title": "Observaciones de estudiantes",
                "description": "Registra y consulta observaciones académicas y de convivencia.",
                "stats": [
                    ("Observaciones", "25"),
                    ("Pendientes", "7"),
                    ("Atendidas", "18"),
                ],
                "columns": ["Estudiante", "Curso", "Tipo", "Descripción", "Estado"],
                "rows": [
                    ["Laura Gómez", "10-A", "Académica", "Buen desempeño", "Registrada"],
                    ["Andrés Pérez", "10-A", "Convivencia", "Debe mejorar la participación", "Pendiente"],
                    ["Sofía Rodríguez", "10-B", "Académica", "Requiere refuerzo", "Registrada"],
                ],
            },
            "contenido": {
                "title": "Contenido académico",
                "description": "Consulta los materiales y recursos de tus asignaturas.",
                "stats": [
                    ("Recursos", "18"),
                    ("Asignaturas", "3"),
                    ("Publicados", "15"),
                ],
                "columns": ["Contenido", "Asignatura", "Tipo", "Fecha", "Estado"],
                "rows": [
                    ["Introducción al álgebra", "Matemáticas", "Documento", "20/11/2026", "Publicado"],
                    ["Ejercicios de ecuaciones", "Matemáticas", "Actividad", "22/11/2026", "Publicado"],
                    ["Guía de funciones", "Álgebra", "PDF", "24/11/2026", "Borrador"],
                ],
            },
            "historial": {
                "title": "Historial docente",
                "description": "Consulta las actividades realizadas dentro del sistema.",
                "stats": [
                    ("Actividades", "35"),
                    ("Esta semana", "12"),
                    ("Hoy", "3"),
                ],
                "columns": ["Actividad", "Curso", "Fecha", "Descripción"],
                "rows": [
                    ["Registro de notas", "10-A", "25/11/2026", "Actualización de calificaciones"],
                    ["Observación", "10-B", "24/11/2026", "Registro de observación"],
                    ["Contenido", "9-A", "23/11/2026", "Publicación de material"],
                ],
            },
        },
    },

    # ======================================
    # ESTUDIANTE
    # ======================================
    "estudiante": {
        "role": "Estudiante",
        "role_description": "Portal académico estudiantil",
        "navigation": [
            ("Inicio", "/dashboard/estudiante/", "fa-house"),
            ("Mis notas", "/dashboard/estudiante/notas/", "fa-clipboard-list"),
            ("Horarios", "/dashboard/estudiante/horarios/", "fa-calendar-days"),
            ("Boletines", "/dashboard/estudiante/boletines/", "fa-file-lines"),
            ("Observaciones", "/dashboard/estudiante/observaciones/", "fa-comment-dots"),
            ("Historial", "/dashboard/estudiante/historial/", "fa-clock-rotate-left"),
        ],
        "modules": {
            "notas": {
                "title": "Mis notas",
                "description": "Consulta tus calificaciones por asignatura y periodo.",
            },
            "horarios": {
                "title": "Mi horario académico",
                "description": "Consulta tus clases, horarios y salones asignados.",
            },
            "boletines": {
                "title": "Mis boletines",
                "description": "Consulta el estado de tus boletines académicos.",
            },
            "observaciones": {
                "title": "Mis observaciones",
                "description": "Consulta las observaciones registradas sobre tu proceso académico.",
            },
            "historial": {
                "title": "Mi historial académico",
                "description": "Consulta el registro de tus actividades académicas.",
            },
        },
    },

    # ======================================
    # ACUDIENTE
    # ======================================
    "acudiente": {
        "role": "Acudiente",
        "role_description": "Seguimiento académico familiar",
        "navigation": [
            ("Inicio", "/dashboard/acudiente/", "fa-house"),
            ("Notas de mi hijo", "/dashboard/acudiente/notas/", "fa-clipboard-list"),
            ("Observaciones", "/dashboard/acudiente/observaciones/", "fa-comment-dots"),
            ("Citaciones", "/dashboard/acudiente/citaciones/", "fa-calendar-check"),
            ("Boletines", "/dashboard/acudiente/boletines/", "fa-file-lines"),
        ],
        "modules": {
            "notas": {
                "title": "Notas de mi hijo",
                "description": "Consulta las calificaciones y el rendimiento académico.",
                "stats": [
                    ("Promedio general", "4.2"),
                    ("Asignaturas", "8"),
                    ("Periodo actual", "Segundo"),
                ],
                "columns": ["Asignatura", "Docente", "Calificación", "Periodo", "Estado"],
                "rows": [
                    ["Matemáticas", "Carlos Ruiz", "4.5", "Primero", "Aprobada"],
                    ["Ciencias", "Ana Torres", "3.8", "Primero", "Aprobada"],
                    ["Lenguaje", "Luis Díaz", "4.2", "Primero", "Aprobada"],
                ],
            },
            "observaciones": {
                "title": "Observaciones",
                "description": "Consulta las observaciones académicas y de convivencia.",
                "stats": [
                    ("Observaciones", "3"),
                    ("Académicas", "2"),
                    ("Convivencia", "1"),
                ],
                "columns": ["Fecha", "Docente", "Tipo", "Descripción", "Estado"],
                "rows": [
                    ["20/11/2026", "Carlos Ruiz", "Académica", "Buen desempeño", "Registrada"],
                    ["22/11/2026", "Ana Torres", "Académica", "Requiere refuerzo", "Registrada"],
                    ["24/11/2026", "Luis Díaz", "Convivencia", "Recomendación de mejora", "Registrada"],
                ],
            },
            "citaciones": {
                "title": "Citaciones",
                "description": "Consulta las reuniones y citaciones programadas por la institución.",
                "stats": [
                    ("Citaciones", "3"),
                    ("Pendientes", "2"),
                    ("Realizadas", "1"),
                ],
                "columns": ["Motivo", "Fecha", "Hora", "Responsable", "Estado"],
                "rows": [
                    ["Seguimiento académico", "28/11/2026", "8:00 AM", "Coordinación", "Programada"],
                    ["Reunión con docente", "30/11/2026", "9:00 AM", "Carlos Ruiz", "Programada"],
                    ["Convivencia escolar", "20/11/2026", "10:00 AM", "Coordinación", "Realizada"],
                ],
            },
            "boletines": {
                "title": "Boletines académicos",
                "description": "Consulta los boletines y resultados de cada periodo escolar.",
                "stats": [
                    ("Boletines", "2"),
                    ("Disponibles", "1"),
                    ("Pendientes", "1"),
                ],
                "columns": ["Periodo", "Fecha", "Promedio", "Estado"],
                "rows": [
                    ["Primero", "20/03/2026", "4.2", "Disponible"],
                    ["Segundo", "Pendiente", "—", "En proceso"],
                ],
            },
        },
    },

})

# ==========================================
# CONFIGURACIÓN GENERAL SIDINO
# ==========================================

@any_role_required
def configuracion(request):
    role = get_active_role(request.user)
    return render(request, "dashboards/modules/shared/configuracion.html", {
        "dashboard_url": f"/dashboard/{role}/",
        "dashboard_role": ROLE_GROUP_NAMES[role],
    })
>>>>>>> 7d68a884326e7d16be27399e113cec92b3e90521
