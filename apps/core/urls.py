<<<<<<< HEAD

from django.urls import path
from . import views
from apps.academics.views import (
    activity_download,
    assignment_list,
    guardian_activity_list,
    guardian_grade_list,
    observation_create,
    student_activity_list,
    student_grade_list,
    teacher_activity_create,
    teacher_activity_list,
    teacher_assignments,
    teacher_grade_create,
    teacher_grade_list,
)

urlpatterns = [
    # Dashboard principal
    path("inicio/", views.dashboard, name="dashboard"),
    path(
        "dashboard/admin/",
        views.dashboard_admin,
        name="dashboard_admin",
    ),

    # Dashboards de roles
    path(
    "dashboard/rector/",
    views.dashboard_rector,
    name="dashboard_rector",
    ),
    path(
        "dashboard/administrativo/",
        views.dashboard_administrativo,
        name="dashboard_administrativo",
    ),
    path(
        "dashboard/coordinador/",
        views.dashboard_coordinador,
        name="dashboard_coordinador",
    ),
    path(
        "dashboard/docente/",
        views.dashboard_docente,
        name="dashboard_docente",
    ),
    path(
        "dashboard/estudiante/",
        views.dashboard_estudiante,
        name="dashboard_estudiante",
    ),
    path(
        "dashboard/acudiente/",
        views.dashboard_acudiente,
        name="dashboard_acudiente",
    ),

    # Módulos del Rector
    path(
        "dashboard/rector/usuarios/",
        views.rector_usuarios,
        name="rector_usuarios",
    ),
    path(
        "dashboard/rector/materias/",
        views.rector_materias,
        name="rector_materias",
    ),
    path(
        "dashboard/rector/cursos/",
        views.rector_cursos,
        name="rector_cursos",
    ),
    path(
        "dashboard/rector/salones/",
        views.rector_salones,
        name="rector_salones",
    ),
    path(
        "dashboard/rector/horarios/",
        views.rector_horarios,
        name="rector_horarios",
    ),
    path(
        "dashboard/rector/periodos/",
        views.rector_periodos,
        name="rector_periodos",
    ),
    path(
        "dashboard/rector/asignaciones/",
        views.rector_asignaciones,
        name="rector_asignaciones",
    ),
    path(
        "dashboard/rector/matriculas/",
        views.rector_matriculas,
        name="rector_matriculas",
    ),
    path(
        "dashboard/rector/acudientes/",
        views.rector_acudientes,
        name="rector_acudientes",
    ),
    path(
        "dashboard/rector/historial/",
        views.rector_historial,
        name="rector_historial",
    ),
    path(
        "dashboard/rector/reportes/",
        views.rector_reportes,
        name="rector_reportes",
    ),

# ADMINISTRATIVO
path(
    "dashboard/administrativo/estudiantes/",
    views.panel_module,
    {"role": "administrativo", "module": "estudiantes"},
    name="administrativo_estudiantes",
),
path(
    "dashboard/administrativo/boletines/",
    views.panel_module,
    {"role": "administrativo", "module": "boletines"},
    name="administrativo_boletines",
),
path(
    "dashboard/administrativo/historial/",
    views.panel_module,
    {"role": "administrativo", "module": "historial"},
    name="administrativo_historial",
),

# COORDINADOR
path(
    "dashboard/coordinador/observaciones/",
    views.panel_module,
    {"role": "coordinador", "module": "observaciones"},
    name="coordinador_observaciones",
),
path(
    "dashboard/coordinador/citaciones/",
    views.panel_module,
    {"role": "coordinador", "module": "citaciones"},
    name="coordinador_citaciones",
),
path(
    "dashboard/coordinador/docentes/",
    views.panel_module,
    {"role": "coordinador", "module": "docentes"},
    name="coordinador_docentes",
),
path(
    "dashboard/coordinador/asignaciones/",
    assignment_list,
    name="coordinador_asignaciones",
),
path(
    "dashboard/coordinador/reportes/",
    views.panel_module,
    {"role": "coordinador", "module": "reportes"},
    name="coordinador_reportes",
),
path(
    "dashboard/coordinador/historial/",
    views.panel_module,
    {"role": "coordinador", "module": "historial"},
    name="coordinador_historial",
),

# ======================================
# DOCENTE
# ======================================
path("dashboard/docente/clases/", views.panel_module,
     {"role": "docente", "module": "clases"}, name="docente_clases"),
path(
    "dashboard/docente/asignaciones/",
    teacher_assignments,
    name="docente_asignaciones",
),

path(
    "dashboard/docente/notas/",
    teacher_grade_list,
    name="docente_notas",
),
path(
    "dashboard/docente/notas/agregar/",
    teacher_grade_create,
    name="docente_grade_create",
),

path("dashboard/docente/observaciones/", views.panel_module,
     {"role": "docente", "module": "observaciones"}, name="docente_observaciones"),
path(
    "dashboard/docente/observaciones/agregar/",
    observation_create,
    name="docente_observation_create",
),

path(
    "dashboard/docente/contenido/",
    teacher_activity_list,
    name="docente_contenido",
),
path(
    "dashboard/docente/contenido/agregar/",
    teacher_activity_create,
    name="docente_activity_create",
),

path("dashboard/docente/historial/", views.panel_module,
     {"role": "docente", "module": "historial"}, name="docente_historial"),


# ======================================
# ESTUDIANTE
# ======================================
path(
    "dashboard/estudiante/notas/",
    student_grade_list,
    name="estudiante_notas",
),
path(
    "dashboard/estudiante/contenido/",
    student_activity_list,
    name="estudiante_contenido",
),

path("dashboard/estudiante/horarios/", views.panel_module,
     {"role": "estudiante", "module": "horarios"}, name="estudiante_horarios"),

path("dashboard/estudiante/boletines/", views.panel_module,
     {"role": "estudiante", "module": "boletines"}, name="estudiante_boletines"),

path("dashboard/estudiante/observaciones/", views.panel_module,
     {"role": "estudiante", "module": "observaciones"}, name="estudiante_observaciones"),

path("dashboard/estudiante/historial/", views.panel_module,
     {"role": "estudiante", "module": "historial"}, name="estudiante_historial"),


# ======================================
# ACUDIENTE
# ======================================
path(
    "dashboard/acudiente/notas/",
    guardian_grade_list,
    name="acudiente_notas",
),
path(
    "dashboard/acudiente/contenido/",
    guardian_activity_list,
    name="acudiente_contenido",
),

path("dashboard/acudiente/observaciones/", views.panel_module,
     {"role": "acudiente", "module": "observaciones"}, name="acudiente_observaciones"),

path("dashboard/acudiente/citaciones/", views.panel_module,
     {"role": "acudiente", "module": "citaciones"}, name="acudiente_citaciones"),

path("dashboard/acudiente/boletines/", views.panel_module,
     {"role": "acudiente", "module": "boletines"}, name="acudiente_boletines"),
path(
    "dashboard/actividades/<int:pk>/archivo/",
    activity_download,
    name="activity_download",
),

path(
    "dashboard/configuracion/",
    views.configuracion,
    name="configuracion",
),
]
=======

from django.urls import path
from . import views
from . import docente_views
from . import acudiente_views


urlpatterns = [
    # ======================================
    # DASHBOARD PRINCIPAL
    # ======================================
    path("inicio/", views.dashboard, name="dashboard"),

    # ======================================
    # DASHBOARDS DE ROLES
    # ======================================
    path(
        "dashboard/rector/",
        views.dashboard_rector,
        name="dashboard_rector",
    ),
    path(
        "dashboard/administrativo/",
        views.dashboard_administrativo,
        name="dashboard_administrativo",
    ),
    path(
        "dashboard/coordinador/",
        views.dashboard_coordinador,
        name="dashboard_coordinador",
    ),
    path(
        "dashboard/docente/",
        views.dashboard_docente,
        name="dashboard_docente",
    ),
    path(
        "dashboard/estudiante/",
        views.dashboard_estudiante,
        name="dashboard_estudiante",
    ),
    path(
        "dashboard/acudiente/",
        views.dashboard_acudiente,
        name="dashboard_acudiente",
    ),

    # ======================================
    # RECTOR
    # ======================================
    path(
        "dashboard/rector/usuarios/",
        views.rector_usuarios,
        name="rector_usuarios",
    ),
    path(
        "dashboard/rector/usuarios/<int:pk>/cambiar-estado/",
        views.rector_usuario_toggle,
        name="rector_usuario_toggle",
    ),
    path(
        "dashboard/rector/materias/",
        views.rector_materias,
        name="rector_materias",
    ),
    path(
        "dashboard/rector/materias/crear/",
        views.rector_materia_crear,
        name="rector_materia_crear",
    ),
    path(
        "dashboard/rector/cursos/",
        views.rector_cursos,
        name="rector_cursos",
    ),
    path(
        "dashboard/rector/cursos/crear/",
        views.rector_curso_crear,
        name="rector_curso_crear",
    ),
    path(
        "dashboard/rector/salones/",
        views.rector_salones,
        name="rector_salones",
    ),
    path(
        "dashboard/rector/horarios/",
        views.rector_horarios,
        name="rector_horarios",
    ),
    path(
        "dashboard/rector/periodos/",
        views.rector_periodos,
        name="rector_periodos",
    ),
    path(
        "dashboard/rector/asignaciones/",
        views.rector_asignaciones,
        name="rector_asignaciones",
    ),
    path(
        "dashboard/rector/matriculas/",
        views.rector_matriculas,
        name="rector_matriculas",
    ),
    path(
        "dashboard/rector/acudientes/",
        views.rector_acudientes,
        name="rector_acudientes",
    ),
    path(
        "dashboard/rector/historial/",
        views.rector_historial,
        name="rector_historial",
    ),
    path(
        "dashboard/rector/reportes/",
        views.rector_reportes,
        name="rector_reportes",
    ),
    path(
        "dashboard/rector/<str:module>/<str:pk>/eliminar/",
        views.rector_registro_eliminar,
        name="rector_registro_eliminar",
    ),

    # ======================================
    # ADMINISTRATIVO
    # ======================================
    path(
        "dashboard/administrativo/estudiantes/",
        views.panel_module,
        {"role": "administrativo", "module": "estudiantes"},
        name="administrativo_estudiantes",
    ),
    path(
        "dashboard/administrativo/boletines/",
        views.panel_module,
        {"role": "administrativo", "module": "boletines"},
        name="administrativo_boletines",
    ),
    path(
        "dashboard/administrativo/historial/",
        views.panel_module,
        {"role": "administrativo", "module": "historial"},
        name="administrativo_historial",
    ),

    # ======================================
    # COORDINADOR
    # ======================================
    path(
        "dashboard/coordinador/observaciones/",
        views.panel_module,
        {"role": "coordinador", "module": "observaciones"},
        name="coordinador_observaciones",
    ),
    path(
        "dashboard/coordinador/citaciones/",
        views.panel_module,
        {"role": "coordinador", "module": "citaciones"},
        name="coordinador_citaciones",
    ),
    path(
        "dashboard/coordinador/docentes/",
        views.panel_module,
        {"role": "coordinador", "module": "docentes"},
        name="coordinador_docentes",
    ),
    path(
        "dashboard/coordinador/reportes/",
        views.panel_module,
        {"role": "coordinador", "module": "reportes"},
        name="coordinador_reportes",
    ),
    path(
        "dashboard/coordinador/historial/",
        views.panel_module,
        {"role": "coordinador", "module": "historial"},
        name="coordinador_historial",
    ),

    # ======================================
    # DOCENTE
    # ======================================
    path(
        "dashboard/docente/clases/",
        views.docente_clases,
        name="docente_clases",
    ),
    path(
        "dashboard/docente/notas/",
        docente_views.docente_notas,
        name="docente_notas",
    ),
    path(
        "dashboard/docente/notas/plantilla-csv/",
        docente_views.docente_plantilla_notas_csv,
        name="docente_plantilla_notas_csv",
    ),
    path(
        "dashboard/docente/citaciones/",
        docente_views.docente_citaciones,
        name="docente_citaciones",
    ),
    path(
        "dashboard/docente/observaciones/",
        docente_views.docente_observaciones,
        name="docente_observaciones",
    ),
    path(
        "dashboard/docente/contenido/",
        docente_views.docente_contenido,
        name="docente_contenido",
    ),
    path(
        "dashboard/docente/historial/",
        docente_views.docente_historial,
        name="docente_historial",
    ),

    # ======================================
    # ESTUDIANTE
    # ======================================
    path(
        "dashboard/estudiante/notas/",
        views.panel_module,
        {"role": "estudiante", "module": "notas"},
        name="estudiante_notas",
    ),
    path(
        "dashboard/estudiante/horarios/",
        views.panel_module,
        {"role": "estudiante", "module": "horarios"},
        name="estudiante_horarios",
    ),
    path(
        "dashboard/estudiante/boletines/",
        views.panel_module,
        {"role": "estudiante", "module": "boletines"},
        name="estudiante_boletines",
    ),
    path(
        "dashboard/estudiante/observaciones/",
        views.panel_module,
        {"role": "estudiante", "module": "observaciones"},
        name="estudiante_observaciones",
    ),
    path(
        "dashboard/estudiante/historial/",
        views.panel_module,
        {"role": "estudiante", "module": "historial"},
        name="estudiante_historial",
    ),

    # ======================================
    # ACUDIENTE
    # ======================================
    path(
        "dashboard/acudiente/notas/",
        acudiente_views.acudiente_notas,
        name="acudiente_notas",
    ),
    path(
        "dashboard/acudiente/observaciones/",
        acudiente_views.acudiente_observaciones,
        name="acudiente_observaciones",
    ),
    path(
        "dashboard/acudiente/citaciones/",
        acudiente_views.acudiente_citaciones,
        name="acudiente_citaciones",
    ),
    path(
        "dashboard/acudiente/boletines/",
        acudiente_views.acudiente_boletines,
        name="acudiente_boletines",
    ),
    path(
        "dashboard/acudiente/boletines/<int:boletin_id>/descargar/",
        acudiente_views.acudiente_descargar_boletin,
        name="acudiente_descargar_boletin",
    ),

    # ======================================
    # CONFIGURACIÓN
    # ======================================
    path(
        "dashboard/configuracion/",
        views.configuracion,
        name="configuracion",
    ),
]
>>>>>>> 7d68a884326e7d16be27399e113cec92b3e90521
