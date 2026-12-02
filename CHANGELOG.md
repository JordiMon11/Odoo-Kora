# Changelog

Todos los cambios relevantes del proyecto se documentan aquí.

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
