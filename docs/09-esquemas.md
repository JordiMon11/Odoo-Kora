# 09 - Esquemas

Diagramas de la arquitectura de Kora sobre Odoo. GitHub los muestra como gráficos.

## 1. Antes y después

```mermaid
flowchart LR
    subgraph ANTES["Antes"]
        W1["Web Next.js"] -->|"API REST + JWT"| S["Spring Boot"]
        S --> DB1[("PostgreSQL de Spring")]
        S --> ST1["Stripe"]
        S --> M1["Gmail SMTP"]
    end
    subgraph AHORA["Ahora"]
        W2["Web Next.js"] -->|"Misma API REST + JWT"| O["Odoo 19 + módulo kora_api"]
        O --> DB2[("PostgreSQL de Odoo")]
        O --> ST2["Stripe"]
        O --> M2["SMTP"]
        A["Administración"] -->|"Interfaz de Odoo, menú Kora"| O
    end
    ANTES ==>|"Migración"| AHORA
```

La web no cambia: solo apunta a otra URL. Lo nuevo es que la gestión se hace desde Odoo.

## 2. Servicios Docker

```mermaid
flowchart TB
    U["Navegador"] -->|":8069"| ODOO["odoo<br/>Servidor Odoo"]
    U -->|":8025"| MP["mailpit<br/>Bandeja de correos de prueba"]
    INIT["odoo-init<br/>Instala y actualiza al arrancar"] --> DB
    ODOO --> DB[("db<br/>PostgreSQL 17")]
    ODOO -->|"SMTP :1025"| MP
    ODOO --- V1[["Volumen odoo-data<br/>imágenes y adjuntos"]]
    DB --- V2[["Volumen db-data<br/>base de datos"]]
    ENV[".env"] -.->|"configuración"| INIT
    ENV -.-> ODOO
```

Orden de arranque: `db` → `mailpit` → `odoo-init` (termina) → `odoo`.

## 3. Capas del módulo `kora_api`

```mermaid
flowchart TB
    REQ["Petición HTTP"] --> KR["kora_route<br/>CORS, JWT, permisos, errores"]
    KR --> C["Controladores<br/>controllers/*.py"]
    C --> M["Modelos y reglas de negocio<br/>models/*.py"]
    M --> ORM[("ORM de Odoo → PostgreSQL")]
    C --> SER["Serializadores<br/>controllers/serializers.py"]
    SER --> RES["Respuesta JSON"]
    M --> T["tools/stripe.py<br/>tools/jwt.py"]
    M --> MAIL["Plantillas de correo<br/>data/mail_templates.xml"]
```

| Capa | Responsabilidad | Equivalente en Spring |
|---|---|---|
| `kora_route` | Seguridad y formato de errores | `SecurityConfig` + `JwtFilter` |
| Controladores | Recibir la petición y responder | `@RestController` |
| Modelos | Datos y reglas | Entidades + repositorios + servicios |
| Serializadores | Formato JSON | DTO + mappers |

## 4. Modelo de datos

```mermaid
erDiagram
    RES_USERS ||--|| RES_PARTNER : "contacto"
    RES_USERS ||--o{ KORA_BAG : "tiene"
    RES_USERS ||--o{ SALE_ORDER : "compra"
    RES_USERS ||--o{ KORA_WISHLIST : "guarda"
    RES_USERS ||--o{ KORA_REVIEW : "escribe"
    PRODUCT_TEMPLATE ||--o{ PRODUCT_PRODUCT : "una variante por talla"
    PRODUCT_TEMPLATE ||--o{ KORA_PRODUCT_IMAGE : "imágenes"
    PRODUCT_TEMPLATE ||--o{ KORA_REVIEW : "reseñas"
    PRODUCT_TEMPLATE ||--o{ KORA_WISHLIST : "en favoritos"
    KORA_BAG ||--o{ KORA_BAG_LINE : "líneas"
    PRODUCT_PRODUCT ||--o{ KORA_BAG_LINE : "talla elegida"
    KORA_BAG ||--o| SALE_ORDER : "genera"
    SALE_ORDER ||--o{ SALE_ORDER_LINE : "líneas"
    PRODUCT_PRODUCT ||--o{ SALE_ORDER_LINE : "talla vendida"

    RES_USERS {
        string login "email"
        string kora_username
        string kora_role "user o admin"
        string kora_photo_url
    }
    PRODUCT_TEMPLATE {
        string name
        float list_price
        string kora_brand
        string kora_gender
        bool kora_published
    }
    PRODUCT_PRODUCT {
        string talla "atributo Talla"
        int kora_stock
    }
    KORA_BAG {
        string uuid
        string state "ACTIVE PAID EXPIRED"
        datetime expires_at
        string stripe_payment_intent
    }
    KORA_BAG_LINE {
        int quantity
    }
    SALE_ORDER {
        string name
        float amount_total
        string kora_status
        int kora_delivery_days
        string kora_shipping_address
    }
    SALE_ORDER_LINE {
        float price_unit
        float product_uom_qty
    }
    KORA_PRODUCT_IMAGE {
        string url
        int sequence
    }
    KORA_REVIEW {
        int rating "1 a 5"
        string comment
    }
    KORA_WISHLIST {
        datetime create_date
    }
```

Modelos independientes: `kora.promotion`, `kora.contact.report`, `kora.two.factor.code`, `kora.password.reset.token`.

## 5. Recorrido de una petición

```mermaid
sequenceDiagram
    participant W as Web
    participant K as kora_route
    participant C as Controlador
    participant M as Modelo
    participant DB as PostgreSQL
    W->>K: POST /bag/items + JSON
    K->>K: ¿Es OPTIONS? Responde CORS
    K->>K: ¿Necesita token? Valida JWT y rol
    alt Token inválido
        K-->>W: 401 o 403 en JSON
    end
    K->>C: Llama al endpoint
    C->>M: kora_add_item(talla, cantidad)
    M->>DB: SELECT ... FOR UPDATE y resta stock
    alt Sin stock
        M-->>K: UserError
        K->>DB: ROLLBACK
        K-->>W: 400 en JSON
    else Correcto
        DB-->>M: OK
        M-->>C: Bolsa actualizada
        C-->>W: 200 + bolsa en JSON
    end
```

## 6. Autenticación

### Login con email y contraseña

```mermaid
sequenceDiagram
    participant W as Web
    participant O as Odoo
    W->>O: POST /auth/check-email
    O-->>W: nextStep LOGIN o REGISTER
    W->>O: POST /auth/login {email, password}
    O->>O: Odoo comprueba la contraseña
    O-->>W: {token} JWT válido 24 h
    W->>O: GET /users/me + Authorization Bearer
    O-->>W: Datos del usuario
```

### Verificación en dos pasos (2FA)

```mermaid
sequenceDiagram
    participant W as Web
    participant O as Odoo
    participant E as Correo
    W->>O: POST /auth/2fa/send {email}
    O->>O: Genera código de 6 dígitos, 10 min
    O->>E: Envía el código
    W->>O: POST /auth/2fa/verify {email, code}
    O-->>W: {token}
```

### Login con Google o Facebook

```mermaid
sequenceDiagram
    participant B as Navegador
    participant N as Servidor NextAuth
    participant G as Google o Facebook
    participant O as Odoo
    B->>G: Inicia sesión
    G-->>N: access token
    N->>O: POST /auth/oauth-login {provider, accessToken}
    O->>G: ¿Es válido este token y es de nuestra app?
    G-->>O: Email verificado, nombre y foto
    O->>O: Crea el usuario si no existe y guarda la foto en Odoo
    O-->>N: {token}
    N-->>B: Sesión con el token
```

Odoo saca el email de la respuesta de Google o Facebook, nunca de la web: nadie puede entrar con un email ajeno.

## 7. Compra completa

```mermaid
sequenceDiagram
    participant W as Web
    participant O as Odoo
    participant S as Stripe
    participant E as Correo
    W->>O: POST /bag/me
    O-->>W: Bolsa ACTIVE, caduca en 30 min
    W->>O: POST /bag/items
    O->>O: Reserva stock
    W->>O: POST /checkout/create-payment-intent/{bag}
    O->>O: Pedido KOR-... en presupuesto y transacción de pago
    O->>S: Crea PaymentIntent por el total del pedido
    S-->>O: client_secret
    O-->>W: {clientSecret, publishableKey, reference}
    W->>S: El cliente paga con tarjeta
    par Webhook de Stripe
        S->>O: POST /payment/stripe/webhook firmado
        O->>O: Comprueba importe, confirma pedido, factura y cobro
    and Web
        W->>O: POST /orders/from-bag/{bag}
        O->>S: ¿Pago completado? (si el webhook no ha llegado)
        O->>O: Devuelve el pedido confirmado
    end
    O->>E: Confirmación con la factura PDF
    O-->>W: Pedido
```

El pedido, la factura y el cobro se crean una sola vez aunque lleguen el webhook y la web a la vez.

## 8. Estados

### Bolsa

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Se crea
    ACTIVE --> ACTIVE: Añadir o cambiar artículos, renueva 30 min
    ACTIVE --> PAID: Pago confirmado
    ACTIVE --> EXPIRED: 30 min sin actividad o vacía, devuelve stock
    EXPIRED --> [*]: Se borra a las 24 h
    PAID --> [*]
```

### Pedido

```mermaid
stateDiagram-v2
    [*] --> PENDING: Pedido creado
    PENDING --> SHIPPED: Admin
    SHIPPED --> IN_TRANSIT: Admin
    IN_TRANSIT --> DELIVERED: Admin
    DELIVERED --> [*]
```

Cada cambio de estado envía un correo al cliente.

### Mensaje de contacto

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> READ
    PENDING --> REPLIED: Respuesta por correo
    READ --> REPLIED: Respuesta por correo
    REPLIED --> CLOSED
    READ --> CLOSED
```

## 9. Arranque

```mermaid
flowchart TB
    A["docker compose up -d"] --> B["db listo"]
    B --> C["odoo-init"]
    C --> D{"¿Existe la base de datos?"}
    D -->|"No"| E["Crea la BD e instala kora_api y el idioma"]
    D -->|"Sí"| F["Actualiza kora_api"]
    E --> G["Copia KORA_*, STRIPE_* del .env a Odoo"]
    F --> G
    G --> H["Genera la clave JWT si no existe"]
    H --> I["Moneda EUR"]
    I --> J["odoo arranca en :8069"]
```

## 10. Producción

```mermaid
flowchart LR
    C["Cliente"] -->|"HTTPS"| V["Vercel<br/>Web Next.js<br/>tudominio.com"]
    V -->|"HTTPS API"| N
    C -->|"HTTPS imágenes"| N
    subgraph VPS["Servidor VPS"]
        N["Nginx<br/>api.tudominio.com"] --> O["Odoo"]
        O --> P[("PostgreSQL")]
        BK["Copias diarias"] -.-> P
    end
    O --> S["Stripe"]
    S -->|"Webhook"| N
    O --> G["SMTP<br/>koramailhelp@gmail.com"]
```

## 11. Hoja de ruta

```mermaid
flowchart LR
    F1["Fase 1<br/>Completar Odoo<br/>factura PDF, correo de ayuda,<br/>número KOR, 2FA"] --> F2["Fase 2<br/>Ajustar la web<br/>URL, imágenes, rutas admin,<br/>OAuth"]
    F2 --> F3["Fase 3<br/>Prueba completa<br/>en local"]
    F3 --> F4["Fase 4<br/>Migrar datos<br/>y contraseñas"]
    F4 --> F5["Fase 5<br/>Producción<br/>servidor, Stripe, correo"]
    F5 --> F6["Fase 6<br/>Mejoras<br/>promociones, impuestos,<br/>inventario"]
```

El detalle de cada fase, con opciones y pasos, está en [10 - Guía de aplicación](10-guia-de-aplicacion.md).
