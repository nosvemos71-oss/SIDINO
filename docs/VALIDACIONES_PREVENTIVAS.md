# SIDINO · Validación de citaciones y revisión preventiva

**Responsable del plan** Rafael Daniel Acero Narváez
**Fecha de ejecución** 14 de diciembre de 2026
**Referencia inicial** `main`, `1058d33`, árbol limpio.

El objetivo fue impedir citaciones retroactivas y comprobar las validaciones de las operaciones ya disponibles en los seis paneles. Se revisaron README, configuración, rutas, formularios, modelos, migraciones, vistas, consultas SQL, plantillas, pruebas y permisos. El repositorio no incluía AGENTS.md ni directorio de documentación. Se creó `docs/` para esta evidencia.

## Citaciones

La migración `0007_original_academic_schema` define `citacion.fecha` como DATE obligatorio, sin hora. La vista docente ejecuta INSERT y UPDATE con SQL directo. El analizador anterior comprobaba que la fecha existiera en el calendario y aceptaba fechas vencidas. Ningún guardado de modelo ejecuta `full_clean()` en ese flujo. Acudiente, Coordinador y los informes solo leen citaciones.

La vista verifica el rol, la asignación y la matrícula. Antes de escribir compara la fecha con `timezone.localdate()` en America/Bogota. Se admite hoy. Al editar se consulta la fila del docente y de la asignación con `FOR UPDATE` dentro de la transacción. Una fecha vencida se conserva únicamente para la misma citación y el mismo estudiante. Esto permite corregir el motivo sin reprogramar. La consulta y la eliminación autorizada se mantienen.

Los controles de fecha tienen mínimo local en altas y ediciones vigentes. El control de una citación histórica debe admitir su valor original, por lo que en ese caso la restricción discontinua se comprueba en el servidor. Un error de datos vuelve a mostrar el formulario con las selecciones autorizadas, la fecha y el motivo, y abre la edición correspondiente. Un navegador puede mostrar vacío un valor que no sea una fecha HTML válida. El POST directo también se valida.

## Hallazgos corregidos

Se cuentan 12 causas funcionales, agrupando las rutas que compartían el mismo problema.

| N.º | Problema observado en el código | Corrección y comprobación |
|---|---|---|
| 1 | Alta y reprogramación admitían el pasado | Comparación local antes de escribir. Se verifica la fila antes y después del POST. |
| 2 | La redirección al fallar perdía los datos de la citación | Renderizado con los datos enviados y edición abierta. Comprobaciones del HTML y de Edge. |
| 3 | Fechas imposibles o en formatos ajenos al control podían producir errores técnicos o aceptarse | Validación de calendario, formato AAAA-MM-DD y año representable por MariaDB. Se probaron vacío, texto, formato compacto y 30 de febrero. |
| 4 | Los límites de texto docente se podían omitir por POST | Máximos de 2000 para motivo y 5000 para descripción, además del rechazo de espacios. |
| 5 | El ingreso manual podía redondear notas o porcentajes al guardar | Precisión compartida con CSV para DECIMAL(5,2). Se rechaza 8.001 y se admite 10.00. |
| 6 | Un CSV con solo encabezado se anunciaba como procesado | Se informa que faltan filas. Se conserva la importación parcial por fila válida. |
| 7 | El docente podía recibir excepciones de conversión o errores de base de datos sin controlar | Mensajes seguros para identificadores y errores de datos e integridad. Prueba de reversión al fallar el historial. |
| 8 | El identificador de edición de usuarios de Rector llegaba sin validar al ORM | Validación común de claves simples y compuestas. Texto y claves desmesuradas devuelven 404. |
| 9 | Los formularios de cuentas admitían correos superiores a los 120 caracteres de la identidad académica | Ambos validan el correo normalizado antes de guardar. |
| 10 | Rector omitía los validadores de nombre de usuario de Django | Reutilización de los validadores del modelo. Pruebas con usuario normal y con espacio interno. |
| 11 | Una operación podía quedar parcial si fallaba el historial de Rector o la asignación de grupo | Transacciones, límites de texto del historial y manejo de conflictos. Se simularon fallos en alta, baja, cambio de estado y creación de cuenta. |
| 12 | Dos rutas auxiliares de cursos y materias redirigían sin informar errores | Mensaje de formulario y control de integridad. Se comprobó el rechazo de entradas incompletas y el alta válida de materia. |

## Alcance por módulo

| Módulo | Controles existentes revisados | Resultado |
|---|---|---|
| Rector | Permiso de usuarios, protección de cuenta propia, CRUD académico, relaciones por rol, duplicados, selección, capacidad, horas positivas, periodos, cruces de horarios, matrícula, informes y filtros | Correcciones 8 a 12. Se probaron también el orden de fechas y horas, el CRUD y los informes existentes. |
| Docente | Propiedad de clases y registros, matrícula no retirada, notas 0–10, porcentajes 0–100, observaciones, citaciones, historial y CSV | Correcciones 1 a 7. Otro docente no pudo leer, editar ni eliminar la citación. |
| Acudiente | Selección limitada a vínculos, consultas y descarga de boletín por acudiente, estudiante y periodo | Sin fallo reproducido. Se verificaron consulta autorizada, ausencia de datos ajenos y 404 al descargar un boletín ajeno. |
| Administrativo | Estudiantes matriculados, boletines, historial por rol y administración de cuentas con permiso explícito | Correcciones 9 y 11 en cuentas compartidas. Se mantienen los permisos existentes. |
| Coordinador | Docentes, observaciones, citaciones, historial y reportes con tipos y filtros autorizados | Sin fallo reproducido. Lectura compartida y denegación de escritura docente comprobadas. |
| Estudiante | Notas, horario, boletines, observaciones e historial según identidad académica vinculada | Sin fallo reproducido. Un identificador de otro estudiante no permite consultar su observación. |

Los nombres y apellidos obligatorios se recortan en formularios. Se conservaron los documentos alfanuméricos de hasta 30 caracteres, su unicidad y el teléfono opcional de hasta 20. No se encontró un patrón institucional adicional. La revisión de CSV incluyó extensión, 5 MB, UTF-8, encabezados, delimitador, columnas, nombre ambiguo o ausente, duplicados en el archivo, matrícula, fechas y rangos. Se probaron archivos vacíos, encabezados incorrectos o solos, filas válidas, repetidas, con exceso de decimales, estudiante desconocido, nota fuera de rango y comillas sin cierre. Los controles restantes se revisaron en código.

## Evidencia reproducible

Se creó un entorno virtual con Python 3.15 y las versiones de requirements.txt, incluido Django 6.1.3. Se inicializó una instancia temporal de MariaDB 11.4.13 en loopback con directorio propio. Los comandos siguientes son equivalentes a los ejecutados con el intérprete de ese entorno y variables de proceso para la instancia aislada. Django creó bases de prueba separadas. La línea base se repitió sobre un archivo de HEAD tras una interrupción. Nunca se usó la base institucional.

```powershell
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python manage.py check
.\.venv\Scripts\python manage.py test apps.core.test_shared_academic_data --noinput
.\.venv\Scripts\python manage.py test --noinput -v 2
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
# Solo sobre la base temporal vacía
.\.venv\Scripts\python manage.py migrate --noinput
.\.venv\Scripts\python manage.py migrate --check
git diff --check
git diff --cached --check
```

| Verificación | Esperado | Obtenido |
|---|---|---|
| Línea base | Sin fallos | 68 de 68 |
| Pruebas específicas | Sin fallos | 17 de 17, incluidas 15 nuevas |
| Suite final | Sin regresiones | 83 de 83 en 346,151 segundos, sin fallos |
| Django y dependencias | Sin incidencias | Sin problemas ni dependencias rotas |
| Migraciones | Sin cambios de esquema | Ninguna generada ni pendiente en la base temporal migrada |
| Formulario en Edge sin interfaz gráfica | Restringir fecha pasada, conservar selección y motivo, admitir fecha histórica original | Verificado sobre el bloque HTML renderizado con datos sintéticos y su JavaScript |

Como comprobación complementaria se ejecutó un caso temporal con `DiscoverRunner` sobre otra base de prueba. Pasaron el rechazo de CSV con UTF-8 inválido, extensión incorrecta, más de 5 MB y clase no autorizada, la matrícula duplicada o con estado inválido, los cruces de docente, curso y salón, y la edición sin cruce consigo misma. También pasaron los casos de espacios en nombres y documento, longitudes de documento y teléfono, correo inválido, motivo de exactamente 2000 caracteres y reversión de una edición al fallar el historial. Este caso temporal queda fuera del total de la suite.

El caso de Bogotá simula las 02:00 UTC del 2 de mayo de 2030 y acepta el 1 de mayo local. La sesión se autentica con el reloj simulado para evitar que caduque durante la prueba. La prueba compartida usa la fecha local para la citación en lugar de una constante vencida. Conserva sus aserciones de acceso entre roles. Las pruebas específicas forman parte de la suite completa.

No quedan incidencias abiertas de los 12 hallazgos reproducidos.

## Archivos y límites

- `apps/core/docente_views.py` y `templates/dashboards/docente/citaciones.html` contienen los cambios docentes.
- `apps/core/forms.py`, `apps/core/views.py`, `apps/users/forms.py` y `apps/users/views.py` contienen las validaciones institucionales.
- `apps/core/test_shared_academic_data.py` contiene las pruebas y `docs/VALIDACIONES_PREVENTIVAS.md` registra la evidencia.

No son evaluables las operaciones de escritura sin ruta implementada en los paneles de consulta de Administrativo, Coordinador y Estudiante, ni la hora de citación. No se añadieron esas funciones. No se encontró configuración de lint o formato. Las pruebas de transacciones simulan fallos de integridad, sin ensayos de carga concurrente. El estado de migraciones de instalaciones externas queda fuera de la verificación aislada.
