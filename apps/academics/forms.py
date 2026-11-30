from django import forms
from django.contrib.auth import get_user_model

from .models import (
    ActividadAcademica,
    AsignacionDocente,
    Asignatura,
    Calificacion,
    Grupo,
    MatriculaGrupo,
    Observacion,
)


User = get_user_model()


class AsignacionDocenteForm(forms.ModelForm):
    class Meta:
        model = AsignacionDocente
        fields = ("docente", "grupo", "asignatura")
        labels = {
            "docente": "Docente",
            "grupo": "Grupo",
            "asignatura": "Asignatura",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["docente"].queryset = User.objects.filter(
            is_active=True,
            groups__name="Docente",
        ).distinct()
        self.fields["grupo"].queryset = Grupo.objects.filter(activo=True)
        self.fields["asignatura"].queryset = Asignatura.objects.filter(activa=True)


class ObservacionForm(forms.ModelForm):
    class Meta:
        model = Observacion
        fields = ("estudiante", "grupo", "tipo", "descripcion")
        labels = {
            "estudiante": "Estudiante",
            "grupo": "Grupo",
            "tipo": "Tipo de observación",
            "descripcion": "Descripción",
        }
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, docente, **kwargs):
        super().__init__(*args, **kwargs)
        grupos_asignados = AsignacionDocente.objects.filter(
            docente=docente,
            activa=True,
            grupo__activo=True,
        ).values("grupo_id")
        self.fields["estudiante"].queryset = User.objects.filter(
            is_active=True,
            groups__name="Estudiante",
        ).distinct()
        self.fields["grupo"].queryset = Grupo.objects.filter(
            pk__in=grupos_asignados,
        )
        if not self.fields["grupo"].queryset.exists():
            self.fields["grupo"].help_text = (
                "No tienes grupos activos asignados. Solicita una asignación "
                "a coordinación antes de registrar una observación."
            )


class AcademicReportFilterForm(forms.Form):
    grupo = forms.ModelChoiceField(
        label="Grupo",
        queryset=Grupo.objects.all(),
        required=False,
        empty_label="Todos los grupos",
    )
    asignatura = forms.ModelChoiceField(
        label="Asignatura",
        queryset=Asignatura.objects.all(),
        required=False,
        empty_label="Todas las asignaturas",
    )
    periodo = forms.ChoiceField(
        label="Periodo",
        choices=(("", "Todos los periodos"),) + Calificacion.PERIODO_CHOICES,
        required=False,
    )


class TeacherGradeForm(forms.ModelForm):
    asignacion = forms.ModelChoiceField(
        label="Asignatura y grupo",
        queryset=AsignacionDocente.objects.none(),
    )

    class Meta:
        model = Calificacion
        fields = ("asignacion", "estudiante", "actividad", "periodo", "nota")
        labels = {
            "estudiante": "Estudiante",
            "actividad": "Evaluación o actividad",
            "periodo": "Periodo",
            "nota": "Nota (0 a 5)",
        }
        help_texts = {
            "nota": "Déjala vacía si la evaluación queda pendiente.",
        }

    def __init__(self, *args, docente, **kwargs):
        super().__init__(*args, **kwargs)
        self.docente = docente
        assignments = AsignacionDocente.objects.filter(
            docente=docente,
            activa=True,
            grupo__activo=True,
            asignatura__activa=True,
        ).select_related("grupo", "asignatura")
        self.fields["asignacion"].queryset = assignments
        if not assignments.exists():
            self.fields["asignacion"].help_text = (
                "No tienes asignaciones activas para registrar calificaciones."
            )
        group_ids = assignments.values("grupo_id")
        enrolled_student_ids = MatriculaGrupo.objects.filter(
            grupo_id__in=group_ids,
            activa=True,
            estudiante__is_active=True,
            estudiante__groups__name="Estudiante",
        ).values("estudiante_id")
        self.fields["estudiante"].queryset = User.objects.filter(
            pk__in=enrolled_student_ids,
        ).order_by("last_name", "first_name", "username").distinct()
        if not self.fields["estudiante"].queryset.exists():
            self.fields["estudiante"].help_text = (
                "No hay estudiantes con matrícula activa en tus grupos asignados."
            )

    def clean(self):
        cleaned_data = super().clean()
        assignment = cleaned_data.get("asignacion")
        student = cleaned_data.get("estudiante")
        activity = cleaned_data.get("actividad")
        period = cleaned_data.get("periodo")

        if assignment and student and not MatriculaGrupo.objects.filter(
            estudiante=student,
            grupo=assignment.grupo,
            activa=True,
        ).exists():
            self.add_error(
                "estudiante",
                "El estudiante no está matriculado activamente en este grupo.",
            )

        if assignment and student and activity and period and Calificacion.objects.filter(
            estudiante=student,
            grupo=assignment.grupo,
            asignatura=assignment.asignatura,
            periodo=period,
            actividad=activity,
        ).exists():
            self.add_error(
                "actividad",
                "Ya existe una calificación para esta evaluación y estudiante.",
            )

        return cleaned_data

    def save(self, commit=True):
        grade = super().save(commit=False)
        assignment = self.cleaned_data["asignacion"]
        grade.docente = self.docente
        grade.grupo = assignment.grupo
        grade.asignatura = assignment.asignatura
        if commit:
            grade.save()
        return grade


class AcademicActivityForm(forms.ModelForm):
    class Meta:
        model = ActividadAcademica
        fields = ("asignacion", "titulo", "archivo_pdf", "comentarios")
        labels = {
            "asignacion": "Asignatura y grupo",
            "titulo": "Título de la actividad",
            "archivo_pdf": "Archivo PDF",
            "comentarios": "Comentarios e instrucciones",
        }
        help_texts = {
            "archivo_pdf": "PDF de máximo 10 MB.",
        }
        widgets = {
            "comentarios": forms.Textarea(attrs={"rows": 6}),
        }

    def __init__(self, *args, docente, **kwargs):
        super().__init__(*args, **kwargs)
        assignments = AsignacionDocente.objects.filter(
            docente=docente,
            activa=True,
            grupo__activo=True,
            asignatura__activa=True,
        ).select_related("grupo", "asignatura")
        self.fields["asignacion"].queryset = assignments
        if not assignments.exists():
            self.fields["asignacion"].help_text = (
                "No tienes asignaciones activas para publicar actividades."
            )

