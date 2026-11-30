from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="institutional_profile",
    )
    document = models.CharField(max_length=30, unique=True, verbose_name="Documento")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Teléfono")

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.document}"


class Subject(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Nombre de la materia",
    )
    area = models.CharField(
        max_length=100,
        verbose_name="Área académica",
    )
    weekly_hours = models.PositiveIntegerField(
        verbose_name="Intensidad horaria semanal",
    )
    description = models.TextField(
        blank=True,
        verbose_name="Descripción",
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Activa",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
class Course(models.Model):
    GRADE_CHOICES = [
        (1, "Primero"),
        (2, "Segundo"),
        (3, "Tercero"),
        (4, "Cuarto"),
        (5, "Quinto"),
        (6, "Sexto"),
        (7, "Séptimo"),
        (8, "Octavo"),
        (9, "Noveno"),
        (10, "Décimo"),
        (11, "Undécimo"),
    ]

    GROUP_CHOICES = [
        ("A", "A"),
        ("B", "B"),
        ("C", "C"),
        ("D", "D"),
        ("E", "E"),
    ]

    SHIFT_CHOICES = [
        ("mañana", "Mañana"),
        ("tarde", "Tarde"),
        ("noche", "Noche"),
        ("única", "Jornada única"),
    ]

    grade = models.PositiveIntegerField(
        choices=GRADE_CHOICES,
        verbose_name="Grado",
    )

    group = models.CharField(
        max_length=1,
        choices=GROUP_CHOICES,
        verbose_name="Grupo",
    )

    director = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="directed_courses",
        verbose_name="Director de grupo",
    )

    shift = models.CharField(
        max_length=20,
        choices=SHIFT_CHOICES,
        verbose_name="Jornada",
    )

    school_year = models.PositiveIntegerField(
        verbose_name="Año lectivo",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Activo",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("grade", "group", "school_year")
        ordering = ["grade", "group"]

    def __str__(self):
        return f"{self.grade}° {self.group} - {self.school_year}"


class Classroom(models.Model):
    name = models.CharField(max_length=80, unique=True, verbose_name="Salón")
    capacity = models.PositiveIntegerField(verbose_name="Capacidad")
    location = models.CharField(max_length=120, blank=True, verbose_name="Ubicación")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        ordering = ["name"]
        verbose_name = "Salón"
        verbose_name_plural = "Salones"

    def __str__(self):
        return self.name


class AcademicPeriod(models.Model):
    name = models.CharField(max_length=80, verbose_name="Periodo")
    school_year = models.PositiveIntegerField(verbose_name="Año lectivo")
    start_date = models.DateField(verbose_name="Fecha de inicio")
    end_date = models.DateField(verbose_name="Fecha de finalización")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        ordering = ["school_year", "start_date"]
        constraints = [models.UniqueConstraint(fields=["name", "school_year"], name="unique_period_per_year")]

    def __str__(self):
        return f"{self.name} - {self.school_year}"


class AcademicAssignment(models.Model):
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="academic_assignments", verbose_name="Docente")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="assignments", verbose_name="Materia")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="assignments", verbose_name="Curso")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["teacher", "subject", "course"], name="unique_academic_assignment")]

    def __str__(self):
        return f"{self.teacher} - {self.subject} - {self.course}"


class SchoolSchedule(models.Model):
    WEEKDAYS = [(1, "Lunes"), (2, "Martes"), (3, "Miércoles"), (4, "Jueves"), (5, "Viernes"), (6, "Sábado")]
    assignment = models.ForeignKey(AcademicAssignment, on_delete=models.PROTECT, related_name="schedules", verbose_name="Asignación")
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="schedules", verbose_name="Salón")
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS, verbose_name="Día")
    start_time = models.TimeField(verbose_name="Hora de inicio")
    end_time = models.TimeField(verbose_name="Hora de finalización")

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.assignment} - {self.get_weekday_display()}"


class Enrollment(models.Model):
    STATUS_CHOICES = [("activa", "Activa"), ("retirada", "Retirada")]
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enrollments", verbose_name="Estudiante")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="enrollments", verbose_name="Curso")
    school_year = models.PositiveIntegerField(verbose_name="Año lectivo")
    enrolled_at = models.DateField(verbose_name="Fecha de matrícula")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="activa", verbose_name="Estado")

    class Meta:
        ordering = ["-school_year", "student__last_name"]
        constraints = [models.UniqueConstraint(fields=["student", "school_year"], name="unique_student_enrollment_per_year")]

    def __str__(self):
        return f"{self.student} - {self.course} ({self.school_year})"


class GuardianLink(models.Model):
    RELATIONSHIPS = [("Madre", "Madre"), ("Padre", "Padre"), ("Acudiente", "Acudiente"), ("Otro", "Otro")]
    guardian = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="wards", verbose_name="Acudiente")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="guardianships", verbose_name="Estudiante")
    relationship = models.CharField(max_length=20, choices=RELATIONSHIPS, verbose_name="Parentesco")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["guardian", "student"], name="unique_guardian_student_link")]

    def __str__(self):
        return f"{self.guardian} - {self.student}"

class ActivityLog(models.Model):

    ACTION_CHOICES = [
        ("create", "Creación"),
        ("update", "Edición"),
        ("delete", "Eliminación"),
        ("activate", "Activación"),
        ("deactivate", "Desactivación"),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rector_activity_logs",
    )

    actor_name = models.CharField(max_length=150)

    action = models.CharField(
        max_length=12,
        choices=ACTION_CHOICES,
    )

    module = models.CharField(max_length=50)

    description = models.CharField(max_length=255)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Registro de actividad"
        verbose_name_plural = "Historial de actividades"

    def __str__(self):
        return f"{self.actor_name} - {self.get_action_display()}: {self.description}"

from . import academic_models  # noqa: F401, E402
