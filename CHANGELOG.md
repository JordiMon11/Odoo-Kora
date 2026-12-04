# Changelog

Todos los cambios relevantes del proyecto se documentan aquí.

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
