# 10 - Guía de aplicación

Pasos para dejar Kora funcionando solo con Odoo, a partir del código actual de `KoraWeb/KoraFrontend` y del módulo `kora_api`. Cada paso indica las opciones, la recomendada, quién lo hace y cómo comprobarlo.

Esquemas: [09 - Esquemas](09-esquemas.md). Lista completa de problemas: [08 - Plan de corrección](08-plan-de-correccion.md).

## Estado

Las fases 1, 2, 3 y 4 están hechas con las opciones recomendadas (D1 A, D2 A, D3 A, D4 A, D5 A, D7 A, D9 A). Las fases 1-4 ya no requieren trabajo de código.

> **Versión 4.1.** La web ya está adaptada y vive en [Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora); se arranca junto a Odoo con `docker compose up -d --build` ([puesta en marcha](funcional/GUIA-PUESTA-EN-MARCHA.md#1-arrancar-odoo-y-la-web)). La fase 2 de esta guía queda como registro histórico.
>
> **Versión 4.0.** Después de esta guía se cambiaron tres cosas, y donde esta guía diga otra cosa manda lo nuevo:
> - **Pagos**: los gestiona el módulo oficial de Stripe de Odoo. Las claves van en Odoo (Kora > Configuración > Stripe) y el webhook es `/payment/stripe/webhook`. Ver [11 - Stripe](11-stripe.md).
> - **Fotos**: todas se guardan en Odoo. Ya no se usa Cloudinary (las opciones B y C de D5 quedan descartadas).
> - **Google y Facebook**: Odoo comprueba el token con Google o Facebook. `KORA_OAUTH_SECRET` pasa a ser opcional. Ver [Guía de puesta en marcha](funcional/GUIA-PUESTA-EN-MARCHA.md).

Pendiente:

- Fase 4: ejecutar `./scripts/migrate-spring.sh` con el volcado de Spring ([12 - Migración de datos](12-migracion-datos.md)).
- Fase 5: servidor, Gmail y Stripe con claves reales ([06](06-produccion.md), [11](11-stripe.md)).

## Decisiones

Marca una opción en cada fila antes de empezar la fase correspondiente.

| # | Decisión | Opciones | Recomendada | Fase |
|---|---|---|---|---|
| D1 | Factura PDF | A: diseño KORA en Odoo · B: PDF estándar de Odoo · C: sin PDF | **A** | 1 |
| D2 | Correo de envío | A: Gmail `koramailhelp@gmail.com` · B: Brevo u otro proveedor | **A** para empezar | 1 y 5 |
| D3 | Número de pedido | A: `KOR-000012` en todo · B: dejar `S00012` en Odoo | **A** | 1 |
| D4 | Formulario de contacto | A: formulario que guarda en Odoo · B: dejar `mailto` | **A** | 2 |
| D5 | Imágenes nuevas | A: guardarlas en Odoo · B: subirlas a Cloudinary desde la web · C: subirlas a Cloudinary desde Odoo | **A** | 2 |
| D6 | Datos actuales | A: script desde la BD de Spring · B: CSV e importación manual · C: empezar de cero | Depende de si hay clientes reales | 4 |
| D7 | Contraseñas actuales | A: aceptar BCrypt y convertir en el primer acceso · B: obligar a restablecer | **A** | 4 |
| D8 | Servidor | A: VPS · B: tu equipo + túnel (demo) · C: PaaS de pago | **A** producción, **B** presentación | 5 |
| D9 | Promociones en el cobro | A: aplicar descuento al pagar · B: dejarlo como ahora | **A** | 6 |

---

## Fase 1. Completar Odoo

Lo hago yo en el módulo `kora_api`. Tú solo eliges las opciones y lo compruebas.

### 1.1 Factura PDF en el correo de confirmación (D1)

| Opción | Qué es | A favor | En contra |
|---|---|---|---|
| **A** | Informe QWeb propio que reproduce la factura KORA de Spring (logo, colores, `KOR-000012`, líneas, total) | Igual que antes; también descargable desde Odoo | Más trabajo |
| B | El PDF de pedido que trae Odoo | Inmediato | Diseño genérico de Odoo |
| C | Sin PDF | Nada que hacer | Se pierde una función de Spring |

Comprobación: haz un pedido y abre el correo en Mailpit (`http://localhost:8025`); debe llevar `KOR-0000XX.pdf` adjunto.

### 1.2 Correo de ayuda (D2)

Cambios en el módulo: `koramailhelp@gmail.com` en el pie de las 6 plantillas.

Cambios en tu `.env`:

```dotenv
KORA_MAIL_FROM=KORA <koramailhelp@gmail.com>
```

Mientras estés en local deja `SMTP_HOST=mailpit`: los correos no salen a Internet. El SMTP real se configura en la fase 5.

### 1.3 Número de pedido (D3)

Tu web calcula el número como `KOR-` + id (`src/app/pedidos/[id]/page.tsx`, línea 75). Odoo pone `S00012`.

| Opción | Qué es |
|---|---|
| **A** | Odoo nombra los pedidos de la tienda `KOR-000012` (mismo id). Coinciden la web, los correos, el PDF y la pantalla de Odoo |
| B | Dejarlo como está. El cliente ve `KOR-` en la web y `S000` en el correo |

### 1.4 Límite de intentos del código 2FA

Sin opciones: el código se invalida tras 5 intentos fallidos. La web no cambia; recibe `401` igual que con un código erróneo.

### Cuando termine la fase 1

```bash
git pull
```
```bash
docker compose up -d
```
```bash
./scripts/test.sh
```

---

## Fase 2. Ajustar la web

Lo haces tú en `KoraFrontend`. Abajo tienes el cambio exacto de cada archivo.

### 2.1 Apuntar a Odoo

En el `.env.local` del frontend:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8069
API_URL=http://localhost:8069
```

En el `.env` de Odoo-Kora (ya es el valor por defecto):

```dotenv
KORA_FRONTEND_URL=http://localhost:3000
```

Si la web se abre en otra dirección o puerto, `KORA_FRONTEND_URL` debe ser exactamente esa dirección, o el navegador bloqueará las peticiones (CORS).

### 2.2 Permitir las imágenes de Odoo

`next.config.ts`, dentro de `remotePatterns`:

```ts
      {
        protocol: "http",
        hostname: "localhost",
        port: "8069",
      },
```

En producción se añade también el dominio de Odoo (`https`, `api.tudominio.com`).

### 2.3 Rutas de imágenes del panel de admin (fallo F3)

La ruta que existe es `/api/admin/productos?images=1&id=X` (`src/app/api/admin/productos/route.ts`). Tres llamadas usan otra que no existe:

| Archivo | Línea | Ahora | Cambiar por |
|---|---|---|---|
| `src/app/admin/productos/[id]/page.tsx` | 69 | `` `/api/admin/productos/images?id=${productId}` `` | `` `/api/admin/productos?images=1&id=${productId}` `` |
| `src/app/admin/productos/[id]/page.tsx` | 105 | `` `/api/admin/productos/images?id=${productId}` `` | `` `/api/admin/productos?images=1&id=${productId}` `` |
| `src/app/admin/fotos/page.tsx` | 85 | `` `/api/admin/productos/${entry.assignedProductId}/images` `` | `` `/api/admin/productos?images=1&id=${entry.assignedProductId}` `` |

Este fallo también existía con Spring: subir o quitar fotos desde el panel no funcionaba.

### 2.4 Secreto del login con Google y Facebook (fallo F5)

`src/app/api/auth/[...nextauth]/route.ts`, en el `fetch` a `/auth/oauth-login`:

```ts
              headers: {
                "Content-Type": "application/json",
                "X-Kora-OAuth-Secret": process.env.KORA_OAUTH_SECRET ?? "",
              },
```

Y el mismo valor en los dos lados:

| Dónde | Variable |
|---|---|
| `.env.local` del frontend | `KORA_OAUTH_SECRET=<cadena larga aleatoria>` |
| `.env` de Odoo-Kora | `KORA_OAUTH_SECRET=<la misma cadena>` |

Sin el prefijo `NEXT_PUBLIC_`: así solo lo ve el servidor de Next.js, nunca el navegador. Para generar la cadena:

```bash
openssl rand -hex 32
```

### 2.5 Formulario de contacto (D4)

| Opción | Qué es |
|---|---|
| **A** | Formulario (nombre, email, asunto, mensaje) en `src/app/footer/contactUs/page.tsx` que envía a `POST {API}/api/contact`. Los mensajes aparecen en Odoo (Kora > Mensajes de contacto) y en el panel de admin, y se responden por correo desde allí |
| B | Dejar el enlace `mailto:` actual. El panel de mensajes del admin seguirá vacío |

Si eliges A, te preparo el componente completo para pegarlo.

### 2.6 Imágenes nuevas (D5)

| Opción | Dónde quedan | Cambios | Nota |
|---|---|---|---|
| **A** | Odoo (`/web/image/...`) | Ninguno más | Entran en las copias de seguridad de Odoo |
| B | Cloudinary, subidas desde la web | El panel sube a Cloudinary como ya hace `src/app/profile/page.tsx` y guarda la URL con `PUT /products/{id}` | Sin cambios en Odoo; usa tu cuenta de Cloudinary |
| C | Cloudinary, subidas desde Odoo | Añadir claves de Cloudinary a Odoo | Igual que hacía Spring en producción |

Las imágenes que ya están en Cloudinary siguen funcionando con cualquier opción.

---

## Fase 3. Prueba completa en local

Lo hacemos juntos: arrancas Odoo y la web, y repasas esta lista. Si algo falla, me pasas el error o una captura.

```bash
docker compose up -d
```
```bash
npm run dev
```

| # | Prueba | Resultado esperado |
|---|---|---|
| 1 | Registrarse | Usuario creado; aparece en Odoo > Kora > Clientes |
| 2 | Iniciar sesión con 2FA | Código en Mailpit; entra |
| 3 | Login con Google | Entra; usuario creado en Odoo |
| 4 | En Odoo, poner **Rol Kora = Administrador** a tu usuario | Ves el panel de admin en la web |
| 5 | Crear un producto con tallas y fotos desde el panel | Aparece en la tienda con su stock |
| 6 | Añadir a la bolsa | El stock baja (Odoo > Kora > Stock por talla) |
| 7 | Dejar la bolsa 40 min sin tocar | La bolsa caduca y el stock vuelve (caduca a los 30 min; la tarea que lo aplica pasa cada 10) |
| 8 | Pagar con la tarjeta de prueba `4242 4242 4242 4242` (con Stripe en modo test) | Pedido creado, correo con factura |
| 9 | Ver "Mis pedidos" | Aparece con `KOR-0000XX` |
| 10 | Cambiar el estado desde el panel | Correo de cambio de estado |
| 11 | Favoritos, reseña, código de promoción | Funcionan |
| 12 | Olvidé mi contraseña | Correo con enlace; cambia la contraseña |

Para el punto 8, en el `.env` de Odoo-Kora (claves de **test** de tu panel de Stripe):

```dotenv
STRIPE_SECRET_KEY=sk_test_...
```

Sin clave, el pedido se crea sin pago (modo desarrollo).

---

## Fase 4. Datos actuales

### 4.1 Datos (D6)

| Opción | Cuándo | Cómo |
|---|---|---|
| A | Hay clientes y pedidos reales que conservar | Me pasas un volcado de la BD de Spring (`pg_dump`) y preparo un script que lo carga en Odoo |
| B | Pocos datos | Exportas productos a CSV y los importas desde Odoo (Ventas > Productos > Importar) |
| C | Proyecto académico o datos de prueba | Creas los productos desde el panel; los clientes se registran de nuevo |

Volcado para la opción A, en el servidor donde esté la BD de Spring:

```bash
pg_dump -Fc -U <usuario> -h <host> <basededatos> > kora-spring.dump
```

El volcado contiene datos personales y contraseñas cifradas: compártelo por un canal privado y no lo subas a GitHub.

### 4.2 Contraseñas (D7)

| Opción | Qué ve el cliente | Cómo funciona |
|---|---|---|
| **A** | Nada: entra con su contraseña de siempre | Se importa el hash BCrypt de Spring; en el primer login Odoo lo comprueba y lo cambia por su formato |
| B | Debe usar "Olvidé mi contraseña" | No se importan los hashes |

---

## Fase 5. Producción

### 5.1 Servidor (D8)

| Opción | Coste aproximado | Para qué | Nota |
|---|---|---|---|
| **A: VPS** (Hetzner, OVH, DigitalOcean) | 5-10 €/mes | Tienda real | Guía en [06 - Producción](06-produccion.md) |
| **B: tu equipo + túnel** (Cloudflare Tunnel, ngrok) | Gratis | Presentaciones y demos | Solo funciona con tu equipo encendido |
| C: PaaS de pago (Railway, Render con disco) | 10-25 €/mes | Si no quieres administrar un servidor | Necesita disco persistente y PostgreSQL |

Los alojamientos gratuitos donde estaba la web no sirven para Odoo: se apagan por inactividad, borran el disco o tienen poca memoria. La web Next.js puede seguir en Vercel.

### 5.2 Correo real (D2)

Gmail con `koramailhelp@gmail.com`:

1. Activa la verificación en dos pasos en esa cuenta de Google.
2. Crea una **contraseña de aplicación** (Cuenta de Google > Seguridad > Contraseñas de aplicaciones).
3. En el `.env` del servidor:

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=koramailhelp@gmail.com
SMTP_PASSWORD=<contraseña de aplicación>
SMTP_SSL=True
```

Gmail limita unos 500 envíos al día. Si la tienda crece, cambia a Brevo o similar (opción B).

### 5.3 Stripe

1. En Odoo, Kora > Configuración > Stripe: claves `pk_live_...` y `sk_live_...`, estado Habilitado.
2. Botón **Generar su webhook** (crea `https://api.tudominio.com/payment/stripe/webhook`).
3. Compra de prueba y reembolso ([11 - Stripe](11-stripe.md)).

### 5.4 Variables del servidor

```dotenv
KORA_PUBLIC_URL=https://api.tudominio.com
KORA_FRONTEND_URL=https://tudominio.com
KORA_OAUTH_SECRET=<la misma que en Vercel>
```

Y en Vercel: `NEXT_PUBLIC_API_URL` y `API_URL` = `https://api.tudominio.com`.

---

## Fase 6. Mejoras

| Mejora | Opciones | Recomendada |
|---|---|---|
| Promociones en el cobro (D9) | A: guardar el código en la bolsa, descontarlo en el PaymentIntent y en el pedido, sumar el uso al pagar · B: dejarlo como ahora | A |
| Límite de peticiones en login y 2FA | A: en Nginx (`limit_req`) · B: en el módulo | A en producción |
| Impuestos | A: precios con IVA incluido · B: sin impuestos como ahora | Según tu caso |
| Inventario de Odoo | A: pasar el stock al módulo Inventario · B: mantener `kora_stock` | B mientras no haya almacén |
| Facturación oficial | Instalar Contabilidad y facturar los pedidos | Si vas a vender de verdad |

---

## Cómo trabajamos

1. Me dices qué opción eliges en cada decisión de la fase.
2. Hago la parte de Odoo, la pruebo y la subo a `main`.
3. Tú haces `git pull` y `docker compose up -d`, aplicas los cambios de la web y lo compruebas.
4. Me cuentas el resultado y pasamos a la siguiente fase.
