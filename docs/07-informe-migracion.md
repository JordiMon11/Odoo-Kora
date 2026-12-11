# 07 - Informe de migración de la API REST de Kora a Odoo

| | |
|---|---|
| Fecha | 4 de diciembre de 2026 |
| Origen | Backend Spring Boot `KoraWeb/Kora` + frontend Next.js `KoraWeb/KoraFrontend` |
| Destino | Odoo 19 Community, módulo `kora_api` (versión 19.0.2.0.0) |
| Estado | API migrada al completo (58/58 operaciones). Pendiente: migración de datos y cambios menores en el frontend |

## 1. Resumen

El backend Spring Boot de Kora se ha sustituido por un módulo de Odoo que expone **exactamente las mismas rutas con el mismo JSON**. El frontend sigue funcionando cambiando solo la URL de la API.

Los datos dejan de estar en tablas propias de Spring y pasan a modelos de Odoo: los clientes son usuarios de Odoo, los productos son productos de Odoo con variantes por talla y los pedidos son pedidos de venta. Así se pueden gestionar desde la interfaz de Odoo (menú **Kora**) y aprovechar Ventas, Contactos y Correo.

Durante la migración se detectaron y corrigieron 11 errores del backend original, 3 de ellos de seguridad.

| Indicador | Valor |
|---|---|
| Operaciones REST en Spring | 58 |
| Operaciones migradas | 58 |
| Operaciones nuevas | 2 (`/api/v1/health`, `/api/v1/me`) |
| Errores de Spring corregidos | 11 |
| Pruebas automáticas | 38, todas correctas |

## 2. Cómo se obtuvieron las APIs

1. **Backend.** Se clonó `KoraWeb/Kora` y se leyeron los 14 controladores de `src/main/java/com/kora/backend/controller`, junto con sus servicios, DTO, mappers, entidades (`model/`) y la configuración de seguridad (`SecurityConfig.java`). De ahí sale, para cada operación: método, ruta, cuerpo, respuesta, códigos de error y quién puede llamarla.
2. **Frontend.** Se clonó `KoraWeb/KoraFrontend` y se revisaron todas las llamadas a la API: `src/api/*`, las rutas proxy de `src/app/api/*` y los componentes que llaman directamente. Esto confirma qué endpoints se usan, con qué datos, y qué campos de la respuesta se leen.
3. **Cruce.** Se compararon ambas listas para detectar rutas que el frontend llama y no existen, rutas que existen y nadie usa, y diferencias de formato.

### Inventario por controlador

| Controlador Spring | Base | Operaciones | Archivo Odoo |
|---|---|---|---|
| `AuthController` | `/auth` | 8 | `controllers/auth.py` |
| `TwoFactorController` | `/auth/2fa` | 3 (send, resend, verify) | `controllers/auth.py` |
| `UserController` | `/users` | 2 | `controllers/auth.py` |
| `ProductController` | `/products` | 8 | `controllers/products.py` |
| `ReviewController` | `/products/{id}/reviews`, `/reviews` | 3 | `controllers/products.py` |
| `BagController` | `/bag` | 7 | `controllers/bag.py` |
| `OrderController` | `/orders` | 3 | `controllers/orders.py` |
| `PaymentIntentController` | `/checkout` | 1 | `controllers/orders.py` |
| `StripeWebhookController` | `/stripe/webhook` | 1 | `controllers/orders.py` |
| `WishlistController` | `/wishlist` | 3 | `controllers/wishlist.py` |
| `PromotionController` | `/api/promotions` | 7 | `controllers/promotions.py` |
| `AdminController` | `/api/admin` | 5 | `controllers/admin.py` |
| `BulkImageController` | `/api/admin/bulk-images` | 2 | `controllers/admin.py` |
| `ContactReportController` | `/api/contact`, `/api/admin/reports` | 5 | `controllers/admin.py` |
| **Total** | | **58** | |

El detalle de cada ruta (cuerpo, respuesta, permisos) está en [03 - API REST](03-api-rest.md).

## 3. Cómo se guardan los datos en Odoo

Criterio: si Odoo ya tiene un modelo para ese concepto, se usa y se amplía con campos `kora_*`. Solo se crean modelos nuevos para lo que Odoo no cubre.

| Concepto | Spring (tabla) | Odoo (modelo) | Motivo |
|---|---|---|---|
| Cliente | `users` | `res.users` portal + `res.partner` | Usuario real de Odoo: contraseña gestionada por Odoo, contacto para pedidos y correos |
| Rol | `users.role` | `res.users.kora_role` (`user`/`admin`) | El rol de la tienda es independiente de los permisos internos de Odoo |
| Producto | `products` | `product.template` | Precio, descripción y categoría nativos; se ve en Ventas |
| Talla y stock | `sizes`, `product_sizes` | Atributo **Talla** + variante `product.product` con `kora_stock` | Cada talla es una variante vendible; el pedido apunta a la talla exacta |
| Imágenes | `product_images` | `kora.product.image` (campo imagen) | Desde la versión 4.0 todas las fotos se guardan en Odoo; las URLs externas se descargan |
| Bolsa | `bags`, `bag_items` | `kora.bag`, `kora.bag.line` | Es un carrito temporal con reserva de stock; no es un pedido |
| Pedido | `orders`, `order_items` | `sale.order`, `sale.order.line` | Pedido de venta confirmado; aparece en Ventas con cliente y líneas |
| Estado de envío | `orders.status` | `sale.order.kora_status` | Odoo no tiene estados de envío sin el módulo de Inventario |
| Favoritos | `wishlists` | `kora.wishlist` | |
| Reseñas | `reviews` | `kora.review` | |
| Promociones | `promotions` | `kora.promotion` | El programa de promociones de Odoo exige el módulo de TPV/eCommerce y otro flujo |
| Mensajes de contacto | `contact_reports` | `kora.contact.report` | |
| Código 2FA | `two_factor_codes` | `kora.two.factor.code` | |
| Token de contraseña | `password_reset_tokens` | `kora.password.reset.token` | |
| Correos | `EmailService` (HTML en Java) | 6 `mail.template` | Editables desde Odoo sin tocar código |
| Configuración | `application.yaml` | `.env` → `ir.config_parameter` `kora.*` | |

## 4. Cómo se aplica en Odoo

- **Rutas**: controladores HTTP de Odoo (`type="http"`, sin sesión, sin CSRF) envueltos por el decorador `kora_route`, que añade CORS, autenticación JWT, control de rol y conversión de errores a JSON con el mismo formato que Spring (`{status, error, message}`).
- **Autenticación**: JWT HS256 con los mismos claims y duración (24 h) que Spring. Las contraseñas las valida Odoo (`_check_credentials`), no el módulo.
- **Lógica de negocio**: en los modelos (`models/`), no en los controladores. Ejemplos: `kora.bag.kora_add_item` reserva stock con bloqueo de fila; `sale.order.kora_create_from_bag` crea y confirma el pedido de forma idempotente.
- **Tareas automáticas**: una tarea programada cada 10 minutos caduca bolsas y devuelve su stock.
- **Pagos**: llamadas directas a la API de Stripe (`tools/stripe.py`) y verificación de la firma del webhook.
- **Correo**: plantillas de Odoo enviadas por el servidor SMTP configurado; en desarrollo, Mailpit.
- **Arranque**: `docker compose up -d` instala/actualiza el módulo, copia la configuración del `.env` a Odoo, genera la clave JWT si no existe y fija la moneda a EUR.

## 5. Errores del backend Spring corregidos

| # | Problema en Spring | Efecto | Solución en Odoo |
|---|---|---|---|
| 1 | `POST /auth/oauth-login` acepta cualquier email sin comprobar nada | **Seguridad**: cualquiera podía obtener un token de cualquier usuario | Cabecera secreta opcional `X-Kora-OAuth-Secret` (`KORA_OAUTH_SECRET`) |
| 2 | `POST /orders/from-bag/{id}` no comprobaba que la bolsa fuera del usuario | **Seguridad**: un usuario podía convertir la bolsa de otro en pedido propio | Solo bolsas propias o de invitado (`404` si no) |
| 3 | `POST /orders/from-bag/{id}` no comprobaba el pago | **Seguridad**: pedidos sin pagar | Con Stripe activo se verifica el PaymentIntent (`402` si no está pagado) |
| 4 | El webhook y `from-bag` creaban cada uno un pedido | Pedidos duplicados | Un pedido por bolsa (restricción única `kora_bag_id`) |
| 5 | `POST /auth/change-password` | Siempre `500` (`ClassCastException`) | Funciona |
| 6 | Crear/editar producto ignoraba `brand` y `gender` | Datos perdidos | Se guardan |
| 7 | `GET /products?gender=&brand=` ignoraba los filtros | Devolvía todo | Filtra |
| 8 | `sendOrderStatusUpdateEmail` existía pero no se llamaba | El cliente no se enteraba del envío | Correo al cambiar el estado |
| 9 | Errores de negocio como `RuntimeException` | `500` en casos normales (stock, no encontrado...) | `400`, `404`, `409`, `410` según el caso |
| 10 | Nombre de usuario OAuth con `substring` fijo | `500` con nombres cortos | Generación segura y única |
| 11 | El stock se descontaba sin bloqueo | Venta de más con dos compras simultáneas | `SELECT ... FOR UPDATE` al reservar |

## 6. Qué falta y por qué

| Pendiente | Por qué no está hecho | Qué hay que hacer |
|---|---|---|
| **Migrar los datos** de producción (usuarios, productos, pedidos, reseñas...) | Hace falta acceso a la base de datos PostgreSQL de Spring, que no está en los repositorios | Script de importación desde un volcado de la BD. Se puede hacer como siguiente paso |
| **Contraseñas de los usuarios existentes** | Spring guarda hashes BCrypt y Odoo usa PBKDF2; no se pueden convertir | O se importa el hash y se añade verificación BCrypt al módulo, o se pide a los usuarios restablecer la contraseña |
| **Sesiones abiertas** | Los JWT de Spring se firmaron con otra clave | Los usuarios vuelven a iniciar sesión (una vez) |
| **Promociones en el pago** | En Spring tampoco: el descuento se calcula en `/apply` pero no se aplica al cobro ni se cuenta el uso (`currentUses`) | Decidir la regla y aplicarla en `create-payment-intent` y al crear el pedido |
| **Impuestos** | Spring cobraba el precio tal cual | Los pedidos se crean sin impuestos para mantener el mismo importe. Activarlos requiere decidir si los precios incluyen IVA |
| **Inventario de Odoo** | El stock por talla está en `kora_stock` (como en Spring) y no en el módulo Inventario | Opcional: pasar a `stock` para tener almacenes, albaranes y movimientos |
| **Facturación** | No existía en Spring | Opcional: instalar `account` y facturar los pedidos |
| **Ruta `/api/admin/productos/images?id=` del frontend** | El frontend la llama pero no existe ese archivo de ruta en Next.js (tampoco funcionaba con Spring) | Corregirlo en el frontend apuntando a `/api/admin/productos/{id}/images` |
| **Formulario de contacto del frontend** | La página usa `mailto:` y no llama a `/api/contact` | Cambiar la página para usar el endpoint (ya funciona en Odoo) |
| **Borrar reseña desde el frontend** | El frontend no tiene botón para `DELETE /reviews/{id}` | Opcional |

## 7. Cambios necesarios en el frontend

| Dónde | Cambio |
|---|---|
| `.env` del frontend | `NEXT_PUBLIC_API_URL` y `API_URL` = URL de Odoo |
| `src/app/api/auth/[...nextauth]/route.ts` | Enviar `X-Kora-OAuth-Secret` en la llamada a `/auth/oauth-login` (si se define `KORA_OAUTH_SECRET`) |
| `next.config.ts` | Añadir el host de Odoo a `images.remotePatterns` (imágenes subidas a Odoo) |
| Stripe | Webhook a `https://<odoo>/stripe/webhook` |

Nada más: rutas, cuerpos y respuestas son los mismos.

## 8. Verificación

- 38 pruebas automáticas (`./scripts/test.sh`) sobre una base de datos temporal: autenticación, catálogo, imágenes, reseñas, favoritos, bolsa y reserva de stock, caducidad, pedidos e idempotencia, permisos, promociones, administración, contacto, JWT y firma de Stripe.
- Prueba manual con `curl` de todos los endpoints y de los 6 correos en Mailpit.
- Instalación limpia en una base de datos nueva: arranca sin errores, moneda EUR, clave JWT generada.

## 9. Cómo explicarlo

> "He sacado la lista completa de endpoints leyendo los controladores del backend Spring y las llamadas del frontend. He reimplementado los 58 en un módulo de Odoo con las mismas rutas y el mismo JSON, así el frontend no cambia. Los datos están en modelos de Odoo: los clientes son usuarios portal, los productos son productos con variantes por talla y los pedidos son pedidos de venta confirmados. Lo que Odoo no tiene (bolsa con reserva de stock, favoritos, reseñas, promociones, 2FA) son modelos propios. Todo se gestiona desde el menú Kora de Odoo. Por el camino he corregido 11 fallos del backend original, tres de seguridad. Queda migrar los datos de producción."
