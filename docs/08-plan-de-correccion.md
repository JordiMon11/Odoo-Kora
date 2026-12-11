# 08 - Plan de corrección y mejoras

| | |
|---|---|
| Fecha | 4 de diciembre de 2026 |
| Alcance | Backend Odoo (`kora_api`), frontend Next.js (`KoraWeb/KoraFrontend`) y puesta en producción |
| Complementa a | [07 - Informe de migración](07-informe-migracion.md) |

> **Estado (11/12/2026, versión 4.0):** todos los puntos de código de este plan están hechos. Además, las compras pasan por Odoo con su módulo oficial de Stripe, las fotos se guardan en Odoo (sin Cloudinary) y el login con Google y Facebook lo comprueba Odoo. Queda la puesta en marcha: claves reales, servidor y migración de datos ([Documentación funcional](funcional/DOCUMENTACION-FUNCIONAL.md), apartado "Qué falta").

## 1. Resumen

La API está migrada y probada contra una instalación real de Odoo, pero **todavía no está lista para sustituir a Spring en producción**. Faltan tres bloques:

1. **Funciones de Spring que no se migraron**: la factura en PDF y el correo de ayuda.
2. **Pruebas de punta a punta**: el frontend real contra Odoo y Stripe con claves de prueba.
3. **Puesta en marcha**: migración de datos, contraseñas y un servidor donde alojar Odoo.

Prioridades:

| Prioridad | Significado |
|---|---|
| **P1 - Bloqueante** | Sin esto no se puede pasar a producción |
| **P2 - Alta** | Fallo visible para el cliente o riesgo de seguridad |
| **P3 - Media** | Mejora funcional o de mantenimiento |
| **P4 - Baja** | Opcional |

## Estado a 11 de diciembre de 2026

| Tarea | Estado | Dónde |
|---|---|---|
| O1 Factura PDF | Hecho | `report/kora_invoice.xml`, adjunta en el correo de confirmación |
| O2 Correo de ayuda | Hecho | `KORA_MAIL_FROM`, `KORA_HELP_EMAIL`, pie de todas las plantillas |
| O3 Número `KOR-000012` | Hecho | `sale_order.py` |
| O4 Intentos del 2FA | Hecho | 5 fallos anulan el código |
| O5 Límite de peticiones | Hecho | `kora.rate.limit`, `KORA_RATE_LIMIT` |
| O6 Promociones en el cobro | Hecho | Bolsa, PaymentIntent, línea de descuento, `currentUses` |
| O7, O8 Cloudinary | Sustituido (4.0) | Ya no se usa Cloudinary: todas las fotos se guardan en Odoo |
| O9 `check-email` | Aceptado | Necesario para la web; limitado por O5 |
| O10 Impuestos | Sin cambios | Precios con IVA incluido, como Spring; la factura desglosa el 21 % |
| O11 Inventario | Sin cambios | Se mantiene el stock por talla de Spring |
| F1-F7 Frontend | Hecho | `frontend/kora-frontend-odoo.patch` (falta aplicarlo en el repositorio de la web) |
| P2, P3, P7 Datos, contraseñas, imágenes | Hecho | `scripts/migrate-spring.sh`, [12 - Migración de datos](12-migracion-datos.md) (falta el volcado real) |
| P4 Prueba completa | Hecho en local | Web + Odoo + correos; Stripe sin claves reales |
| P1, P5, P6 Servidor, Stripe live, Gmail | Pendiente | Necesitan cuentas y claves: [06 - Producción](06-produccion.md), [11 - Stripe](11-stripe.md) |

## 2. Lista de tareas

### 2.1 Backend Odoo (`kora_api`)

| # | Prioridad | Problema | Causa | Solución |
|---|---|---|---|---|
| O1 | P1 | El correo de confirmación de pedido **no adjunta la factura PDF** | Spring la generaba con iText (`EmailService.java`, líneas 341-360) y no se incluyó en la migración | Informe QWeb de Odoo con el diseño de la factura KORA, adjunto en la plantilla de confirmación |
| O2 | P1 | **Falta el correo de ayuda `koramailhelp@gmail.com`** | Las plantillas de Odoo se hicieron con un remitente genérico (`no-reply@kora.local`) | `KORA_MAIL_FROM` con ese correo, SMTP de Gmail y el correo en el pie de todas las plantillas |
| O3 | P2 | **El número de pedido no coincide**: el correo dice `S00012` y la web `KOR-000012` | Odoo numera los pedidos con su propia secuencia; Spring y el frontend usan `KOR-` + id | Secuencia propia `KOR-%06d` para los pedidos de Kora |
| O4 | P2 | **El código 2FA no limita los intentos** | `kora.two.factor.code.kora_validate` no cuenta los fallos (en Spring tampoco) | Invalidar el código tras 5 intentos fallidos |
| O5 | P2 | **Login, 2FA y recuperar contraseña sin límite de peticiones** | Ni Spring ni Odoo lo tienen | Límite por IP y email (en el módulo o en Nginx con `limit_req`) |
| O6 | P2 | **Las promociones no descuentan en el cobro** y `currentUses` no sube | Igual que en Spring: `/apply` solo calcula | Guardar el código en la bolsa, aplicarlo en `create-payment-intent` y en el pedido, y sumar el uso al pagar |
| O7 | P3 | Al quitar una imagen de **Cloudinary** no se borra en Cloudinary | Spring la borraba (`ImageStorageService.delete`); Odoo solo borra las imágenes guardadas en Odoo | Llamar a la API de Cloudinary al borrar, o dejarlo así y limpiar Cloudinary a mano |
| O8 | P3 | Las imágenes subidas se guardan en Odoo, no en Cloudinary | Decisión de la migración | Mantenerlo (entran en las copias de seguridad) o subir a Cloudinary como hacía Spring en producción |
| O9 | P3 | `/auth/check-email` revela si un email está registrado | Mismo comportamiento que Spring, lo necesita el flujo de login del frontend | Aceptarlo o combinarlo con el límite de O5 |
| O10 | P4 | Pedidos sin impuestos | Se mantuvo el importe de Spring | Decidir si los precios incluyen IVA y activar impuestos |
| O11 | P4 | Stock fuera del módulo Inventario | Se mantuvo el modelo de Spring | Instalar `stock` si se quieren almacenes y albaranes |

### 2.2 Frontend (`KoraWeb/KoraFrontend`)

Estos fallos ya existían con Spring.

| # | Prioridad | Problema | Archivo | Solución |
|---|---|---|---|---|
| F1 | P1 | Apunta al backend Spring | `.env`, `next.config.ts` | `NEXT_PUBLIC_API_URL` y `API_URL` = URL de Odoo |
| F2 | P1 | Las imágenes subidas a Odoo no se mostrarían con `next/image` | `next.config.ts` (`remotePatterns` solo permite Cloudinary y `localhost:8080`) | Añadir el host de Odoo |
| F3 | P2 | El panel de admin llama a una ruta que no existe | `src/app/admin/productos/[id]/page.tsx` (líneas 69 y 105) llama a `/api/admin/productos/images?id=` | Cambiar a `/api/admin/productos/{id}/images` o crear la ruta |
| F4 | P2 | El formulario de contacto no usa la API | `src/app/footer/contactUs/page.tsx` usa `mailto:` | Enviar el formulario a `POST /api/contact`; los mensajes quedan en Odoo y se responden desde el panel |
| F5 | P2 | El login OAuth no envía el secreto | `src/app/api/auth/[...nextauth]/route.ts` | Añadir la cabecera `X-Kora-OAuth-Secret` (cierra el agujero de seguridad de Spring) |
| F6 | P3 | No hay botón para borrar reseñas | `src/components/Reviews/*` | Botón que llame a `DELETE /reviews/{id}` |
| F7 | P3 | El correo de ayuda está escrito a mano en 4 sitios | `contactUs/page.tsx`, `pedidos/[id]/page.tsx` | Moverlo a una constante o variable de entorno |

### 2.3 Puesta en producción

| # | Prioridad | Tarea | Detalle |
|---|---|---|---|
| P1 | P1 | **Servidor para Odoo** | Odoo necesita PostgreSQL, disco persistente y al menos 2-4 GB de RAM. Los alojamientos gratuitos donde estaba la web normalmente no lo cumplen (se apagan por inactividad, borran el disco o limitan la memoria). Opciones: VPS (Hetzner, OVH, DigitalOcean: unos 5-10 €/mes) con la guía [06 - Producción](06-produccion.md) |
| P2 | P1 | **Migrar los datos** | Volcado de la base de datos PostgreSQL de Spring → script de importación a Odoo (usuarios, productos, tallas, imágenes, pedidos, reseñas, favoritos, promociones) |
| P3 | P1 | **Contraseñas existentes** | Spring usa BCrypt y Odoo no. Opción A: importar el hash y aceptar BCrypt en el login, convirtiéndolo al formato de Odoo en el primer acceso (los usuarios no notan nada). Opción B: obligar a restablecer la contraseña |
| P4 | P1 | **Prueba de punta a punta** | Frontend real + Odoo + Stripe en modo test: registro, 2FA, catálogo, bolsa, pago, pedido, correos y panel de admin |
| P5 | P2 | **Stripe** | Claves live, webhook a `https://<odoo>/stripe/webhook` con `payment_intent.succeeded` |
| P6 | P2 | **Correo real** | SMTP de Gmail con contraseña de aplicación de `koramailhelp@gmail.com` (o un proveedor como Brevo) |
| P7 | P3 | **Imágenes locales de Spring** | Si alguna imagen apunta a `http://<spring>/images/...`, hay que copiarla a Odoo o a Cloudinary durante la migración de datos |

## 3. Orden recomendado

| Fase | Tareas | Resultado |
|---|---|---|
| 1. Completar el backend | O1, O2, O3, O4 | Odoo hace todo lo que hacía Spring |
| 2. Ajustar el frontend | F1, F2, F3, F4, F5 | El frontend funciona contra Odoo |
| 3. Verificar | P4 | Prueba completa en local con capturas |
| 4. Datos | P2, P3, P7 | Usuarios, productos y pedidos reales en Odoo |
| 5. Producción | P1, P5, P6, O5 | Odoo publicado con HTTPS, pagos y correo reales |
| 6. Mejoras | O6-O11, F6, F7 | Promociones en el cobro, impuestos, inventario... |

Decisiones que tienes que tomar tú:

- Contraseñas: opción A (transparente) u opción B (restablecer).
- Imágenes: todas en Odoo (desde la versión 4.0).
- Servidor de producción.
- Regla de las promociones: si se pueden acumular y si se aplican antes o después del envío.

## 4. Cómo se recogieron las API REST para Odoo

### 4.1 Fuentes

| Repositorio | Qué se leyó | Para qué |
|---|---|---|
| `KoraWeb/Kora` (Spring Boot) | `controller/` (14 controladores) | Rutas, métodos HTTP, parámetros y códigos de respuesta |
| | `dto/` (25 clases) | Forma exacta del JSON de entrada y salida |
| | `mapper/` (7 clases) | Cómo se convierte cada entidad a JSON (nombres de campo, valores por defecto) |
| | `model/` (entidades JPA) | Qué datos se guardan y sus relaciones |
| | `service/` (13 servicios) | Reglas de negocio: validaciones, stock, caducidad, correos, Stripe |
| | `config/SecurityConfig.java` | Qué rutas son públicas, de usuario o de admin, y CORS |
| | `application.yaml` | Configuración necesaria (BD, correo, Stripe, JWT, URL del frontend) |
| `KoraWeb/KoraFrontend` (Next.js) | `src/api/*` | Llamadas desde el navegador |
| | `src/app/api/*` | Rutas proxy del servidor Next.js (admin, pedidos, favoritos...) |
| | Componentes y páginas | Llamadas directas y qué campos de la respuesta se usan |

No se usó la web publicada: todo se obtuvo del código fuente.

### 4.2 Proceso

**Paso 1. Inventario de rutas.** De cada controlador se sacó la ruta base (`@RequestMapping`) y cada operación (`@GetMapping`, `@PostMapping`, etc.). Resultado: 58 operaciones en 14 controladores (tabla en el [informe 07](07-informe-migracion.md#inventario-por-controlador)).

**Paso 2. Contrato de cada ruta.** Para cada operación se anotó:

| Dato | De dónde sale |
|---|---|
| Cuerpo de entrada | DTO `*Request` del parámetro `@RequestBody` |
| Parámetros | `@PathVariable`, `@RequestParam` |
| Respuesta | DTO `*Response` + mapper |
| Códigos de error | `ResponseEntity.status(...)` y excepciones del servicio |
| Permiso | `SecurityConfig.java` + comprobaciones dentro del controlador |
| Efectos | El servicio: qué guarda, qué correo envía, qué stock mueve |

**Paso 3. Cruce con el frontend.** Se buscaron todas las llamadas (`fetch`, `NEXT_PUBLIC_API_URL`, `API_URL`) y se comprobó que cada una existe en Spring con el mismo método, cuerpo y campos. Así salieron:
- Rutas que el frontend llama y no existen (F3).
- Rutas que existen y el frontend no usa (`/api/contact`, `DELETE /reviews/{id}`).
- Campos que el frontend lee y que la respuesta debe mantener con el mismo nombre (`photoUrl` en la respuesta pero `photoURL` al actualizar el perfil, por ejemplo).

**Paso 4. Modelo de datos.** Cada entidad JPA se asignó a un modelo de Odoo (tabla en el [informe 07](07-informe-migracion.md#3-cómo-se-guardan-los-datos-en-odoo)). Criterio: usar el modelo estándar de Odoo si existe y añadir campos `kora_*`; crear un modelo `kora.*` solo si Odoo no tiene ese concepto.

**Paso 5. Revisión de la lógica.** Al leer cada servicio para reproducirlo se detectaron los fallos de Spring (informe 07, apartado 5). Se detectaron **leyendo el código**, no ejecutando Spring.

### 4.3 Cómo se guardaron

| Capa Spring | Equivalente en Odoo | Archivo |
|---|---|---|
| Entidad JPA + repositorio | Modelo de Odoo (ORM) | `addons/kora_api/models/` |
| Servicio | Métodos `kora_*` del modelo | `addons/kora_api/models/` |
| DTO + mapper | Funciones de serialización | `addons/kora_api/controllers/serializers.py` |
| Controlador | Controlador HTTP de Odoo | `addons/kora_api/controllers/*.py` |
| `SecurityConfig` + `JwtFilter` | Decorador `kora_route` + JWT propio | `controllers/utils.py`, `tools/jwt.py` |
| `@Scheduled` | Tarea programada de Odoo | `data/kora_data.xml` |
| `EmailService` (HTML en Java) | Plantillas `mail.template` | `data/mail_templates.xml` |
| Stripe SDK | Llamadas HTTP a Stripe | `tools/stripe.py` |
| `application.yaml` | `.env` → parámetros `kora.*` de Odoo | `docker-compose.yml`, `docker/entrypoint.sh` |
| Tablas de la BD | Tablas que crea Odoo al instalar el módulo | automático |

### 4.4 Cómo se aplicaron y verificaron

1. **Instalación real**: Odoo 19 + PostgreSQL 17 + Mailpit con `docker compose`, igual que en tu equipo.
2. **Pruebas automáticas**: 38 pruebas (54 desde la versión 3.0.0) en una base de datos temporal (`./scripts/test.sh`). Comprueban rutas, JSON, permisos, stock, pedidos y firmas.
3. **Pruebas manuales** con `curl` contra `http://localhost:8069` de todos los grupos de endpoints, con los 6 correos revisados en Mailpit.
4. **Instalación limpia** en una base de datos vacía para comprobar el primer arranque.

Límites de la verificación:

| No verificado | Motivo | Tarea |
|---|---|---|
| Frontend real conectado a Odoo | No se ha arrancado Next.js | P4 |
| Pagos reales con Stripe | Sin claves de Stripe | P4, P5 |
| Fallos de Spring ejecutándolo | Detectados leyendo el código | No es necesario para la migración |
| Datos reales | Sin acceso a la BD de Spring | P2 |
