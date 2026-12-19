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

