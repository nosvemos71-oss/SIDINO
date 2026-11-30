from django.conf import settings
from django.db import models


class AcademicUser(models.Model):
    id = models.AutoField(primary_key=True, db_column="id_usuario")
    name = models.CharField(max_length=120, db_column="nombre")
    email = models.EmailField(max_length=120, db_column="correo", unique=True)
    password = models.CharField(max_length=255, db_column="contrasena")
    role_id = models.IntegerField(db_column="id_rol")
    django_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        db_column="django_user_id",
        on_delete=models.PROTECT,
        related_name="academic_identity",
        null=True,
    )

    class Meta:
        managed = False
        db_table = "usuario"

    def __str__(self):
        return self.name


class PendingAcademicIdentity(models.Model):
    django_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        primary_key=True,
        on_delete=models.CASCADE,
    )

class OriginalAcademicRecord(models.Model):
    class Meta:
        abstract = True
        managed = False


class AcademicSubject(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_materia")
    name = models.CharField(max_length=100, db_column="nombre")
    area = models.CharField(max_length=100, null=True)
    weekly_hours = models.PositiveIntegerField(null=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "materia"
        ordering = ["name"]

    def __str__(self):
        return self.name


class AcademicCourse(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_curso")
    name = models.CharField(max_length=80, db_column="nombre")
    grade = models.PositiveIntegerField(null=True)
    group = models.CharField(max_length=1, null=True)
    director = models.ForeignKey(
        AcademicUser, on_delete=models.PROTECT, null=True, blank=True,
        related_name="directed_legacy_courses",
    )
    shift = models.CharField(max_length=20, null=True)
    school_year = models.PositiveIntegerField(null=True)
    is_active = models.BooleanField(default=True, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "curso"
        ordering = ["name"]

    def __str__(self):
        return self.name


class AcademicClassroom(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_salon")
    name = models.CharField(max_length=80, db_column="nombre")
    capacity = models.PositiveSmallIntegerField(db_column="capacidad")
    location = models.CharField(max_length=120, blank=True, db_column="ubicacion")
    is_active = models.BooleanField(default=True, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "salon"
        ordering = ["name"]

    def __str__(self):
        return self.name


class OriginalAcademicPeriod(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_periodo")
    name = models.CharField(max_length=80, db_column="nombre")
    level = models.CharField(max_length=60, db_column="nivel")
    kind = models.CharField(max_length=60, db_column="tipo")
    school_year = models.PositiveIntegerField(db_column="anio")
    start_date = models.DateField(null=True)
    end_date = models.DateField(null=True)
    is_active = models.BooleanField(default=True, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "periodo_academico"
        ordering = ["school_year", "start_date", "name"]

    def __str__(self):
        return f"{self.name} · {self.school_year}"


class AcademicSchedule(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_horario")
    weekday = models.CharField(max_length=20, db_column="dia")
    start_time = models.TimeField(db_column="hora_inicio")
    end_time = models.TimeField(db_column="hora_fin")

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "horario"
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.weekday} · {self.start_time:%H:%M}–{self.end_time:%H:%M}"


class OriginalAcademicAssignment(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_asignacion")
    teacher = models.ForeignKey(AcademicUser, models.PROTECT, db_column="id_docente")
    subject = models.ForeignKey(AcademicSubject, models.PROTECT, db_column="id_materia")
    course = models.ForeignKey(AcademicCourse, models.PROTECT, db_column="id_curso")
    period = models.ForeignKey(OriginalAcademicPeriod, models.PROTECT, db_column="id_periodo")
    classroom = models.ForeignKey(AcademicClassroom, models.PROTECT, db_column="id_salon")
    schedule = models.ForeignKey(AcademicSchedule, models.PROTECT, db_column="id_horario")

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "asignacion_academica"

    def __str__(self):
        return f"{self.teacher} · {self.subject} · {self.course}"


class AcademicEnrollment(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_matricula")
    student = models.ForeignKey(AcademicUser, models.PROTECT, db_column="id_estudiante")
    assignment = models.ForeignKey(OriginalAcademicAssignment, models.PROTECT, db_column="id_asignacion")
    enrolled_at = models.DateField(null=True)
    status = models.CharField(max_length=12, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "matricula"

    @classmethod
    def valid(cls):
        return cls.objects.filter(student__role_id=5).exclude(status="retirada")

    def __str__(self):
        return f"{self.student} · {self.assignment}"


class AcademicGuardianLink(OriginalAcademicRecord):
    pk = models.CompositePrimaryKey("guardian_id", "student_id")
    guardian = models.ForeignKey(AcademicUser, models.PROTECT, db_column="id_acudiente", related_name="+")
    student = models.ForeignKey(AcademicUser, models.PROTECT, db_column="id_estudiante", related_name="+")
    relationship = models.CharField(max_length=20, null=True)

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "acudiente_estudiante"

    @property
    def url_id(self):
        return f"{self.guardian_id}-{self.student_id}"

    def __str__(self):
        return f"{self.guardian} · {self.student}"


class AcademicActivity(OriginalAcademicRecord):
    id = models.AutoField(primary_key=True, db_column="id_historial")
    actor = models.ForeignKey(AcademicUser, models.PROTECT, db_column="id_usuario", null=True)
    actor_name = models.CharField(max_length=150, null=True)
    action = models.CharField(max_length=12, null=True)
    module = models.CharField(max_length=100, db_column="tabla_afectada")
    description = models.CharField(max_length=255, db_column="accion")
    created_at = models.DateTimeField(auto_now_add=True, db_column="fecha")

    class Meta(OriginalAcademicRecord.Meta):
        db_table = "historial_accion"
        ordering = ["-created_at", "-pk"]

    @property
    def display_actor(self):
        return self.actor_name or (self.actor.name if self.actor else "Sin identificación")
