"""Provision the original academic schema without importing backup records."""

from django.db import migrations


TABLE_DEFINITIONS = (
    """CREATE TABLE IF NOT EXISTS `atributo` (
  `id_atributo` int(11) NOT NULL AUTO_INCREMENT,
  `nombre_atributo` varchar(80) NOT NULL,
  PRIMARY KEY (`id_atributo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `curso` (
  `id_curso` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(80) NOT NULL,
  PRIMARY KEY (`id_curso`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `horario` (
  `id_horario` int(11) NOT NULL AUTO_INCREMENT,
  `dia` varchar(20) NOT NULL,
  `hora_inicio` time NOT NULL,
  `hora_fin` time NOT NULL,
  PRIMARY KEY (`id_horario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `materia` (
  `id_materia` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  PRIMARY KEY (`id_materia`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `periodo_academico` (
  `id_periodo` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(80) NOT NULL,
  `nivel` varchar(60) NOT NULL,
  `tipo` varchar(60) NOT NULL,
  `anio` year(4) NOT NULL,
  PRIMARY KEY (`id_periodo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `permiso` (
  `id_permiso` int(11) NOT NULL AUTO_INCREMENT,
  `nombre_permiso` varchar(100) NOT NULL,
  `tabla_objetivo` varchar(100) NOT NULL,
  PRIMARY KEY (`id_permiso`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `rol` (
  `id_rol` int(11) NOT NULL AUTO_INCREMENT,
  `nombre_rol` varchar(60) NOT NULL,
  PRIMARY KEY (`id_rol`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `salon` (
  `id_salon` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(80) NOT NULL,
  `capacidad` smallint(6) NOT NULL,
  `ubicacion` varchar(120) NOT NULL,
  PRIMARY KEY (`id_salon`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `rol_permiso` (
  `id_rol` int(11) NOT NULL,
  `id_permiso` int(11) NOT NULL,
  PRIMARY KEY (`id_rol`,`id_permiso`),
  KEY `fk_rolpermiso_permiso` (`id_permiso`),
  CONSTRAINT `fk_rolpermiso_permiso` FOREIGN KEY (`id_permiso`) REFERENCES `permiso` (`id_permiso`),
  CONSTRAINT `fk_rolpermiso_rol` FOREIGN KEY (`id_rol`) REFERENCES `rol` (`id_rol`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `usuario` (
  `id_usuario` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(120) NOT NULL,
  `correo` varchar(120) NOT NULL,
  `contrasena` varchar(255) NOT NULL,
  `id_rol` int(11) NOT NULL,
  PRIMARY KEY (`id_usuario`),
  UNIQUE KEY `correo` (`correo`),
  KEY `fk_usuario_rol` (`id_rol`),
  CONSTRAINT `fk_usuario_rol` FOREIGN KEY (`id_rol`) REFERENCES `rol` (`id_rol`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `acudiente_estudiante` (
  `id_acudiente` int(11) NOT NULL,
  `id_estudiante` int(11) NOT NULL,
  PRIMARY KEY (`id_acudiente`,`id_estudiante`),
  KEY `fk_acud_estudiante` (`id_estudiante`),
  CONSTRAINT `fk_acud_acudiente` FOREIGN KEY (`id_acudiente`) REFERENCES `usuario` (`id_usuario`),
  CONSTRAINT `fk_acud_estudiante` FOREIGN KEY (`id_estudiante`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `asignacion_academica` (
  `id_asignacion` int(11) NOT NULL AUTO_INCREMENT,
  `id_docente` int(11) NOT NULL,
  `id_materia` int(11) NOT NULL,
  `id_periodo` int(11) NOT NULL,
  `id_salon` int(11) NOT NULL,
  `id_horario` int(11) NOT NULL,
  `id_curso` int(11) NOT NULL,
  PRIMARY KEY (`id_asignacion`),
  KEY `fk_asig_docente` (`id_docente`),
  KEY `fk_asig_materia` (`id_materia`),
  KEY `fk_asig_periodo` (`id_periodo`),
  KEY `fk_asig_salon` (`id_salon`),
  KEY `fk_asig_horario` (`id_horario`),
  KEY `fk_asig_curso` (`id_curso`),
  CONSTRAINT `fk_asig_curso` FOREIGN KEY (`id_curso`) REFERENCES `curso` (`id_curso`),
  CONSTRAINT `fk_asig_docente` FOREIGN KEY (`id_docente`) REFERENCES `usuario` (`id_usuario`),
  CONSTRAINT `fk_asig_horario` FOREIGN KEY (`id_horario`) REFERENCES `horario` (`id_horario`),
  CONSTRAINT `fk_asig_materia` FOREIGN KEY (`id_materia`) REFERENCES `materia` (`id_materia`),
  CONSTRAINT `fk_asig_periodo` FOREIGN KEY (`id_periodo`) REFERENCES `periodo_academico` (`id_periodo`),
  CONSTRAINT `fk_asig_salon` FOREIGN KEY (`id_salon`) REFERENCES `salon` (`id_salon`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `boletin` (
  `id_boletin` int(11) NOT NULL AUTO_INCREMENT,
  `id_estudiante` int(11) NOT NULL,
  `id_periodo` int(11) NOT NULL,
  `fecha` date NOT NULL,
  PRIMARY KEY (`id_boletin`),
  KEY `fk_boletin_estudiante` (`id_estudiante`),
  KEY `fk_boletin_periodo` (`id_periodo`),
  CONSTRAINT `fk_boletin_estudiante` FOREIGN KEY (`id_estudiante`) REFERENCES `usuario` (`id_usuario`),
  CONSTRAINT `fk_boletin_periodo` FOREIGN KEY (`id_periodo`) REFERENCES `periodo_academico` (`id_periodo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `historial_accion` (
  `id_historial` int(11) NOT NULL AUTO_INCREMENT,
  `id_usuario` int(11) NOT NULL,
  `accion` varchar(255) NOT NULL,
  `tabla_afectada` varchar(100) NOT NULL,
  `fecha` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id_historial`),
  KEY `fk_histaccion_usuario` (`id_usuario`),
  CONSTRAINT `fk_histaccion_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `historial_chatbot` (
  `id_chat` int(11) NOT NULL AUTO_INCREMENT,
  `id_usuario` int(11) NOT NULL,
  `mensaje` text NOT NULL,
  `respuesta` text NOT NULL,
  `fecha` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id_chat`),
  KEY `fk_chatbot_usuario` (`id_usuario`),
  CONSTRAINT `fk_chatbot_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `usuario_atributo` (
  `id_usuario` int(11) NOT NULL,
  `id_atributo` int(11) NOT NULL,
  `valor` varchar(255) NOT NULL,
  PRIMARY KEY (`id_usuario`,`id_atributo`),
  KEY `fk_usuarioatrib_atributo` (`id_atributo`),
  CONSTRAINT `fk_usuarioatrib_atributo` FOREIGN KEY (`id_atributo`) REFERENCES `atributo` (`id_atributo`),
  CONSTRAINT `fk_usuarioatrib_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `citacion` (
  `id_citacion` int(11) NOT NULL AUTO_INCREMENT,
  `id_estudiante` int(11) NOT NULL,
  `id_asignacion` int(11) NOT NULL,
  `motivo` text NOT NULL,
  `fecha` date NOT NULL,
  PRIMARY KEY (`id_citacion`),
  KEY `fk_cit_estudiante` (`id_estudiante`),
  KEY `fk_cit_asignacion` (`id_asignacion`),
  CONSTRAINT `fk_cit_asignacion` FOREIGN KEY (`id_asignacion`) REFERENCES `asignacion_academica` (`id_asignacion`),
  CONSTRAINT `fk_cit_estudiante` FOREIGN KEY (`id_estudiante`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `contenido` (
  `id_contenido` int(11) NOT NULL AUTO_INCREMENT,
  `titulo` varchar(150) NOT NULL,
  `descripcion` text DEFAULT NULL,
  `archivo` varchar(255) DEFAULT NULL,
  `id_asignacion` int(11) NOT NULL,
  PRIMARY KEY (`id_contenido`),
  KEY `fk_contenido_asignacion` (`id_asignacion`),
  CONSTRAINT `fk_contenido_asignacion` FOREIGN KEY (`id_asignacion`) REFERENCES `asignacion_academica` (`id_asignacion`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `matricula` (
  `id_matricula` int(11) NOT NULL AUTO_INCREMENT,
  `id_estudiante` int(11) NOT NULL,
  `id_asignacion` int(11) NOT NULL,
  PRIMARY KEY (`id_matricula`),
  KEY `fk_matricula_estudiante` (`id_estudiante`),
  KEY `fk_matricula_asignacion` (`id_asignacion`),
  CONSTRAINT `fk_matricula_asignacion` FOREIGN KEY (`id_asignacion`) REFERENCES `asignacion_academica` (`id_asignacion`),
  CONSTRAINT `fk_matricula_estudiante` FOREIGN KEY (`id_estudiante`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `observador` (
  `id_observacion` int(11) NOT NULL AUTO_INCREMENT,
  `id_estudiante` int(11) NOT NULL,
  `id_asignacion` int(11) NOT NULL,
  `descripcion` text NOT NULL,
  `fecha` date NOT NULL,
  PRIMARY KEY (`id_observacion`),
  KEY `fk_obs_estudiante` (`id_estudiante`),
  KEY `fk_obs_asignacion` (`id_asignacion`),
  CONSTRAINT `fk_obs_asignacion` FOREIGN KEY (`id_asignacion`) REFERENCES `asignacion_academica` (`id_asignacion`),
  CONSTRAINT `fk_obs_estudiante` FOREIGN KEY (`id_estudiante`) REFERENCES `usuario` (`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `nota` (
  `id_nota` int(11) NOT NULL AUTO_INCREMENT,
  `id_matricula` int(11) NOT NULL,
  `valor` decimal(5,2) NOT NULL,
  `tipo` varchar(60) NOT NULL,
  `porcentaje` decimal(5,2) NOT NULL,
  `fecha` date NOT NULL,
  PRIMARY KEY (`id_nota`),
  KEY `fk_nota_matricula` (`id_matricula`),
  CONSTRAINT `fk_nota_matricula` FOREIGN KEY (`id_matricula`) REFERENCES `matricula` (`id_matricula`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    """CREATE TABLE IF NOT EXISTS `boletin_detalle` (
  `id_detalle` int(11) NOT NULL AUTO_INCREMENT,
  `id_boletin` int(11) NOT NULL,
  `id_nota` int(11) NOT NULL,
  PRIMARY KEY (`id_detalle`),
  KEY `fk_boletindet_boletin` (`id_boletin`),
  KEY `fk_boletindet_nota` (`id_nota`),
  CONSTRAINT `fk_boletindet_boletin` FOREIGN KEY (`id_boletin`) REFERENCES `boletin` (`id_boletin`),
  CONSTRAINT `fk_boletindet_nota` FOREIGN KEY (`id_nota`) REFERENCES `nota` (`id_nota`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
)

INSTITUTIONAL_ROLES = (
    (1, "Rectoria"),
    (2, "Coordinacion"),
    (3, "Administrativo"),
    (4, "Docente"),
    (5, "Estudiante"),
    (6, "Acudiente"),
)


def provision_academic_schema(apps, schema_editor):
    for definition in TABLE_DEFINITIONS:
        schema_editor.execute(definition)

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT id_rol FROM rol LIMIT 1")
        if cursor.fetchone() is None:
            cursor.executemany(
                "INSERT INTO rol (id_rol, nombre_rol) VALUES (%s, %s)",
                INSTITUTIONAL_ROLES,
            )


class Migration(migrations.Migration):
    atomic = False
    dependencies = [("core", "0006_activitylog")]
    operations = [migrations.RunPython(provision_academic_schema)]
