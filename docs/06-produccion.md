# 06 - Despliegue en producción

La configuración por defecto está pensada para desarrollo y pruebas. Antes de exponer Odoo a Internet aplica estos cambios.

## Requisitos del servidor

| Recurso | Mínimo | Recomendado |
|---|---|---|
| CPU | 2 vCPU | 4 vCPU |
| RAM | 4 GB | 8 GB |
| Disco | 40 GB SSD | 80 GB SSD |
| Sistema | Ubuntu 24.04 LTS o similar con Docker | |

## 1. Contraseñas y acceso

- Contraseñas largas y únicas en `.env`.
- Usuario de integración propio para la API, con los permisos justos.
- API Keys con fecha de caducidad y una por cada sistema que se conecte.
- No publiques el puerto de PostgreSQL (ya está así por defecto).

## 2. Publicar Odoo solo en local

Odoo debe quedar detrás de un proxy inverso con HTTPS. En `docker-compose.yml`, cambia el puerto del servicio `odoo` para que solo escuche en la máquina:

```yaml
    ports:
      - "127.0.0.1:${ODOO_PORT:-8069}:8069"
```

## 3. Proxy inverso con HTTPS (Nginx)

Instala Nginx y Certbot en el servidor y crea `/etc/nginx/sites-available/odoo`:

```nginx
upstream odoo {
    server 127.0.0.1:8069;
}

server {
    listen 80;
    server_name erp.tudominio.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name erp.tudominio.com;

    ssl_certificate     /etc/letsencrypt/live/erp.tudominio.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/erp.tudominio.com/privkey.pem;

    client_max_body_size 100m;
    proxy_read_timeout 720s;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Real-IP $remote_addr;

    location /websocket {
        proxy_pass http://odoo;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    location / {
        proxy_pass http://odoo;
    }

    gzip on;
    gzip_types text/css text/plain application/json application/javascript;
}
```

Actívalo y obtén el certificado:

```bash
sudo ln -s /etc/nginx/sites-available/odoo /etc/nginx/sites-enabled/
sudo certbot --nginx -d erp.tudominio.com
sudo systemctl reload nginx
```

En `config/odoo.conf`:

```ini
proxy_mode = True
```

## 4. Rendimiento con varios procesos

Con tráfico real conviene activar *workers*. Regla orientativa: `workers = (núcleos x 2) + 1`.

En `config/odoo.conf`:

```ini
workers = 5
max_cron_threads = 1
limit_memory_soft = 2147483648
limit_memory_hard = 2684354560
limit_time_cpu = 600
limit_time_real = 1200
```

Con `workers` mayor que 0, Odoo atiende el websocket en el puerto 8072. Publica ese puerto en local en `docker-compose.yml`:

```yaml
    ports:
      - "127.0.0.1:8069:8069"
      - "127.0.0.1:8072:8072"
```

Y en Nginx apunta `/websocket` a él:

```nginx
upstream odoochat {
    server 127.0.0.1:8072;
}

location /websocket {
    proxy_pass http://odoochat;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
}
```

## 5. Variables de la tienda

El módulo `kora_api` ya envía las cabeceras CORS para el origen de `KORA_FRONTEND_URL`. No añadas cabeceras CORS en Nginx o se duplicarán.

```dotenv
KORA_PUBLIC_URL=https://api.tudominio.com
KORA_FRONTEND_URL=https://tudominio.com
KORA_MAIL_FROM="KORA <koramailhelp@gmail.com>"
KORA_OAUTH_SECRET=<cadena larga aleatoria>
ODOO_PROXY_MODE=True
```

- `ODOO_PROXY_MODE=True`: con Nginx delante, para que Odoo vea la IP real del cliente. Sin esto el límite de intentos contaría a todos los clientes como una sola IP.

- `KORA_JWT_SECRET`: déjala vacía (se genera una) o pon una cadena aleatoria de 48+ caracteres. Cambiarla invalida todas las sesiones.
- `KORA_OAUTH_SECRET`: opcional. Si la defines, el frontend debe enviarla en la cabecera `X-Kora-OAuth-Secret` al llamar a `/auth/oauth-login`. Es una capa extra: Odoo ya comprueba siempre el token con Google o Facebook.
- `KORA_ADMIN_SETUP_SECRET`: déjala vacía salvo cuando necesites promover un administrador con `/api/admin/promote`.

## 6. Correo real

Con Gmail (`koramailhelp@gmail.com`, como Spring): activa la verificación en dos pasos en esa cuenta y crea una **contraseña de aplicación** (Cuenta de Google > Seguridad > Contraseñas de aplicaciones).

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=koramailhelp@gmail.com
SMTP_PASSWORD=<contraseña de aplicación>
SMTP_SSL=True
```

Gmail permite unos 500 envíos al día. Para más volumen, otro proveedor SMTP (Brevo, Mailgun, Amazon SES...):

```dotenv
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USER=<usuario>
SMTP_PASSWORD=<clave>
SMTP_SSL=True
```

Puedes quitar el servicio `mailpit` de `docker-compose.yml` (y de `depends_on`).

## 7. Stripe

Los cobros los gestiona el módulo oficial de Stripe de Odoo. Guía completa: [11 - Stripe](11-stripe.md).

1. Activa la cuenta de Stripe (datos fiscales y cuenta bancaria).
2. En Odoo, **Kora > Configuración > Stripe**: claves `pk_live_...` y `sk_live_...`, estado **Habilitado**, **Publicado** marcado. (También puedes ponerlas en `.env` como `STRIPE_PUBLISHABLE_KEY` y `STRIPE_SECRET_KEY` y hacer `docker compose up -d`.)
3. En el mismo formulario pulsa **Generar su webhook**: Odoo crea en Stripe el endpoint `https://api.tudominio.com/payment/stripe/webhook` y guarda su secreto. Para hacerlo a mano, mira [11 - Stripe](11-stripe.md), punto 4.
4. Haz una compra real pequeña y reembólsala desde Odoo.

Sin Stripe activo nadie puede pagar ni se crean pedidos. No definas `KORA_ALLOW_UNPAID_ORDERS` en producción.

## 7b. Login con Google y Facebook

Google ([console.cloud.google.com](https://console.cloud.google.com) > APIs y servicios > Credenciales > Crear ID de cliente OAuth > Aplicación web):

- Orígenes autorizados: `https://tudominio.com`
- URI de redirección: `https://tudominio.com/api/auth/callback/google`
- El ID va en la web (`GOOGLE_CLIENT_ID`, con su secreto `GOOGLE_CLIENT_SECRET`) y en Odoo (**Ajustes > Kora > Inicio de sesión con redes sociales** o `GOOGLE_CLIENT_ID` en `.env`).

Facebook ([developers.facebook.com](https://developers.facebook.com) > Mis apps > Crear app > Inicio de sesión con Facebook):

- URI de redirección OAuth válida: `https://tudominio.com/api/auth/callback/facebook`
- Permisos: `email` y `public_profile`. Pasa la app a modo **Activo** para que entre cualquier persona.
- El ID y la clave secreta van en la web (`FACEBOOK_CLIENT_ID`, `FACEBOOK_CLIENT_SECRET`) y en Odoo (**Ajustes > Kora** o `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`).

## 7c. Fotos

Las fotos de productos y de perfil se guardan en Odoo y entran en las copias de seguridad. No hace falta ningún servicio externo.

## 8. Copias de seguridad

- Programa `./scripts/backup.sh` a diario (ver [05-operacion.md](05-operacion.md)).
- Copia los backups fuera del servidor.
- Prueba una restauración en otro equipo al menos una vez al mes.

## Lista de comprobación final

- [ ] Contraseñas de `.env` cambiadas
- [ ] Odoo publicado solo en `127.0.0.1`
- [ ] HTTPS activo y `proxy_mode = True`
- [ ] `workers` configurados según el servidor
- [ ] Copias diarias automáticas y fuera del servidor
- [ ] `KORA_PUBLIC_URL` y `KORA_FRONTEND_URL` definidos
- [ ] Google y Facebook configurados en la web y en Odoo
- [ ] SMTP real configurado
- [ ] Stripe habilitado en Odoo con claves live y webhook creado
- [ ] `KORA_ALLOW_UNPAID_ORDERS` vacío
- [ ] `ODOO_PROXY_MODE=True`
- [ ] Datos de Spring importados ([12 - Migración](12-migracion-datos.md))
- [ ] Cortafuegos con solo los puertos 22, 80 y 443 abiertos
