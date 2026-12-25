# Odoo Kora

Backend de la tienda **Kora** sobre **Odoo 19 Community** y **PostgreSQL 17** en Docker.

El módulo `kora_api` sustituye al backend Spring Boot anterior con las mismas rutas y el mismo JSON: la web Next.js ([Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora)) habla con Odoo y se arranca con el mismo `docker compose`. Clientes, productos, tallas, pedidos, pagos, facturas y fotos se guardan en Odoo y se gestionan desde el menú **Kora**.

> **¿Nuevo en el proyecto?** Empieza por la [Documentación funcional](docs/funcional/DOCUMENTACION-FUNCIONAL.md): explica todo desde cero, sin conocimientos técnicos. También en Word: [DOCUMENTACION-FUNCIONAL.docx](docs/funcional/DOCUMENTACION-FUNCIONAL.docx).
>
> **¿Qué se ha hecho?** [Resumen del trabajo](docs/funcional/RESUMEN-DEL-TRABAJO.md) ([Word](docs/funcional/RESUMEN-DEL-TRABAJO.docx)).
>
> **¿Publicarla gratis?** [13 - Publicar KORA gratis](docs/13-publicar-gratis.md) (Oracle Cloud + DuckDNS).

---

## Estado y qué hay que hacer para que funcione

**Hecho (versión 4.3):** API completa de Spring en Odoo, compras y cobros con el módulo oficial de Stripe de Odoo (pedido, factura y cobro contable), fotos guardadas en Odoo, login con email + código, Google y Facebook comprobado por Odoo, correos con factura PDF, promociones, migración de datos desde Spring, toda la gestión en Odoo (la web no tiene panel `/admin`), la web adaptada y arrancando con el mismo Docker, y 59 pruebas automáticas.

**Pendiente para que la tienda funcione de verdad** (no es código: son cuentas y claves que tiene que crear el responsable):

| # | Qué hacer | Dónde se explica |
|---|---|---|
| 1 | Clonar **Odoo-Kora** y **[Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora)** en la misma carpeta, `cp .env.example .env`, cambiar contraseñas y `NEXTAUTH_SECRET`, y `docker compose up -d --build` (arranca Odoo y la web) | [Puesta en marcha, paso 1](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#1-arrancar-odoo-y-la-web) · [01 - Instalación](docs/01-instalacion.md) |
| 2 | Crear la cuenta de **Stripe** y poner sus claves en Odoo (Kora > Configuración > Stripe). Sin esto no se puede comprar | [Puesta en marcha, paso 2](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#2-stripe-cobrar-con-tarjeta) |
| 3 | Crear el ID de cliente de **Google** y ponerlo en la web y en Odoo (Ajustes > Kora) | [Paso 3](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#3-google-entrar-con-google) |
| 4 | Crear la app de **Facebook** y poner su ID y clave en la web y en Odoo | [Paso 4](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#4-facebook-entrar-con-facebook) |
| 5 | Configurar **Gmail** (contraseña de aplicación) para enviar correos reales | [Paso 5](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#5-gmail-enviar-los-correos) |
| 6 | Marcar en Odoo qué productos salen en la portada (pestaña Kora: **Publicado en la web** y **Destacado**) | [Puesta en marcha, paso 1](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#1-arrancar-odoo-y-la-web) |
| 7 | Pasar los **datos de Spring** a Odoo (`./scripts/migrate-spring.sh`) | [12 - Migración de datos](docs/12-migracion-datos.md) |
| 8 | Publicar en internet **gratis** (Oracle Cloud + DuckDNS + HTTPS), con `.env.production.example` y `deploy/nginx-kora.conf` | [13 - Publicar gratis](docs/13-publicar-gratis.md) · [06 - Publicar en internet](docs/06-produccion.md) |
| 9 | Hacer una compra de prueba (`4242 4242 4242 4242`) y comprobarla en Odoo | [Puesta en marcha, paso 6](docs/funcional/GUIA-PUESTA-EN-MARCHA.md#6-comprobar-que-todo-funciona) |

---

## Contenido

- [Estado y qué hay que hacer para que funcione](#estado-y-qué-hay-que-hacer-para-que-funcione)
- [Características](#características)
- [Requisitos](#requisitos)
- [Inicio rápido](#inicio-rápido)
- [Estructura del proyecto](#estructura-del-proyecto)
- [API REST](#api-rest)
- [Comandos habituales](#comandos-habituales)
- [Documentación](#documentación)

---

## Características

| Componente | Detalle |
|---|---|
| Odoo | 19.0 Community (imagen oficial `odoo:19.0`) |
| Base de datos | PostgreSQL 17 |
| Arranque | Automático: crea la BD, instala módulos e idioma, fija la contraseña de admin |
| Seguridad | Gestor de bases de datos desactivado, contraseñas en `.env` fuera de Git |
| API | Módulo `kora_api`: las rutas de Spring que usa la tienda, con JWT y el mismo JSON. La gestión (productos, pedidos, promociones, mensajes) se hace en Odoo |
| Pagos | Módulo oficial de Stripe de Odoo: cada compra es un pedido de Odoo con su transacción, factura y cobro contable |
| Correo | 6 correos con un diseño propio y común con el logo y los colores de la web, imágenes incrustadas en el correo, factura PDF adjunta y número `KOR-000012`; Mailpit en desarrollo |
| Seguridad de acceso | Límite de intentos en login, 2FA y recuperar contraseña; código 2FA anulado tras 5 fallos |
| Imágenes | Fotos de productos y de perfil guardadas y servidas por Odoo, sin servicios externos |
| Login social | Google y Facebook, con el token comprobado por Odoo |
| Migración | Importación desde la base de datos de Spring conservando IDs y contraseñas |
| Operación | Scripts de copia de seguridad, restauración, pruebas y actualización |

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows / macOS) o Docker Engine + Docker Compose v2 (Linux).
- Git.
- 4 GB de RAM libres recomendados.
- En Windows, los scripts `.sh` se ejecutan con **Git Bash** o **WSL**.

## Inicio rápido

```bash
git clone https://github.com/JordiMon11/Odoo-Kora.git
cd Odoo-Kora
cp .env.example .env
```

Edita `.env` y cambia las tres contraseñas (`POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD`, `ODOO_ADMIN_PASSWORD`), sin usar el carácter `$`. Después:

```bash
docker compose up -d
```

El primer arranque tarda 1-2 minutos. Cuando termine, abre **http://localhost:8069** y entra con:

- Usuario: `admin`
- Contraseña: la que pusiste en `ODOO_ADMIN_PASSWORD`

Comprueba la API:

```bash
curl http://localhost:8069/api/v1/health
curl http://localhost:8069/products
```

Los correos de desarrollo se ven en **http://localhost:8025** (Mailpit).

La guía detallada paso a paso está en [docs/01-instalacion.md](docs/01-instalacion.md).

## Estructura del proyecto

```
Odoo-Kora/
├── addons/                  Módulos propios de Odoo
│   └── kora_api/            API REST de Kora
│       ├── controllers/     Endpoints HTTP
│       ├── models/          Datos y reglas de negocio
│       ├── tools/           JWT, imágenes, OAuth y contraseñas BCrypt
│       ├── data/            Tallas, tareas programadas y correos
│       ├── report/          Factura PDF
│       ├── views/           Menú Kora en Odoo
│       └── tests/           Pruebas automáticas
├── config/
│   └── odoo.conf            Plantilla de configuración de Odoo
├── docker/
│   └── entrypoint.sh        Arranque e inicialización automática
├── docs/                    Documentación
├── frontend/                Parche para conectar la web Next.js a Odoo
├── scripts/                 Utilidades de operación
├── docker-compose.yml       Definición de servicios
└── .env.example             Variables de entorno de ejemplo
```

## API REST

Mismas rutas y JSON que el backend Spring. Autenticación con JWT: `Authorization: Bearer <token>` (se obtiene en `/auth/login`).

| Grupo | Rutas |
|---|---|
| Autenticación | `/auth/register`, `/auth/login`, `/auth/oauth-login`, `/auth/2fa/*`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password` |
| Perfil | `GET` / `PUT /users/me` |
| Catálogo | `/products`, `/products/{id}`, `/kora/fotos/{id}`, reseñas |
| Bolsa | `/bag/me`, `/bag/guest`, `/bag/{id}`, `/bag/items` |
| Pago y pedidos | `/checkout/create-payment-intent/{bagId}`, `/payment/stripe/webhook`, `/orders`, `/orders/from-bag/{bagId}` |
| Favoritos | `/wishlist` |
| Promociones | `/api/promotions/apply`, `/api/promotions/remove` |
| Contacto | `/api/contact` |
| Utilidades | `/api/v1/health`, `/api/v1/me` |

Referencia completa: [docs/03-api-rest.md](docs/03-api-rest.md).

## Comandos habituales

| Acción | Comando |
|---|---|
| Arrancar | `docker compose up -d` |
| Parar | `docker compose down` |
| Ver logs | `docker compose logs -f odoo` |
| Estado | `docker compose ps` |
| Actualizar un módulo | `./scripts/update-module.sh kora_api` |
| Ejecutar pruebas | `./scripts/test.sh kora_api` |
| Consola de Odoo | `./scripts/odoo-shell.sh` |
| Copia de seguridad | `./scripts/backup.sh` |
| Restaurar copia | `./scripts/restore.sh backups/<carpeta>` |
| Probar pagos Stripe en local | `./scripts/stripe-webhook.sh` |
| Importar datos de Spring | `./scripts/migrate-spring.sh` |

## Documentación

| Documento | Contenido |
|---|---|
| [01 - Instalación](docs/01-instalacion.md) | Guía paso a paso desde cero |
| [02 - Configuración](docs/02-configuracion.md) | Variables de entorno y `odoo.conf` |
| [03 - API REST](docs/03-api-rest.md) | Autenticación, endpoints y ejemplos |
| [04 - Migración de la API](docs/04-migracion-api.md) | Arquitectura del módulo, dónde se guarda cada dato y cómo ampliarlo |
| [05 - Operación](docs/05-operacion.md) | Copias, actualizaciones, logs y problemas comunes |
| [06 - Publicar en internet](docs/06-produccion.md) | Servidor con dominio propio, Nginx, HTTPS, correo, Stripe |
| [13 - Publicar gratis](docs/13-publicar-gratis.md) | Oracle Cloud Always Free + DuckDNS, o tu ordenador con Cloudflare Tunnel |
| [Resumen del trabajo](docs/funcional/RESUMEN-DEL-TRABAJO.md) | Todo lo hecho hasta ahora |
| [07 - Informe de migración](docs/07-informe-migracion.md) | Qué se migró desde Spring, qué se corrigió y qué falta |
| [08 - Plan de corrección](docs/08-plan-de-correccion.md) | Errores pendientes, mejoras, orden de trabajo y cómo se recogieron las API |
| [09 - Esquemas](docs/09-esquemas.md) | Arquitectura, modelo de datos, flujos de compra y autenticación, estados |
| [10 - Guía de aplicación](docs/10-guia-de-aplicacion.md) | Fases, opciones de cada decisión y cambios exactos en la web |
| [11 - Stripe](docs/11-stripe.md) | Cómo cobra Odoo con Stripe, seguridad, pruebas en local y producción |
| [12 - Migración de datos](docs/12-migracion-datos.md) | Pasar usuarios, productos, pedidos y contraseñas de Spring a Odoo |
| [Documentación funcional](docs/funcional/DOCUMENTACION-FUNCIONAL.md) | **Todo el proyecto explicado desde cero**, para personas sin conocimientos técnicos |
| [Document funcional](docs/funcional/DOCUMENT-FUNCIONAL.md) ([Word](docs/funcional/DOCUMENT-FUNCIONAL.docx)) | Document funcional del mòdul de Projecte (en català) |
| [Documento funcional](docs/funcional/DOCUMENTO-FUNCIONAL.md) ([Word](docs/funcional/DOCUMENTO-FUNCIONAL.docx)) | Documento funcional del módulo de Proyecto (en castellano) |
| [Guía de puesta en marcha](docs/funcional/GUIA-PUESTA-EN-MARCHA.md) | Pasos para conseguir las claves de Stripe, Google, Facebook y Gmail |
| [Web](frontend/README.md) | Dónde está la web (repositorio Frontend_Kora) y cómo se arranca junto a Odoo |

## Licencia

El módulo `kora_api` se distribuye bajo licencia LGPL-3, igual que Odoo Community.
