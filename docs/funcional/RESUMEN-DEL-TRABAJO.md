# KORA: resumen de todo el trabajo hecho

Este documento resume qué se ha hecho en el proyecto, por qué y dónde está cada cosa. Sirve para entender el estado actual sin leer el código.

| Dato | Valor |
|---|---|
| Autor | JordiMon11 |
| Repositorio de Odoo | [github.com/JordiMon11/Odoo-Kora](https://github.com/JordiMon11/Odoo-Kora), rama `main` |
| Repositorio de la web | [github.com/JordiMon11/Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora), rama `main` |
| Versión | 4.1 (diciembre de 2026) |
| Coste | 0 €: todo con software libre y servicios gratuitos |

En los dos repositorios solo existe la rama `main`, y todos los cambios de este trabajo están firmados por JordiMon11. En el historial de la web queda un commit antiguo de mayo de 2026 ("NavBar update") de un compañero, de antes de este trabajo.

---

## 1. Punto de partida

KORA es una tienda online de ropa y zapatillas. Al empezar estaba hecha así:

| Parte | Tecnología |
|---|---|
| Web | Next.js (React) |
| Servidor (backend) | Spring Boot (Java) con PostgreSQL |
| Fotos | Cloudinary (servicio externo) |
| Pagos | Stripe, llamado directamente desde Spring |
| Correos | Gmail desde Spring |

**Objetivo del trabajo:** sustituir el backend de Spring por **Odoo 19**, un ERP de código libre, para que toda la gestión de la tienda viva en Odoo:

- productos, tallas y stock;
- clientes;
- pedidos y facturas;
- cobros con Stripe;
- fotos;
- inicio de sesión con Google y Facebook.

La web sigue siendo la cara visible para los clientes y Odoo es el "cerebro" y el panel de gestión.

## 2. Cómo queda ahora

```
 Cliente (navegador)
        │  https://tienda
        ▼
 ┌──────────────────────┐      red interna      ┌─────────────────────────────┐
 │ Web (Next.js)        │ ───────────────────▶ │ Odoo 19 + módulo kora_api   │
 │ Frontend_Kora        │   /api/odoo/...       │ Odoo-Kora                   │
 │ solo pinta páginas   │                       │ productos, pedidos, pagos,  │
 └──────────────────────┘                       │ facturas, fotos, clientes   │
                                                └──────────────┬──────────────┘
                                                               │
                                           PostgreSQL 17 ◀─────┘
                                           Stripe, Gmail, Google, Facebook
```

- Todo arranca con un solo comando, `docker compose up -d --build`, desde la carpeta `Odoo-Kora`, con las dos carpetas una al lado de la otra.
- Hay **un solo archivo de configuración**, el `.env` de `Odoo-Kora`. Lo usan Odoo y la web.

---

## 3. Lo hecho en Odoo (repositorio Odoo-Kora)

### 3.1 Instalación automática con Docker

- Odoo 19 y PostgreSQL 17 en Docker.
- Al arrancar se crea la base de datos, se instala el módulo `kora_api` y el idioma español, se pone la contraseña del administrador y se aplica la configuración del `.env`.
- El gestor de bases de datos de Odoo está desactivado por seguridad.
- **Mailpit** recoge los correos de prueba en `http://localhost:8025`, para no enviarlos de verdad mientras se prueba.

### 3.2 El módulo `kora_api`: la API de la tienda

Es el módulo propio hecho para KORA. Reproduce las operaciones de Spring que usa la tienda, con las mismas direcciones y el mismo formato, más algunas nuevas. Las de administración ya no están: esa parte se hace en Odoo.

| Tema | Qué hace |
|---|---|
| Cuentas | Registro, inicio de sesión con código de 6 cifras por correo (2FA), recuperar y cambiar contraseña, perfil y foto |
| Google y Facebook | Odoo comprueba con Google o Facebook que el inicio de sesión es auténtico antes de dejar entrar |
| Catálogo | Productos con tallas (variantes de Odoo) y stock por talla, filtros por género, marca y categoría, productos **destacados**, más nuevos primero |
| Bolsa | Reserva el stock mientras el cliente compra y lo libera si la bolsa caduca |
| Pagos | Con el **módulo oficial de Stripe de Odoo**: cada compra crea un pedido `KOR-000012`, su factura y su cobro en la contabilidad |
| Pedidos | Estados de envío y referencia `KOR-...`, visible en la web |
| Reseñas, favoritos, promociones y contacto | Igual que en Spring. Las promociones se descuentan en el cobro de Stripe |
| Administración | **Toda en Odoo**: la web ya no tiene panel `/admin` (ver 3.3) |
| Correos | 6 correos con un **diseño profesional** propio, iconos (sin emojis) y la **factura en PDF** adjunta |
| Seguridad | Límite de intentos en el login, en el código y en la recuperación de contraseña; el código se anula tras 5 fallos |

### 3.3 Lo que se gestiona desde Odoo (menú Kora)

- **Productos:** pestaña **Kora** con:
  - fotos;
  - marca y género;
  - **Publicado en la web**;
  - **Destacado** (decide qué sale en la portada y en las colecciones).
  - tallas en la pestaña **Atributos y variantes** y su stock en **Stock por talla**.
- **Pedidos:** botones **Marcar enviado**, **Marcar en tránsito** y **Marcar entregado**; el cliente recibe un correo en cada cambio.
- **Mensajes de contacto:** se responden con el botón **Enviar respuesta**, que manda el correo al cliente.
- **Promociones, clientes (y su rol), reseñas, bolsas y favoritos.**
- **Cobros:** pagos de Stripe, facturas y pagos sin completar.
- **Configuración:** las claves de Stripe. En Ajustes > Kora: la web, el correo, Google y Facebook.

### 3.4 Fotos

Todas las fotos (de productos y de perfiles) se guardan **dentro de Odoo**, así que entran en las copias de seguridad. Cloudinary se dejó de usar, y las fotos antiguas se descargan a Odoo automáticamente.

### 3.5 Datos de la tienda antigua

- `scripts/migrate-spring.sh` copia los datos de la base de datos de Spring a Odoo:
  - conserva los números de cliente, producto y pedido;
  - conserva las contraseñas, que se convierten al formato de Odoo la primera vez que el cliente entra.
- Los datos de la versión local anterior (el `data.sql` de KoraLocal) también se importaron.

Más información en [12 - Migración de datos](../12-migracion-datos.md).

### 3.6 Pruebas

59 pruebas automáticas cubren login, catálogo, bolsa, promociones, pagos, pedidos, facturas, fotos, Google, Facebook, los botones de gestión de Odoo y la migración. Resultado: **59 de 59 correctas**. Se ejecutan con `./scripts/test.sh`.

---

## 4. Lo hecho en la web (repositorio Frontend_Kora)

### 4.1 Conectada a Odoo

La web dejó de hablar con Spring y ahora habla con Odoo. **No guarda ninguna clave secreta**: ni las de Stripe, ni las de Odoo.

### 4.2 Código ordenado, sin repeticiones y sin datos fijos

Se revisó todo el código:

| Antes | Ahora |
|---|---|
| Varias formas de llamar al servidor, algunas repetidas | **Un solo puente** con Odoo (`/api/odoo/...`), que solo deja pasar las rutas de la tienda |
| Llamadas al servidor repartidas por las páginas | Una carpeta `services/` con una función por operación |
| Números de producto escritos a mano en la portada | La portada y las colecciones muestran los productos **Destacados** de Odoo |
| Correo, redes sociales, IVA y textos mezclados en el código | Todo en `src/config/` (`site.ts`, `collections.ts`, `catalog.ts`, `orders.ts`) o en el `.env` |
| Páginas de colección copiadas cuatro veces | Un solo componente, `CollectionPage` |
| Rutas de la API duplicadas y archivos sin uso | Borrados |
| Panel `/admin` en la web que repetía lo que ya hace Odoo | **Quitado**: la gestión de la tienda se hace solo en Odoo |

### 4.3 Errores corregidos

- Con la sesión iniciada fallaba el pago y no aparecía el formulario de reseñas.
- "Recuérdame" no hacía nada.
- La foto de perfil no se cargaba.
- "Mis pedidos" mostraba la bolsa en vez de los pedidos.
- El buscador ignoraba los filtros de la dirección de la página.
- Las categorías "men" y "women" creaban categorías repetidas en Odoo.
- Faltaban imágenes de las colecciones y la imagen de reserva.
- La regla de contraseña de la web no coincidía con la de Odoo.
- El panel de administración no tenía marca ni género.

### 4.4 Comprobación

- **Código:** se comprobaron los tipos (`tsc`) y se construyó la web en modo producción, sin errores.
- **Prueba en navegador:** se hizo una prueba completa contra Odoo (registro, login con código, catálogo, bolsa, pedidos, administración). Salieron 22 de 23 comprobaciones correctas. La que falló fue la pantalla de pago, porque el entorno de pruebas no podía descargar la librería de Stripe; en un ordenador normal funciona.

---

## 5. Arrancar en tu ordenador

Pasos completos en la [Guía de puesta en marcha](GUIA-PUESTA-EN-MARCHA.md). En resumen:

1. Clona `Odoo-Kora` y `Frontend_Kora` en la misma carpeta.
2. En `Odoo-Kora`, copia `.env.example` a `.env` y rellénalo.
3. Arranca todo con `docker compose up -d --build`.
4. La web queda en `http://localhost:3000` y Odoo en `http://localhost:8069`.

## 6. Publicar en internet, gratis

Guía paso a paso: [13 - Publicar KORA gratis](../13-publicar-gratis.md).

| Pieza | Servicio gratuito |
|---|---|
| Servidor siempre encendido | Oracle Cloud "Always Free" (máquina ARM, 2 núcleos y 12 GB) o Azure for Students (crédito gratis sin tarjeta, máquina de 4 GB) |
| Dominio | DuckDNS (`tunombre.duckdns.org` y `api.tunombre.duckdns.org`) |
| HTTPS | Let's Encrypt con Nginx |
| Pagos | Stripe en modo de prueba |
| Correo | Gmail |

**Sin servidor (lo más fácil):** tu propio ordenador con **Tailscale Funnel**, que ya va incluido en el `docker compose` (perfil `publicar`). Es gratis, no pide tarjeta, la dirección es fija (`https://kora.tailXXXX.ts.net`) y lleva HTTPS. Solo funciona mientras el ordenador esté encendido. Si no, Cloudflare Tunnel, con dirección temporal.

Para un servidor con dominio de pago, la guía general es [06 - Publicar en internet](../06-produccion.md).

### Seguridad de la publicación

- Odoo y la web solo escuchan **dentro** del servidor. Desde internet se entra únicamente por Nginx con HTTPS.
- El gestor de bases de datos de Odoo está bloqueado.
- Contraseñas y claves solo en el `.env`, que **nunca** se sube a GitHub.

---

## 7. Documentación

| Documento | Para qué |
|---|---|
| [Documentación funcional](DOCUMENTACION-FUNCIONAL.md) | Explicación completa del proyecto, sin conocimientos técnicos |
| [Guía de puesta en marcha](GUIA-PUESTA-EN-MARCHA.md) | Arrancar en tu ordenador y conseguir las claves de Stripe, Google, Facebook y Gmail |
| Resumen del trabajo (este documento) | Qué se ha hecho |
| [01 - Instalación](../01-instalacion.md) y [02 - Configuración](../02-configuracion.md) | Detalles técnicos de Odoo |
| [03 - API REST](../03-api-rest.md) | Todas las operaciones de la API |
| [05 - Operación](../05-operacion.md) | Copias de seguridad, actualizar, problemas habituales |
| [06 - Publicar en internet](../06-produccion.md) | Servidor con dominio propio |
| [11 - Stripe](../11-stripe.md) | Pagos |
| [12 - Migración de datos](../12-migracion-datos.md) | Pasar los datos de Spring |
| [13 - Publicar KORA gratis](../13-publicar-gratis.md) | Oracle Cloud + DuckDNS |
| [CHANGELOG](../../CHANGELOG.md) | Lista de cambios por versión |
| [README de la web](https://github.com/JordiMon11/Frontend_Kora#readme) | Cómo está organizado el código de la web |

## 8. Limitaciones conocidas

| Tema | Detalle |
|---|---|
| Código de 6 cifras (2FA) | Viene del diseño de Spring: el servidor da la sesión antes de pedir el código, y es la web la que lo exige. Se podría mover a Odoo para que sea más seguro |
| Stripe | En modo de prueba: no cobra dinero real. Los cobros reales requieren activar la cuenta con datos fiscales |
| Oracle Cloud gratuito | Puede recuperar máquinas que pasen 7 días casi sin uso; avisa antes por correo |
| ESLint en la web | La configuración del revisor de estilo ya fallaba antes de este trabajo; no afecta al funcionamiento |
| Google y Facebook | Mientras sus apps estén en modo de prueba o desarrollo, solo entran las cuentas añadidas como probadoras |

## 9. Glosario

| Palabra | Significado |
|---|---|
| Odoo | Programa de gestión empresarial (ERP) de código libre |
| Módulo | Extensión de Odoo. `kora_api` es el de KORA |
| API | Forma en que la web pide y envía datos a Odoo |
| Docker | Programa que arranca Odoo, la base de datos y la web en "contenedores" ya preparados |
| `.env` | Archivo con la configuración y las claves; no se sube a GitHub |
| Nginx | Programa que recibe las visitas de internet y las pasa a la web o a Odoo |
| HTTPS | Conexión cifrada (el candado del navegador) |
| Webhook | Aviso automático que Stripe envía a Odoo cuando se paga |
| 2FA | Verificación en dos pasos: contraseña y código por correo |
