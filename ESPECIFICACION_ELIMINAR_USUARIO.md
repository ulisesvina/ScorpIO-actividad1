# Eliminar usuario — borrador para la Especificación de requerimientos

*Responsable:* Emiliano
*Estado:* implementado en la rama `feat/eliminar-usuario`. Este texto sigue el formato de la Especificación para copiarlo cuando se actualice el documento. Origen del requisito: el Plan del proyecto dice «Eliminar usuarios: el sistema cuenta con la capacidad de dar de baja a usuarios de la plataforma» y un comentario añade «es parte de admin usuario». El resto se definió en el equipo.

## Detalle del caso de uso

*Actor/es:* Usuario (Cliente o Empresa) sobre su propia cuenta; Admin sobre cualquier cuenta desde el panel de administración.

*Descripción:* Permite dar de baja una cuenta de Reserva-Hub. La baja es **lógica**: la cuenta deja de poder iniciar sesión y de considerarse activa, pero sus datos se conservan para no romper el historial (espacios y reservas). El correo de una cuenta dada de baja queda reservado y no puede volver a registrarse; solo un administrador puede reactivar la cuenta.

*Precondiciones:*
- El Usuario tiene una cuenta activa y ha iniciado sesión (variante Usuario).
- El Admin ha iniciado sesión en el panel de administración (variante Admin).

## Flujo normal de eventos: Eliminar usuario (Usuario sobre su cuenta)

| Paso | Acción del actor | Paso | Acción del software |
| --- | --- | --- | --- |
| 1 | Selecciona «Eliminar mi cuenta» en su pantalla de inicio | 2 | Muestra la pantalla «Eliminar mi cuenta» con la advertencia de lo que ocurre y el campo de contraseña |
| 3 | Escribe su contraseña y presiona «Eliminar cuenta» | 4 | Verifica la contraseña, da de baja la cuenta, anula los enlaces de verificación pendientes, cierra la sesión y muestra «Tu cuenta fue eliminada» |

## Flujo alternativo de eventos: Eliminar usuario

| ID | Nombre | Acción |
| --- | --- | --- |
| A1 | Contraseña vacía | Se muestra «Ingresa tu contraseña para confirmar.». No se elimina nada |
| A2 | Contraseña incorrecta | Se muestra «Contraseña incorrecta.». No se elimina nada y la sesión sigue abierta |
| A3 | El usuario cancela | El botón «Cancelar» regresa a la pantalla de inicio sin cambios |
| A4 | Sin sesión iniciada | Si se abre la pantalla sin sesión, se redirige a «Iniciar sesión» y, al entrar, regresa a la pantalla de eliminar |
| A5 | Cuenta de administrador | Se muestra «Las cuentas de administrador no se pueden eliminar desde aquí.» (el enlace tampoco aparece en su inicio) |

## Flujo excepcional de eventos: Eliminar usuario

| ID | Nombre | Acción del sistema |
| --- | --- | --- |
| E1 | Falla de base de datos o servidor | Se revierte todo, no se elimina nada, la sesión sigue abierta y se muestra «Ocurrió un problema al eliminar tu cuenta. Intenta más tarde.» |

## Variante del Administrador (panel `/admin/`)

1. En la lista de Usuarios, el Admin selecciona una o varias cuentas.
2. Elige la acción «Dar de baja a los usuarios seleccionados».
3. El sistema da de baja las cuentas activas y muestra «N cuenta(s) dada(s) de baja.».

Reglas: no puede dar de baja su propia cuenta; solo un superusuario puede dar de baja cuentas de administrador; las cuentas pendientes de verificación o ya dadas de baja se omiten con un aviso. El panel no permite borrar usuarios. **Reactivar** una cuenta: abrir el usuario y marcar «activa».

## Poscondiciones

La cuenta queda con estado «Dada de baja»: no puede iniciar sesión, sus sesiones abiertas en otros navegadores dejan de ser válidas, sus datos se conservan y su correo no puede registrarse de nuevo. Si ocurre un flujo excepcional, la cuenta no cambia.

## Efectos en otros casos de uso

- **Registrar usuario:** si el correo pertenece a una cuenta dada de baja se muestra «Este correo pertenece a una cuenta dada de baja. Contacta a un administrador para reactivarla.». Nuevo flujo alternativo a documentar.
- **Iniciar sesión:** una cuenta dada de baja recibe «Correo o contraseña incorrectos.».
- **Reenviar correo y enlaces de verificación:** no aplican a cuentas dadas de baja y nunca las reactivan.
- **Publicar espacio / Ver espacio (pendiente):** al dar de baja una Empresa, sus espacios deberían dejar de mostrarse en el catálogo.

## Casos de prueba: Eliminar usuario

| ID | Flujo | Entradas | Resultado esperado |
| --- | --- | --- | --- |
| CP1 | Normal | Cliente con sesión, abre «Eliminar mi cuenta», escribe su contraseña correcta | La cuenta queda «Dada de baja», se cierra la sesión y se muestra «Tu cuenta fue eliminada» |
| CP2 | Normal | Empresa con sesión, contraseña correcta | Igual que CP1; su RFC se conserva |
| CP3 | Normal | Tras CP1, intenta iniciar sesión con la misma cuenta | «Correo o contraseña incorrectos.» y no hay sesión |
| CP4 | Normal | Tras CP1, otro navegador con la misma cuenta abierta abre el inicio | Lo redirige a «Iniciar sesión» |
| CP5 | Alternativo A1 | Contraseña vacía | «Ingresa tu contraseña para confirmar.»; la cuenta sigue activa |
| CP6 | Alternativo A2 | Contraseña incorrecta | «Contraseña incorrecta.»; la cuenta sigue activa y la sesión abierta |
| CP7 | Alternativo A3 | Presiona «Cancelar» | Regresa al inicio sin cambios |
| CP8 | Alternativo A4 | Abre la pantalla sin sesión | Lo manda a «Iniciar sesión» y la cuenta no cambia |
| CP9 | Alternativo A5 | Admin abre «Eliminar mi cuenta» | «Las cuentas de administrador no se pueden eliminar desde aquí.» (403) |
| CP10 | Excepcional E1 | Contraseña correcta, pero falla la base de datos | «Intenta más tarde»; la cuenta sigue activa |
| CP11 | Variante Admin | Admin selecciona dos cuentas activas y aplica la acción | Ambas quedan «Dada de baja» |
| CP12 | Variante Admin | Admin incluye su propia cuenta en la selección | Su cuenta sigue activa y se muestra un aviso |
| CP13 | Variante Admin | Admin selecciona una cuenta pendiente | Se omite con aviso |
| CP14 | Registro | Registrarse con el correo de una cuenta dada de baja | Se rechaza con el aviso y la cuenta no cambia |
| CP15 | Verificación | Abrir un enlace de verificación de una cuenta dada de baja | «Enlace no válido»; la cuenta sigue dada de baja |

## Prototipo de pantallas

- Pantalla de inicio con el enlace «Eliminar mi cuenta».
- Pantalla «Eliminar mi cuenta» (advertencia, contraseña, «Eliminar cuenta» y «Cancelar»).
- Pantalla «Tu cuenta fue eliminada».
- Pantallas de error: contraseña vacía, contraseña incorrecta, administrador no permitido y falla al eliminar.
