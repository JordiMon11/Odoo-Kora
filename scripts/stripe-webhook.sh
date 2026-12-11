#!/bin/bash
# Webhooks de Stripe en local con Stripe CLI (sin instalar nada: usa Docker).
# 1. Obtiene el secreto de firma (whsec_...) y lo guarda en STRIPE_WEBHOOK_SECRET del .env.
# 2. Arranca el reenvío de los eventos de pago al webhook de Stripe de Odoo (/payment/stripe/webhook).
#    Odoo guarda el secreto en el proveedor de pago Stripe al arrancar.
# Requiere STRIPE_SECRET_KEY=sk_test_... en el .env.
set -e
cd "$(dirname "$0")/.."
source scripts/_env.sh

if [[ "${STRIPE_SECRET_KEY}" != sk_test_* ]]; then
    echo "Pon tu clave de test (sk_test_...) en STRIPE_SECRET_KEY del .env. Stripe CLI en local solo se usa en modo test."
    exit 1
fi

echo "Pidiendo el secreto de firma a Stripe..."
SECRET=$(docker compose --profile stripe run --rm -T stripe-cli listen --print-secret | tr -d '\r\n')
if [[ "$SECRET" != whsec_* ]]; then
    echo "No se pudo obtener el secreto: $SECRET"
    exit 1
fi

if grep -q '^STRIPE_WEBHOOK_SECRET=' .env; then
    sed -i.bak "s|^STRIPE_WEBHOOK_SECRET=.*|STRIPE_WEBHOOK_SECRET=${SECRET}|" .env && rm -f .env.bak
else
    echo "STRIPE_WEBHOOK_SECRET=${SECRET}" >> .env
fi
echo "STRIPE_WEBHOOK_SECRET guardado en .env"

# Odoo lee los secretos al arrancar
docker compose up -d
docker compose --profile stripe up -d stripe-cli
echo "Listo. Ver los eventos: docker compose logs -f stripe-cli"
