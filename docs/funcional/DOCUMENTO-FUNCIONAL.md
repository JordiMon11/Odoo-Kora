# KORA: documento funcional

| | |
|---|---|
| Proyecto | KORA, tienda online de calzado con Odoo como backend |
| Módulo | Proyecto |
| Autor | JordiMon11 |
| Versión del documento | 1.0 |
| Fecha | 25 de diciembre de 2026 |
| Repositorios | `Odoo-Kora` (backend y documentación) · `Frontend_Kora` (web) |

## Índice

1. [Introducción y contexto](#1-introducción-y-contexto)
2. [Análisis de requisitos](#2-análisis-de-requisitos)
3. [Usuarios y roles](#3-usuarios-y-roles)
4. [Casos de uso y escenarios](#4-casos-de-uso-y-escenarios)
5. [Modelo de datos](#5-modelo-de-datos)
6. [Diseño de la interfaz](#6-diseño-de-la-interfaz)
7. [Tecnologías y organización del desarrollo](#7-tecnologías-y-organización-del-desarrollo)
8. [Análisis de riesgos](#8-análisis-de-riesgos)
9. [Validación y criterios de éxito](#9-validación-y-criterios-de-éxito)
10. [Síntesis y cierre](#10-síntesis-y-cierre)

---

## 1. Introducción y contexto

### 1.1 Situación actual

KORA es una tienda online de calzado (zapatillas y zapatos de hombre, de mujer, unisex e infantiles). El proyecto de partida tenía dos partes:

- una **web** hecha con Next.js, que es lo que ve el cliente;
- un **backend** hecho con Spring Boot (Java), que guardaba los datos y ofrecía una API REST.

Este proyecto de partida tenía varios problemas:

- **Errores y funciones a medio hacer:** pagos que no generaban pedido ni factura, correos incompletos, fotos alojadas en servicios externos y un panel `/admin` dentro de la web con pocas funciones.
- **Gestión costosa:** todas las tareas de gestión (productos, stock, pedidos, facturas, clientes, cobros) había que programarlas a mano en el backend. No había facturación ni contabilidad reales.
- **Seguridad mejorable:** la verificación en dos pasos la imponía solo la web, y la cookie de «Recuérdame» se podía falsificar.
- **Valores fijos en el código** y duplicados entre la web y el servidor.

Esta situación afecta a tres colectivos:

- **Los clientes**, que necesitan comprar con seguridad y recibir el pedido, la factura y los avisos de envío.
- **El personal de la tienda**, que necesita gestionar el catálogo, los pedidos y los cobros sin tocar código.
- **El responsable técnico**, que tiene que mantener el sistema y ponerlo en marcha.

### 1.2 Solución propuesta

Se propone **sustituir el backend Spring Boot por Odoo 19**, un programa de gestión empresarial (ERP) de código abierto que ya incluye ventas, facturación, contabilidad, clientes y pagos. Para ello se desarrolla un **módulo propio de Odoo, `kora_api`**, que:

- ofrece la **misma API REST** que ofrecía Spring, de modo que la web sigue funcionando con cambios mínimos;
- convierte cada compra en un **pedido de Odoo**, con el pago de Stripe, la factura y el cobro registrados en la contabilidad;
- guarda en Odoo **todas las fotos** de productos y de perfiles;
- verifica en Odoo los inicios de sesión con **Google y Facebook**;
- envía los **correos** de la tienda con un diseño común y la factura en PDF adjunta;
- traslada **toda la administración a la interfaz de Odoo** (menú *Kora*), de modo que se elimina el panel `/admin` de la web.

Además, se **reorganiza y corrige la web**:

- un único punto de conexión con Odoo;
- ningún valor fijo en el código;
- la sesión se guarda en cookies protegidas;
- se añaden cabeceras de seguridad.

También se prepara la puesta en marcha con **Docker** para que todo el sistema arranque con una sola orden.

Como ampliación **opcional**, si el calendario lo permite, se desarrollará una **aplicación para Android** que envuelva la web.

### 1.3 Valor que aporta

- **Gestión centralizada:** productos, stock por talla, pedidos, facturas, cobros, promociones, reseñas y mensajes se gestionan desde Odoo, con pantallas y sin programar.
- **Compras completas y legales:** cada pago genera un pedido, una factura conforme al Real Decreto 1619/2012 y un cobro registrado.
- **Más seguridad para los clientes:** verificación en dos pasos exigida por el servidor, sesiones que no se pueden robar desde la página y enlaces de recuperación seguros.
- **Menos código propio que mantener:** se aprovechan los módulos oficiales de Odoo (ventas, facturación, pagos con Stripe).
- **Coste cero:** todas las herramientas y servicios utilizados son gratuitos o de código abierto.

### 1.4 Alcance

| Incluido | Fuera del alcance |
|---|---|
| Módulo `kora_api` para Odoo 19 con la API REST de la tienda | Gestión logística real: transportistas, etiquetas, seguimiento externo |
| Catálogo, búsqueda, filtros, ficha de producto, reseñas y favoritos | Tienda física, terminal de punto de venta o tableta de caja |
| Cuentas de cliente: registro, inicio de sesión, 2FA, Google, Facebook | Otros métodos de pago (Bizum, PayPal, transferencia) |
| Bolsa, códigos promocionales, pago con Stripe, pedido, factura y correos | Varias monedas, idiomas y tiendas |
| Administración completa desde Odoo (menú *Kora* y *Ajustes > Kora*) | Programa de fidelización o puntos |
| Migración de los datos de Spring a Odoo | Aplicación para iOS |
| Corrección de errores y reorganización de la web | Despliegue en un servidor de pago |
| Puesta en marcha con Docker y documentación | |
| *Opcional:* aplicación Android que envuelve la web | |

---

## 2. Análisis de requisitos

### 2.1 Requisitos funcionales

El sistema tiene que cubrir todo el recorrido de compra del cliente (desde consultar el catálogo hasta recibir el pedido) y la gestión de la tienda desde Odoo.

**Catálogo y productos**

| Código | Descripción del requisito |
|---|---|
| RF1 | Cualquier usuario puede consultar el catálogo de productos publicados, con foto, marca, nombre y precio. |
| RF2 | El usuario puede filtrar los productos por categoría (hombre, mujer, niños, unisex), por marca y por precio máximo, y ordenarlos por precio. |
| RF3 | El usuario puede buscar productos por texto. |
| RF4 | La ficha de producto muestra las fotos, la descripción, el precio con IVA, las tallas con su stock y las reseñas. |
| RF5 | La página de inicio muestra los productos destacados y las novedades que el gestor marca en Odoo. |

**Cuentas y acceso**

| Código | Descripción del requisito |
|---|---|
| RF6 | El visitante puede crear una cuenta con nombre, nombre de usuario, correo y contraseña. |
| RF7 | El sistema comprueba si el correo ya tiene cuenta y lleva al usuario al inicio de sesión o al registro. |
| RF8 | El usuario inicia sesión con correo y contraseña y, a continuación, con un código de 6 cifras que recibe por correo (verificación en dos pasos). |
| RF9 | El usuario puede marcar «Recuérdame» para que ese dispositivo no le pida el código durante 30 días. |
| RF10 | El usuario puede iniciar sesión con su cuenta de Google o de Facebook. |
| RF11 | El usuario puede pedir un enlace para restablecer la contraseña y poner una nueva. |
| RF12 | El usuario con sesión puede cambiar la contraseña y recibe un correo de aviso. |
| RF13 | El usuario puede consultar y modificar sus datos personales y su foto de perfil. |
| RF14 | El usuario puede cerrar la sesión. |

**Compra**

| Código | Descripción del requisito |
|---|---|
| RF15 | El usuario puede añadir un producto a la bolsa eligiendo talla y cantidad, siempre que haya stock. |
| RF16 | El usuario puede modificar las cantidades o quitar artículos de la bolsa. |
| RF17 | El sistema reserva el stock de los artículos de la bolsa durante un tiempo limitado y lo libera si la bolsa caduca. |
| RF18 | El usuario puede aplicar un código promocional válido y ver el descuento en el total. |
| RF19 | El usuario puede pagar el pedido con tarjeta a través de Stripe. |
| RF20 | Cuando Stripe confirma el pago, el sistema crea el pedido, la factura y el cobro en Odoo y envía el correo de confirmación con la factura en PDF. |
| RF21 | El sistema impide confirmar un pedido si el importe cobrado no coincide con el del pedido. |

**Posventa e interacción**

| Código | Descripción del requisito |
|---|---|
| RF22 | El usuario puede consultar sus pedidos y el estado de cada uno (pendiente, enviado, en tránsito, entregado). |
| RF23 | El usuario puede ver el detalle de un pedido y descargar su factura en PDF. |
| RF24 | El cliente recibe un correo cada vez que cambia el estado de su pedido. |
| RF25 | El usuario puede guardar productos en favoritos y quitarlos. |
| RF26 | El usuario registrado puede publicar una reseña (de 1 a 5 estrellas y un comentario) de un producto y eliminar las suyas. |
| RF27 | Cualquier usuario puede enviar un mensaje de contacto a la tienda. |

**Gestión desde Odoo**

| Código | Descripción del requisito |
|---|---|
| RF28 | El gestor puede crear y modificar productos, sus fotos, las tallas y el stock por talla desde Odoo. |
| RF29 | El gestor puede consultar los pedidos, cambiar su estado de envío y consultar facturas y cobros. |
| RF30 | El gestor puede crear, activar y desactivar códigos promocionales con tipo, valor, importe mínimo, usos y fechas. |
| RF31 | El gestor puede leer los mensajes de contacto y responderlos; el cliente recibe la respuesta por correo. |
| RF32 | El gestor puede moderar reseñas y consultar clientes, bolsas y favoritos. |
| RF33 | El administrador puede configurar la tienda desde *Ajustes > Kora*: dirección de la web, correo remitente, datos fiscales para las facturas, Stripe, Google y Facebook. |
| RF34 | El administrador puede enviarse todos los correos de prueba de la tienda para revisar su diseño. |
| RF35 | El administrador puede importar a Odoo los usuarios, productos, pedidos y promociones de la base de datos de Spring, conservando las contraseñas y los números de pedido. |

**Ampliación opcional**

| Código | Descripción del requisito |
|---|---|
| RF36 *(opcional)* | El usuario puede instalar una aplicación Android que abre la tienda con todas las funciones de la web. |

### 2.2 Requisitos no funcionales

| Código | Descripción del requisito |
|---|---|
| RNF1 | **Adaptable:** la web se tiene que poder usar en ordenador, tableta y móvil (anchos de 360 px a 1920 px). |
| RNF2 | **Rendimiento:** las páginas de catálogo y de producto tienen que cargar en menos de 3 segundos con una conexión doméstica de 20 Mb/s, con el servidor funcionando con normalidad. |
| RNF3 | **Contraseñas:** se guardan con un algoritmo de hash seguro (el de Odoo, PBKDF2-SHA512). Las contraseñas antiguas de Spring (BCrypt) se reconocen y se convierten en el primer inicio de sesión. |
| RNF4 | **Contraseñas fuertes:** como mínimo 8 caracteres, con mayúscula, minúscula, número y símbolo. |
| RNF5 | **Verificación en dos pasos en el servidor:** Odoo no entrega ninguna sesión solo con la contraseña, sin el código de 6 cifras (válido 10 minutos, de un solo uso, se anula tras 5 fallos). |
| RNF6 | **Sesión protegida:** el token de sesión (JWT, 24 horas) solo vive en cookies *httpOnly* y *SameSite*; el JavaScript de la página no lo puede leer. Cerrar la sesión o cambiar la contraseña lo anula. |
| RNF7 | **Protección frente a otras webs:** las peticiones que cambian datos y vienen de otro origen se rechazan; la tienda no se puede meter en un marco de otra web. |
| RNF8 | **Límite de intentos:** el inicio de sesión, los códigos, la recuperación y el restablecimiento de contraseña tienen límites por dirección IP y por correo. |
| RNF9 | **Pagos seguros:** los datos de la tarjeta los gestiona Stripe y nunca pasan por la tienda. Odoo comprueba el importe con Stripe antes de confirmar. |
| RNF10 | **Comunicaciones cifradas:** en producción, todas las comunicaciones usan HTTPS. |
| RNF11 | **Privacidad:** la recuperación de contraseña no revela si un correo tiene cuenta. Los enlaces de recuperación se guardan solo como huella (SHA-256). |
| RNF12 | **Correos compatibles:** los correos se ven bien en Gmail y Outlook, en ordenador y en móvil, e incluyen una versión en texto plano. Las imágenes van dentro del propio correo. |
| RNF13 | **Factura legal:** la factura en PDF incluye los datos que exige el Real Decreto 1619/2012: número, fecha, datos del emisor y del cliente, NIF, base imponible, tipo y cuota de IVA y total. |
| RNF14 | **Accesibilidad:** los formularios y los controles principales se pueden usar con el teclado, tienen etiquetas y un contraste suficiente. |
| RNF15 | **Compatibilidad de la API:** las rutas y los formatos JSON de la API son los mismos que los de Spring, de modo que la web no tiene que cambiar su lógica. |
| RNF16 | **Mantenibilidad:** ningún valor de configuración fijo en el código. Todo se configura en Odoo o en variables de entorno. Hay pruebas automáticas del módulo. |
| RNF17 | **Puesta en marcha reproducible:** todo el sistema arranca con `docker compose up -d` en cualquier ordenador con Docker. |

### 2.3 Restricciones

| Código | Descripción de la restricción |
|---|---|
| RES1 | El proyecto se tiene que desarrollar dentro del calendario del módulo de Proyecto y por una sola persona. |
| RES2 | **Coste cero:** solo se usan herramientas y servicios gratuitos o de código abierto: Odoo Community, PostgreSQL, Docker, Stripe en modo de pruebas, Gmail y alojamiento gratuito (Oracle Cloud *Always Free* o Tailscale Funnel). |
| RES3 | El backend tiene que ser **Odoo 19 Community** con un módulo propio; no se pueden modificar los módulos oficiales de Odoo. |
| RES4 | Se mantiene la web existente (Next.js) y su diseño visual: no se hace una web nueva. |
| RES5 | La API tiene que ser compatible con la de Spring Boot, para no tener que reescribir la web. |
| RES6 | Los pagos funcionan en **modo de pruebas de Stripe**: no se cobra dinero real durante el proyecto. |
| RES7 | El código y la documentación se publican en GitHub, en la rama `main`, a nombre del autor. |
| RES8 | La aplicación tiene que funcionar en navegadores actuales (Chrome, Firefox, Edge, Safari) sin instalar nada. |
| RES9 | La aplicación Android es **opcional** y solo se hará si queda tiempo después de completar los requisitos obligatorios. |

---

## 3. Usuarios y roles

El sistema tiene cuatro roles. Los dos primeros usan la web; los dos últimos trabajan en la interfaz de Odoo. En Odoo, los clientes son usuarios del portal (`kora_role = user`), y el personal son usuarios internos con el grupo correspondiente.

| Rol | Descripción y permisos |
|---|---|
| **Visitante** | Persona sin sesión. Puede consultar el catálogo, buscar y filtrar, ver las fichas de producto y las reseñas, añadir productos a la bolsa, aplicarles códigos promocionales, enviar mensajes de contacto y leer las páginas informativas. Puede registrarse o iniciar sesión. No puede pagar, guardar favoritos, escribir reseñas ni ver pedidos. |
| **Cliente registrado** | Tiene todo lo del visitante y, además, puede: pagar pedidos, consultar sus pedidos y descargar sus facturas, gestionar sus favoritos, escribir y eliminar sus reseñas, editar su perfil y su foto, y cambiar la contraseña. Solo ve y modifica sus propios datos. |
| **Gestor de la tienda** | Usuario interno de Odoo (grupo *Usuario interno*). Trabaja desde el menú *Kora*. Gestiona productos, fotos, tallas y stock, pedidos y su estado, facturas y cobros, promociones, reseñas, clientes, bolsas, favoritos y mensajes de contacto. No puede cambiar la configuración técnica. |
| **Administrador del sistema** | Usuario de Odoo con el grupo *Administración / Ajustes*. Tiene todo lo del gestor y, además, puede: configurar *Ajustes > Kora* (web, correo, datos fiscales, Stripe, Google, Facebook), gestionar los usuarios y los permisos, enviar correos de prueba, importar los datos de Spring y consultar los registros de seguridad (códigos, límites de intentos, sesiones cerradas). |

Además de los roles, el sistema se relaciona con servicios externos que no son usuarios:

- **Stripe**, que cobra y avisa del pago;
- **Google y Facebook**, que confirman la identidad;
- el **servidor de correo**, que envía los correos.

---

## 4. Casos de uso y escenarios

| Código | Caso de uso | Actor principal | Descripción | Resultado esperado |
|---|---|---|---|---|
| CU01 | Consultar el catálogo | Visitante | Entra en una categoría o en la búsqueda y recorre los productos. | Lista de productos publicados. |
| CU02 | Buscar y filtrar | Visitante | Escribe un texto, elige categoría, marca o precio máximo y un orden. | Lista filtrada o mensaje «No se han encontrado productos». |
| CU03 | Consultar un producto | Visitante | Abre la ficha de un producto. | Fotos, precio, tallas con stock y reseñas. |
| CU04 | Registrarse | Visitante | Rellena el formulario de registro. | Cuenta creada y sesión iniciada. |
| CU05 | Iniciar sesión con correo | Cliente registrado | Escribe el correo y la contraseña y, después, el código recibido por correo. | Sesión iniciada; con «Recuérdame», dispositivo de confianza durante 30 días. |
| CU06 | Iniciar sesión con Google o Facebook | Cliente registrado | Elige el proveedor y autoriza el acceso. | Sesión iniciada; si es la primera vez, cuenta creada con la foto. |
| CU07 | Recuperar la contraseña | Cliente registrado | Pide un enlace, lo abre desde el correo y pone una contraseña nueva. | Contraseña cambiada y todas las sesiones cerradas. |
| CU08 | Cambiar la contraseña | Cliente registrado | Desde el perfil, escribe la actual y la nueva. | Contraseña cambiada, correo de aviso y las demás sesiones cerradas. |
| CU09 | Editar el perfil | Cliente registrado | Modifica sus datos o su foto. | Datos guardados en Odoo. |
| CU10 | Añadir a la bolsa | Visitante | Elige talla y cantidad y añade el producto. | Artículo en la bolsa y stock reservado. |
| CU11 | Gestionar la bolsa | Visitante | Cambia cantidades o quita artículos. | Bolsa y total actualizados. |
| CU12 | Aplicar un código promocional | Visitante | Escribe un código en la bolsa. | Descuento aplicado o motivo del rechazo. |
| CU13 | Pagar el pedido | Cliente registrado | Escribe la dirección y la tarjeta y confirma el pago. | Pedido, factura y cobro creados en Odoo, y correo de confirmación con la factura en PDF. |
| CU14 | Consultar los pedidos | Cliente registrado | Abre «Mis pedidos» y el detalle de un pedido. | Lista, estado y artículos de cada pedido. |
| CU15 | Descargar la factura | Cliente registrado | En el detalle del pedido, pulsa «Descargar factura». | PDF de la factura. |
| CU16 | Gestionar favoritos | Cliente registrado | Añade o quita productos de favoritos. | Lista de favoritos actualizada. |
| CU17 | Escribir una reseña | Cliente registrado | Puntúa el producto y escribe un comentario; puede eliminarla después. | Reseña publicada (o eliminada) en la ficha. |
| CU18 | Contactar con la tienda | Visitante | Rellena el formulario de contacto. | Mensaje registrado en Odoo como pendiente. |
| CU19 | Cerrar la sesión | Cliente registrado | Pulsa «Cerrar sesión». | Sesión anulada en Odoo y cookie borrada. |
| CU20 | Gestionar productos y stock | Gestor de la tienda | Crea o edita productos, fotos, tallas y stock. | Catálogo actualizado en la web. |
| CU21 | Actualizar el estado de un pedido | Gestor de la tienda | Cambia el estado de envío de un pedido. | Estado nuevo en la web y correo al cliente. |
| CU22 | Gestionar promociones | Gestor de la tienda | Crea, modifica o desactiva un código promocional. | Código disponible o retirado. |
| CU23 | Responder un mensaje | Gestor de la tienda | Lee un mensaje de contacto y escribe la respuesta. | Mensaje respondido y correo enviado al cliente. |
| CU24 | Consultar facturas y cobros | Gestor de la tienda | Abre las facturas y los pagos de Stripe. | Facturas y cobros de cada pedido. |
| CU25 | Configurar la tienda | Administrador del sistema | Rellena *Ajustes > Kora*. | Configuración guardada y aplicada sin reiniciar. |
| CU26 | Enviar correos de prueba | Administrador del sistema | Escribe una dirección en el asistente de correos de prueba. | Recibe los 9 correos de la tienda con datos de ejemplo. |
| CU27 | Importar datos de Spring | Administrador del sistema | Ejecuta la importación desde la base de datos de Spring. | Usuarios, productos, pedidos y promociones en Odoo. |
| CU28 *(opcional)* | Usar la app Android | Cliente registrado | Instala y abre la aplicación. | Tienda completa en el móvil. |

---

## 5. Modelo de datos

### 5.1 Planteamiento

KORA usa la **base de datos relacional PostgreSQL de Odoo**. Hay dos tipos de tablas:

- **Tablas estándar de Odoo** (`res_users`, `res_partner`, `product_template`, `product_product`, `sale_order`, `account_move`, `payment_transaction`...), ampliadas con campos propios con el prefijo `kora_`. Así se aprovechan las ventas, la facturación y los pagos de Odoo.
- **Tablas nuevas** del módulo `kora_api` (prefijo `kora_`), para las funciones propias de la tienda: bolsa, imágenes, reseñas, favoritos, promociones, contacto y seguridad.

Las tablas estándar de Odoo tienen muchas más columnas internas (empresa, moneda, usuario que crea y modifica, fechas de registro...). Aquí solo se documentan las que usa la tienda.

Todas las tablas tienen, además, las columnas automáticas de Odoo `create_uid`, `create_date`, `write_uid` y `write_date`. Solo se muestran cuando la tienda las usa.

### 5.2 Definición de las tablas

#### Usuarios y clientes

**Tabla: res_partner** (estándar de Odoo). Contacto de cada cliente: datos de facturación y de envío.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador del contacto. |
| name | VARCHAR(150) | — | Nombre completo. |
| email | VARCHAR(150) | — | Correo electrónico. |
| street | VARCHAR(200) | — | Dirección. |
| zip | VARCHAR(10) | — | Código postal. |
| city | VARCHAR(100) | — | Población. |
| vat | VARCHAR(20) | — | NIF, si el cliente lo da para la factura. |

**Tabla: res_users** (estándar de Odoo, ampliada). Cuentas de acceso de los clientes y del personal.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador del usuario. |
| partner_id | INTEGER | FK → res_partner.id | Contacto asociado (1:1). |
| login | VARCHAR(150) | — | Correo con el que inicia sesión (único). |
| password | VARCHAR(255) | — | Hash de la contraseña (PBKDF2-SHA512). |
| active | BOOLEAN | — | Indica si la cuenta está activa. |
| kora_username | VARCHAR(20) | — | Nombre de usuario público (único). |
| kora_role | VARCHAR(10) | — | Rol en la tienda: `user` o `admin`. |
| kora_photo_url | VARCHAR(255) | — | Dirección pública de la foto de perfil, servida por Odoo. |
| kora_customer | BOOLEAN | — | Usuario creado desde la tienda. |
| kora_session_version | INTEGER | — | Versión de sesión; sube al cambiar la contraseña y anula las sesiones anteriores. |
| kora_legacy_hash | VARCHAR(255) | — | Hash BCrypt de Spring, hasta que se convierte en el primer inicio de sesión. |
| kora_legacy_id | INTEGER | — | Identificador que tenía en Spring (migración). |

**Tabla: kora_password_reset_token**. Enlaces para restablecer la contraseña.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| user_id | INTEGER | FK → res_users.id | Usuario que lo ha pedido. |
| token_hash | VARCHAR(64) | — | Huella SHA-256 del enlace (el enlace no se guarda). |
| expires_at | TIMESTAMP | — | Caducidad (30 minutos). |
| used | BOOLEAN | — | Ya se ha usado o se ha anulado. |

#### Catálogo

**Tabla: product_template** (estándar de Odoo, ampliada). Producto tal como se muestra en el catálogo.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador del producto. |
| name | VARCHAR(150) | — | Nombre del producto. |
| description_sale | TEXT | — | Descripción en la ficha. |
| list_price | NUMERIC(12,2) | — | Precio de venta con IVA. |
| kora_brand | VARCHAR(60) | — | Marca. |
| kora_gender | VARCHAR(10) | — | Categoría: `MEN`, `WOMEN`, `KIDS` o `UNISEX`. |
| kora_featured | BOOLEAN | — | Destacado en la página de inicio. |
| kora_published | BOOLEAN | — | Visible en la tienda. |
| active | BOOLEAN | — | Producto activo en Odoo. |
| kora_legacy_id | INTEGER | — | Identificador en Spring (migración). |

**Tabla: product_attribute_value** (estándar de Odoo). Valores del atributo *Talla*.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador del valor. |
| name | VARCHAR(10) | — | Talla (por ejemplo, `42`). |

**Tabla: product_product** (estándar de Odoo, ampliada). Variante del producto: una por talla.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la variante. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producto al que pertenece. |
| kora_size_value_id | INTEGER | FK → product_attribute_value.id | Talla de la variante. |
| kora_stock | INTEGER | — | Unidades disponibles de esta talla. |
| active | BOOLEAN | — | Variante activa. |

**Tabla: kora_product_image**. Fotos de los productos, guardadas en Odoo.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la foto. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producto. |
| name | VARCHAR(100) | — | Nombre descriptivo. |
| sequence | INTEGER | — | Orden de presentación (la primera es la principal). |
| image | BYTEA | — | Imagen (máximo 1920 × 1920 px), guardada como adjunto de Odoo. |
| external_url | VARCHAR(255) | — | Dirección de origen, solo mientras una foto antigua no se ha importado. |

**Tabla: kora_review**. Reseñas de los clientes.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la reseña. |
| user_id | INTEGER | FK → res_users.id | Autor. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producto reseñado. |
| rating | INTEGER | — | Valoración de 1 a 5. |
| comment | TEXT | — | Comentario. |
| create_date | TIMESTAMP | — | Fecha de publicación. |

**Tabla: kora_wishlist**. Productos guardados en favoritos.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| user_id | INTEGER | FK → res_users.id | Cliente. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producto guardado. |
| create_date | TIMESTAMP | — | Fecha en que se guardó. |

#### Compra

**Tabla: kora_promotion**. Códigos promocionales.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| code | VARCHAR(30) | — | Código que escribe el cliente (único). |
| description | VARCHAR(150) | — | Descripción interna. |
| discount_type | VARCHAR(12) | — | `PERCENTAGE` (porcentaje) o `FIXED` (importe fijo). |
| discount_value | NUMERIC(12,2) | — | Valor del descuento. |
| min_order_amount | NUMERIC(12,2) | — | Importe mínimo del pedido. |
| max_uses | INTEGER | — | Usos máximos (0 = ilimitado). |
| current_uses | INTEGER | — | Usos hechos. |
| start_date | TIMESTAMP | — | Inicio de la validez. |
| end_date | TIMESTAMP | — | Fin de la validez. |
| is_active | BOOLEAN | — | Activado por el gestor. |
| applicable_category | VARCHAR(20) | — | Categoría a la que se aplica (vacío = toda la tienda). |

**Tabla: kora_bag**. Bolsa de la compra.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador interno. |
| uuid | VARCHAR(36) | — | Identificador público de la bolsa (único). |
| user_id | INTEGER | FK → res_users.id | Cliente (vacío si es de un visitante). |
| promotion_id | INTEGER | FK → kora_promotion.id | Código promocional aplicado. |
| order_id | INTEGER | FK → sale_order.id | Pedido generado al pagarla. |
| state | VARCHAR(10) | — | `ACTIVE`, `PAID` o `EXPIRED`. |
| expires_at | TIMESTAMP | — | Hasta cuándo se reserva el stock. |
| stripe_payment_intent | VARCHAR(64) | — | Identificador del cobro en Stripe. |

**Tabla: kora_bag_line**. Artículos de la bolsa.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| bag_id | INTEGER | FK → kora_bag.id | Bolsa. |
| product_id | INTEGER | FK → product_product.id | Producto y talla. |
| quantity | INTEGER | — | Unidades. |

**Tabla: sale_order** (estándar de Odoo, ampliada). Pedido de venta.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| name | VARCHAR(20) | — | Número de pedido, formato `KOR-000123`. |
| partner_id | INTEGER | FK → res_partner.id | Cliente al que se factura. |
| kora_user_id | INTEGER | FK → res_users.id | Cuenta del cliente en la tienda. |
| kora_bag_id | INTEGER | FK → kora_bag.id | Bolsa de origen. |
| kora_promotion_id | INTEGER | FK → kora_promotion.id | Código promocional usado. |
| date_order | TIMESTAMP | — | Fecha del pedido. |
| state | VARCHAR(10) | — | Estado en Odoo: borrador, confirmado o cancelado. |
| amount_untaxed | NUMERIC(12,2) | — | Base imponible. |
| amount_tax | NUMERIC(12,2) | — | IVA. |
| amount_total | NUMERIC(12,2) | — | Total. |
| kora_discount | NUMERIC(12,2) | — | Descuento aplicado. |
| kora_status | VARCHAR(12) | — | Estado del envío: `PENDING`, `SHIPPED`, `IN_TRANSIT` o `DELIVERED`. |
| kora_delivery_days | INTEGER | — | Días estimados de entrega. |
| kora_shipping_address | VARCHAR(255) | — | Dirección de envío. |
| kora_payment_intent | VARCHAR(64) | — | Cobro de Stripe. |
| kora_payment_state | VARCHAR(10) | — | `none`, `pending` o `paid`. |
| kora_amount_paid | NUMERIC(12,2) | — | Importe cobrado por Stripe. |
| kora_confirmation_sent | BOOLEAN | — | El correo de confirmación ya se ha enviado. |

**Tabla: sale_order_line** (estándar de Odoo). Líneas del pedido.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| order_id | INTEGER | FK → sale_order.id | Pedido. |
| product_id | INTEGER | FK → product_product.id | Producto y talla vendidos. |
| product_uom_qty | NUMERIC(12,2) | — | Cantidad. |
| price_unit | NUMERIC(12,2) | — | Precio unitario. |
| price_subtotal | NUMERIC(12,2) | — | Subtotal sin IVA. |

**Tabla: payment_transaction** (estándar de Odoo). Pago con Stripe.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| partner_id | INTEGER | FK → res_partner.id | Cliente que paga. |
| reference | VARCHAR(30) | — | Referencia interna del pago. |
| provider_reference | VARCHAR(64) | — | Identificador del cobro en Stripe. |
| amount | NUMERIC(12,2) | — | Importe. |
| state | VARCHAR(10) | — | Estado: pendiente, hecho, cancelado o error. |

**Tabla: sale_order_transaction_rel** (estándar de Odoo). Relación N:M entre pedidos y pagos.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| sale_order_id | INTEGER | PK, FK → sale_order.id | Pedido. |
| transaction_id | INTEGER | PK, FK → payment_transaction.id | Pago. |

**Tabla: account_move** (estándar de Odoo). Factura del cliente.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| partner_id | INTEGER | FK → res_partner.id | Cliente facturado. |
| name | VARCHAR(20) | — | Número de factura. |
| move_type | VARCHAR(20) | — | Tipo de documento (`out_invoice`, factura de cliente). |
| invoice_date | DATE | — | Fecha de la factura. |
| invoice_origin | VARCHAR(20) | — | Número del pedido de origen. |
| amount_untaxed | NUMERIC(12,2) | — | Base imponible. |
| amount_tax | NUMERIC(12,2) | — | Cuota de IVA. |
| amount_total | NUMERIC(12,2) | — | Total. |
| state | VARCHAR(10) | — | Borrador, contabilizada o cancelada. |

**Tabla: account_move_line** (estándar de Odoo). Líneas de la factura.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| move_id | INTEGER | FK → account_move.id | Factura. |
| product_id | INTEGER | FK → product_product.id | Producto facturado. |
| quantity | NUMERIC(12,2) | — | Cantidad. |
| price_unit | NUMERIC(12,2) | — | Precio unitario. |
| price_subtotal | NUMERIC(12,2) | — | Subtotal sin IVA. |

**Tabla: sale_order_line_invoice_rel** (estándar de Odoo). Relación N:M entre las líneas de pedido y las de factura.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| order_line_id | INTEGER | PK, FK → sale_order_line.id | Línea de pedido. |
| invoice_line_id | INTEGER | PK, FK → account_move_line.id | Línea de factura. |

#### Atención al cliente y seguridad (tablas independientes)

**Tabla: kora_contact_report**. Mensajes del formulario de contacto.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| name | VARCHAR(100) | — | Nombre de quien escribe. |
| email | VARCHAR(150) | — | Correo de respuesta. |
| subject | VARCHAR(150) | — | Asunto. |
| message | TEXT | — | Mensaje. |
| status | VARCHAR(10) | — | `PENDING`, `READ` o `REPLIED`. |
| admin_reply | TEXT | — | Respuesta del gestor. |
| replied_at | TIMESTAMP | — | Fecha de la respuesta. |

**Tabla: kora_two_factor_code**. Códigos de verificación en dos pasos.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| email | VARCHAR(150) | — | Correo de la cuenta. |
| code | VARCHAR(6) | — | Código de 6 cifras. |
| expires_at | TIMESTAMP | — | Caducidad (10 minutos). |
| used | BOOLEAN | — | Ya se ha usado o se ha anulado. |
| attempts | INTEGER | — | Intentos fallidos (a los 5 se anula). |

**Tabla: kora_revoked_token**. Sesiones cerradas.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| jti | VARCHAR(32) | — | Identificador de la sesión anulada (único). |
| expires_at | TIMESTAMP | — | Cuándo habría caducado; después se borra. |

**Tabla: kora_rate_limit**. Registro para limitar los intentos.

| Campo | Tipo | Clave | Descripción |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| action | VARCHAR(30) | — | Acción limitada (`login`, `2fa_verify`, `forgot_password`...). |
| key | VARCHAR(160) | — | IP o correo que hace el intento. |
| create_date | TIMESTAMP | — | Momento del intento (se borra a las 24 horas). |

### 5.3 Relaciones

| Relación | Cardinalidad | Explicación |
|---|---|---|
| res_partner — res_users | 1 : 0..1 | Cada usuario tiene un contacto; un contacto puede no tener cuenta. |
| res_users — kora_password_reset_token | 1 : N | Un usuario puede pedir varios enlaces (solo el último es válido). |
| res_users — kora_wishlist / kora_review | 1 : N | Un cliente guarda muchos favoritos y escribe muchas reseñas. |
| res_users — kora_bag | 0..1 : N | Una bolsa puede ser de un visitante (sin usuario) o de un cliente. |
| res_users — sale_order | 1 : N | Un cliente hace muchos pedidos. |
| res_partner — sale_order / account_move / payment_transaction | 1 : N | El contacto es el cliente del pedido, de la factura y del pago. |
| product_template — product_product | 1 : 1..N | Un producto tiene una variante por talla. |
| product_attribute_value — product_product | 1 : N | Una talla está en muchas variantes. |
| product_template — kora_product_image / kora_review / kora_wishlist | 1 : N | Un producto tiene muchas fotos, reseñas y apariciones en favoritos. |
| kora_bag — kora_bag_line | 1 : 1..N | Una bolsa con contenido tiene al menos un artículo. |
| product_product — kora_bag_line / sale_order_line / account_move_line | 1 : N | Una talla concreta aparece en muchas bolsas, pedidos y facturas. |
| kora_promotion — kora_bag / sale_order | 0..1 : N | Un código se aplica a muchas bolsas y pedidos; una bolsa tiene como máximo un código. |
| kora_bag — sale_order | 0..1 : 0..1 | Una bolsa pagada genera un pedido. |
| sale_order — sale_order_line | 1 : 1..N | Un pedido tiene al menos una línea. |
| sale_order — payment_transaction | N : M | Mediante `sale_order_transaction_rel`. |
| account_move — account_move_line | 1 : 1..N | Una factura tiene al menos una línea. |
| sale_order_line — account_move_line | N : M | Mediante `sale_order_line_invoice_rel`. Así se sabe qué factura corresponde a cada pedido. |

### 5.4 Diagrama entidad-relación

El diagrama representa las mismas tablas, los mismos campos y las mismas relaciones documentadas en los apartados 5.2 y 5.3. Se usa la notación de «pata de gallo»:

- `||` significa «uno y solo uno»;
- `o|` significa «cero o uno»;
- `o{` significa «cero o muchos»;
- `|{` significa «uno o muchos».

![Diagrama entidad-relación de KORA](img/es/diagrama-er.png)

Las cuatro tablas de atención al cliente y de seguridad no tienen claves foráneas: se relacionan con los usuarios por el correo o por la sesión, no por una clave.

![Tablas independientes](img/es/diagrama-er-independents.png)

---

## 6. Diseño de la interfaz

### 6.1 Pantallas

La web tiene 16 pantallas funcionalmente distintas. Todas comparten la misma cabecera y el mismo pie de página:

- **Cabecera:** logotipo; menú Hombre · Mujer · Niños · SNKRS; iconos de búsqueda, favoritos, bolsa y perfil (o «Entrar | Registro» si no hay sesión).
- **Pie de página:** enlaces informativos y legales.

La gestión de la tienda no tiene pantallas propias en la web: se hace con las vistas de Odoo (apartado 6.4).

| Núm. | Pantalla | Dirección | Roles |
|---|---|---|---|
| 01 | Inicio | `/` | Todos |
| 02 | Categoría | `/shop/men`, `/shop/women`, `/shop/kids`, `/shop/sneakers` | Todos |
| 03 | Búsqueda y filtros | `/search` | Todos |
| 04 | Ficha de producto | `/search/{id}` | Todos |
| 05 | Acceso y verificación en dos pasos | `/auth`, `/auth/login` | Visitante |
| 06 | Registro | `/auth/register` | Visitante |
| 07 | Recuperar, restablecer y cambiar la contraseña | `/forgot-password`, `/reset-password`, `/change-password` | Visitante / Cliente |
| 08 | Bolsa | `/bag` | Todos |
| 09 | Pago | `/checkout` | Cliente |
| 10 | Confirmación del pago | `/checkout/success` | Cliente |
| 11 | Perfil | `/profile` | Cliente |
| 12 | Mis pedidos | `/pedidos` | Cliente |
| 13 | Detalle del pedido y factura | `/pedidos/{id}` | Cliente |
| 14 | Favoritos | `/wishlist` | Cliente |
| 15 | Contacto | `/footer/contactUs` | Todos |
| 16 | Páginas informativas | `/footer/...` | Todos |

### 6.2 Wireframes

Los wireframes son de baja fidelidad: muestran la estructura y los elementos de cada pantalla, no el aspecto visual definitivo. Las notas con borde rojo discontinuo indican los estados especiales: errores, listas vacías y confirmaciones.

![Wireframe 01: Inicio](img/es/wf-01-inici.png)

![Wireframe 02: Categoría](img/es/wf-02-categoria.png)

![Wireframe 03: Búsqueda y filtros](img/es/wf-03-cerca.png)

![Wireframe 04: Ficha de producto](img/es/wf-04-producte.png)

![Wireframe 05: Acceso y verificación en dos pasos](img/es/wf-05-acces.png)

![Wireframe 06: Registro](img/es/wf-06-registre.png)

![Wireframe 07: Contraseña](img/es/wf-07-contrasenya.png)

![Wireframe 08: Bolsa](img/es/wf-08-bossa.png)

![Wireframe 09: Pago](img/es/wf-09-pagament.png)

![Wireframe 10: Confirmación](img/es/wf-10-confirmacio.png)

![Wireframe 11: Perfil](img/es/wf-11-perfil.png)

![Wireframe 12: Mis pedidos](img/es/wf-12-comandes.png)

![Wireframe 13: Detalle del pedido y factura](img/es/wf-13-comanda.png)

![Wireframe 14: Favoritos](img/es/wf-14-preferits.png)

![Wireframe 15: Contacto](img/es/wf-15-contacte.png)

![Wireframe 16: Páginas informativas](img/es/wf-16-informativa.png)

### 6.3 Navegación

Desde el inicio, el cliente llega al producto por las categorías o por la búsqueda, y sigue el camino **producto → bolsa → pago → confirmación**. Si intenta pagar, guardar favoritos o escribir una reseña sin sesión, la web lo lleva al acceso. Una vez ha iniciado sesión, tiene acceso al perfil, a los pedidos, a los favoritos y al cambio de contraseña.

![Mapa de navegación](img/es/navegacion.png)

### 6.4 Pantallas de gestión (Odoo)

El personal trabaja en la interfaz de Odoo, en el menú **Kora**:

- **Pedidos**;
- **Catálogo:** productos, stock por talla, promociones, reseñas;
- **Clientes:** clientes, bolsas, favoritos;
- **Mensajes de contacto**;
- **Cobros:** pagos de Stripe, facturas, pagos sin completar;
- **Configuración:** ajustes, Stripe.

Son vistas estándar de Odoo (lista, formulario y búsqueda) adaptadas a la tienda, así que no hay que diseñarlas desde cero. Estos son algunos ejemplos:

![Pedidos en Odoo](../img/odoo-pedidos.png)

![Fotos y tallas de un producto en Odoo](../img/odoo-producto-fotos.png)

![Configuración de la tienda en Ajustes > Kora](../img/odoo-ajustes-kora.png)

### 6.5 Correos y factura

Los correos y la factura en PDF también forman parte de la interfaz que ve el cliente. Comparten un diseño: tarjeta blanca sobre fondo lila claro, logotipo centrado y botón lila. Los correos son:

- código de verificación;
- restablecer la contraseña;
- contraseña actualizada;
- pedido confirmado, con la factura adjunta;
- cambio de estado del pedido;
- respuesta a un mensaje de contacto.

![Correo de pedido confirmado](../img/correo-pedido.png)

![Factura en PDF](../img/factura.png)

---

## 7. Tecnologías y organización del desarrollo

### 7.1 Tecnologías y herramientas

| Elemento | Tecnología o herramienta | Justificación |
|---|---|---|
| Interfaz web | **Next.js 16**, React 19, TypeScript, Tailwind CSS 4 | Es la web existente del proyecto. Next.js permite tener una parte de servidor que guarda la sesión en cookies protegidas y hace de puente con Odoo. |
| Backend | **Odoo 19 Community** (Python 3) | Trae ventas, facturación, contabilidad, clientes y pagos ya hechos, y una interfaz de gestión completa. Es de código abierto y gratuito. |
| Módulo propio | **`kora_api`** (Python, XML, QWeb) | Contiene la API REST compatible con Spring, los campos y las tablas de la tienda, los correos, la factura y las pantallas del menú *Kora*. |
| Base de datos | **PostgreSQL 17** | Es la base de datos que usa Odoo. Es relacional, robusta y gratuita. |
| Pagos | **Stripe** (módulo oficial de Odoo) | Cobro con tarjeta sin que los datos pasen por la tienda. Tiene un modo de pruebas gratuito. |
| Inicio de sesión social | **Google** y **Facebook** (OAuth 2.0, NextAuth) | Facilita el registro. Odoo verifica el token directamente con el proveedor. |
| Correo | **SMTP** (Gmail); **Mailpit** en desarrollo | Envío de los correos. Mailpit los recoge en local sin enviarlos. |
| Autenticación de la API | **JWT** firmado (HS256) | Es el mismo formato que usaba Spring, por eso la web no cambia. |
| Contenedores | **Docker** y Docker Compose | Arranca la base de datos, Odoo, el correo de pruebas y la web con una sola orden, igual en todos los ordenadores. |
| Publicación | **Oracle Cloud *Always Free*** o **Tailscale Funnel** | Alojamiento gratuito con HTTPS. |
| Pruebas | Pruebas de Odoo (`unittest`), **Playwright** | 69 pruebas automáticas del módulo y pruebas de extremo a extremo y de seguridad con navegador. |
| Desarrollo | Visual Studio Code, Git Bash, Docker Desktop | Edición del código y ejecución en local. |
| Control de versiones | **Git y GitHub** (rama `main`) | Historial de cambios. Hay dos repositorios: `Odoo-Kora` y `Frontend_Kora`. |
| Documentación | Markdown, Pandoc (Word) | Guías técnicas y documentos funcionales. |
| App Android *(opcional)* | **Capacitor** o **Trusted Web Activity** (Android Studio) | Envuelve la web existente sin duplicar su código. |

### 7.2 Arquitectura general

La arquitectura tiene tres capas y varios servicios externos.

1. **Navegador (o app Android).** Muestra la web. Nunca ve el token de sesión.
2. **Servidor de la web (Next.js).** Sirve las páginas y hace de puente único hacia Odoo (`/api/odoo/...`):
   - añade la sesión del cliente desde una cookie *httpOnly*;
   - solo deja pasar las rutas de la tienda;
   - rechaza las peticiones de otras webs.
3. **Odoo con el módulo `kora_api`.** Recibe las peticiones de la API REST y aplica las reglas de negocio: stock, precios, promociones y pagos. Guarda los datos en **PostgreSQL**. El personal entra directamente por la interfaz de Odoo.
4. **Servicios externos:**
   - **Stripe** cobra y avisa a Odoo del pago con un *webhook*;
   - **Google y Facebook** confirman la identidad;
   - el **servidor SMTP** envía los correos.

![Arquitectura general](img/es/arquitectura.png)

Ejemplo del recorrido de una compra:

1. La web pide a Odoo que prepare el cobro.
2. El cliente escribe la tarjeta en el formulario de Stripe y Stripe cobra.
3. Stripe avisa a Odoo.
4. Odoo comprueba el importe, confirma el pedido, crea la factura, registra el cobro y envía el correo con el PDF.

### 7.3 Organización del trabajo

El proyecto lo desarrolla **una sola persona (JordiMon11)**, que hace de analista, de desarrollador del backend y de la web, y de responsable de las pruebas y de la documentación.

El trabajo se organiza por bloques funcionales, en este orden:

1. **Análisis del proyecto de partida:** inventario de las rutas de la API de Spring, de los errores y de las partes a medio hacer.
2. **Infraestructura:** Docker con PostgreSQL, Odoo y Mailpit; esqueleto del módulo `kora_api`.
3. **API de autenticación y cuentas:** JWT, registro, inicio de sesión, 2FA, recuperación de contraseña, Google y Facebook.
4. **Catálogo:** productos, tallas, stock, fotos en Odoo, búsqueda y filtros, reseñas y favoritos.
5. **Compra:** bolsa, promociones, pago con el módulo oficial de Stripe, pedido, factura y cobro.
6. **Correos y factura:** plantillas con diseño común y factura conforme a la normativa.
7. **Gestión en Odoo:** menú *Kora*, *Ajustes > Kora*, y retirada del panel `/admin` de la web.
8. **Migración de datos** de Spring a Odoo.
9. **Reorganización y seguridad de la web:** conexión única, ningún valor fijo, sesión en cookies protegidas.
10. **Pruebas y documentación.**
11. *(Opcional)* **Aplicación Android.**

Cada bloque se cierra con sus pruebas automáticas y se sube a GitHub. La planificación temporal detallada y el seguimiento de las tareas se tratan en la fase de planificación.

---

## 8. Análisis de riesgos

| Riesgo | Probabilidad | Impacto | Respuesta |
|---|---|---|---|
| Curva de aprendizaje de Odoo (ORM, vistas, módulos de pago) | Alta | Alto | Empezar por un módulo pequeño; seguir la documentación oficial; aprovechar los módulos estándar en vez de reprogramarlos. |
| La web deja de funcionar porque la API de Odoo no responde igual que la de Spring | Media | Alto | Mantener las mismas rutas y formatos; escribir pruebas de paridad que comparen las respuestas. |
| Errores en los pagos (cobro sin pedido o pedido sin cobro) | Media | Alto | Usar el módulo oficial de Stripe; confirmar solo cuando avisa Stripe; comprobar el importe; probarlo en modo de pruebas y con `stripe listen` en local. |
| Pérdida o corrupción de datos al migrar desde Spring | Media | Alto | Importar sobre una copia; conservar los identificadores antiguos (`kora_legacy_id`); comprobar los recuentos; repetir la importación sin duplicar. |
| Vulnerabilidades de seguridad (robo de sesión, fuerza bruta, falsificación) | Media | Alto | 2FA en el servidor, cookies *httpOnly*, protección CSRF, límites de intentos, pruebas de ataque automatizadas. |
| Los correos no llegan o llegan a spam | Media | Medio | Configurar bien el remitente de Gmail con una contraseña de aplicación; incluir versión en texto plano; probarlo con Mailpit y con el asistente de correos de prueba. |
| Dependencia de servicios externos (Stripe, Google, Facebook, Gmail) | Baja | Medio | Configuración en *Ajustes > Kora*; mensajes de error claros; la tienda funciona aunque el inicio de sesión social no esté configurado. |
| Problemas en el despliegue gratuito (registro en Oracle, puertos, HTTPS) | Media | Medio | Plan alternativo con Tailscale Funnel; todo con Docker para que funcione igual en todas partes; guía paso a paso. |
| Retrasos en el desarrollo | Media | Alto | Priorizar los requisitos obligatorios; dejar la app Android como opcional; cerrar cada bloque con pruebas antes de empezar otro. |
| Diferencias entre entornos (Windows, Docker Desktop, rutas) | Media | Bajo | Documentar los pasos para Windows y Git Bash; arrancar siempre desde la carpeta correcta. |
| Cambios en los requisitos durante el proyecto | Media | Medio | Analizar su impacto antes de incorporarlos; registrarlos en el CHANGELOG. |

---

## 9. Validación y criterios de éxito

### 9.1 Requisitos funcionales

| Código | Requisito | Criterio de aceptación | Prueba |
|---|---|---|---|
| RF1 | Consultar el catálogo | Se muestran todos los productos publicados, y solo esos. | Publicar y despublicar un producto en Odoo y comprobar que aparece y desaparece de la web. |
| RF2 | Filtrar y ordenar | Los resultados cumplen todos los filtros elegidos y salen en el orden pedido. | Filtrar por categoría, marca y precio máximo, ordenar por precio y revisar los resultados. |
| RF3 | Buscar por texto | Se muestran los productos que contienen el texto; si no hay ninguno, aparece el mensaje de sin resultados. | Buscar un nombre que existe y uno que no. |
| RF4 | Ficha de producto | Se muestran las fotos, el precio con IVA, las tallas con su stock y las reseñas. Las tallas sin stock no se pueden elegir. | Abrir un producto con una talla sin stock. |
| RF5 | Destacados y novedades | Los productos marcados como destacados salen en el inicio. | Marcar un producto como destacado en Odoo y comprobar el inicio. |
| RF6 | Registro | Se crea la cuenta y se inicia la sesión. Se rechazan los nombres de usuario ocupados y las contraseñas débiles. | Registrarse con datos válidos, con un nombre de usuario repetido y con una contraseña débil. |
| RF7 | Comprobar el correo | Un correo existente lleva al inicio de sesión; uno nuevo, al registro. | Probarlo con los dos tipos de correo. |
| RF8 | Inicio de sesión con 2FA | Sin el código correcto no hay sesión, ni desde la web ni llamando directamente a la API. | Iniciar sesión con un código correcto, con uno incorrecto y con uno caducado; llamar a `/auth/login` directamente y comprobar que no devuelve ninguna sesión. |
| RF9 | «Recuérdame» | El mismo dispositivo entra sin código durante 30 días; una cookie falsificada o de otra cuenta no sirve. | Repetir el inicio de sesión con la cookie válida y con una falsificada. |
| RF10 | Google y Facebook | La sesión se inicia con una cuenta real; un token falso se rechaza. | Iniciar sesión con Google y con Facebook; enviar a la API un token inventado. |
| RF11 | Restablecer la contraseña | El enlace funciona una sola vez, durante 30 minutos; pedir uno nuevo anula el anterior. | Usar el enlace dos veces; usarlo después de pedir otro. |
| RF12 | Cambiar la contraseña | La contraseña nueva funciona, llega el correo de aviso y las demás sesiones se cierran. | Cambiarla y comprobar una segunda sesión abierta. |
| RF13 | Editar el perfil | Los datos y la foto se guardan en Odoo y se mantienen al volver a entrar. | Editarlos, cerrar la sesión y volver a entrar. |
| RF14 | Cerrar la sesión | La sesión deja de valer al momento, aunque alguien hubiera copiado el token. | Copiar el token, cerrar la sesión y usarlo. |
| RF15 | Añadir a la bolsa | El artículo se añade y el stock disponible baja; no se puede añadir más de lo que hay en stock. | Añadir más unidades que el stock. |
| RF16 | Modificar la bolsa | Las cantidades y el total se actualizan. | Cambiar cantidades y quitar un artículo. |
| RF17 | Reserva y caducidad | Cuando la bolsa caduca, el stock se recupera. | Dejar caducar una bolsa y comprobar el stock. |
| RF18 | Código promocional | El descuento se aplica si el código es válido; se rechaza si está caducado, inactivo, agotado o por debajo del importe mínimo. | Probar cada caso. |
| RF19 | Pagar con Stripe | Se puede pagar con la tarjeta de pruebas y se muestra la confirmación. | Pagar con la tarjeta de pruebas de Stripe y con una rechazada. |
| RF20 | Pedido, factura y correo | Tras el pago hay en Odoo un pedido confirmado, una factura y un cobro, y el cliente recibe el correo con el PDF. | Hacer una compra y revisar Odoo y la bandeja de entrada. |
| RF21 | Comprobar el importe | Si el importe cobrado no coincide, el pedido no se confirma. | Simular un aviso de Stripe con un importe distinto. |
| RF22 | Lista de pedidos | El cliente ve solo sus pedidos, con el estado correcto. | Comparar la lista con los pedidos del cliente en Odoo. |
| RF23 | Detalle y factura | El detalle coincide con el pedido y el PDF se descarga. | Abrir un pedido y descargar su factura. |
| RF24 | Correo de cambio de estado | Cada cambio de estado envía un correo con el progreso. | Cambiar el estado en Odoo y revisar el correo. |
| RF25 | Favoritos | Se pueden añadir y quitar, y se conservan entre sesiones. | Añadir, cerrar la sesión, volver a entrar y quitar. |
| RF26 | Reseñas | Solo un usuario registrado puede publicar; la valoración tiene que ser de 1 a 5; cada uno solo puede eliminar las suyas. | Intentarlo sin sesión, con una valoración fuera de rango y eliminando la reseña de otro usuario. |
| RF27 | Contacto | El mensaje llega a Odoo como pendiente. | Enviar el formulario y revisar *Kora > Mensajes de contacto*. |
| RF28 | Gestionar productos | Los cambios hechos en Odoo se ven en la web. | Crear un producto con fotos y tallas y consultarlo en la web. |
| RF29 | Gestionar pedidos | Se puede cambiar el estado y consultar la factura y el cobro de cada pedido. | Revisar un pedido pagado en Odoo. |
| RF30 | Gestionar promociones | Un código creado funciona en la web; desactivado, ya no funciona. | Crear un código, aplicarlo, desactivarlo y volver a aplicarlo. |
| RF31 | Responder mensajes | El cliente recibe la respuesta y el mensaje queda como respondido. | Responder un mensaje desde Odoo. |
| RF32 | Moderar y consultar | El gestor ve y puede eliminar reseñas, y ve clientes, bolsas y favoritos. | Eliminar una reseña y comprobar la web. |
| RF33 | Configuración | Los cambios en *Ajustes > Kora* se aplican sin tocar archivos. | Cambiar el correo remitente y enviar un correo. |
| RF34 | Correos de prueba | Llegan los 9 correos a la dirección indicada y no se guardan datos de prueba. | Usar el asistente y comprobar la bandeja y Odoo. |
| RF35 | Migración | Los recuentos de datos coinciden y los clientes entran con su contraseña de siempre. | Importar una copia de la base de datos de Spring e iniciar sesión con una cuenta antigua. |
| RF36 *(opcional)* | App Android | La aplicación se instala y permite comprar como en la web. | Instalar el APK en un móvil y hacer una compra de prueba. |

### 9.2 Requisitos no funcionales

| Requisito | Criterio de aceptación | Prueba |
|---|---|---|
| RNF1 Adaptable | Las pantallas principales se pueden usar sin desplazamiento horizontal de 360 px a 1920 px. | Revisarlas con las herramientas de desarrollador del navegador en varios anchos. |
| RNF2 Rendimiento | Catálogo y producto en menos de 3 s. | Medirlo con Lighthouse y con la pestaña *Network*, simulando una conexión de 20 Mb/s. |
| RNF3 Hash de contraseñas | No hay ninguna contraseña en texto plano en la base de datos; una cuenta de Spring entra y pasa al formato de Odoo. | Consultar `res_users.password` e iniciar sesión con una cuenta migrada. |
| RNF4 Contraseñas fuertes | Se rechazan las contraseñas que no cumplen la política. | Registrarse con contraseñas débiles. |
| RNF5 2FA en el servidor | Ninguna ruta de la API da una sesión solo con la contraseña. | Prueba automática y llamada directa a la API. |
| RNF6 Sesión protegida | `document.cookie`, `localStorage` y las respuestas que ve la página no contienen el token; las cookies son *httpOnly* y *SameSite*. | Prueba de ataque con Playwright. |
| RNF7 Otras webs | Las peticiones desde otro origen reciben un 403; cabeceras `X-Frame-Options: DENY` y `frame-ancestors 'none'`. | Enviar peticiones con un `Origin` ajeno y revisar las cabeceras. |
| RNF8 Límite de intentos | Superado el límite, la respuesta es 429; 5 códigos fallidos anulan el código. | Prueba automática con intentos repetidos. |
| RNF9 Pagos seguros | La tienda nunca recibe el número de la tarjeta; el pedido solo se confirma con el importe correcto. | Revisar las peticiones de la página de pago; prueba automática del importe. |
| RNF10 HTTPS | En producción, todas las direcciones van por HTTPS y las cookies llevan `Secure`. | Revisar el certificado y las cookies en la web publicada. |
| RNF11 Privacidad | La respuesta de recuperación es igual exista o no el correo; en la base de datos solo está la huella. | Prueba automática y consulta de `kora_password_reset_token`. |
| RNF12 Correos | Se ven bien en Gmail y Outlook, en ordenador y móvil, y tienen versión en texto. | Enviarlos con el asistente y abrirlos en cada cliente de correo. |
| RNF13 Factura legal | El PDF contiene todos los datos obligatorios. | Revisar una factura con la lista del Real Decreto 1619/2012. |
| RNF14 Accesibilidad | Los formularios de compra y de acceso se pueden completar solo con el teclado. | Recorrerlos con Tab e Intro; revisarlo con Lighthouse (Accesibilidad). |
| RNF15 Compatibilidad de la API | Las respuestas tienen los mismos campos y formatos que las de Spring. | Pruebas automáticas de paridad. |
| RNF16 Mantenibilidad | No hay valores de configuración en el código; todas las pruebas pasan. | Revisar el código y ejecutar las pruebas del módulo. |
| RNF17 Puesta en marcha | En un ordenador nuevo, el sistema funciona siguiendo la guía. | Clonar los repositorios, ejecutar `docker compose up -d` y abrir la tienda. |

La validación se hace con tres tipos de prueba:

- **pruebas automáticas del módulo** (`odoo-bin --test-tags /kora_api`);
- **pruebas de extremo a extremo y de seguridad con navegador** (Playwright);
- **pruebas manuales** con el modo de pruebas de Stripe y con Mailpit.

Los resultados obtenidos se documentarán durante el desarrollo, en la memoria del proyecto.

---

## 10. Síntesis y cierre

El proyecto consiste en **convertir Odoo 19 en el backend de la tienda online KORA** mediante un módulo propio, `kora_api`, y en **reorganizar y corregir la web existente**. La solución sustituye un servidor Spring Boot con errores y partes a medio hacer por un ERP completo. Cada compra se convierte en un pedido real, con el cobro de Stripe, una factura legal en PDF y el registro en la contabilidad. Toda la gestión (catálogo, stock por talla, pedidos, promociones, clientes, mensajes y configuración) se hace desde la interfaz de Odoo, sin programar y sin el panel `/admin` de la web.

Para los clientes, la tienda ofrece el recorrido completo: consultar y buscar en el catálogo, elegir talla, aplicar códigos promocionales, pagar con tarjeta, seguir el estado del pedido y descargar la factura. La seguridad de la cuenta está reforzada:

- verificación en dos pasos exigida por el servidor;
- sesiones que la página no puede leer y que se anulan al cerrar la sesión o al cambiar la contraseña;
- enlaces de recuperación seguros;
- límites de intentos.

Técnicamente, la solución se basa en Next.js para la web, Odoo 19 y PostgreSQL para el backend, Stripe para los pagos y Docker para la puesta en marcha. Todo es gratuito o de código abierto, y está publicado en GitHub.

El alcance se centra en la tienda y su gestión. No incluye la logística real de los envíos, otros métodos de pago, ni varias monedas o idiomas. Como ampliación opcional, si el calendario lo permite, se ofrecerá una aplicación Android que envuelva la web, para tener la tienda en el móvil sin duplicar el código.
