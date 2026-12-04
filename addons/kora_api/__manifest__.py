{
    "name": "Kora API",
    "summary": "Backend de la tienda Kora sobre Odoo: API REST compatible con el frontend Next.js",
    "description": """
Sustituye al backend Spring Boot de Kora manteniendo las mismas rutas y formatos JSON.

- Autenticación JWT, verificación en dos pasos y recuperación de contraseña.
- Catálogo con tallas (variantes) y stock por talla.
- Bolsa de compra con reserva de stock y caducidad.
- Pedidos sobre pedidos de venta de Odoo y pago con Stripe.
- Favoritos, reseñas, promociones y mensajes de contacto.
- Panel de administración y menú Kora en el backend de Odoo.
""",
    "version": "19.0.2.0.0",
    "category": "Sales",
    "author": "Kora",
    "license": "LGPL-3",
    "depends": ["base", "mail", "product", "sale"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/ir.model.access.csv",
        "data/kora_data.xml",
        "data/mail_templates.xml",
        "views/kora_views.xml",
    ],
    "installable": True,
    "application": True,
}
