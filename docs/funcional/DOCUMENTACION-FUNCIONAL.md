# KORA: documentación funcional

| | |
|---|---|
| Proyecto | Tienda online KORA |
| Versión | 4.0 |
| Fecha | 11 de diciembre de 2026 |
| Autor | JordiMon11 |
| Para quién | Cualquier persona, sin conocimientos técnicos previos |

Este documento explica desde cero qué es KORA, cómo funciona por dentro, qué se ha hecho y cómo se usa y se configura. Se puede leer de principio a fin o ir directo a un apartado. Las palabras técnicas se explican la primera vez que aparecen y están todas en el [glosario](#15-glosario) del final.

## Índice

1. [Qué es KORA](#1-qué-es-kora)
2. [Las piezas del sistema](#2-las-piezas-del-sistema)
3. [Cómo encajan las piezas](#3-cómo-encajan-las-piezas)
4. [Qué se ha hecho](#4-qué-se-ha-hecho)
5. [Una compra, paso a paso](#5-una-compra-paso-a-paso)
6. [Fotos de productos y de perfil](#6-fotos-de-productos-y-de-perfil)
7. [Cuentas de cliente e inicio de sesión](#7-cuentas-de-cliente-e-inicio-de-sesión)
8. [Correos que envía la tienda](#8-correos-que-envía-la-tienda)
9. [Gestionar la tienda desde Odoo](#9-gestionar-la-tienda-desde-odoo)
10. [Configuración](#10-configuración)
11. [Seguridad](#11-seguridad)
12. [Cómo se ha comprobado que funciona](#12-cómo-se-ha-comprobado-que-funciona)
13. [Qué falta para abrir la tienda](#13-qué-falta-para-abrir-la-tienda)
14. [Preguntas frecuentes](#14-preguntas-frecuentes)
15. [Glosario](#15-glosario)
16. [Dónde está cada cosa](#16-dónde-está-cada-cosa)

---

## 1. Qué es KORA

KORA es una **tienda online de calzado**: zapatillas y zapatos de hombre, mujer, unisex y niños. En la web, los clientes pueden:

- Ver el catálogo, buscar y filtrar por género y marca.
- Ver cada producto con sus fotos, tallas, stock y reseñas.
- Crear una cuenta con email y contraseña, o entrar con Google o Facebook.
- Guardar productos en favoritos.
- Añadir productos a la bolsa (el carrito), aplicar un código de descuento y pagar con tarjeta.
- Consultar sus pedidos, ver en qué estado están y descargar la factura.
- Escribir reseñas y mensajes de contacto.

Los administradores de la tienda gestionan productos, stock, pedidos, clientes, promociones y cobros.

Al principio la tienda tenía dos partes:

- **La web** (lo que ve el cliente), hecha con Next.js.
- **El servidor** (lo que guarda los datos y hace los cálculos), hecho con Spring Boot (Java).

En este proyecto **el servidor Spring Boot se ha sustituido por Odoo**. La web sigue siendo la misma y se ve igual. Ahora todo lo de detrás (productos, clientes, pedidos, pagos, facturas, fotos y correos) se guarda y se gestiona en Odoo.

**Por qué Odoo:** Odoo es un programa de gestión de empresas (un ERP) que ya trae ventas, facturación, contabilidad, clientes e inventario. Con Spring había que programar todo eso a mano. Con Odoo se aprovecha lo que ya existe y la tienda se gestiona desde pantallas, sin tocar código.

---

## 2. Las piezas del sistema

| Pieza | Qué es | Para qué sirve en KORA |
|---|---|---|
| **Web (Next.js)** | El sitio que abren los clientes en el navegador | Mostrar la tienda y recoger lo que hace el cliente. No guarda datos: se los pide a Odoo |
| **Odoo 19** | Programa de gestión de empresas, de código abierto | El cerebro: guarda todo, calcula precios y descuentos, crea pedidos y facturas, envía correos |
| **Módulo `kora_api`** | Una extensión de Odoo programada para KORA | Hace que Odoo hable el mismo "idioma" que hablaba Spring, para que la web funcione sin cambios grandes |
| **PostgreSQL** | Base de datos | El "archivo" donde Odoo guarda la información |
| **Stripe** | Empresa que cobra pagos con tarjeta por Internet | Cobrar al cliente. Los datos de la tarjeta solo los ve Stripe |
| **Google y Facebook** | Proveedores de identidad | Permitir entrar en la tienda con esas cuentas |
| **Correo (Gmail)** | Servidor de correo saliente | Enviar los correos de la tienda |
| **Docker** | Programa que empaqueta aplicaciones | Arrancar Odoo y la base de datos con un solo comando, igual en cualquier ordenador |

---

## 3. Cómo encajan las piezas

```mermaid
flowchart LR
    C["Cliente<br/>(navegador)"] --> W["Web KORA<br/>Next.js"]
    W -->|"pide datos<br/>(API)"| O["Odoo<br/>+ módulo kora_api"]
    O --> DB[("Base de datos<br/>PostgreSQL")]
    C -->|"datos de la tarjeta"| S["Stripe"]
    O -->|"crea el cobro"| S
    S -->|"aviso: pago hecho<br/>(webhook)"| O
    W -->|"login"| G["Google / Facebook"]
    O -->|"comprueba el login"| G
    O -->|"correos"| M["Gmail"]
    A["Administrador"] --> O
```

En palabras:

1. El cliente usa la **web**.
2. Cada vez que la web necesita algo (la lista de productos, añadir a la bolsa, pagar...), se lo pide a **Odoo** por una **API**: una lista de "puertas" que la web puede llamar.
3. Odoo guarda y lee la información de la **base de datos**.
4. Para pagar, Odoo le pide a **Stripe** que prepare un cobro. El cliente escribe la tarjeta en un recuadro de Stripe y Stripe cobra.
5. Stripe **avisa a Odoo** cuando el pago está hecho. Odoo confirma el pedido, hace la factura y envía el correo.
6. El **administrador** entra en Odoo y lo gestiona todo desde allí.

---

## 4. Qué se ha hecho

### 4.1 Resumen

| Bloque | Qué se ha hecho |
|---|---|
| Sustituir Spring por Odoo | Las "puertas" (endpoints) que usa la tienda, con las mismas direcciones y las mismas respuestas. Las de administración se quitaron en la 4.3: la gestión se hace en Odoo |
| Compras | Cada compra es un **pedido de Odoo**, con su pago de Stripe, su factura y su cobro en contabilidad |
| Pagos | Integración con el **módulo oficial de Stripe de Odoo**, con comprobación del importe |
| Fotos | Todas las fotos (productos y perfiles) **se guardan en Odoo**. Ya no se usa Cloudinary ni otras webs |
| Login social | Google y Facebook funcionan y **Odoo comprueba** que el login es auténtico |
| Correos | Los 6 correos de la tienda con un diseño profesional común, y la factura en PDF adjunta |
| Números de pedido | Formato `KOR-000012`, igual en la web, los correos, la factura y Odoo |
| Promociones | Códigos de descuento aplicados al cobro real |
| Seguridad | Límite de intentos, código de verificación por email (2FA), contraseñas antiguas de Spring válidas |
| Migración | Script para pasar usuarios, productos, pedidos y contraseñas de Spring a Odoo conservando los números |
| Pantallas de Odoo | Menú **Kora** con todo lo de la tienda y **Ajustes > Kora** para configurarla |
| Web | Adaptada a Odoo en su propio repositorio (Frontend_Kora), arranca junto a Odoo con Docker |
| Pruebas | 59 pruebas automáticas y una prueba completa con navegador |
| Documentación | Guías técnicas (`docs/01` a `docs/12`) y este documento |

### 4.2 Cambios de la versión 4.0 (la última)

Se pidió que todo pasara por Odoo. Antes de la 4.0 había tres cosas que se hacían fuera:

| Antes (3.0) | Ahora (4.0) | Por qué es mejor |
|---|---|---|
| El pago se hacía con un código propio que hablaba con Stripe. Odoo solo sabía que el pago existía | Se usa el **módulo oficial de Stripe de Odoo**. El pago es una "transacción" de Odoo, con factura y cobro contable | La contabilidad cuadra sola, se pueden hacer reembolsos desde Odoo y lo mantiene Odoo |
| El pedido se creaba después de pagar | El pedido se crea **antes** de pagar (como presupuesto) y se confirma al cobrar | El cobro va ligado a un pedido concreto y su importe no se puede cambiar |
| Si Stripe no estaba configurado, se creaban pedidos sin cobrar | Sin Stripe **no se puede comprar** (salvo en modo desarrollo, activándolo a propósito) | No se regalan productos por un error de configuración |
| Las fotos nuevas podían ir a Cloudinary (web externa) | Todas las fotos están en Odoo. Las de Cloudinary se copian a Odoo | Todo en un sitio, entra en las copias de seguridad y no depende de otra empresa |
| Fotos de perfil en Cloudinary | Fotos de perfil en Odoo | Igual que arriba |
| Login con Google y Facebook: Odoo se fiaba del email que le pasaba la web | Odoo **pregunta a Google o Facebook** si el login es auténtico | Nadie puede hacerse pasar por otro cliente |
| La configuración se hacía solo en un archivo de texto (`.env`) | También desde pantallas de Odoo: **Ajustes > Kora** y **Kora > Configuración > Stripe** | No hace falta tocar archivos ni reiniciar |

---

## 5. Una compra, paso a paso

### 5.1 Lo que ve el cliente

1. Entra en la web y elige unas zapatillas y una talla.
2. Pulsa **Añadir a la bolsa**. La bolsa le guarda las zapatillas **30 minutos**: durante ese tiempo nadie más puede comprar esa unidad.
3. Abre la bolsa y, si tiene, escribe un **código de descuento**. El total baja.
4. Pulsa **Pagar**. Si no ha iniciado sesión, la web le pide que lo haga (la bolsa no se pierde).
5. Escribe los datos de la tarjeta en el recuadro de pago y confirma.
6. Si su banco lo pide, confirma el pago en el móvil (3D Secure).
7. Ve la página de **pedido confirmado** con su número, por ejemplo `KOR-000021`.
8. Recibe un correo de confirmación con la **factura en PDF**.
9. En **Mis pedidos** ve el pedido y, más adelante, cuándo se envía y se entrega.

### 5.2 Lo que pasa por detrás

```mermaid
sequenceDiagram
    participant C as Cliente
    participant W as Web
    participant O as Odoo
    participant S as Stripe
    C->>W: Pulsa "Pagar"
    W->>O: Prepara el pago de esta bolsa
    O->>O: Crea el pedido KOR-000021 (presupuesto)
    O->>S: Prepara un cobro de 89,91 € con referencia KOR-000021
    S-->>O: Código del cobro
    O-->>W: Código del cobro y clave pública de Stripe
    W->>C: Muestra el recuadro de la tarjeta (de Stripe)
    C->>S: Escribe la tarjeta y paga
    S->>O: Aviso firmado: "KOR-000021 pagado, 89,91 €"
    O->>O: Comprueba firma e importe
    O->>O: Confirma el pedido, crea la factura y registra el cobro
    O->>C: Correo con la factura PDF
    W->>O: ¿Está pagado el pedido?
    O-->>W: Sí: KOR-000021
    W->>C: "Pedido confirmado"
```

Explicación de cada paso:

| Paso | Qué hace Odoo | Dónde se ve en Odoo |
|---|---|---|
| Preparar el pago | Crea un **pedido de venta** en estado *presupuesto* con los productos de la bolsa y una línea de descuento si hay código | Kora > Cobros > Pagos sin completar |
| Pedir el cobro | Crea una **transacción de pago** y le pide a Stripe un *PaymentIntent* (una "orden de cobro") por el total del pedido | Kora > Cobros > Pagos de Stripe (estado *Borrador*) |
| Cambio de código | Si el cliente cambia el descuento con la página de pago abierta, Odoo actualiza el pedido y el importe en Stripe | |
| Aviso de Stripe | Recibe el **webhook** (un aviso automático de Stripe). Comprueba que viene de verdad de Stripe y que el importe es el del pedido | |
| Confirmar | El pedido pasa a *Pedido de venta*, la transacción a *Confirmado* | Kora > Pedidos |
| Facturar | Crea la **factura**, la valida y la marca como pagada con el cobro de Stripe | Kora > Cobros > Facturas |
| Cerrar | Cierra la bolsa, suma un uso al código de descuento y envía el correo de KORA | |

Si el aviso de Stripe tarda o no llega (por ejemplo en un ordenador de pruebas), cuando la web pregunta "¿está pagado?" Odoo consulta directamente a Stripe y hace lo mismo. Nunca se crean dos pedidos ni dos facturas.

### 5.3 Qué pasa si algo sale mal

| Situación | Qué pasa |
|---|---|
| La tarjeta se rechaza | Stripe muestra el error y el cliente puede probar otra tarjeta. No se crea ningún pedido confirmado |
| El cliente cierra la página antes de pagar | El presupuesto queda en "Pagos sin completar". A los 30 minutos la bolsa caduca, el stock vuelve y Odoo cancela el presupuesto y el cobro |
| El cliente paga pero cierra la página antes de volver | El aviso de Stripe confirma el pedido igualmente y el cliente recibe el correo |
| Alguien intenta pagar menos manipulando la web | No puede: el importe lo calcula Odoo. Si Stripe cobrara otro importe, Odoo no confirma el pedido |
| Stripe no está configurado | La página de pago muestra "Stripe no está activado en Odoo" y no se puede comprar |

### 5.4 Estados del pedido

Una vez pagado, el administrador mueve el pedido por estos estados. El cliente recibe un correo en cada cambio.

| Estado | Significado |
|---|---|
| Pendiente | Pagado, preparando el envío |
| Enviado | Ha salido del almacén |
| En tránsito | Lo lleva el transportista |
| Entregado | El cliente lo ha recibido |

---

## 6. Fotos de productos y de perfil

**Todas las fotos se guardan dentro de Odoo.** No se usa Cloudinary ni ninguna otra web externa.

| Foto | Cómo se sube | Dónde se guarda |
|---|---|---|
| Fotos de producto | En Odoo: Kora > Catálogo > Productos > abrir el producto > pestaña **Kora**. Se ordenan arrastrándolas | En el producto. La primera es la foto principal, la que se ve en las listas de Odoo |
| Foto de perfil | El cliente la sube en **Mi perfil** | En la ficha del cliente en Odoo |
| Foto de Google o Facebook | Al entrar por primera vez con Google o Facebook | Odoo la descarga y la guarda en la ficha del cliente |
| Fotos que había en Cloudinary o en Spring | Al migrar o al actualizar el módulo | Odoo las descarga y las guarda |

![Fotos de un producto en Odoo](../img/odoo-producto-fotos.png)

Detalles:

- Solo se aceptan imágenes de hasta 10 MB.
- Si al crear un producto se pega una dirección de una foto de Internet, Odoo la descarga y guarda una copia.
- Si alguna foto antigua no se pudo descargar (por ejemplo porque la web de origen estaba caída), el producto muestra el botón **Copiar fotos externas a Odoo** para volver a intentarlo.
- Como las fotos están en Odoo, **entran en las copias de seguridad**.

---

## 7. Cuentas de cliente e inicio de sesión

### 7.1 Formas de entrar

| Forma | Cómo funciona |
|---|---|
| Email y contraseña | El cliente escribe su email y su contraseña. Después recibe por correo un **código de 6 cifras** (verificación en dos pasos, 2FA) y lo escribe en la web. Si marca **Recuérdame**, ese dispositivo no vuelve a pedir el código durante 30 días |
| Google | Pulsa "Continuar con Google", elige su cuenta y vuelve a la tienda ya dentro |
| Facebook | Igual que Google, con su cuenta de Facebook |

### 7.2 Cómo se asegura Odoo de que el login con Google o Facebook es auténtico

1. El cliente entra en Google (o Facebook). Google le da a la web un **token**: un "pase" temporal que demuestra que esa persona acaba de entrar.
2. La web le pasa ese pase a Odoo.
3. Odoo **le pregunta a Google** si el pase es auténtico, si se emitió para la tienda KORA y cuál es el email de la persona.
4. Solo si Google lo confirma, Odoo deja entrar al cliente. Si es la primera vez, le crea la cuenta y guarda su foto.

Así nadie puede entrar con la cuenta de otro, aunque conozca su email. Antes (con Spring y hasta la 3.0) Odoo se fiaba del email que le decía la web.

Para que funcione hay que dar de alta la tienda en Google y en Facebook y poner los mismos identificadores en la web y en Odoo. Está explicado paso a paso en la [Guía de puesta en marcha](GUIA-PUESTA-EN-MARCHA.md).

### 7.3 Seguridad de la cuenta

| Medida | Qué protege |
|---|---|
| **El código de 6 cifras lo exige Odoo** | La contraseña sola no abre la sesión: Odoo solo la da con el código que llega al correo. Aunque alguien sepa la contraseña, no entra sin acceso al correo, ni siquiera llamando a Odoo sin pasar por la web |
| **Recuérdame firmado por Odoo** | El dispositivo de confianza es una firma de Odoo para esa cuenta, no se puede inventar. Solo vale con la contraseña correcta y caduca a los 30 días |
| **Cierre de sesiones** | Al cambiar o restablecer la contraseña se cierran todas las sesiones abiertas y se anulan los dispositivos de confianza |
| **Enlaces de recuperación seguros** | Odoo solo guarda la huella del enlace (no el enlace), dura 30 minutos, vale una vez y cada enlace nuevo anula los anteriores |
| **No se revela quién tiene cuenta** al recuperar la contraseña | La respuesta es la misma exista o no el correo |
| **Límite de intentos** | Login, códigos, recuperar y restablecer contraseña tienen límite por IP y por correo. El código se anula tras 5 fallos |
| **Contraseñas fuertes** | Mínimo 8 caracteres con mayúscula, minúscula, número y símbolo |
| **La página nunca ve la sesión** | El token de Odoo, el «Recuérdame» y el paso intermedio del código se guardan en cookies *httpOnly* que pone el servidor de la web: el JavaScript de la página (y cualquier script inyectado) no puede leerlos. Con HTTPS solo viajan cifradas |
| **Cerrar sesión de verdad** | Al cerrar sesión, Odoo anula ese token: aunque alguien lo hubiera copiado, deja de servir al momento |
| **Protección contra otras webs** | Las cookies son *SameSite* y la web rechaza (403) cualquier petición que venga de otra web. Tampoco se puede meter la tienda en un marco de otra página ni se envían las direcciones a otras webs |
| **Enlace de recuperación fuera del historial** | Al abrir el enlace del correo, el código desaparece de la barra de direcciones |
| **Google y Facebook comprobados por Odoo** | Ver el apartado 7.2 |
| **Aviso por correo** | Cada cambio de contraseña se avisa al cliente, con un botón para recuperarla si no ha sido él |

### 7.4 Otras funciones de la cuenta

- **Recuperar contraseña**: el cliente pide un enlace por correo, válido 30 minutos y de un solo uso. Si pide otro, el anterior deja de valer. El correo solo lleva el botón; si no funciona, el cliente pide un enlace nuevo desde la web.
- **Cambiar contraseña** desde el perfil. Se avisa por correo y se cierra la sesión en los demás dispositivos.
- **Contraseñas de Spring**: los clientes que ya tenían cuenta entran con su contraseña de siempre. Odoo la reconoce y la convierte a su formato en el primer acceso, sin que el cliente note nada.
- **Límite de intentos**: tras varios intentos fallidos de contraseña o de código, se bloquea un rato para evitar ataques. El código de 6 cifras se anula tras 5 fallos.
- **Roles**: cada cliente es *Usuario* o *Administrador* (Kora > Clientes > Rol Kora). En la web, un administrador puede borrar cualquier reseña. Todo lo demás se gestiona en Odoo: la web no tiene panel de administración.

---

## 8. Correos que envía la tienda

Todos los correos comparten el mismo diseño, con los colores de la web: fondo lila muy claro, una tarjeta blanca con esquinas redondeadas y el **logo de la tienda** arriba, el contenido centrado, botones lila y un pie con el correo de ayuda y el enlace a la tienda. Se leen bien en el ordenador y en el móvil.

- **Logo e imágenes dentro del correo.** El logo y los puntos del progreso del pedido viajan **dentro del propio correo**, así que se ven en Gmail, Outlook o el móvil sin pulsar "mostrar imágenes" y aunque Odoo no esté publicado en Internet. No se usan emojis.
- **Versión de texto.** Cada correo lleva también una versión en texto plano, para los programas de correo que no muestran HTML.
- El remitente y el correo de ayuda se configuran en **Ajustes > Kora**. Los textos se pueden cambiar en Odoo: **Ajustes > Técnico > Plantillas de correo** (las que empiezan por "Kora:").
- **Correos de prueba.** En **Ajustes > Kora > Correos de prueba**, el botón **Enviar correos de prueba** abre una ventana donde se escribe la dirección; al pulsar **Enviar** se mandan los 9 correos de la tienda con datos de ejemplo: código de verificación, restablecer contraseña, contraseña actualizada, pedido confirmado (con la factura en PDF), los cuatro estados del envío y la respuesta a un mensaje de contacto. El cliente, el pedido y los productos de ejemplo no se guardan. El aviso final dice por qué servidor han salido (si pone `mailpit`, están en http://localhost:8025 y no en Gmail).

![Correo de pedido confirmado](../img/correo-pedido.png)

![Correo de cambio de estado del pedido](../img/correo-estado.png)

**La factura en PDF** que se adjunta al correo de confirmación tiene el mismo estilo (logo centrado, datos de emisor y cliente en tarjetas lila, sin bordes en las tablas) y todo lo que exige la ley para una factura en España (Real Decreto 1619/2012, artículo 6):

| Dato obligatorio | Dónde sale |
|---|---|
| Número de factura correlativo | Arriba a la derecha. Es el número de la factura de Odoo: `FAC/2026/00001` |
| Fecha de expedición | Debajo del número |
| Emisor: razón social, NIF y domicilio | Bloque **Emisor**. Se rellena en Odoo: **Kora > Configuración > Ajustes**, apartado **Facturación** |
| Cliente: nombre y domicilio (y NIF si lo tiene) | Bloque **Cliente** |
| Fecha de la operación | Bloque **Pedido** (fecha del pedido) |
| Descripción, cantidad y precio unitario sin IVA | Tabla **Conceptos** |
| Tipo de IVA, base imponible y cuota | Totales y **Desglose del IVA** |
| Descuentos | Línea **Descuento** con el código usado |
| Importe total | **Total factura** |

Si el pedido está cobrado, lleva el sello **Pagada**. El correo de confirmación se envía en cuanto Odoo ha creado la factura, para que el PDF lleve su número.

**Importante:** sin NIF ni domicilio la factura no es válida. Mientras falten, el apartado **Facturación** de los ajustes muestra un aviso. El botón **Ver una factura de ejemplo** abre la factura del último pedido para comprobar cómo queda.

![Factura en PDF](../img/factura.png)

| Correo | Cuándo se envía |
|---|---|
| Código de verificación | Al iniciar sesión con email y contraseña |
| Restablecer contraseña | Al pedir "He olvidado mi contraseña" |
| Contraseña actualizada | Al cambiar o restablecer la contraseña |
| Pedido confirmado (con la factura PDF) | Al completarse el pago |
| Cambio de estado del pedido | Cuando en Odoo se pulsa **Marcar enviado**, **Marcar en tránsito** o **Marcar entregado** en el pedido |
| Respuesta a un mensaje de contacto | Cuando en Odoo se escribe la respuesta y se pulsa **Enviar respuesta** (Kora > Mensajes de contacto) |

Odoo tiene sus propios correos de "pedido confirmado" y "pago recibido". Para los pedidos de KORA están desactivados, para que el cliente no reciba correos repetidos.

En desarrollo, los correos no salen a Internet: se quedan en una bandeja de pruebas llamada **Mailpit** (`http://localhost:8025`).

---

## 9. Gestionar la tienda desde Odoo

Se entra en Odoo (en local, `http://localhost:8069`) con el usuario administrador. Todo lo de la tienda está en el menú **Kora**:

| Menú | Para qué sirve |
|---|---|
| **Pedidos** | Pedidos pagados. Con los botones de arriba se cambia el estado (Enviado, En tránsito, Entregado) y se avisa al cliente; en la pestaña Kora se ve el pago |
| **Catálogo > Productos** | Crear y editar productos: nombre, precio, marca, género, fotos (pestaña Kora) y tallas (pestaña **Atributos y variantes**, atributo *Talla*) |
| **Catálogo > Stock por talla** | Cuántas unidades hay de cada talla |
| **Catálogo > Promociones** | Códigos de descuento: porcentaje o importe, fechas, número máximo de usos |
| **Catálogo > Reseñas** | Ver y borrar reseñas |
| **Clientes > Clientes** | Datos de los clientes y su rol (usuario o administrador) |
| **Clientes > Bolsas** | Carritos activos, pagados y caducados |
| **Clientes > Favoritos** | Productos guardados por los clientes |
| **Mensajes de contacto** | Mensajes del formulario de contacto. Se responden desde el propio mensaje con **Enviar respuesta** |
| **Cobros > Pagos de Stripe** | Cada cobro: referencia, importe, tarjeta, estado. Desde aquí se hacen los **reembolsos** |
| **Cobros > Facturas** | Facturas de la tienda, con su estado de pago |
| **Cobros > Pagos sin completar** | Presupuestos de clientes que empezaron a pagar y no terminaron |
| **Configuración > Ajustes** | Ajustes de la tienda (ver apartado 10) |
| **Configuración > Stripe** | Claves y estado de Stripe |

![Pedidos en Odoo](../img/odoo-pedidos.png)

![Pagos de Stripe en Odoo](../img/odoo-pagos-stripe.png)

![Facturas en Odoo](../img/odoo-facturas.png)

### Tareas habituales

| Quiero... | Cómo |
|---|---|
| Marcar un pedido como enviado | Kora > Pedidos > abrir el pedido > botón **Marcar enviado**. El cliente recibe un correo. Después, **Marcar en tránsito** y **Marcar entregado** |
| Devolver el dinero de una compra | Kora > Cobros > Pagos de Stripe > abrir el pago > **Reembolsar** |
| Ver la factura de un pedido | Abrir el pedido > botón **Facturas**, o Kora > Cobros > Facturas |
| Añadir un producto | Kora > Catálogo > Productos > Nuevo. Precio; tallas en **Atributos y variantes** (atributo *Talla*); fotos en la pestaña Kora; **Publicado en Kora** marcado. El stock de cada talla, en Kora > Catálogo > Stock por talla |
| Crear un código de descuento | Kora > Catálogo > Promociones > Nuevo. Para desactivarlo, desmarcar **Activa** |
| Responder un mensaje de contacto | Kora > Mensajes de contacto > abrir el mensaje > escribir en **Respuesta** > **Enviar respuesta**. El cliente la recibe por correo |
| Hacer administrador a alguien | Kora > Clientes > abrir el cliente > **Rol Kora** = Administrador |
| Ver quién no terminó de pagar | Kora > Cobros > Pagos sin completar |

La web **no tiene panel de administración** (desde la versión 4.3): todo se gestiona aquí, en Odoo. Así hay un solo sitio para todo y la web solo enseña la tienda.

---

## 10. Configuración

Hay dos formas de configurar la tienda, y dan el mismo resultado:

1. **Desde Odoo** (la más fácil): **Kora > Configuración > Ajustes** y **Kora > Configuración > Stripe**.
2. **Desde el archivo `.env`** del servidor: se usa al instalar. Si una opción del `.env` está vacía, se respeta lo que se haya puesto en Odoo.

![Ajustes de Kora](../img/odoo-ajustes-kora.png)

| Ajuste | Dónde | Para qué |
|---|---|---|
| Dirección de la web | Ajustes > Kora > Tienda | Enlaces de los correos y permiso para que la web hable con Odoo |
| Correo de ayuda y remitente | Ajustes > Kora > Tienda | Lo que aparece en los correos y en la factura |
| Estado de Stripe | Ajustes > Kora > Pagos | Indica si los pagos están activos, y lleva a la configuración de Stripe |
| ID de cliente de Google | Ajustes > Kora > Inicio de sesión con redes sociales | Login con Google |
| ID y clave secreta de la app de Facebook | Ajustes > Kora > Inicio de sesión con redes sociales | Login con Facebook |
| Claves de Stripe y webhook | Kora > Configuración > Stripe | Cobrar |

![Configuración de Stripe en Odoo](../img/odoo-stripe.png)

Cómo conseguir cada clave: [Guía de puesta en marcha](GUIA-PUESTA-EN-MARCHA.md).

Detalle técnico de todas las opciones: [02 - Configuración](../02-configuracion.md).

---

## 11. Seguridad

| Riesgo | Cómo se protege |
|---|---|
| Robo de datos de tarjeta | La tarjeta se escribe en un recuadro de Stripe. Ni la web ni Odoo la ven ni la guardan |
| Cambiar el precio desde el navegador | El importe lo calcula siempre Odoo a partir del pedido |
| Avisos de pago falsos | Odoo solo acepta avisos firmados por Stripe con una clave secreta, y comprueba el importe |
| Pedidos sin pagar | Odoo no confirma ningún pedido sin cobro |
| Entrar con la cuenta de otro | Contraseña + código por email; con Google o Facebook, Odoo comprueba el login con ellos |
| Adivinar contraseñas | Límite de intentos y bloqueo temporal |
| Contraseñas robadas de la base de datos | Se guardan cifradas (no se pueden leer) |
| Pagar la bolsa de otro | Solo el dueño de la bolsa puede pagarla y ver el pedido |
| Claves secretas expuestas | Las claves secretas solo están en Odoo, visibles solo para administradores |
| Perder datos | Script de copias de seguridad diarias; las fotos están dentro de la copia |
| Subir archivos peligrosos | Solo se aceptan imágenes, de hasta 10 MB |

---

## 12. Cómo se ha comprobado que funciona

| Prueba | Resultado |
|---|---|
| 59 pruebas automáticas del módulo (login, catálogo, bolsa, promociones, pagos, pedidos, facturas, fotos, Google, Facebook, botones de gestión en Odoo, migración) | 59 de 59 correctas |
| Compra completa con navegador real, la web real y Odoo real, con un simulador de Stripe | 18 de 18 comprobaciones correctas |
| Compilación de la web para producción | Correcta |
| Actualización de una base de datos existente (fotos antiguas movidas a Odoo) | Correcta |

La prueba con navegador comprobó, entre otras cosas: que las fotos las sirve Odoo, el login con código de verificación, la foto de perfil, que el pedido `KOR-000004` se crea antes de pagar, que el código de descuento baja el cobro de 99,90 € a 89,91 €, que antes de pagar no hay pedido confirmado, que después hay pedido, transacción, factura pagada y correo con PDF, y que un login de Google falso se rechaza.

**Lo que no se ha podido probar aquí** (porque el entorno de pruebas no tiene acceso a esas webs) y hay que probar una vez puestas las claves:

- Un pago real en Stripe en modo prueba (con la tarjeta `4242 4242 4242 4242`).
- Un login real con Google y con Facebook.

---

## 13. Qué falta para abrir la tienda

| # | Tarea | Quién | Guía |
|---|---|---|---|
| 1 | Crear la cuenta de Stripe y poner las claves en Odoo | Responsable de la tienda | [Puesta en marcha, paso 2](GUIA-PUESTA-EN-MARCHA.md#2-stripe-cobrar-con-tarjeta) |
| 2 | Dar de alta la tienda en Google Cloud y poner el ID en la web y en Odoo | Responsable técnico | [Paso 3](GUIA-PUESTA-EN-MARCHA.md#3-google-entrar-con-google) |
| 3 | Dar de alta la app en Meta for Developers y poner el ID y la clave en la web y en Odoo | Responsable técnico | [Paso 4](GUIA-PUESTA-EN-MARCHA.md#4-facebook-entrar-con-facebook) |
| 4 | Configurar el correo real (Gmail con contraseña de aplicación) | Responsable técnico | [Paso 5](GUIA-PUESTA-EN-MARCHA.md#5-gmail-enviar-los-correos) |
| 5 | Clonar la web (Frontend_Kora) al lado de Odoo-Kora y arrancar las dos con `docker compose up -d --build` | Responsable técnico | [Guía de puesta en marcha, paso 1](GUIA-PUESTA-EN-MARCHA.md#1-arrancar-odoo-y-la-web) |
| 6 | Pasar los datos de Spring a Odoo | Responsable técnico | [12 - Migración de datos](../12-migracion-datos.md) |
| 7 | Publicar en internet gratis (Oracle Cloud + DuckDNS + HTTPS) | Responsable técnico | [13 - Publicar KORA gratis](../13-publicar-gratis.md) |
| 8 | Probar una compra real y reembolsarla | Responsable de la tienda | [11 - Stripe](../11-stripe.md) |

---

## 14. Preguntas frecuentes

**¿El cliente nota algún cambio respecto a la tienda de Spring?**
Casi ninguno: la web es la misma. Solo hay dos diferencias: para pagar tiene que haber iniciado sesión, y el formulario de pago de Stripe puede ofrecer otros métodos además de tarjeta si se activan en Stripe.

**¿Dónde veo el dinero cobrado?**
En Odoo: Kora > Cobros > Pagos de Stripe y Facturas. El dinero llega a la cuenta bancaria desde Stripe (normalmente en unos días). En el panel de Stripe se ven los mismos pagos con la referencia `KOR-...`.

**¿Cuánto cobra Stripe?**
No tiene cuota fija: cobra una comisión por cada pago (en Europa, alrededor del 1,5 % + 0,25 € con tarjetas europeas; ver las tarifas actuales en stripe.com).

**¿Qué pasa si se cae Stripe?**
No se puede pagar hasta que vuelva. El resto de la tienda funciona.

**¿Se puede probar sin cobrar de verdad?**
Sí. Stripe tiene un **modo de prueba** con tarjetas de mentira (`4242 4242 4242 4242`). Con claves de prueba no se mueve dinero real.

**¿Qué pasa si borro una foto?**
Se borra de Odoo y deja de verse en la web.

**¿Puedo cambiar el diseño de los correos o de la factura?**
Sí, desde Odoo (Ajustes > Técnico > Plantillas de correo, en modo desarrollador), aunque se recomienda pedirlo al responsable técnico.

**¿Se pueden perder datos?**
Solo si se pierde el servidor y no hay copias. Por eso hay que programar las copias diarias y guardarlas fuera del servidor ([05 - Operación](../05-operacion.md)).

---

## 15. Glosario

| Palabra | Significado |
|---|---|
| **API** | Lista de "puertas" con las que un programa pide cosas a otro. La web pide los datos a Odoo por su API |
| **Endpoint** | Una de esas puertas, por ejemplo `/products` (lista de productos) |
| **Backend / servidor** | La parte que no se ve: guarda datos y hace cálculos. En KORA, Odoo |
| **Frontend / web** | La parte que ve el cliente en el navegador. En KORA, Next.js |
| **ERP** | Programa de gestión de empresa (ventas, facturas, contabilidad, almacén). Odoo es un ERP |
| **Módulo** | Extensión de Odoo. `kora_api` es el módulo de KORA |
| **Base de datos** | Donde se guarda toda la información de forma ordenada |
| **Docker** | Herramienta para arrancar programas empaquetados igual en cualquier ordenador |
| **`.env`** | Archivo de texto con la configuración del servidor (contraseñas, claves...) |
| **Stripe** | Empresa que cobra pagos con tarjeta por Internet |
| **Clave publicable / secreta** | Las dos claves de Stripe. La publicable (`pk_...`) se puede ver en la web; la secreta (`sk_...`) solo la conoce Odoo |
| **PaymentIntent** | En Stripe, una "orden de cobro" por un importe concreto |
| **Transacción de pago** | En Odoo, el registro de un intento de cobro con su estado |
| **Webhook** | Aviso automático que Stripe envía a Odoo cuando pasa algo (por ejemplo, "pago completado") |
| **Firma del webhook** | Código secreto que demuestra que el aviso viene de Stripe y no de un impostor |
| **3D Secure** | Confirmación extra que pide el banco (normalmente en la app del móvil) |
| **Modo de prueba / live** | En Stripe: pruebas sin dinero real / cobros reales |
| **Presupuesto** | En Odoo, un pedido todavía no confirmado. En KORA, un pedido pendiente de pago |
| **Pedido de venta** | Pedido confirmado y pagado |
| **Reembolso** | Devolver el dinero de un cobro |
| **OAuth** | Sistema que permite entrar en una web con una cuenta de Google, Facebook, etc. |
| **Token** | "Pase" temporal que demuestra quién eres sin enviar la contraseña |
| **JWT** | El tipo de token que da Odoo a la web cuando el cliente inicia sesión (válido 24 horas) |
| **2FA** | Verificación en dos pasos: contraseña más un código enviado por correo |
| **ID de cliente (Google) / ID de app (Facebook)** | Identificador de la tienda en Google o Facebook |
| **URI de redirección** | Dirección de la web a la que Google o Facebook devuelven al cliente tras entrar |
| **SMTP** | Sistema para enviar correos. Gmail ofrece un servidor SMTP |
| **Contraseña de aplicación** | Contraseña especial de Gmail para que un programa pueda enviar correos |
| **Mailpit** | Bandeja de correo de pruebas: recoge los correos en desarrollo para que no lleguen a nadie |
| **Cloudinary** | Web externa para guardar fotos. Se usaba con Spring; ya no se usa |
| **Spring Boot** | El servidor anterior de KORA, programado en Java. Sustituido por Odoo |
| **Next.js** | Herramienta con la que está hecha la web |
| **Parche** | Archivo que contiene cambios de código listos para aplicar en otro repositorio |
| **Repositorio / Git / commit** | Donde se guarda el código con su historial. Un commit es un cambio guardado con su autor |
| **Migración de datos** | Pasar la información del sistema antiguo (Spring) al nuevo (Odoo) |
| **Stock reservado** | Unidades apartadas en una bolsa durante 30 minutos |
| **CORS** | Regla del navegador que solo deja a la web de KORA hablar con Odoo |
| **HTTPS** | Conexión cifrada (el candado del navegador). Obligatorio en producción |
| **Producción** | La tienda real, abierta al público. Lo contrario de "desarrollo" o "local" |

---

## 16. Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Código del servidor (módulo de Odoo) | Repositorio `Odoo-Kora`, carpeta `addons/kora_api` |
| La web | Repositorio [Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora) (resumen en `frontend/README.md`) |
| Instalar en un ordenador | [01 - Instalación](../01-instalacion.md) |
| Todas las opciones de configuración | [02 - Configuración](../02-configuracion.md) |
| Lista de todas las puertas de la API | [03 - API REST](../03-api-rest.md) |
| Copias de seguridad y problemas comunes | [05 - Operación](../05-operacion.md) |
| Poner la tienda en Internet | [13 - Publicar KORA gratis](../13-publicar-gratis.md) · [06 - Publicar en internet](../06-produccion.md) |
| Diagramas | [09 - Esquemas](../09-esquemas.md) |
| Detalle técnico de Stripe | [11 - Stripe](../11-stripe.md) |
| Pasar los datos de Spring | [12 - Migración de datos](../12-migracion-datos.md) |
| Conseguir las claves (Stripe, Google, Facebook, Gmail) | [Guía de puesta en marcha](GUIA-PUESTA-EN-MARCHA.md) |
| Historial de versiones | [CHANGELOG.md](../../CHANGELOG.md) |
