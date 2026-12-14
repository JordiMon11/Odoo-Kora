# 04 - Migración de la API a Odoo

Cómo está construida la API Kora dentro de Odoo y cómo ampliarla. El análisis completo (qué había, qué se ha hecho, qué falta y por qué) está en [07 - Informe de migración](07-informe-migracion.md).

## Enfoque

1. **Inventario.** Se leyeron los 14 controladores del backend Spring (`KoraWeb/Kora`) y todas las llamadas del frontend Next.js (`KoraWeb/KoraFrontend`) para obtener cada ruta, método, cuerpo, respuesta y permiso.
2. **Mismo contrato.** Las rutas y el JSON son idénticos a Spring. El frontend solo cambia la URL de la API.
3. **Modelos estándar primero.** Usuarios, productos, tallas y pedidos van a modelos nativos de Odoo; solo lo que Odoo no tiene se guarda en modelos propios `kora.*`.
4. **Pruebas.** Cada bloque de endpoints tiene pruebas automáticas (`./scripts/test.sh`).

## Dónde se guarda cada dato

| Entidad Spring | Modelo Odoo | Notas |
|---|---|---|
| `User` | `res.users` (portal) + `res.partner` | `kora_username`, `kora_role`, `kora_photo_url`; dirección en `partner.street` |
| `Product` | `product.template` | `list_price`, `description_sale`, categoría `categ_id`, `kora_brand`, `kora_gender`, `kora_published` |
| `Size` / `ProductSize` | Atributo **Talla** + variantes `product.product` | El stock de cada talla en `kora_stock` |
| Imágenes de producto | `kora.product.image` | Imagen guardada en Odoo (campo `image`), servida en `/kora/fotos/<id>` (admite `?w=&h=` para pedirla más pequeña) |
| `Bag` / `BagItem` | `kora.bag` / `kora.bag.line` | Reserva de stock y caducidad automática |
| `Order` / `OrderItem` | `sale.order` / `sale.order.line` | Pedido de venta confirmado; `kora_status`, `kora_delivery_days`, `kora_shipping_address` |
| `Wishlist` | `kora.wishlist` | |
| `Review` | `kora.review` | Una por usuario y producto |
| `Promotion` | `kora.promotion` | |
| `ContactReport` | `kora.contact.report` | |
| `TwoFactorCode` | `kora.two.factor.code` | |
| `PasswordResetToken` | `kora.password.reset.token` | |
| Correos (`EmailService`) | `mail.template` | 6 plantillas editables desde Odoo |
| Configuración (`application.yaml`) | `.env` → `ir.config_parameter` (`kora.*`) | |

Todo se gestiona también desde la interfaz de Odoo, menú **Kora**.

## Estructura del módulo

```
addons/kora_api/
├── __manifest__.py          Dependencias (base, mail, product, sale) y archivos de datos
├── controllers/
│   ├── utils.py             Decorador kora_route, JWT, CORS, errores JSON
│   ├── serializers.py       Registro de Odoo → JSON del contrato
│   ├── auth.py              /auth/*, /users/me
│   ├── products.py          /products/*, reseñas
│   ├── bag.py               /bag/*
│   ├── orders.py            /orders/*, Stripe
│   ├── wishlist.py          /wishlist/*
│   ├── promotions.py        /api/promotions/*
│   ├── admin.py             /api/admin/*, /api/contact
│   └── main.py              /api/v1/health, /api/v1/me
├── models/                  Campos añadidos a modelos de Odoo y modelos kora.*
├── tools/
│   ├── jwt.py               Firma y verificación HS256
│   └── stripe.py            Llamadas a la API de Stripe y firma del webhook
├── data/                    Atributo Talla, tarea programada, plantillas de correo
├── security/                Permisos de los modelos
├── views/                   Menú Kora y formularios en Odoo
└── tests/                   Pruebas automáticas
```

Capas:

- **Controlador**: lee la petición, comprueba permisos y devuelve JSON. No contiene lógica de negocio.
- **Modelo**: reglas de negocio (reservar stock, crear pedido, validar contraseña...). Se pueden usar también desde Odoo o la consola.
- **Serializador**: único punto que define el formato JSON de salida.

## Añadir un endpoint

Ejemplo: devolver las marcas disponibles.

`controllers/products.py`:

```python
@kora_route("/products/brands", ["GET"])
def list_brands(self):
    products = _templates().search([("kora_published", "=", True), ("sale_ok", "=", True)])
    return json_response(sorted({p.kora_brand for p in products if p.kora_brand}))
```

`kora_route(rutas, métodos, auth=None)`:

| `auth` | Efecto |
|---|---|
| `None` | Público |
| `"optional"` | Si hay token, el usuario llega en el parámetro `user` |
| `"user"` | Exige token válido |
| `"admin"` | Exige token de un usuario con rol `ADMIN` |

El decorador ya se encarga de: preflight CORS, cabeceras CORS, validar el JWT, convertir excepciones en errores JSON con su código y deshacer la transacción si algo falla.

Para devolver un error controlado:

```python
raise KoraApiError(404, "Producto no encontrado")
```

Las reglas de negocio lanzan `UserError` / `ValidationError` y se convierten en `400`.

## Añadir un campo o modelo

1. Campo en `models/<archivo>.py`.
2. Si es un modelo nuevo: permisos en `security/ir.model.access.csv` y, si se quiere ver en Odoo, vista en `views/kora_views.xml`.
3. Salida JSON en `controllers/serializers.py`.
4. Prueba en `tests/`.
5. Aplicar:

```bash
./scripts/update-module.sh kora_api
./scripts/test.sh
```

`ODOO_UPDATE_MODULES=kora_api` hace además que el módulo se actualice en cada `docker compose up -d`.

## Cambios en el frontend

| Archivo / variable | Cambio |
|---|---|
| `NEXT_PUBLIC_API_URL` y `API_URL` | URL de Odoo (`http://localhost:8069` en desarrollo) |
| `src/app/api/auth/[...nextauth]/route.ts` | Enviar `{provider, accessToken}` a `/auth/oauth-login` (y la cabecera `X-Kora-OAuth-Secret` si se define `KORA_OAUTH_SECRET`) |
| `src/app/checkout/page.tsx` | Usar la `publishableKey` que devuelve Odoo y pedir el pago con la sesión del cliente |
| `next.config.ts` → `images.remotePatterns` | Añadir el host de Odoo (`localhost:8069` y el dominio de producción) para las fotos, que sirve Odoo |
| Panel de Stripe | Webhook a `https://<odoo>/payment/stripe/webhook` (Odoo lo puede crear con el botón *Generar su webhook*) |

Los usuarios tendrán que volver a iniciar sesión: los JWT de Spring no son válidos en Odoo.
