# 11 - Stripe: cobros gestionados por Odoo

Cada compra de la tienda pasa por Odoo: el pedido se crea en Odoo, el cobro lo hace el **módulo oficial de Stripe de Odoo** (`payment_stripe`) y, cuando Stripe confirma el pago, Odoo confirma el pedido, crea la factura y registra el cobro en la contabilidad. La web solo muestra el formulario de tarjeta de Stripe.

![Pagos de Stripe en Odoo](img/odoo-pagos-stripe.png)

## 1. Cómo funciona una compra

| Paso | Quién | Qué pasa |
|---|---|---|
| 1 | Web (`/checkout`) | Llama a `POST /checkout/create-payment-intent/{bagId}` con el token del cliente |
| 2 | Odoo | Crea el **pedido** `KOR-000123` en estado *presupuesto* con las líneas de la bolsa y el descuento |
| 3 | Odoo | Crea una **transacción de pago** (`payment.transaction`) con el proveedor Stripe y pide a Stripe un *PaymentIntent* por el total del pedido. La referencia del pago en Stripe es `KOR-000123` |
| 4 | Web | Muestra el **Payment Element** de Stripe con la clave publicable que le da Odoo y el cliente paga |
| 5 | Stripe → Odoo | El **webhook** de Odoo (`/payment/stripe/webhook`) recibe `payment_intent.succeeded`. Odoo comprueba la firma, la referencia y que el **importe y la moneda** coinciden con la transacción |
| 6 | Odoo | Confirma el pedido, crea y valida la **factura**, registra el **cobro** y la concilia |
| 7 | Odoo | Envía el correo de KORA con la factura PDF, cierra la bolsa y suma un uso al código promocional |
| 8 | Web (`/checkout/success`) | Llama a `POST /orders/from-bag/{bagId}`. Si el webhook aún no ha llegado, Odoo pregunta a Stripe y hace los pasos 5-7 en ese momento |

Llamar a `from-bag` varias veces o que llegue el webhook después devuelve siempre el mismo pedido: no hay pedidos ni facturas duplicadas.

## 2. Por qué es seguro

| Riesgo | Cómo se evita |
|---|---|
| Que la web cambie el precio | El importe sale siempre del pedido de Odoo. La web no envía importes |
| Avisos de pago falsos | Odoo solo acepta webhooks firmados con el secreto de Stripe (`whsec_...`) y de menos de 10 minutos |
| Pagar menos de lo debido | Odoo compara el importe y la moneda cobrados con la transacción; si no coinciden, la transacción queda en error y el pedido no se confirma |
| Pagar la bolsa de otro | Solo el dueño de la bolsa puede pagarla y recoger el pedido |
| Pedidos sin cobrar | Odoo no confirma ningún pedido sin pago, salvo que se active a propósito el modo desarrollo (`KORA_ALLOW_UNPAID_ORDERS=1`) |
| Robo de tarjetas | Los datos de la tarjeta van directamente del navegador a Stripe. Ni la web ni Odoo los ven |
| Robo de claves | La clave secreta solo está en Odoo y solo la ven los administradores. La web solo conoce la clave publicable |

## 3. Opciones que se valoraron

| | Opción | Resultado |
|---|---|---|
| **A** | **Módulo oficial `payment_stripe` de Odoo + Payment Element en la web (aplicada)** | Todo queda en Odoo (pedido, transacción, factura, cobro, reembolsos) y la web se ve igual que antes |
| B | PaymentIntent propio programado en `kora_api` | Era la versión 3.0. Funcionaba, pero el pago no quedaba registrado en la contabilidad de Odoo |
| C | Stripe Checkout (página de Stripe) | El cliente salía de la web de KORA |
| D | Payment Links | Sin bolsa, stock ni pedidos automáticos |

## 4. Configurarlo en Odoo

Todo se hace en Odoo: **Kora > Configuración > Stripe** (o Facturación > Configuración > Proveedores de pago > Stripe).

![Ajustes de Kora](img/odoo-ajustes-kora.png)

1. Crea una cuenta en [stripe.com](https://dashboard.stripe.com/register) (gratis) y deja activado el **modo de prueba**.
2. Copia las claves de [Developers > API keys](https://dashboard.stripe.com/test/apikeys) en el proveedor Stripe de Odoo, pestaña **Credenciales**:

   | Clave de Stripe | Campo en Odoo |
   |---|---|
   | `pk_test_...` | Clave publicable |
   | `sk_test_...` | Clave secreta |

3. Pon el **Estado** en *Modo de prueba* (con claves `test`) o *Habilitado* (con claves `live`) y marca **Publicado**.
4. Webhook (para que Odoo se entere de los pagos aunque el cliente cierre la pestaña):
   - Con Odoo publicado en Internet: botón **Generar su webhook** en el mismo formulario. Odoo lo crea en Stripe y guarda el secreto.
   - A mano: en Stripe > Developers > Webhooks > *Add endpoint*, URL `https://api.tudominio.com/payment/stripe/webhook` y los eventos `payment_intent.succeeded`, `payment_intent.amount_capturable_updated`, `payment_intent.payment_failed`, `charge.refunded` y `charge.refund.updated`. Copia el *Signing secret* (`whsec_...`) en el campo **Secreto de firma del webhook** de Odoo.

También se pueden dar las claves en el `.env` (`STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`): al arrancar, Odoo las copia al proveedor Stripe y lo activa en el modo que corresponde a la clave.

La web ya no necesita ninguna clave de Stripe: la clave publicable se la da Odoo en cada pago.

## 5. Probarlo en local

1. Claves de prueba en Odoo (punto 4).
2. Webhooks en local con Stripe CLI, sin instalar nada:

   ```bash
   ./scripts/stripe-webhook.sh
   ```

   Pide a Stripe el secreto de firma, lo guarda en `STRIPE_WEBHOOK_SECRET`, reinicia Odoo y deja el servicio `stripe-cli` reenviando los eventos a `/payment/stripe/webhook`. Para ver los eventos:

   ```bash
   docker compose logs -f stripe-cli
   ```

3. Paga en la web con las tarjetas de prueba (cualquier fecha futura, CVC y código postal):

   | Tarjeta | Resultado |
   |---|---|
   | `4242 4242 4242 4242` | Pago correcto |
   | `4000 0025 0000 3155` | Pide autenticación 3D Secure |
   | `4000 0000 0000 9995` | Rechazada (fondos insuficientes) |

4. Comprueba en Odoo:
   - **Kora > Cobros > Pagos de Stripe**: la transacción `KOR-0000XX` en estado *Confirmado*.
   - **Kora > Cobros > Facturas**: la factura `INV/2026/000XX` *Pagada*.
   - **Kora > Pedidos**: el pedido con **Pago = Pagado** y el enlace al pago en Stripe.
   - Mailpit (`http://localhost:8025`): correo de confirmación con `KOR-0000XX_factura.pdf`.

## 6. Producción

1. Activa la cuenta de Stripe (datos fiscales y cuenta bancaria).
2. En Odoo, proveedor Stripe: claves `pk_live_...` y `sk_live_...`, estado **Habilitado**.
3. Crea el webhook (punto 4) con la dirección pública de Odoo.
4. Haz una compra real pequeña y reembólsala.

## 7. Reembolsos

Desde Odoo: abre la transacción en **Kora > Cobros > Pagos de Stripe** y pulsa **Reembolsar** (también se puede hacer desde la factura con una nota de crédito). Odoo lo pide a Stripe y lo registra en la contabilidad. Si se hace desde el panel de Stripe, el webhook `charge.refunded` lo refleja en Odoo.

## 8. Qué guarda Odoo de cada pago

| Dónde | Qué |
|---|---|
| Pedido (pestaña Kora) | Estado del pago, importe cobrado, ID del PaymentIntent y enlace al panel de Stripe |
| Transacción de pago | Referencia `KOR-...`, importe, método (VISA, Mastercard...), estado e historial |
| Factura | Factura de cliente validada y conciliada con el cobro |
| Pago contable | Asiento en el diario del proveedor Stripe |
| **Kora > Cobros > Pagos sin completar** | Pedidos en presupuesto cuyo pago no se terminó. Se cancelan solos cuando caduca la bolsa (30 minutos) |

## 9. Resolución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| La página de pago dice "Stripe no está activado en Odoo" (503) | El proveedor Stripe está desactivado o sin claves | Kora > Configuración > Stripe: claves y estado |
| La página de pago lleva al login | La bolsa es de invitado: para pagar hay que iniciar sesión | Inicia sesión; la bolsa se conserva |
| "El pago no se ha completado" (402) al volver de Stripe | 3D Secure pendiente, tarjeta rechazada o pago aún en proceso | El cliente repite el pago; si estaba en proceso, el webhook confirmará el pedido |
| La transacción queda en *Error* con "importe no coincide" | Lo cobrado no es lo que dice Odoo | Revisa el pago en Stripe y reembólsalo |
| El webhook responde 403 | El secreto de firma no corresponde al endpoint | Copia de nuevo el *Signing secret* en Odoo |
| "El importe mínimo de pago es 0,50 €" | Un código deja el total por debajo de 0,50 € | Ajusta la promoción |
| El pedido se confirma pero no hay factura | Falta un diario de ventas o la contabilidad no está configurada | Facturación > Configuración: revisa el plan contable y los diarios |
