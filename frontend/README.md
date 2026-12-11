# Cambios para la web (KoraWeb/KoraFrontend)

`kora-frontend-odoo.patch` contiene todos los cambios (2 commits) que necesita la web Next.js para funcionar con Odoo. Está hecho sobre el último commit de `KoraFrontend` (`e2ad30d Cambios finales123`) y probado contra Odoo con un navegador (catálogo, imágenes, login con 2FA, código promocional, pedido, contacto, borrar reseña y panel de admin) y con `next build`.

## Aplicarlo

Desde la carpeta de `KoraFrontend`:

```bash
git checkout -b odoo-backend
```
```bash
git am /ruta/a/Odoo-Kora/frontend/kora-frontend-odoo.patch
```
```bash
cp .env.example .env.local
```

Rellena `.env.local` (ver abajo) y arranca:

```bash
npm run dev
```

## Qué cambia

| Archivo | Cambio | Problema que resuelve |
|---|---|---|
| `src/app/api/**/route.ts` (17) y `next.config.ts` | URL por defecto `http://localhost:8069` | F1: apuntaban a Spring (`:8080`) |
| `next.config.ts` | Imágenes del host de la API y, en local, permitir `localhost` | F2: las fotos subidas a Odoo no se veían (Next 16 bloquea IPs locales) |
| `src/app/admin/productos/[id]/page.tsx`, `src/app/admin/fotos/page.tsx` | Rutas `/api/admin/productos?images=1&id=...` | F3: subir y quitar fotos desde el panel no funcionaba (tampoco con Spring) |
| `src/app/api/auth/[...nextauth]/route.ts` | Cabecera `X-Kora-OAuth-Secret` | F5: cualquiera podía entrar como otro usuario llamando a `/auth/oauth-login` |
| `src/components/PaymentForm.tsx`, `src/app/api/promociones/remove/route.ts` | El código se guarda en la bolsa y el Payment Element se actualiza | O6: Stripe cobraba sin descuento |
| `src/app/pedidos/[id]/page.tsx` | Fila "Descuento (CÓDIGO)" en el pedido y en su PDF | El total no cuadraba visualmente con el subtotal |
| `src/components/ContactForm.tsx`, `src/app/footer/contactUs/page.tsx` | Formulario debajo del texto actual (el correo `mailto:` se mantiene) | F4: el panel de admin > Reportes nunca recibía mensajes |
| `src/components/Reviews/*` | Botón "Eliminar" en la reseña propia (o en todas, si eres admin) | F6: no se podían borrar reseñas |
| `src/lib/contact.ts`, `contactUs/page.tsx`, `pedidos/[id]/page.tsx` | Correo de ayuda en una constante (`NEXT_PUBLIC_HELP_EMAIL`) | F7: estaba escrito a mano en 4 sitios |
| `.env.example`, `.gitignore` | Plantilla de variables | Saber qué configurar |

## Variables (`.env.local`)

| Variable | Valor en local | En producción (Vercel) |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8069` | `https://api.tudominio.com` |
| `API_URL` | `http://localhost:8069` | `https://api.tudominio.com` |
| `NEXT_PUBLIC_FRONTEND_URL` | `http://localhost:3000` | `https://tudominio.com` |
| `NEXT_PUBLIC_HELP_EMAIL` | `koramailhelp@gmail.com` | igual |
| `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` | `pk_test_...` | `pk_live_...` |
| `KORA_OAUTH_SECRET` | la misma cadena que en el `.env` de Odoo | igual |
| `NEXTAUTH_SECRET`, `GOOGLE_*`, `FACEBOOK_*` | los que ya usabas | igual |

Si la web se abre en otra dirección que `http://localhost:3000`, pon esa dirección en `KORA_FRONTEND_URL` del `.env` de Odoo (CORS).
