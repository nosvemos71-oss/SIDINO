
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (UserProfile, Subject, Course, Classroom, AcademicPeriod,
                     AcademicAssignment, SchoolSchedule, Enrollment, GuardianLink)
from .roles import ROLE_GROUP_NAMES

User = get_user_model()


class InstitutionalUserForm(forms.Form):
    first_name = forms.CharField(
        label="Nombre",
        max_length=150,
    )
    last_name = forms.CharField(
        label="Apellido",
        max_length=150,
    )
    username = forms.CharField(
        label="Nombre de usuario",
        max_length=150,
    )
    email = forms.EmailField(label="Correo electrónico")
    document = forms.CharField(
        label="Documento",
        max_length=30,
    )
    phone = forms.CharField(
        label="Teléfono",
        max_length=20,
        required=False,
    )
    role = forms.ChoiceField(
        label="Rol",
        choices=[(key, name) for key, name in ROLE_GROUP_NAMES.items()],
    )
    is_active = forms.BooleanField(label="Usuario activo", required=False, initial=True)
    password1 = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput,
        required=False,
    )
    password2 = forms.CharField(
        label="Confirmar contraseña",
        widget=forms.PasswordInput,
        required=False,
    )

    def __init__(self, *args, instance=None, request=None, **kwargs):
        self.instance = instance
        self.request = request
        super().__init__(*args, **kwargs)

        if instance:
            self.fields["first_name"].initial = instance.first_name
            self.fields["last_name"].initial = instance.last_name
            self.fields["username"].initial = instance.username
            self.fields["email"].initial = instance.email
            self.fields["is_active"].initial = instance.is_active

            profile = getattr(instance, "institutional_profile", None)
            if profile:
                self.fields["document"].initial = profile.document
                self.fields["phone"].initial = profile.phone

            group = instance.groups.filter(
                name__in=ROLE_GROUP_NAMES.values()
            ).first()

            if group:
                self.fields["role"].initial = next(
                    key for key, value in ROLE_GROUP_NAMES.items()
                    if value == group.name
                )

            if request and request.user.pk == instance.pk:
                self.fields["role"].disabled = True
                self.fields["is_active"].disabled = True
        else:
            self.fields["password1"].required = True
            self.fields["password2"].required = True

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        query = User.objects.filter(username__iexact=username)

        if self.instance:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise ValidationError("Este nombre de usuario ya existe.")

        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        query = User.objects.filter(email__iexact=email)

        if self.instance:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise ValidationError("Este correo ya está registrado.")

        return email

    def clean_document(self):
        document = self.cleaned_data["document"].strip()
        query = UserProfile.objects.filter(document=document)

        if self.instance:
            query = query.exclude(user=self.instance)

        if query.exists():
            raise ValidationError("Este documento ya está registrado.")

        return document

    def clean(self):
        data = super().clean()
        password1 = data.get("password1")
        password2 = data.get("password2")
        if password1 or password2:
            if password1 != password2:
                self.add_error("password2", "Las contraseñas no coinciden.")
            elif password1:
                try:
                    validate_password(password1, user=self.instance)
                except ValidationError as error:
                    self.add_error("password1", error)
        return data

    def save(self):
        data = self.cleaned_data

        if self.instance:
            user = self.instance
        else:
            user = User()

        user.first_name = data["first_name"]
        user.last_name = data["last_name"]
        user.username = data["username"]
        user.email = data["email"]
        user.is_active = data["is_active"]

        from django.contrib.auth.models import Group

        with transaction.atomic():
            if data["password1"]:
                user.set_password(data["password1"])
            user.save()

            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "document": data["document"],
                    "phone": data["phone"],
                },
            )

            role_group, _ = Group.objects.get_or_create(
                name=ROLE_GROUP_NAMES[data["role"]]
            )
            user.groups.remove(
                *Group.objects.filter(name__in=ROLE_GROUP_NAMES.values())
            )
            user.groups.add(role_group)

        return user


class SubjectForm(forms.ModelForm):

    class Meta:
        model = Subject
        fields = [
            "name",
            "area",
            "weekly_hours",
            "description",
            "is_active",
        ]

        labels = {
            "name": "Nombre de la materia",
            "area": "Área académica",
            "weekly_hours": "Intensidad horaria semanal",
            "description": "Descripción",
            "is_active": "Materia activa",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Ej. Matemáticas",
            }),
            "area": forms.TextInput(attrs={
                "placeholder": "Ej. Ciencias exactas",
            }),
            "weekly_hours": forms.NumberInput(attrs={
                "min": 1,
                "placeholder": "Horas por semana",
            }),
            "description": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Descripción de la materia",
            }),
        }
class CourseForm(forms.ModelForm):

    class Meta:
        model = Course
        fields = [
            "grade",
            "group",
            "director",
            "shift",
            "school_year",
            "is_active",
        ]

        labels = {
            "grade": "Grado",
            "group": "Grupo",
            "director": "Director de grupo",
            "shift": "Jornada",
            "school_year": "Año lectivo",
            "is_active": "Curso activo",
        }

        widgets = {
            "director": forms.Select(),
            "school_year": forms.NumberInput(attrs={
                "min": 2020,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        User = get_user_model()

        self.fields["director"].queryset = User.objects.filter(
            groups__name="Docente",
            is_active=True,
        ).distinct().order_by("first_name", "last_name")

        self.fields["director"].required = False


class ClassroomForm(forms.ModelForm):
    capacity = forms.IntegerField(min_value=1, label="Capacidad")

    class Meta:
        model = Classroom
        fields = ["name", "capacity", "location", "is_active"]


class AcademicPeriodForm(forms.ModelForm):
    class Meta:
        model = AcademicPeriod
        fields = ["name", "school_year", "start_date", "end_date", "is_active"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}),
                   "end_date": forms.DateInput(attrs={"type": "date"})}

    def clean(self):
        data = super().clean()
        if data.get("start_date") and data.get("end_date") and data["end_date"] < data["start_date"]:
            self.add_error("end_date", "La fecha final debe ser posterior a la fecha inicial.")
        return data


class AcademicAssignmentForm(forms.ModelForm):
    class Meta:
        model = AcademicAssignment
        fields = ["teacher", "subject", "course"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = User.objects.filter(groups__name="Docente", is_active=True).distinct().order_by("last_name", "first_name")
        self.fields["subject"].queryset = Subject.objects.filter(is_active=True)
        self.fields["course"].queryset = Course.objects.filter(is_active=True)


class SchoolScheduleForm(forms.ModelForm):
    class Meta:
        model = SchoolSchedule
        fields = ["assignment", "classroom", "weekday", "start_time", "end_time"]
        widgets = {"start_time": forms.TimeInput(attrs={"type": "time"}),
                   "end_time": forms.TimeInput(attrs={"type": "time"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignment"].queryset = AcademicAssignment.objects.select_related("teacher", "subject", "course")
        self.fields["classroom"].queryset = Classroom.objects.filter(is_active=True)

    def clean(self):
        data = super().clean()
        start, end = data.get("start_time"), data.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "La hora final debe ser posterior a la inicial.")
        if not (start and end and data.get("weekday")):
            return data
        assignment, room = data.get("assignment"), data.get("classroom")
        conflicts = SchoolSchedule.objects.filter(weekday=data["weekday"], start_time__lt=end, end_time__gt=start)
        if self.instance.pk:
            conflicts = conflicts.exclude(pk=self.instance.pk)
        if room and conflicts.filter(classroom=room).exists():
            self.add_error("classroom", "El salón ya está ocupado en ese horario.")
        if assignment and conflicts.filter(assignment__teacher=assignment.teacher).exists():
            self.add_error("assignment", "El docente ya tiene una clase en ese horario.")
        if assignment and conflicts.filter(assignment__course=assignment.course).exists():
            self.add_error("assignment", "El curso ya tiene una clase en ese horario.")
        return data


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ["student", "course", "school_year", "enrolled_at", "status"]
        widgets = {"enrolled_at": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = User.objects.filter(groups__name="Estudiante", is_active=True).distinct().order_by("last_name", "first_name")
        self.fields["course"].queryset = Course.objects.filter(is_active=True)

    def clean(self):
        data = super().clean()
        course = data.get("course")
        school_year = data.get("school_year")
        if course and school_year and course.school_year != school_year:
            self.add_error("school_year", "El año debe coincidir con el año lectivo del curso.")
        return data


class GuardianLinkForm(forms.ModelForm):
    class Meta:
        model = GuardianLink
        fields = ["guardian", "student", "relationship"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["guardian"].queryset = User.objects.filter(groups__name="Acudiente", is_active=True).distinct().order_by("last_name", "first_name")
        self.fields["student"].queryset = User.objects.filter(groups__name="Estudiante", is_active=True).distinct().order_by("last_name", "first_name")
