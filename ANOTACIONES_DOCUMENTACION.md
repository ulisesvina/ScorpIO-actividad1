# Anotaciones para actualizar la documentación — Caso de uso 1: Registrar Usuario

Lo implementado sigue los **diagramas de clases**; esta lista recoge todo lo que difiere de la
Especificación de requerimientos, del Diseño detallado o del Plan, para homologarlos después.

## Especificación de requerimientos (Registrar Usuario)
1. **Empresa solo con RFC.** Se eliminan nombre comercial y giro de negocio (descripción, flujo paso 2, casos de prueba).
2. **Teléfono eliminado** del registro (la clase `Usuario` del diagrama no lo tiene).
3. **Flujos alternativos A1–A6 no están definidos** en el documento (solo E1 y E2) aunque los casos de prueba los citan. Quedaron así en la implementación:
   - A1 contraseñas distintas / correo inválido · A2 campo obligatorio vacío · A3 correo de cuenta activa · A4 correo de cuenta pendiente · A5 contraseña que no cumple la política (nuevo) · A6 enlace vencido.
   - Añadir además: enlace ya utilizado, enlace inválido, y RFC vacío/inválido.
4. **Vigencia del enlace: 24 horas** (configurable). No estaba definida.
5. **Textos de error distintos a los de los casos de prueba** (CP2, CP3): «Las contraseñas no coinciden.» y «Ingresa un correo electrónico válido.». Los campos se marcan con «* obligatorio». Actualizar los resultados esperados.
6. **CP6 (correo pendiente): comportamiento ampliado.** No se crea otra cuenta y se envía un enlace nuevo, pero además los datos y la contraseña del último envío **reemplazan** a los anteriores. Evita que alguien reserve el correo ajeno con una contraseña conocida.
7. **Reenvío de correo** (no descrito como flujo): se hace desde «Confirma tu correo», desde la pantalla de enlace vencido y desde `/cuentas/reenviar-correo/`. La respuesta es igual exista o no la cuenta. Enlaces anteriores quedan invalidados al reenviar.
8. **Pantalla destino tras activar:** se muestra «Correo verificado. Ya puedes iniciar sesión.» en la propia pantalla de confirmación, con botón a una pantalla de inicio de sesión **provisional** hasta implementar ese caso de uso.
9. **Política de contraseña:** se usan los 4 validadores de Django (mínimo 8, no solo numérica, no común, no parecida al nombre/correo). La especificación solo menciona los dos primeros.
10. **Nueva regla de formato del RFC** (no estaba en los documentos): 3 letras (persona moral) o 4 (persona física) + 6 dígitos + 3 caracteres alfanuméricos; se guarda en mayúsculas y sin espacios. **Pendiente de aprobación.** El RFC **no** se obliga a ser único; confirmar si debe serlo.
11. El registro público solo crea Cliente o Empresa; el rol Admin no es seleccionable.

## Diseño detallado (diagramas de clases y secuencia)
12. **`TokenVerificacion` y `EnlaceVerificacion` se fusionan** en `EnlaceVerificacion`. Solo se guarda el hash SHA-256 del token; `usado: boolean` pasa a `usado_en: fecha`.
13. **`Usuario`:** `idUsuario: int` → `id` autogenerado; `contraseña` se guarda con hash de Django; `cuentaActiva` → `is_active` + `correo_verificado_en`; `esEmpresa` → `es_empresa`. Se añaden `is_staff`, `is_superuser`, `fecha_registro`.
14. **`Empresa` no hereda de `Usuario`** (el diagrama muestra herencia): se implementa como relación 1 a 1 (`usuario.empresa`). `Empresa.nombre` es `Usuario.nombre`; `idEmpresa` es el `id` propio; **`idCalendario` se pospone** a la integración con Google Calendar.
15. **`UsuarioBD`, `ConexionBD`, `EnlaceBD`:** los cubre el ORM de Django; no hay clases propias. Además `ServicioCorreo` aparece dos veces en el diagrama.
16. **Capa controlador:** `UsuarioController` → funciones en `views.py`; `RegistrarUsuarioService` → `servicios/registro.py` y `servicios/verificacion.py`; `DatosRegistroUsuario` → `FormularioRegistro`; `correoDisponible` y `esEmpresaValida` → `clean_correo` y la validación del RFC en el formulario.
17. **Vistas:** `RegistrarUsuarioIH`, `MensajeIH` y `PantallaPrincipalIH` son plantillas. Faltan en el diagrama las pantallas «Confirma tu correo», «Correo verificado», «Enlace inválido/vencido/usado» y «Reenviar correo».
18. Falta el **diagrama de secuencia** de reenvío y del caso «correo pendiente».

## Plan del proyecto
19. `LANGUAGE_CODE='es-mx'` y zona horaria `America/Mexico_City` (por la restricción de idioma).
20. Longitudes máximas impuestas por la base de datos (no por negocio): nombre 150, correo 254, RFC 13.

## Riesgos y limitaciones técnicas
21. El servidor de desarrollo imprime en su log la URL de activación (incluye el token). Es de un solo uso y vence; no aplica en producción con un servidor real.
22. `SECRET_KEY` sigue estando escrita en `settings.py` (ya estaba así). Moverla a variable de entorno antes de cualquier despliegue.
23. No hay límite de frecuencia para reenvíos de correo.

---

# Anotaciones — Caso de uso 2: Iniciar sesión

## Especificación de requerimientos (Iniciar sesión)
24. **Flujo alternativo A1 truncado:** el texto termina en «...y pide q». Completar. Implementado: se informa «Ambos campos son obligatorios.» y se marca cada campo vacío.
25. **Precondición «pantalla principal con el botón iniciar sesión»:** no existe esa pantalla; el inicio de sesión es una página propia (`/cuentas/iniciar-sesion/`). Actualizar la precondición y el prototipo.
26. **Mensaje A2:** «Correo o contraseña incorrectos.» (con punto final). Se conserva el correo escrito y nunca se vuelve a mostrar la contraseña.
27. **Formato de correo inválido (no definido):** se muestra «Ingresa un correo electrónico válido.», que no revela si la cuenta existe.
28. **A3 (cuenta pendiente):** no se crea sesión y se muestra «Confirma tu correo» con «Reenviar correo». La especificación no dice si se envía un enlace nuevo automáticamente: **no se envía**, solo se ofrece.
29. **Cuenta verificada pero desactivada** (por ejemplo, dada de baja): no está contemplada. Se trata como credenciales incorrectas.
30. **E1:** mensaje «Ocurrió un problema al iniciar sesión. Intenta más tarde.»
31. **Pantalla de inicio por rol:** el Cliente ve Buscar espacios, Mis reservas, Mi perfil; la Empresa suma Mis espacios y Publicar espacio. Todas aparecen como «Próximamente» hasta que existan esos casos de uso. El Administrador ve el inicio genérico con un enlace a `/admin/`.
32. **Parámetro `next`:** si se llegó al inicio de sesión desde una página protegida, se regresa a ella tras entrar, solo si pertenece al mismo sitio.
33. **Sin «Recordarme» ni límite de intentos fallidos** (no están en los documentos).

## Diseño detallado (diagramas)
34. **Clases duplicadas en el diagrama:** `IniciarSesionController` y `AutenticacionController`, e `IniciarSesionService` y `AutenticacionService`, hacen lo mismo. Se consolidan en una vista (`views_sesion.iniciar_sesion`) y un servicio (`servicios/autenticacion.py`).
35. **`Sesion`, `SesionBD` y `crearSesion`:** la sesión la gestiona Django (`login()` con sesión en base de datos, que además renueva la clave de sesión). No hay modelo `Sesion` propio ni token manual.
36. **`verificarEstadoCuenta`** se integra en `verificar_credenciales`, que devuelve OK, PENDIENTE o CREDENCIALES_INVALIDAS. No se usa `authenticate()` de Django porque descarta las cuentas inactivas sin distinguir el motivo.
37. **`reenviarVerificacion`** reutiliza el reenvío del caso de uso 1.
38. **`DatosInicioSesion`** → `FormularioInicioSesion` (`forms_sesion.py`). **`PantallaInicioIH`** → `inicio.html`, con sus accesos aún sin pantalla destino.
39. Falta el diagrama de secuencia del caso «cuenta pendiente» (A3).

## Coordinación con Cerrar sesión
40. **Duración de la sesión:** se deja el valor por defecto de Django (2 semanas, absoluta). El flujo A1 de Cerrar sesión habla de expiración **por inactividad**; implementarlo requiere definir un tiempo y activar `SESSION_SAVE_EVERY_REQUEST`. Acordarlo con quien implemente ese caso.
41. El botón «Cerrar sesión» de la pantalla de inicio es solo una etiqueta «Próximamente».
42. Al integrar «Publicar espacio», enlazar «Mis espacios» y «Publicar espacio» en `inicio.html`.

## Riesgos y limitaciones
43. No hay límite de intentos fallidos de inicio de sesión (fuerza bruta). Recomendable antes de cualquier despliegue.
44. **Sesión abierta y pantalla de inicio de sesión:** la precondición dice «no tiene sesión abierta». Mientras no exista Cerrar sesión, la pantalla sigue accesible con un aviso y entrar con otra cuenta reemplaza la sesión anterior (Django renueva la sesión y descarta la anterior). Al implementar Cerrar sesión, decidir si se vuelve a redirigir al inicio a quien ya tiene sesión.

---

# Anotaciones — Caso de uso 3: Eliminar usuario

45. **Caso de uso sin definir en los documentos.** El Plan solo dice «Eliminar usuarios: dar de baja a usuarios» y un comentario «es parte de admin usuario». Se definió en el equipo: ver `ESPECIFICACION_ELIMINAR_USUARIO.md`. Agregarlo a la Especificación, a la lista priorizada (LPRP), al diagrama general de casos de uso y al diagrama de clases y de secuencia.
46. **Baja lógica, no borrado.** Se desactiva la cuenta (`is_active=False`) y se conservan sus datos. No hay campo nuevo ni migración: «dada de baja» es una cuenta con el correo verificado e inactiva. **No se guarda la fecha de baja.** Si se necesita, agregar un campo (p. ej. `dada_de_baja_en`) con una migración coordinada con la `0002` del trabajo de Google Calendar.
47. **El correo queda reservado:** no puede volver a registrarse. Nuevo flujo alternativo de **Registrar usuario** (aviso «Este correo pertenece a una cuenta dada de baja...») y nuevo caso de prueba.
48. **Confirmación con contraseña** además de la pantalla de advertencia. Sin límite de intentos fallidos (ver 43).
49. **Variante Admin:** acción en el panel de Django. No puede darse de baja a sí mismo; solo un superusuario da de baja a otros administradores; las cuentas pendientes o ya dadas de baja se omiten. El panel **no permite borrar usuarios** (se quitó esa acción) y la reactivación se hace marcando «activa». La Especificación no define pantallas propias del administrador.
50. **Las cuentas de administrador no se eliminan desde la pantalla de usuario** (A5). La especificación del actor «Usuario (Cliente, Empresa, Admin)» debe aclararlo.
51. **Sesiones:** al dar de baja, la sesión actual se cierra con `logout()` estándar de Django y las sesiones del mismo usuario en otros navegadores dejan de valer de inmediato (Django rechaza usuarios inactivos). Coordinar con Cerrar sesión para no duplicar lógica.
52. **Ajustes en otros casos de uso:** Registrar usuario rechaza correos de cuentas dadas de baja; el reenvío de correo solo aplica a cuentas pendientes (nunca verificadas); un enlace de verificación no reactiva una cuenta ya verificada. Iniciar sesión no cambia (ya rechazaba esas cuentas con «Correo o contraseña incorrectos.»). `Usuario.estado` ahora devuelve «Dada de baja».
53. **Dependencia con Publicar espacio / Ver espacio:** al dar de baja una Empresa, sus espacios deberían ocultarse del catálogo y habría que definir qué pasa con reservas futuras. **No está implementado ni definido.**
54. **Datos personales:** al ser baja lógica, nombre, correo y RFC se conservan. Si se requiere anonimizar o borrar datos personales (aviso de privacidad), decidirlo aparte.
55. **Diagramas:** faltan `EliminarCuentaIH` y `CuentaEliminadaIH` (vistas), `BajaService` (controlador) y el diagrama de secuencia. En el código: `views_baja.py`, `servicios/baja.py`, `forms_baja.py`.


---

# Anotaciones — Caso de uso 4: Publicar espacio (Belén)

Igual que en Registrar usuario, aquí anoto lo que quedó diferente a lo que dicen los documentos
para que lo actualicemos después. Me basé sobre todo en el diagrama de clases de Publicar espacio
y en el diagrama de secuencia, y cuando les faltaba algo lo tomé del diagrama general.

## Especificación de requerimientos
1. En las pantallas puse "Empresa" en lugar de "Proveedor", porque en el Plan quedamos en usar "empresa". También hay que cambiarlo en el paso 6 del flujo normal.
2. Los mensajes son los mismos de la especificación. Ojo: para E3 hay dos versiones, el flujo dice "Ocurrió un problema al guardar las imágenes. Intente nuevamente" y el caso de prueba E-3 dice "No fue posible guardar las fotografías. Intenta cargarlas nuevamente". Usé el del flujo, hay que dejar uno solo.
3. Formatos de foto: solo JPEG y PNG, porque no estaba definido. Además se revisa que el archivo de verdad sea una imagen y no solo que tenga la extensión.
4. Los horarios son semanales (día de la semana con hora de inicio y fin) y valen del 1 de noviembre al 31 de diciembre de 2026, como lo acordamos El horario que aparece por defecto en el paso 2 ya no es lunes: es el día de la siguiente fecha (desde mañana) que esté libre de 9:00 a 18:00 en el Google Calendar de la empresa Si no hay calendario o Google no responde, se propone el día de mañana.
5. Conflicto con Google Calendar (A5 y A9): si un día de ese horario ya tiene un evento, todo el horario de ese día de la semana se marca como "Ocupado en Google Calendar". Las fechas que ya pasaron no se toman en cuenta.
6. Los horarios ocupados sí se guardan, pero con disponible = False, para que no aparezcan como disponibles (así lo pide la poscondición).
7. Cuando sale "Datos guardados y calendario sincronizado" los datos se guardan en la sesión, no en la base de datos. Todo se guarda hasta que se presiona "Publicar", igual que en el diagrama de secuencia.
8. Si después de sincronizar se cambia el precio o algún horario, hay que volver a sincronizar antes de poder continuar.
9. Agregué dos cosas que no vienen en el prototipo: quitar una foto que ya se subió y eliminar una fila de horario. Sin eso no había forma de corregir los casos A2 y A4. También se puede dar clic en una foto ya subida para cambiarla por otra sin perder lo que ya se escribió en el formulario
10. La precondición dice que la empresa ya tiene vinculado Google Calendar, pero ningún caso de uso explica cómo. Hice la pantalla "Vincular Google Calendar": la empresa comparte su calendario con la cuenta de servicio de Reserva-Hub (permiso "Ver solo disponibilidad") y escribe el ID de su calendario.
11. En "Espacio publicado" no puse el botón "Ver espacio" porque ese caso de uso todavía no está. Tampoco puse el menú lateral (Inicio, Reservas, Perfil) porque esas pantallas aún no existen.
12. En los prototipos de las páginas 43 y 44 están cambiados los títulos de "Después de sincronizar" y "Revisar y publicar". La imagen de "Falla al guardar las fotografías" está vacía.

## Diseño detallado (diagramas)
13. Algunas pantallas tienen nombres distintos entre diagramas (FormularioEspacio / FormularioEspacioIH, PantallaPrecioYHorarios / PantallaPrecioYDisponibilidadIH, MisEspaciosIH / PantallaMisEspaciosIH / PantallaEspacioH). Todas quedaron como plantillas. PublicarEspacioServicio y PublicarEspacioService son la misma clase, está en servicios/publicar_espacio.py.
14. EspacioRepository, EspacioBD y ConexionBD no son clases propias, las cubre el ORM de Django (igual que hizo Emiliano). El espacio, la tarifa, los horarios y las fotos se guardan en una sola transacción, así que si falla la base de datos (E2) no queda nada guardado a medias.
15. SincronizadoIH, que sale en el diagrama de navegación, no es una pantalla aparte. Es solo el estado de la pantalla de precio cuando ya se sincronizó, como se ve en los prototipos.
16. Del diagrama general tomé: idEmpresa de Espacio (quedó como "empresa"), formato y esValida() de Fotografia, esValida() de Tarifa, esValido() y seSuperponeCon() de HorarioDisponible, y descartarTemporales() de AlmacenDeImagenes.
17. En Tarifa usé "periodo" (diagrama de Publicar espacio) y no "modalidad" (diagrama general). En pantalla dice "Modalidad de tarifa": por hora, por día o por semana.
18. Agregué el campo id_calendario a Empresa en la app cuentas (migración 0002). Emiliano lo había dejado pendiente para cuando se hiciera lo de Google Calendar. El idCalendario que aparece en Espacio en el diagrama general no lo usé.
19. GoogleCalendarService tiene revisarHorarios() y consultarEventos(idCal, rango). Se conecta con una cuenta de servicio y solo consulta si los horarios están libres u ocupados, no lee los eventos. En el diagrama de secuencia Google Calendar no aparece; ahí revisarHorarios está en PublicarEspacioService, que en el código le pasa la consulta a este servicio.
20. Fotos: el diagrama de secuencia las guarda hasta publicar, pero el flujo E3 y su prototipo piden avisar antes. Lo que hice: en el paso 1 se revisan y se guardan en una carpeta temporal, y al publicar se copian a la carpeta final. Las temporales se borran hasta que el espacio ya quedó registrado.
21. Hay métodos en la secuencia que no estaban en el diagrama de clases: guardarDatosYSincronizar(), capturarDatos(datos, empresa) de Espacio y mostrarAviso(). capturar_datos quedó en el modelo y los otros dos dentro de la vista.
22. Falta agregar al diagrama la pantalla "Vincular Google Calendar" y su formulario.

## Plan del proyecto
23. Dependencias nuevas: Pillow 11.3.0 (para revisar las imágenes), google-api-python-client 2.190.0 y google-auth 2.45.0 (para Google Calendar).
24. Las fotos se guardan en la carpeta media/ del proyecto porque no tenemos hosting.
25. En el Plan dice que la sincronización con Google Calendar es bidireccional. En Publicar espacio solo se lee la disponibilidad; crear eventos le tocaría a Reservar espacio.

## Pendientes y riesgos
26. La llave de la cuenta de servicio se configura con la variable GOOGLE_CALENDAR_CREDENCIALES. No hay que subirla nunca al repositorio.
27. Si alguien empieza a publicar y deja el formulario sin presionar "Cancelar", sus fotos temporales se quedan en media/espacios/temporales/. Por ahora no se borran solas.
28. No hay límite de tamaño ni de cantidad de fotos.

---

# Anotaciones — Caso de uso: Editar espacio

Igual que en los casos anteriores, aquí está lo que quedó diferente a los documentos. Me basé en el
diagrama de clases de Editar espacio (`plan/Editar Espacio.drawio.xml`) y reutilicé lo que ya estaba
hecho en Publicar espacio.

## Especificación de requerimientos
1. Los mensajes de las reglas nuevas no estaban definidos; quedaron así:
   «La capacidad no puede ser menor a N personas: hay reservaciones vigentes para esa cantidad»,
   «Hay reservaciones vigentes fuera de los horarios disponibles (fechas). Conserve esos horarios para poder guardar los cambios»,
   «Los cambios del espacio se guardaron correctamente» y, para E2, «No fue posible guardar los cambios. Intente nuevamente más tarde».
   Los demás (campos vacíos, fotos, precio, horarios, Google Calendar, E3) son los mismos de Publicar espacio.
2. **Reservación vigente:** estado pendiente o confirmada y que todavía no termina. Las canceladas, finalizadas o pasadas no impiden cambios.
3. Una reservación sigue siendo compatible si cabe en la capacidad y queda completa dentro de un horario **disponible** del mismo día de la semana.
4. Las reservaciones se revisan tres veces: al continuar del paso 1 (capacidad), al continuar del paso 2 (horarios) y otra vez justo antes de guardar (`revalidar`), por si alguien reservó mientras se editaba.
5. Si no cambian el precio ni los horarios se puede guardar sin volver a sincronizar Google Calendar. Si cambian, se pide sincronizar otra vez (igual que la nota 8 de Publicar espacio).
6. Las fotografías que se quitan se borran hasta presionar «Guardar cambios»; las nuevas se guardan como temporales igual que al publicar. Si se cancela, el espacio queda como estaba.
7. Solo se pueden editar espacios publicados. Un espacio de otra empresa responde 404.

## Diseño detallado (diagramas)
8. `EditarEspacioController` (capa controlador) y `EditarEspacioServicio` (atributo `servicio` de `EspacioControllerEditarEspacio`) son la misma clase: `servicios/editar_espacio.py`. `EspacioControllerEditarEspacio` son las vistas de `views_edicion.py`.
9. `EspacioRepositorio`, `ReservacionRepositorio` y `ConexionBD` no son clases propias, las cubre el ORM (como en los otros casos). `actualizarAtomico` es `actualizar_espacio()`: todo se guarda en una transacción con el espacio bloqueado (`select_for_update`).
10. `DatosEdicionEspacioController` no es una clase: sus atributos viven en la sesión (`editar_espacio`) y en `FormularioEdicionEspacio` (`forms_edicion.py`). `invalidarSincronizacion()` y `descartar()` son funciones de la vista.
11. **`Reservacion`** se crea aquí con lo que trae el diagrama (`inicio`, `fin`, `cantidadPersonas`, `estado`, `esVigente()`, `esCompatibleCon()`) y la relación 1 Espacio → 0..* Reservaciones. **No tiene cliente**: lo debe agregar Reservar espacio. Los estados (pendiente, confirmada, cancelada, finalizada) no estaban definidos. Se registró en el admin para poder hacer pruebas.
12. **`dimensionesM2`** se agregó a `Espacio` como opcional, porque los espacios ya publicados no lo tienen y Publicar espacio no lo pide. Solo se captura al editar. Si se quiere obligatorio, hay que agregarlo también a Publicar espacio.
13. `idCalendario` de `Espacio` no se usó: se sigue tomando de `Empresa.id_calendario` (nota 18 de Publicar espacio).
14. Las pantallas `FormularioEspacioIH` y `PantallaPrecioYHorariosIH` son las mismas plantillas de Publicar espacio con el título «Editar espacio» y su propio botón Cancelar. `PantallaRevisarYGuardar` es `revisar_y_guardar.html` y su `mostrarMensaje()` / `volverAMisEspacios()` es la pantalla `espacio_actualizado.html`.
15. `PantallaMisEspaciosIH.editarEspacios()` es el botón «Editar» de Mis espacios. `listarMisEspacios()` ya existía (vista `mis_espacios`).
16. De `AlmacénDeImagenes` solo se usan `guardarFotografias()` y `descartarTemporales()`. `server_url`, `descargarFotografias()` y `obtenerPlaceholder()` no aplican a este caso.
17. Al recargar un espacio guardado no se puede saber si un horario no disponible lo desactivó la empresa o estaba ocupado en Google Calendar (en la base solo hay `disponible`); en el paso 2 aparece como desactivado.

## Pendientes y riesgos
18. La pantalla «Vincular Google Calendar» regresa a Mis espacios aunque se haya entrado desde la edición.
19. Cuando Reservar espacio cree eventos en Google Calendar, al volver a sincronizar los horarios de una reservación podrían salir como «ocupados» y la edición marcaría la reservación como fuera de horario. Hay que distinguir esos eventos cuando se implemente.
20. Igual que en Publicar espacio, las fotos temporales de una edición abandonada sin cancelar se quedan en `media/espacios/temporales/`.

---

# Anotaciones — Caso de uso: Eliminar espacio (Belén, iteración 2)

Igual que en Publicar espacio, aquí anoto lo que quedó diferente a los documentos. Me basé en la
especificación de la segunda iteración y en los diagramas de clases y de secuencia de Eliminar espacio.

## Especificación de requerimientos
1. Acordamos que el Administrador es un usuario con `is_staff` (el mismo que puede entrar a /admin/), porque en el sistema no había un rol de Administrador. Esto también le puede servir a Eliminar usuario.
2. Eliminar no borra el espacio: solo le cambia el estado a "inactivo" (migración espacios.0003). Se quedan guardados sus fotos, precio, horarios y reservaciones, como pide la poscondición.
3. Para A2 cuentan las reservaciones pendientes o confirmadas que todavía no terminan (se usa Reservacion.es_vigente(), que ya existía por Editar espacio). Las canceladas, finalizadas o que ya pasaron no impiden eliminar.
4. El mensaje de A2 lo tomé completo de la especificación ("...pendientes ([fechas]). Podrás eliminarlo cuando terminen o se cancelen"), porque en el diagrama de secuencia viene recortado. Las fechas salen así: 07/12/2026 10:00–12:00.
5. Errores en los casos de prueba: en CP4 (A2) el resultado esperado tiene el mensaje de A3, debería ser el de A2. CP5 no tiene resultado esperado (debería ser "El espacio que buscas ya no está disponible"). CP6 dice "Alternativo A4" pero es el excepcional E1.
6. Mis espacios ahora solo muestra los espacios publicados. Antes mostraba todos porque no existía otro estado.
7. Cuando un espacio se elimina, Ver espacio y Editar espacio ya no lo dejan abrir. No tuve que cambiar nada de esos casos de uso porque ya revisaban que el espacio estuviera publicado.

## Diseño detallado (diagramas)
8. EliminarEspacioService está en servicios/eliminar_espacio.py con validar_permiso(), revisar_reservaciones_vigentes() y desactivar_espacio().
9. eliminarEspacio() y confirmarEliminacion() de EspacioController están en views_eliminacion.py (eliminar_espacio y confirmar_eliminacion). Lo puse en un archivo aparte, como views_edicion.py y views_catalogo.py.
10. PantallaMisEspaciosIH es mis_espacios.html (se agregó el botón Eliminar). ListaEspaciosPlataformaIH es espacios_plataforma.html (/espacios/plataforma/). ConfirmarEliminacionIH y MensajeIH son pop-ups en _eliminar_modal.html; los mensajes se pasan con los mensajes de Django.
11. Espacio.desactivar() es nuevo. estaDisponible() y perteneceA() ya existían, los hizo Ulises en Editar espacio.
12. EspacioRepository, ReservacionRepository y ConexionBD los cubre el ORM, igual que en Publicar espacio. La revisión de reservaciones y el cambio de estado van en una sola transacción, así que si falla la base de datos (E1) el espacio sigue publicado.
13. En el diagrama validarPermiso() solo revisa perteneceA(empresa). En el código, si el usuario es Administrador esa revisión se salta.
14. En el diagrama Reservacion tiene fecha, horaInicio y horaFin. En el código (Editar espacio) quedó como inicio y fin, no lo cambié.

## Pendientes y riesgos
15. El Administrador no tiene un enlace a "Espacios de la plataforma" en Inicio, porque Inicio es de la app cuentas. Por ahora se entra con la dirección /espacios/plataforma/.
16. Desde /admin/ todavía se puede borrar un espacio de verdad, junto con sus reservaciones. Para eliminar hay que usar la página y no el panel.
17. Reservar espacio tiene que revisar que el espacio siga publicado (su flujo A8).

---

# Anotaciones — Caso de uso: Reservar espacio (Belén, iteración 2)

Aquí anoto lo que quedó diferente a los documentos de Reservar espacio (especificación de la segunda
iteración y diagramas de clases y de secuencia) y las decisiones que tomamos donde no estaba definido.

## Especificación de requerimientos
1. Solo un Cliente puede reservar. Si entra una Empresa le sale 403 y en Ver espacio el botón «Reservar espacio» le aparece desactivado. El Administrador (`is_staff`) no es Empresa, así que también puede reservar.
2. Solo se puede reservar del 1 de noviembre al 31 de diciembre de 2026, que son las mismas fechas que revisa Publicar espacio en Google Calendar. Tampoco se puede reservar una hora que ya pasó.
3. Si el precio es por hora el cliente escoge la hora inicial y la final, y tienen que quedar dentro de un horario del espacio ese día de la semana. El total es precio × horas.
4. Si el precio es por día el cliente escoge uno de los horarios del espacio completo y el total es el precio del día. La especificación no decía cómo se escoge el horario en este caso.
5. Por semana todavía no se puede reservar, porque no está definido qué días abarca una semana. Sale el mensaje «Este espacio todavía no se puede reservar por semana».
6. A4 dice «marcar en gris» los horarios ocupados. Cuando el cliente ya escogió la fecha, abajo de los horarios del espacio salen en gris las reservaciones de ese día, y si escoge uno que choca sale el mensaje de A4.
7. Para A8 se regresa a Buscar espacios con el aviso que ya tenía Eduardo en el catálogo, en lugar de poner otro texto. Así el mensaje es el mismo en Ver espacio y en Reservar espacio.
8. Si la Empresa no ha vinculado su Google Calendar se trata como E2 (no se puede revisar la disponibilidad), porque no hay forma de saber si el horario está libre.
9. E3: si el correo no se puede mandar, la reservación sí queda hecha y sale «Tu reservación se hizo correctamente, pero no pudimos mandarte el correo de confirmación».
10. Los casos de prueba usan el 7/12/2026 como fecha futura. Como ya pasó, en las pruebas automáticas se hace como si hoy fuera el 18/11/2026 y Google Calendar se simula.

## Diseño detallado (diagramas)
11. A Reservacion le agregué `cliente`, `total` e `id_evento` (todos opcionales para no romper las reservaciones que ya existían) y el método `confirmar()`. Es la migración espacios.0004. En el diagrama Reservacion tiene fecha, horaInicio y horaFin; en el código se quedó con `inicio` y `fin` como lo dejó Editar espacio.
12. ReservarEspacioService está en servicios/reservar_espacio.py. Sus métodos se llaman como en el diagrama pero en snake_case: `obtener_espacio()`, `validar_datos()`, `verificar_disponibilidad()`, `calcular_total()` y `crear_reservacion()`. Agregué `verificar_conflictos()` (A4/A6) y `revisar()`, que junta los pasos para la pantalla «Revisar y pagar».
13. ReservacionController está en views_reservacion.py, en un archivo aparte como los otros casos de uso. Lo que el cliente llena se guarda en la sesión entre el formulario y «Revisar y pagar», y antes de pagar se vuelve a revisar todo.
14. Las pantallas son reservar_espacio.html (ReservarEspacioIH), revisar_y_pagar.html (RevisarYPagarIH) y reservacion_confirmada.html (ReservacionConfirmadaIH). El MensajeIH de éxito es un pop-up como en Eliminar espacio.
15. ServicioPagoSimulado es servicios/pago_simulado.py y no cobra nada, solo regresa un folio de prueba. ServicioCorreo es servicios/correo_reservacion.py; lo dejé en la app espacios y no en cuentas para no mover el código de correos de Inicio de sesión.
16. ServicioGoogleCalendar es el mismo servicios/google_calendar.py de Publicar espacio. Se agregó el permiso `calendar.events` para poder crear el evento de la reservación, así que la Empresa tiene que compartir su calendario con la cuenta de servicio con «Realizar cambios (ver eventos privados como disponibles/ocupados)».
17. Guardar la reservación, crear el evento en Google Calendar y el pago van en una sola transacción. Si falla la base de datos (E1) o Google Calendar (E2) no se guarda nada. El espacio se bloquea con `select_for_update()` para que dos clientes no reserven el mismo horario al mismo tiempo (A6).
18. Al sincronizar los horarios en Publicar y Editar espacio, los eventos que creó Reserva-Hub ya no cuentan como «ocupados». Con esto queda resuelta la nota 19 de Editar espacio.

## Pendientes y riesgos
19. Si el evento se crea en Google Calendar pero luego falla la base de datos, la reservación no se guarda pero el evento se queda en el calendario. Habría que borrarlo a mano.
20. El cliente todavía no tiene una pantalla de «Mis reservaciones»; solo ve la confirmación al terminar. Cancelar una reservación tampoco está hecho.
21. Las reservaciones que se crean desde /admin/ no crean evento en Google Calendar.

---

# Anotaciones — Caso de uso: Verificar siguiente fecha disponible (Belén, iteración 2)

Este caso de uso es un parche de Publicar espacio. Aquí anoto lo que quedó diferente a la especificación.

## Especificación de requerimientos
1. Una parte ya estaba hecha desde la iteración 1 (proponer el día libre en lugar del lunes). En esta iteración se agregó el mensaje «Siguiente fecha disponible: [día, fecha]», el botón «+ Añadir horario» con la siguiente fecha libre, A1, A3 y E1.
2. La búsqueda empieza hoy, como dice la especificación, pero si ya pasaron las 9:00 empieza mañana, porque el horario de hoy ya no está completo.
3. El horario que se busca es de 9:00 a 18:00 (en la especificación dice «[confirmar]»).
4. En los flujos alternos no viene la condición de cada uno; las tomé de los casos de prueba (CP3 para A1, CP4 para A3 y CP5 para E1).
5. En A1 y E1 el horario queda vacío con la opción «Escoge un día». Si la Empresa no lo llena, sale el error de horarios de Publicar espacio (A4).
6. A3: si la Empresa no tiene calendario, al llegar a «Precio y disponibilidad» se abre «Vincular Google Calendar». Al vincularlo ya regresaba al paso 2 (eso venía de Publicar espacio) y ahí vuelve a buscar la fecha.

## Diseño detallado
7. Para este caso no hay diagramas. El servicio está en servicios/siguiente_fecha.py (`buscar_siguiente_fecha()` y `sugerir_horario()`) y usa `consultar_eventos()` de google_calendar.py.
8. «+ Añadir horario» en Publicar usa la función nueva `_agregar_fila_sugerida()`. La función `_agregar_fila()` que también usa Editar espacio no se cambió, así que en Editar (y en Publicar si no hay calendario) la fila nueva sigue siendo el día siguiente.
9. `primer_dia_libre()` de google_calendar.py ya no se usa. No la borré para no chocar con los cambios de Reservar espacio en ese archivo; se puede quitar después de fusionar los dos.

## Pendientes y riesgos
10. Cada clic en «+ Añadir horario» consulta Google Calendar, así que tarda un poco más que antes.
