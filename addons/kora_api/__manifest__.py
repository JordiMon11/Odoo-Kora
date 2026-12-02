{
    "name": "Kora API",
    "summary": "Base para la API REST del proyecto Kora",
    "description": """
Módulo base para exponer la API REST de Kora desde Odoo.

Incluye:
- Endpoint de salud sin autenticación.
- Autenticación con API Key (cabecera Authorization: Bearer).
- Utilidades para respuestas JSON y gestión de errores.
- Ejemplo CRUD completo sobre contactos (res.partner).
""",
    "version": "19.0.1.0.0",
    "category": "Technical",
    "author": "Kora",
    "license": "LGPL-3",
    "depends": ["base", "contacts"],
    "data": [],
    "installable": True,
    "application": False,
}
