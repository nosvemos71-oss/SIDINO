from django import forms

from apps.academics.models import GroupEnrollment

from .models import Grade


class GradeForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = ("enrollment", "name", "value")
        labels = {
            "enrollment": "Estudiante y grupo",
            "name": "Evaluación",
            "value": "Calificación (0 a 5)",
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["enrollment"].queryset = GroupEnrollment.objects.filter(
            group__teacher=teacher
        ).select_related("student", "group__course", "period")

    def clean_value(self):
        value = self.cleaned_data["value"]
        if value < 0 or value > 5:
            raise forms.ValidationError("La calificación debe estar entre 0 y 5.")
        return value
