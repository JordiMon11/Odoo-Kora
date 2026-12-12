# La web de KORA

La web (Next.js) está en su propio repositorio: **[JordiMon11/Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora)**.

Para arrancar Odoo y la web a la vez, clona los dos repositorios uno al lado del otro:

```
carpeta/
  Odoo-Kora/       <- este repositorio
  Frontend_Kora/   <- la web
```

y desde `Odoo-Kora` ejecuta `docker compose up -d --build`. El servicio `web` del
`docker-compose.yml` construye la web desde `../Frontend_Kora` (se cambia con `KORA_WEB_DIR` en `.env`).

Pasos completos: [docs/funcional/GUIA-PUESTA-EN-MARCHA.md](../docs/funcional/GUIA-PUESTA-EN-MARCHA.md).

Cómo está organizado el código de la web: [README de Frontend_Kora](https://github.com/JordiMon11/Frontend_Kora#readme).
