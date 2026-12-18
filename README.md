# TicketLab

Ticketera web simple para ordenar las solicitudes de soporte informático de la sala de informática de una escuela.
Proyecto de especialidad (PEP801), Ingeniería de Ejecución en Informática, mención Desarrollo de Sistemas, AIEP.

**Autor:** Raimundo Lisboa Pradensa

Los docentes registran una falla en pocos pasos; el encargado de la sala la atiende y la cierra dejando registro;
la Jefa de UTP y la Dirección consultan el historial y un reporte. Funciona en celular y computador, no necesita
internet externa (Bootstrap viene incluido) y usa solo software libre.

## Qué incluye

| Función | Quién | Dónde |
|---|---|---|
| Crear un aviso (categoría, sala o equipo, descripción, urgencia; el docente va automático) | Docente, encargado | `/tickets/nuevo` |
| Ver y seguir mis solicitudes; confirmar el cierre o reabrir | Docente | `/mis-solicitudes` |
| Panel ordenado por urgencia y antigüedad, con filtros por estado y sala | Encargado | `/panel` |
| Estados Nuevo → En atención → Resuelto → Cerrado, con historial de cambios | Todos | `/tickets/<n.º>` |
| Reporte por estado, categoría, sala y fallas recurrentes; descarga en CSV | Encargado, consulta (UTP) | `/reporte` |
| Usuarios con contraseña temporal y catálogos (categorías y salas) | Encargado | `/admin/usuarios`, `/admin/catalogos` |

**Roles:** `docente`, `encargado` y `consulta` (Jefa de UTP y Dirección, solo lectura).

**Flujo de estados:** el encargado toma la solicitud (En atención) y la marca Resuelta con una nota obligatoria
sobre lo realizado; el docente confirma el cierre o la reabre (con nota). Cada cambio queda con fecha, hora y
responsable, y no se puede borrar desde la aplicación.

## Requisitos

- Python 3.10 o superior (en Windows, marque «Add Python to PATH» al instalarlo).
- Visual Studio 2022 con la carga de trabajo «Desarrollo de Python», o Visual Studio Code con la extensión de Python.

## Instalación (Windows, paso a paso)

1. Descomprima la carpeta `ticketlab` donde quiera (por ejemplo `C:\ticketlab`).
2. **Visual Studio:** Archivo > Abrir > Carpeta… y elija `ticketlab`. Abra la terminal (Ver > Terminal).
3. Cree el entorno virtual e instale las dependencias:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

4. Cree la base de datos y el usuario del encargado (anote la contraseña temporal que aparece en pantalla):

```
python -m flask --app run init-db
```

5. (Opcional, para probar o grabar una demostración) cargue datos de ejemplo. Usuarios: `docente1`, `docente2`,
   `docente3` y `utp`, todos con la clave `demo1234`:

```
python -m flask --app run demo-data
```

6. Ejecute la aplicación:

```
python run.py
```

Abra http://127.0.0.1:5000 e ingrese con `encargado` y la contraseña temporal; la aplicación le pedirá cambiarla.

En Linux o macOS use `source .venv/bin/activate` en vez de `.venv\Scripts\activate`.

## Uso en la red de la escuela

`python run.py` es solo para desarrollo. Para el piloto, en el computador que alojará el sistema:

1. Defina una clave secreta propia (frase larga y privada) antes de iniciar:
   `set TICKETLAB_SECRET_KEY=una-frase-larga-y-privada` (Windows).
2. Ejecute `python serve.py`. El sistema queda en el puerto 8080.
3. Averigüe la IP del computador (`ipconfig`) y, desde cualquier celular o computador de la misma red, abra
   `http://IP-DEL-COMPUTADOR:8080`. Si no abre, permita el puerto 8080 en el firewall de Windows.
4. Cree los usuarios de los docentes en **Usuarios** (el sistema genera una contraseña temporal para cada uno).
   Los docentes pueden guardar la página en la pantalla de inicio del celular o usar un código QR con esa dirección.

No exponga el sistema a internet sin una revisión de seguridad adicional.

## Respaldo

Cada semana ejecute `python respaldar.py`. Crea una copia consistente de la base de datos en la carpeta `respaldos`.
Para recuperar, detenga el sistema y copie el archivo elegido sobre `instance/ticketlab.db`.

## Pruebas automáticas

```
python -m pytest -v
```

Las pruebas (22) cubren acceso y roles, creación y validación de avisos, flujo de estados, historial, panel,
métricas, exportación y administración. Úselas antes de cada entrega y registre el resultado como evidencia del
plan de pruebas.

## Estructura (arquitectura en capas)

```
ticketlab/
├── app/
│   ├── models.py      Capa de datos: usuarios, categorías, salas, tickets e historial de estados
│   ├── services.py    Lógica de control: reglas de estados, permisos de acciones y métricas
│   ├── auth.py        Vistas: inicio de sesión y cambio de contraseña
│   ├── tickets.py     Vistas: crear, seguir y atender solicitudes y panel
│   ├── reports.py     Vistas: reporte y exportación CSV
│   ├── admin.py       Vistas: usuarios y catálogos
│   ├── security.py    Control de acceso por rol
│   ├── cli.py         Comandos init-db y demo-data
│   ├── templates/     Plantillas HTML (Bootstrap local)
│   └── static/        Estilos y Bootstrap
├── tests/             Pruebas automáticas
├── config.py          Configuración (variables de entorno)
├── run.py             Ejecución para desarrollo
├── serve.py           Ejecución para la escuela (waitress)
└── respaldar.py       Copia de seguridad
```

Modelo de datos: `usuarios`, `tickets` (con `docente_id`, `categoria_id` y `sala_id`), `categorias`, `salas` e
`historial_estados`. Coincide con el modelo del anexo del Entregable II.

## Indicadores del proyecto que la aplicación ayuda a medir

| KPI (Entregable II) | Cómo se obtiene |
|---|---|
| K4 Tiempo de creación de ticket | El sistema guarda `segundos_creacion` (desde que se abre el formulario hasta que se envía); aparece en el reporte y en el CSV. |
| K6 Tasa de registro | Compare los tickets del CSV con el registro de observación del encargado. |
| K7 Reducción del tiempo de atención | `horas_hasta_solucion` en el reporte y en el CSV, frente a la línea base. Son horas corridas; con el CSV puede calcular horas hábiles. |
| K8 Trazabilidad | «Tickets con historial completo» en el reporte. |
| K9 Adopción docente | Docentes distintos que aparecen en el CSV, sobre los docentes del piloto. |
| K5 SUS | La encuesta SUS se aplica aparte (formulario en línea); la aplicación no la incluye. |

## Seguridad y privacidad

- Datos mínimos: solo usuario y nombre del docente. No se guardan datos de estudiantes.
- Contraseñas cifradas (hash de Werkzeug), contraseñas temporales que deben cambiarse y mínimo de 8 caracteres.
- Protección CSRF en todos los formularios, cookies de sesión `HttpOnly` y `SameSite`, y cabeceras de seguridad básicas.
- Acceso por rol: un docente solo ve sus solicitudes; la consulta no puede modificar nada.
- Si cambia la normativa de datos personales (Ley 21.719), revise este punto: la aplicación recoge lo mínimo.

## Fuera del alcance de esta versión (mejoras futuras)

Avisos por WhatsApp o correo, inventario completo de equipos, reserva de la sala, aplicación móvil nativa,
bloqueo de cuentas por intentos fallidos y recuperación de contraseña por correo (hoy la restablece el encargado).

## Problemas frecuentes

- **«No se reconoce flask»:** use `python -m flask ...` con el entorno virtual activado.
- **No abre desde otro computador:** verifique la IP, que ambos equipos estén en la misma red y el firewall (puerto 8080).
- **Olvidé la contraseña del encargado:** con el sistema detenido, borre `instance/ticketlab.db` solo si no hay datos
  que conservar y ejecute `init-db` de nuevo; si hay datos, restaure un respaldo.
- **Las fechas se ven en otra hora:** defina `TICKETLAB_TIMEZONE` (por defecto `America/Santiago`).

## Licencias de terceros

Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, SQLAlchemy y waitress usan licencias abiertas (BSD, MIT o ZPL).
Bootstrap 5.3.3 (MIT) viene incluido en `app/static`. Defina la licencia del código de TicketLab según el acuerdo
con la Dirección (ver punto 4 de la Parte I).
