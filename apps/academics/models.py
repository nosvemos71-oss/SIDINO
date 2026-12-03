from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models


MAX_ACTIVITY_PDF_SIZE = 10 * 1024 * 1024


def validate_activity_pdf(uploaded_file):
    if uploaded_file.size > MAX_ACTIVITY_PDF_SIZE:
        raise ValidationError("El archivo PDF no puede superar los 10 MB.")

    try:
        original_position = uploaded_file.tell()
        uploaded_file.seek(0)
        signature = uploaded_file.read(5)
        uploaded_file.seek(original_position)
    except (AttributeError, OSError, ValueError) as error:
        raise ValidationError("No se pudo validar el archivo PDF.") from error

    if signature != b"%PDF-":
        raise ValidationError("El archivo debe ser un documento PDF válido.")


class Asignatura(models.Model):
    nombre = models.CharField("Nombre", max_length=150)
    codigo = models.CharField("Código", max_length=30, unique=True)
    activa = models.BooleanField("Activa", default=True)

    class Meta:
        ordering = ("nombre",)
        verbose_name = "Asignatura"
        verbose_name_plural = "Asignaturas"

    def __str__(self):
        return self.nombre


class Grupo(models.Model):
    grado = models.CharField("Grado", max_length=30)
    nombre = models.CharField("Grupo", max_length=30)
    activo = models.BooleanField("Activo", default=True)

    class Meta:
        ordering = ("grado", "nombre")
        verbose_name = "Grupo"
        verbose_name_plural = "Grupos"
        constraints = [
            models.UniqueConstraint(
                fields=("grado", "nombre"),
                name="uniq_academics_group_grade_name",
            ),
        ]

    @property
    def etiqueta(self):
        return f"{self.grado} {self.nombre}".strip()

    def __str__(self):
        return self.etiqueta


class AsignacionDocente(models.Model):
    docente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="asignaciones_docentes",
        verbose_name="Docente",
    )
    grupo = models.ForeignKey(
        Grupo,
        on_delete=models.PROTECT,
        related_name="asignaciones",
        verbose_name="Grupo",
    )
    asignatura = models.ForeignKey(
        Asignatura,
        on_delete=models.PROTECT,
        related_name="asignaciones",
        verbose_name="Asignatura",
    )
    activa = models.BooleanField("Vigente", default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("grupo", "asignatura", "docente")
        verbose_name = "Asignación docente"
        verbose_name_plural = "Asignaciones docentes"
        constraints = [
            models.UniqueConstraint(
                fields=("docente", "grupo", "asignatura"),
                condition=models.Q(activa=True),
                name="uniq_active_teacher_group_subject",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        if self.docente_id:
            if not self.docente.is_active:
                errors["docente"] = "El docente debe estar activo."
            if not self.docente.groups.filter(name="Docente").exists():
                errors["docente"] = "El usuario seleccionado debe tener rol docente."

        if self.grupo_id and not self.grupo.activo:
            errors["grupo"] = "El grupo debe existir y estar activo."

        if self.asignatura_id and not self.asignatura.activa:
            errors["asignatura"] = "La asignatura debe existir y estar activa."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def retirar(self):
        self.activa = False
        self.save(update_fields=["activa"])

    def __str__(self):
        return f"{self.docente} - {self.asignatura} - {self.grupo}"


class MatriculaGrupo(models.Model):
    estudiante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="matriculas_grupo",
        verbose_name="Estudiante",
    )
    grupo = models.ForeignKey(
        Grupo,
        on_delete=models.PROTECT,
        related_name="matriculas",
        verbose_name="Grupo",
    )
    activa = models.BooleanField("Activa", default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("grupo", "estudiante")
        verbose_name = "Matrícula de grupo"
        verbose_name_plural = "Matrículas de grupo"
        constraints = [
            models.UniqueConstraint(
                fields=("estudiante", "grupo"),
                name="uniq_student_group_enrollment",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        if self.estudiante_id:
            if not self.estudiante.is_active:
                errors["estudiante"] = "El estudiante debe estar activo."
            if not self.estudiante.groups.filter(name="Estudiante").exists():
                errors["estudiante"] = "El usuario debe tener rol estudiante."

        if self.grupo_id and not self.grupo.activo:
            errors["grupo"] = "El grupo debe estar activo."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.estudiante} - {self.grupo}"


class VinculoAcudiente(models.Model):
    acudiente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vinculos_estudiantes",
        verbose_name="Acudiente",
    )
    estudiante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vinculos_acudientes",
        verbose_name="Estudiante",
    )
    activo = models.BooleanField("Activo", default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("acudiente", "estudiante")
        verbose_name = "Vínculo acudiente-estudiante"
        verbose_name_plural = "Vínculos acudiente-estudiante"
        constraints = [
            models.UniqueConstraint(
                fields=("acudiente", "estudiante"),
                name="uniq_guardian_student_link",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        if self.acudiente_id:
            if not self.acudiente.is_active:
                errors["acudiente"] = "El acudiente debe estar activo."
            if not self.acudiente.groups.filter(name="Acudiente").exists():
                errors["acudiente"] = "El usuario debe tener rol acudiente."

        if self.estudiante_id:
            if not self.estudiante.is_active:
                errors["estudiante"] = "El estudiante debe estar activo."
            if not self.estudiante.groups.filter(name="Estudiante").exists():
                errors["estudiante"] = "El usuario debe tener rol estudiante."

        if self.acudiente_id and self.acudiente_id == self.estudiante_id:
            errors["estudiante"] = "El acudiente y el estudiante deben ser distintos."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.acudiente} - {self.estudiante}"


class Observacion(models.Model):
    TIPO_ACADEMICA = "academica"
    TIPO_CONVIVENCIA = "convivencia"
    TIPO_CHOICES = (
        (TIPO_ACADEMICA, "Académica"),
        (TIPO_CONVIVENCIA, "Convivencia"),
    )
    ESTADO_PENDIENTE = "pendiente"
    ESTADO_ATENDIDA = "atendida"
    ESTADO_CHOICES = (
        (ESTADO_PENDIENTE, "Pendiente"),
        (ESTADO_ATENDIDA, "Atendida"),
    )

    estudiante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="observaciones_recibidas",
        verbose_name="Estudiante",
    )
    docente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="observaciones_registradas",
        verbose_name="Docente",
    )
    grupo = models.ForeignKey(
        Grupo,
        on_delete=models.PROTECT,
        related_name="observaciones",
        verbose_name="Grupo",
    )
    tipo = models.CharField(
        "Tipo",
        max_length=20,
        choices=TIPO_CHOICES,
    )
    descripcion = models.TextField("Descripción")
    estado = models.CharField(
        "Estado",
        max_length=20,
        choices=ESTADO_CHOICES,
        default=ESTADO_PENDIENTE,
    )
    creada_en = models.DateTimeField("Fecha de registro", auto_now_add=True)

    class Meta:
        ordering = ("-creada_en",)
        verbose_name = "Observación"
        verbose_name_plural = "Observaciones"

    def clean(self):
        super().clean()
        errors = {}

        if self.estudiante_id:
            if not self.estudiante.is_active:
                errors["estudiante"] = "El estudiante debe estar activo."
            if not self.estudiante.groups.filter(name="Estudiante").exists():
                errors["estudiante"] = "El usuario seleccionado debe tener rol estudiante."

        if self.docente_id:
            if not self.docente.is_active:
                errors["docente"] = "El docente debe estar activo."
            if not self.docente.groups.filter(name="Docente").exists():
                errors["docente"] = "El usuario seleccionado debe tener rol docente."
            if self.grupo_id and not AsignacionDocente.objects.filter(
                docente=self.docente,
                grupo=self.grupo,
                activa=True,
            ).exists():
                errors["grupo"] = "El docente debe tener asignado este grupo."

        if self.grupo_id and not self.grupo.activo:
            errors["grupo"] = "El grupo debe estar activo."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.estudiante} - {self.grupo} - {self.get_tipo_display()}"


class Calificacion(models.Model):
    PERIODO_I = "I"
    PERIODO_II = "II"
    PERIODO_III = "III"
    PERIODO_IV = "IV"
    PERIODO_CHOICES = (
        (PERIODO_I, "Periodo I"),
        (PERIODO_II, "Periodo II"),
        (PERIODO_III, "Periodo III"),
        (PERIODO_IV, "Periodo IV"),
    )

    estudiante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="calificaciones",
        verbose_name="Estudiante",
    )
    docente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="calificaciones_registradas",
        null=True,
        blank=True,
        verbose_name="Docente",
    )
    grupo = models.ForeignKey(
        Grupo,
        on_delete=models.PROTECT,
        related_name="calificaciones",
        verbose_name="Grupo",
    )
    asignatura = models.ForeignKey(
        Asignatura,
        on_delete=models.PROTECT,
        related_name="calificaciones",
        verbose_name="Asignatura",
    )
    periodo = models.CharField(
        "Periodo",
        max_length=3,
        choices=PERIODO_CHOICES,
    )
    actividad = models.CharField(
        "Evaluación o actividad",
        max_length=150,
        default="Calificación general",
    )
    nota = models.DecimalField(
        "Calificación",
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="De 0 a 5. Deja vacío para indicar que está pendiente.",
    )
    creada_en = models.DateTimeField("Fecha de registro", auto_now_add=True)

    class Meta:
        ordering = ("periodo", "grupo", "asignatura", "estudiante")
        verbose_name = "Calificación"
        verbose_name_plural = "Calificaciones"
        constraints = [
            models.UniqueConstraint(
                fields=(
                    "estudiante",
                    "grupo",
                    "asignatura",
                    "periodo",
                    "actividad",
                ),
                name="uniq_grade_student_group_subject_period_activity",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        if self.estudiante_id:
            if not self.estudiante.is_active:
                errors["estudiante"] = "El estudiante debe estar activo."
            if not self.estudiante.groups.filter(name="Estudiante").exists():
                errors["estudiante"] = "El usuario seleccionado debe tener rol estudiante."
            if self.grupo_id and not MatriculaGrupo.objects.filter(
                estudiante=self.estudiante,
                grupo=self.grupo,
            ).exists():
                errors["estudiante"] = "El estudiante no está matriculado en este grupo."

        if self.docente_id:
            if not self.docente.is_active:
                errors["docente"] = "El docente debe estar activo."
            if not self.docente.groups.filter(name="Docente").exists():
                errors["docente"] = "El usuario seleccionado debe tener rol docente."
            if self.grupo_id and self.asignatura_id and not AsignacionDocente.objects.filter(
                docente=self.docente,
                grupo=self.grupo,
                asignatura=self.asignatura,
                activa=True,
            ).exists():
                errors["docente"] = (
                    "El docente debe tener asignados este grupo y asignatura."
                )

        if self.grupo_id and not self.grupo.activo:
            errors["grupo"] = "El grupo debe estar activo."

        if self.asignatura_id and not self.asignatura.activa:
            errors["asignatura"] = "La asignatura debe estar activa."

        if self.nota is not None and not 0 <= self.nota <= 5:
            errors["nota"] = "La calificación debe estar entre 0 y 5."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.estudiante} - {self.asignatura} - {self.actividad} - "
            f"{self.get_periodo_display()}"
        )


class ActividadAcademica(models.Model):
    asignacion = models.ForeignKey(
        AsignacionDocente,
        on_delete=models.PROTECT,
        related_name="actividades",
        verbose_name="Asignación",
    )
    titulo = models.CharField("Título", max_length=150)
    comentarios = models.TextField("Comentarios")
    archivo_pdf = models.FileField(
        "Archivo PDF",
        upload_to="actividades/%Y/%m",
        validators=[
            FileExtensionValidator(allowed_extensions=["pdf"]),
            validate_activity_pdf,
        ],
    )
    creada_en = models.DateTimeField("Fecha de publicación", auto_now_add=True)

    class Meta:
        ordering = ("-creada_en",)
        verbose_name = "Actividad académica"
        verbose_name_plural = "Actividades académicas"

    def clean(self):
        super().clean()
        if self.asignacion_id and not self.asignacion.activa:
            raise ValidationError({
                "asignacion": "La asignación debe estar activa.",
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titulo} - {self.asignacion.asignatura}"


# Aliases claros para integraciones que usan nombres técnicos en inglés.
Subject = Asignatura
AcademicGroup = Grupo
TeacherAssignment = AsignacionDocente
Assignment = AsignacionDocente
Grade = Calificacion
StudentGroupEnrollment = MatriculaGrupo
GuardianStudentLink = VinculoAcudiente
AcademicActivity = ActividadAcademica
