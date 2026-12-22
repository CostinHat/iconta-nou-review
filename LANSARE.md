# LANSARE — Registru de pregătire pentru pilot și producție

*Ce trebuie avut în vedere înainte de pilot și de lansarea publică. Fără propuneri de soluții — doar enumerare. Statut: **DESCHIS** (neatins/lipsă) · **ÎN LUCRU** (parțial) · **REZOLVAT** (confirmat la sursă) · **DECIS** (decizie luată; implementarea poate fi separată) · **AMÂNAT**. Referințele (DECIZII:n, ISTORIC:n, main.py:n) = verificate la sursă 25.07.2026; „lipsă/nu există" = gol confirmat la sursă.*

## 1. Juridic

| De rezolvat | Statut | Notă |
|---|---|---|
| Termeni și condiții publici | DESCHIS | Nu există pagină/rută T&C în cod sau `static/` (grep gol; login.js n-are link). |
| Politică de confidențialitate (GDPR) | ÎN LUCRU | [17.5-A4, AC656] `docs/lansare/CONFIDENTIALITATE.md` v1.0 (15.12.2026), publică la `/public/confidentialitate`, legată din formularul de înregistrare lângă termeni. Rămâne: revizuirea juridică de lansare (nume, dată). |
| Consimțământ la înregistrare | DESCHIS | `RegisterIn`/`RegisterGratuitIn` (main.py:733,1012) nu cer accept T&C/GDPR. |
| Contract de împuternicire / DPA cabinet↔iConta | ÎN LUCRU | [17.5-A4, AC657] model `docs/lansare/DPA_CABINET.md` v1.0 (art. 28 alin. (3), subîmputerniciții reali), pus la dispoziție la cerere (T&C pct. 8). Rămân: revizuirea juridică și exemplarele semnate. |
| Disclaimer „instrument, nu prestare" (zid CECCAR) | DESCHIS | Poziționare în MARKETING, nereflectată juridic (de pus în T&C). |
| **Export date cabinet (art. 20)** | REZOLVAT | **F199** (commit `821184d`): `GET /gdpr/export-cabinet` (admin_firma/superadmin) → ZIP cu public + toate schemele tenant + fișiere disc + MANIFEST. |
| **Ștergere completă cabinet (art. 17)** | REZOLVAT | **F200** (commit `e3d5892`): 2 pași + confirmare typed-back + jurnal `gdpr_stergeri` fără date personale. Backup Storage Box NU se șterge (dump integral, expiră 30z). |
| **Retenție audit_log (art. 5)** | REZOLVAT | **F201** (commit `894b182`): cron zilnic, șterge audit_log > 12 luni. |
| **Alertă acces anormal (art. 33 pregătire)** | REZOLVAT | **F202** (commit `b819f75`): cron 15 min pe audit_log, dedup persistent, alertă Brevo. |
| Retenție cont inactiv (1 an) | DECIS, NEIMPLEMENTAT | Decis 18.07 (DECIZII:447), NECONSTRUIT (fără cron; ALTA decât retenția audit_log F201). **De IMPLEMENTAT sau de SCOS din DECIZII înainte ca avocatul să scrie T&C — nu poate rămâne promisiune nerespectată.** |
| Drepturi GDPR — UI/procedură pentru export & ștergere | DESCHIS | F199/F200 există DOAR ca API superadmin, fără UI. Dacă T&C promite drepturile → trebuie buton SAU procedură declarată (cerere pe email + termen de răspuns). |
| Praguri alertă acces anormal — calibrare | ÎN LUCRU | F202 cu valori GHICITE (8 tenanți / 300 acțiuni / 10 min). [17.5-A4, AC661] metoda și regula de decizie: `docs/lansare/CALIBRARE_F202.md`; rămâne măsurarea operatorului pe producție. |
| Plan notificare breach (GDPR 72h) | ÎN LUCRU | Detectare = F202 (art.33 pregătire, REZOLVAT). [17.5-A4, AC659] procedura: `docs/lansare/INCIDENTE_DATE.md` (art. 33–34, exercițiu de masă pe date simulate); rămâne exercițiul cu responsabilul numit. |

## 2. Comercial

| De rezolvat | Statut | Notă |
|---|---|---|
| Ofertă Program Cabinet Fondator | RETRASĂ | [AC663] Decizia lui Costin din 15.12.2026 17:20: oferta gratuită de fondator se retrage. Cabinetele plătesc tariful general din prima lună, după treptele publicate în Termeni și condiții §11.1 (primele 20 de firme 10 lei, de la a 21-a la a 50-a 8 lei, peste 50 6 lei, pe firmă și lună). Contul gratuit limitat F160 rămâne separat. Facturile emise înainte nu se recalculează. |
| Model de preț | DECIS | [AC663] 15.12.2026 17:20: tariful general se aplică începând cu prima lună, pe treptele din Termeni și condiții §11.1; nu există perioadă gratuită și nici plafon de firme pentru cabinet. |
| Trecere beta → acces public | ÎN LUCRU | Azi: poartă beta activă (`BETA_COD_ACCES` setat în proces). Public = F168: email conturi beta + șterge codul din env [PLANIFICAT, DE_FACUT:348]. |
| Mesaj diferențiator | DECIS | „control fiscal automat"; a NU revendica „depune cu un click" (FALS/INTERZIS). |
| Testimoniale/referințe pilot | DESCHIS | Depind de pilot; nimic încă. |
| Google Search Console + sitemap | REZOLVAT | 27.07.2026: proprietate `sc-domain:iconta.eu` verificată prin TXT DNS; `https://iconta.eu/sitemap.xml` trimis (6 URL-uri: landing, /ghid, 3 pagini de ghid, /public/termeni). Indexarea durează zile. |

## 3. Operațional

| De rezolvat | Statut | Notă |
|---|---|---|
| Onboarding cabinet nou | ÎN LUCRU | Register self-service (F108) + email bun-venit (main.py:1062). Fără ghid de pași. |
| Canal de suport + SLA | DECIS | [AC664] Decizia lui Costin din 15.12.2026 17:24: primești primul răspuns în cel mult o zi lucrătoare de la trimiterea sesizării sau a e-mailului de suport; angajamentul e publicat în /public/termeni (după programul de răspuns) și în Suport › Sesizare nouă. Canale: sesizarea din aplicație (triaj F152 + escaladare) și contact@iconta.eu. |
| Testare pilot P1-P5 | ÎN LUCRU | Parțial: [C] rulate 14.07; rămân [D] Daniela (validare fiscală) + [T] telefon (DE_FACUT:8,48). |
| Migrare date la intrare | ÎN LUCRU | Import din programe de contabilitate + CSV există; din programe de facturare = gol. |
| Conectare SPV per cabinet | ÎN LUCRU | OAuth e-Factura/e-Transport LIVE (validat 18.07); necesită certificatul cabinetului cu drept SPV PJ. |

## 4. Tehnic

| De rezolvat | Statut | Notă |
|---|---|---|
| HTTPS/certificate | REZOLVAT | Let's Encrypt pe iconta.eu + www. Reînnoire automată (certbot.timer). Certificatul `nou.iconta.eu` șters 27.07 — subdomeniul nu mai e folosit. |
| Rate-limiting brute-force | REZOLVAT | nginx `limit_req` pe /auth/login (ambele domenii) + fail2ban. |
| Limita generală, HSTS, versiunea în antet | ÎN LUCRU | [17.5-A4, AC738] zona `iconta_gen` (20r/s) definită dar neaplicată, HSTS `max-age=300`, `server_tokens` comentat (citit 15.12.2026). Modificarea, validarea și revenirea: `docs/lansare/CONFIGURATIE_NGINX.md`; aplicarea e a operatorului. |
| Un singur deployment activ | REZOLVAT | iconta.eu comutat pe 8010 (25.07); vechiul (8000) oprit+dezactivat. |
| Izolare multi-tenant | REZOLVAT | schema-per-tenant + gardă acces (fixuri securitate C-2/H-1). |
| Validare declarații (DUK) | REZOLVAT | jar-uri oficiale ANAF (core/duk.py). |
| Rotire secrete | ÎN LUCRU | Parola DB rotită 25.07; Fernet/JWT/ANAF/Brevo neroatate. |
| Depunere la ANAF din app | AMÂNAT | F127 fără API (mTLS/certificat local); manual din SPV (DECIZII 25.07). |
| **TZ=Europe/Bucharest obligatoriu** | REZOLVAT (documentat 17.09.2026) | Serverul de aplicație ȘI PostgreSQL trebuie să ruleze pe `TZ=Europe/Bucharest`: `common.azi_ro()` și `AT TIME ZONE 'Europe/Bucharest'` decid ce declarații sunt datorate azi și data depunerii (DECIZII 51). Fără el, o depunere de seară poate cădea în ziua fiscală greșită. La build de la zero / rularea suitei, `TZ=Europe/Bucharest` trebuie exportat înainte de pytest (constatare audit §0: ghidul nu o spunea; 4 teste picau cu «OS TZ nu e Europe/Bucharest»). |

## 5. Continuitate

| De rezolvat | Statut | Notă |
|---|---|---|
| Backup local | REZOLVAT | systemd timer 03:00, retenție 7z; restaurare locală confirmată (DECIZII:675). |
| Backup off-site | REZOLVAT | Hetzner Storage Box, rsync, 30z, fail-safe, alertă email la 2 eșecuri (DECIZII:711). |
| Test restaurare off-site cap-coadă | REZOLVAT | Restaurare DIN off-site testată cap-coadă 18.07 (DECIZII:738; ISTORIC:1372). |
| Istoric cod off-site | REZOLVAT | GitHub privat CostinHat/iconta-v2, push 25.07 (SPOF rezolvat). |
| Runbook recuperare (server pierdut) | ÎN LUCRU | [17.5-A4, AC660] procedura: `docs/lansare/RECUPERARE_SERVER.md`; rămâne exercițiul pe gazdă înlocuitoare (jurnalul cu timpi, RPO/RTO). |
| Cron-uri critice | REZOLVAT | systemd timers active (spv-refresh 03:30, backup 03:00, spv-poll/receive). |

## 6. Reputațional

| De rezolvat | Statut | Notă |
|---|---|---|
| Onestitatea afirmațiilor publice | DECIS | Listă PERMISE/INTERZISE (MARKETING); fără overclaim. |
| e-Factura round-trip pe CIF real | DESCHIS | Cod complet, dar round-trip pe firmă reală cu drept SPV NEPROBAT (DECIZII:1315). |
| Date reale de clienți în materiale | DECIS | Niciodată publicate (GDPR/secret fiscal); exemple fictive în SEO (MARKETING). |
| Semafor fiscal — fals-pozitive | DECIS | Gardieni zgomotoși respinși; verdict doar pe ce s-a putut verifica (DECIZII). |
| Consecvență brand (iConta.eu) | REZOLVAT | Landing corectat 25.07 (10 ocurențe). |

---

*27.07.2026 — REGULA DE VERIFICARE: un rând marcat REZOLVAT în acest registru trebuie să aibă
o dovadă reproductibilă (test în suită sau comandă care se poate rula), nu doar o notă. Motivul:
„Un singur deployment activ | REZOLVAT (25.07)" era fals — pe 27.07 `/opt/iconta` era viu, cu
venv-ul din care rula aplicația. Nimeni nu mințise; nimic nu verifica afirmația. Datoria
verificabilă mecanic trăiește acum în `core/test_datorie.py`.*

---

## Rămas din DE_FACUT.md (închis 27.07.2026)

`LANSARE.md` a fost șters. Tot ce era **reparabil din cod** s-a reparat pe 27.07; ce a rămas
nu e cod. Datoria verificabilă mecanic trăiește în `core/test_datorie.py` (rulează la fiecare
commit, acum gol). Gardurile și limitele lor declarate sunt în `GARZI.md`.

### Blochează pilotul
| Ce | Stare |
|---|---|
| Briefing juridic pentru avocat | REDACTAT, NETRIMIS. **Nu e pe server** — doar pe Desktop, deci nici în git, nici în backup. |

### Decizii de produs, deschise
| Ce | Context |
|---|---|
| ~~Bypass owner pe patru-ochi~~ | **NU E O DECIZIE DESCHISĂ** (verificat 27.07). `coada_api.aproba` cere DOUĂ condiții cumulate: patronul să fi activat regula (`patru_ochi_activ`, implicit oprită) ȘI să fie posibilă (`patru_ochi_posibil`: minim 2 utilizatori activi, cu pregătitor și validator distincți). Într-un cabinet cu un singur om nu se declanșează niciodată. Nota era rămasă în urmă. |
| ~~`tip_firma` needitabil~~ | **NU E O DECIZIE DESCHISĂ, e restricție corectă** (verificat 27.07). PFA ține partidă simplă, SRL partidă dublă; schimbarea tipului pe o firmă cu date ar lăsa înregistrări într-un regim care nu le recunoaște (11 module depind de `tip_firma`, prin `straturi_pentru`/`regim_efectiv`). 27.07: adăugat avertisment la creare — „tipul nu se mai poate schimba după creare". **Rămâne real**: nu există ștergere de firmă, deci o firmă creată cu tipul greșit rămâne așa. De decis dacă se adaugă ștergere (firmă fără date). |
| ~~Ecran D301~~ | **LIVRAT 27.07** (commit 74ccac2): panou în fluxul de generare, rute `/d301-operatiuni`, cotă period-aware. A scos la iveală și un bug fiscal în generator — rollup S4.1→S4 lipsă, D301 respins de ANAF pe servicii UE. Reparat, cu 5 teste de regresie. |
| ~~e-Transport pentru client~~ | **NU E DECIZIE DESCHISĂ** (verificat 27.07). `/etransport/trimite` și `/trimiteri` au deja `cere_context` — clientul poate trimite. Doar `/etransport-xml` (generarea) e `cere_cabinet`. Nota era greșită. |
| ~~D230 / D307~~ | **DECIS 18.07**, nu deschis. D230 RESPINS (redirecționare 3,5% către ONG — în afara publicului nostru). D307 AMÂNAT, prioritate joasă, la cerere reală. Consemnate în FUNCTIONALITATI.csv F173-F175. |

### Blocate extern (nu depind de noi)
| Ce | Blocaj |
|---|---|
| F127/F128 — depunere prin SPV | SPVWS2 e read-only, fără API de submisie. Re-verificat 19.07. Review 17.08. |
| Round-trip e-Factura / e-Transport | Cere patron cu certificat digital pe firmă reală. |
| Import Ciel | Fără specificație de format. |
| Art. 317 (cod special TVA) | ANAF nu-l expune în API-ul public. |
| XSD e-Transport v2 | Schema oficială nepublicată; validare offline imposibilă. |
| **Lotul 8 — cheile Meta / WhatsApp (F257)** | Notificările pe WhatsApp sunt construite (codul de confirmare, șablonul, căderea pe email), dar pleacă numai cu cheile contului Meta WhatsApp Business și cu șablonul aprobat de Meta. Până atunci: email. Mutat în lotul 8 (comanda Costin 17.10.2026, „7.2 – continuare” pct.2). |
| **Lotul 8 — tokenul Postmark (F258)** | Emailurile tranzacționale trec pe Postmark numai cu tokenul serverului Postmark; până atunci pleacă pe Brevo. Mutat în lotul 8 (aceeași comandă). |
| **[17.5-A5, AC640] WhatsApp pentru notificările utilizatorului (F257) — starea la 16.12.2026** | Rândurile lotului 9 (Meta refuză contul și numărul) sunt istorice pentru alerte: arhitectul atestă, pe producție, cheile `WHATSAPP_TOKEN`, `PHONE_NUMBER_ID`, `WABA_ID` configurate și identificatori de mesaj (wamid) la publicarea K58 și U756 — fluxul ALERTELOR de lot. Fluxul UTILIZATORULUI (acordul, numărul confirmat cu cod, canalul ales, livrarea după commit, căderea o singură dată pe email la nelivrare) e probat în depozit numai cu transport simulat (core/test_notificari_canal.py). **Rămâne [operator]:** confirmarea livrării unei notificări de utilizator pe WhatsApp către un destinatar de probă autorizat (cu acordul titularului), cu starea `livrat` și identificatorul redactat (`AC640_livrare.json`: flux=notificare_utilizator, stare, referinta_redactata, fisier, sha256). Alerta lotului nu e bon de livrare al clopoțelului. Până atunci F257 rămâne PARTIAL. |
| **[17.5-A5, AC641] Emailurile tranzacționale (F258) — Brevo principal, Resend rezervă, Postmark dezactivat** | Rândurile „tokenul Postmark” (lotul 8) și „Postmark e necesar” (lotul 9, D3) sunt înlocuite de decizia AC411: emailul pleacă prin Brevo, iar la refuzul Brevo orchestratorul (`core/livrare_email.py`) încearcă o singură dată Resend. `core/verifica_configurare_s8.py` cere Postmark dezactivat (tokenul nu se activează). Nimic de cerut lui Costin pentru F258. |
| **Lotul 8, comanda 8.2 pct.5 — ce trebuie exact de la Costin (18.10.2026)** | Codul e gata pe toate trei; niciuna dintre chei nu e în `~/.iconta/api_keys.env` (verificat pe nume, fără valori). **WhatsApp (Meta):** (1) `WHATSAPP_TOKEN` — tokenul PERMANENT al unui utilizator de sistem din Business Manager, cu permisiunile `whatsapp_business_messaging` și `whatsapp_business_management` pe contul WhatsApp Business 1658480942307403; (2) `WHATSAPP_APP_SECRET` — App Secret-ul aplicației 1815754089771073 (Setări › De bază); (3) un PIN de 6 cifre pentru înregistrarea numărului +40 759 638 499 (`scripts/whatsapp_meta.py inregistreaza`, cel mult 10 încercări în 72 h); (4) în panoul aplicației, Webhook: URL `https://iconta.eu/whatsapp/webhook` și tokenul de verificare pe care îl generăm noi (`WHATSAPP_VERIFY_TOKEN`, i-l dăm la pornire), abonare la `messages`. Apoi `scripts/whatsapp_meta.py sabloane --trimite` trimite cele două șabloane la aprobare (cod de confirmare — AUTHENTICATION; notificare — UTILITY). **Postmark:** (1) `POSTMARK_SERVER_TOKEN` — Server API token al serverului Postmark; (2) semnătura expeditorului verificată în Postmark pentru adresa din `ICONTA_SENDER_EMAIL` (sau domeniul iconta.eu): înregistrările DKIM (TXT) și Return-Path (CNAME) pe care le afișează Postmark, puse în DNS. Fluxul (`POSTMARK_STREAM`) rămâne `outbound`, implicit. **Search Console:** din proprietatea `sc-domain:iconta.eu`, două exporturi CSV — Pagini › „Negăsită (404)” și Pagini › „Accesată – momentan neindexată”; le clasifică `scripts/search_console.py 404 <csv>` / `neindexate <csv>`. |
| **Lotul 9, comanda 9.1 D1 — WhatsApp: cheile în configurație, numărul refuzat de Meta (19.10.2026)** | Cheile sunt în `~/.iconta/api_keys.env` (backup `api_keys.env.bak_lot9_20261019`), fișierul `~/meta_whatsapp.env` șters; tokenul de verificare al webhook-ului generat (`WHATSAPP_VERIFY_TOKEN`). Înregistrarea numărului cu PIN-ul e refuzată de Meta (cod 100/2388001, „Nu pot crea certificatul … policy requirements”): WABA `account_review_status REJECTED`, `can_send_message BLOCKED` — 141014 „The WABA is banned” și 141006 „payment method”; numele afișat „iConta” DECLINED. **De la Costin [EXTERN]:** contestația la business.facebook.com/accountquality, o metodă de plată în WhatsApp Manager, un nume afișat nou; apoi `scripts/whatsapp_meta.py inregistreaza $WHATSAPP_PIN` și `sabloane --trimite`. Webhook-ul (`https://iconta.eu/whatsapp/webhook`, câmpul `messages`) se salvează în panoul Meta DUPĂ restartul cu acordul lui Costin (procesul viu citește cheile la pornire; până atunci verificarea răspunde 403). Pe contul de test Meta: numărul de test poate scrie la cel mult 5 numere confirmate, cu `hello_world`; clienții reali nu. La restart, `WHATSAPP_TOKEN` prezent -> aplicația încearcă WhatsApp; refuzul Meta cade pe email (`notificari.py`), dar confirmarea telefonului pe WhatsApp e refuzată cât timp WABA e interzis. |
| **Lotul 9, comanda 9.1 D3 — Brevo nu poate trimite fără dezabonare; Postmark e necesar (19.10.2026)** | Brevo pune singur `List-Unsubscribe` pe tranzacționale (antetele brute ale emailului din 19.10 07:07; articolul oficial Brevo 19100260472850); înlocuirea cu `List-Help` numai pe Enterprise; contul e pe planul gratuit. **De la Costin [EXTERN]:** contul Postmark și **Server API Token** (`POSTMARK_SERVER_TOKEN` în `api_keys.env`, opțional `POSTMARK_STREAM`), domeniul `iconta.eu` verificat în Postmark (TXT DKIM `<selector>pm._domainkey`, CNAME `pm-bounces` -> `pm.mtasv.net`; SPF-ul rădăcinii neschimbat), aprobarea contului Postmark; apoi restart. Codul e gata (`observare._trimite_postmark`); 268 se închide la token. |
| **Lotul 9, comanda 9.1 D2 — Search Console (19.10.2026)** | Reparat pe ramură: cele 10 adrese încă pe 404 retrase (410), `robots.txt` permite calea exactă a adreselor retrase (C54). **De la Costin după publicare [EXTERN]:** „Validare remediere” pe raportul 404 (sitemap-ul nu trebuie retrimis). **[DECIZIE]:** (1) un bloc static pe pagina principală (link „Ghiduri contabile” spre `/ghid` + 1–2 fraze), citibil de crawler — azi pagina e goală fără JS, iar JS-ul e blocat în `robots.txt`; (2) suprafața indexată: toate cele 6.513 ghiduri sau fără cele 342 sub 400 de cuvinte, paginarea temelor mari, legături între ghiduri (830 fără niciun link primit). Analiza (exporturile dezarhivate, cererile Googlebot din nginx, clasificarea): `~/ghid_incoming/lot9_search_console/` (cifrele în raportul 9.1). |
| **Lotul 8 — bara de stare fixă** | Bara de stare nu e fixă: butonul „Versiune nouă” iese din ecran la derulare. Aprobat ca reorganizare de ecran, în lotul 8 (comanda Costin 7.3 pct.3, 18.10.2026, DECIZII „Comanda 7.3”). Regula intră în `DESIGN_SYSTEM.md` și în verificator odată cu implementarea. |
| **Lotul 8 — prima intrare pentru conturile existente** | Conturile care existau la publicarea lotului 7 sunt scutite de „Înainte de a începe” (`users.prima_intrare_scutita_la`). Scutirea se ridică odată cu pornirea WhatsApp (cheile Meta, F257): atunci și conturile existente își aleg telefonul confirmat, canalul și bifele. Decizia Costin la publicarea lotului 7 (18.10.2026, DECIZII „Comanda 8.1”). |

### Datorie acceptată explicit (decis, nu uitat)
| Ce | Decizie |
|---|---|
| ~136 style-uri inline | Decis 23.07: se lasă. Verificatorul le tolerează deliberat. |
| Audit vizual ~20 ecrane | Verificatorul prinde semnătura textuală, nu randarea. Limită în `GARZI.md`. |
| 20 module fără test propriu | Măsurat 27.07. Acoperite indirect prin teste de integrare. |
| 19 ecrane fără mesaj de succes | Măsurat 27.07. Tipar real; reparația e globală, nu ecran cu ecran. |
| `og:image` = logo, nu 1200×630 | Preview social arată logo întins. Cosmetic. |
| `nou.iconta.eu` | ÎNCHIS 27.07: certificat șters din certbot, config nginx scos. Rămâne doar înregistrarea DNS (inofensivă — nu mai are ce servi). |
| T&C: 4 clauze completate provizoriu | Plafon = sume 12 luni; păstrare 90 zile; preaviz 30 zile; DPA la cerere. Avocatul confirmă sau schimbă. |
