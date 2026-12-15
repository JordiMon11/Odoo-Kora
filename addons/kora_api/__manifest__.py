{
    "name": "Kora API",
    "summary": "Backend de la tienda Kora sobre Odoo: API REST compatible con el frontend Next.js",
    "description": """
Sustituye al backend Spring Boot de Kora manteniendo las mismas rutas y formatos JSON.

- Autenticación JWT, verificación en dos pasos y recuperación de contraseña.
- Catálogo con tallas (variantes) y stock por talla.
- Bolsa de compra con reserva de stock y caducidad.
- Cada compra es un pedido de venta de Odoo cobrado con el módulo Stripe de Odoo:
  al pagarse, Odoo confirma el pedido, crea la factura y registra el cobro.
- Favoritos, reseñas, promociones (descontadas en el cobro) y mensajes de contacto.
- Factura PDF con el diseño de KORA adjunta al correo de confirmación.
- Fotos de productos y de perfil guardadas en Odoo (sin servicios externos).
- Login con Google y Facebook verificado por Odoo.
- Migración de datos desde Spring.
- Toda la gestión en el menú Kora de Odoo (la web no tiene panel de administración).
""",
    "version": "19.0.4.6.0",
    "category": "Sales",
    "author": "JordiMon11",
    "license": "LGPL-3",
    "depends": ["base", "mail", "product", "sale", "payment_stripe"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/ir.model.access.csv",
        "data/kora_data.xml",
        "report/kora_invoice.xml",
        "data/mail_templates.xml",
        "views/res_config_settings_views.xml",
        "views/kora_views.xml",
    ],
    "installable": True,
    "application": True,
}
