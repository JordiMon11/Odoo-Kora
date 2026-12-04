# 01 - Instalación paso a paso

Esta guía lleva desde un equipo sin nada instalado hasta Odoo funcionando con la API de Kora.

## Paso 1. Instalar Docker

| Sistema | Qué instalar |
|---|---|
| Windows 10/11 | [Docker Desktop](https://www.docker.com/products/docker-desktop/). Durante la instalación deja marcada la opción **WSL 2**. |
| macOS | [Docker Desktop](https://www.docker.com/products/docker-desktop/) (elige Apple Silicon o Intel). |
| Linux | Docker Engine y el plugin Compose: [guía oficial](https://docs.docker.com/engine/install/). |

Abre Docker Desktop y espera a que indique que está en marcha. Comprueba en una terminal:

```bash
docker --version
docker compose version
```

Ambos comandos deben mostrar una versión. Si `docker compose` falla, actualiza Docker.

## Paso 2. Instalar Git

- Windows: [Git for Windows](https://git-scm.com/download/win). Incluye **Git Bash**, que se usa para los scripts.
- macOS: `xcode-select --install`.
- Linux: `sudo apt install git` (o el gestor de tu distribución).

## Paso 3. Descargar el proyecto

```bash
git clone https://github.com/JordiMon11/Odoo-Kora.git
cd Odoo-Kora
```

## Paso 4. Crear el archivo `.env`

```bash
cp .env.example .env
```

En Windows con PowerShell: `Copy-Item .env.example .env`.

Abre `.env` con un editor y cambia como mínimo estas tres líneas:

```dotenv
POSTGRES_PASSWORD=una_password_larga_para_la_bd
ODOO_MASTER_PASSWORD=otra_password_larga
ODOO_ADMIN_PASSWORD=la_password_con_la_que_entraras_a_odoo
```

Recomendaciones:

- Usa contraseñas distintas y de al menos 16 caracteres.
- Evita espacios y comillas.
- El archivo `.env` **no se sube a GitHub** (está en `.gitignore`).

## Paso 5. Arrancar

```bash
docker compose up -d
```

Qué ocurre en el primer arranque:

1. Se descarga la imagen de PostgreSQL y se crea su volumen de datos.
2. Se descarga la imagen de Odoo 19.
3. El servicio `odoo-init` crea la base de datos `kora`, instala el idioma español y el módulo `kora_api`, y aplica tu contraseña de admin.
4. Arranca el servicio `odoo`.

Puedes seguir el proceso con:

```bash
docker compose logs -f odoo-init odoo
```

Pulsa `Ctrl+C` para dejar de ver los logs (los servicios siguen funcionando).

## Paso 6. Comprobar que funciona

```bash
docker compose ps
```

Debes ver `db` y `odoo` con estado `Up (healthy)`. El servicio `odoo-init` aparece como terminado: es normal, solo se ejecuta al arrancar.

Prueba la API:

```bash
curl http://localhost:8069/api/v1/health
```

Respuesta esperada:

```json
{"status": "ok", "odoo_version": "19.0-..."}
```

## Paso 7. Entrar en Odoo

1. Abre **http://localhost:8069** en el navegador.
2. Usuario: `admin`.
3. Contraseña: el valor de `ODOO_ADMIN_PASSWORD`.

## Paso 8. Primeros ajustes recomendados

1. **Datos de la empresa**: Ajustes > Compañías > Actualizar información (nombre, logo, dirección, moneda).
2. **Correo del administrador**: haz clic en tu avatar > Mi perfil y añade tu email.
3. **Zona horaria**: en Mi perfil > Preferencias.
4. **Aplicaciones**: en el menú Aplicaciones instala lo que necesite Kora (Ventas, Inventario, Facturación...).

## Paso 9. Probar la API de la tienda

La tienda usa tokens JWT propios, igual que el backend Spring anterior. Registra un cliente y haz login:

```bash
curl -X POST http://localhost:8069/auth/register -H "Content-Type: application/json" \
  -d '{"name":"Ana","username":"ana","email":"ana@example.com","password":"Secreta1!"}'

curl -X POST http://localhost:8069/auth/login -H "Content-Type: application/json" \
  -d '{"email":"ana@example.com","password":"Secreta1!"}'
```

La respuesta trae `token`. Úsalo así:

```bash
curl http://localhost:8069/users/me -H "Authorization: Bearer EL_TOKEN"
```

Los correos que envía la tienda (código 2FA, confirmación de pedido...) se ven en **http://localhost:8025** (Mailpit).

Para que un usuario sea administrador de la tienda: Odoo > **Kora > Clientes** > abre el usuario > campo **Rol Kora** = Administrador.

Referencia de todos los endpoints: [03-api-rest.md](03-api-rest.md).

## Paso 10. Crear una API Key de Odoo (opcional)

Solo para `/api/v1/me` y la API JSON-2 nativa de Odoo. La tienda no la necesita.

1. Haz clic en tu avatar (arriba a la derecha) > **Mi perfil**.
2. Pestaña **Seguridad** > sección **Claves API** > botón **Add API Key** (en español de España este botón aún no está traducido).
3. Introduce tu contraseña, ponle un nombre (por ejemplo `kora-backend`) y elige la duración.
4. Copia la clave. **Solo se muestra una vez**.

Prueba la clave:

```bash
curl http://localhost:8069/api/v1/me -H "Authorization: Bearer TU_API_KEY"
```

Recomendación: crea un usuario específico para la integración (por ejemplo `api@kora`) con los permisos justos, y genera la API Key desde ese usuario en lugar de usar `admin`.

## Paso 11. Parar y volver a arrancar

```bash
docker compose down     # Para todo. Los datos se conservan.
docker compose up -d    # Vuelve a arrancar.
```

Para borrar **todo**, incluidos los datos (irreversible):

```bash
docker compose down -v
```

## Siguiente paso

- Configuración avanzada: [02-configuracion.md](02-configuracion.md)
- Uso de la API: [03-api-rest.md](03-api-rest.md)
- Cómo se migró el backend: [04-migracion-api.md](04-migracion-api.md)
- Informe de la migración: [07-informe-migracion.md](07-informe-migracion.md)
