# 06 - Publicar KORA en internet

Cómo dejar la tienda en un servidor para que entre cualquiera, con dominio propio y HTTPS.

Cómo queda:

| Dirección | Qué es | Detrás |
|---|---|---|
| `https://tudominio.com` | La tienda | La web (Next.js), puerto 3000 del servidor |
| `https://api.tudominio.com` | Odoo: API, fotos, webhook de Stripe y panel de Odoo (`/web`) | Odoo, puerto 8069 del servidor |

Desde internet solo se entra por Nginx con HTTPS. Odoo, la web y PostgreSQL escuchan únicamente dentro del servidor (`KORA_BIND_IP=127.0.0.1`).

## Requisitos

| Recurso | Mínimo | Recomendado |
|---|---|---|
| CPU | 2 vCPU | 4 vCPU |
| RAM | 4 GB | 8 GB |
| Disco | 40 GB SSD | 80 GB SSD |
| Sistema | Ubuntu 24.04 LTS | |

También necesitas un **dominio** (por ejemplo `tudominio.com`).

## 1. Dominio

En el panel de tu proveedor del dominio, crea tres registros **A** con la IP pública del servidor:

| Nombre | Tipo | Valor |
|---|---|---|
| `@` (el dominio solo) | A | IP del servidor |
| `www` | A | IP del servidor |
| `api` | A | IP del servidor |

Pueden tardar desde unos minutos hasta unas horas en funcionar.

## 2. Preparar el servidor

Entra por SSH y ejecuta:

```bash
sudo apt update && sudo apt upgrade -y
```
```bash
curl -fsSL https://get.docker.com | sudo sh
```
```bash
sudo apt install -y git nginx certbot python3-certbot-nginx
```
```bash
sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable
```

El cortafuegos deja abiertos solo los puertos 22 (SSH), 80 y 443. Ojo: los puertos que publica Docker se saltan `ufw`. Por eso el `docker-compose.yml` publica todo en `127.0.0.1` y no hay que cambiarlo.

## 3. Bajar los dos repositorios

Uno al lado del otro:

```bash
mkdir -p ~/kora && cd ~/kora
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

## 4. El archivo `.env` de producción

```bash
cp .env.production.example .env
```
```bash
nano .env
```

Rellena todo lo que pone `<...>`. El archivo explica cada línea. Lo importante:

| Variable | Qué poner |
|---|---|
| `POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD` | Nuevas, con `openssl rand -hex 32`. **No** las de tu ordenador |
| `ODOO_ADMIN_PASSWORD` | Una contraseña larga para entrar en el panel de Odoo |
| `ODOO_PROXY_MODE` | `True` |
| `KORA_PUBLIC_URL` | `https://api.tudominio.com` |
| `KORA_FRONTEND_URL` | `https://tudominio.com` |
| `KORA_SITE_DOMAIN` | `tudominio.com` (sale en las facturas) |
| `NEXTAUTH_SECRET`, `KORA_OAUTH_SECRET` | Nuevas, con `openssl rand -hex 32` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` | Las de Google y Facebook (punto 8) |
| `SMTP_*` | Gmail con contraseña de aplicación (punto 7) |
| `KORA_ALLOW_UNPAID_ORDERS` | **Vacío** |
| `KORA_BIND_IP` | `127.0.0.1` |

Reglas: sin espacios alrededor del `=`, sin el carácter `$` y cada variable una sola vez. `POSTGRES_PASSWORD` no se puede cambiar después del primer arranque.

El `.env` no se sube nunca a GitHub. Guarda una copia en un sitio seguro, como un gestor de contraseñas.

## 5. Arrancar

```bash
sudo docker compose up -d --build
```
```bash
sudo docker compose ps
```

Tienen que salir `odoo` (*healthy*) y `web` en marcha. Comprobación dentro del servidor:

```bash
curl -s http://127.0.0.1:8069/web/health && curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000
```

Tiene que responder `{"status": "pass"}` y `200`.

## 6. Nginx y HTTPS

El archivo [`deploy/nginx-kora.conf`](../deploy/nginx-kora.conf) ya tiene la tienda y Odoo. Cambia `tudominio.com` por tu dominio y actívalo:

```bash
sudo cp deploy/nginx-kora.conf /etc/nginx/sites-available/kora
```
```bash
sudo sed -i 's/tudominio.com/TU-DOMINIO/g' /etc/nginx/sites-available/kora
```
```bash
sudo ln -s /etc/nginx/sites-available/kora /etc/nginx/sites-enabled/kora && sudo rm -f /etc/nginx/sites-enabled/default
```
```bash
sudo nginx -t && sudo systemctl reload nginx
```

Certificados HTTPS gratuitos. Certbot los renueva solo y añade la redirección de `http` a `https`:

```bash
sudo certbot --nginx -d TU-DOMINIO -d www.TU-DOMINIO -d api.TU-DOMINIO
```

Abre `https://TU-DOMINIO` (la tienda) y `https://api.TU-DOMINIO/web` (Odoo, usuario `admin`).

Notas:

- El gestor de bases de datos de Odoo (`/web/database`) está bloqueado en Nginx y desactivado en Odoo (`list_db = False`).
- No añadas cabeceras CORS en Nginx: Odoo ya las envía para `KORA_FRONTEND_URL`.

## 7. Correo real

En la cuenta `koramailhelp@gmail.com`:

1. Activa la verificación en dos pasos.
2. Crea una **contraseña de aplicación** en [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. Ponla en el `.env`:

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=koramailhelp@gmail.com
SMTP_PASSWORD=<contraseña de aplicación>
SMTP_SSL=True
```

Gmail permite unos 500 envíos al día. Para más, usa Brevo, Mailgun o Amazon SES con sus datos SMTP.

Mailpit sigue en marcha, pero solo dentro del servidor y sin recibir nada.

## 8. Google y Facebook

En las mismas apps que usas en local, añade las direcciones del dominio. Puedes dejar también las de `localhost`.

**Google**: [console.cloud.google.com](https://console.cloud.google.com) > APIs y servicios > Credenciales > tu ID de cliente.

- Orígenes autorizados de JavaScript: `https://tudominio.com`
- URIs de redireccionamiento autorizados: `https://tudominio.com/api/auth/callback/google`
- Pantalla de consentimiento: **Publicar app**, para que entre cualquiera y no solo los usuarios de prueba.

**Facebook**: [developers.facebook.com](https://developers.facebook.com) > tu app.

- Inicio de sesión con Facebook > Configuración > URI de redireccionamiento de OAuth válidos: `https://tudominio.com/api/auth/callback/facebook`
- Configuración de la app > Básica: URL de la política de privacidad `https://tudominio.com/footer/privacy` y dominio de la app `tudominio.com`.
- Cambia la app a modo **Activo**.

Después de cambiar el `.env`, aplica los cambios con `sudo docker compose up -d`.

## 9. Stripe con cobros reales

Guía completa: [11 - Stripe](11-stripe.md).

1. Activa la cuenta de Stripe (datos fiscales y cuenta bancaria).
2. En Odoo (`https://api.tudominio.com/web`), **Kora > Configuración > Stripe**:
   - claves `pk_live_...` y `sk_live_...`;
   - estado **Habilitado** y **Publicado** marcado.
3. En el mismo formulario, pulsa **Generar su webhook**. Odoo crea en Stripe el aviso `https://api.tudominio.com/payment/stripe/webhook` y guarda su secreto.
4. Haz una compra real pequeña y reembólsala desde Odoo.

## 10. Datos y fotos

- Para llevar los productos y clientes que tienes en tu ordenador, haz una copia con `./scripts/backup.sh` y restáurala en el servidor ([05 - Operación](05-operacion.md)). Para la base de datos de Spring, usa [12 - Migración de datos](12-migracion-datos.md).
- Las fotos se guardan en Odoo y entran en las copias de seguridad.

## 11. Copias de seguridad

Programa una copia diaria. Primero mira la ruta completa de la carpeta:

```bash
cd ~/kora/Odoo-Kora && pwd
```

Abre el programador de tareas del administrador (usa Docker, por eso va con `sudo`):

```bash
sudo crontab -e
```

y añade esta línea, cambiando `/home/USUARIO/kora/Odoo-Kora` por la ruta que te ha salido:

```
30 3 * * * cd /home/USUARIO/kora/Odoo-Kora && mkdir -p backups && ./scripts/backup.sh >> backups/backup.log 2>&1
```

Copia la carpeta `backups/` fuera del servidor y prueba a restaurar una copia de vez en cuando.

## 12. Actualizar la tienda

Cuando haya cambios en GitHub:

```bash
cd ~/kora/Frontend_Kora && git pull
```
```bash
cd ~/kora/Odoo-Kora && git pull && sudo docker compose up -d --build
```

## Rendimiento (opcional, con mucho tráfico)

En `config/odoo.conf` sube `workers`. Regla orientativa: `(núcleos x 2) + 1`.

```ini
workers = 5
max_cron_threads = 1
limit_memory_soft = 2147483648
limit_memory_hard = 2684354560
```

Con `workers` mayor que 0, Odoo atiende el websocket en el puerto 8072. Hay que hacer dos cambios más:

- En `docker-compose.yml`, servicio `odoo`, añade al puerto que ya hay:

```yaml
      - "127.0.0.1:8072:8072"
```

- En Nginx, apunta `location /websocket` a `http://127.0.0.1:8072`.

## Lista de comprobación final

- [ ] Dominio con registros `@`, `www` y `api` apuntando al servidor
- [ ] `.env` creado desde `.env.production.example` con contraseñas nuevas
- [ ] `ODOO_PROXY_MODE=True` y `KORA_BIND_IP=127.0.0.1`
- [ ] `KORA_PUBLIC_URL=https://api.tudominio.com` y `KORA_FRONTEND_URL=https://tudominio.com`
- [ ] Nginx con `deploy/nginx-kora.conf` y certificados de Certbot
- [ ] Cortafuegos con solo 22, 80 y 443
- [ ] Gmail (o SMTP) real configurado
- [ ] Google y Facebook con las direcciones `https://` y publicados
- [ ] Stripe con claves live y webhook generado
- [ ] `KORA_ALLOW_UNPAID_ORDERS` vacío
- [ ] Productos publicados y destacados en Odoo
- [ ] Copias diarias programadas y guardadas fuera del servidor
- [ ] Compra real de prueba hecha y reembolsada
