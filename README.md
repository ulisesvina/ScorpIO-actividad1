# ScorpIO actividad 1
## Requisitos

- Python 3.9
- Git.

## Instalación

Clona el repositorio y entra en la carpeta del proyecto:

```bash
git clone https://github.com/ulisesvina/ScorpIO-actividad1
cd ScorpIO-actividad1
```

Crea y activa el entorno virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

En macOS o Linux con:

```sh
source .venv/bin/activate
```

En Windows, activa el entorno con:

```powershell
.venv\Scripts\Activate.ps1
```

Instala las dependencias:

```bash
pip install -r requirements.txt
```

## Ejecutar el servidor

Desde la carpeta raíz del proyecto y con el entorno virtual activo:

```bash
python manage.py migrate
python manage.py runserver
```

> **Si ya habías ejecutado `migrate` antes de esta versión**, borra tu `db.sqlite3` local y vuelve a correr `python manage.py migrate`. El proyecto ahora usa un modelo de usuario propio (`cuentas.Usuario`) y Django no permite cambiarlo sobre una base ya migrada.

Abre <http://127.0.0.1:8000/> en el navegador. Para detener el servidor, presiona `Ctrl+C`.

## Integrantes Equipo ScorpIO

- Belén — Responsable y Colaboración: http://127.0.0.1:8000/belen/
- Emiliano — Responsable: http://127.0.0.1:8000/tunombre/
- Eduardo — Responsable de calidad: http://127.0.0.1:8000/eduardo/
- Ulises — Técnico

## Registro de usuarios (caso de uso 1)

Rutas (app `cuentas`):

| Ruta | Descripción |
|---|---|
| `/cuentas/registro/` | Formulario de registro (Cliente o Empresa) |
| `/cuentas/confirma-tu-correo/` | Aviso de correo enviado y botón «Reenviar correo» |
| `/cuentas/verificar/<token>/` | Enlace que activa la cuenta |
| `/cuentas/reenviar-correo/` | Reenvío del enlace |
| `/cuentas/iniciar-sesion/` | Inicio de sesión (ver más abajo) |
| `/cuentas/inicio/` | Pantalla de inicio (requiere sesión) |

### Probarlo en local

1. `python manage.py runserver`
2. Abre <http://127.0.0.1:8000/cuentas/registro/> y crea una cuenta de Cliente o de Empresa (para Empresa se pide el RFC).
3. En desarrollo los correos **no se envían a Internet**: se imprimen en la terminal donde corre `runserver`. Copia el enlace `http://127.0.0.1:8000/cuentas/verificar/...` y ábrelo en el navegador.
4. Para ver las cuentas: `python manage.py createsuperuser` (pide correo, nombre y contraseña) y entra a <http://127.0.0.1:8000/admin/>.

### Pruebas automatizadas

```bash
python manage.py test cuentas
```

### Configuración por variables de entorno (todas opcionales)

| Variable | Valor por defecto | Uso |
|---|---|---|
| `EMAIL_BACKEND` | `django.core.mail.backends.console.EmailBackend` | Con `...filebased.EmailBackend` guarda los correos en `correos_desarrollo/` |
| `VERIFICACION_CORREO_HORAS` | `24` | Vigencia del enlace de verificación |
| `DEFAULT_FROM_EMAIL` | `Reserva-Hub <no-reply@reserva-hub.local>` | Remitente |

### Usar un SMTP real más adelante

Definir estas variables antes de iniciar el servidor (ejemplo con Gmail y una contraseña de aplicación):

```bash
export EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
export EMAIL_HOST=smtp.gmail.com
export EMAIL_PORT=587
export EMAIL_USE_TLS=true
export EMAIL_HOST_USER=tu_cuenta@gmail.com
export EMAIL_HOST_PASSWORD=tu_contraseña_de_aplicación
export DEFAULT_FROM_EMAIL="Reserva-Hub <tu_cuenta@gmail.com>"
```

No subas credenciales al repositorio.


## Inicio de sesión (caso de uso 2)

- Se entra con **correo y contraseña** en `/cuentas/iniciar-sesion/`. Solo pueden entrar las cuentas **activas** (con el correo ya verificado).
- Si la cuenta aún está pendiente de verificación, no se crea la sesión y se ofrece «Reenviar correo».
- Tras iniciar sesión se lleva a `/cuentas/inicio/` (o a la página que se pidió, si es del mismo sitio).
- La sesión usa el sistema de sesiones de Django (cookie de sesión; duración por defecto de 2 semanas).
- Para salir se usa **Cerrar sesión** (caso de uso 3): el botón está en la pantalla de inicio, pide confirmar y regresa a `/cuentas/iniciar-sesion/`.

Probarlo: registra una cuenta, abre el enlace del correo que imprime la terminal y luego inicia sesión en <http://127.0.0.1:8000/cuentas/iniciar-sesion/>.

Pruebas del caso de uso: `python manage.py test cuentas.tests.test_inicio_sesion`

## Publicar espacio (caso de uso 4)

Solo pueden entrar cuentas de tipo Empresa que hayan iniciado sesión. Rutas de la app `espacios`:

| Ruta | Para qué sirve |
|---|---|
| `/espacios/` | Mis espacios |
| `/espacios/publicar/` | Paso 1: información general y fotos |
| `/espacios/publicar/precio-y-horarios/` | Paso 2: precio, modalidad, horarios y sincronizar con Google Calendar |
| `/espacios/publicar/revisar/` | Paso 3: revisar y publicar |
| `/espacios/<id>/publicado/` | Mensaje de espacio publicado |
| `/espacios/google-calendar/` | Vincular el Google Calendar de la empresa |

### Configurar Google Calendar

1. En Google Cloud crear un proyecto, habilitar **Google Calendar API**, crear una **cuenta de servicio** (sin roles) y descargar su clave en JSON.
2. Guardar la clave fuera del repositorio y decirle a Django dónde está:
   ```bash
   export GOOGLE_CALENDAR_CREDENCIALES="$HOME/.config/reserva-hub/google-calendar.json"
   ```
3. En Google Calendar, compartir el calendario con el correo de la cuenta de servicio con el permiso "Ver solo disponibilidad" y copiar el ID del calendario.
4. En la página, entrar a "Vincular Google Calendar" y pegar el ID.

Si no está configurada la variable, al sincronizar sale "No fue posible sincronizar el calendario" (flujo E1).

### Probarlo en local

1. Crear una empresa de prueba (solo la primera vez):

   ```bash
   python manage.py shell -c "
   from cuentas.models import Usuario, Empresa
   u, _ = Usuario.objects.get_or_create(correo='empresa.prueba@ejemplo.com', defaults=dict(nombre='Clínica Ejemplo', es_empresa=True, is_active=True))
   u.set_password('Reserva2026-Hub'); u.save()
   Empresa.objects.get_or_create(usuario=u, defaults=dict(rfc='CEJ010203AB1'))
   "
   ```

2. Iniciar sesión en <http://127.0.0.1:8000/cuentas/iniciar-sesion/> con `empresa.prueba@ejemplo.com` y `Reserva2026-Hub`.
3. Entrar a <http://127.0.0.1:8000/espacios/> y dar clic en "+ Publicar espacio".

Algunos detalles de las pantallas:

- Las fotos se ven en miniatura desde que se eligen y cada una tiene su "×" para quitarla. Cuando ya se subieron, se puede dar clic en una para cambiarla sin perder lo que ya se escribió.
- En el paso 2 el primer horario que aparece es el día de la siguiente fecha libre (de 9:00 a 18:00) en el Google Calendar de la empresa. "+ Añadir horario" pone el día que sigue al de la última fila.

### Pruebas

```bash
python manage.py test espacios
```

## Editar espacio

Solo la Empresa dueña del espacio puede editarlo (con sesión iniciada). Desde **Mis espacios** (`/espacios/`) cada espacio publicado tiene el botón **Editar**. Rutas de la app `espacios`:

| Ruta | Para qué sirve |
|---|---|
| `/espacios/<id>/editar/` | Carga los datos guardados del espacio y abre el paso 1 |
| `/espacios/<id>/editar/informacion/` | Paso 1: información general, dimensiones y fotos |
| `/espacios/<id>/editar/precio-y-horarios/` | Paso 2: precio, modalidad, horarios y Google Calendar |
| `/espacios/<id>/editar/revisar/` | Paso 3: revisar y guardar cambios |
| `/espacios/<id>/editar/cancelar/` | Descarta los cambios (el espacio no se modifica) |
| `/espacios/<id>/actualizado/` | Mensaje de cambios guardados |

- Nada se guarda en la base de datos hasta presionar **Guardar cambios**.
- Si no cambian el precio ni los horarios, se puede continuar sin volver a sincronizar Google Calendar; si cambian, hay que sincronizar de nuevo.
- No se puede bajar la capacidad ni quitar horarios si eso deja fuera a una **reservación vigente** (pendiente o confirmada que aún no termina).

Esta versión agrega la migración `espacios.0002` (campo `dimensiones_m2` y modelo `Reservacion`), así que hay que correr `python manage.py migrate`.

### Probarlo en local

1. Iniciar sesión con una empresa y publicar un espacio (ver «Publicar espacio»).
2. Como todavía no existe «Reservar espacio», para probar las reservaciones crear una desde <http://127.0.0.1:8000/admin/espacios/reservacion/add/> (con un usuario staff) en un día y hora que estén dentro de los horarios del espacio.
3. Entrar a <http://127.0.0.1:8000/espacios/> → **Editar** e intentar bajar la capacidad por debajo de esa reservación o quitar su horario.

### Pruebas

```bash
python manage.py test espacios.tests.test_reservacion espacios.tests.test_editar_espacio_servicio espacios.tests.test_editar_espacio_vistas
```

## Eliminar espacio

Pueden eliminar espacios la Empresa (solo los suyos) y el Administrador (cualquiera). Quedamos en que el Administrador es un usuario con `is_staff`, por ejemplo el superusuario. El espacio no se borra: queda **inactivo** y ya no sale en Mis espacios ni en Buscar espacios.

| Ruta | Para qué sirve |
|---|---|
| `/espacios/` | Mis espacios, cada espacio tiene el botón **Eliminar** |
| `/espacios/<id>/eliminar/` | Revisa el espacio y muestra el pop-up para confirmar |
| `/espacios/<id>/eliminar/confirmar/` | Deja el espacio inactivo |
| `/espacios/plataforma/` | Espacios de la plataforma (solo el Administrador) |

- No se puede eliminar un espacio que tiene reservaciones pendientes o confirmadas que todavía no pasan.
- Esta versión agrega la migración `espacios.0003`, así que hay que correr `python manage.py migrate`.

### Probarlo en local

1. Como Empresa: iniciar sesión con `empresa.prueba@ejemplo.com`, entrar a <http://127.0.0.1:8000/espacios/> → **Eliminar** → **Confirmar eliminación**.
2. Como Administrador: crear un superusuario con `python manage.py createsuperuser`, iniciar sesión y entrar a <http://127.0.0.1:8000/espacios/plataforma/>.
3. Para ver que no deja eliminar con reservaciones, crear una desde <http://127.0.0.1:8000/admin/espacios/reservacion/add/> con fecha futura y estado Confirmada.
4. Para volver a publicar los espacios eliminados:

   ```bash
   python manage.py shell -c "from espacios.models import Espacio; print(Espacio.objects.filter(estado='inactivo').update(estado='publicado'))"
   ```

### Pruebas

```bash
python manage.py test espacios.tests.test_eliminar_espacio_modelo espacios.tests.test_eliminar_espacio_servicio espacios.tests.test_eliminar_espacio_vistas
```

## Reservar espacio

Solo un Cliente puede reservar (una Empresa no). Se entra desde **Buscar espacios** → el espacio → **Reservar espacio**. El pago es simulado, no se cobra nada.

| Ruta | Para qué sirve |
|---|---|
| `/espacios/<id>/reservar/` | Formulario: fecha, horario y número de personas |
| `/espacios/<id>/reservar/revisar/` | Revisar y pagar (resumen con el total) |
| `/espacios/<id>/reservar/cancelar/` | Cancela antes de pagar, no se guarda nada |
| `/espacios/reservaciones/<id>/` | Reservación confirmada (solo la ve el cliente que la hizo) |

- Por hora se escoge hora inicial y final; por día se escoge uno de los horarios del espacio. Por semana todavía no se puede reservar.
- Solo se puede reservar del 1 de noviembre al 31 de diciembre de 2026.
- Cada reservación crea un evento en el Google Calendar de la Empresa. Para eso la Empresa tiene que compartir su calendario con la cuenta de servicio con el permiso **«Realizar cambios (ver eventos privados como disponibles/ocupados)»** (antes bastaba con ver la disponibilidad).
- Esta versión agrega la migración `espacios.0004` (campos `cliente`, `total` e `id_evento` en Reservacion), así que hay que correr `python manage.py migrate`.

### Probarlo en local

1. Crear un cliente de prueba (ya activo):

   ```bash
   python manage.py shell -c "from cuentas.models import Usuario; Usuario.objects.create_user(correo='cliente.prueba@ejemplo.com', password='Reserva2026-Hub', nombre='Cliente Prueba', is_active=True)"
   ```

2. Levantar el servidor con la llave de Google Calendar (ver «Configurar Google Calendar»).
3. Iniciar sesión con `cliente.prueba@ejemplo.com`, abrir un espacio en <http://127.0.0.1:8000/espacios/buscar/> y dar clic en **Reservar espacio**.
4. El correo de confirmación se imprime en la terminal donde corre `runserver`.

### Pruebas

```bash
python manage.py test espacios.tests.test_reservar_espacio_modelo espacios.tests.test_reservar_espacio_apoyo espacios.tests.test_reservar_espacio_servicio espacios.tests.test_reservar_espacio_vistas
```
## Cancelar reserva

El Cliente puede cancelar sus reservaciones y la Empresa las de sus espacios (con sesión iniciada). Se entra desde Inicio → **Mis reservas**. Solo se pueden cancelar reservaciones que todavía no empiezan. Rutas de la app `espacios`:

| Ruta | Para qué sirve |
|---|---|
| `/espacios/reservaciones/` | Mis reservaciones (Cliente) o reservaciones de mis espacios (Empresa) |
| `/espacios/reservaciones/<id>/` | Detalle de la reservación, políticas y botón **Cancelar reserva** |
| `/espacios/reservaciones/<id>/cancelar/` | Revisa la reservación y muestra el pop-up para confirmar, con el reembolso |
| `/espacios/reservaciones/<id>/cancelar/confirmar/` | Cancela la reservación (solo por POST) |

- La reservación no se borra: queda **cancelada** con su reembolso simulado y el horario se libera.
- Con 24 horas o más de anticipación se reembolsa el total pagado; con menos, el reembolso es $0. El reembolso es simulado, solo se registra.
- No se puede cancelar una reservación que ya inició, que ya finalizó o que ya está cancelada.
- Una reservación ajena sale como «no encontrada» (404).
- Al cancelar se borra el evento del Google Calendar de la Empresa. Si Google Calendar no responde, la reservación se cancela igual y sale el aviso de que hay que borrar el evento a mano. En ese caso la reservación conserva su `id_evento`, y el detalle se lo recuerda a la Empresa.
- Se manda un correo de confirmación al Cliente y a la Empresa. Si el correo falla, la reservación se cancela igual y sale el aviso.
- Esta versión agrega la migración `espacios.0005` (campos `cancelada_en` y `reembolso` en Reservacion), así que hay que correr `python manage.py migrate`.

### Probarlo en local

1. Crear un cliente de prueba y una reservación (ver «Reservar espacio»), o crear una desde <http://127.0.0.1:8000/admin/espacios/reservacion/add/> con un cliente, estado Confirmada, total 700, el campo **Id evento** vacío (así no se toca Google Calendar) y fecha futura.
2. Iniciar sesión con el cliente, entrar a **Mis reservas**, abrir la reservación y dar clic en **Cancelar reserva** → **Confirmar cancelación**.
3. Para ver el caso sin reembolso, crear otra reservación que empiece en menos de 24 horas.
4. Para ver que no deja cancelar, crear una reservación que ya empezó: el botón sale desactivado.
5. Los correos se imprimen en la terminal donde corre `runserver`.

### Pruebas

```bash
python manage.py test espacios.tests.test_cancelar_reservacion
```

## Verificar siguiente fecha disponible

Parte de Publicar espacio. Al llegar a **Precio y disponibilidad**, el sistema revisa el Google Calendar de la Empresa (de hoy al 31 de diciembre de 2026) y propone como primer horario el siguiente día libre de 9:00 a 18:00, con el mensaje «Siguiente fecha disponible: …». **+ Añadir horario** propone el siguiente día libre que no esté en la lista.

- Si no hay fechas libres o Google Calendar no responde, el horario queda vacío con un mensaje para escribirlo a mano.
- Si la Empresa no ha vinculado su calendario, se abre **Vincular Google Calendar** y al terminar regresa al paso 2.

Pruebas:

```bash
python manage.py test espacios.tests.test_siguiente_fecha
```

## Eliminar usuario (caso de uso 3)

Es una **baja lógica**: la cuenta se desactiva pero no se borra, y su correo queda reservado.

- **Usuario (Cliente o Empresa):** desde su pantalla de inicio, «Eliminar mi cuenta» (`/cuentas/eliminar-cuenta/`). Pide la contraseña para confirmar, cierra la sesión y muestra «Tu cuenta fue eliminada».
- **Administrador:** en `/admin/` → Usuarios, selecciona cuentas y usa la acción «Dar de baja a los usuarios seleccionados». El panel no permite borrar usuarios.
- **Reactivar una cuenta:** en `/admin/` abre el usuario y marca «activa».
- Las cuentas de administrador no se eliminan desde la pantalla de usuario.

Definición completa del caso de uso, para la Especificación: `ESPECIFICACION_ELIMINAR_USUARIO.md`.

Pruebas: `python manage.py test cuentas.tests.test_eliminar_usuario`

