# 12 - Migración de datos desde Spring

Pasa a Odoo todo lo que hay en la base de datos PostgreSQL del backend Spring, para que la tienda siga igual: los clientes entran con su contraseña de siempre, los productos mantienen su URL y los pedidos su número `KOR-`.

## Qué se importa

| Spring (tabla) | Odoo | Notas |
|---|---|---|
| `users` | Usuarios (Kora > Clientes) | Rol, dirección, foto. **La contraseña BCrypt se guarda aparte** y se convierte al formato de Odoo en el primer login: el cliente no nota nada |
| `product`, `product_images`, `size`, `product_size` | Productos con tallas como variantes y stock por talla | **Mismo ID** que en Spring (`/search/12` sigue siendo el mismo producto). Las imágenes locales de Spring (`http://.../images/products/...`) y las de Cloudinary **se descargan y se guardan en Odoo**. Si alguna no se puede descargar se guarda su URL y se puede copiar más tarde con el botón **Copiar fotos externas a Odoo** del producto |
| `review` | Reseñas | Con su fecha |
| `wishlist` | Favoritos | Con su fecha |
| `promotions` | Promociones | Con sus usos actuales |
| `contact_reports` | Mensajes de contacto | Con la respuesta del admin |
| `orders`, `order_items` | Pedidos de venta | **Mismo número** `KOR-000012`, estado, fecha, dirección. Sin enviar correos |

Las bolsas no se importan: caducan a los 30 minutos.

## Paso a paso

1. Haz una copia de Odoo por si acaso:

   ```bash
   ./scripts/backup.sh
   ```

2. Saca un volcado de la base de datos de Spring (en el servidor donde esté):

   ```bash
   pg_dump -Fc -U <usuario> -h <host> <basededatos> > kora-spring.dump
   ```

   El volcado tiene datos personales: no lo subas a GitHub (la carpeta del proyecto ignora `*.dump`).

3. Importa:

   ```bash
   ./scripts/migrate-spring.sh kora-spring.dump
   ```

   El script restaura el volcado en una base de datos `kora_spring` del mismo PostgreSQL de Odoo y lanza la importación. Al final muestra el resumen:

   ```
   [kora]   usuarios: 120 (120 nuevos)
   [kora]   productos: 48 (48 nuevos, 48 con el mismo ID)
   [kora]   reseñas: 35
   ...
   [kora]   pedidos: 210 (210 con el mismo ID, 0 sin cliente o sin artículos)
   ```

4. Comprueba en Odoo (Kora > Clientes, Productos, Pedidos) y entra en la web con un usuario antiguo.

### Con el `data.sql` del proyecto KoraLocal

Si los datos de la tienda están en un `data.sql` (el de `backend/src/main/resources/data.sql` de KoraLocal), no hace falta Java ni PostgreSQL: ese archivo solo trae los `INSERT` y el script crea antes las tablas que creaba Spring (`scripts/migration/spring-schema.sql`).

1. Copia `data.sql` a la carpeta `Odoo-Kora`.
2. Empieza con un Odoo recién creado (para conservar los IDs):

   ```bash
   docker compose down -v
   ```
   ```bash
   docker compose up -d
   ```

3. Espera 2 minutos e importa:

   ```bash
   ./scripts/migrate-spring.sh data.sql
   ```

Las contraseñas de los usuarios de ejemplo de ese `data.sql` no son las que indica su readme (`Password1!`). Para entrar con ellos, usa "He olvidado mi contraseña" o cámbiala en Odoo (Kora > Clientes > el usuario > Acción > Cambiar contraseña).

### Directamente desde la base de datos de Spring

Si la base de datos de Spring sigue en marcha en otro servidor, puedes importar directamente sin volcado: rellena `SPRING_DB_HOST`, `SPRING_DB_PORT`, `SPRING_DB_NAME`, `SPRING_DB_USER` y `SPRING_DB_PASSWORD` en `.env` y ejecuta `./scripts/migrate-spring.sh` sin argumentos.

## Repetir la importación

Se puede ejecutar varias veces: lo ya importado se reconoce por su ID de Spring y no se duplica. Útil para una primera prueba y una importación final el día del cambio.

## IDs y números de pedido

Los IDs se conservan si Odoo todavía no tiene registros con IDs mayores, que es lo normal en una instalación nueva (el producto interno "Descuento promocional KORA" se aparta durante la importación para no ocupar el ID 1). Si no se puede (por ejemplo, ya se crearon productos de prueba en Odoo), el producto recibe un ID nuevo y el resumen lo indica en "con el mismo ID". Para un pedido, el número `KOR-` siempre es el de Spring, pero la web calcula el número a partir del ID: por eso conviene **importar en una base de datos de Odoo recién creada**.

## Contraseñas

Spring guarda las contraseñas con BCrypt (`$2a$10$...`). Odoo usa otro formato, así que:

1. Al importar, cada usuario recibe una contraseña aleatoria de Odoo y el hash de Spring se guarda en el campo interno `kora_legacy_hash`.
2. En el primer login, Odoo comprueba la contraseña contra el hash de Spring; si es correcta, la guarda en su formato y borra el hash antiguo.
3. "Olvidé mi contraseña" sigue funcionando para cualquiera que no la recuerde.
