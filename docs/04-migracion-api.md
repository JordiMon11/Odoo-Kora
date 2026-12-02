# 04 - Migración de tu API REST a Odoo

Guía para pasar los endpoints que ya tienes en tu proyecto al módulo `kora_api`, de forma que Odoo sea el backend que sostiene Kora.

## Estrategia recomendada

1. **Inventario.** Haz una lista de todos tus endpoints actuales: método, ruta, datos de entrada, datos de salida y qué tablas usan.
2. **Mapeo de datos.** Para cada entidad decide si encaja en un modelo estándar de Odoo o si necesitas uno propio.
3. **Migración por entidades.** Pasa una entidad completa cada vez (modelo, endpoints, pruebas) y verifica antes de seguir.
4. **Mantener el contrato.** Conserva las mismas rutas y formatos JSON para que tus clientes no tengan que cambiar.
5. **Corte.** Cuando todo esté migrado, apunta tus clientes a Odoo y migra los datos existentes.

## Paso 1. Mapear entidades a modelos de Odoo

Usa los modelos estándar siempre que puedas: ya traen vistas, permisos, informes e integración con el resto de Odoo.

| Si tu API maneja... | Modelo de Odoo | Módulo necesario |
|---|---|---|
| Clientes, proveedores, contactos | `res.partner` | `contacts` |
| Usuarios | `res.users` | `base` |
| Productos | `product.template` / `product.product` | `product` |
| Pedidos de venta | `sale.order` / `sale.order.line` | `sale_management` |
| Facturas | `account.move` | `account` |
| Stock | `stock.quant` / `stock.picking` | `stock` |
| Proyectos y tareas | `project.project` / `project.task` | `project` |
| Calendario y citas | `calendar.event` | `calendar` |
| Empleados | `hr.employee` | `hr` |

Si un módulo es necesario, añádelo a `depends` en `addons/kora_api/__manifest__.py` y a `ODOO_MODULES` en `.env`.

Si tu entidad no encaja en ninguno, crea un modelo propio (paso 3).

## Paso 2. Añadir endpoints sobre un modelo existente

Copia `addons/kora_api/controllers/partners.py` como plantilla. Ejemplo para productos:

`addons/kora_api/controllers/products.py`

```python
"""Endpoints de productos."""

from odoo import http
from odoo.http import request

from .utils import API_PREFIX, api_endpoint, get_int_param, json_response, serialize_record

PRODUCT_FIELDS = ["id", "name", "default_code", "list_price", "active"]


class KoraProductsController(http.Controller):

    @http.route(f"{API_PREFIX}/products", type="http", auth="bearer", methods=["GET"], csrf=False, save_session=False)
    @api_endpoint
    def list_products(self):
        """Lista productos."""
        limit = get_int_param("limit", 50, minimum=1, maximum=500)
        offset = get_int_param("offset", 0)
        products = request.env["product.template"].search([], limit=limit, offset=offset, order="id")
        return json_response([serialize_record(p, PRODUCT_FIELDS) for p in products])
```

Regístralo en `addons/kora_api/controllers/__init__.py`:

```python
from . import products
```

Y añade `"product"` a `depends` en el manifiesto.

### Reglas para cada endpoint

- `type="http"`: recibimos y devolvemos JSON a mano, con control total del formato.
- `auth="bearer"`: exige API Key. Usa `auth="none"` solo para rutas públicas sin datos.
- `csrf=False` y `save_session=False`: necesario en una API sin sesión.
- `@api_endpoint` siempre debajo de `@http.route`: convierte los errores en JSON y deshace cambios a medias.
- Usa `request.env[...]` sin `sudo()` para respetar los permisos del usuario. Usa `sudo()` solo cuando esté justificado y controlado.
- Lista blanca de campos de entrada (como `PARTNER_WRITABLE`) para no permitir escribir cualquier campo.

## Paso 3. Crear un modelo propio

Para entidades exclusivas de Kora. Ejemplo: reservas.

`addons/kora_api/models/__init__.py`

```python
from . import kora_booking
```

`addons/kora_api/models/kora_booking.py`

```python
from odoo import fields, models


class KoraBooking(models.Model):
    _name = "kora.booking"
    _description = "Reserva de Kora"
    _order = "date desc"

    name = fields.Char(required=True)
    partner_id = fields.Many2one("res.partner", string="Cliente", required=True)
    date = fields.Datetime(required=True)
    state = fields.Selection(
        [("draft", "Borrador"), ("confirmed", "Confirmada"), ("cancelled", "Cancelada")],
        default="draft",
        required=True,
    )
    notes = fields.Text()
```

Actualiza `addons/kora_api/__init__.py`:

```python
from . import controllers
from . import models
```

Todo modelo nuevo necesita permisos. Crea `addons/kora_api/security/ir.model.access.csv`:

```csv
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_kora_booking_user,kora.booking.user,model_kora_booking,base.group_user,1,1,1,0
access_kora_booking_admin,kora.booking.admin,model_kora_booking,base.group_system,1,1,1,1
```

Y decláralo en el manifiesto:

```python
"data": [
    "security/ir.model.access.csv",
],
```

Para ver y editar el modelo desde la interfaz de Odoo, añade vistas y un menú en un archivo `views/kora_booking_views.xml` (también en `data`).

## Paso 4. Aplicar los cambios

Cada vez que añadas modelos, campos, vistas o permisos:

```bash
./scripts/update-module.sh kora_api
```

Si solo cambias código Python de un controlador basta con:

```bash
docker compose restart odoo
```

## Paso 5. Escribir pruebas

Añade casos en `addons/kora_api/tests/` siguiendo `test_api.py` y ejecútalos:

```bash
./scripts/test.sh kora_api
```

Una prueba por endpoint como mínimo: caso correcto, sin autenticación y con datos no válidos.

## Paso 6. Migrar los datos existentes

Opciones, de más simple a más flexible:

| Método | Cuándo |
|---|---|
| Importación CSV/Excel desde la interfaz (botón *Importar* en cualquier lista) | Volúmenes pequeños o medianos, una sola vez |
| Script con la API JSON-2 o tu propia API | Datos relacionados entre sí o transformaciones |
| Script en la consola (`./scripts/odoo-shell.sh`) | Volúmenes grandes, máximo rendimiento |

Recomendaciones:

- Guarda el identificador antiguo en un campo (por ejemplo `legacy_id`) para poder relacionar registros y repetir la migración sin duplicados.
- Migra primero las entidades de las que dependen otras (contactos antes que pedidos).
- Haz una copia (`./scripts/backup.sh`) antes de cada carga.

## Lista de comprobación por endpoint

- [ ] Ruta y método iguales a los de la API original
- [ ] Mismo formato de entrada y salida
- [ ] Validación de datos con mensajes claros
- [ ] Permisos correctos del usuario de integración
- [ ] Pruebas automáticas
- [ ] Documentado en [03-api-rest.md](03-api-rest.md)
