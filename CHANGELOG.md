# Changelog

Todos los cambios relevantes del proyecto se documentan aquí.

## [5.1.0] - 2026-12-25

### Seguridad

- `/auth/logout`: Odoo revoca el token (identificador `jti`), así un token copiado deja de valer al cerrar sesión.
- Faltaba `reset_password` en la tabla de límites de intentos: con el límite activado, restablecer la contraseña daba error.
- Pruebas nuevas: tokens manipulados (otro usuario, administrador, sin firma), el challenge y el dispositivo de confianza no sirven como sesión, el código de una cuenta no vale para otra, cierre de sesión.
- Web (Frontend_Kora): el token, el «Recuérdame» y el challenge viven solo en cookies *httpOnly*; protección CSRF por origen; cabeceras contra marcos (clickjacking) y fugas de dirección; el token del enlace de recuperación se quita de la barra; el login con Google/Facebook ya no pasa el token por la página.

## [5.0.0] - 2026-12-25

### Seguridad

- **La verificación en dos pasos la exige Odoo.** `/auth/login` ya no devuelve la sesión con la contraseña: envía el código y devuelve un `challenge` firmado. La sesión solo se obtiene con `/auth/2fa/verify` (challenge + código). Antes la pedía solo la web y se podía saltar llamando a Odoo directamente.
- «Recuérdame»: el dispositivo de confianza lo firma Odoo (30 días). Antes la cookie guardaba solo el email y se podía falsificar.
- Cambiar o restablecer la contraseña cierra todas las sesiones y anula los dispositivos de confianza (versión de sesión en el token).
- Los enlaces para restablecer la contraseña se guardan como huella SHA-256; cada petición anula los anteriores; `/auth/reset-password` tiene límite de intentos.
- `/auth/2fa/send` y `/auth/2fa/resend` exigen el `challenge`: sin la contraseña no se pueden pedir códigos.
- Migración 19.0.5.0.0: se borran los enlaces pendientes con el formato antiguo.

### Cambiado

- El correo de restablecer contraseña ya no muestra el enlace en texto: si el botón no funciona, se pide un enlace nuevo desde la web.
- El recuadro de pedido y estado del correo de seguimiento tiene el mismo margen arriba y abajo.
- `/auth/register` devuelve también la sesión; `/auth/change-password` devuelve el token nuevo.

## [4.9.0] - 2026-12-25

### Cambiado

- Nuevo diseño de los correos y de la factura PDF («tarjeta suave»), con el logo de la web y sus colores lila: fondo lila claro, tarjeta blanca con el logo arriba, contenido centrado, botones lila redondeados y pie dentro de la tarjeta.
- La factura tiene el logo y los datos centrados, y emisor y cliente en tarjetas lila. Se quitan los bordes negros que Bootstrap 5 dibujaba en todas las celdas del PDF.
- El correo de pedido confirmado se simplifica: artículos, envío, total con el IVA incluido y dirección; el desglose completo está en la factura adjunta.
- Los puntos del progreso del pedido usan los lilas de la web.

### Eliminado

- Los iconos de cabecera de cada correo (escudo, llave, bolsa...): ahora todos llevan el logo de la tienda.

## [4.8.0] - 2026-12-23

### Añadido

- Botón **Enviar correos de prueba** en **Kora > Configuración > Ajustes**: manda a la dirección que se escriba los 9 correos de la tienda con datos de ejemplo, para revisar el diseño en un buzón real. Los datos de ejemplo no se guardan.

## [4.7.0] - 2026-12-19

### Cambiado

- Los datos fiscales del emisor de las facturas (razón social, NIF, domicilio, teléfono y registro mercantil) se rellenan en Odoo: **Kora > Configuración > Ajustes > Facturación**, con un aviso mientras falten y un botón para ver una factura de ejemplo. Ya no hay que tocar el `.env`.
- Al instalar o actualizar el módulo, la compañía se prepara sola: nombre «KORA Fashion Store» si tenía el de por defecto, país España y facturas con prefijo `FAC`.

### Eliminado

- Variables `KORA_COMPANY_*` del `.env`.

## [4.6.0] - 2026-12-15

### Cambiado

- La factura PDF incluye todo lo que exige el Real Decreto 1619/2012: número de la factura de Odoo (`FAC/2026/00001`) y fecha de expedición, emisor con razón social, NIF y domicilio, cliente, fecha del pedido, conceptos con precio unitario sin IVA y tipo de IVA, base imponible, cuota, desglose del IVA y total. Las líneas cuadran al céntimo con la base imponible.
- El correo «Pedido confirmado» se envía cuando Odoo ya ha creado la factura, así el PDF adjunto lleva su número.
- Las facturas se numeran con el prefijo `FAC` (si aún no hay ninguna publicada con otro).

### Añadido

- Variables `KORA_COMPANY_NAME`, `KORA_COMPANY_VAT`, `KORA_COMPANY_STREET`, `KORA_COMPANY_ZIP`, `KORA_COMPANY_CITY` y `KORA_COMPANY_PHONE`: datos fiscales del emisor. Al arrancar se avisa si falta el NIF.

## [4.5.0] - 2026-12-15

### Cambiado

- La factura PDF tiene el mismo estilo que los correos: marca KORA, franja lila, bloques «Facturado a», «Emitida por» (con el NIF y la dirección de la compañía si están en Odoo) y «Pedido», tabla de artículos limpia, IVA desglosado, total y sello **Pagada** cuando el pedido está cobrado.

## [4.4.0] - 2026-12-15

### Cambiado

- Nuevo diseño de los 6 correos de la tienda (código de verificación, restablecer contraseña, contraseña actualizada, pedido confirmado, estado del pedido y respuesta a un mensaje): un diseño común (`kora_api.mail_layout`), adaptado al móvil, con botón principal, resumen del pedido en filas y progreso del envío por pasos.
- Los emojis se sustituyen por iconos (`static/img/mail`). Viajan dentro del correo como imágenes incrustadas (CID), así se ven en cualquier programa de correo aunque Odoo no sea accesible desde Internet.
- Cada correo lleva una versión de texto limpia (sin estilos ni iconos).
- Asuntos nuevos: «Restablece tu contraseña — KORA», «Tu contraseña se ha actualizado — KORA» y, al cambiar el estado, «Tu pedido KOR-000012 ya ha salido — KORA».
- La respuesta a un mensaje de contacto se puede contestar directamente: llega al correo de ayuda.

## [4.3.0] - 2026-12-14

### Cambiado

- La web ya no tiene panel `/admin`: todo se gestiona en Odoo, en el menú **Kora**.
  - **Pedidos**: botones **Marcar enviado**, **Marcar en tránsito**, **Marcar entregado** y **Volver a pendiente**. El cliente recibe el correo de cambio de estado.
  - **Mensajes de contacto**: botón **Enviar respuesta** (manda el correo al cliente), **Marcar leído**, **Cerrar** y **Reabrir**.
  - Productos, fotos, tallas, stock, promociones, clientes y roles: con las pantallas que ya había en Odoo.

### Eliminado

- Rutas de administración de la API: `/api/admin/*` (usuarios, pedidos, mensajes, fotos en bloque, `verify`, `promote`), la gestión de promociones (`GET/POST/PUT/DELETE /api/promotions`, `toggle`) y la de productos (`POST/PUT/DELETE /products`, `/products/{id}/images`). La tienda sigue usando `/api/promotions/apply`, `/api/promotions/remove` y `/api/contact`.
- Variable `KORA_ADMIN_SETUP_SECRET`: el rol de administrador se pone en Odoo (**Kora > Clientes > Rol Kora**).

## [4.2.0] - 2026-12-14

### Cambiado

- Las fotos de producto tienen una dirección corta y propia: `/kora/fotos/<id>?w=600&h=750`, en vez de `/web/image/kora.product.image/<id>/image?unique=...`. Odoo las entrega reducidas al tamaño pedido y el navegador las guarda en caché. Las direcciones antiguas se siguen reconociendo.

### Corregido

- Las fotos de las tarjetas de producto, los carruseles y las colecciones no se veían con la web en Docker (repositorio Frontend_Kora: `images.unoptimized`).

## [4.1.0] - 2026-12-12

### Añadido

- Publicar desde tu ordenador con dirección fija y HTTPS gratis: servicio `tunnel` (Tailscale Funnel, perfil `publicar`) y `deploy/tailscale-serve.json`. Variables `TS_AUTHKEY` y `KORA_TS_HOSTNAME`.
- Publicar gratis: [13 - Publicar KORA gratis](docs/13-publicar-gratis.md) con Oracle Cloud Always Free, DuckDNS y Let's Encrypt (plan B: tu ordenador con Cloudflare Tunnel).
- [Resumen del trabajo](docs/funcional/RESUMEN-DEL-TRABAJO.md) (también en Word).
- Preparado para publicar en internet: `.env.production.example`, `deploy/nginx-kora.conf` (tienda en `tudominio.com` y Odoo en `api.tudominio.com` con HTTPS) y guía [06 - Publicar KORA en internet](docs/06-produccion.md) paso a paso.
- Odoo, la web y Mailpit solo escuchan en `127.0.0.1` (`KORA_BIND_IP`): desde fuera se entra por Nginx. Los puertos de Docker se saltan el cortafuegos, por eso no se publican hacia fuera.
- `KORA_SITE_DOMAIN` y enlaces de redes sociales configurables desde `.env`.

- La web está en su propio repositorio, [Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora), ya adaptada a Odoo. El `docker-compose.yml` tiene el servicio `web` (perfil `web`): con los dos repositorios uno al lado del otro, `docker compose up -d --build` arranca Odoo y la web.
- Variables nuevas en `.env`: `COMPOSE_PROFILES`, `KORA_WEB_DIR`, `WEB_PORT`, `GOOGLE_CLIENT_SECRET` y `NEXTAUTH_SECRET`.
- Campo **Destacado** en la pestaña Kora del producto: elige qué productos salen en la portada y en las colecciones de la web.
- `GET /products` admite `category`, `featured`, `sort=newest` y `limit`. Nuevo `GET /products/categories`.
- Los pedidos devuelven `reference` (`KOR-...`).

### Quitado

- `frontend/kora-frontend-odoo.patch`: los cambios ya están en Frontend_Kora.

## [4.0.0] - 2026-12-11

### Cambiado

- **Compras y pagos en Odoo**: los cobros usan el módulo oficial `payment_stripe`. Al ir a pagar se crea el pedido `KOR-...` en Odoo (presupuesto) con su transacción de pago; al cobrar, Odoo confirma el pedido, crea y valida la factura y registra el cobro. Webhook `/payment/stripe/webhook` con firma y comprobación de importe.
- Las claves de Stripe se guardan en el proveedor de pago de Odoo (Kora > Configuración > Stripe o `STRIPE_*` en `.env`). La web recibe la clave publicable desde Odoo.
- Sin Stripe activo no se crean pedidos sin cobrar (antes se permitía). Solo en desarrollo con `KORA_ALLOW_UNPAID_ORDERS=1`.
- Para pagar hay que iniciar sesión; la web lleva al login si la bolsa es de invitado.
- **Fotos en Odoo**: las fotos de productos y de perfil se guardan en Odoo. Las URLs externas (Cloudinary, Spring, Google, Facebook) se descargan a Odoo. Se quita Cloudinary.
- **Login con Google y Facebook seguro**: `/auth/oauth-login` recibe `{provider, accessToken}` y Odoo comprueba el token con Google o Facebook antes de dar acceso.
- Los pedidos sin pagar no aparecen en la web ni en el panel de administración.

### Añadido

- Ajustes > Kora: web, correo, Google, Facebook y estado de Stripe.
- Menús Kora > Cobros (Pagos de Stripe, Facturas, Pagos sin completar) y Kora > Configuración.
- Pestaña Kora del producto con las fotos y el botón "Copiar fotos externas a Odoo".
- `POST /users/me/photo` y `GET /users/{id}/photo`.
- Migración automática de las imágenes existentes al actualizar el módulo.
- Documentación funcional para principiantes (`docs/funcional/`).
- 63 pruebas automáticas.

### Quitado

- Integración propia con la API de Stripe (`tools/stripe.py`) y Cloudinary (`tools/cloudinary.py`, `CLOUDINARY_*`).

## [3.0.0] - 2026-12-11

### Añadido

- Factura PDF con el diseño KORA adjunta al correo de confirmación (como el iText de Spring).
- Los 6 correos con el HTML de Spring y el correo de ayuda `koramailhelp@gmail.com` (`KORA_HELP_EMAIL`).
- Número de pedido `KOR-000012` en Odoo, correos, factura y web.
- Promociones aplicadas al cobro de Stripe: código guardado en la bolsa, línea de descuento en el pedido y `currentUses` al pagar. Nuevo `POST /api/promotions/remove`.
- Límite de intentos en login, comprobación de email, 2FA y recuperar contraseña (`KORA_RATE_LIMIT`).
- Código 2FA anulado tras 5 intentos fallidos.
- Subida y borrado de imágenes en Cloudinary si se configuran `CLOUDINARY_*`.
- Login con contraseñas BCrypt de Spring, convertidas al formato de Odoo en el primer acceso.
- Importación de datos desde la base de datos de Spring conservando IDs (`scripts/migrate-spring.sh`).
- Servicio `stripe-cli` y `scripts/stripe-webhook.sh` para probar pagos en local.
- `userId` en las reseñas, para que la web muestre el botón de borrar al autor.
- Parche del frontend (`frontend/kora-frontend-odoo.patch`).
- Documentos `11-stripe.md` y `12-migracion-datos.md`. 54 pruebas automáticas.

### Cambiado

- El PaymentIntent se reutiliza y actualiza si cambia el importe de la bolsa; mínimo 0,50 €.
- El webhook ignora pagos cuyo importe no coincide con la bolsa.
- `proxy_mode` configurable con `ODOO_PROXY_MODE`.

### Corregido

- Los scripts fallaban al leer `.env` con valores que contienen espacios o `<>` (`scripts/_env.sh`).

## [2.0.0] - 2026-12-04

### Añadido

- API completa de la tienda Kora migrada desde Spring Boot (58 operaciones, mismo contrato).
- Autenticación JWT compatible con el frontend, 2FA por correo y restablecimiento de contraseña.
- Catálogo con tallas como variantes, stock por talla, imágenes y reseñas.
- Bolsa con reserva de stock y caducidad automática.
- Pedidos como pedidos de venta de Odoo, con estados de envío.
- Pagos con Stripe y webhook firmado.
- Favoritos, promociones, mensajes de contacto y administración.
- Seis plantillas de correo y Mailpit para desarrollo.
- Menú Kora en Odoo.
- Pruebas en base de datos temporal.
- Informe de migración (`docs/07-informe-migracion.md`).

### Cambiado

- El arranque actualiza `kora_api`, copia la configuración `KORA_*` a Odoo y fija EUR como moneda.

### Eliminado

- Endpoints de ejemplo `/api/v1/partners`.

### Corregido respecto a Spring

- Login OAuth sin verificación de origen, pedidos de bolsas ajenas o sin pagar, pedidos duplicados.
- Cambio de contraseña, filtros y campos de producto, correo de cambio de estado, códigos de error.

## [1.0.0] - 2026-12-02

### Añadido

- Entorno Docker Compose con Odoo 19 Community y PostgreSQL 17.
- Inicialización automática: base de datos, idioma español, módulos y contraseña de admin.
- Configuración de Odoo a partir de plantilla y variables de entorno.
- Módulo `kora_api` con endpoints de salud, usuario actual y CRUD de contactos.
- Autenticación por API Key (`Authorization: Bearer`).
- Pruebas automáticas de la API.
- Scripts de copia de seguridad, restauración, pruebas, actualización y consola.
- Documentación de instalación, configuración, API, migración, operación y producción.
