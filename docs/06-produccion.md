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

## 5. CORS para la API

Si un frontend en otro dominio debe llamar a la API, añade las cabeceras en Nginx solo para `/api/`:

```nginx
location /api/ {
    if ($request_method = OPTIONS) {
        add_header Access-Control-Allow-Origin "https://app.tudominio.com";
        add_header Access-Control-Allow-Methods "GET, POST, PUT, PATCH, DELETE, OPTIONS";
        add_header Access-Control-Allow-Headers "Authorization, Content-Type";
        return 204;
    }
    add_header Access-Control-Allow-Origin "https://app.tudominio.com" always;
    proxy_pass http://odoo;
}
```

Indica siempre el dominio concreto, nunca `*`.

## 6. Copias de seguridad

- Programa `./scripts/backup.sh` a diario (ver [05-operacion.md](05-operacion.md)).
- Copia los backups fuera del servidor.
- Prueba una restauración en otro equipo al menos una vez al mes.

## Lista de comprobación final

- [ ] Contraseñas de `.env` cambiadas
- [ ] Odoo publicado solo en `127.0.0.1`
- [ ] HTTPS activo y `proxy_mode = True`
- [ ] `workers` configurados según el servidor
- [ ] Copias diarias automáticas y fuera del servidor
- [ ] Usuario de integración con API Key propia
- [ ] Cortafuegos con solo los puertos 22, 80 y 443 abiertos
