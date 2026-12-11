# Changelog

Todos los cambios relevantes del proyecto se documentan aquí.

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
