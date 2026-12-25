# KORA: document funcional

| | |
|---|---|
| Projecte | KORA, botiga en línia de calçat amb Odoo com a backend |
| Mòdul | Projecte |
| Autor | JordiMon11 |
| Versió del document | 1.0 |
| Data | 25 de desembre de 2026 |
| Repositoris | `Odoo-Kora` (backend i documentació) · `Frontend_Kora` (web) |

## Índex

1. [Introducció i context](#1-introducció-i-context)
2. [Anàlisi de requisits](#2-anàlisi-de-requisits)
3. [Usuaris i rols](#3-usuaris-i-rols)
4. [Casos d'ús i escenaris](#4-casos-dús-i-escenaris)
5. [Model de dades](#5-model-de-dades)
6. [Disseny de la interfície](#6-disseny-de-la-interfície)
7. [Tecnologies i organització del desenvolupament](#7-tecnologies-i-organització-del-desenvolupament)
8. [Anàlisi de riscos](#8-anàlisi-de-riscos)
9. [Validació i criteris d'èxit](#9-validació-i-criteris-dèxit)
10. [Síntesi i tancament](#10-síntesi-i-tancament)

---

## 1. Introducció i context

### 1.1 Situació actual

KORA és una botiga en línia de calçat (sabatilles i sabates d'home, de dona, unisex i infantils). El projecte de partida tenia dues parts:

- una **web** feta amb Next.js, que és el que veu el client;
- un **backend** fet amb Spring Boot (Java), que guardava les dades i exposava una API REST.

Aquest projecte de partida tenia diversos problemes:

- **Errors i funcionalitats a mig fer:** pagaments que no generaven comanda ni factura, correus incomplets, fotos allotjades en serveis externs i un panell `/admin` dins de la web amb poques funcions.
- **Gestió feixuga:** totes les tasques de gestió (productes, estoc, comandes, factures, clients, cobraments) s'havien de programar a mà al backend. No hi havia facturació ni comptabilitat reals.
- **Seguretat millorable:** la verificació en dos passos la imposava només la web, i la galeta de «Recorda'm» es podia falsificar.
- **Valors fixos al codi** i duplicats entre la web i el servidor.

Aquesta situació afecta tres col·lectius:

- **Els clients**, que necessiten comprar amb seguretat i rebre la comanda, la factura i els avisos d'enviament.
- **El personal de la botiga**, que necessita gestionar el catàleg, les comandes i els cobraments sense tocar codi.
- **El responsable tècnic**, que ha de mantenir el sistema i posar-lo en marxa.

### 1.2 Solució proposada

Es proposa **substituir el backend Spring Boot per Odoo 19**, un programari de gestió empresarial (ERP) de codi obert que ja inclou vendes, facturació, comptabilitat, clients i pagaments. Per fer-ho es desenvolupa un **mòdul propi d'Odoo, `kora_api`**, que:

- ofereix la **mateixa API REST** que oferia Spring, de manera que la web continua funcionant amb canvis mínims;
- converteix cada compra en una **comanda d'Odoo**, amb el pagament de Stripe, la factura i el cobrament registrats a la comptabilitat;
- guarda a Odoo **totes les fotos** de productes i de perfils;
- verifica a Odoo els inicis de sessió amb **Google i Facebook**;
- envia els **correus** de la botiga amb un disseny comú i la factura en PDF adjunta;
- trasllada **tota l'administració a la interfície d'Odoo** (menú *Kora*), de manera que s'elimina el panell `/admin` de la web.

A més, es **reorganitza i corregeix la web**:

- un únic punt de connexió amb Odoo;
- cap valor fix al codi;
- la sessió es guarda en galetes protegides;
- s'hi afegeixen capçaleres de seguretat.

També es prepara la posada en marxa amb **Docker** perquè tot el sistema arrenqui amb una sola ordre.

Com a ampliació **opcional**, si el calendari ho permet, es desenvoluparà una **aplicació per a Android** que embolcalli la web.

### 1.3 Valor que aporta

- **Gestió centralitzada:** productes, estoc per talla, comandes, factures, cobraments, promocions, ressenyes i missatges es gestionen des d'Odoo, amb pantalles i sense programar.
- **Compres completes i legals:** cada pagament genera una comanda, una factura conforme al Reial decret 1619/2012 i un cobrament registrat.
- **Més seguretat per als clients:** verificació en dos passos exigida pel servidor, sessions que no es poden robar des de la pàgina i enllaços de recuperació segurs.
- **Menys codi propi per mantenir:** s'aprofiten els mòduls oficials d'Odoo (vendes, facturació, pagaments amb Stripe).
- **Cost zero:** totes les eines i serveis utilitzats són gratuïts o de codi obert.

### 1.4 Abast

| Inclòs | Fora de l'abast |
|---|---|
| Mòdul `kora_api` per a Odoo 19 amb l'API REST de la botiga | Gestió logística real: transportistes, etiquetes, seguiment extern |
| Catàleg, cerca, filtres, fitxa de producte, ressenyes i preferits | Botiga física, terminal de punt de venda o tauleta de caixa |
| Comptes de client: registre, inici de sessió, 2FA, Google, Facebook | Altres mètodes de pagament (Bizum, PayPal, transferència) |
| Bossa, codis promocionals, pagament amb Stripe, comanda, factura i correus | Diverses monedes, idiomes i botigues |
| Administració completa des d'Odoo (menú *Kora* i *Ajustos > Kora*) | Programa de fidelització o punts |
| Migració de les dades de Spring a Odoo | Aplicació per a iOS |
| Correcció d'errors i reorganització de la web | Desplegament en un servidor de pagament |
| Posada en marxa amb Docker i documentació | |
| *Opcional:* aplicació Android que embolcalla la web | |

---

## 2. Anàlisi de requisits

### 2.1 Requisits funcionals

El sistema ha de cobrir tot el recorregut de compra del client (des de consultar el catàleg fins a rebre la comanda) i la gestió de la botiga des d'Odoo.

**Catàleg i productes**

| Codi | Descripció del requisit |
|---|---|
| RF1 | Qualsevol usuari pot consultar el catàleg de productes publicats, amb foto, marca, nom i preu. |
| RF2 | L'usuari pot filtrar els productes per categoria (home, dona, nens, unisex), per marca i per preu màxim, i ordenar-los per preu. |
| RF3 | L'usuari pot cercar productes per text. |
| RF4 | La fitxa de producte mostra les fotos, la descripció, el preu amb IVA, les talles amb el seu estoc i les ressenyes. |
| RF5 | La pàgina d'inici mostra els productes destacats i les novetats que el gestor marca a Odoo. |

**Comptes i accés**

| Codi | Descripció del requisit |
|---|---|
| RF6 | El visitant pot crear un compte amb nom, nom d'usuari, correu i contrasenya. |
| RF7 | El sistema comprova si el correu ja té compte i porta l'usuari a l'inici de sessió o al registre. |
| RF8 | L'usuari inicia sessió amb correu i contrasenya i, a continuació, amb un codi de 6 xifres que rep per correu (verificació en dos passos). |
| RF9 | L'usuari pot marcar «Recorda'm» perquè aquell dispositiu no li demani el codi durant 30 dies. |
| RF10 | L'usuari pot iniciar sessió amb el seu compte de Google o de Facebook. |
| RF11 | L'usuari pot demanar un enllaç per restablir la contrasenya i fixar-ne una de nova. |
| RF12 | L'usuari amb sessió pot canviar la contrasenya i rep un correu d'avís. |
| RF13 | L'usuari pot consultar i modificar les seves dades personals i la foto de perfil. |
| RF14 | L'usuari pot tancar la sessió. |

**Compra**

| Codi | Descripció del requisit |
|---|---|
| RF15 | L'usuari pot afegir un producte a la bossa triant talla i quantitat, sempre que hi hagi estoc. |
| RF16 | L'usuari pot modificar les quantitats o treure articles de la bossa. |
| RF17 | El sistema reserva l'estoc dels articles de la bossa durant un temps limitat i l'allibera si la bossa caduca. |
| RF18 | L'usuari pot aplicar un codi promocional vàlid i veure el descompte al total. |
| RF19 | L'usuari pot pagar la comanda amb targeta a través de Stripe. |
| RF20 | Quan Stripe confirma el pagament, el sistema crea la comanda, la factura i el cobrament a Odoo i envia el correu de confirmació amb la factura en PDF. |
| RF21 | El sistema impedeix confirmar una comanda si l'import cobrat no coincideix amb el de la comanda. |

**Postvenda i interacció**

| Codi | Descripció del requisit |
|---|---|
| RF22 | L'usuari pot consultar les seves comandes i l'estat de cadascuna (pendent, enviada, en trànsit, lliurada). |
| RF23 | L'usuari pot veure el detall d'una comanda i descarregar-ne la factura en PDF. |
| RF24 | El client rep un correu cada vegada que canvia l'estat de la seva comanda. |
| RF25 | L'usuari pot desar productes a preferits i treure'ls. |
| RF26 | L'usuari registrat pot publicar una ressenya (de 1 a 5 estrelles i un comentari) d'un producte i eliminar les seves. |
| RF27 | Qualsevol usuari pot enviar un missatge de contacte a la botiga. |

**Gestió des d'Odoo**

| Codi | Descripció del requisit |
|---|---|
| RF28 | El gestor pot crear i modificar productes, les seves fotos, les talles i l'estoc per talla des d'Odoo. |
| RF29 | El gestor pot consultar les comandes, canviar-ne l'estat d'enviament i consultar factures i cobraments. |
| RF30 | El gestor pot crear, activar i desactivar codis promocionals amb tipus, valor, import mínim, usos i dates. |
| RF31 | El gestor pot llegir els missatges de contacte i respondre'ls; el client rep la resposta per correu. |
| RF32 | El gestor pot moderar ressenyes i consultar clients, bosses i preferits. |
| RF33 | L'administrador pot configurar la botiga des d'*Ajustos > Kora*: adreça de la web, correu remitent, dades fiscals per a les factures, Stripe, Google i Facebook. |
| RF34 | L'administrador pot enviar-se tots els correus de prova de la botiga per revisar-ne el disseny. |
| RF35 | L'administrador pot importar a Odoo els usuaris, productes, comandes i promocions de la base de dades de Spring, conservant les contrasenyes i els números de comanda. |

**Ampliació opcional**

| Codi | Descripció del requisit |
|---|---|
| RF36 *(opcional)* | L'usuari pot instal·lar una aplicació Android que obre la botiga amb totes les funcions de la web. |

### 2.2 Requisits no funcionals

| Codi | Descripció del requisit |
|---|---|
| RNF1 | **Adaptable:** la web s'ha de poder utilitzar en ordinador, tauleta i mòbil (amplades de 360 px a 1920 px). |
| RNF2 | **Rendiment:** les pàgines de catàleg i de producte s'han de carregar en menys de 3 segons en una connexió domèstica de 20 Mb/s, amb el servidor en funcionament normal. |
| RNF3 | **Contrasenyes:** es guarden amb un algorisme de hash segur (el d'Odoo, PBKDF2-SHA512). Les contrasenyes antigues de Spring (BCrypt) es reconeixen i es converteixen al primer inici de sessió. |
| RNF4 | **Contrasenyes fortes:** com a mínim 8 caràcters, amb majúscula, minúscula, número i símbol. |
| RNF5 | **Verificació en dos passos al servidor:** Odoo no lliura cap sessió amb només la contrasenya, sense el codi de 6 xifres (vàlid 10 minuts, un sol ús, s'anul·la després de 5 errors). |
| RNF6 | **Sessió protegida:** el testimoni de sessió (JWT, 24 hores) només viu en galetes *httpOnly* i *SameSite*; el JavaScript de la pàgina no el pot llegir. Tancar la sessió o canviar la contrasenya l'anul·la. |
| RNF7 | **Protecció davant d'altres webs:** les peticions que canvien dades i que vénen d'un altre origen es rebutgen; la botiga no es pot incrustar en un marc d'una altra web. |
| RNF8 | **Límit d'intents:** l'inici de sessió, els codis, la recuperació i el restabliment de contrasenya tenen límits per adreça IP i per correu. |
| RNF9 | **Pagaments segurs:** les dades de la targeta les gestiona Stripe i mai passen per la botiga. Odoo comprova l'import amb Stripe abans de confirmar. |
| RNF10 | **Comunicacions xifrades:** en producció, totes les comunicacions utilitzen HTTPS. |
| RNF11 | **Privadesa:** la recuperació de contrasenya no revela si un correu té compte. Els enllaços de recuperació es guarden només com a empremta (SHA-256). |
| RNF12 | **Correus compatibles:** els correus es veuen correctament a Gmail i Outlook, en ordinador i en mòbil, i inclouen una versió en text pla. Les imatges van incrustades al mateix correu. |
| RNF13 | **Factura legal:** la factura en PDF inclou les dades exigides pel Reial decret 1619/2012: número, data, dades de l'emissor i del client, NIF, base imposable, tipus i quota d'IVA i total. |
| RNF14 | **Accessibilitat:** els formularis i els controls principals es poden utilitzar amb el teclat, tenen etiquetes i tenen un contrast suficient. |
| RNF15 | **Compatibilitat de l'API:** les rutes i els formats JSON de l'API són els mateixos que els de Spring, de manera que la web no ha de canviar la seva lògica. |
| RNF16 | **Mantenibilitat:** cap valor de configuració fix al codi. Tot es configura a Odoo o en variables d'entorn. Hi ha proves automàtiques del mòdul. |
| RNF17 | **Posada en marxa reproduïble:** tot el sistema arrenca amb `docker compose up -d` en qualsevol ordinador amb Docker. |

### 2.3 Restriccions

| Codi | Descripció de la restricció |
|---|---|
| RES1 | El projecte s'ha de desenvolupar dins del calendari del mòdul de Projecte i per una sola persona. |
| RES2 | **Cost zero:** només s'utilitzen eines i serveis gratuïts o de codi obert: Odoo Community, PostgreSQL, Docker, Stripe en mode de proves, Gmail i allotjament gratuït (Oracle Cloud *Always Free* o Tailscale Funnel). |
| RES3 | El backend ha de ser **Odoo 19 Community** amb un mòdul propi; no es poden modificar els mòduls oficials d'Odoo. |
| RES4 | Es manté la web existent (Next.js) i el seu disseny visual: no es fa una web nova. |
| RES5 | L'API ha de ser compatible amb la de Spring Boot, per no haver de reescriure la web. |
| RES6 | Els pagaments funcionen en **mode de proves de Stripe**: no es cobren diners reals durant el projecte. |
| RES7 | El codi i la documentació es publiquen a GitHub, a la branca `main`, a nom de l'autor. |
| RES8 | L'aplicació ha de funcionar en navegadors actuals (Chrome, Firefox, Edge, Safari) sense instal·lar res. |
| RES9 | L'aplicació Android és **opcional** i només es farà si queda temps després de completar els requisits obligatoris. |

---

## 3. Usuaris i rols

El sistema té quatre rols. Els dos primers utilitzen la web; els dos últims treballen a la interfície d'Odoo. A Odoo, els clients són usuaris del portal (`kora_role = user`), i el personal són usuaris interns amb el grup corresponent.

| Rol | Descripció i permisos |
|---|---|
| **Visitant** | Persona sense sessió. Pot consultar el catàleg, cercar i filtrar, veure les fitxes de producte i les ressenyes, afegir productes a la bossa, aplicar-hi codis promocionals, enviar missatges de contacte i llegir les pàgines informatives. Pot registrar-se o iniciar sessió. No pot pagar, desar preferits, escriure ressenyes ni veure comandes. |
| **Client registrat** | Té tot el que té el visitant i, a més, pot: pagar comandes, consultar les seves comandes i descarregar-ne les factures, gestionar els seus preferits, escriure i eliminar les seves ressenyes, editar el seu perfil i la seva foto, i canviar la contrasenya. Només veu i modifica les seves pròpies dades. |
| **Gestor de la botiga** | Usuari intern d'Odoo (grup *Usuari intern*). Treballa des del menú *Kora*. Gestiona productes, fotos, talles i estoc, comandes i el seu estat, factures i cobraments, promocions, ressenyes, clients, bosses, preferits i missatges de contacte. No pot canviar la configuració tècnica. |
| **Administrador del sistema** | Usuari d'Odoo amb el grup *Administració / Ajustos*. Té tot el que té el gestor i, a més, pot: configurar *Ajustos > Kora* (web, correu, dades fiscals, Stripe, Google, Facebook), gestionar els usuaris i els permisos, enviar correus de prova, importar les dades de Spring i consultar els registres de seguretat (codis, límits d'intents, sessions tancades). |

A més dels rols, el sistema es relaciona amb serveis externs que no són usuaris:

- **Stripe**, que cobra i avisa del pagament;
- **Google i Facebook**, que confirmen la identitat;
- el **servidor de correu**, que envia els correus.

---

## 4. Casos d'ús i escenaris

| Codi | Cas d'ús | Actor principal | Descripció | Resultat esperat |
|---|---|---|---|---|
| CU01 | Consultar el catàleg | Visitant | Entra a una categoria o a la cerca i recorre els productes. | Llista de productes publicats. |
| CU02 | Cercar i filtrar | Visitant | Escriu un text, tria categoria, marca o preu màxim i un ordre. | Llista filtrada o missatge «No s'han trobat productes». |
| CU03 | Consultar un producte | Visitant | Obre la fitxa d'un producte. | Fotos, preu, talles amb estoc i ressenyes. |
| CU04 | Registrar-se | Visitant | Omple el formulari de registre. | Compte creat i sessió iniciada. |
| CU05 | Iniciar sessió amb correu | Client registrat | Escriu el correu i la contrasenya i, després, el codi rebut per correu. | Sessió iniciada; amb «Recorda'm», dispositiu de confiança durant 30 dies. |
| CU06 | Iniciar sessió amb Google o Facebook | Client registrat | Tria el proveïdor i autoritza l'accés. | Sessió iniciada; si és la primera vegada, compte creat amb la foto. |
| CU07 | Recuperar la contrasenya | Client registrat | Demana un enllaç, l'obre des del correu i fixa una contrasenya nova. | Contrasenya canviada i totes les sessions tancades. |
| CU08 | Canviar la contrasenya | Client registrat | Des del perfil, escriu l'actual i la nova. | Contrasenya canviada, correu d'avís i les altres sessions tancades. |
| CU09 | Editar el perfil | Client registrat | Modifica les seves dades o la seva foto. | Dades desades a Odoo. |
| CU10 | Afegir a la bossa | Visitant | Tria talla i quantitat i afegeix el producte. | Article a la bossa i estoc reservat. |
| CU11 | Gestionar la bossa | Visitant | Canvia quantitats o treu articles. | Bossa i total actualitzats. |
| CU12 | Aplicar un codi promocional | Visitant | Escriu un codi a la bossa. | Descompte aplicat o motiu del rebuig. |
| CU13 | Pagar la comanda | Client registrat | Escriu l'adreça i la targeta i confirma el pagament. | Comanda, factura i cobrament creats a Odoo, i correu de confirmació amb la factura en PDF. |
| CU14 | Consultar les comandes | Client registrat | Obre «Les meves comandes» i el detall d'una comanda. | Llista, estat i articles de cada comanda. |
| CU15 | Descarregar la factura | Client registrat | Al detall de la comanda, prem «Descarregar factura». | PDF de la factura. |
| CU16 | Gestionar preferits | Client registrat | Afegeix o treu productes de preferits. | Llista de preferits actualitzada. |
| CU17 | Escriure una ressenya | Client registrat | Puntua el producte i hi escriu un comentari; pot eliminar-la després. | Ressenya publicada (o eliminada) a la fitxa. |
| CU18 | Contactar amb la botiga | Visitant | Omple el formulari de contacte. | Missatge registrat a Odoo com a pendent. |
| CU19 | Tancar la sessió | Client registrat | Prem «Tancar sessió». | Sessió anul·lada a Odoo i galeta esborrada. |
| CU20 | Gestionar productes i estoc | Gestor de la botiga | Crea o edita productes, fotos, talles i estoc. | Catàleg actualitzat a la web. |
| CU21 | Actualitzar l'estat d'una comanda | Gestor de la botiga | Canvia l'estat d'enviament d'una comanda. | Estat nou a la web i correu al client. |
| CU22 | Gestionar promocions | Gestor de la botiga | Crea, modifica o desactiva un codi promocional. | Codi disponible o retirat. |
| CU23 | Respondre un missatge | Gestor de la botiga | Llegeix un missatge de contacte i escriu la resposta. | Missatge respost i correu enviat al client. |
| CU24 | Consultar factures i cobraments | Gestor de la botiga | Obre les factures i els pagaments de Stripe. | Factures i cobraments de cada comanda. |
| CU25 | Configurar la botiga | Administrador del sistema | Omple *Ajustos > Kora*. | Configuració desada i aplicada sense reiniciar. |
| CU26 | Enviar correus de prova | Administrador del sistema | Escriu una adreça a l'assistent de correus de prova. | Rep els 9 correus de la botiga amb dades d'exemple. |
| CU27 | Importar dades de Spring | Administrador del sistema | Executa la importació des de la base de dades de Spring. | Usuaris, productes, comandes i promocions a Odoo. |
| CU28 *(opcional)* | Utilitzar l'app Android | Client registrat | Instal·la i obre l'aplicació. | Botiga completa al mòbil. |

---

## 5. Model de dades

### 5.1 Plantejament

KORA utilitza la **base de dades relacional PostgreSQL d'Odoo**. Hi ha dos tipus de taules:

- **Taules estàndard d'Odoo** (`res_users`, `res_partner`, `product_template`, `product_product`, `sale_order`, `account_move`, `payment_transaction`...), ampliades amb camps propis amb el prefix `kora_`. Així s'aprofiten les vendes, la facturació i els pagaments d'Odoo.
- **Taules noves** del mòdul `kora_api` (prefix `kora_`), per a les funcions pròpies de la botiga: bossa, imatges, ressenyes, preferits, promocions, contacte i seguretat.

Les taules estàndard d'Odoo tenen moltes més columnes internes (empresa, moneda, usuari que crea i modifica, dates de registre...). Aquí només es documenten les que utilitza la botiga.

Totes les taules tenen, a més, les columnes automàtiques d'Odoo `create_uid`, `create_date`, `write_uid` i `write_date`. Només es mostren quan la botiga les fa servir.

### 5.2 Definició de les taules

#### Usuaris i clients

**Taula: res_partner** (estàndard d'Odoo). Contacte de cada client: dades de facturació i d'enviament.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador del contacte. |
| name | VARCHAR(150) | — | Nom complet. |
| email | VARCHAR(150) | — | Correu electrònic. |
| street | VARCHAR(200) | — | Adreça. |
| zip | VARCHAR(10) | — | Codi postal. |
| city | VARCHAR(100) | — | Població. |
| vat | VARCHAR(20) | — | NIF, si el client el facilita per a la factura. |

**Taula: res_users** (estàndard d'Odoo, ampliada). Comptes d'accés dels clients i del personal.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador de l'usuari. |
| partner_id | INTEGER | FK → res_partner.id | Contacte associat (1:1). |
| login | VARCHAR(150) | — | Correu amb què inicia sessió (únic). |
| password | VARCHAR(255) | — | Hash de la contrasenya (PBKDF2-SHA512). |
| active | BOOLEAN | — | Indica si el compte està actiu. |
| kora_username | VARCHAR(20) | — | Nom d'usuari públic (únic). |
| kora_role | VARCHAR(10) | — | Rol a la botiga: `user` o `admin`. |
| kora_photo_url | VARCHAR(255) | — | Adreça pública de la foto de perfil, servida per Odoo. |
| kora_customer | BOOLEAN | — | Usuari creat des de la botiga. |
| kora_session_version | INTEGER | — | Versió de sessió; augmenta en canviar la contrasenya i anul·la les sessions anteriors. |
| kora_legacy_hash | VARCHAR(255) | — | Hash BCrypt de Spring, fins que es converteix al primer inici de sessió. |
| kora_legacy_id | INTEGER | — | Identificador que tenia a Spring (migració). |

**Taula: kora_password_reset_token**. Enllaços per restablir la contrasenya.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| user_id | INTEGER | FK → res_users.id | Usuari que l'ha demanat. |
| token_hash | VARCHAR(64) | — | Empremta SHA-256 de l'enllaç (l'enllaç no es guarda). |
| expires_at | TIMESTAMP | — | Caducitat (30 minuts). |
| used | BOOLEAN | — | Ja s'ha utilitzat o s'ha anul·lat. |

#### Catàleg

**Taula: product_template** (estàndard d'Odoo, ampliada). Producte tal com es mostra al catàleg.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador del producte. |
| name | VARCHAR(150) | — | Nom del producte. |
| description_sale | TEXT | — | Descripció a la fitxa. |
| list_price | NUMERIC(12,2) | — | Preu de venda amb IVA. |
| kora_brand | VARCHAR(60) | — | Marca. |
| kora_gender | VARCHAR(10) | — | Categoria: `MEN`, `WOMEN`, `KIDS` o `UNISEX`. |
| kora_featured | BOOLEAN | — | Destacat a la pàgina d'inici. |
| kora_published | BOOLEAN | — | Visible a la botiga. |
| active | BOOLEAN | — | Producte actiu a Odoo. |
| kora_legacy_id | INTEGER | — | Identificador a Spring (migració). |

**Taula: product_attribute_value** (estàndard d'Odoo). Valors de l'atribut *Talla*.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador del valor. |
| name | VARCHAR(10) | — | Talla (per exemple, `42`). |

**Taula: product_product** (estàndard d'Odoo, ampliada). Variant del producte: una per talla.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la variant. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producte al qual pertany. |
| kora_size_value_id | INTEGER | FK → product_attribute_value.id | Talla de la variant. |
| kora_stock | INTEGER | — | Unitats disponibles d'aquesta talla. |
| active | BOOLEAN | — | Variant activa. |

**Taula: kora_product_image**. Fotos dels productes, guardades a Odoo.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la foto. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producte. |
| name | VARCHAR(100) | — | Nom descriptiu. |
| sequence | INTEGER | — | Ordre de presentació (la primera és la principal). |
| image | BYTEA | — | Imatge (màxim 1920 × 1920 px), desada com a adjunt d'Odoo. |
| external_url | VARCHAR(255) | — | Adreça d'origen, només mentre una foto antiga no s'ha importat. |

**Taula: kora_review**. Ressenyes dels clients.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador de la ressenya. |
| user_id | INTEGER | FK → res_users.id | Autor. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producte ressenyat. |
| rating | INTEGER | — | Valoració de 1 a 5. |
| comment | TEXT | — | Comentari. |
| create_date | TIMESTAMP | — | Data de publicació. |

**Taula: kora_wishlist**. Productes desats a preferits.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| user_id | INTEGER | FK → res_users.id | Client. |
| product_tmpl_id | INTEGER | FK → product_template.id | Producte desat. |
| create_date | TIMESTAMP | — | Data en què es va desar. |

#### Compra

**Taula: kora_promotion**. Codis promocionals.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| code | VARCHAR(30) | — | Codi que escriu el client (únic). |
| description | VARCHAR(150) | — | Descripció interna. |
| discount_type | VARCHAR(12) | — | `PERCENTAGE` (percentatge) o `FIXED` (import fix). |
| discount_value | NUMERIC(12,2) | — | Valor del descompte. |
| min_order_amount | NUMERIC(12,2) | — | Import mínim de la comanda. |
| max_uses | INTEGER | — | Usos màxims (0 = il·limitat). |
| current_uses | INTEGER | — | Usos fets. |
| start_date | TIMESTAMP | — | Inici de la validesa. |
| end_date | TIMESTAMP | — | Final de la validesa. |
| is_active | BOOLEAN | — | Activat pel gestor. |
| applicable_category | VARCHAR(20) | — | Categoria a què s'aplica (buit = tota la botiga). |

**Taula: kora_bag**. Bossa de la compra.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador intern. |
| uuid | VARCHAR(36) | — | Identificador públic de la bossa (únic). |
| user_id | INTEGER | FK → res_users.id | Client (buit si és d'un visitant). |
| promotion_id | INTEGER | FK → kora_promotion.id | Codi promocional aplicat. |
| order_id | INTEGER | FK → sale_order.id | Comanda generada en pagar-la. |
| state | VARCHAR(10) | — | `ACTIVE`, `PAID` o `EXPIRED`. |
| expires_at | TIMESTAMP | — | Fins quan es reserva l'estoc. |
| stripe_payment_intent | VARCHAR(64) | — | Identificador del cobrament a Stripe. |

**Taula: kora_bag_line**. Articles de la bossa.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| bag_id | INTEGER | FK → kora_bag.id | Bossa. |
| product_id | INTEGER | FK → product_product.id | Producte i talla. |
| quantity | INTEGER | — | Unitats. |

**Taula: sale_order** (estàndard d'Odoo, ampliada). Comanda de venda.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| name | VARCHAR(20) | — | Número de comanda, format `KOR-000123`. |
| partner_id | INTEGER | FK → res_partner.id | Client al qual es factura. |
| kora_user_id | INTEGER | FK → res_users.id | Compte del client a la botiga. |
| kora_bag_id | INTEGER | FK → kora_bag.id | Bossa d'origen. |
| kora_promotion_id | INTEGER | FK → kora_promotion.id | Codi promocional utilitzat. |
| date_order | TIMESTAMP | — | Data de la comanda. |
| state | VARCHAR(10) | — | Estat a Odoo: esborrany, confirmada o cancel·lada. |
| amount_untaxed | NUMERIC(12,2) | — | Base imposable. |
| amount_tax | NUMERIC(12,2) | — | IVA. |
| amount_total | NUMERIC(12,2) | — | Total. |
| kora_discount | NUMERIC(12,2) | — | Descompte aplicat. |
| kora_status | VARCHAR(12) | — | Estat de l'enviament: `PENDING`, `SHIPPED`, `IN_TRANSIT` o `DELIVERED`. |
| kora_delivery_days | INTEGER | — | Dies estimats de lliurament. |
| kora_shipping_address | VARCHAR(255) | — | Adreça d'enviament. |
| kora_payment_intent | VARCHAR(64) | — | Cobrament de Stripe. |
| kora_payment_state | VARCHAR(10) | — | `none`, `pending` o `paid`. |
| kora_amount_paid | NUMERIC(12,2) | — | Import cobrat per Stripe. |
| kora_confirmation_sent | BOOLEAN | — | El correu de confirmació ja s'ha enviat. |

**Taula: sale_order_line** (estàndard d'Odoo). Línies de la comanda.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| order_id | INTEGER | FK → sale_order.id | Comanda. |
| product_id | INTEGER | FK → product_product.id | Producte i talla venuts. |
| product_uom_qty | NUMERIC(12,2) | — | Quantitat. |
| price_unit | NUMERIC(12,2) | — | Preu unitari. |
| price_subtotal | NUMERIC(12,2) | — | Subtotal sense IVA. |

**Taula: payment_transaction** (estàndard d'Odoo). Pagament amb Stripe.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| partner_id | INTEGER | FK → res_partner.id | Client que paga. |
| reference | VARCHAR(30) | — | Referència interna del pagament. |
| provider_reference | VARCHAR(64) | — | Identificador del cobrament a Stripe. |
| amount | NUMERIC(12,2) | — | Import. |
| state | VARCHAR(10) | — | Estat: pendent, fet, cancel·lat o error. |

**Taula: sale_order_transaction_rel** (estàndard d'Odoo). Relació N:M entre comandes i pagaments.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| sale_order_id | INTEGER | PK, FK → sale_order.id | Comanda. |
| transaction_id | INTEGER | PK, FK → payment_transaction.id | Pagament. |

**Taula: account_move** (estàndard d'Odoo). Factura del client.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| partner_id | INTEGER | FK → res_partner.id | Client facturat. |
| name | VARCHAR(20) | — | Número de factura. |
| move_type | VARCHAR(20) | — | Tipus de document (`out_invoice`, factura de client). |
| invoice_date | DATE | — | Data de la factura. |
| invoice_origin | VARCHAR(20) | — | Número de la comanda d'origen. |
| amount_untaxed | NUMERIC(12,2) | — | Base imposable. |
| amount_tax | NUMERIC(12,2) | — | Quota d'IVA. |
| amount_total | NUMERIC(12,2) | — | Total. |
| state | VARCHAR(10) | — | Esborrany, comptabilitzada o cancel·lada. |

**Taula: account_move_line** (estàndard d'Odoo). Línies de la factura.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| move_id | INTEGER | FK → account_move.id | Factura. |
| product_id | INTEGER | FK → product_product.id | Producte facturat. |
| quantity | NUMERIC(12,2) | — | Quantitat. |
| price_unit | NUMERIC(12,2) | — | Preu unitari. |
| price_subtotal | NUMERIC(12,2) | — | Subtotal sense IVA. |

**Taula: sale_order_line_invoice_rel** (estàndard d'Odoo). Relació N:M entre les línies de comanda i les de factura.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| order_line_id | INTEGER | PK, FK → sale_order_line.id | Línia de comanda. |
| invoice_line_id | INTEGER | PK, FK → account_move_line.id | Línia de factura. |

#### Atenció al client i seguretat (taules independents)

**Taula: kora_contact_report**. Missatges del formulari de contacte.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| name | VARCHAR(100) | — | Nom de qui escriu. |
| email | VARCHAR(150) | — | Correu de resposta. |
| subject | VARCHAR(150) | — | Assumpte. |
| message | TEXT | — | Missatge. |
| status | VARCHAR(10) | — | `PENDING`, `READ` o `REPLIED`. |
| admin_reply | TEXT | — | Resposta del gestor. |
| replied_at | TIMESTAMP | — | Data de la resposta. |

**Taula: kora_two_factor_code**. Codis de verificació en dos passos.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| email | VARCHAR(150) | — | Correu del compte. |
| code | VARCHAR(6) | — | Codi de 6 xifres. |
| expires_at | TIMESTAMP | — | Caducitat (10 minuts). |
| used | BOOLEAN | — | Ja s'ha utilitzat o s'ha anul·lat. |
| attempts | INTEGER | — | Intents fallits (a 5 s'anul·la). |

**Taula: kora_revoked_token**. Sessions tancades.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| jti | VARCHAR(32) | — | Identificador de la sessió anul·lada (únic). |
| expires_at | TIMESTAMP | — | Quan hauria caducat; després s'esborra. |

**Taula: kora_rate_limit**. Registre per limitar els intents.

| Camp | Tipus | Clau | Descripció |
|---|---|---|---|
| id | INTEGER | PK | Identificador. |
| action | VARCHAR(30) | — | Acció limitada (`login`, `2fa_verify`, `forgot_password`...). |
| key | VARCHAR(160) | — | IP o correu que fa l'intent. |
| create_date | TIMESTAMP | — | Moment de l'intent (s'esborra al cap de 24 hores). |

### 5.3 Relacions

| Relació | Cardinalitat | Explicació |
|---|---|---|
| res_partner — res_users | 1 : 0..1 | Cada usuari té un contacte; un contacte pot no tenir compte. |
| res_users — kora_password_reset_token | 1 : N | Un usuari pot demanar diversos enllaços (només el darrer és vàlid). |
| res_users — kora_wishlist / kora_review | 1 : N | Un client desa molts preferits i escriu moltes ressenyes. |
| res_users — kora_bag | 0..1 : N | Una bossa pot ser d'un visitant (sense usuari) o d'un client. |
| res_users — sale_order | 1 : N | Un client fa moltes comandes. |
| res_partner — sale_order / account_move / payment_transaction | 1 : N | El contacte és el client de la comanda, de la factura i del pagament. |
| product_template — product_product | 1 : 1..N | Un producte té una variant per talla. |
| product_attribute_value — product_product | 1 : N | Una talla és present en moltes variants. |
| product_template — kora_product_image / kora_review / kora_wishlist | 1 : N | Un producte té moltes fotos, ressenyes i aparicions a preferits. |
| kora_bag — kora_bag_line | 1 : 1..N | Una bossa amb contingut té almenys un article. |
| product_product — kora_bag_line / sale_order_line / account_move_line | 1 : N | Una talla concreta apareix en moltes bosses, comandes i factures. |
| kora_promotion — kora_bag / sale_order | 0..1 : N | Un codi s'aplica a moltes bosses i comandes; una bossa té com a màxim un codi. |
| kora_bag — sale_order | 0..1 : 0..1 | Una bossa pagada genera una comanda. |
| sale_order — sale_order_line | 1 : 1..N | Una comanda té almenys una línia. |
| sale_order — payment_transaction | N : M | Per mitjà de `sale_order_transaction_rel`. |
| account_move — account_move_line | 1 : 1..N | Una factura té almenys una línia. |
| sale_order_line — account_move_line | N : M | Per mitjà de `sale_order_line_invoice_rel`. Així se sap quina factura correspon a cada comanda. |

### 5.4 Diagrama entitat-relació

El diagrama representa les mateixes taules, els mateixos camps i les mateixes relacions documentades als apartats 5.2 i 5.3. S'utilitza la notació de «peus de gall»:

- `||` vol dir «un i només un»;
- `o|` vol dir «zero o un»;
- `o{` vol dir «zero o molts»;
- `|{` vol dir «un o molts».

![Diagrama entitat-relació de KORA](img/diagrama-er.png)

Les quatre taules d'atenció al client i de seguretat no tenen claus foranes: es relacionen amb els usuaris pel correu o per la sessió, no per una clau.

![Taules independents](img/diagrama-er-independents.png)

---

## 6. Disseny de la interfície

### 6.1 Pantalles

La web té 16 pantalles funcionalment diferents. Totes comparteixen la mateixa capçalera i el mateix peu de pàgina:

- **Capçalera:** logotip; menú Home · Dona · Nens · SNKRS; icones de cerca, preferits, bossa i perfil (o «Accedir | Registre» si no hi ha sessió).
- **Peu de pàgina:** enllaços informatius i legals.

La gestió de la botiga no té pantalles pròpies a la web: es fa amb les vistes d'Odoo (apartat 6.4).

| Núm. | Pantalla | Adreça | Rols |
|---|---|---|---|
| 01 | Inici | `/` | Tots |
| 02 | Categoria | `/shop/men`, `/shop/women`, `/shop/kids`, `/shop/sneakers` | Tots |
| 03 | Cerca i filtres | `/search` | Tots |
| 04 | Fitxa de producte | `/search/{id}` | Tots |
| 05 | Accés i verificació en dos passos | `/auth`, `/auth/login` | Visitant |
| 06 | Registre | `/auth/register` | Visitant |
| 07 | Recuperar, restablir i canviar la contrasenya | `/forgot-password`, `/reset-password`, `/change-password` | Visitant / Client |
| 08 | Bossa | `/bag` | Tots |
| 09 | Pagament | `/checkout` | Client |
| 10 | Confirmació del pagament | `/checkout/success` | Client |
| 11 | Perfil | `/profile` | Client |
| 12 | Les meves comandes | `/pedidos` | Client |
| 13 | Detall de la comanda i factura | `/pedidos/{id}` | Client |
| 14 | Preferits | `/wishlist` | Client |
| 15 | Contacte | `/footer/contactUs` | Tots |
| 16 | Pàgines informatives | `/footer/...` | Tots |

### 6.2 Wireframes

Els wireframes són de baixa fidelitat: mostren l'estructura i els elements de cada pantalla, no l'aspecte visual definitiu. Les notes amb vora vermella discontínua indiquen els estats especials: errors, llistes buides i confirmacions.

![Wireframe 01: Inici](img/wf-01-inici.png)

![Wireframe 02: Categoria](img/wf-02-categoria.png)

![Wireframe 03: Cerca i filtres](img/wf-03-cerca.png)

![Wireframe 04: Fitxa de producte](img/wf-04-producte.png)

![Wireframe 05: Accés i verificació en dos passos](img/wf-05-acces.png)

![Wireframe 06: Registre](img/wf-06-registre.png)

![Wireframe 07: Contrasenya](img/wf-07-contrasenya.png)

![Wireframe 08: Bossa](img/wf-08-bossa.png)

![Wireframe 09: Pagament](img/wf-09-pagament.png)

![Wireframe 10: Confirmació](img/wf-10-confirmacio.png)

![Wireframe 11: Perfil](img/wf-11-perfil.png)

![Wireframe 12: Les meves comandes](img/wf-12-comandes.png)

![Wireframe 13: Detall de la comanda i factura](img/wf-13-comanda.png)

![Wireframe 14: Preferits](img/wf-14-preferits.png)

![Wireframe 15: Contacte](img/wf-15-contacte.png)

![Wireframe 16: Pàgines informatives](img/wf-16-informativa.png)

### 6.3 Navegació

Des de l'inici, el client arriba al producte per les categories o per la cerca, i segueix el camí **producte → bossa → pagament → confirmació**. Si intenta pagar, desar preferits o escriure una ressenya sense sessió, la web el porta a l'accés. Un cop ha iniciat sessió, té accés al perfil, a les comandes, als preferits i al canvi de contrasenya.

![Mapa de navegació](img/navegacio.png)

### 6.4 Pantalles de gestió (Odoo)

El personal treballa a la interfície d'Odoo, al menú **Kora**:

- **Comandes**;
- **Catàleg:** productes, estoc per talla, promocions, ressenyes;
- **Clients:** clients, bosses, preferits;
- **Missatges de contacte**;
- **Cobraments:** pagaments de Stripe, factures, pagaments sense completar;
- **Configuració:** ajustos, Stripe.

Són vistes estàndard d'Odoo (llista, formulari i cerca) adaptades a la botiga, de manera que no cal dissenyar-les des de zero. Aquests són alguns exemples:

![Comandes a Odoo](../img/odoo-pedidos.png)

![Fotos i talles d'un producte a Odoo](../img/odoo-producto-fotos.png)

![Configuració de la botiga a Ajustos > Kora](../img/odoo-ajustes-kora.png)

### 6.5 Correus i factura

Els correus i la factura en PDF també formen part de la interfície que veu el client. Comparteixen un disseny: targeta blanca sobre fons lila clar, logotip centrat i botó lila. Els correus són:

- codi de verificació;
- restablir la contrasenya;
- contrasenya actualitzada;
- comanda confirmada, amb la factura adjunta;
- canvi d'estat de la comanda;
- resposta a un missatge de contacte.

![Correu de comanda confirmada](../img/correo-pedido.png)

![Factura en PDF](../img/factura.png)

---

## 7. Tecnologies i organització del desenvolupament

### 7.1 Tecnologies i eines

| Element | Tecnologia o eina | Justificació |
|---|---|---|
| Interfície web | **Next.js 16**, React 19, TypeScript, Tailwind CSS 4 | És la web existent del projecte. Next.js permet tenir una part de servidor que guarda la sessió en galetes protegides i fa de pont amb Odoo. |
| Backend | **Odoo 19 Community** (Python 3) | Aporta vendes, facturació, comptabilitat, clients i pagaments ja fets, i una interfície de gestió completa. És de codi obert i gratuït. |
| Mòdul propi | **`kora_api`** (Python, XML, QWeb) | Conté l'API REST compatible amb Spring, els camps i les taules de la botiga, els correus, la factura i les pantalles del menú *Kora*. |
| Base de dades | **PostgreSQL 17** | És la base de dades que utilitza Odoo. És relacional, robusta i gratuïta. |
| Pagaments | **Stripe** (mòdul oficial d'Odoo) | Cobrament amb targeta sense que les dades passin per la botiga. Té un mode de proves gratuït. |
| Inici de sessió social | **Google** i **Facebook** (OAuth 2.0, NextAuth) | Facilita el registre. Odoo verifica el testimoni directament amb el proveïdor. |
| Correu | **SMTP** (Gmail); **Mailpit** en desenvolupament | Enviament dels correus. Mailpit els recull en local sense enviar-los. |
| Autenticació de l'API | **JWT** signat (HS256) | És el mateix format que utilitzava Spring, i per això la web no canvia. |
| Contenidors | **Docker** i Docker Compose | Arrenca la base de dades, Odoo, el correu de proves i la web amb una sola ordre, igual a tots els ordinadors. |
| Publicació | **Oracle Cloud *Always Free*** o **Tailscale Funnel** | Allotjament gratuït amb HTTPS. |
| Proves | Proves d'Odoo (`unittest`), **Playwright** | 69 proves automàtiques del mòdul i proves de punta a punta i de seguretat amb navegador. |
| Desenvolupament | Visual Studio Code, Git Bash, Docker Desktop | Edició del codi i execució local. |
| Control de versions | **Git i GitHub** (branca `main`) | Historial de canvis. Hi ha dos repositoris: `Odoo-Kora` i `Frontend_Kora`. |
| Documentació | Markdown, Pandoc (Word) | Guies tècniques i documents funcionals. |
| App Android *(opcional)* | **Capacitor** o **Trusted Web Activity** (Android Studio) | Embolcalla la web existent sense duplicar-ne el codi. |

### 7.2 Arquitectura general

L'arquitectura té tres capes i diversos serveis externs.

1. **Navegador (o app Android).** Mostra la web. No veu mai el testimoni de sessió.
2. **Servidor de la web (Next.js).** Serveix les pàgines i fa de pont únic cap a Odoo (`/api/odoo/...`):
   - afegeix la sessió del client des d'una galeta *httpOnly*;
   - deixa passar només les rutes de la botiga;
   - rebutja les peticions d'altres webs.
3. **Odoo amb el mòdul `kora_api`.** Rep les peticions de l'API REST i aplica les regles de negoci: estoc, preus, promocions i pagaments. Guarda les dades a **PostgreSQL**. El personal hi entra directament per la interfície d'Odoo.
4. **Serveis externs:**
   - **Stripe** cobra i avisa Odoo del pagament amb un *webhook*;
   - **Google i Facebook** confirmen la identitat;
   - el **servidor SMTP** envia els correus.

![Arquitectura general](img/arquitectura.png)

Exemple de recorregut d'una compra:

1. La web demana a Odoo que prepari el cobrament.
2. El client escriu la targeta al formulari de Stripe i Stripe cobra.
3. Stripe avisa Odoo.
4. Odoo comprova l'import, confirma la comanda, crea la factura, registra el cobrament i envia el correu amb el PDF.

### 7.3 Organització del treball

El projecte el desenvolupa **una sola persona (JordiMon11)**, que fa d'analista, de desenvolupador del backend i de la web, i de responsable de les proves i de la documentació.

El treball s'organitza per blocs funcionals, en aquest ordre:

1. **Anàlisi del projecte de partida:** inventari de les rutes de l'API de Spring, dels errors i de les parts a mig fer.
2. **Infraestructura:** Docker amb PostgreSQL, Odoo i Mailpit; esquelet del mòdul `kora_api`.
3. **API d'autenticació i comptes:** JWT, registre, inici de sessió, 2FA, recuperació de contrasenya, Google i Facebook.
4. **Catàleg:** productes, talles, estoc, fotos a Odoo, cerca i filtres, ressenyes i preferits.
5. **Compra:** bossa, promocions, pagament amb el mòdul oficial de Stripe, comanda, factura i cobrament.
6. **Correus i factura:** plantilles amb disseny comú i factura conforme a la normativa.
7. **Gestió a Odoo:** menú *Kora*, *Ajustos > Kora*, i retirada del panell `/admin` de la web.
8. **Migració de dades** de Spring a Odoo.
9. **Reorganització i seguretat de la web:** connexió única, cap valor fix, sessió en galetes protegides.
10. **Proves i documentació.**
11. *(Opcional)* **Aplicació Android.**

Cada bloc es tanca amb les seves proves automàtiques i es puja a GitHub. La planificació temporal detallada i el seguiment de les tasques es tracten a la fase de planificació.

---

## 8. Anàlisi de riscos

| Risc | Probabilitat | Impacte | Resposta |
|---|---|---|---|
| Corba d'aprenentatge d'Odoo (ORM, vistes, mòduls de pagament) | Alta | Alt | Començar per un mòdul petit; seguir la documentació oficial; aprofitar els mòduls estàndard en comptes de reprogramar-los. |
| La web deixa de funcionar perquè l'API d'Odoo no respon igual que la de Spring | Mitjana | Alt | Mantenir les mateixes rutes i formats; escriure proves de paritat que comparin les respostes. |
| Errors en els pagaments (cobrament sense comanda o comanda sense cobrament) | Mitjana | Alt | Utilitzar el mòdul oficial de Stripe; confirmar només quan Stripe avisa; comprovar l'import; provar-ho amb el mode de proves i amb `stripe listen` en local. |
| Pèrdua o corrupció de dades en migrar de Spring | Mitjana | Alt | Importar sobre una còpia; conservar els identificadors antics (`kora_legacy_id`); comprovar els recomptes; repetir la importació sense duplicar. |
| Vulnerabilitats de seguretat (robatori de sessió, força bruta, falsificació) | Mitjana | Alt | 2FA al servidor, galetes *httpOnly*, protecció CSRF, límits d'intents, proves d'atac automatitzades. |
| Els correus no arriben o arriben a correu brossa | Mitjana | Mitjà | Configurar correctament el remitent de Gmail amb una contrasenya d'aplicació; incloure una versió en text pla; provar-ho amb Mailpit i amb l'assistent de correus de prova. |
| Dependència de serveis externs (Stripe, Google, Facebook, Gmail) | Baixa | Mitjà | Configuració a *Ajustos > Kora*; missatges d'error clars; la botiga funciona encara que el login social no estigui configurat. |
| Problemes en el desplegament gratuït (registre a Oracle, ports, HTTPS) | Mitjana | Mitjà | Pla alternatiu amb Tailscale Funnel; tot amb Docker perquè funcioni igual a tot arreu; guia pas a pas. |
| Retards en el desenvolupament | Mitjana | Alt | Prioritzar els requisits obligatoris; deixar l'app Android com a opcional; tancar cada bloc amb proves abans de començar-ne un altre. |
| Diferències entre entorns (Windows, Docker Desktop, rutes) | Mitjana | Baix | Documentar els passos per a Windows i Git Bash; arrencar sempre des de la carpeta correcta. |
| Canvis en els requisits durant el projecte | Mitjana | Mitjà | Analitzar-ne l'impacte abans d'incorporar-los; registrar-los al CHANGELOG. |

---

## 9. Validació i criteris d'èxit

### 9.1 Requisits funcionals

| Codi | Requisit | Criteri d'acceptació | Prova |
|---|---|---|---|
| RF1 | Consultar el catàleg | Es mostren tots els productes publicats, i només aquests. | Publicar i despublicar un producte a Odoo i comprovar que apareix i desapareix de la web. |
| RF2 | Filtrar i ordenar | Els resultats compleixen tots els filtres triats i surten en l'ordre demanat. | Filtrar per categoria, marca i preu màxim, ordenar per preu i revisar-ne els resultats. |
| RF3 | Cercar per text | Es mostren els productes que contenen el text; si no n'hi ha cap, apareix el missatge de cap resultat. | Cercar un nom existent i un d'inexistent. |
| RF4 | Fitxa de producte | Es mostren les fotos, el preu amb IVA, les talles amb el seu estoc i les ressenyes. Les talles sense estoc no es poden triar. | Obrir un producte amb una talla sense estoc. |
| RF5 | Destacats i novetats | Els productes marcats com a destacats surten a l'inici. | Marcar un producte com a destacat a Odoo i comprovar l'inici. |
| RF6 | Registre | Es crea el compte i s'inicia la sessió. Es rebutgen els noms d'usuari ocupats i les contrasenyes febles. | Registrar-se amb dades vàlides, amb un nom d'usuari repetit i amb una contrasenya feble. |
| RF7 | Comprovar el correu | Un correu existent porta a l'inici de sessió; un de nou, al registre. | Provar-ho amb tots dos tipus de correu. |
| RF8 | Inici de sessió amb 2FA | Sense el codi correcte no hi ha sessió, ni des de la web ni cridant directament l'API. | Iniciar sessió amb un codi correcte, amb un d'incorrecte i amb un de caducat; cridar `/auth/login` directament i comprovar que no torna cap sessió. |
| RF9 | «Recorda'm» | El mateix dispositiu entra sense codi durant 30 dies; una galeta falsificada o d'un altre compte no serveix. | Repetir l'inici de sessió amb la galeta vàlida i amb una de falsificada. |
| RF10 | Google i Facebook | La sessió s'inicia amb un compte real; un testimoni fals es rebutja. | Iniciar sessió amb Google i amb Facebook; enviar a l'API un testimoni inventat. |
| RF11 | Restablir la contrasenya | L'enllaç funciona una sola vegada, durant 30 minuts; demanar-ne un de nou anul·la l'anterior. | Fer servir l'enllaç dues vegades; fer-lo servir després de demanar-ne un altre. |
| RF12 | Canviar la contrasenya | La contrasenya nova funciona, arriba el correu d'avís i les altres sessions es tanquen. | Canviar-la i comprovar una segona sessió oberta. |
| RF13 | Editar el perfil | Les dades i la foto es desen a Odoo i es mantenen en tornar a entrar. | Editar-les, tancar la sessió i tornar a entrar. |
| RF14 | Tancar la sessió | La sessió deixa de valer immediatament, encara que algú hagués copiat el testimoni. | Copiar el testimoni, tancar la sessió i fer-lo servir. |
| RF15 | Afegir a la bossa | L'article s'afegeix i l'estoc disponible baixa; no es pot afegir més del que hi ha en estoc. | Afegir-ne més unitats que l'estoc. |
| RF16 | Modificar la bossa | Les quantitats i el total s'actualitzen. | Canviar quantitats i treure un article. |
| RF17 | Reserva i caducitat | Quan la bossa caduca, l'estoc es recupera. | Deixar caducar una bossa i comprovar l'estoc. |
| RF18 | Codi promocional | El descompte s'aplica si el codi és vàlid; es rebutja si és caducat, inactiu, esgotat o per sota de l'import mínim. | Provar cada cas. |
| RF19 | Pagar amb Stripe | Es pot pagar amb la targeta de proves i es mostra la confirmació. | Pagar amb la targeta de proves de Stripe i amb una de rebutjada. |
| RF20 | Comanda, factura i correu | Després del pagament hi ha a Odoo una comanda confirmada, una factura i un cobrament, i el client rep el correu amb el PDF. | Fer una compra i revisar Odoo i la safata d'entrada. |
| RF21 | Comprovar l'import | Si l'import cobrat no coincideix, la comanda no es confirma. | Simular un avís de Stripe amb un import diferent. |
| RF22 | Llista de comandes | El client veu només les seves comandes, amb l'estat correcte. | Comparar la llista amb les comandes del client a Odoo. |
| RF23 | Detall i factura | El detall coincideix amb la comanda i el PDF es descarrega. | Obrir una comanda i descarregar-ne la factura. |
| RF24 | Correu de canvi d'estat | Cada canvi d'estat envia un correu amb el progrés. | Canviar l'estat a Odoo i revisar el correu. |
| RF25 | Preferits | Es poden afegir i treure, i es conserven entre sessions. | Afegir, tancar la sessió, tornar a entrar i treure. |
| RF26 | Ressenyes | Només un usuari registrat pot publicar; la valoració ha de ser de 1 a 5; cadascú només pot eliminar les seves. | Intentar-ho sense sessió, amb una valoració fora de rang i eliminant la ressenya d'un altre usuari. |
| RF27 | Contacte | El missatge arriba a Odoo com a pendent. | Enviar el formulari i revisar *Kora > Missatges de contacte*. |
| RF28 | Gestionar productes | Els canvis fets a Odoo es veuen a la web. | Crear un producte amb fotos i talles i consultar-lo a la web. |
| RF29 | Gestionar comandes | Es pot canviar l'estat i consultar la factura i el cobrament de cada comanda. | Revisar una comanda pagada a Odoo. |
| RF30 | Gestionar promocions | Un codi creat funciona a la web; desactivat, ja no funciona. | Crear un codi, aplicar-lo, desactivar-lo i tornar-lo a aplicar. |
| RF31 | Respondre missatges | El client rep la resposta i el missatge queda com a respost. | Respondre un missatge des d'Odoo. |
| RF32 | Moderar i consultar | El gestor veu i pot eliminar ressenyes, i veu clients, bosses i preferits. | Eliminar una ressenya i comprovar la web. |
| RF33 | Configuració | Els canvis a *Ajustos > Kora* s'apliquen sense tocar fitxers. | Canviar el correu remitent i enviar un correu. |
| RF34 | Correus de prova | Arriben els 9 correus a l'adreça indicada i no es desen dades de prova. | Fer servir l'assistent i comprovar la safata i Odoo. |
| RF35 | Migració | Els recomptes de dades coincideixen i els clients entren amb la seva contrasenya de sempre. | Importar una còpia de la base de dades de Spring i iniciar sessió amb un compte antic. |
| RF36 *(opcional)* | App Android | L'aplicació s'instal·la i permet comprar com a la web. | Instal·lar l'APK en un mòbil i fer una compra de prova. |

### 9.2 Requisits no funcionals

| Requisit | Criteri d'acceptació | Prova |
|---|---|---|
| RNF1 Adaptable | Les pantalles principals es poden utilitzar sense desplaçament horitzontal de 360 px a 1920 px. | Revisar-les amb les eines de desenvolupador del navegador a diverses amplades. |
| RNF2 Rendiment | Catàleg i producte en menys de 3 s. | Mesurar-ho amb Lighthouse i amb la pestanya *Network*, simulant una connexió de 20 Mb/s. |
| RNF3 Hash de contrasenyes | No hi ha cap contrasenya en text pla a la base de dades; un compte de Spring entra i passa al format d'Odoo. | Consultar `res_users.password` i iniciar sessió amb un compte migrat. |
| RNF4 Contrasenyes fortes | Es rebutgen les contrasenyes que no compleixen la política. | Registrar-se amb contrasenyes febles. |
| RNF5 2FA al servidor | Cap ruta de l'API dona una sessió amb només la contrasenya. | Prova automàtica i crida directa a l'API. |
| RNF6 Sessió protegida | `document.cookie`, `localStorage` i les respostes que veu la pàgina no contenen el testimoni; les galetes són *httpOnly* i *SameSite*. | Prova d'atac amb Playwright. |
| RNF7 Altres webs | Les peticions des d'un altre origen reben un 403; capçaleres `X-Frame-Options: DENY` i `frame-ancestors 'none'`. | Enviar peticions amb un `Origin` aliè i revisar les capçaleres. |
| RNF8 Límit d'intents | Superat el límit, la resposta és 429; 5 codis fallits anul·len el codi. | Prova automàtica amb intents repetits. |
| RNF9 Pagaments segurs | La botiga no rep mai el número de la targeta; la comanda només es confirma amb l'import correcte. | Revisar les peticions de la pàgina de pagament; prova automàtica de l'import. |
| RNF10 HTTPS | En producció, totes les adreces van per HTTPS i les galetes porten `Secure`. | Revisar el certificat i les galetes a la web publicada. |
| RNF11 Privadesa | La resposta de recuperació és igual existeixi o no el correu; a la base de dades només hi ha l'empremta. | Prova automàtica i consulta de `kora_password_reset_token`. |
| RNF12 Correus | Es veuen bé a Gmail i Outlook, en ordinador i mòbil, i tenen una versió en text. | Enviar-los amb l'assistent i obrir-los a cada client de correu. |
| RNF13 Factura legal | El PDF conté totes les dades obligatòries. | Revisar una factura amb la llista del Reial decret 1619/2012. |
| RNF14 Accessibilitat | Els formularis de compra i d'accés es poden completar només amb el teclat. | Recórrer-los amb Tab i Intro; revisar-ho amb Lighthouse (Accessibilitat). |
| RNF15 Compatibilitat de l'API | Les respostes tenen els mateixos camps i formats que les de Spring. | Proves automàtiques de paritat. |
| RNF16 Mantenibilitat | No hi ha valors de configuració al codi; totes les proves passen. | Revisar el codi i executar les proves del mòdul. |
| RNF17 Posada en marxa | En un ordinador nou, el sistema funciona seguint la guia. | Clonar els repositoris, executar `docker compose up -d` i obrir la botiga. |

La validació es fa amb tres tipus de prova:

- **proves automàtiques del mòdul** (`odoo-bin --test-tags /kora_api`);
- **proves de punta a punta i de seguretat amb navegador** (Playwright);
- **proves manuals** amb el mode de proves de Stripe i amb Mailpit.

Els resultats obtinguts es documentaran durant el desenvolupament, a la memòria del projecte.

---

## 10. Síntesi i tancament

El projecte consisteix a **convertir Odoo 19 en el backend de la botiga en línia KORA** mitjançant un mòdul propi, `kora_api`, i a **reorganitzar i corregir la web existent**. La solució substitueix un servidor Spring Boot amb errors i parts a mig fer per un ERP complet. Cada compra es converteix en una comanda real, amb el cobrament de Stripe, una factura legal en PDF i el registre a la comptabilitat. Tota la gestió (catàleg, estoc per talla, comandes, promocions, clients, missatges i configuració) es fa des de la interfície d'Odoo, sense programar i sense el panell `/admin` de la web.

Per als clients, la botiga ofereix el recorregut complet: consultar i cercar el catàleg, triar talla, aplicar codis promocionals, pagar amb targeta, seguir l'estat de la comanda i descarregar-ne la factura. La seguretat del compte està reforçada:

- verificació en dos passos exigida pel servidor;
- sessions que la pàgina no pot llegir i que s'anul·len en tancar la sessió o en canviar la contrasenya;
- enllaços de recuperació segurs;
- límits d'intents.

Tècnicament, la solució es basa en Next.js per a la web, Odoo 19 i PostgreSQL per al backend, Stripe per als pagaments i Docker per a la posada en marxa. Tot és gratuït o de codi obert, i està publicat a GitHub.

L'abast se centra en la botiga i la seva gestió. No inclou la logística real dels enviaments, altres mètodes de pagament, ni diverses monedes o idiomes. Com a ampliació opcional, si el calendari ho permet, s'oferirà una aplicació Android que embolcalli la web, per tenir la botiga al mòbil sense duplicar el codi.
