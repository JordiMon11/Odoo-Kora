# 05 - Operación y mantenimiento

Todos los comandos se ejecutan desde la carpeta del proyecto. En Windows, usa Git Bash o WSL para los scripts `.sh`.

## Estado y logs

```bash
docker compose ps                 # Estado de los servicios
docker compose logs -f odoo       # Logs de Odoo en directo
docker compose logs odoo-init     # Logs de la última inicialización
docker compose logs -f db         # Logs de PostgreSQL
```

## Arrancar, parar y reiniciar

```bash
docker compose up -d              # Arrancar
docker compose restart odoo       # Reiniciar solo Odoo
docker compose down               # Parar (conserva los datos)
```

## Copias de seguridad

```bash
./scripts/backup.sh
```

Crea `backups/AAAA-MM-DD_HHMMSS/` con:

- `db.dump`: base de datos (formato comprimido de PostgreSQL).
- `filestore.tar.gz`: archivos adjuntos.

Ambos son necesarios para una restauración completa. La carpeta `backups/` no se sube a Git: copia las copias a otro lugar (disco externo, almacenamiento en la nube).

Para automatizarlo en Linux, añade al `crontab` (copia diaria a las 3:00):

```
0 3 * * * cd /ruta/a/Odoo-Kora && ./scripts/backup.sh >> backups/backup.log 2>&1
```

## Restaurar una copia

```bash
./scripts/restore.sh backups/2026-12-02_153947
```

Pide confirmación porque **sustituye la base de datos actual**.

## Actualizar módulos

Tras modificar modelos, vistas, permisos o datos de un módulo:

```bash
./scripts/update-module.sh kora_api
```

Varios a la vez: `./scripts/update-module.sh kora_api,sale_management`.

## Pruebas

```bash
./scripts/test.sh kora_api
```

Se ejecutan en una base de datos temporal (`<ODOO_DB>_test`) que se borra al terminar, así que no tocan tus datos. Busca al final de la salida:

```
0 failed, 0 error(s) of 54 tests
```

## Pagos con Stripe en local

```bash
./scripts/stripe-webhook.sh
```

Reenvía los eventos de Stripe a Odoo y guarda el secreto del webhook. Detalle en [11 - Stripe](11-stripe.md).

## Importar datos de Spring

```bash
./scripts/migrate-spring.sh
```

Lee la base de datos de Spring definida en `SPRING_DB_*`. Se puede repetir sin duplicar. Detalle en [12 - Migración de datos](12-migracion-datos.md).

## Correos

En desarrollo los correos van a Mailpit: **http://localhost:8025**. En Odoo, la cola de correos está en Ajustes > Técnico > Correos electrónicos (requiere modo desarrollador).

## Tareas programadas

| Tarea | Frecuencia | Qué hace |
|---|---|---|
| Kora: caducar bolsas | 10 minutos | Caduca bolsas activas vencidas, devuelve su stock y borra las caducadas hace más de 24 h |

## Consola de Odoo

Consola Python con acceso a todos los modelos (`env`):

```bash
./scripts/odoo-shell.sh
```

```python
>>> env["res.partner"].search_count([])
>>> env.ref("base.user_admin").name
>>> env.cr.commit()   # Necesario para guardar cambios
```

## Actualizar la versión de Odoo

Las imágenes `odoo:19.0` reciben correcciones periódicas. Para aplicarlas:

```bash
./scripts/backup.sh
docker compose pull
docker compose up -d
```

Cambiar de versión mayor (por ejemplo de 19 a 20) **no** es automático: requiere un proceso de migración de base de datos. No cambies `ODOO_VERSION` a otra versión mayor sobre una base de datos existente.

## Recuperar la contraseña de admin

```bash
./scripts/odoo-shell.sh
```

```python
>>> env.ref("base.user_admin").password = "nueva_password"
>>> env.cr.commit()
```

## Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `Falta POSTGRES_PASSWORD en .env` | No existe `.env` o falta la variable | `cp .env.example .env` y rellénalo |
| `port is already allocated` | El puerto 8069 está ocupado | Cambia `ODOO_PORT` en `.env` |
| `odoo` no arranca y `odoo-init` falla | Error al instalar un módulo | `docker compose logs odoo-init` y revisa el error |
| `bad interpreter` o `\r` en los scripts | Saltos de línea de Windows | `git config --global core.autocrlf input` y vuelve a clonar |
| `password authentication failed` | Cambiaste `POSTGRES_PASSWORD` después de crear la BD | Vuelve a la contraseña original o cámbiala dentro de PostgreSQL |
| La API responde `401` | Falta el token, está caducado (24 h) o se firmó con otra clave | Vuelve a hacer login |
| La API responde `403` en rutas de admin | El usuario no tiene **Rol Kora** = Administrador | Cámbialo en Kora > Clientes |
| El frontend da error de CORS | `KORA_FRONTEND_URL` no coincide con el origen del navegador | Ajusta la variable y `docker compose up -d` |
| No llegan correos | SMTP mal configurado | Mira Mailpit (desarrollo) o `docker compose logs odoo` |
| `/checkout/create-payment-intent` responde `503` | Falta `STRIPE_SECRET_KEY` | Defínela en `.env` |
| Los pedidos salen en USD | La compañía ya tenía apuntes contables al instalar | Cambia la moneda en Ajustes > Compañías |
| Los cambios en Python no se ven | Odoo no se ha reiniciado | `docker compose restart odoo` |
| Los cambios en modelos o vistas no se ven | El módulo no se ha actualizado | `./scripts/update-module.sh kora_api` |

## Empezar de cero

Borra todos los datos (irreversible) y vuelve a inicializar:

```bash
docker compose down -v
docker compose up -d
```
