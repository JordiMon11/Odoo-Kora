# 11 - Stripe: cómo colocarlo y que todo quede igual que con Spring

Esta guía explica qué opciones hay para cobrar con Stripe usando Odoo, cuál se ha aplicado y cómo dejarlo funcionando en local y en producción.

## 1. Cómo cobraba Spring

| Paso | Quién | Qué pasa |
|---|---|---|
| 1 | Web (`/checkout`) | Llama a `POST /checkout/create-payment-intent/{bagId}` |
| 2 | Backend | Crea un **PaymentIntent** en Stripe por el total de la bolsa, en EUR, con `metadata.bagId` |
| 3 | Web | Muestra el **Payment Element** de Stripe con el `clientSecret` y llama a `stripe.confirmPayment` |
| 4 | Stripe | Cobra y redirige a `/checkout/success` |
| 5 | Web | `POST /orders/from-bag/{bagId}` crea el pedido |
| 6 | Stripe → backend | Webhook `payment_intent.succeeded` en `/stripe/webhook`: marca la bolsa como pagada y crea el pedido si no existe |
| 7 | Backend | Correo de confirmación con la factura PDF |

## 2. Opciones con Odoo

| | Opción | Qué es | A favor | En contra |
|---|---|---|---|---|
| **A** | **PaymentIntent propio en `kora_api` (aplicada)** | Odoo hace exactamente lo mismo que Spring: mismas rutas, mismo JSON, mismo Payment Element en la web | La web no cambia; el cliente ve lo mismo; los pagos quedan enlazados al pedido en Odoo | Mantenemos ~150 líneas de código propio |
| B | Módulo oficial `payment_stripe` de Odoo | El conector de Stripe que trae Odoo para su tienda (`website_sale`) | Mantenido por Odoo; transacciones contables | Pensado para la tienda web de Odoo, no para una web Next.js: habría que rehacer el pago en la web y el flujo cambia |
| C | Stripe Checkout (página alojada por Stripe) | Odoo crea una *Checkout Session* y el cliente paga en `checkout.stripe.com` | Menos código en la web; Apple/Google Pay automáticos | El cliente sale de la web de KORA: el pago **no** se ve igual que ahora |
| D | Payment Links | Enlaces de pago creados en el panel de Stripe | Nada que programar | Sin bolsa, sin stock ni pedidos automáticos |

**Se aplica la opción A**, porque es la única que deja la web y la experiencia del cliente exactamente igual. B y C quedan como alternativas si algún día se usa la tienda de Odoo o se quiere una página de pago alojada.

## 3. Qué hace ahora Odoo (opción A)

Todo lo de Spring y además:

| Mejora | Por qué |
|---|---|
| El **código promocional se descuenta del cobro** | En Spring el descuento solo se mostraba; Stripe cobraba el total sin descuento |
| Reutiliza el PaymentIntent al recargar `/checkout` | Spring creaba uno nuevo en cada recarga y dejaba pagos huérfanos en Stripe |
| Comprueba que **lo cobrado coincide** con la bolsa | Evita crear un pedido con un pago de otro importe o de otra bolsa |
| Guarda el pago en el pedido | Odoo > Kora > Pedidos > pestaña Kora: estado del pago, importe cobrado, ID del PaymentIntent y enlace directo al pago en el panel de Stripe |
| Importe mínimo de 0,50 € | Stripe rechaza cobros menores; se avisa en vez de fallar |
| Funciona sin webhook | `/orders/from-bag` consulta el pago en Stripe. El webhook es una segunda vía por si el cliente cierra la pestaña antes de volver a la web |

Flujo del código promocional:

```
Web: aplica VERANO10 ──► POST /api/promotions/apply {code, bagId}
                         Odoo guarda el código en la bolsa y actualiza el importe del PaymentIntent
Web: elements.fetchUpdates()  ──► el Payment Element muestra el nuevo importe
Cliente paga 89,91 € en vez de 99,90 €
Odoo crea el pedido KOR-000123 con la línea "Descuento VERANO10" y suma un uso al código
```

## 4. Ponerlo en marcha en local (modo test)

1. Crea una cuenta en [stripe.com](https://dashboard.stripe.com/register) (gratis). Deja activado el **modo de prueba**.
2. Copia las claves de [Developers > API keys](https://dashboard.stripe.com/test/apikeys):

   | Clave | Dónde va |
   |---|---|
   | `sk_test_...` (secreta) | `.env` de Odoo-Kora: `STRIPE_SECRET_KEY` |
   | `pk_test_...` (publicable) | `.env.local` del frontend: `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` |

3. Reinicia Odoo para que lea la clave:

   ```bash
   docker compose up -d
   ```

4. (Opcional) Webhooks en local con Stripe CLI, sin instalar nada:

   ```bash
   ./scripts/stripe-webhook.sh
   ```

   Pide a Stripe el secreto de firma, lo guarda en `STRIPE_WEBHOOK_SECRET`, reinicia Odoo y deja el servicio `stripe-cli` reenviando los eventos a Odoo. Para ver los eventos:

   ```bash
   docker compose logs -f stripe-cli
   ```

5. Paga en la web con las tarjetas de prueba:

   | Tarjeta | Resultado |
   |---|---|
   | `4242 4242 4242 4242` | Pago correcto |
   | `4000 0025 0000 3155` | Pide autenticación 3D Secure |
   | `4000 0000 0000 9995` | Rechazada (fondos insuficientes) |

   Cualquier fecha futura, cualquier CVC y cualquier código postal.

6. Comprueba:
   - Odoo > Kora > Pedidos: el pedido `KOR-0000XX` con **Pago = Pagado** y el enlace al pago.
   - Stripe > Payments: el mismo importe.
   - Mailpit (`http://localhost:8025`): correo de confirmación con `KOR-0000XX_factura.pdf`.

Sin `STRIPE_SECRET_KEY` la tienda sigue funcionando en modo desarrollo: los pedidos se crean sin cobro.

## 5. Producción (modo live)

1. Activa la cuenta de Stripe (datos fiscales y cuenta bancaria).
2. En el `.env` del servidor: `STRIPE_SECRET_KEY=sk_live_...`.
3. En Vercel (o donde esté la web): `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=pk_live_...`.
4. Stripe > Developers > Webhooks > **Add endpoint**:
   - URL: `https://api.tudominio.com/stripe/webhook`
   - Evento: `payment_intent.succeeded`
5. Copia el **Signing secret** (`whsec_...`) a `STRIPE_WEBHOOK_SECRET` y reinicia:

   ```bash
   docker compose up -d
   ```

6. Haz una compra real pequeña y reembólsala desde Stripe.

Los reembolsos se hacen desde el panel de Stripe, igual que con Spring.

## 6. Resolución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| `/checkout` se queda en "Cargando pago..." | Falta `STRIPE_SECRET_KEY` en Odoo (respuesta 503) o la clave publicable en la web | Revisa las dos claves y reinicia ambos |
| "El pago no se ha completado" (402) al volver de Stripe | 3D Secure pendiente o tarjeta rechazada | El cliente repite el pago |
| "El importe pagado no coincide con la bolsa" (402) | Se cambió la bolsa en otra pestaña mientras se pagaba | Revisa el pago en Stripe y reembólsalo si procede |
| El webhook devuelve 400 | `STRIPE_WEBHOOK_SECRET` no corresponde al endpoint | Copia de nuevo el *Signing secret* y reinicia Odoo |
| "El importe mínimo de pago es 0,50 €" | Un código deja el total por debajo de 0,50 € | Ajusta la promoción |
