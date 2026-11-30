# SIDINO

## Descripción del proyecto

SIDINO busca centralizar los procesos académicos, administrativos y comunicativos de una institución educativa mediante una plataforma modular desarrollada con **Python y Django**. El sistema contempla una gestión organizada de usuarios, roles y permisos, administración de información académica, calificaciones, reportes, auditoría y herramientas de comunicación.

La plataforma está planteada para adaptarse a las necesidades de cada institución, permitiendo controlar qué módulos y funcionalidades están disponibles según su configuración y los permisos de cada usuario.

## Product Goal

Desarrollar SIDINO, una plataforma modular de gestión escolar construida para entornos con conectividad limitada o sin acceso a Internet.

## Sprint Goals
Sprint 1 – Preparación de la plataforma institucional
Establecer las bases de SIDINO para ofrecer una plataforma centralizada que permita organizar la información institucional y facilitar la gestión de los procesos académicos y administrativos.

Sprint 2 – Acceso y administración institucional
Ofrecer un acceso organizado y seguro a SIDINO, permitiendo administrar los usuarios institucionales y garantizar que cada integrante de la comunidad educativa disponga de las funcionalidades correspondientes a sus responsabilidades.

Sprint 3 – Gestión académica integral
Facilitar la administración de estudiantes, cursos, grupos, asignaturas, docentes y calificaciones, permitiendo centralizar la información académica y mejorar el seguimiento del rendimiento estudiantil.

Sprint 4 – Seguimiento, control y consulta de información
Fortalecer la gestión institucional mediante la consulta del calendario académico, la generación de reportes, el seguimiento de las actividades realizadas y la consolidación de las funcionalidades principales del sistema.


## Instalación y ejecución local (Windows)

Abre **Símbolo del sistema (CMD)** para ejecutar los comandos de esta guía. Los pasos del 1 al 10 preparan la instalación inicial. Cuando quieras volver a abrir SIDINO, usa el paso 11.

### 1. Instalar los requisitos previos

- **Python 3.15 de 64 bits** es la versión recomendada para seguir esta guía. El entorno del proyecto usa Python 3.15.0 y Django 6.1.3 admite las series 3.12, 3.13, 3.14 y 3.15. Habilita el acceso a `python` desde CMD durante la instalación. [Descargar Python para Windows](https://www.python.org/downloads/windows/) · [Compatibilidad de Django](https://docs.djangoproject.com/en/6.1/releases/6.1/)
- **Git para Windows 2.x**. SIDINO usa Git para clonar el repositorio y no fija una versión mínima específica. [Descargar Git para Windows](https://git-scm.com/install/windows)
- **MariaDB Server 10.11 o posterior**. Elige el instalador MSI para Windows con el servidor y el cliente de línea de comandos. Al instalar una instancia nueva, selecciona la instalación como servicio, habilita las conexiones TCP/IP y guarda la contraseña de `root`. El puerto habitual es `3306`. [Descargar MariaDB Server](https://mariadb.org/download/) · [Instalación de MariaDB en Windows](https://mariadb.com/docs/server/server-management/install-and-upgrade-mariadb/installing-mariadb/binary-packages/installing-mariadb-msi-packages-on-windows) · [Versiones compatibles con Django](https://docs.djangoproject.com/en/6.1/ref/databases/#mariadb-notes)

Abre una nueva ventana de CMD y comprueba que reconoce Python y Git.

```cmd
python --version
git --version
```

### 2. Clonar el repositorio

Desde la carpeta donde quieras guardar el proyecto, descarga la rama `main` y entra en la carpeta que contiene `manage.py`. Si ya tienes una copia actualizada, abre esa carpeta en CMD.

```cmd
git clone --branch main https://github.com/nosvemos71-oss/SIDINO.git
cd SIDINO
```

### 3. Crear y activar el entorno virtual

El entorno virtual guarda las dependencias de SIDINO en una carpeta propia. Al activarlo, CMD muestra `(.venv)` al inicio de la línea.

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

### 4. Instalar las dependencias

Instala las versiones indicadas en `requirements.txt`, incluido PyMySQL, que conecta Django con MariaDB.

```cmd
python -m pip install -r requirements.txt
```

### 5. Configurar el archivo .env

En una instalación nueva, copia el ejemplo junto a `manage.py`. Si ya existe `.env`, abre ese archivo y revisa sus valores.

```cmd
copy /-Y .env.example .env
```

Genera una clave para Django y abre el archivo en el Bloc de notas.

```cmd
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
notepad .env
```

Usa esta configuración como ejemplo. Sustituye la clave y la contraseña por tus propios valores.

```dotenv
SECRET_KEY=PEGA_AQUI_LA_CLAVE_GENERADA
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=sidino
DB_USER=sidino_user
DB_PASSWORD=CAMBIA_ESTA_CONTRASENA_LOCAL
DB_HOST=127.0.0.1
DB_PORT=3306
```

| Variable | Para qué sirve |
| --- | --- |
| `SECRET_KEY` | Clave de Django para firmar datos de seguridad. |
| `DEBUG` | Habilita el modo de depuración. La configuración local de `manage.py` lo activa. |
| `ALLOWED_HOSTS` | Nombres y direcciones permitidos, separados por comas. |
| `DB_NAME` | Nombre de la base de datos. El ejemplo usa `sidino`. |
| `DB_USER` y `DB_PASSWORD` | Usuario de MariaDB para SIDINO y su contraseña. |
| `DB_HOST` y `DB_PORT` | Dirección y puerto donde escucha MariaDB. |

Guarda el archivo con el nombre exacto `.env` y evita subirlo a Git.

### 6. Preparar la base de datos

#### Iniciar MariaDB

Abrir xampp, si no se cuenta con la version actualizada de mariadb actualizar a la version

### 7. Ejecutar las migraciones

Desde la carpeta del proyecto, con el entorno virtual activo, revisa el plan, aplica las migraciones y comprueba su estado.

```cmd
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations core permissions
```

Las migraciones aplicadas aparecen con `[X]`. Comprueba que `core` incluya hasta `0009_academic_orm`. En una actualización, deja que las migraciones trabajen sobre el esquema existente y revisa el primer error si el proceso se detiene.

### 8. Configurar los roles y permisos

Después de migrar, ejecuta el comando del proyecto que crea o recupera los grupos y añade sus permisos institucionales. Puedes volver a ejecutarlo cuando sea necesario.

```cmd
python manage.py create_roles
```

El comando configura los seis grupos de Django **Rector**, **Administrativo**, **Coordinador**, **Docente**, **Estudiante** y **Acudiente**.

### 9. Crear un usuario inicial

Para administrar Django, crea un superusuario si aún no tienes uno. Indica un nombre de usuario y una contraseña propia cuando el comando los solicite. Si vas a usar esa misma cuenta en el panel institucional, indica también un correo válido y único de hasta 120 caracteres.

```cmd
python manage.py createsuperuser
```

Después de iniciar el servidor en el paso 10, entra en [el administrador de Django](http://127.0.0.1:8000/admin/) con esa cuenta. El superusuario puede administrar Django desde esa página. Para usar el panel institucional, asigna el grupo **Rector** a una cuenta activa desde **Usuarios** en el administrador. Puedes editar tu propia cuenta o crear una cuenta institucional separada. Cada cuenta debe tener exactamente un grupo institucional para acceder a su panel.

**Vincular las identidades académicas**

- **Cuenta nueva.** Guarda un correo válido de hasta 120 caracteres que no esté en la tabla académica `usuario` y asigna un único grupo institucional. SIDINO crea y vincula la identidad académica al guardar la cuenta o añadir el grupo, cuando ya tiene ambos datos.
- **Cuenta e identidad existentes.** Antes de aplicar `0008_academic_identity` por primera vez, verifica que el correo identifique a una sola cuenta de Django y a un solo registro académico, y que el único grupo institucional de la cuenta corresponda al rol académico. La migración vincula automáticamente las coincidencias que cumplan estas condiciones y estén libres de otro vínculo.
- **Identidad existente aún sin vínculo.** Si la migración ya se aplicó o la identidad no tenía cuenta de Django, pide a quien administra la base que verifique la identidad, el rol y que ambos registros estén libres de otro vínculo. El enlace se guarda en `usuario.django_user_id`, con el identificador de la cuenta de Django. El proyecto carece de una pantalla o comando de gestión para completar ese vínculo manualmente.

Las cuentas inician sesión con su nombre de usuario y contraseña de Django.

### 10. Ejecutar SIDINO

Inicia el servidor de desarrollo.

```cmd
python manage.py runserver
```

Abre [el inicio de sesión de SIDINO](http://127.0.0.1:8000/login/) en el navegador. Para detener el servidor, pulsa **Ctrl+C** en CMD.

### 11. Volver a ejecutar SIDINO

Con el servicio de MariaDB en marcha, abre CMD en la carpeta que contiene `manage.py`, activa el entorno y arranca el servidor.

```cmd
.venv\Scripts\activate.bat
python manage.py runserver
```

### 12. Solucionar errores frecuentes

| Problema | Qué revisar |
| --- | --- |
| CMD no reconoce `python`. | Habilita Python en el `PATH` desde su instalación, abre un CMD nuevo y ejecuta `python --version`. |
| El entorno virtual no está activo. | Desde la carpeta de SIDINO, ejecuta `.venv\Scripts\activate.bat` y comprueba que aparece `(.venv)`. Si la carpeta no existe, vuelve al paso 3. |
| Falta Django u otro módulo. | Con el entorno activo, ejecuta `python -m pip install -r requirements.txt`. |
| MariaDB rechaza la conexión. | Verifica que el servicio esté iniciado. Si aparece `Access denied`, comprueba las credenciales y que la cuenta tenga permisos sobre la base configurada. |
| El puerto de MariaDB es incorrecto. | Revisa el puerto de la instancia y usa ese valor en `DB_PORT` y en la opción `-P` del cliente. |
| Django no encuentra una variable de entorno. | Comprueba que `.env` esté junto a `manage.py`, que no tenga la extensión `.txt` y que contenga todas las variables del paso 5. Reinicia Django después de editarlo. |
| Hay migraciones pendientes. | Revisa `python manage.py showmigrations` y sigue el paso 7 para la base que corresponda. |
| La cuenta no inicia sesión o no abre su panel. | Comprueba el nombre de usuario y la contraseña de Django, que la cuenta esté activa y que tenga un único grupo institucional para el panel. Para entrar en `/admin/`, usa el superusuario inicial. |
| Un usuario académico no puede acceder a sus datos. | Revisa que el vínculo y el rol coincidan, según el paso 9. Las matrículas, asignaciones y relaciones entre acudientes y estudiantes se gestionan por separado. |
| El puerto de Django está ocupado. | Ejecuta `python manage.py runserver 8001` y abre [SIDINO en el puerto 8001](http://127.0.0.1:8001/login/). |
