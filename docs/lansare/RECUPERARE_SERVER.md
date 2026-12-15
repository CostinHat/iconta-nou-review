# Recuperarea la pierderea serverului — iConta.eu

**Versiunea 1.0 · 15 decembrie 2026** · completează procedurile de backup existente (`LANSARE.md` secțiunea 5; `/usr/local/bin/iconta-backup.sh`, `iconta-backup.timer`; DECIZII 18.07.2026 „restaurarea din off-site testată cap-coadă”)

> Statutul: procedură scrisă din configurația reală la 15.12.2026. **Exercițiul pe o gazdă înlocuitoare nu e încă făcut**: se face de operator, cu jurnalul de la secțiunea 8. Un dump restaurat singur nu probează serviciul complet.

## 1. Inventar și responsabili

| Element | Unde e azi | Responsabil |
|---|---|---|
| Server de aplicație + PostgreSQL | un vServer Hetzner (KVM), Ubuntu, `iconta-nou.service` (uvicorn, port 8010) în spatele nginx | operatorul Platformei |
| Baza de date | PostgreSQL, baza `iconta_v2` (public + câte o schemă pe firmă) | operatorul |
| Backup local | `/var/backups/iconta/iconta_v2_*.dump` (`pg_dump -Fc`, zilnic 03:00, 7 zile) | jobul `iconta-backup` |
| Backup off-site | Hetzner Storage Box, rsync prin SSH cu cheie dedicată, 30 de zile, alertă la 2 eșecuri | jobul `iconta-backup` |
| Codul | depozitul git (oglinda privată GitHub) — commitul publicat e `main` | operatorul |
| Fișierele de pe disc | bonurile încărcate (`dir_bonuri`), arhivele e-Factura (`efactura_zip`) | **nu sunt în dump** — vezi secțiunea 7 |
| Secretele | `~/.iconta/*.env` (DB, JWT, Fernet, chei API Brevo / Anthropic / Meta, ANAF) | **custodia operatorului**, în afara serverului |
| DNS | iconta.eu, www.iconta.eu | operatorul (registrarul domeniului) |
| TLS | Let's Encrypt (certbot) | se reemite pe gazda nouă |

## 2. Când se declanșează

Serverul nu mai pornește, discul e pierdut sau compromis, ori furnizorul anunță pierderea gazdei. Decizia de declanșare o ia operatorul și se consemnează cu ora (T0).

## 3. Aprovizionarea gazdei înlocuitoare

1. Comandă un vServer echivalent (Hetzner, aceeași regiune UE), Ubuntu LTS, cu cel puțin aceleași resurse.
2. Utilizatorul de serviciu, SSH numai cu cheie, firewall (22, 80, 443), fail2ban.
3. `TZ=Europe/Bucharest` pentru sistem și PostgreSQL (`LANSARE.md` secțiunea 4 — obligatoriu).
4. Pachete: PostgreSQL (aceeași versiune majoră ca producția, citită din antetul dump-ului cu `pg_restore -l`), Python 3.12 + venv, nginx, certbot, Java (validatorul DUK), poppler-utils (`pdftoppm`).

## 4. Versiunea aplicației

1. `git clone` din oglinda privată; `git checkout` pe commitul publicat (ultimul `publicat <lot> pe <commit>` din `.lot_jurnal.log`, copiat în custodie, sau `main` al oglinzii).
2. `python3 -m venv venv && ./venv/bin/pip install -r requirements.txt`; jar-urile DUK la locul lor (`core/duk.py`).
3. Unitățile systemd ale aplicației și ale joburilor (cronurile iConta, backup, heartbeat), din copia din custodie.

## 5. Secretele

Se aduc din custodia operatorului (nu din dovezi, nu din depozit) în `~/.iconta/` cu drepturi `600`. Dacă gazda veche e compromisă (nu doar pierdută), se **rotesc** toate: parola DB, JWT, Fernet (cu re-criptarea tokenurilor ANAF), cheile Brevo / Anthropic / Meta, și se procedează după `INCIDENTE_DATE.md`.

## 6. Restaurarea bazei din off-site

1. Ultimul dump din Storage Box (sftp, cheia dedicată din custodie). Se notează **numele și ora** dump-ului (copia aleasă).
2. Verificare: `pg_restore -l <dump>` se citește fără erori; dimensiunea e în linia celor anterioare.
3. Rolurile, apoi baza: `createdb iconta_v2` și `pg_restore -d iconta_v2 --no-owner <dump>`; drepturile rolului aplicației.
4. **Pierderea de date (RPO)** = ora incidentului − ora dump-ului ales (backup zilnic la 03:00 → cel mult ~24 h). Se consemnează.

## 7. Fișierele de pe disc

Bonurile și arhivele e-Factura nu sunt în dump. Dacă nu există o copie separată a lor, se consemnează pierderea: notele și facturile rămân în bază, imaginile bonurilor și arhivele ZIP ale e-Facturilor din perioada pierdută se reîncarcă (bonurile de la clienți; e-Facturile se descarcă din nou din SPV). **De decis de operator**: includerea acestor directoare în copia off-site.

## 8. Serviciile și verificările

1. Pornirea: `iconta-nou.service`, joburile, nginx (configurația din `CONFIGURATIE_NGINX.md`).
2. **HTTP**: `curl -I https://iconta.eu/` → 200; `/public/termeni` și `/public/confidentialitate` → 200.
3. **DB**: numărul de firme (`public.tenants`), de utilizatori și de facturi pe o schemă, comparate cu ultima cifră cunoscută; ultima înregistrare din `public.jurnal_actiuni` ≈ ora dump-ului.
4. **Funcțional** (cu un cont de test, nu cu datele cabinetelor): autentificare, deschiderea unei firme de test, generarea unei declarații și validarea DUK, emiterea unei facturi pe firma de test.
5. **Joburi**: rularea manuală a jobului de backup și sosirea copiei în Storage Box.

## 9. DNS și TLS

DNS: înregistrările A/AAAA pentru iconta.eu și www.iconta.eu pe noua adresă (TTL scurtat dinainte, dacă se poate). TLS: `certbot --nginx -d iconta.eu -d www.iconta.eu` după propagare; HSTS rămâne la valoarea aprobată.

## 10. Criteriile de revenire și rollback

- **Revenire reușită**: toate verificările de la secțiunea 8 trec; cabinetele anunțate (perioada de indisponibilitate, pierderea de date de la secțiunea 6.4, ce trebuie reintrodus).
- **Rollback**: dacă gazda veche redevine disponibilă și necompromisă **înainte** ca noua gazdă să primească scrieri, DNS-ul se întoarce pe ea și noua gazdă se oprește. După ce noua gazdă a primit scrieri, **nu** se revine (s-ar pierde scrierile); gazda veche se păstrează numai pentru analiză.

## 11. Jurnalul exercițiului (de completat de operator)

| Pas | Ora începerii | Ora terminării | Observații |
|---|---|---|---|
| T0 (declanșare) | | | |
| Gazdă aprovizionată | | | |
| Aplicație instalată (commit) | | | |
| Secrete aduse | | | |
| Dump ales (nume, oră) și restaurat | | | RPO: |
| Verificări HTTP / DB / funcționale | | | |
| DNS / TLS | | | RTO: |

Exercițiul se face pe o gazdă izolată (fără DNS-ul de producție, fără trimiteri către ANAF, e-mail sau WhatsApp), cu dump-ul copiat, și nu copiază valori secrete în jurnal.
