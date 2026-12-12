# 13 - Publicar KORA gratis

Cómo dejar la tienda en internet, siempre encendida y **sin pagar nada**, para el proyecto final.

## Qué se usa y cuánto cuesta

| Pieza | Servicio | Precio |
|---|---|---|
| Servidor 24 horas | **Oracle Cloud, nivel "Always Free"**: máquina ARM de hasta 4 núcleos y 24 GB de RAM | 0 € para siempre |
| Dominio | **DuckDNS**: `tunombre.duckdns.org` y `api.tunombre.duckdns.org` | 0 € |
| O, sin servidor: tu ordenador + **Tailscale Funnel** | Dirección fija `https://kora.tailXXXX.ts.net`, con HTTPS incluido | 0 €, sin tarjeta |
| HTTPS | **Let's Encrypt** (Certbot) | 0 € |
| Odoo, PostgreSQL, la web | Software libre en Docker | 0 € |
| Pagos | **Stripe en modo de prueba** (tarjeta `4242 4242 4242 4242`) | 0 €, no se mueve dinero real |
| Correos | **Gmail** con contraseña de aplicación | 0 € (hasta unos 500 al día) |
| Login con Google y Facebook | Google Cloud y Meta for Developers | 0 € |

Para un proyecto final, Stripe se queda en **modo de prueba**. Se puede comprar con tarjetas de prueba y todo funciona igual (pedido, factura, cobro en Odoo), pero no se cobra a nadie. Los cobros reales exigen datos fiscales de una empresa.

**Plan A bis**, si Oracle no te deja registrarte: **Azure for Students**, sin tarjeta (más abajo).

**Plan B**, si no puedes usar Oracle ni Azure: **tu ordenador como servidor con Tailscale Funnel**. Es gratis, sin tarjeta y con dirección fija (`https://kora.tailXXXX.ts.net`), pero solo funciona mientras el ordenador esté encendido.

**Plan C**: tu ordenador con Cloudflare Tunnel, sin ninguna cuenta. La dirección cambia cada vez que se arranca.

---

## Plan A: Oracle Cloud + DuckDNS

### A1. Crear la cuenta de Oracle Cloud

1. Entra en [oracle.com/cloud/free](https://www.oracle.com/cloud/free/) > **Start for free**.
2. Rellena correo, país y nombre.
3. **Home region (región principal):** elige una cercana, por ejemplo *Spain Central (Madrid)* o *Germany Central (Frankfurt)*. **No se puede cambiar después.**
4. Te pide una **tarjeta** solo para comprobar que eres una persona. Puede aparecer una retención de 1 € que se devuelve. Con la cuenta gratuita **no se cobra nada**: Oracle no deja crear nada de pago si no conviertes la cuenta en "Pay As You Go". **No la conviertas.**
5. Espera el correo de bienvenida (minutos u horas) y entra en [cloud.oracle.com](https://cloud.oracle.com).

### A2. Crear la máquina

1. Menú ☰ > **Compute** > **Instances** > **Create instance**.
2. **Name:** `kora`.
3. **Image and shape** > **Edit**:
   - **Image:** *Canonical Ubuntu 24.04*.
   - **Shape** > *Ampere* > **VM.Standard.A1.Flex**, con **2 OCPU** y **12 GB** de memoria. Está dentro de lo gratuito (el máximo es 4 y 24).
4. **Networking:** deja *Create new virtual cloud network* y *Create new public subnet*, con **Assign a public IPv4 address** marcado.
5. **Add SSH keys:** *Generate a key pair for me* > **Save private key**. Guarda ese archivo (`ssh-key-....key`) en un sitio seguro: es la llave para entrar en la máquina.
6. **Boot volume:** marca *Specify a custom boot volume size* y pon **100 GB**. Lo gratuito llega a 200 GB.
7. **Create**. En un par de minutos sale *Running*. Apunta la **Public IP address**.

Si sale **"Out of capacity"**, no hay máquinas ARM libres en ese momento. Prueba otro *Availability domain* (AD-1, AD-2...) o vuelve a intentarlo más tarde: suele haber hueco a otras horas.

### A3. Abrir los puertos 80 y 443 en Oracle

1. En la instancia, pulsa el enlace de la **Subnet** > **Security Lists** > *Default Security List...*
2. **Add Ingress Rules**, dos veces:

| Source CIDR | IP Protocol | Destination Port |
|---|---|---|
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

### A4. El dominio gratis (DuckDNS)

1. Entra en [duckdns.org](https://www.duckdns.org) con GitHub o Google.
2. En **sub domain** escribe un nombre (por ejemplo `koratienda`) > **add domain**.
3. En **current ip** pon la IP pública de Oracle > **update ip**.

Ya tienes `koratienda.duckdns.org`. DuckDNS también hace que `api.koratienda.duckdns.org` y `www.koratienda.duckdns.org` vayan a la misma IP, sin hacer nada más.

En el resto de la guía, cambia `koratienda.duckdns.org` por el tuyo.

### A5. Entrar en la máquina

Desde tu ordenador (en Windows, en PowerShell), en la carpeta donde guardaste la llave:

```bash
ssh -i ssh-key-XXXX.key ubuntu@IP_DE_ORACLE
```

- **Mac o Linux:** si se queja de los permisos de la llave, ejecuta `chmod 600 ssh-key-XXXX.key`.
- **Windows:** si se queja, haz clic derecho en la llave > Propiedades > Seguridad > Opciones avanzadas > *Deshabilitar herencia*, y deja solo a tu usuario.

### A6. Preparar la máquina

Ya dentro (pone `ubuntu@kora`). Copia los comandos uno a uno:

```bash
sudo apt update && sudo apt upgrade -y
```
```bash
curl -fsSL https://get.docker.com | sudo sh
```
```bash
sudo apt install -y git nginx certbot python3-certbot-nginx
```

Abre los puertos web en el cortafuegos de Ubuntu de Oracle. **No uses `ufw`**: en Oracle choca con sus reglas.

```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
```
```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
```
```bash
sudo netfilter-persistent save
```

### A7. Bajar KORA y crear el `.env`

```bash
mkdir -p ~/kora && cd ~/kora
```
```bash
git clone https://github.com/JordiMon11/Odoo-Kora.git
```
```bash
git clone https://github.com/JordiMon11/Frontend_Kora.git
```
```bash
cd Odoo-Kora && cp .env.production.example .env
```

Para generar las contraseñas nuevas, ejecuta esto una vez por cada una (cuatro veces) y apunta cada resultado:

```bash
openssl rand -hex 32
```

Abre el `.env`:

```bash
nano .env
```

Rellena los `<...>`:

| Variable | Valor |
|---|---|
| `POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD` | Dos de las cadenas generadas |
| `ODOO_ADMIN_PASSWORD` | Una contraseña larga para entrar en Odoo |
| `KORA_PUBLIC_URL` | `https://api.koratienda.duckdns.org` |
| `KORA_FRONTEND_URL` | `https://koratienda.duckdns.org` |
| `KORA_SITE_DOMAIN` | `koratienda.duckdns.org` |
| `NEXTAUTH_SECRET`, `KORA_OAUTH_SECRET` | Las otras dos cadenas generadas |
| `GOOGLE_*`, `FACEBOOK_*` | Las de tus apps de Google y Facebook |
| `STRIPE_*` | Vacías: las claves de prueba se ponen en Odoo (paso A10) |
| `SMTP_PASSWORD` | La contraseña de aplicación de Gmail |

Para guardar en `nano`: `Ctrl+O`, `Enter`, y para salir, `Ctrl+X`.

### A8. Arrancar

```bash
sudo docker compose up -d --build
```

La primera vez tarda entre 5 y 15 minutos. Comprueba que está en marcha:

```bash
sudo docker compose ps
```

Tienen que salir `odoo` (*healthy*) y `web` (*running*).

### A9. Nginx y HTTPS

```bash
sudo cp deploy/nginx-kora.conf /etc/nginx/sites-available/kora
```
```bash
sudo sed -i 's/tudominio.com/koratienda.duckdns.org/g' /etc/nginx/sites-available/kora
```
```bash
sudo ln -s /etc/nginx/sites-available/kora /etc/nginx/sites-enabled/kora && sudo rm -f /etc/nginx/sites-enabled/default
```
```bash
sudo nginx -t && sudo systemctl reload nginx
```

Saca los certificados. Te pide un correo, aceptar las condiciones y si quieres recibir noticias (puedes decir que no):

```bash
sudo certbot --nginx -d koratienda.duckdns.org -d www.koratienda.duckdns.org -d api.koratienda.duckdns.org
```

Ya está en internet:

- Tienda: `https://koratienda.duckdns.org`
- Odoo: `https://api.koratienda.duckdns.org/web`, usuario `admin` y tu `ODOO_ADMIN_PASSWORD`.

Los certificados se renuevan solos.

### A10. Stripe, Google y Facebook con la dirección nueva

**Stripe, modo de prueba:**

1. En Odoo, **Kora > Configuración > Stripe**: pon las claves `pk_test_...` y `sk_test_...`, con **Estado** = *Modo de prueba* y **Publicado** marcado.
2. Pulsa **Generar su webhook**. Stripe avisará a `https://api.koratienda.duckdns.org/payment/stripe/webhook`.

**Google** (Credenciales > tu ID de cliente), añade:

- Orígenes autorizados: `https://koratienda.duckdns.org`
- URI de redireccionamiento: `https://koratienda.duckdns.org/api/auth/callback/google`
- Para la presentación basta con que tus cuentas de prueba estén en **Usuarios de prueba**. Si quieres que entre cualquiera, **Publicar app**.

**Facebook** (Inicio de sesión con Facebook > Configuración), añade:

- URI de redireccionamiento: `https://koratienda.duckdns.org/api/auth/callback/facebook`
- En modo *Desarrollo* solo entran las cuentas de **Roles de la app**. Para que entre cualquiera, pasa la app a **Activo**. Te pedirá la URL de privacidad: `https://koratienda.duckdns.org/footer/privacy`.

### A11. Llevar tus datos (productos, clientes, fotos)

**1. En tu ordenador**, desde `Odoo-Kora`, haz la copia:

```bash
./scripts/backup.sh
```

Crea `backups/FECHA/` con `db.dump` y `filestore.tar.gz`.

**2. Súbela al servidor.** Primero crea la carpeta en el servidor (desde tu ordenador):

```bash
ssh -i ssh-key-XXXX.key ubuntu@IP_DE_ORACLE mkdir -p kora/Odoo-Kora/backups
```

Y copia la copia de seguridad, cambiando `FECHA` por el nombre de la carpeta:

```bash
scp -i ssh-key-XXXX.key -r backups/FECHA ubuntu@IP_DE_ORACLE:~/kora/Odoo-Kora/backups/
```

**3. En el servidor**, restáurala y reinicia:

```bash
cd ~/kora/Odoo-Kora && sudo ./scripts/restore.sh backups/FECHA
```
```bash
sudo docker compose up -d
```

Al arrancar, Odoo coge las direcciones y claves del `.env` del servidor.

### A12. Que siga funcionando

- Los contenedores se vuelven a arrancar solos si la máquina se reinicia.
- **Copias de seguridad automáticas:** las explica [06 - Publicar en internet](06-produccion.md#11-copias-de-seguridad).
- **Actualizar** cuando haya cambios en GitHub:

```bash
cd ~/kora/Frontend_Kora && git pull
```
```bash
cd ~/kora/Odoo-Kora && git pull && sudo docker compose up -d --build
```

- **Aviso de Oracle:** puede recuperar máquinas gratuitas que pasen 7 días casi sin uso (CPU, red y memoria por debajo del 20 %). Avisa antes por correo. Si ves ese aviso, entra en la tienda, navega un poco o reinicia la máquina desde el panel. Tus datos están en el disco y en las copias.

---

## Plan A bis: Azure for Students + DuckDNS

Si Oracle no te deja registrarte. **Azure for Students** no pide tarjeta: da crédito gratis al año (unos 100 $) mientras seas estudiante. Cuando el crédito se acaba, la máquina se para; **no te cobran nada**.

**Cuánto dura el crédito:** una máquina de 2 núcleos y 4 GB encendida todo el día gasta unos 30–40 $ al mes, así que unos 100 $ dan para 2–3 meses. Si la **detienes** desde el panel cuando no la uses, casi no gasta (solo el disco y la IP, 2–5 $ al mes) y el crédito dura todo el curso. Mira lo gastado en **Suscripciones > Azure for Students > Análisis de costos**.

### Z1. Crear la máquina

En [portal.azure.com](https://portal.azure.com):

1. Arriba, en el buscador, escribe **Máquinas virtuales** y ábrelo > **Crear** > **Máquina virtual de Azure**.
2. Pestaña **Datos básicos**:

| Campo | Qué poner |
|---|---|
| Suscripción | *Azure for Students* |
| Grupo de recursos | **Crear nuevo** > `kora` |
| Nombre de la máquina virtual | `kora` |
| Región | *(Europe) Spain Central*, *West Europe* o *North Europe*. Si al crear da un error de "directiva" o "no permitida", prueba otra |
| Opciones de disponibilidad | *No se requiere redundancia de la infraestructura* |
| Tipo de seguridad | *Estándar* |
| Imagen | *Ubuntu Server 24.04 LTS - x64 Gen2* |
| Instancia de Azure Spot | Sin marcar |
| Tamaño | **Ver todos los tamaños** > **Standard_B2s** (2 vCPU, 4 GiB). Si no aparece o no está disponible: **Standard_B2als_v2** (2 vCPU, 4 GiB) |
| Tipo de autenticación | *Clave pública SSH* |
| Nombre de usuario | `azureuser` |
| Origen de clave pública SSH | *Generar un nuevo par de claves*, con nombre `kora_key` |
| Puertos de entrada públicos | *Permitir los puertos seleccionados*: **HTTP (80)**, **HTTPS (443)** y **SSH (22)** |

3. Pestaña **Discos**: **Tipo de disco del sistema operativo** = *SSD estándar*, que es más barato que *Premium*. El tamaño por defecto (30 GB) basta.
4. Pestaña **Redes**: déjalo como viene (red virtual nueva e IP pública nueva). Marca **Eliminar la IP pública y la NIC cuando se elimine la máquina virtual**.
5. **Revisar y crear** > **Crear**. Sale una ventana: **Descargar clave privada y crear recurso**. Se descarga `kora_key.pem`. **Guárdalo bien: solo se puede descargar esta vez.**
6. Cuando ponga *Se completó la implementación*, pulsa **Ir al recurso** y apunta la **Dirección IP pública**. Esa IP no cambia aunque detengas la máquina.

Los puertos 80, 443 y 22 ya quedan abiertos en Azure (paso 2). No hay que tocar ningún cortafuegos más.

### Z2. Dominio y entrada

1. **DuckDNS:** igual que el paso [A4](#a4-el-dominio-gratis-duckdns), con la IP de Azure.
2. **Entrar en la máquina** desde tu ordenador (en Windows, en PowerShell), en la carpeta donde está la llave:

```bash
ssh -i kora_key.pem azureuser@IP_DE_AZURE
```

La primera vez pregunta si confías en la máquina: escribe `yes`. Si se queja de los permisos de la llave, mira el paso [A5](#a5-entrar-en-la-máquina).

### Z3. El resto, igual que en Oracle

Sigue desde [A6](#a6-preparar-la-máquina) con dos diferencias:

- En A6, haz solo los tres primeros comandos (actualizar, Docker y Nginx). **Sáltate los de `iptables`**: en Azure no hacen falta.
- Donde ponga `ubuntu@IP_DE_ORACLE`, usa `azureuser@IP_DE_AZURE` y la llave `kora_key.pem`. Y donde ponga `ubuntu@kora`, saldrá `azureuser@kora`.

Pasos que siguen: A7 (`.env`), A8 (arrancar), A9 (HTTPS), A10 (Stripe, Google, Facebook), A11 (tus datos) y A12 (mantenimiento).

### Z4. Encender y apagar para ahorrar crédito

- **Apagar:** en el portal, máquina `kora` > **Detener**. Tiene que quedar *Detenida (desasignada)*. Apagar desde dentro con `sudo poweroff` **no** ahorra.
- **Encender:** **Iniciar**. En 1–2 minutos la tienda vuelve a estar en internet, con la misma dirección; Odoo y la web arrancan solos.
- **Apagado automático cada noche** (opcional): máquina > **Operaciones** > **Apagado automático**.

---

## Plan B: tu ordenador con dirección fija (Tailscale Funnel) ⭐ recomendado si no tienes servidor

Tu ordenador hace de servidor. **Tailscale Funnel** lo publica en internet con HTTPS y una **dirección fija** que no cambia nunca:

- tienda: `https://kora.tailXXXX.ts.net`
- Odoo: `https://kora.tailXXXX.ts.net:8443`

Es gratis, **sin tarjeta**, sin tocar el router y sin instalar nada aparte de Docker: Tailscale va dentro del mismo `docker compose`. Solo hace falta una cuenta de Tailscale, que se crea con **GitHub** o Google.

La única condición es que la tienda está en internet **mientras el ordenador esté encendido** y Docker Desktop abierto.

### T1. Prepara el ordenador

1. KORA tiene que funcionar ya en tu ordenador: `http://localhost:3000` y `http://localhost:8069` (pasos de la [Guía de puesta en marcha](funcional/GUIA-PUESTA-EN-MARCHA.md)).
2. **Docker Desktop** > **Settings** > **General** > marca **Start Docker Desktop when you sign in**.
3. Que no se suspenda:
   - **Windows:** Configuración > Sistema > Inicio/apagado y batería > "Suspender" = **Nunca** (al menos enchufado).
   - **Mac:** Ajustes > Batería o Energía > "Evitar la suspensión automática".

### T2. Cuenta de Tailscale

1. Entra en [login.tailscale.com/start](https://login.tailscale.com/start) e inicia sesión con **GitHub** (con tu cuenta JordiMon11). También vale Google o Microsoft.
2. Si te pregunta para qué lo usarás, elige cualquier opción.
3. Si te pide instalar Tailscale en un dispositivo, puedes saltártelo: no hace falta.
4. El plan **Personal** es gratuito.

### T3. Activar HTTPS y apuntar el nombre de tu red

1. En el panel de Tailscale, pestaña **DNS**.
2. Apunta el **Tailnet name**, algo como `tail1234ab.ts.net`. En esta guía lo llamamos `tailXXXX.ts.net`.
3. Baja hasta **HTTPS Certificates** y pulsa **Enable HTTPS**.

### T4. Crear la clave para Docker

1. Pestaña **Settings** > **Keys** > **Generate auth key...**
2. Description: `kora`. Deja **Reusable** y **Ephemeral** sin marcar.
3. **Generate key**. Copia la clave (`tskey-auth-...`): solo se ve una vez.

La clave solo sirve para registrar la máquina la primera vez. Después, aunque caduque, la máquina sigue conectada.

### T5. El `.env`

En `Odoo-Kora/.env`, cambia o añade estas líneas, poniendo tu `tailXXXX.ts.net`:

```dotenv
COMPOSE_PROFILES=web,publicar
TS_AUTHKEY=tskey-auth-...
KORA_TS_HOSTNAME=kora
KORA_PUBLIC_URL=https://kora.tailXXXX.ts.net:8443
KORA_FRONTEND_URL=https://kora.tailXXXX.ts.net
KORA_SITE_DOMAIN=kora.tailXXXX.ts.net
ODOO_PROXY_MODE=True
```

El resto del `.env` se queda como lo tienes.

### T6. Arrancar

```bash
docker compose up -d --build
```

Comprueba que Tailscale se ha conectado:

```bash
docker compose logs tunnel --tail 30
```

La primera vez tarda 1–2 minutos en sacar el certificado HTTPS.

Ábrelo **desde el móvil con datos** (no con tu wifi), para comprobar que se ve desde fuera:

- tienda: `https://kora.tailXXXX.ts.net`
- Odoo: `https://kora.tailXXXX.ts.net:8443/web`

En tu panel de Tailscale, pestaña **Machines**, aparecerá `kora` con la etiqueta **Funnel**.

**Si los logs dicen que Funnel no está permitido:**

1. En el panel, pestaña **Access controls**, comprueba que dentro de las llaves `{ }` principales hay esto (en las redes nuevas ya viene):

```json
"nodeAttrs": [
  { "target": ["autogroup:member"], "attr": ["funnel"] }
]
```

2. Guarda los cambios y reinicia el contenedor:

```bash
docker compose restart tunnel
```

### T7. Google, Facebook y Stripe con la dirección nueva

Como la dirección es fija, esto se hace **una sola vez**.

- **Google** (Credenciales > tu ID de cliente):
  - origen `https://kora.tailXXXX.ts.net`;
  - redirección `https://kora.tailXXXX.ts.net/api/auth/callback/google`.
  - Deja la app en modo de prueba, con tus cuentas en **Usuarios de prueba**.
- **Facebook** (Inicio de sesión con Facebook > Configuración):
  - redirección `https://kora.tailXXXX.ts.net/api/auth/callback/facebook`.
- **Stripe** (modo de prueba): crea el webhook **a mano**, como explica el punto 4 de [11 - Stripe](11-stripe.md):
  - URL: `https://kora.tailXXXX.ts.net/payment/stripe/webhook` (sin `:8443`; la tienda se lo pasa a Odoo);
  - copia el `whsec_...` en Odoo, en **Kora > Configuración > Stripe**.
  - No uses el botón "Generar su webhook": pondría la dirección con `:8443`.

### T8. Día a día

- **Encender:** enciende el ordenador y abre Docker Desktop. KORA y el túnel arrancan solos.
- **Dejar de publicar** (la tienda sigue en `localhost`):
  1. Detén el túnel:
     ```bash
     docker compose stop tunnel
     ```
  2. En el `.env`, deja `COMPOSE_PROFILES=web`.
- **Volver a publicar:** pon otra vez `COMPOSE_PROFILES=web,publicar` y arranca:
  ```bash
  docker compose up -d
  ```
- **Tus datos** son los de tu ordenador: no hay que copiar nada.

---

## Plan C: tu ordenador con dirección temporal (Cloudflare Tunnel)

Para cuando Oracle no da máquina o para el día de la presentación. Es gratis, sin cuenta, y no hay que tocar el router. A cambio:

- solo funciona mientras el ordenador esté encendido;
- **la dirección cambia cada vez** que arrancas el túnel.

1. Instala `cloudflared` desde [developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/). En Windows: `winget install Cloudflare.cloudflared`.
2. Con KORA arrancado en tu ordenador, abre **dos** terminales y deja cada una abierta:

```bash
cloudflared tunnel --url http://localhost:3000
```
```bash
cloudflared tunnel --url http://localhost:8069
```

   Cada una muestra una dirección `https://algo-al-azar.trycloudflare.com`. La primera es la tienda y la segunda, Odoo.
3. En tu `.env`:

```dotenv
KORA_FRONTEND_URL=https://<dirección de la tienda>
KORA_PUBLIC_URL=https://<dirección de Odoo>
ODOO_PROXY_MODE=True
```

4. Aplica los cambios:

```bash
docker compose up -d --build
```

5. Si vas a usar Google y Facebook, añade en sus paneles la dirección nueva de la tienda con `/api/auth/callback/google` y `/api/auth/callback/facebook`.

Al terminar, deja el `.env` como estaba (`localhost` y `ODOO_PROXY_MODE=False`) y vuelve a ejecutar `docker compose up -d --build`.

---

## Si algo falla

| Síntoma | Causa | Qué hacer |
|---|---|---|
| El navegador no carga nada | Puertos cerrados | Pasos A3 (Oracle) y A6 (`iptables`) |
| Certbot falla con *Timeout* o *Connection refused* | Lo mismo, o DuckDNS no apunta a la IP | Pasos A3, A4 y A6; comprueba con `ping koratienda.duckdns.org` |
| La tienda abre pero sale vacía | No hay productos publicados | En Odoo, pestaña Kora del producto: **Publicado en la web** y **Destacado** |
| Error 502 | Odoo o la web no están en marcha | `sudo docker compose ps` y `sudo docker compose logs web odoo` |
| `redirect_uri_mismatch` al entrar con Google | Falta la dirección en Google | Paso A10 |
| No llegan los correos | Contraseña de Gmail | `SMTP_*` en el `.env`; `sudo docker compose logs odoo` |
