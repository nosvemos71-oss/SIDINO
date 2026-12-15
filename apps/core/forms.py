
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from .academic_models import (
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
from .models import Course as PreviousCourse, GuardianLink as PreviousGuardianLink, SchoolSchedule as PreviousSchedule, UserProfile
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
        User._meta.get_field("username").run_validators(username)
        query = User.objects.filter(username__iexact=username)

        if self.instance:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise ValidationError("Este nombre de usuario ya existe.")

        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if len(email) > 120:
            raise forms.ValidationError("El correo académico admite máximo 120 caracteres.")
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
    area = forms.CharField(max_length=100, label="Área académica")
    weekly_hours = forms.IntegerField(min_value=1, label="Intensidad horaria semanal")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            for field in ("area", "weekly_hours"):
                if getattr(self.instance, field) is None:
                    self.fields[field].required = False

    def clean_name(self):
        name = self.cleaned_data["name"]
        records = Subject.objects.filter(name=name).exclude(pk=self.instance.pk)
        if records.exists():
            raise ValidationError("Ya existe una materia con este nombre.")
        return name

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
    grade = forms.TypedChoiceField(choices=PreviousCourse.GRADE_CHOICES, coerce=int, label="Grado")
    group = forms.ChoiceField(choices=PreviousCourse.GROUP_CHOICES, label="Grupo")
    shift = forms.ChoiceField(choices=PreviousCourse.SHIFT_CHOICES, label="Jornada")
    school_year = forms.IntegerField(min_value=2020, label="Año lectivo")

    class Meta:
        model = Course
        fields = [
            "name",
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

        self.fields["director"].queryset = AcademicUser.objects.filter(role_id=4).order_by("name")
        if self.instance.pk:
            for field in ("grade", "group", "shift", "school_year"):
                if getattr(self.instance, field) is None:
                    self.fields[field].required = False

    def clean(self):
        data = super().clean()
        if all(data.get(field) for field in ("grade", "group", "school_year")):
            records = Course.objects.filter(
                grade=data["grade"], group=data["group"], school_year=data["school_year"],
            ).exclude(pk=self.instance.pk)
            if records.exists():
                raise ValidationError("Ya existe el curso para este grado, grupo y año.")
        return data


class ClassroomForm(forms.ModelForm):
    capacity = forms.IntegerField(min_value=1, max_value=32767, label="Capacidad")

    class Meta:
        model = Classroom
        fields = ["name", "capacity", "location", "is_active"]


class AcademicPeriodForm(forms.ModelForm):
    school_year = forms.IntegerField(min_value=1901, max_value=2155, label="Año lectivo")

    class Meta:
        model = AcademicPeriod
        fields = ["name", "level", "kind", "school_year", "start_date", "end_date", "is_active"]
        labels = {"name": "Periodo", "level": "Nivel", "kind": "Tipo", "school_year": "Año lectivo",
                  "start_date": "Fecha de inicio", "end_date": "Fecha de finalización"}
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}),
                   "end_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            for field in ("start_date", "end_date"):
                if getattr(self.instance, field) is None:
                    self.fields[field].required = False

    def clean(self):
        data = super().clean()
        if {"name", "school_year"} <= data.keys():
            if AcademicPeriod.objects.filter(
                name=data["name"], school_year=data["school_year"],
            ).exclude(pk=self.instance.pk).exists():
                self.add_error("name", "Ya existe un periodo con este nombre y año.")
        if data.get("start_date") and data.get("end_date") and data["end_date"] < data["start_date"]:
            self.add_error("end_date", "La fecha final debe ser posterior a la fecha inicial.")
        return data


class AcademicAssignmentForm(forms.ModelForm):
    class Meta:
        model = AcademicAssignment
        fields = ["teacher", "subject", "course", "period", "classroom", "schedule"]
        labels = {"teacher": "Docente", "subject": "Materia", "course": "Curso",
                  "period": "Periodo", "classroom": "Salón", "schedule": "Horario"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = AcademicUser.objects.filter(role_id=4).order_by("name")
        self.fields["subject"].queryset = Subject.objects.exclude(is_active=False)
        self.fields["course"].queryset = Course.objects.exclude(is_active=False)
        self.fields["period"].queryset = AcademicPeriod.objects.exclude(is_active=False)
        self.fields["classroom"].queryset = Classroom.objects.exclude(is_active=False)

    def clean(self):
        data = super().clean()
        if not set(self.Meta.fields) <= data.keys():
            return data
        schedule = data["schedule"]
        related = AcademicAssignment.objects.filter(
            period=data["period"],
            schedule__weekday__iexact=schedule.weekday,
            schedule__start_time__lt=schedule.end_time,
            schedule__end_time__gt=schedule.start_time,
        ).exclude(pk=self.instance.pk)
        for field in ("classroom", "teacher", "course"):
            if related.filter(**{field: data[field]}).exists():
                self.add_error(field, "Ya existe una clase que se cruza en ese horario.")
        return data


class SchoolScheduleForm(forms.ModelForm):
    class Meta:
        model = SchoolSchedule
        fields = ["weekday", "start_time", "end_time"]
        labels = {"weekday": "Día", "start_time": "Hora de inicio", "end_time": "Hora de finalización"}
        widgets = {"start_time": forms.TimeInput(attrs={"type": "time"}),
                   "end_time": forms.TimeInput(attrs={"type": "time"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = [label for _, label in PreviousSchedule.WEEKDAYS]
        choices = [(label, label) for label in labels]
        if self.instance.weekday and self.instance.weekday not in labels:
            choices.append((self.instance.weekday, self.instance.weekday))
        self.fields["weekday"] = forms.ChoiceField(label="Día", choices=choices)

    def clean(self):
        data = super().clean()
        start, end, weekday = data.get("start_time"), data.get("end_time"), data.get("weekday")
        if start and end and end <= start:
            self.add_error("end_time", "La hora final debe ser posterior a la inicial.")
        if self.instance.pk and start and end and weekday:
            assignments = AcademicAssignment.objects.filter(schedule=self.instance)
            for assignment in assignments:
                overlapping = AcademicAssignment.objects.filter(
                    period=assignment.period, schedule__weekday__iexact=weekday,
                    schedule__start_time__lt=end, schedule__end_time__gt=start,
                ).exclude(schedule=self.instance)
                if overlapping.filter(Q(classroom=assignment.classroom) |
                                      Q(teacher=assignment.teacher) |
                                      Q(course=assignment.course)).exists():
                    self.add_error("weekday", "El cambio genera un cruce con otra clase.")
                    break
        return data


class EnrollmentForm(forms.ModelForm):
    status = forms.ChoiceField(choices=[("activa", "Activa"), ("retirada", "Retirada")],
                               initial="activa", label="Estado")

    class Meta:
        model = Enrollment
        fields = ["student", "assignment", "enrolled_at", "status"]
        labels = {"student": "Estudiante", "assignment": "Asignación", "enrolled_at": "Fecha de matrícula"}
        widgets = {"enrolled_at": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = AcademicUser.objects.filter(role_id=5).order_by("name")
        self.fields["assignment"].queryset = AcademicAssignment.objects.select_related("teacher", "subject", "course")
        if self.instance.pk and self.instance.enrolled_at is None:
            self.fields["enrolled_at"].required = False

    def clean(self):
        data = super().clean()
        if {"student", "assignment"} <= data.keys():
            if Enrollment.objects.filter(
                student=data["student"], assignment=data["assignment"],
            ).exclude(pk=self.instance.pk).exists():
                self.add_error("student", "El estudiante ya está matriculado en esta asignación.")
        return data


class GuardianLinkForm(forms.ModelForm):
    relationship = forms.ChoiceField(choices=PreviousGuardianLink.RELATIONSHIPS, label="Parentesco")

    class Meta:
        model = GuardianLink
        fields = ["guardian", "student", "relationship"]
        labels = {"guardian": "Acudiente", "student": "Estudiante"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["guardian"].queryset = AcademicUser.objects.filter(role_id=6).order_by("name")
        self.fields["student"].queryset = AcademicUser.objects.filter(role_id=5).order_by("name")
        if self.instance.guardian_id and self.instance.student_id:
            self.fields["guardian"].disabled = True
            self.fields["student"].disabled = True
            if self.instance.relationship is None:
                self.fields["relationship"].required = False
                self.fields["relationship"].choices = [
                    ("", "Sin parentesco registrado"), *self.fields["relationship"].choices,
                ]

    def clean(self):
        data = super().clean()
        if not self.instance.guardian_id and {"guardian", "student"} <= data.keys():
            if GuardianLink.objects.filter(guardian=data["guardian"], student=data["student"]).exists():
                self.add_error("student", "El estudiante ya está vinculado a este acudiente.")
        return data
