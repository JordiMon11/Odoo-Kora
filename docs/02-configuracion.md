# 02 - Configuración

La configuración se reparte en dos archivos:

| Archivo | Para qué | ¿Se sube a Git? |
|---|---|---|
| `.env` | Contraseñas, puertos, nombre de la BD, módulos | No |
| `config/odoo.conf` | Plantilla de opciones de Odoo | Sí |

Al arrancar, `docker/entrypoint.sh` genera el `odoo.conf` definitivo sustituyendo los valores `{{VARIABLE}}` de la plantilla por los del `.env`.

## Variables de entorno (`.env`)

| Variable | Por defecto | Descripción |
|---|---|---|
| `ODOO_VERSION` | `19.0` | Etiqueta de la imagen de Odoo |
| `POSTGRES_VERSION` | `17` | Etiqueta de la imagen de PostgreSQL |
| `ODOO_PORT` | `8069` | Puerto de tu máquina donde se publica Odoo |
| `POSTGRES_USER` | `odoo` | Usuario de PostgreSQL |
| `POSTGRES_PASSWORD` | obligatoria | Contraseña de PostgreSQL |
| `ODOO_DB` | `kora` | Nombre de la base de datos de Odoo |
| `ODOO_MASTER_PASSWORD` | obligatoria | Contraseña maestra de Odoo |
| `ODOO_ADMIN_PASSWORD` | obligatoria | Contraseña inicial del usuario `admin` |
| `ODOO_LANG` | `es_ES` | Idioma que se instala y se asigna a `admin` |
| `ODOO_MODULES` | `kora_api` | Módulos que se instalan al arrancar, separados por comas |
| `ODOO_UPDATE_MODULES` | `kora_api` | Módulos que se actualizan en cada arranque. Vacío para no actualizar |

### Variables de la tienda Kora

Se copian a los parámetros del sistema de Odoo (`ir.config_parameter`, claves `kora.*`) en cada arranque. Solo se escriben las que tienen valor: si una variable está vacía se respeta lo que se haya guardado en Odoo.

La mayoría también se pueden cambiar sin tocar el `.env`, desde Odoo: **Ajustes > Kora** (web, correo, Google y Facebook) y **Kora > Configuración > Stripe** (claves de pago).

![Ajustes de Kora en Odoo](img/odoo-ajustes-kora.png)

| Variable | Por defecto | Descripción |
|---|---|---|
| `KORA_PUBLIC_URL` | `http://localhost:8069` | URL pública de Odoo. Se usa en las URLs de las fotos de productos y de perfil, que sirve Odoo |
| `KORA_FRONTEND_URL` | `http://localhost:3000` | Origen permitido por CORS y base del enlace de restablecer contraseña |
| `KORA_JWT_SECRET` | generada | Clave de firma de los JWT. Si está vacía se genera una al instalar y se conserva en la BD |
| `KORA_MAIL_FROM` | `KORA <koramailhelp@gmail.com>` | Remitente de los correos. Ponlo entre comillas en `.env` por los signos `< >` |
| `KORA_HELP_EMAIL` | `koramailhelp@gmail.com` | Correo de ayuda del pie de los correos y de la factura |
| `KORA_COMPANY_NAME` | `KORA Fashion Store` | Razón social del emisor de las facturas |
| `KORA_COMPANY_VAT` | vacío | NIF del emisor. **Obligatorio en las facturas** |
| `KORA_COMPANY_STREET`, `KORA_COMPANY_ZIP`, `KORA_COMPANY_CITY` | vacío | Domicilio fiscal del emisor. **Obligatorio en las facturas** |
| `KORA_COMPANY_PHONE` | vacío | Teléfono (opcional) |
| `KORA_RATE_LIMIT` | `1` | Límite de intentos en login, 2FA y recuperar contraseña. `0` lo desactiva |
| `KORA_OAUTH_SECRET` | vacío | Opcional. Si se define, `/auth/oauth-login` exige además la cabecera `X-Kora-OAuth-Secret` con este valor |
| `GOOGLE_CLIENT_ID` | vacío | ID de cliente OAuth de Google (el mismo de la web). Odoo solo acepta tokens de Google emitidos para este cliente. Vacío: login con Google desactivado |
| `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` | vacío | ID y clave secreta de la app de Facebook (los mismos de la web). Vacío: login con Facebook desactivado |
| `STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY` | vacío | Claves de Stripe. Al arrancar se copian al **proveedor de pago Stripe de Odoo** y lo activan (en modo prueba con `pk_test/sk_test`, habilitado con `pk_live/sk_live`). Sin ellas no se puede pagar |
| `STRIPE_WEBHOOK_SECRET` | vacío | Secreto de firma del webhook de Odoo `/payment/stripe/webhook`. En local: `./scripts/stripe-webhook.sh` |
| `KORA_ALLOW_UNPAID_ORDERS` | vacío | **Solo desarrollo.** `1` permite crear pedidos sin cobrar cuando Stripe no está activo. Nunca en producción |
| `ODOO_PROXY_MODE` | `False` | `True` detrás de Nginx: Odoo lee la IP real del cliente (necesario para el límite de intentos) |
| `SPRING_DB_*` | ver `.env.example` | Base de datos de Spring para `./scripts/migrate-spring.sh` ([12 - Migración](12-migracion-datos.md)) |

Guía completa de Stripe: [11 - Stripe](11-stripe.md).

### Correo saliente

| Variable | Por defecto | Descripción |
|---|---|---|
| `SMTP_HOST` | `mailpit` | Servidor SMTP |
| `SMTP_PORT` | `1025` | Puerto SMTP |
| `SMTP_USER` / `SMTP_PASSWORD` | vacío | Credenciales SMTP |
| `SMTP_SSL` | `False` | `True` para SMTP con SSL/STARTTLS |
| `MAILPIT_PORT` | `8025` | Puerto de la bandeja de pruebas de Mailpit |

En desarrollo todos los correos (2FA, bienvenida de pedido, restablecer contraseña...) se quedan en Mailpit: **http://localhost:8025**. En producción apunta `SMTP_*` a un proveedor real (ver [06 - Producción](06-produccion.md)).

Notas:

- `ODOO_ADMIN_PASSWORD` solo se aplica mientras `admin` tenga la contraseña por defecto. Si la cambias después desde Odoo, el arranque no la sobrescribe.
- `POSTGRES_USER` y `POSTGRES_PASSWORD` solo se aplican cuando el volumen de PostgreSQL se crea por primera vez. Para cambiarlos después hay que hacerlo dentro de PostgreSQL.
- Si cambias `ODOO_PORT`, la URL pasa a ser `http://localhost:<puerto>`; actualiza también `KORA_PUBLIC_URL`.
- Ninguna contraseña o clave del `.env` puede contener `$`: Docker Compose lo interpreta como variable.

## Instalar más módulos al arrancar

Añádelos a `ODOO_MODULES`:

```dotenv
ODOO_MODULES=kora_api,sale_management,stock,account
```

Y reinicia:

```bash
docker compose up -d
```

`odoo-init` instala los que falten. Los que ya están instalados no se tocan.

## Opciones de `config/odoo.conf`

| Opción | Valor | Motivo |
|---|---|---|
| `addons_path` | `/mnt/extra-addons` | Carpeta `addons/` del proyecto |
| `data_dir` | `/var/lib/odoo` | Adjuntos y sesiones (volumen `odoo-data`) |
| `admin_passwd` | `{{ODOO_MASTER_PASSWORD}}` | Protege las operaciones de base de datos |
| `list_db` | `False` | Oculta el gestor de bases de datos de la web |
| `db_name` / `dbfilter` | `{{ODOO_DB}}` | Odoo trabaja siempre con una única BD |
| `workers` | `0` | Modo de un proceso, suficiente para desarrollo |
| `max_cron_threads` | `1` | Hilos para tareas programadas |
| `limit_time_cpu` / `limit_time_real` | `600` / `1200` | Margen para operaciones largas |
| `proxy_mode` | `False` | Poner a `True` detrás de Nginx o Traefik |
| `log_level` | `info` | Nivel de detalle de los logs |
| `smtp_*` | `{{SMTP_*}}` | Servidor de correo saliente |

Tras modificar `odoo.conf`:

```bash
docker compose restart odoo
```

Para añadir una variable nueva del `.env` a la plantilla:

1. Escribe `{{MI_VARIABLE}}` en `config/odoo.conf`.
2. Añade `MI_VARIABLE: ${MI_VARIABLE}` en el bloque `environment` de `docker-compose.yml`.
3. Define `MI_VARIABLE` en `.env`.

## Volúmenes

| Volumen | Contenido |
|---|---|
| `db-data` | Datos de PostgreSQL |
| `odoo-data` | Adjuntos (filestore), imágenes subidas y sesiones de Odoo |

Se conservan aunque ejecutes `docker compose down`. Solo `docker compose down -v` los borra.

## Modo desarrollo

Para que Odoo recargue el código Python automáticamente al guardar, añade al bloque del servicio `odoo` en `docker-compose.yml`:

```yaml
    command: ["server", "--dev=reload,xml"]
```

No lo uses en producción.
