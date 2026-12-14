# 03 - API REST

El módulo `kora_api` expone la API de la tienda Kora con **las mismas rutas y el mismo JSON que el backend Spring Boot anterior**. El frontend solo tiene que cambiar la URL base.

URL base en desarrollo: `http://localhost:8069`.

| API | Ruta | Uso |
|---|---|---|
| **API Kora** | `/auth`, `/users`, `/products`, `/bag`, `/orders`, `/api/...` | La que usa el frontend |
| Utilidades | `/api/v1/health`, `/api/v1/me` | Monitorización y prueba de API Keys de Odoo |
| JSON-2 nativa de Odoo 19 | `/json/2/<modelo>/<método>` | Integraciones internas con API Key de Odoo |

## Autenticación

La API Kora usa **JWT HS256** con los mismos claims que Spring:

```json
{ "sub": "ana@example.com", "id": 7, "name": "Ana", "username": "ana", "role": "USER", "iat": 1764800000, "exp": 1764886400 }
```

- Se obtiene con `/auth/login`, `/auth/oauth-login` o `/auth/2fa/verify`.
- Caduca a las 24 h.
- Se envía en la cabecera `Authorization: Bearer <token>`.
- Se firma con `KORA_JWT_SECRET` (parámetro `kora.jwt_secret`).
- `role` es `ADMIN` si el usuario tiene **Rol Kora** = Administrador en Odoo.

Niveles de acceso usados en las tablas:

| Acceso | Significado |
|---|---|
| Público | Sin token |
| Usuario | Token válido de cualquier cliente |
| Admin | Token de un usuario con rol `ADMIN` |

## Formato

- Peticiones con cuerpo: `Content-Type: application/json` (salvo la subida de imágenes, `multipart/form-data`).
- Fechas en ISO 8601 (`2026-12-04T13:30:22`).
- Campos vacíos como `null`.
- Errores, igual que Spring:

```json
{ "status": 404, "error": "Producto no encontrado", "message": "Producto no encontrado" }
```

| Código | Cuándo |
|---|---|
| `400` | Datos no válidos (contraseña débil, stock insuficiente, cantidad no válida...) |
| `401` | Sin token, token caducado o credenciales incorrectas |
| `402` | Pedido de una bolsa sin pago completado en Stripe |
| `403` | Ruta de admin sin rol `ADMIN`, o secreto incorrecto |
| `404` | El recurso no existe o no es del usuario |
| `409` | Email, nombre de usuario o código de promoción ya existentes |
| `410` | Bolsa caducada o promoción no disponible |
| `502` / `503` | Stripe o el correo no responden / no están configurados |
| `500` | Error inesperado (detalle en `docker compose logs odoo`) |

CORS: se permite el origen `KORA_FRONTEND_URL`, con credenciales, para todos los métodos.

## Autenticación y cuenta

| Método | Ruta | Acceso | Cuerpo | Respuesta |
|---|---|---|---|---|
| POST | `/auth/check-email` | Público | `{email}` | `{nextStep: "LOGIN" \| "REGISTER"}` |
| POST | `/auth/check-username` | Público | `{username}` | `true` / `false` (disponible) |
| POST | `/auth/register` | Público | `{name, username, email, password}` | Usuario |
| POST | `/auth/login` | Público | `{email, password}` | `{token}` |
| POST | `/auth/oauth-login` | Público (+ `X-Kora-OAuth-Secret` si se define) | `{provider: "google" \| "facebook", accessToken}` | `{token}` |
| POST | `/auth/change-password` | Usuario | `{currentPassword, newPassword}` | vacío |
| POST | `/auth/forgot-password` | Público | `{email}` | vacío (siempre 200) |
| POST | `/auth/reset-password` | Público | `{token, newPassword}` | vacío |
| POST | `/auth/2fa/send` | Público | `{email}` | `{message}` |
| POST | `/auth/2fa/resend` | Público | `{email}` | `{message}` |
| POST | `/auth/2fa/verify` | Público | `{email, code}` | `{token}` |
| GET | `/users/me` | Usuario | | Usuario |
| PUT | `/users/me` | Usuario | `{name, username, email, address, photoURL}` (todos opcionales). Si `photoURL` es una URL externa, Odoo descarga la foto y la guarda | Usuario |
| POST | `/users/me/photo` | Usuario | `multipart/form-data`, campo `file` (imagen, máx. 10 MB) | Usuario |
| GET | `/users/{id}/photo` | Público | | La foto de perfil (imagen) |

Reglas:

- Contraseña: mínimo 8 caracteres, una mayúscula, una minúscula, un número y un símbolo.
- Nombre de usuario: 3-20 caracteres `a-z`, `0-9`, `_`.
- Código 2FA: 6 dígitos, válido 10 minutos, un solo uso.
- Enlace de restablecer contraseña: `KORA_FRONTEND_URL/reset-password?token=...`, válido 30 minutos, un solo uso.
- Login con Google o Facebook: la web envía el *access token* que le da Google o Facebook. Odoo lo comprueba con ellos (Google: que el token sea para `GOOGLE_CLIENT_ID` y el email esté verificado; Facebook: que el token sea de la app `FACEBOOK_APP_ID`) y saca el email de su respuesta, nunca de la web. Token falso o de otra app: `401`. Proveedor sin configurar: `503`. Si el usuario no existe se crea; si no tiene foto, se guarda en Odoo la de Google o Facebook.
- Fotos de perfil: se guardan en Odoo (en el contacto del usuario). `photoUrl` es `KORA_PUBLIC_URL/users/{id}/photo?v=...`.

Usuario:

```json
{ "id": 7, "name": "Ana", "username": "ana", "email": "ana@example.com", "role": "USER", "address": "Calle 1", "photoUrl": null }
```

## Productos y reseñas

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/products?gender=&brand=&category=&featured=&sort=&limit=` | Público | Lista de productos publicados. Filtros opcionales: `gender` (MEN, WOMEN, KIDS, UNISEX), `brand`, `category` (nombre de la categoría de Odoo, sin distinguir mayúsculas), `featured=1` (solo los marcados como **Destacado**), `sort=newest` (más nuevos primero) y `limit` |
| GET | `/kora/fotos/{id}?w=&h=` | Público | Foto de producto. `w` y `h` (opcionales): ancho y alto máximos; Odoo la reduce sin deformarla. Con `v` el navegador la guarda en caché un año |
| GET | `/products/categories` | Público | Nombres de las categorías que tienen productos publicados, en orden alfabético |
| GET | `/products/{id}` | Público | Detalle |
| POST | `/products` | Admin | Crear |
| PUT | `/products/{id}` | Admin | Modificar (solo los campos enviados) |
| DELETE | `/products/{id}` | Admin | Archivar |
| POST | `/products/{id}/images` | Admin | Subir imágenes (`multipart/form-data`, campo `files`) |
| DELETE | `/products/{id}/images` | Admin | Quitar imagen `{url}` |
| PUT | `/products/{id}/images/order` | Admin | Reordenar `{images: [url, ...]}` |
| GET | `/products/{id}/reviews` | Público | Reseñas `{id, userId, userName, rating, comment, createdAt}` (`userId` es nuevo, para que la web muestre el botón de borrar al autor) |
| POST | `/products/{id}/reviews` | Usuario | Crear o actualizar la reseña propia `{rating 1-5, comment}` |
| DELETE | `/reviews/{id}` | Usuario (autor) o Admin | Borrar reseña |

Producto:

```json
{
  "id": 12, "name": "Zapatilla Nube", "description": "Ligera", "price": 79.95,
  "category": "Sneakers", "brand": "Kora", "gender": "UNISEX",
  "images": ["http://localhost:8069/kora/fotos/45?v=20261204133022"],
  "sizes": [{ "sizeId": 3, "size": "40", "stock": 5 }]
}
```

Todas las fotos están guardadas en Odoo y las sirve Odoo: no se usa ningún servicio externo. Si en `POST`/`PUT` se envían URLs externas en `images`, Odoo descarga cada foto y la guarda (si una no se puede descargar responde `400`). Las fotos subidas (`/products/{id}/images`) se comprueban: solo imágenes, máximo 10 MB.

`gender`: `MEN`, `WOMEN`, `UNISEX` o `KIDS`. En `POST`/`PUT`, `sizes` es `[{size, stock}]` y sustituye las tallas existentes.

## Bolsa

La bolsa se identifica por un UUID. Puede ser de invitado o de usuario. Al añadir artículos **se reserva el stock**; caduca a los 30 minutos sin actividad y el stock vuelve.

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/bag/me` | Usuario | Bolsa activa del usuario (cuerpo vacío si no tiene) |
| POST | `/bag/me` | Usuario | Bolsa activa del usuario; la crea si no existe |
| POST | `/bag/guest` | Público | Nueva bolsa de invitado |
| GET | `/bag/{bagId}` | Público | Bolsa por UUID |
| POST | `/bag/items` | Público | Añadir `{bagId, productId, sizeId, quantity}` |
| PATCH | `/bag/items/{itemId}` | Público | Cambiar cantidad `{quantity}` |
| DELETE | `/bag/items/{itemId}` | Público | Quitar artículo. Si queda vacía, la bolsa caduca |

```json
{
  "id": "3f1c...", "status": "ACTIVE",
  "items": [{ "id": 4, "quantity": 2, "productId": 12, "productName": "Zapatilla Nube (40)",
              "productPrice": 79.95, "productImage": "https://...", "sizeId": 3, "size": "40" }]
}
```

La cantidad está limitada por el stock disponible. `status`: `ACTIVE`, `PAID`, `EXPIRED`.

## Pago y pedidos

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/checkout/create-payment-intent/{bagId}` | Usuario (dueño de la bolsa) | Crea o actualiza el pedido en Odoo y su pago en Stripe. Devuelve `{clientSecret, publishableKey, orderId, reference, amount}` |
| POST | `/payment/stripe/webhook` | Stripe (firma) | Webhook del módulo oficial de Stripe de Odoo: confirma el pago, el pedido y la factura |
| POST | `/stripe/webhook` | Stripe (firma) | Igual que el anterior (se mantiene por compatibilidad) |
| POST | `/orders/from-bag/{bagId}` | Usuario (dueño de la bolsa) | Devuelve el pedido ya pagado `{shippingAddress}` (opcional). Idempotente |
| GET | `/orders?year=` | Usuario | Pedidos pagados del usuario |
| GET | `/orders/{id}` | Usuario | Pedido propio. Incluye `reference` (la referencia de Odoo, `KOR-...`) |

Flujo (detalle en [11 - Stripe](11-stripe.md)):

1. `create-payment-intent`: Odoo crea el pedido `KOR-...` en estado presupuesto, una transacción de pago de Stripe y el PaymentIntent por el total del pedido (descuento incluido). Si se vuelve a llamar (por ejemplo tras aplicar un código), reutiliza el mismo pedido y el mismo PaymentIntent y ajusta el importe.
2. La web muestra el formulario de Stripe con `publishableKey` y `clientSecret`; el cliente paga.
3. Stripe avisa a Odoo por el webhook. Odoo comprueba firma, referencia e importe, confirma el pedido, crea la factura y registra el cobro.
4. `from-bag` devuelve el pedido. Si el webhook aún no ha llegado, Odoo consulta el pago a Stripe en ese momento. Si el pago no está completo: `402`.

Errores de `create-payment-intent`: `401` sin sesión (las bolsas de invitado deben iniciar sesión para pagar), `404` bolsa de otro usuario o inexistente, `400` bolsa pagada, vacía, caducada o total menor de 0,50 €, `503` Stripe no está activado en Odoo.

Los pedidos sin pagar (presupuestos) no aparecen en `/orders` ni en el panel de administración: se ven en Odoo en **Kora > Cobros > Pagos sin completar** y se cancelan solos al caducar la bolsa.

El pedido se numera `KOR-` + ID con 6 cifras (`KOR-000021`), igual en la web, los correos, la factura y Odoo.

```json
{
  "id": 21, "date": "2026-12-04T13:30:22", "total": 159.9, "status": "PENDING", "deliveryDays": 7,
  "items": [{ "id": 30, "productName": "Zapatilla Nube", "productImage": "https://...", "sizeName": "40",
              "quantity": 2, "unitPrice": 79.95, "subtotal": 159.9 }],
  "userName": "Ana", "userEmail": "ana@example.com", "userAddress": "Calle 1",
  "promoCode": "VERANO10", "promoDescription": "10%", "promoDiscountType": "PERCENTAGE",
  "promoDiscountValue": 10, "promoSaving": 17.77
}
```

Los campos `promo*` solo aparecen si el pedido tiene descuento.

`status`: `PENDING`, `SHIPPED`, `IN_TRANSIT`, `DELIVERED`.

## Favoritos

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/wishlist` | Usuario | `[{productId, name, price, category, image, addedAt}]` |
| POST | `/wishlist/{productId}` | Usuario | Añadir (si ya está, no duplica) |
| DELETE | `/wishlist/{productId}` | Usuario | Quitar |

## Promociones

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/promotions` | Admin | Lista |
| GET | `/api/promotions/{id}` | Admin | Detalle |
| POST | `/api/promotions` | Admin | Crear |
| PUT | `/api/promotions/{id}` | Admin | Modificar |
| DELETE | `/api/promotions/{id}` | Admin | Borrar |
| PATCH | `/api/promotions/{id}/toggle` | Admin | Activar / desactivar |
| POST | `/api/promotions/apply` | Público | Validar `{code, orderTotal}`. Con `bagId` además guarda el código en la bolsa y ajusta el cobro de Stripe |
| POST | `/api/promotions/remove` | Público | Quitar el código de la bolsa `{bagId}` |

```json
{
  "id": 2, "code": "VERANO", "description": "Rebajas", "discountType": "PERCENTAGE", "discountValue": 25,
  "minOrderAmount": 50, "maxUses": null, "currentUses": 0, "startDate": null, "endDate": null,
  "active": true, "applicableCategory": null, "valid": true
}
```

`discountType`: `PERCENTAGE` o `FIXED`. El código se guarda en mayúsculas y se busca sin distinguir mayúsculas. `apply` devuelve `{valid, code, description, discountType, discountValue, discount, newTotal}`. Al crear el pedido se suma un uso (`currentUses`).

Límite de intentos (`429`): login 10 cada 15 min, `check-email` 30 cada 15 min, envío de código 2FA 5 cada 15 min, verificación 10 cada 15 min y recuperar contraseña 5 por hora, por IP y por email. El código 2FA deja de valer tras 5 intentos fallidos.

## Administración

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/api/admin/verify` | Admin | Revalida la contraseña `{password}` → `{status: "ok"}` |
| POST | `/api/admin/promote` | Secreto | `{secret, email}` convierte un usuario en admin. Desactivado si `KORA_ADMIN_SETUP_SECRET` está vacío |
| GET | `/api/admin/users` | Admin | Usuarios de la tienda |
| GET | `/api/admin/orders` | Admin | Todos los pedidos |
| PATCH | `/api/admin/orders/{id}/status` | Admin | `{status}`. Envía correo al cliente |
| POST | `/api/admin/bulk-images/preview` | Admin | `[{productId, urls, replace}]` → resumen sin guardar |
| POST | `/api/admin/bulk-images` | Admin | Aplica las imágenes |

## Contacto

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/api/contact` | Público | `{name, email, subject, message}` → 201 |
| GET | `/api/admin/reports` | Admin | Mensajes recibidos |
| PATCH | `/api/admin/reports/{id}/status` | Admin | `{status}`: `PENDING`, `READ`, `REPLIED`, `CLOSED` |
| POST | `/api/admin/reports/{id}/reply` | Admin | `{reply}`. Envía la respuesta por correo y marca `REPLIED` |
| DELETE | `/api/admin/reports/{id}` | Admin | Borrar |

## Correos enviados

| Evento | Plantilla en Odoo |
|---|---|
| Código 2FA | Kora: código de verificación |
| Restablecer contraseña | Kora: restablecer contraseña |
| Contraseña cambiada | Kora: contraseña cambiada |
| Pedido creado | Kora: confirmación de pedido |
| Cambio de estado del pedido | Kora: estado del pedido |
| Respuesta a un mensaje de contacto | Kora: respuesta de contacto |

Se editan en Odoo: Ajustes > Técnico > Plantillas de correo (modo desarrollador).

## Utilidades

```bash
curl http://localhost:8069/api/v1/health
# {"status": "ok", "odoo_version": "19.0-..."}

curl http://localhost:8069/api/v1/me -H "Authorization: Bearer <API Key de Odoo>"
```

## API JSON-2 nativa de Odoo

Odoo 19 permite llamar a cualquier método de cualquier modelo con una API Key de un usuario interno:

```bash
curl -X POST http://localhost:8069/json/2/product.template/search_read \
  -H "Authorization: Bearer <API Key>" -H "Content-Type: application/json" \
  -d '{"domain": [["kora_published", "=", true]], "fields": ["name", "list_price"]}'
```

Útil para informes o integraciones internas. El frontend no la usa.

## Ejemplo completo

```bash
API=http://localhost:8069
TOKEN=$(curl -s -X POST $API/auth/login -H "Content-Type: application/json" \
  -d '{"email":"ana@example.com","password":"Secreta1!"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")

BAG=$(curl -s -X POST $API/bag/me -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

curl -s -X POST $API/bag/items -H "Content-Type: application/json" \
  -d "{\"bagId\":\"$BAG\",\"productId\":12,\"sizeId\":3,\"quantity\":1}"

curl -s -X POST $API/orders/from-bag/$BAG -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"shippingAddress":"Calle 1, Madrid"}'
```

Este ejemplo solo funciona en desarrollo con `KORA_ALLOW_UNPAID_ORDERS=1` (crea el pedido sin pagar). Normalmente `from-bag` responde `402` hasta que el pago se completa en Stripe.
