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

Notas:

- `ODOO_ADMIN_PASSWORD` solo se aplica mientras `admin` tenga la contraseña por defecto. Si la cambias después desde Odoo, el arranque no la sobrescribe.
- `POSTGRES_USER` y `POSTGRES_PASSWORD` solo se aplican cuando el volumen de PostgreSQL se crea por primera vez. Para cambiarlos después hay que hacerlo dentro de PostgreSQL.
- Si cambias `ODOO_PORT`, la URL pasa a ser `http://localhost:<puerto>`.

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
| `odoo-data` | Adjuntos (filestore) y sesiones de Odoo |

Se conservan aunque ejecutes `docker compose down`. Solo `docker compose down -v` los borra.

## Modo desarrollo

Para que Odoo recargue el código Python automáticamente al guardar, añade al bloque del servicio `odoo` en `docker-compose.yml`:

```yaml
    command: ["server", "--dev=reload,xml"]
```

No lo uses en producción.
