# Configurația nginx activă — modificarea de lansare

**Versiunea 1.0 · 15 decembrie 2026** · poziția AC738 · se aplică **numai de operator**, pe server

> Statutul: configurația efectivă citită (numai citire) la 15.12.2026, modificarea propusă, validarea și planul de revenire. Configurația din depozit singură nu închide poziția: închiderea cere pașii de la secțiunea 5, făcuți de operator, cu antetele observate înainte și după.

## 1. Fișierele încărcate efectiv (15.12.2026)

- `/etc/nginx/nginx.conf` — `server_tokens` e **comentat** (`# server_tokens off;`), deci antetul `Server` poartă versiunea nginx.
- `/etc/nginx/conf.d/iconta-ratelimit.conf` — definește zonele `iconta_auth` (5r/m) și `iconta_gen` (20r/s), `limit_req_status 429`.
- `/etc/nginx/sites-enabled/iconta` → `/etc/nginx/sites-available/iconta` — serverul iconta.eu / www.iconta.eu:
  - antete: `X-Frame-Options SAMEORIGIN`, `X-Content-Type-Options nosniff`, `Referrer-Policy strict-origin-when-cross-origin`, `Content-Security-Policy …` (păstrate), **`Strict-Transport-Security "max-age=300"`** (5 minute — valoarea de probă);
  - `location ~ ^/(auth/login|public/magic-link|public/magic-login|public/activare)$` → `limit_req zone=iconta_auth burst=5 nodelay` (păstrat);
  - `location /` → proxy spre 127.0.0.1:8010 **fără `limit_req`**: zona generală `iconta_gen` e definită, dar nu se aplică nicăieri.
- `/etc/nginx/sites-enabled/wpdemo` — alt site, neatins.

## 2. Modificarea

1. **Limita generală 20r/s** acolo unde e servit traficul general — în `location /` și `location /static/` din `sites-available/iconta`:
   ```nginx
   limit_req zone=iconta_gen burst=40 nodelay;
   ```
   (`burst=40`: o pagină a aplicației încarcă zeci de module JS / CSS odată; fără rafală, prima deschidere ar primi 429.) Limita de autentificare de 5r/m rămâne cum e.
2. **HSTS** — după verificarea HTTPS de la secțiunea 4 (pasul 1): `max-age=300` → **`max-age=31536000`** (un an), fără `includeSubDomains` și fără `preload` până nu se confirmă că toate subdomeniile servesc HTTPS (`nou.iconta.eu` mai are înregistrare DNS, `LANSARE.md`).
   Decizia de durată: un an e durata uzuală pentru un site numai HTTPS; o valoare mică nu protejează prima vizită de după expirare. Riscul: dacă HTTPS cade, browserele care au văzut antetul refuză site-ul până la expirare — de aceea creșterea se face numai după pasul 1 și treptat dacă operatorul preferă (o săptămână `max-age=604800`, apoi un an).
3. **Versiunea din antet**: în `nginx.conf`, blocul `http`: `server_tokens off;` (decomentat).

## 3. Revizuirea și validarea înainte de încărcare (operatorul)

1. Copie a configurației: `sudo cp -a /etc/nginx /root/nginx.inainte_AC738_$(date +%F)`.
2. Modificările de la secțiunea 2, apoi `sudo nginx -t` — trebuie „syntax is ok” și „test is successful”.
3. Numai apoi `sudo systemctl reload nginx` (reîncărcare, nu repornire: conexiunile existente nu se rup).

## 4. Verificarea înainte / după, pe aceeași instanță

Se rulează **o dată înainte** de modificare și **o dată după** reîncărcare, iar ieșirile se păstrează (fără cookie-uri sau tokenuri):
1. `curl -sI https://iconta.eu/` → 200; antetele `Strict-Transport-Security`, `Server`, `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
2. Așteptat după: `Strict-Transport-Security: max-age=31536000`, `Server: nginx` (fără versiune), celelalte patru antete identice cu cele dinainte.
3. Limita generală: o rafală de 60 de cereri pe `/public/termeni` de la operator → primele trec, apoi 429; o pagină obișnuită a aplicației se încarcă fără 429.
4. Limita de autentificare: neschimbată (6 cereri la `/auth/login` într-un minut → 429 de la a 6-a, cum era).
5. `fail2ban-client status` — închisorile existente active.

## 5. Planul de revenire

Dacă oricare verificare de la secțiunea 4 pică (de exemplu 429 la încărcarea normală a aplicației): `sudo rsync -a /root/nginx.inainte_AC738_<data>/ /etc/nginx/ && sudo nginx -t && sudo systemctl reload nginx`, apoi verificarea de la secțiunea 4.1. HSTS deja trimis nu se poate retrage din browsere înainte de expirare — de aceea creșterea lui vine ultima.

## 6. Consemnarea (de completat de operator)

| Câmp | Valoare |
|---|---|
| Data, ora, cine | |
| `nginx -t` (rezultat) | |
| Antetele înainte (extras redactat) | |
| Antetele după (extras redactat) | |
| Rafala 20r/s: prima cerere cu 429 / încărcarea aplicației | |
| HSTS aprobat (valoare) | |
