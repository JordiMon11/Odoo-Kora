# KORA: guía de puesta en marcha

Pasos para conseguir las claves que necesita la tienda y dónde ponerlas. Está pensada para alguien que no lo ha hecho nunca. Las pantallas de Stripe, Google y Facebook cambian de vez en cuando: si un botón no se llama exactamente igual, busca el más parecido.

Explicación general del proyecto: [Documentación funcional](DOCUMENTACION-FUNCIONAL.md).

| Paso | Qué consigues | Tiempo aproximado |
|---|---|---|
| [1. Arrancar Odoo](#1-arrancar-odoo-y-la-web) | La tienda funcionando en tu ordenador | 15 min |
| [2. Stripe](#2-stripe-cobrar-con-tarjeta) | Poder cobrar | 15 min |
| [3. Google](#3-google-entrar-con-google) | Botón "Continuar con Google" | 15 min |
| [4. Facebook](#4-facebook-entrar-con-facebook) | Botón "Continuar con Facebook" | 20 min |
| [5. Gmail](#5-gmail-enviar-los-correos) | Correos reales a los clientes | 10 min |
| [6. Comprobar](#6-comprobar-que-todo-funciona) | Saber que todo está bien | 10 min |

Dónde va cada clave (resumen):

Con Docker, Odoo y la web leen el **mismo archivo `.env`** de la carpeta `Odoo-Kora`. Lo que pongas ahí lo usan los dos. Las claves de Odoo también se pueden escribir dentro de Odoo (si la variable del `.env` está vacía, se respeta lo guardado en Odoo).

| Clave | Variable en `.env` | O dentro de Odoo |
|---|---|---|
| Stripe publicable `pk_...` | `STRIPE_PUBLISHABLE_KEY` | Kora > Configuración > Stripe |
| Stripe secreta `sk_...` | `STRIPE_SECRET_KEY` | Kora > Configuración > Stripe |
| Stripe webhook `whsec_...` | `STRIPE_WEBHOOK_SECRET` | Kora > Configuración > Stripe |
| Google ID de cliente | `GOOGLE_CLIENT_ID` (la web lo necesita aquí) | Ajustes > Kora > Inicio de sesión con redes sociales |
| Google secreto de cliente | `GOOGLE_CLIENT_SECRET` (solo la web) | No hace falta |
| Facebook ID de la app | `FACEBOOK_APP_ID` (la web lo necesita aquí) | Ajustes > Kora > Inicio de sesión con redes sociales |
| Facebook clave secreta | `FACEBOOK_APP_SECRET` (la web lo necesita aquí) | Ajustes > Kora > Inicio de sesión con redes sociales |
| Clave de sesión de la web | `NEXTAUTH_SECRET` | No hace falta |
| Gmail contraseña de aplicación | `SMTP_PASSWORD` | No hace falta |

Después de cambiar el `.env`, aplica los cambios con `docker compose up -d` (y `docker compose up -d --build` si cambias `KORA_PUBLIC_URL`, porque la web la guarda al construirse).

**Nunca compartas las claves secretas** (por chat, correo o subiéndolas a GitHub). Si se filtra una, se puede anular y crear otra en la misma pantalla donde se creó.

---

## 1. Arrancar Odoo y la web

Necesitas [Docker Desktop](https://www.docker.com/products/docker-desktop/) y [Git](https://git-scm.com/). No hace falta instalar Node.js: la web se construye dentro de Docker.

Los dos repositorios tienen que estar **uno al lado del otro**, en la misma carpeta:

```
mi-carpeta/
  Odoo-Kora/       <- Odoo (este repositorio)
  Frontend_Kora/   <- la web
```

```bash
git clone https://github.com/JordiMon11/Odoo-Kora.git
```
```bash
git clone https://github.com/JordiMon11/Frontend_Kora.git
```
```bash
cd Odoo-Kora
```
```bash
cp .env.example .env
```

Abre `.env` con un editor de texto y:

- cambia las tres contraseñas (`POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD`, `ODOO_ADMIN_PASSWORD`). No uses el carácter `$`;
- rellena `NEXTAUTH_SECRET` con una cadena aleatoria larga. Para generarla: `openssl rand -hex 32`.

Luego, desde la carpeta `Odoo-Kora`:

```bash
docker compose up -d --build
```

La primera vez tarda varios minutos (descarga Odoo y construye la web). Después:

- Odoo: `http://localhost:8069`. Usuario `admin` y la contraseña de `ODOO_ADMIN_PASSWORD`.
- La web: `http://localhost:3000`.
- Correos de prueba (Mailpit): `http://localhost:8025`.

Si solo quieres Odoo, deja vacío `COMPOSE_PROFILES=` en el `.env`. Más detalle: [01 - Instalación](../01-instalacion.md).

**Qué productos salen en la portada:** en Odoo, en la ficha del producto, pestaña **Kora**, marca **Publicado en la web** y **Destacado**. Los destacados salen primero en la portada y en las colecciones (Hombre, Mujer, Kids, Sneakers); detrás van los más nuevos. Las colecciones se basan en el campo **Género** y en la **categoría** del producto (por ejemplo, la categoría `Sneakers`).

**Publicar en internet:** esto es para tu ordenador. Para el servidor con dominio y HTTPS se usa otro `.env` (`.env.production.example`) y Nginx: sigue [06 - Publicar KORA en internet](../06-produccion.md).

**Actualizar cuando haya cambios:** en las dos carpetas, `git pull`, y luego, desde `Odoo-Kora`, `docker compose up -d --build` y `docker compose restart odoo`. El primero actualiza la base de datos y la web; el segundo reinicia Odoo para que cargue el código nuevo (si no, salen errores como «field is undefined»).

---

## 2. Stripe: cobrar con tarjeta

### 2.1 Crear la cuenta

1. Entra en [dashboard.stripe.com/register](https://dashboard.stripe.com/register) y crea la cuenta con el correo de la tienda.
2. Al entrar, comprueba que arriba aparece **Modo de prueba** (o "Test mode") activado. En este modo no se mueve dinero real.

### 2.2 Copiar las claves

1. En Stripe ve a **Desarrolladores > Claves de API** ([enlace directo](https://dashboard.stripe.com/test/apikeys)).
2. Verás dos claves:
   - **Clave publicable**: empieza por `pk_test_`.
   - **Clave secreta**: empieza por `sk_test_`. Pulsa "Mostrar" para verla.

### 2.3 Ponerlas en Odoo

1. En Odoo: **Kora > Configuración > Stripe**.
2. Pestaña **Credenciales**: pega la clave publicable y la secreta.
3. Arriba, **Estado** = *Modo de prueba*.
4. Marca **Publicado** (o pulsa el botón de publicar).
5. Guarda.

En **Kora > Configuración > Ajustes**, apartado Pagos, debe aparecer Stripe como activo.

### 2.4 El webhook (aviso de pago)

El webhook es el aviso que Stripe envía a Odoo cuando alguien paga. Sin él, los pagos funcionan igualmente si el cliente vuelve a la web después de pagar, pero con él los pedidos se confirman aunque el cliente cierre la página.

- **En tu ordenador** (Odoo no es accesible desde Internet): ejecuta, en la carpeta `Odoo-Kora`:

  ```bash
  ./scripts/stripe-webhook.sh
  ```

  La primera vez te pedirá que abras un enlace para conectar con tu cuenta de Stripe. Deja el servicio en marcha mientras pruebas.

- **En el servidor real** (Odoo en `https://api.tudominio.com`): en Kora > Configuración > Stripe pulsa **Generar su webhook**. Odoo lo crea en Stripe solo.

### 2.5 Probar un pago

En la web, compra algo y paga con la tarjeta de prueba:

| Dato | Valor |
|---|---|
| Número | `4242 4242 4242 4242` |
| Fecha | Cualquier fecha futura (por ejemplo `12/30`) |
| CVC | Cualquier número de 3 cifras |
| Código postal | Cualquiera |

Después mira en Odoo: **Kora > Cobros > Pagos de Stripe** (debe estar *Confirmado*), **Kora > Cobros > Facturas** (*Pagado*) y **Kora > Pedidos**. El correo de confirmación lo verás en Mailpit: `http://localhost:8025`.

### 2.6 Pasar a cobros reales

1. En Stripe, **Activar cuenta**: datos de la empresa, DNI/CIF y cuenta bancaria.
2. Desactiva el modo de prueba y copia las claves **live** (`pk_live_...`, `sk_live_...`).
3. En Odoo, pégalas en lugar de las de prueba y pon **Estado** = *Habilitado*.
4. Pulsa **Generar su webhook** otra vez (los webhooks de prueba y los reales son distintos).
5. Haz una compra pequeña real y reembólsala desde Kora > Cobros > Pagos de Stripe > **Reembolsar**.

---

## 3. Google: entrar con Google

### 3.1 Crear el proyecto

1. Entra en [console.cloud.google.com](https://console.cloud.google.com) con la cuenta de Google de la tienda.
2. Arriba, en el selector de proyectos, **Proyecto nuevo**. Nombre: `KORA`. Crear.

### 3.2 Pantalla de consentimiento

Es la pantalla que ve el cliente cuando elige su cuenta de Google.

1. Menú > **APIs y servicios > Pantalla de consentimiento de OAuth** (puede llamarse "Google Auth Platform > Branding").
2. Tipo de usuario: **Externo**.
3. Nombre de la aplicación: `KORA`. Correo de asistencia: el de la tienda. Logo (opcional).
4. Permisos (scopes): `email`, `profile` y `openid`.
5. Guarda. Mientras esté "En pruebas", solo pueden entrar las cuentas que añadas en **Usuarios de prueba**. Para abrirlo a todos, pulsa **Publicar aplicación**.

### 3.3 Crear el ID de cliente

1. **APIs y servicios > Credenciales > Crear credenciales > ID de cliente de OAuth**.
2. Tipo: **Aplicación web**. Nombre: `KORA web`.
3. **Orígenes de JavaScript autorizados**:
   - `http://localhost:3000`
   - `https://tudominio.com` (cuando tengas el dominio)
4. **URIs de redirección autorizados**:
   - `http://localhost:3000/api/auth/callback/google`
   - `https://tudominio.com/api/auth/callback/google`
5. Crear. Google muestra el **ID de cliente** (termina en `.apps.googleusercontent.com`) y el **Secreto de cliente**.

### 3.4 Ponerlo en la web y en Odoo

| Dónde | Qué |
|---|---|
| `.env` de `Odoo-Kora` | `GOOGLE_CLIENT_ID=<ID de cliente>` y `GOOGLE_CLIENT_SECRET=<secreto>` |
| Odoo, Ajustes > Kora > Inicio de sesión con redes sociales | **ID de cliente de Google** = el mismo ID |

El ID tiene que ser **exactamente el mismo** en los dos sitios: Odoo solo acepta logins hechos para ese ID. Si lo pones en el `.env`, Odoo también lo coge de ahí. Aplica el cambio con `docker compose up -d`.

---

## 4. Facebook: entrar con Facebook

### 4.1 Crear la app

1. Entra en [developers.facebook.com](https://developers.facebook.com) con una cuenta de Facebook y regístrate como desarrollador si te lo pide.
2. **Mis apps > Crear app**.
3. Caso de uso: **Autenticar y solicitar datos a los usuarios con el inicio de sesión con Facebook**.
4. Nombre: `KORA`. Correo de contacto: el de la tienda. Crear.

### 4.2 Configurar el inicio de sesión

1. En la app, **Casos de uso > Inicio de sesión con Facebook > Personalizar**.
2. Permisos: añade **email** (y `public_profile`, que suele venir por defecto).
3. **Configuración** del inicio de sesión: en **URI de redireccionamiento de OAuth válidos** añade:
   - `http://localhost:3000/api/auth/callback/facebook`
   - `https://tudominio.com/api/auth/callback/facebook`
4. Guarda.

### 4.3 Copiar el ID y la clave

**Configuración de la app > Básica**:

- **Identificador de la app** (un número).
- **Clave secreta de la app**: pulsa "Mostrar".

En esa misma pantalla rellena también la **URL de la política de privacidad** (por ejemplo `https://tudominio.com/footer/privacy`): Facebook la exige para publicar la app.

### 4.4 Ponerlo en la web y en Odoo

| Dónde | Qué |
|---|---|
| `.env` de `Odoo-Kora` | `FACEBOOK_APP_ID=<identificador>` y `FACEBOOK_APP_SECRET=<clave secreta>` |
| Odoo, Ajustes > Kora > Inicio de sesión con redes sociales | **ID de la app de Facebook** y **Clave secreta de la app de Facebook**: los mismos |

### 4.5 Publicar la app

Mientras la app esté en modo **Desarrollo**, solo pueden entrar las personas añadidas en **Roles de la app**. Para que entre cualquiera, cambia el modo a **Activo** (o "Publicar"). Facebook puede pedir verificar la empresa.

---

## 5. Gmail: enviar los correos

En desarrollo los correos se quedan en Mailpit. Para enviarlos de verdad con la cuenta `koramailhelp@gmail.com`:

1. Entra en esa cuenta de Google > [Seguridad](https://myaccount.google.com/security).
2. Activa la **Verificación en dos pasos** si no lo está.
3. Busca **Contraseñas de aplicaciones** ([enlace directo](https://myaccount.google.com/apppasswords)). Nombre: `Odoo KORA`. Crear.
4. Google muestra una contraseña de 16 letras. Cópiala (sin espacios).
5. En el `.env` de Odoo:

   ```dotenv
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=koramailhelp@gmail.com
   SMTP_PASSWORD=<contraseña de 16 letras>
   SMTP_SSL=True
   ```

6. Aplica los cambios:

   ```bash
   docker compose up -d
   ```

Gmail permite unos 500 correos al día. Si la tienda envía más, usa un proveedor de correo como Brevo o Amazon SES ([06 - Producción](../06-produccion.md)).

---

## 6. Comprobar que todo funciona

| Comprobación | Cómo | Resultado esperado |
|---|---|---|
| Odoo arranca | Abrir `http://localhost:8069` | Pantalla de login de Odoo |
| La web ve los productos | Abrir `http://localhost:3000` | Portada con los productos destacados y sus fotos |
| Login con email | Registrarse y entrar | Llega el código de 6 cifras (Mailpit o Gmail) |
| Login con Google | Botón "Continuar con Google" | Entra y aparece la foto de Google en el perfil |
| Login con Facebook | Botón "Continuar con Facebook" | Igual |
| Pago | Comprar con `4242 4242 4242 4242` | Página "Pedido confirmado" y correo con la factura |
| Pedido en Odoo | Kora > Pedidos | Aparece el pedido `KOR-...` |
| Cobro en Odoo | Kora > Cobros > Pagos de Stripe | Transacción *Confirmada* |
| Factura en Odoo | Kora > Cobros > Facturas | Factura *Pagada* |
| Pago en Stripe | Panel de Stripe > Pagos | Pago con la descripción `KOR-...` |
| Mis pedidos | En la web, menú de usuario > Pedidos | Aparece el pedido con su referencia `KOR-...` |

### Si algo falla

| Mensaje o síntoma | Causa probable | Solución |
|---|---|---|
| "Stripe no está activado en Odoo" | Faltan las claves o el estado está desactivado | Paso 2.3 |
| Al pagar, la web lleva al login | Hay que iniciar sesión para pagar | Inicia sesión; la bolsa se conserva |
| Google dice `redirect_uri_mismatch` | La URI de redirección no está dada de alta | Paso 3.3, punto 4. Debe coincidir exactamente (con `http` o `https` y el puerto) |
| Google dice "acceso bloqueado: app en pruebas" | La app de Google no está publicada | Añade tu cuenta como usuario de prueba o publica la app (paso 3.2) |
| Facebook dice "URL bloqueada" | Falta la URI de redireccionamiento | Paso 4.2, punto 3 |
| Facebook: "app no disponible" | La app está en modo Desarrollo | Paso 4.5 |
| Tras elegir la cuenta, la web vuelve al login sin entrar | El ID de la web y el de Odoo no coinciden, o falta en Odoo | Pasos 3.4 y 4.4 |
| No llegan los correos | Contraseña de aplicación incorrecta | Paso 5. Mira los errores con `docker compose logs odoo` |
| La web no arranca: `KORA_WEB_DIR` o carpeta no encontrada | Falta la carpeta `Frontend_Kora` al lado de `Odoo-Kora` | Paso 1: clona los dos repositorios en la misma carpeta |
| La portada sale vacía | No hay productos publicados | En Odoo, pestaña Kora del producto: **Publicado en la web** (y **Destacado** para la portada) |
| La web dice error 502 al cargar datos | Odoo no está en marcha | `docker compose ps` y `docker compose logs odoo` |
| El pago se hace pero el pedido no aparece | Falta el webhook y el cliente cerró la página | Paso 2.4. El pedido está en Kora > Cobros > Pagos sin completar |

Más problemas y soluciones: [05 - Operación](../05-operacion.md) y [11 - Stripe](../11-stripe.md).
