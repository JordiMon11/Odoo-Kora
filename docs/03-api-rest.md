# 03 - API REST

Odoo Kora ofrece dos formas de acceder a los datos por HTTP:

| Opción | Ruta | Cuándo usarla |
|---|---|---|
| **API Kora** (módulo `kora_api`) | `/api/v1/...` | Endpoints REST propios, con el contrato que espera tu aplicación |
| **API JSON-2** (nativa de Odoo 19) | `/json/2/<modelo>/<método>` | Acceso genérico a cualquier modelo sin escribir código |

Ambas usan la misma autenticación.

## Autenticación

Cada petición protegida debe llevar una API Key de Odoo en la cabecera:

```
Authorization: Bearer <api_key>
```

- La API Key se crea en Odoo: avatar > Mi perfil > pestaña Seguridad > Claves API > Add API Key.
- La petición se ejecuta **con los permisos del usuario dueño de la clave**. Si el usuario no puede ver o modificar un registro, la API tampoco.
- Las peticiones no crean sesión (son *stateless*).

Sin cabecera o con una clave inválida, Odoo responde `401 Unauthorized`.

## Formato de las respuestas

Éxito: el recurso en JSON con el código HTTP correspondiente (`200`, `201`).

Error:

```json
{
  "error": {
    "code": 400,
    "message": "El campo 'name' es obligatorio"
  }
}
```

| Código | Significado |
|---|---|
| `400` | Datos no válidos o JSON mal formado |
| `401` | Falta la API Key o no es válida |
| `403` | El usuario no tiene permiso |
| `404` | El recurso no existe |
| `500` | Error interno (el detalle queda en los logs de Odoo) |

Las peticiones con cuerpo (`POST`, `PUT`, `PATCH`) deben enviar `Content-Type: application/json`.

Los campos vacíos se devuelven como `null`.

## Endpoints de la API Kora

En los ejemplos, `$KEY` es tu API Key y la URL base es `http://localhost:8069`.

### GET /api/v1/health

Estado del servicio. No requiere autenticación. Útil para monitorización.

```bash
curl http://localhost:8069/api/v1/health
```

```json
{"status": "ok", "odoo_version": "19.0-20261123"}
```

### GET /api/v1/me

Datos del usuario dueño de la API Key.

```bash
curl http://localhost:8069/api/v1/me -H "Authorization: Bearer $KEY"
```

```json
{
  "id": 2,
  "name": "Administrator",
  "login": "admin",
  "email": null,
  "company": {"id": 1, "name": "My Company"},
  "lang": "es_ES",
  "tz": null
}
```

### GET /api/v1/partners

Lista paginada de contactos.

| Parámetro | Tipo | Por defecto | Descripción |
|---|---|---|---|
| `limit` | entero | `50` | Máximo 500 |
| `offset` | entero | `0` | Registros a saltar |
| `search` | texto | | Busca en nombre y email |

```bash
curl "http://localhost:8069/api/v1/partners?search=acme&limit=10" -H "Authorization: Bearer $KEY"
```

```json
{
  "count": 1,
  "limit": 10,
  "offset": 0,
  "results": [
    {"id": 6, "name": "ACME", "email": "a@acme.com", "phone": null, "is_company": false, "active": true}
  ]
}
```

### GET /api/v1/partners/{id}

```bash
curl http://localhost:8069/api/v1/partners/6 -H "Authorization: Bearer $KEY"
```

### POST /api/v1/partners

Campos admitidos: `name` (obligatorio), `email`, `phone`, `is_company`.

```bash
curl -X POST http://localhost:8069/api/v1/partners \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "ACME", "email": "a@acme.com"}'
```

Responde `201` con el contacto creado.

### PUT / PATCH /api/v1/partners/{id}

Modifica solo los campos enviados.

```bash
curl -X PUT http://localhost:8069/api/v1/partners/6 \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"phone": "600000000"}'
```

### DELETE /api/v1/partners/{id}

Archiva el contacto (no se borra físicamente, se puede recuperar desde Odoo).

```bash
curl -X DELETE http://localhost:8069/api/v1/partners/6 -H "Authorization: Bearer $KEY"
```

```json
{"id": 6, "archived": true}
```

## API JSON-2 nativa de Odoo

Permite llamar a cualquier método público de cualquier modelo. Siempre `POST`, con los argumentos en el cuerpo JSON.

Buscar y leer:

```bash
curl -X POST http://localhost:8069/json/2/res.partner/search_read \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"domain": [["name", "ilike", "acme"]], "fields": ["name", "email"], "limit": 10}'
```

Crear:

```bash
curl -X POST http://localhost:8069/json/2/res.partner/create \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"vals_list": [{"name": "Nuevo cliente"}]}'
```

Modificar registros concretos (se indican con `ids`):

```bash
curl -X POST http://localhost:8069/json/2/res.partner/write \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"ids": [6], "vals": {"phone": "611111111"}}'
```

Odoo incluye documentación interactiva de todos los modelos en **http://localhost:8069/doc**. Para verla, inicia sesión y añade a tu usuario el grupo **Technical Documentation** (Ajustes > Usuarios, con el modo desarrollador activado).

## Ejemplo desde código

JavaScript (Node 18+ o navegador):

```js
const BASE_URL = "http://localhost:8069";
const API_KEY = process.env.ODOO_API_KEY;

async function odoo(path, options = {}) {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${API_KEY}`,
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message ?? response.statusText);
  return data;
}

const partners = await odoo("/api/v1/partners?limit=10");
const created = await odoo("/api/v1/partners", {
  method: "POST",
  body: JSON.stringify({ name: "ACME" }),
});
```

Python:

```python
import os
import requests

BASE_URL = "http://localhost:8069"
HEADERS = {"Authorization": f"Bearer {os.environ['ODOO_API_KEY']}"}

partners = requests.get(f"{BASE_URL}/api/v1/partners", headers=HEADERS, params={"limit": 10}).json()
created = requests.post(f"{BASE_URL}/api/v1/partners", headers=HEADERS, json={"name": "ACME"}).json()
```

## Llamadas desde un navegador (CORS)

Si un frontend en otro dominio llama directamente a la API, el navegador exigirá cabeceras CORS. Las rutas admiten el parámetro `cors` en `@http.route`, pero lo recomendable es **no exponer la API Key en el navegador**: llama a Odoo desde tu backend o configura CORS en el proxy inverso (ver [06-produccion.md](06-produccion.md)).
