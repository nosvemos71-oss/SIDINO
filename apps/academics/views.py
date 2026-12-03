from pathlib import PurePosixPath

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.roles import get_active_role
from apps.permissions.decorators import role_required

from .forms import (
    AcademicActivityForm,
    AsignacionDocenteForm,
    ObservacionForm,
    TeacherGradeForm,
)
from .models import (
    ActividadAcademica,
    AsignacionDocente,
    Calificacion,
    MatriculaGrupo,
    Observacion,
    VinculoAcudiente,
)


def _render_module(request, role, module_key, module, **context):
    from apps.core.views import PANEL_MODULES

    panel = PANEL_MODULES[role]
    return render(
        request,
        "dashboards/modules/shared/module.html",
        {
            "role": panel["role"],
            "role_description": panel["role_description"],
            "navigation": panel["navigation"],
            "module": module,
            "module_key": module_key,
            "active_url": request.path,
            **context,
        },
    )


def _grade_module_data(role, records):
    summary = records.aggregate(
        total=Count("pk"),
        registradas=Count("nota"),
        pendientes=Count("pk", filter=Q(nota__isnull=True)),
        promedio=Avg("nota"),
    )
    module_key = "notas"
    from apps.core.views import PANEL_MODULES

    module = dict(PANEL_MODULES[role]["modules"][module_key])
    module["stats"] = [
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

    if role == "docente":
        module["columns"] = [
            "Estudiante",
            "Grupo",
            "Asignatura",
            "Evaluación",
            "Nota",
            "Periodo",
            "Estado",
        ]
    elif role == "acudiente":
        module["columns"] = [
            "Estudiante",
            "Grupo",
            "Asignatura",
            "Evaluación",
            "Calificación",
            "Periodo",
            "Estado",
        ]
    else:
        module["columns"] = [
            "Asignatura",
            "Evaluación",
            "Nota",
            "Periodo",
            "Docente",
            "Estado",
        ]

    rows = []
    for grade in records:
        student_name = (
            grade.estudiante.get_full_name()
            or grade.estudiante.get_username()
        )
        teacher_name = (
            grade.docente.get_full_name() or grade.docente.get_username()
            if grade.docente_id
            else "—"
        )
        grade_value = (
            format(grade.nota, ".2f") if grade.nota is not None else "—"
        )
        status = "Registrada" if grade.nota is not None else "Pendiente"

        if role == "docente":
            rows.append([
                student_name,
                grade.grupo.etiqueta,
                grade.asignatura.nombre,
                grade.actividad,
                grade_value,
                grade.get_periodo_display(),
                status,
            ])
        elif role == "acudiente":
            rows.append([
                student_name,
                grade.grupo.etiqueta,
                grade.asignatura.nombre,
                grade.actividad,
                grade_value,
                grade.get_periodo_display(),
                status,
            ])
        else:
            rows.append([
                grade.asignatura.nombre,
                grade.actividad,
                grade_value,
                grade.get_periodo_display(),
                teacher_name,
                status,
            ])
    module["rows"] = rows
    return module


@role_required("Docente")
def teacher_grade_list(request):
    records = (
        Calificacion.objects.filter(docente=request.user)
        .select_related("estudiante", "grupo", "asignatura", "docente")
        .order_by(
            "grupo__grado",
            "grupo__nombre",
            "asignatura__nombre",
            "estudiante__last_name",
            "estudiante__first_name",
            "actividad",
        )
    )
    return _render_module(
        request,
        "docente",
        "notas",
        _grade_module_data("docente", records),
    )


@role_required("Docente")
def teacher_grade_create(request):
    if request.method == "POST":
        form = TeacherGradeForm(request.POST, docente=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "La nota fue registrada correctamente.")
            return redirect("docente_notas")
    else:
        form = TeacherGradeForm(docente=request.user)

    return _render_teacher_form(
        request,
        form,
        title="Agregar nota",
        submit_label="Guardar nota",
        return_url="docente_notas",
    )


@role_required("Estudiante")
def student_grade_list(request):
    records = (
        Calificacion.objects.filter(estudiante=request.user)
        .select_related("estudiante", "grupo", "asignatura", "docente")
        .order_by(
            "grupo__grado",
            "grupo__nombre",
            "asignatura__nombre",
            "periodo",
            "actividad",
        )
    )
    return _render_module(
        request,
        "estudiante",
        "notas",
        _grade_module_data("estudiante", records),
    )


@role_required("Acudiente")
def guardian_grade_list(request):
    records = (
        Calificacion.objects.filter(
            estudiante__vinculos_acudientes__acudiente=request.user,
            estudiante__vinculos_acudientes__activo=True,
        )
        .select_related("estudiante", "grupo", "asignatura", "docente")
        .order_by(
            "estudiante__last_name",
            "estudiante__first_name",
            "grupo__grado",
            "grupo__nombre",
            "asignatura__nombre",
            "periodo",
            "actividad",
        )
        .distinct()
    )
    return _render_module(
        request,
        "acudiente",
        "notas",
        _grade_module_data("acudiente", records),
    )


def _render_teacher_form(request, form, title, submit_label, return_url):
    from apps.core.views import PANEL_MODULES

    panel = PANEL_MODULES["docente"]
    return render(
        request,
        "academics/teacher_form.html",
        {
            "role": panel["role"],
            "role_description": panel["role_description"],
            "navigation": panel["navigation"],
            "active_url": request.path,
            "form": form,
            "title": title,
            "submit_label": submit_label,
            "return_url": return_url,
        },
    )


@role_required("Docente")
def teacher_activity_list(request):
    activities = _teacher_activities(request.user)
    return _render_activity_list(
        request,
        "docente",
        activities,
        can_create=True,
    )


@role_required("Docente")
def teacher_activity_create(request):
    if request.method == "POST":
        form = AcademicActivityForm(request.POST, request.FILES, docente=request.user)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "La actividad fue publicada correctamente.",
            )
            return redirect("docente_contenido")
    else:
        form = AcademicActivityForm(docente=request.user)

    return _render_teacher_form(
        request,
        form,
        title="Agregar actividad",
        submit_label="Publicar actividad",
        return_url="docente_contenido",
    )


@role_required("Estudiante")
def student_activity_list(request):
    activities = _student_activities(request.user)
    return _render_activity_list(request, "estudiante", activities)


@role_required("Acudiente")
def guardian_activity_list(request):
    activities = _guardian_activities(request.user)
    return _render_activity_list(request, "acudiente", activities)


def _teacher_activities(teacher):
    return (
        ActividadAcademica.objects.filter(asignacion__docente=teacher)
        .select_related("asignacion__grupo", "asignacion__asignatura")
        .order_by("-creada_en")
    )


def _student_activities(student):
    return (
        ActividadAcademica.objects.filter(
            asignacion__grupo__matriculas__estudiante=student,
            asignacion__grupo__matriculas__activa=True,
        )
        .select_related("asignacion__grupo", "asignacion__asignatura")
        .order_by("-creada_en")
        .distinct()
    )


def _guardian_activities(guardian):
    return (
        ActividadAcademica.objects.filter(
            asignacion__grupo__matriculas__activa=True,
            asignacion__grupo__matriculas__estudiante__vinculos_acudientes__acudiente=guardian,
            asignacion__grupo__matriculas__estudiante__vinculos_acudientes__activo=True,
        )
        .select_related("asignacion__grupo", "asignacion__asignatura")
        .order_by("-creada_en")
        .distinct()
    )


def _render_activity_list(request, role, activities, can_create=False):
    from apps.core.views import PANEL_MODULES

    panel = PANEL_MODULES[role]
    return render(
        request,
        "academics/activity_list.html",
        {
            "role": panel["role"],
            "role_description": panel["role_description"],
            "navigation": panel["navigation"],
            "active_url": request.path,
            "activities": activities,
            "can_create": can_create,
        },
    )


def _can_access_activity(user, activity):
    role = get_active_role(user)
    group = activity.asignacion.grupo

    if role == "docente":
        return activity.asignacion.docente_id == user.pk
    if role == "estudiante":
        return MatriculaGrupo.objects.filter(
            estudiante=user,
            grupo=group,
            activa=True,
        ).exists()
    if role == "acudiente":
        return VinculoAcudiente.objects.filter(
            acudiente=user,
            activo=True,
            estudiante__matriculas_grupo__grupo=group,
            estudiante__matriculas_grupo__activa=True,
        ).exists()
    return False


@login_required
def activity_download(request, pk):
    activity = get_object_or_404(
        ActividadAcademica.objects.select_related("asignacion__grupo"),
        pk=pk,
    )
    if not _can_access_activity(request.user, activity):
        raise PermissionDenied

    try:
        file_handle = activity.archivo_pdf.open("rb")
    except FileNotFoundError as error:
        raise Http404("El archivo PDF no está disponible.") from error

    filename = PurePosixPath(activity.archivo_pdf.name).name
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=filename,
        content_type="application/pdf",
    )


@role_required("Coordinador")
def assignment_list(request):
    asignaciones = (
        AsignacionDocente.objects.filter(activa=True)
        .select_related("docente", "grupo", "asignatura")
        .order_by("grupo__grado", "grupo__nombre", "asignatura__nombre")
    )
    return render(
        request,
        "academics/assignment_list.html",
        {"asignaciones": asignaciones},
    )


@role_required("Coordinador")
def assignment_create(request):
    if request.method == "POST":
        form = AsignacionDocenteForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "La asignación docente fue creada correctamente.",
            )
            return redirect("academics:assignment_list")
    else:
        form = AsignacionDocenteForm()

    return render(
        request,
        "academics/assignment_form.html",
        {
            "form": form,
            "title": "Nueva asignación docente",
        },
    )


@role_required("Coordinador")
@require_POST
def assignment_retirar(request, pk):
    asignacion = get_object_or_404(
        AsignacionDocente,
        pk=pk,
        activa=True,
    )
    asignacion.retirar()
    messages.success(request, "La asignación docente fue retirada.")
    return redirect("academics:assignment_list")


@role_required("Docente")
def teacher_assignments(request):
    asignaciones = (
        AsignacionDocente.objects.filter(
            activa=True,
            docente=request.user,
        )
        .select_related("grupo", "asignatura")
        .order_by("grupo__grado", "grupo__nombre", "asignatura__nombre")
    )
    return render(
        request,
        "academics/teacher_assignments.html",
        {"asignaciones": asignaciones},
    )


@role_required("Docente")
def observation_create(request):
    if request.method == "POST":
        form = ObservacionForm(request.POST, docente=request.user)
        if form.is_valid():
            observacion = form.save(commit=False)
            observacion.docente = request.user
            observacion.save()
            messages.success(
                request,
                "La observación fue registrada correctamente.",
            )
            return redirect("docente_observaciones")
    else:
        form = ObservacionForm(docente=request.user)

    return render(
        request,
        "academics/observation_form.html",
        {"form": form},
    )


# Nombres en español conservados como API estable para las vistas.
asignacion_list = assignment_list
asignacion_create = assignment_create
asignacion_retirar = assignment_retirar
docente_asignaciones = teacher_assignments
