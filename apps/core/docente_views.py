"""Vistas de gestión académica del rol docente.

Las consultas usan el esquema institucional existente y limitan cada operación
a la identidad acad?mica vinculada al docente autenticado.
"""
from decimal import Decimal, InvalidOperation
import csv
import io
import unicodedata
from pathlib import PurePosixPath

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.storage import default_storage
from django.db import connection, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_http_methods

from .roles import role_required
from .signals import academic_id


def _docente_id(request):
    return academic_id(request.user, "docente")


def _rows(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _row(sql, params=()):
    result = _rows(sql, params)
    return result[0] if result else None


def _execute(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.lastrowid


def _asignaciones(docente_id):
    if not docente_id:
        return []
    return _rows(
        """SELECT aa.id_asignacion, ma.nombre AS materia, cu.nombre AS curso,
                  pe.nombre AS periodo, pe.anio AS anio, sa.nombre AS salon,
                  ho.dia AS dia, ho.hora_inicio, ho.hora_fin
           FROM asignacion_academica aa
           INNER JOIN materia ma ON ma.id_materia = aa.id_materia
           INNER JOIN curso cu ON cu.id_curso = aa.id_curso
           INNER JOIN periodo_academico pe ON pe.id_periodo = aa.id_periodo
           INNER JOIN salon sa ON sa.id_salon = aa.id_salon
           INNER JOIN horario ho ON ho.id_horario = aa.id_horario
           WHERE aa.id_docente = %s
           ORDER BY cu.nombre, ma.nombre""",
        [docente_id],
    )


def _asignacion_pertenece(asignacion_id, docente_id):
    if not docente_id:
        return False
    return bool(_row(
        "SELECT id_asignacion FROM asignacion_academica WHERE id_asignacion = %s AND id_docente = %s",
        [asignacion_id, docente_id],
    ))


def _estudiantes(asignacion_id):
    return _rows(
        """SELECT ma.id_matricula, us.id_usuario, us.nombre, us.correo
           FROM matricula ma
           INNER JOIN usuario us ON us.id_usuario = ma.id_estudiante
           WHERE ma.id_asignacion = %s AND us.id_rol = 5
                 AND (ma.status IS NULL OR ma.status <> 'retirada')
           ORDER BY us.nombre""",
        [asignacion_id],
    )


def _registrar_historial(docente_id, accion, tabla):
    if docente_id:
        _execute(
            "INSERT INTO historial_accion (id_usuario, accion, tabla_afectada) VALUES (%s, %s, %s)",
            [docente_id, accion[:255], tabla[:100]],
        )


def _contexto(request, docente_id, **extra):
    context = {
        "docente_vinculado": bool(docente_id),
        "clases": _asignaciones(docente_id),
        "request": request,
    }
    context.update(extra)
    return context


def _fecha_valida(value):
    fecha = parse_date(value or "")
    if not fecha:
        raise ValidationError("Ingresa una fecha válida.")
    return fecha


def _decimal(value, label, minimo=None, maximo=None):
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"El campo {label} debe ser numérico.")
    if not number.is_finite():
        raise ValidationError(f"El campo {label} no es válido.")
    if minimo is not None and number < Decimal(str(minimo)):
        raise ValidationError(f"El campo {label} no puede ser menor que {minimo}.")
    if maximo is not None and number > Decimal(str(maximo)):
        raise ValidationError(f"El campo {label} no puede ser mayor que {maximo}.")
    return number


def _validar_matricula(matricula_id, asignacion_id):
    return _row(
        """SELECT m.id_matricula FROM matricula m
           JOIN usuario u ON u.id_usuario=m.id_estudiante AND u.id_rol=5
           WHERE m.id_matricula=%s AND m.id_asignacion=%s
                 AND (m.status IS NULL OR m.status <> 'retirada')""",
        [matricula_id, asignacion_id],
    )


def _estudiante_matriculado(estudiante_id, asignacion_id):
    return _row(
        """SELECT m.id_matricula FROM matricula m
           JOIN usuario u ON u.id_usuario=m.id_estudiante AND u.id_rol=5
           WHERE m.id_estudiante=%s AND m.id_asignacion=%s
                 AND (m.status IS NULL OR m.status <> 'retirada')""",
        [estudiante_id, asignacion_id],
    )


@role_required("docente")
def docente_observaciones(request):
    docente_id = _docente_id(request)
    if not docente_id:
        return render(request, "dashboards/docente/observaciones.html", _contexto(request, None, observaciones=[], estudiantes_por_clase={}, error_vinculo=True))

    if request.method == "POST":
        accion = request.POST.get("accion", "crear")
        try:
            asignacion_id = int(request.POST.get("id_asignacion", ""))
            if not _asignacion_pertenece(asignacion_id, docente_id):
                raise PermissionDenied
            if accion in {"crear", "editar"}:
                estudiante_id = int(request.POST.get("id_estudiante", ""))
                if not _estudiante_matriculado(estudiante_id, asignacion_id):
                    raise ValidationError("El estudiante no está matriculado en esta clase.")
                descripcion = (request.POST.get("descripcion") or "").strip()
                if not descripcion:
                    raise ValidationError("La descripción es obligatoria.")
                fecha = _fecha_valida(request.POST.get("fecha"))
                with transaction.atomic():
                    if accion == "crear":
                        obs_id = _execute(
                            "INSERT INTO observador (id_estudiante, id_asignacion, descripcion, fecha) VALUES (%s, %s, %s, %s)",
                            [estudiante_id, asignacion_id, descripcion, fecha],
                        )
                        _registrar_historial(docente_id, f"Registró observación (ID {obs_id})", "observador")
                        messages.success(request, "La observación se registró correctamente.")
                    else:
                        obs_id = int(request.POST.get("id_observacion", ""))
                        owned_observation = _row(
                            """SELECT ob.id_observacion FROM observador ob
                               INNER JOIN asignacion_academica aa ON aa.id_asignacion=ob.id_asignacion
                               WHERE ob.id_observacion=%s AND ob.id_asignacion=%s AND aa.id_docente=%s""",
                            [obs_id, asignacion_id, docente_id],
                        )
                        if not owned_observation:
                            raise Http404
                        _execute(
                            "UPDATE observador SET id_estudiante=%s, descripcion=%s, fecha=%s WHERE id_observacion=%s AND id_asignacion=%s",
                            [estudiante_id, descripcion, fecha, obs_id, asignacion_id],
                        )
                        _registrar_historial(docente_id, f"Editó observación (ID {obs_id})", "observador")
                        messages.success(request, "La observación se actualizó correctamente.")
            elif accion == "eliminar":
                obs_id = int(request.POST.get("id_observacion", ""))
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """DELETE FROM observador WHERE id_observacion=%s AND id_asignacion=%s
                               AND id_asignacion IN (SELECT id_asignacion FROM asignacion_academica WHERE id_docente=%s)""",
                            [obs_id, asignacion_id, docente_id],
                        )
                        if cursor.rowcount != 1:
                            raise Http404
                    _registrar_historial(docente_id, f"Eliminó observación (ID {obs_id})", "observador")
                messages.success(request, "La observación se eliminó correctamente.")
            else:
                raise ValidationError("Operación no válida.")
        except PermissionDenied:
            raise
        except Http404:
            raise
        except (ValueError, ValidationError) as error:
            messages.error(request, error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Verifica los datos ingresados."))
        return redirect("docente_observaciones")

    observaciones = _rows(
        """SELECT ob.id_observacion, ob.id_estudiante, ob.id_asignacion, ob.descripcion, ob.fecha,
                  us.nombre AS estudiante, cu.nombre AS curso, ma.nombre AS materia
           FROM observador ob
           INNER JOIN usuario us ON us.id_usuario=ob.id_estudiante AND us.id_rol=5
           INNER JOIN asignacion_academica aa ON aa.id_asignacion=ob.id_asignacion
           INNER JOIN curso cu ON cu.id_curso=aa.id_curso
           INNER JOIN materia ma ON ma.id_materia=aa.id_materia
           WHERE aa.id_docente=%s ORDER BY ob.fecha DESC, us.nombre""",
        [docente_id],
    )
    clases = _asignaciones(docente_id)
    for clase in clases:
        clase["estudiantes"] = _estudiantes(clase["id_asignacion"])
    return render(request, "dashboards/docente/observaciones.html", {"docente_vinculado": True, "clases": clases, "observaciones": observaciones})


@role_required("docente")
def docente_contenido(request):
    docente_id = _docente_id(request)
    if not docente_id:
        return render(request, "dashboards/docente/contenido.html", _contexto(request, None, contenidos=[], error_vinculo=True))

    if request.method == "POST":
        accion = request.POST.get("accion", "crear")
        archivo_nuevo = None
        try:
            asignacion_id = int(request.POST.get("id_asignacion", ""))
            if not _asignacion_pertenece(asignacion_id, docente_id):
                raise PermissionDenied
            if accion in {"crear", "editar"}:
                titulo = (request.POST.get("titulo") or "").strip()
                descripcion = (request.POST.get("descripcion") or "").strip()
                if not titulo or len(titulo) > 150:
                    raise ValidationError("El título es obligatorio y admite máximo 150 caracteres.")
                upload = request.FILES.get("archivo")
                if upload and upload.size > 20 * 1024 * 1024:
                    raise ValidationError("El archivo supera el límite de 20 MB.")
                if upload:
                    archivo_nuevo = default_storage.save(f"docente/contenidos/{PurePosixPath((upload.name or "archivo").replace("\\", "/")).name}", upload)
                with transaction.atomic():
                    if accion == "crear":
                        contenido_id = _execute(
                            "INSERT INTO contenido (titulo, descripcion, archivo, id_asignacion) VALUES (%s, %s, %s, %s)",
                            [titulo, descripcion or None, archivo_nuevo, asignacion_id],
                        )
                        _registrar_historial(docente_id, f"Publicó contenido (ID {contenido_id})", "contenido")
                        messages.success(request, "El material se publicó correctamente.")
                    else:
                        contenido_id = int(request.POST.get("id_contenido", ""))
                        actual = _row(
                            "SELECT id_contenido, archivo FROM contenido WHERE id_contenido=%s AND id_asignacion=%s",
                            [contenido_id, asignacion_id],
                        )
                        if not actual:
                            raise Http404
                        ruta_archivo = archivo_nuevo or actual["archivo"]
                        _execute(
                            "UPDATE contenido SET titulo=%s, descripcion=%s, archivo=%s WHERE id_contenido=%s AND id_asignacion=%s",
                            [titulo, descripcion or None, ruta_archivo, contenido_id, asignacion_id],
                        )
                        if archivo_nuevo and actual["archivo"]:
                            default_storage.delete(actual["archivo"])
                        _registrar_historial(docente_id, f"Editó contenido (ID {contenido_id})", "contenido")
                        messages.success(request, "El material se actualizó correctamente.")
            elif accion == "eliminar":
                contenido_id = int(request.POST.get("id_contenido", ""))
                with transaction.atomic():
                    actual = _row(
                        "SELECT archivo FROM contenido WHERE id_contenido=%s AND id_asignacion=%s",
                        [contenido_id, asignacion_id],
                    )
                    if not actual:
                        raise Http404
                    _execute("DELETE FROM contenido WHERE id_contenido=%s AND id_asignacion=%s", [contenido_id, asignacion_id])
                    _registrar_historial(docente_id, f"Eliminó contenido (ID {contenido_id})", "contenido")
                if actual["archivo"]:
                    default_storage.delete(actual["archivo"])
                messages.success(request, "El material se eliminó correctamente.")
            else:
                raise ValidationError("Operación no válida.")
        except PermissionDenied:
            if archivo_nuevo:
                default_storage.delete(archivo_nuevo)
            raise
        except Http404:
            if archivo_nuevo:
                default_storage.delete(archivo_nuevo)
            raise
        except (ValueError, ValidationError) as error:
            if archivo_nuevo:
                default_storage.delete(archivo_nuevo)
            messages.error(request, error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Verifica los datos ingresados."))
        return redirect("docente_contenido")

    contenidos = _rows(
        """SELECT co.id_contenido, co.titulo, co.descripcion, co.archivo,
                  co.id_asignacion, ma.nombre AS materia, cu.nombre AS curso
           FROM contenido co
           INNER JOIN asignacion_academica aa ON aa.id_asignacion=co.id_asignacion
           INNER JOIN materia ma ON ma.id_materia=aa.id_materia
           INNER JOIN curso cu ON cu.id_curso=aa.id_curso
           WHERE aa.id_docente=%s ORDER BY co.id_contenido DESC""",
        [docente_id],
    )
    for item in contenidos:
        item["archivo_url"] = default_storage.url(item["archivo"]) if item["archivo"] else None
    return render(request, "dashboards/docente/contenido.html", _contexto(request, docente_id, contenidos=contenidos))


@role_required("docente")
def docente_historial(request):
    docente_id = _docente_id(request)
    historial = []
    if docente_id:
        historial = _rows(
            """SELECT id_historial, accion, tabla_afectada, fecha
               FROM historial_accion WHERE id_usuario=%s
               ORDER BY fecha DESC, id_historial DESC""",
            [docente_id],
        )
    return render(request, "dashboards/docente/historial.html", _contexto(request, docente_id, historial=historial, error_vinculo=not bool(docente_id)))


@role_required("docente")
def docente_dashboard(request):
    """Panel docente con indicadores calculados desde el esquema institucional."""
    docente_id = _docente_id(request)
    if not docente_id:
        return render(request, "dashboards/docente.html", {
            "docente_vinculado": False, "error_vinculo": True,
            "clases": [], "total_clases": 0, "total_estudiantes": 0,
            "total_notas": 0, "total_observaciones": 0, "total_citaciones": 0,
        })
    clases = _asignaciones(docente_id)
    total_estudiantes = _row(
        """SELECT COUNT(DISTINCT ma.id_estudiante) AS total
           FROM matricula ma INNER JOIN asignacion_academica aa ON aa.id_asignacion=ma.id_asignacion
           JOIN usuario u ON u.id_usuario=ma.id_estudiante AND u.id_rol=5
           WHERE aa.id_docente=%s AND (ma.status IS NULL OR ma.status <> 'retirada')""", [docente_id]
    )["total"]
    total_notas = _row(
        """SELECT COUNT(*) AS total FROM nota n
           INNER JOIN matricula mt ON mt.id_matricula=n.id_matricula
           JOIN usuario u ON u.id_usuario=mt.id_estudiante AND u.id_rol=5
           INNER JOIN asignacion_academica aa ON aa.id_asignacion=mt.id_asignacion
           WHERE aa.id_docente=%s""", [docente_id]
    )["total"]
    total_observaciones = _row(
        "SELECT COUNT(*) AS total FROM observador ob INNER JOIN asignacion_academica aa ON aa.id_asignacion=ob.id_asignacion WHERE aa.id_docente=%s",
        [docente_id],
    )["total"]
    total_citaciones = _row(
        "SELECT COUNT(*) AS total FROM citacion ci INNER JOIN asignacion_academica aa ON aa.id_asignacion=ci.id_asignacion WHERE aa.id_docente=%s",
        [docente_id],
    )["total"]
    return render(request, "dashboards/docente.html", {
        "docente_vinculado": True, "clases": clases,
        "total_clases": len(clases), "total_estudiantes": total_estudiantes,
        "total_notas": total_notas, "total_observaciones": total_observaciones,
        "total_citaciones": total_citaciones,
    })


@role_required("docente")
def docente_plantilla_notas_csv(request):
    """Descarga una plantilla CSV legible en Excel en configuraciones regionales españolas."""
    docente_id = _docente_id(request)
    if not docente_id:
        raise PermissionDenied
    salida = io.StringIO(newline="")
    writer = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    writer.writerow(["nombre_estudiante", "tipo", "valor", "porcentaje", "fecha"])
    response = HttpResponse(
        "\ufeff" + salida.getvalue(),
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = 'attachment; filename="plantilla_notas_sidino.csv"'
    return response


def _normalizar_nombre_csv(nombre):
    """Compara nombres ignorando mayúsculas, tildes y espacios repetidos."""
    texto = " ".join((nombre or "").strip().split()).casefold()
    return "".join(
        caracter for caracter in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(caracter)
    )


def _importar_notas_csv(upload, asignacion_id, docente_id):
    """Importa filas válidas usando el nombre del estudiante, sin exigir IDs internos."""
    if not upload or not (upload.name or "").lower().endswith(".csv"):
        raise ValidationError("Selecciona un archivo con extensión .csv.")
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError("El archivo CSV supera el límite de 5 MB.")
    raw = upload.read()
    try:
        contenido = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValidationError("El archivo debe estar guardado en formato CSV UTF-8.")

    primera_linea = contenido.splitlines()[0] if contenido.splitlines() else ""
    delimitador = ";" if primera_linea.count(";") >= primera_linea.count(",") else ","
    reader = csv.DictReader(io.StringIO(contenido), delimiter=delimitador)
    requeridas = {"nombre_estudiante", "tipo", "valor", "porcentaje", "fecha"}
    if not reader.fieldnames or not requeridas.issubset({(h or "").strip().lower() for h in reader.fieldnames}):
        raise ValidationError(
            "La plantilla debe tener estas columnas: nombre_estudiante, tipo, valor, porcentaje y fecha."
        )
    reader.fieldnames = [(h or "").strip().lower() for h in reader.fieldnames]

    estudiantes = _rows(
        """SELECT ma.id_matricula, us.nombre
           FROM matricula ma
           INNER JOIN usuario us ON us.id_usuario = ma.id_estudiante
           WHERE ma.id_asignacion = %s AND us.id_rol = 5
                 AND (ma.status IS NULL OR ma.status <> 'retirada')
           ORDER BY us.nombre""",
        [asignacion_id],
    )
    por_nombre = {}
    for estudiante in estudiantes:
        clave = _normalizar_nombre_csv(estudiante["nombre"])
        por_nombre.setdefault(clave, []).append(estudiante)

    informe = []
    correctas = 0
    for numero, fila in enumerate(reader, start=2):
        try:
            nombre = " ".join((fila.get("nombre_estudiante") or "").strip().split())
            if not nombre:
                raise ValidationError("Escribe el nombre completo del estudiante.")
            coincidencias = por_nombre.get(_normalizar_nombre_csv(nombre), [])
            if not coincidencias:
                raise ValidationError("No se encontró ese estudiante en la clase seleccionada. Verifica el nombre.")
            if len(coincidencias) > 1:
                raise ValidationError("Hay estudiantes con el mismo nombre en esta clase. No se pudo identificar de forma segura.")
            matricula_id = coincidencias[0]["id_matricula"]
            tipo = (fila.get("tipo") or "").strip()
            if not tipo or len(tipo) > 60:
                raise ValidationError("El tipo de nota es obligatorio y admite máximo 60 caracteres.")
            valor = _decimal(fila.get("valor"), "nota", 0, 10)
            porcentaje = _decimal(fila.get("porcentaje"), "porcentaje", 0, 100)
            fecha = _fecha_valida((fila.get("fecha") or "").strip())
            with transaction.atomic():
                nota_id = _execute(
                    "INSERT INTO nota (id_matricula, valor, tipo, porcentaje, fecha) VALUES (%s, %s, %s, %s, %s)",
                    [matricula_id, valor, tipo, porcentaje, fecha],
                )
                _registrar_historial(docente_id, f"Importó nota (ID {nota_id})", "nota")
            correctas += 1
            informe.append({"fila": numero, "estado": "Importada", "detalle": f"Nota registrada para {coincidencias[0]['nombre']}."})
        except (ValueError, ValidationError) as error:
            detalle = error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Datos inválidos.")
            informe.append({"fila": numero, "estado": "Rechazada", "detalle": detalle})
    return correctas, informe

@role_required("docente")
def docente_notas(request):
    docente_id = _docente_id(request)
    if not docente_id:
        return render(request, "dashboards/docente/notas.html", _contexto(request, None, notas=[], estudiantes_por_clase={}, error_vinculo=True))

    informe_importacion = []
    if request.method == "POST":
        accion = request.POST.get("accion", "crear")
        if accion == "importar_csv":
            try:
                asignacion_id = int(request.POST.get("id_asignacion", ""))
                if not _asignacion_pertenece(asignacion_id, docente_id):
                    raise PermissionDenied
                correctas, informe_importacion = _importar_notas_csv(
                    request.FILES.get("archivo_csv"), asignacion_id, docente_id
                )
                rechazadas = len(informe_importacion) - correctas
                messages.success(request, f"Importación finalizada: {correctas} fila(s) importada(s) y {rechazadas} rechazada(s).")
            except PermissionDenied:
                raise
            except (ValueError, ValidationError) as error:
                detalle = error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Verifica el archivo.")
                messages.error(request, detalle)
                informe_importacion = [{"fila": "—", "estado": "No procesado", "detalle": detalle}]
            # Continuamos renderizando para que el docente pueda consultar el informe.
        else:
            try:
                asignacion_id = int(request.POST.get("id_asignacion", ""))
                if not _asignacion_pertenece(asignacion_id, docente_id):
                    raise PermissionDenied
                if accion in {"crear", "editar"}:
                    matricula_id = int(request.POST.get("id_matricula", ""))
                    if not _validar_matricula(matricula_id, asignacion_id):
                        raise ValidationError("El estudiante no pertenece a la clase seleccionada.")
                    valor = _decimal(request.POST.get("valor"), "nota", 0, 10)
                    porcentaje = _decimal(request.POST.get("porcentaje"), "porcentaje", 0, 100)
                    tipo = (request.POST.get("tipo") or "").strip()
                    if not tipo or len(tipo) > 60:
                        raise ValidationError("El tipo de nota es obligatorio (máximo 60 caracteres).")
                    fecha = _fecha_valida(request.POST.get("fecha"))
                    with transaction.atomic():
                        if accion == "crear":
                            nota_id = _execute("INSERT INTO nota (id_matricula, valor, tipo, porcentaje, fecha) VALUES (%s, %s, %s, %s, %s)", [matricula_id, valor, tipo, porcentaje, fecha])
                            _registrar_historial(docente_id, f"Registró nota (ID {nota_id})", "nota")
                            messages.success(request, "La nota se registró correctamente.")
                        else:
                            nota_id = int(request.POST.get("id_nota", ""))
                            owned_note = _row("""SELECT n.id_nota FROM nota n INNER JOIN matricula ma ON ma.id_matricula=n.id_matricula JOIN usuario us ON us.id_usuario=ma.id_estudiante AND us.id_rol=5 INNER JOIN asignacion_academica aa ON aa.id_asignacion=ma.id_asignacion WHERE n.id_nota=%s AND aa.id_docente=%s AND aa.id_asignacion=%s""", [nota_id, docente_id, asignacion_id])
                            if not owned_note:
                                raise Http404
                            _execute("UPDATE nota SET id_matricula=%s, valor=%s, tipo=%s, porcentaje=%s, fecha=%s WHERE id_nota=%s", [matricula_id, valor, tipo, porcentaje, fecha, nota_id])
                            _registrar_historial(docente_id, f"Editó nota (ID {nota_id})", "nota")
                            messages.success(request, "La nota se actualizó correctamente.")
                elif accion == "eliminar":
                    nota_id = int(request.POST.get("id_nota", ""))
                    with transaction.atomic():
                        with connection.cursor() as cursor:
                            cursor.execute("""DELETE n FROM nota n INNER JOIN matricula ma ON ma.id_matricula=n.id_matricula JOIN usuario us ON us.id_usuario=ma.id_estudiante AND us.id_rol=5 INNER JOIN asignacion_academica aa ON aa.id_asignacion=ma.id_asignacion WHERE n.id_nota=%s AND aa.id_docente=%s AND aa.id_asignacion=%s""", [nota_id, docente_id, asignacion_id])
                            if cursor.rowcount != 1:
                                raise Http404
                        _registrar_historial(docente_id, f"Eliminó nota (ID {nota_id})", "nota")
                    messages.success(request, "La nota se eliminó correctamente.")
                else:
                    raise ValidationError("Operación no válida.")
            except (PermissionDenied, Http404):
                raise
            except (ValueError, ValidationError) as error:
                messages.error(request, error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Verifica los datos ingresados."))
            if accion != "importar_csv":
                return redirect("docente_notas")

    notas = _rows(
        """SELECT n.id_nota, n.id_matricula, n.valor, n.tipo, n.porcentaje, n.fecha,
                  us.nombre AS estudiante, cu.nombre AS curso, ma.nombre AS materia,
                  pe.nombre AS periodo, aa.id_asignacion
           FROM nota n INNER JOIN matricula mt ON mt.id_matricula=n.id_matricula
           INNER JOIN usuario us ON us.id_usuario=mt.id_estudiante AND us.id_rol=5
           INNER JOIN asignacion_academica aa ON aa.id_asignacion=mt.id_asignacion
           INNER JOIN materia ma ON ma.id_materia=aa.id_materia
           INNER JOIN curso cu ON cu.id_curso=aa.id_curso
           INNER JOIN periodo_academico pe ON pe.id_periodo=aa.id_periodo
           WHERE aa.id_docente=%s ORDER BY n.fecha DESC, us.nombre""", [docente_id]
    )
    clases = _asignaciones(docente_id)
    notas_por_clase = {}
    for nota in notas:
        notas_por_clase.setdefault(nota["id_asignacion"], []).append(nota)

    for clase in clases:
        clase["estudiantes"] = _estudiantes(clase["id_asignacion"])
        clase["notas"] = notas_por_clase.get(clase["id_asignacion"], [])
        clase["total_notas"] = len(clase["notas"])

    return render(request, "dashboards/docente/notas.html", {
        "docente_vinculado": True, "clases": clases, "notas": notas,
        "total_notas": len(notas),
        "informe_importacion": informe_importacion,
    })


@role_required("docente")
def docente_citaciones(request):
    docente_id = _docente_id(request)
    if not docente_id:
        return render(request, "dashboards/docente/citaciones.html", _contexto(request, None, citaciones=[], error_vinculo=True))
    if request.method == "POST":
        accion = request.POST.get("accion", "crear")
        try:
            asignacion_id = int(request.POST.get("id_asignacion", ""))
            if not _asignacion_pertenece(asignacion_id, docente_id):
                raise PermissionDenied
            if accion in {"crear", "editar"}:
                estudiante_id = int(request.POST.get("id_estudiante", ""))
                if not _estudiante_matriculado(estudiante_id, asignacion_id):
                    raise ValidationError("El estudiante no está matriculado en esta clase.")
                motivo = (request.POST.get("motivo") or "").strip()
                if not motivo:
                    raise ValidationError("El motivo de la citación es obligatorio.")
                fecha = _fecha_valida(request.POST.get("fecha"))
                with transaction.atomic():
                    if accion == "crear":
                        citacion_id = _execute("INSERT INTO citacion (id_estudiante, id_asignacion, motivo, fecha) VALUES (%s, %s, %s, %s)", [estudiante_id, asignacion_id, motivo, fecha])
                        _registrar_historial(docente_id, f"Registró citación (ID {citacion_id})", "citacion")
                        messages.success(request, "La citación se registró correctamente.")
                    else:
                        citacion_id = int(request.POST.get("id_citacion", ""))
                        actual = _row("""SELECT ci.id_citacion FROM citacion ci INNER JOIN asignacion_academica aa ON aa.id_asignacion=ci.id_asignacion WHERE ci.id_citacion=%s AND aa.id_docente=%s AND aa.id_asignacion=%s""", [citacion_id, docente_id, asignacion_id])
                        if not actual:
                            raise Http404
                        _execute("UPDATE citacion SET id_estudiante=%s, motivo=%s, fecha=%s WHERE id_citacion=%s AND id_asignacion=%s", [estudiante_id, motivo, fecha, citacion_id, asignacion_id])
                        _registrar_historial(docente_id, f"Editó citación (ID {citacion_id})", "citacion")
                        messages.success(request, "La citación se actualizó correctamente.")
            elif accion == "eliminar":
                citacion_id = int(request.POST.get("id_citacion", ""))
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("""DELETE ci FROM citacion ci INNER JOIN asignacion_academica aa ON aa.id_asignacion=ci.id_asignacion WHERE ci.id_citacion=%s AND aa.id_docente=%s AND aa.id_asignacion=%s""", [citacion_id, docente_id, asignacion_id])
                        if cursor.rowcount != 1:
                            raise Http404
                    _registrar_historial(docente_id, f"Eliminó citación (ID {citacion_id})", "citacion")
                messages.success(request, "La citación se eliminó correctamente.")
            else:
                raise ValidationError("Operación no válida.")
        except (PermissionDenied, Http404):
            raise
        except (ValueError, ValidationError) as error:
            detalle = error.messages[0] if isinstance(error, ValidationError) and error.messages else (str(error) or "Verifica los datos ingresados.")
            messages.error(request, detalle)
        return redirect("docente_citaciones")
    citaciones = _rows(
        """SELECT ci.id_citacion, ci.id_estudiante, ci.id_asignacion, ci.motivo, ci.fecha,
                  us.nombre AS estudiante, cu.nombre AS curso, ma.nombre AS materia
           FROM citacion ci INNER JOIN usuario us ON us.id_usuario=ci.id_estudiante AND us.id_rol=5
           INNER JOIN asignacion_academica aa ON aa.id_asignacion=ci.id_asignacion
           INNER JOIN materia ma ON ma.id_materia=aa.id_materia
           INNER JOIN curso cu ON cu.id_curso=aa.id_curso
           WHERE aa.id_docente=%s ORDER BY ci.fecha DESC, ci.id_citacion DESC""", [docente_id]
    )
    clases = _asignaciones(docente_id)
    for clase in clases:
        clase["estudiantes"] = _estudiantes(clase["id_asignacion"])
    return render(request, "dashboards/docente/citaciones.html", {
        "docente_vinculado": True, "clases": clases, "citaciones": citaciones,
    })
