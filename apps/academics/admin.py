from django.contrib import admin

from .models import (
    ActividadAcademica,
    AsignacionDocente,
    Asignatura,
    Calificacion,
    Grupo,
    MatriculaGrupo,
    Observacion,
    VinculoAcudiente,
)


@admin.register(Asignatura)
class AsignaturaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "codigo", "activa")
    list_filter = ("activa",)
    search_fields = ("nombre", "codigo")


@admin.register(Grupo)
class GrupoAdmin(admin.ModelAdmin):
    list_display = ("grado", "nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("grado", "nombre")


@admin.register(AsignacionDocente)
class AsignacionDocenteAdmin(admin.ModelAdmin):
    list_display = ("docente", "asignatura", "grupo", "activa", "creada_en")
    list_filter = ("activa", "grupo", "asignatura")
    search_fields = (
        "docente__username",
        "docente__first_name",
        "docente__last_name",
    )


@admin.register(MatriculaGrupo)
class MatriculaGrupoAdmin(admin.ModelAdmin):
    list_display = ("estudiante", "grupo", "activa", "creada_en")
    list_filter = ("activa", "grupo")
    search_fields = (
        "estudiante__username",
        "estudiante__first_name",
        "estudiante__last_name",
    )


@admin.register(VinculoAcudiente)
class VinculoAcudienteAdmin(admin.ModelAdmin):
    list_display = ("acudiente", "estudiante", "activo", "creado_en")
    list_filter = ("activo",)
    search_fields = (
        "acudiente__username",
        "acudiente__first_name",
        "acudiente__last_name",
        "estudiante__username",
        "estudiante__first_name",
        "estudiante__last_name",
    )


@admin.register(Observacion)
class ObservacionAdmin(admin.ModelAdmin):
    list_display = ("estudiante", "grupo", "tipo", "estado", "docente", "creada_en")
    list_filter = ("tipo", "estado", "grupo")
    search_fields = (
        "estudiante__username",
        "estudiante__first_name",
        "estudiante__last_name",
        "descripcion",
    )


@admin.register(Calificacion)
class CalificacionAdmin(admin.ModelAdmin):
    list_display = (
        "estudiante",
        "grupo",
        "asignatura",
        "actividad",
        "periodo",
        "nota",
        "docente",
    )
    list_filter = ("periodo", "grupo", "asignatura", "docente")
    search_fields = (
        "estudiante__username",
        "estudiante__first_name",
        "estudiante__last_name",
        "asignatura__nombre",
        "actividad",
    )


@admin.register(ActividadAcademica)
class ActividadAcademicaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "asignacion", "creada_en")
    list_filter = ("asignacion__grupo", "asignacion__asignatura")
    search_fields = ("titulo", "comentarios")
