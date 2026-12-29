Citește CLAUDE.md (versiunea din 29.10.2026 — singura sursă a regulilor de lucru: §3 lotul, §4 deficiențele, §5 testarea, §6 publicarea, §7 datele cabinetului real, §8 raportul), apoi acest PREDARE_LANT.md, înainte de a începe.

# PREDARE LANȚ — **27.10.2026: loturile 12 + 13 (comenzile 12.1–12.3 și 13.1) comise pe ramura `lucru/lot12-2026-10-23` (worktree `/home/costin/iconta_lot12`), TOT PÂNĂ LA POARTA LOTULUI FĂCUT, NEPUBLICAT; `~/iconta_nou` = versiunea publicată (`d850db00`, lotul 11); poarta o singură dată pe loturile 12 + 13 (DECIZII „Comanda 13.1 în coadă”); publicarea cere confirmarea lui Costin (regimul pilot)**
## LOTUL 17.5-Z28 — P1–P20 (AC1070, AC655, AC1033, AC1035–AC1038, AC1041, AC1044–AC1046, AC1053, AC1057, AC1066, AC1069, P15.1–P15.13, P16, P17, AC1031, AC1042, AC1043, AC1060, AC1049, AC1050, AC1051, AC1064), pe U758 publicat (42b89076), cu migrare de producție
- STARE (29.12.2026): poarta 1 VERDE pe C4 5c76492573d80444c67908f6fd45d34e46ec32c1 (2.308 teste; regresie 0; 45 / 622 / 30 / 2.633 s), o singură rulare completă; «dupa» a.0, a.1, b.1, c.1 trec și haiku_1 4 / 4 «corespunde» pe C4. Publicarea prin `sh scripts/publica_lot.sh`, în doi timpi (oprire la 75, migrarea core/migrare_17_5_z28.py). R12 nerulat (calibrarea C373 a ratat la 11 încercări). Rezultatul efectiv în faza «publicare» a jurnalului.
- E = 42b890766e822c14e4aaadd261c7235cba654954. Ramura `lucru/lot17-5z28`, worktree `~/iconta_lot17_5z28`; `~/lant_Z28/E` (E, probele «pică pe E»). Baza nativă docs/dovezi/17_5_Z28/baza.json 2.194 / 0 (pe ~/snapshot_17_5_Z6_M2). Copia de test a candidatului: ~/snapshot_17_5_Z28_C2 cu BAZA_TEST_ENV=~/.iconta/test_Z28C.env (copia Z6_M2 + migrarea lotului + acceptările acordului pe cabinetele copiei). Restaurarea copiei Z6_M2 peste o bază migrată cere întâi `DROP TABLE public.dpa_acceptari CASCADE` (C523).
- Migrarea: `core/migrare_17_5_z28.py` (declarația docs/dovezi/17_5_Z28/migrare_asteptata.json, accounting_firms.dpa_cerut); pe producție o rulează operatorul, după oprirea la codul 75.
- Pași de publicare ai operatorului: rularea migrării; înlocuirea ~/duk/dist/lib/D112Validator.jar cu J27.0.8 (copia vechiului fișier, sha256 complet față de manifest, `verifica_duk_publicat.py --zilnic` cu 0 în urmă, o probă DUK D112); linia de crontab din docs/dovezi/17_5_Z28/crontab_jurnal_expirare.txt și mutarea `jurnal_actiuni_expirare` din cron.DE_PROGRAMAT în RITMURI; inventarul actelor necitite ale monitorului înainte și după prima rulare a cronului (AC1064).
- Deschise: C522, C523, C524, C526; C373, C497, C499, C506, C511–C518; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674; pozițiile nerezolvate din raportul lotului (B). Următorul C liber: C527.
- Raport `~/lot_17_5_Z28_raport.md`, ZIP `~/lot_17_5_Z28.zip`, dosar `~/dovezi_17_5_Z28/`.
## LOTUL 17.5-U758 — lot de unelte, P1–P12 (AC1067, AC920, AC921, AC665, AC667, AC668, AC675, AC683, AC701, AC709, AC878, AC887), pe Z6 publicat (bfa6059e)
- STARE (29.12.2026): poarta 2 VERDE pe C 847f27bd (C2; 2.196 teste; regresie 0; 46 / 586 / 30 / 2.912 s), a doua și ultima rulare completă; poarta 1 ROȘU pe C1 d8aaf4f2 numai pe C518 (invalid 3). Baza nativă pe E 2.134 / 1 (S8 b.8, nedeterminist). Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului. Rezolvate: P3, P7, P8; nerezolvate: P1, P2, P4, P5 (C513), P6 (C514), P9, P10, P11 (C515), P12.
- E = bfa6059e4cdd17a02f81126596582041de34299a. Ramura `lucru/lot17-5u758`, worktree `~/iconta_lot17_5u758`; `~/lant_U758/E` (E). Copia de test ~/snapshot_17_5_Z6_M2 cu BAZA_TEST_ENV=~/.iconta/test_Z6M.env.
- De făcut de arhitect: C512 (patch-ul cron, cu core/cron.py numit în praguri), C516 (decizia pe cei 5 apelanți ai porții de citire), C517, C518; activarea refolosirii (AC887) numai după un martor verde și acceptul pentru proveniență.
- Deschise: C512–C518; C511; C373, C497, C499, C506; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Următorul C liber: C519.
- Raport `~/lot_17_5_U758_raport.md`, ZIP `~/lot_17_5_U758.zip`, dosar `~/dovezi_17_5_U758/`.
## LOTUL 17.5-Z6 — asistentul AI al cabinetului (AC927), blocul static al paginii principale (AC1054), C509, C510, pe Z25 publicat (c9c0e042), cu migrare de producție
- STARE (29.12.2026): poarta 1 VERDE pe C 513a2c37df30772a862affd3190cfc02f8f44132 (C2 95d06160 + registrele; 2.233 teste; regresie 0; 46 / 738 / 29 / 2.642 s), o singură rulare completă; «dupa» a.1, a.2 trec și haiku_1 2 / 2 «corespunde» pe C; R12 pe C2 0 / 0 / 0. Publicarea prin `sh scripts/publica_lot.sh`, în doi timpi (oprire la 75). Migrarea `core/migrare_asistent_ai.py` (0b8f11e8…) se rulează pe producție numai de arhitect, după oprirea la codul 75.
- E = c9c0e042b690380172d8f1f957a19fce929de950. C1 6e8f15d3 → C 9f40d17a → C2 95d06160 → registrele 513a2c37 (= C, poarta) → jurnalul verificării 784da952 → registrele. Ramura locală `lucru/lot17-5z6-c` = C. Copia de test a porții: ~/snapshot_17_5_Z6_M2 cu BAZA_TEST_ENV=~/.iconta/test_Z6M.env (iconta_test rămâne pe ea, migrată).
- După publicare: linia de crontab din docs/dovezi/17_5_Z6/crontab_asistent_ai.txt și mutarea lui `asistent_ai_job` din `cron.DE_PROGRAMAT` în `cron.RITMURI`; versiunea reală a acordului (jurist) și confirmarea lui Costin înaintea oricărui apel real.
- Deschise: C511; C373, C497, C499, C506; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C509, C510. Următorul C liber: C512.
- Raport `~/lot_17_5_Z6_raport.md`, ZIP `~/lot_17_5_Z6.zip`, dosar `~/dovezi_17_5_Z6/`.
## LOTUL 17.5-Z25 — facturarea cabinetelor, fișa și jurnalul din Admin, sesizările ca un chat, D392, fără declarațiile de stat, legislația 2027 (25 de poziții), pe Z24 publicat (0e16bf58), cu migrare de producție
- STARE (28.12.2026, corecția 5): publicarea în doi timpi pe același C 3b35203e8b3c5fe19123834577e6dea25dcb8087 (C6 dc374d11 + registrele), cu excepția arhitectului pentru refuzul R12 pe DS cap. 2 «Audit statutar F1» (C510, trecută pe 17.5-Z6). Oprire la codul 75 (AȘTEAPTĂ MIGRAREA): backup-ul, acordul semnat al lui Costin, `ruleaza --productie core/migrare_facturare_cabinete.py` și `sh scripts/publica_lot.sh --confirma-migrare 17.5-Z25 <E>` sunt ale arhitectului; rezultatul efectiv în faza «publicare» a jurnalului.
- Istoric corecția 4: OPRIT NEPUBLICAT după poarta 2 VERDE pe C (R12, C510).
  - Poarta 2: 2.925 teste; regresie 0; invalid 0; 45 / 926 / 29 / 2.555 s. «dupa» a.1, a.2 trec; haiku_2 2 / 2 «corespunde» pe C.
  - R12 pe C: tăieturi 0 / 0 / 0 (112 ecrane, 336 de deschideri, calibrare abateri 0). Matricea a refuzat totuși, cu rc 1, pe DS cap. 2 «Audit statutar F1» (C510: intrare nouă în catalog, din patch; fereastra se deschide cu editoare, iar ecranul nu e în FERESTRE_FORMULAR).
  - C509 trece pe 17.5-Z6 (decizia arhitectului).
- E = 0e16bf581d2bddf6c73486ae748961272a473749. Ramura `lucru/lot17-5z25`: C1 78426ab3 → C 494f1c7e → C2 61d6aea7 → registre 6b0f039b → C3 6b434716 → C4 f9b0c3c2 → registre a8fcb9dc → C5 1501eb68 → registre 14abc4b9 → C6 dc374d11 → registrele 3b35203e (= C, poarta 2) → jurnalul verificării 0e1a5541 → registrele. Ramurile locale `lucru/lot17-5z25-c4` = C4 (poarta 1) și `lucru/lot17-5z25-c` = C (poarta 2). Worktree `~/iconta_lot17_5z25`. Copia de test ~/snapshot_17_5_Z25_C, cu BAZA_TEST_ENV=~/.iconta/test_Z25C.env (iconta_test rămâne pe ea, migrată).
- Dovezile corecției 4: `~/dovezi_17_5_Z25/poarta2.out`, `dupa2.out`, `haiku_2.out`, `R12_C/` (rezumat.txt, selectie_initiala.json, capturile Audit).
- Deschise: C506 (fără verdict Haiku), C509 (la 17.5-Z6), C510 (la 17.5-Z6); C373, C497, C499; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C505, C507, C508. Următorul C liber: C511.
- Raport `~/lot_17_5_Z25_raport.md`, ZIP `~/lot_17_5_Z25.zip`, dosar `~/dovezi_17_5_Z25/`.
## LOTUL 17.5-Z24 — factura de mână la PFA, TVA la neplătitori, partajul lichidării, portal, emailuri de acces, ecrane (22 de poziții), pe Z23 publicat (8a40db7c), fără migrare
- STARE (27.12.2026): poarta 2 VERDE pe C2 919d67b2a43df06b5af07fa84357ef7df9fbc184 (2.319 teste; regresie 0; 45 / 637 / 29 / 2.512 s), a doua și ultima rulare completă; poarta 1 ROȘU pe C a262b26c numai pe C504 (invalid 1, test nou fără aserțiuni), reparată în C2. «dupa» a.1, a.2 trec și haiku_2 2 / 2 «corespunde» pe C2. R12 pe C2: 0 / 0 / 0. Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = 8a40db7caea93b0adcc4a520ef927aaeba07d64b. Ramura `lucru/lot17-5z24` (C1 f2dac9ab → C a262b26c → C2 919d67b2 → registrele), worktree `~/iconta_lot17_5z24`; `~/lant_Z24/E` (E, «inainte»). Baza din ghid (2.133 / 0). Copia de test ~/snapshot_17_5_Z5_C cu BAZA_TEST_ENV=~/.iconta/test_Z5C.env (iconta_test rămâne pe ea).
- Deschise: C373, C497, C499; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C504 și cele 22 de poziții. Următorul C liber: C505.
- Raport `~/lot_17_5_Z24_raport.md`, ZIP `~/lot_17_5_Z24.zip`, dosar `~/dovezi_17_5_Z24/`.
## LOTUL 17.5-Z23 — D100 la preluare, D406, jurnalul acțiunilor, partida simplă, stocuri, ecrane (44 de poziții, reluarea 17.5-Z21), pe Z5 publicat (e2c1ad50), fără migrare
- STARE (27.12.2026): poarta 1 VERDE pe C b2bd71f0214ffc93ab9b006fc7e72f1d0ac46b0b (2.602 teste; regresie 0; 47 / 836 / 28 / 2.526 s), o singură rulare completă. «dupa» a.1, a.2 trec și haiku_1 2 / 2 «corespunde» pe C. R12 pe C: 0 / 0 / 0. Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = e2c1ad50e05ca41f659192ef313aa45aff39167a. Ramura `lucru/lot17-5z23` (C1 f6f95b8e → C b2bd71f0 → registrele), worktree `~/iconta_lot17_5z23`; `~/lant_Z23/E` (E). Baza din ghid (2.133 / 0). Copia de test ~/snapshot_17_5_Z5_C cu BAZA_TEST_ENV=~/.iconta/test_Z5C.env (iconta_test rămâne pe ea).
- Deschise: C373, C497, C499; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C502, C503 (din 17.5-Z21) și cele 44 de poziții. Următorul C liber: C504.
- Raport `~/lot_17_5_Z23_raport.md`, ZIP `~/lot_17_5_Z23.zip`, dosar `~/dovezi_17_5_Z23/`.
## LOTUL 17.5-Z5 — lichidare, consum AI, fișe de partener, exemplarele statului, formulare (26 de poziții), pe Z22 publicat (4b582810), cu migrare de producție
- STARE (25.12.2026, corecția 1): poarta 2 VERDE pe C3 f38d1575bf012cca04d5f11dbb9bf6eaeeb3b1e9 (2.253 teste; regresie 0; 44 / 612 / 33 / 2.536 s), a doua și ultima rulare completă; poarta 1 ROȘU pe C f7f9afa7 (C500, C501). C500 închisă prin corecția 1 (cardul rămâne «Rapoarte comerciale»; X06 și 17.5-O neatinse). «dupa» a.1, a.2 trec și haiku_2 2 / 2 «corespunde» pe C3. R12 pe C3: 0 / 0 / 0 tăieturi la 603×590, 1366×768 și 2133×1111 (109 ecrane, 327 de deschideri, 1.654 s; calibrare abateri 0 pe f38d1575; ~/dovezi_17_5_Z5/R12/rezumat.txt). Publicarea prin `sh scripts/publica_lot.sh` în doi timpi (CANAL_SI_REVENIRE_17_5_Z5.md): oprire la 75 (AȘTEAPTĂ MIGRAREA), backup nou și acord semnat la operator, `ruleaza --productie core/migrare_17_5_z5.py`, apoi `--confirma-migrare 17.5-Z5 <E>`; rezultatul efectiv în faza «publicare» a jurnalului.
- E = 4b582810f40ee13595849685ec07fa109be5aad8. Ramura `lucru/lot17-5z5` (C1 80d38ae6 → C f7f9afa7 → C2 52e83dd1 → registre fa68442e → C3 f38d1575 → registrele), worktree `~/iconta_lot17_5z5`; `~/lant_Z5/E` (E), `~/lant_Z5/P` (E + patch, necomis). Baza din ghid (2.133 / 0). Copii: inițială ~/snapshot_17_5_Z19_C (test_Z19C.env), migrată ~/snapshot_17_5_Z5_C (test_Z5C.env); iconta_test rămâne pe copia migrată — înapoi numai cu `copie_initiala_17_5_Z5.sh`.
- Deschise: C497, C499; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C500, C501 și cele 26 de poziții (la publicare). Următorul C liber: C502.
- Raport `~/lot_17_5_Z5_raport.md`, ZIP `~/lot_17_5_Z5.zip`, dosar `~/dovezi_17_5_Z5/`.
## LOTUL 17.5-Z22 — publicarea celor 32 de poziții din 17.5-Z20, pe Z19 publicat (54b40941), fără migrare
- STARE (25.12.2026): poarta 2 VERDE pe C2 0bb7de9a179f770e3cd3798a8cd683c0ba80ec93 (2.549 teste; regresie 0; 45 / 728 / 28 / 2.516 s), a doua și ultima rulare completă; poarta 1 ROȘU pe C 066f4373 numai pe C498 (invalid 1), reparată în C2. «dupa» a.1, a.2 trec și haiku_2 2 / 2 «corespunde» pe C2. Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = 54b40941fa60e144946117845ea6716527f1964b. Ramura `lucru/lot17-5z22` (din 30292320 → C 066f4373 → C2 0bb7de9a → registrele), worktree `~/iconta_lot17_5z22`; `~/lant_Z22/E` (E, «inainte»). Baza = cea a Z20 copiată (2.133 / 0). Copia de test ~/snapshot_17_5_Z19_C cu BAZA_TEST_ENV=~/.iconta/test_Z19C.env (iconta_test rămâne pe ea, cu schema efemeră C499).
- Deschise: C497, C499; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închise: C496, C498 și cele 32 de poziții. Următorul C liber: C500.
- Raport `~/lot_17_5_Z22_raport.md`, ZIP `~/lot_17_5_Z22.zip`, dosar `~/dovezi_17_5_Z22/`.
## LOTUL 17.5-Z20 — ecrane, mesaje, refuzuri și portal (32 de poziții), pe Z19 publicat (54b40941), fără migrare
- STARE (25.12.2026): OPRIT NEPUBLICAT înaintea porții — C496: diagnosticul plasei pe C2 c882a0d136df0fb6e70907529cdb9a96e9f55cd9 dă 231 / 233; `e2e_reorganizare_17_5_S1.py::test_rezumat_trezorerie` (b.11, b.12) cere «5311» în semnalul de trezorerie al lui F5, dar 5311 e creditor numai din ciorne, iar AC989 citește numai notele validate. Fișierul e în plasa fixă, în afara listei permise, fără `plasa_modificabile`. Poarta, verificatorul independent și publicarea nepornite; nimic împins.
- E = 54b40941fa60e144946117845ea6716527f1964b. Ramura `lucru/lot17-5z20` (C1 e270fa8b → C 262dec13 → C2 c882a0d1 → registrele), worktree `~/iconta_lot17_5z20`. Baza `docs/dovezi/17_5_Z20/baza.json` 2.133 / 0 (pe copia Z19C; refolosibilă pe același E și aceeași copie). Copia de test: ~/snapshot_17_5_Z19_C cu BAZA_TEST_ENV=~/.iconta/test_Z19C.env (iconta_test rămâne pe ea).
- Pe C2: pasul 4 (Postgres privat) nodurile noi 92 / 92, recepția e2e 40 / 40, «dupa» a.1, a.2 trec; R11 rc 0 (harta + versiune.js).
- De reluat după decizia pe C496 (praguri cu `plasa_modificabile` și fișierul în listă, ori altă decizie): alinierea testului la AC989 ([17.5-T]) în C3, «dupa» + haiku_1 pe C3, poarta (o rulare completă), R12, publicarea fără migrare.
- Deschise: C496, C497; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484, C490, C494; AC674. Închisă: C495. Următorul C liber: C498.
- Raport `~/lot_17_5_Z20_raport.md`, ZIP `~/lot_17_5_Z20.zip`, dosar `~/dovezi_17_5_Z20/`.
## LOTUL 17.5-Z19 — avans, D112, salarii, compensări, D100, D101, D300, D394, rapoarte, bancă (30 de poziții), pe Z18 publicat (37f2b8ef), cu migrare de producție
- STARE (24.12.2026): poarta 2 VERDE pe C2 c88c30c540fad220d1f8a9f02087b5c96ff06605 (2.365 teste; regresie 0; 47 / 654 / 28 / 2.509 s), a doua și ultima rulare completă; poarta 1 ROȘU pe C 90a0b672 (C492, C493), reparată în C2. «dupa» a.1, a.2 trec și haiku_2 2 / 2 «corespunde» pe C2. Publicarea prin `sh scripts/publica_lot.sh` în doi timpi (CANAL_SI_REVENIRE_17_5_Z19.md): oprire la 75 (AȘTEAPTĂ MIGRAREA), backup nou și acord semnat la operator, `--verifica` (numai citire) și `ruleaza --productie core/migrare_17_5_z19.py`, apoi `--confirma-migrare 17.5-Z19 <E>`; rezultatul efectiv în faza «publicare» a jurnalului.
- E = 37f2b8ef6534d1b440e79a7871a1433d43de3225. Ramura `lucru/lot17-5z19` (C1 226bd05f → C 90a0b672 → C2 c88c30c5 → registrele), worktree `~/iconta_lot17_5z19`; `~/lant_Z19/E` (E, «inainte»). Baza `docs/dovezi/17_5_Z19/baza.json` 2.133 / 0. Copii de test: copia inițială ~/snapshot_17_5_Z17 (test.env), copia migrată ~/snapshot_17_5_Z19_C (test_Z19C.env); iconta_test rămâne pe copia migrată — înapoi numai cu `copie_initiala_17_5_Z19.sh`.
- Deschise: C490, C494; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484; AC674. Închise: C491, C492, C493 și cele 30 de poziții. Următorul C liber: C495.
- Raport `~/lot_17_5_Z19_raport.md`, ZIP `~/lot_17_5_Z19.zip`, dosar `~/dovezi_17_5_Z19/`.
## LOTUL 17.5-Z18 — publicarea celor 13 poziții din 17.5-Z17, pe Z4 publicat (dd0fa782)
- STARE (24.12.2026): poarta 1 VERDE pe C 1e38dc1b5492ca52eba8fac92b2f3f9a4373f77f (2.168 teste; regresie 0; 45 / 548 / 29 / 2.509 s), o singură rulare completă; «dupa» a.1, a.2 trec și haiku_1 2 / 2 «corespunde» pe C; proba pozițiilor 85 / 85. Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = dd0fa782a29acf11a5e8b3732c6e3ce722e41571. Ramura `lucru/lot17-5z18` (din 1e7395f0 → C 1e38dc1b → registrele), worktree `~/iconta_lot17_5z18`; `~/lant_Z18/E` (E, «inainte»). Baza = cea a Z17 copiată (2.080 / 0).
- Deschise: din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484; AC674. Închise: cele 13 poziții, C489. Următorul C liber: C490.
- Raport `~/lot_17_5_Z18_raport.md`, ZIP `~/lot_17_5_Z18.zip`, dosar `~/dovezi_17_5_Z18/`.
## LOTUL 17.5-Z17 — stocul facturii refăcute, nota dublă din bancă, preluarea (13 poziții), pe Z4 publicat (dd0fa782)
- STARE (24.12.2026): OPRIT NEPUBLICAT după poarta 1 VERDE pe C3 58840fe0fd1c2ed13d1afccf0d6367568c683503 (2.168 teste; regresie 0; 43 / 552 / 28 / 2.522 s), prima rulare completă. Motivul: publicarea cere verificatorul independent pe C3, iar cele 2 runde permise s-au consumat pe C ab8ee2a8 (haiku_1 2 / 2) și pe C2 aec63528 (haiku_2 2 / 2). «dupa» pe C3: a.1, a.2 trec.
- Continuarea propusă: arhitectul permite o rundă Haiku pe C3 (runde_verificator_max 3 sau corecție); apoi `lanseaza_verificator.py --parcurgere haiku_3 --verificator haiku --pasi-txt ~/ghid_incoming/pasi_17_5_Z17.txt` pe 8019 pornit din C3 și `sh scripts/publica_lot.sh` (verdictul porții pe C3 rămâne valabil: după C3 numai dovezi și registre). Fără migrare de producție.
- E = dd0fa782a29acf11a5e8b3732c6e3ce722e41571. Ramura `lucru/lot17-5z17` (C1 dec81561 → C ab8ee2a8 → C2 aec63528 → C3 58840fe0 → registrele), worktree `~/iconta_lot17_5z17`; `~/lant_Z17/E` (E, «inainte»). Baza `docs/dovezi/17_5_Z17/baza.json` 2.080 / 0. R12 pe C: 0 / 0 / 0.
- Al doilea motiv de oprire: C489 — hook-ul commitului de registre 957608c5 a durat 86 s > `max hook 77` (încărcare străină: pregătirea lui 17.5-Z18 și cronul spv_poll); publicarea o va număra, deci continuarea cere și decizia arhitectului asupra pragului.
- Deschise: C489; din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484; AC674. Închisă: C487. Următorul C liber: C490.
- Raport `~/lot_17_5_Z17_raport.md`, ZIP `~/lot_17_5_Z17.zip`, dosar `~/dovezi_17_5_Z17/`.
## LOTUL 17.5-Z4 — PFA în partidă simplă, Declarația unică și resturile A4 / K60 / A5 / K61 (31 de poziții), pe Z16 publicat (615198e4)
- STARE (24.12.2026, corecțiile 1–3): poarta 2 VERDE pe C5 c840c5a0c3f75903191f14098110017c340aca60 (2.250 teste; regresie 0; 44 / 630 / 31 / 1.911 s), a doua și ultima rulare completă; publicarea în doi timpi (CANAL_SI_REVENIRE_17_5_Z4.md): pasul 1 până la codul 75, migrarea `core/migrare_17_5_z4.py` e a operatorului.
- Istoric: poarta 1 ROȘU pe C4 c721ef4d (nou_regresie 1: e2e_cabinet_17_5_M a.15, din AC901), reparată în C5. Recepția oficială pe C4: 236 din rularea completă + nodul AC877 reluat verde (corecția 3). R12 migrat 0 / 0 / 0. «dupa» + haiku_2 2 / 2 pe C5.
- E = 615198e42de6ca0e6ca041f45b27c4a97a578c62. Ramura `lucru/lot17-5z4` (C1 e318a936 → C2 5a07d9f7 → C3 c21f6a1a → registre 0337f617 → C4 c721ef4d → C5 c840c5a0 → registrele), worktree `~/iconta_lot17_5z4`; `~/lant_Z4/E_inainte` (E), `~/lant_Z4/V` (C5, «dupa» / Haiku). Copii de test: ~/snapshot_17_5_Z4_C (profil test_Z4C.env), ~/snapshot_17_5_Z4_R12 (test_Z4_R12.env); iconta_test rămâne restaurată din copia migrată — o restaurare cu `test.env` (nemigrată) cere întâi scoaterea tabelelor rip_inchideri / pfa_titulari / cm_avize.
- Deschise: C487 (X06, la arhitect); din loturile anterioare C424, C430, C437, C438, C455, C468, C475, C477, C479–C484; AC674. Închisă: C488. Următorul C liber: C489.
- Raport `~/lot_17_5_Z4_raport.md`, ZIP `~/lot_17_5_Z4.zip`, dosar `~/dovezi_17_5_Z4/`.
## LOTUL 17.5-Z16 — verificarea și publicarea celor 30 de poziții (codul arhitectului 6802e384, reluarea Z15), pe Z13 publicat (23f9f2d2)
- STARE (23.12.2026, corecția 1): poarta 2 VERDE pe C2 fd08f7aa93761358cc33804cf5788a3d38b8e6af (2.194 teste; regresie 0; 44 / 705 / 38 / 1.949 s), a doua și ultima rulare completă; C486 închisă prin patch-ul arhitectului (`scripts/poarta_lib.py::baza_ramasa`). «dupa» a.1–b.2 trec, haiku_2 4 / 4 «corespunde» pe C2; recepția 179 / 179 și modulele noi rămân cele de pe C 693f6096 (reparația nu atinge produsul). Publicarea prin `sh scripts/publica_lot.sh` în doi timpi: oprire la 75 (AȘTEAPTĂ MIGRAREA), backup nou și acord semnat la operator, apoi `--confirma-migrare 17.5-Z16 <E>`; rezultatul efectiv în faza «publicare» a jurnalului.
- Istoric: poarta 1 ROȘU pe C 693f60968626a4e46c15c8d5fd7702a230289ab2 (regresie 766, toate «(a dispărut din rulare)», 0 picături) — C486.
- E = 23f9f2d2a5c6498905d217267cb0e4238bf53139. Ramura `lucru/lot17-5z16` (din 6802e384), worktree `~/iconta_lot17_5z16`; `~/lant_Z16/E_inainte` (E curat). Dosar `~/dovezi_17_5_Z16/`.
- Deschise: C479–C484 (cod arhitect, verde la recepție și la poartă, de publicat); C475, C477; AC674 (conversia de producție, la operator); din loturile anterioare C424, C430, C437, C438, C455, C468. Închise: C485, C486. Următorul C liber: C487.
## LOTUL 17.5-Z15 — continuarea 17.5-Z14 din ea625e71 (30 de poziții și N1), pe Z13 publicat (23f9f2d2)
- STARE (23.12.2026, corecția 1): OPRIT NEPUBLICAT după poarta 1 ROȘU pe C4 aeac0f96acb153e625a931ec2d8afd6c816658ae (2.909 teste; regresie 11, nou_regresie 4; plasa 7.404 s, total 8.169 s) — C479 (AC865: raportul Z al firmei-pilot pe 704 în loc de 707, `e2e_pilot_luna.py` pașii 12, 13 și lanțul 24–39), C480 (`e2e_pilot_17_5_S.py` S13 / e.11, mesajul operațiunilor intracomunitare în «Date firmă»), C481 (modulele sigilate `core/test_receptie_stergere_17_5_Z15.py` și `core/test_regresii_cabinet_17_5_Z15.py` cer imaginea migrată și EMAIL_TEST, pe care pytest-ul porții nu le dă). O rulare completă consumată din două; nimic împins, nicio migrare, nicio scriere pe producție.
- Pe C4 (= C3 + rândul X06): recepția oficială 179 / 179 (`~/dovezi_17_5_Z15/receptie/aeac0f96…/receptie-01`), «dupa» a.1–b.2 trec, haiku_2 4 / 4 «corespunde» (runda 2 din 2: rundele Haiku epuizate). C478 rezolvată.
- Istoric C3: OPRIT la lansarea porții pe C3 7358c5dd42c97860876b3ea4396a5a74d53f979e — C478: `[plasa fixa] REFUZ frontend_test/e2e/e2e_pilot_x06.py: hash diferit`.
- Pe C3: recepția oficială 179 / 179 (30 de poziții, 0 nerezolvate; D `~/dovezi_17_5_Z15/receptie/7358c5dd…/receptie-01`), proba țintită (E 624 / 11, C 622 / 13; roșiile judecate nominal, C475 + C477), R12 migrat 0 / 0 / 0, «dupa» a.1–b.2 trec, haiku_1 4 / 4 «corespunde» (runda 1 din 2), `control_assert_diff` 120 / 0, `publica_lot.py --verifica` PASS.
- E = 23f9f2d2a5c6498905d217267cb0e4238bf53139. Ramura `lucru/lot17-5z15` (ea625e71 → C1 e29d6311 → C2 2a9a3e31 (C474) → C3 7358c5dd (C476) → registrele), worktree `~/iconta_lot17_5z15`; `~/lant_Z15/{R12,V}` la C3; `/tmp/z15_proba/{E_tintit,E_curat}` la E. Baza = Z14 / Z3 copiată (2.844 / 0); pragurile 9be2bb57… în C1.
- De reluat după decizia arhitectului pe C479–C481: reparația pe C5 (modulele de recepție ale arhitectului, contul Z AC865 / scenariul pilot, S13), recepția, «dupa» (haiku: runde epuizate pe 17.5-Z15, cer un lot nou ori `runde_verificator_max`), poarta (a doua și ultima rulare completă a lotului), `confirma_receptia_17_5_Z15.sh inainte_publicare`, publicarea în doi timpi (migrarea Z3, rc 75). Worktree-ul de verificare `~/lant_Z15/V` e la C4 (dovezile C4 copiate în registre).
- Deschise: C477, C479, C480, C481; C475; AC674 (conversia de producție, la operator); din loturile anterioare C424, C430, C437, C438, C455, C468. Următorul C liber: C482.
- Raport `~/lot_17_5_Z15_raport.md`, ZIP `~/lot_17_5_Z15.zip`, dosar `~/dovezi_17_5_Z15/`.
## LOTUL 17.5-Z14 — continuarea 17.5-Z3 (30 de poziții și N1), pe Z13 publicat (23f9f2d2)
- STARE (22.12.2026): OPRIT NEPUBLICAT după recepția oficială pe C2 aaa2559d2e1c21ad87eaa150824017b3ab7fa032: 175 / 179; `receptie_junit_17_5_Z14.py` refuză 4 noduri — C471 (NIR AC869 așteptat în luna 11 sub luna de lucru 10/2026, decizia 817), C472 (AC863: lista D112 cu 2 opțiuni e grup de butoane DS 676, iar testul o cere ca listă; grupele selectorului citite fără așteptare), C473 (AC869: opțiunea «BC-Z3» numărată înaintea încărcării). Proba țintită, verificatorul independent, R12 și poarta nepornite; nicio scriere pe producție.
- E = 23f9f2d2a5c6498905d217267cb0e4238bf53139. Ramura `lucru/lot17-5z14` (a2cfac44 → C1 53eee4ac → C2 aaa2559d → registrele), worktree `~/iconta_lot17_5z14`; `~/lant_Z14/E_inainte` (E curat, «inainte»). Baza = cea a Z3 (copiată, 2.844 / 0); pragurile cb232dc0… în commitul C1; `fixare_plasa_17_5_Z14.py --head HEAD` rc 0 pe C1; `publica_lot.py --verifica` PASS pe C2.
- Dovezi: `~/dovezi_17_5_Z14/` (diag/d1–d10 pe arbore, receptie/<C1>/ și receptie/<C2>/ cu JUnit-urile sigilate, scripturi/ — inainte_E.sh, diag.sh, receptie.sh, plan.py pentru proba țintită, testele temporare de diagnostic necomise).
- De reluat după decizia arhitectului pe C471–C473 (modulul de recepție corectat ori decizie de produs): recepția pe C2 (`scripturi/receptie.sh <C> receptie-02`), planul probei țintite (`scripturi/plan.py`), proba țintită E / C, `control_assert_diff`, «dupa» + haiku_1, R12, poarta unică, publicarea în doi timpi (migrarea Z3, rc 75).
- Deschise: C471, C472, C473, C474, C475; AC674 (conversia de producție, la operator); din loturile anterioare C424, C430, C437, C438, C455, C468. Următorul C liber: C476.
- Raport `~/lot_17_5_Z14_raport.md`, ZIP `~/lot_17_5_Z14.zip`.
## LOTUL 17.5-Z3 — 30 de poziții (SRL, asociație, declarații, cabinet) și N1, pe Z13 publicat (23f9f2d2)
- STARE (22.12.2026): OPRIT NEPUBLICAT înaintea primului commit de cod — C469 (AC862 câmpul opțional `nota-ong:cheltuieli_aferente`, AC869 cheia `nota-productie:legaturi`: FAPT_FISCAL_NECERUT în hook; intrările motivate cer `scripts/scan_formulare_operatiuni.py`, din afara listei permise).
- E = 23f9f2d2a5c6498905d217267cb0e4238bf53139. Ramura `lucru/lot17-5z3`: commitul opririi = baza oficială Z3 pe E (2.844 / 0) + pragurile (360c69e3…) + registrele; worktree `~/iconta_lot17_5z3`; codul necomis în stash-ul ramurii și în `~/dovezi_17_5_Z3/cod/` (`Z3_lucru.patch`, `Z3_noi.tgz`, `verificator_conformitate_C.log`, `lista_R11.json`).
- De reluat după decizia pe C469: aplicarea codului (stash ori patch + arhivă), primul commit după cron, `fixare_plasa_17_5_Z3.py --head HEAD` (rândul X06 din manifest), `publica_lot.py --verifica`, copia de test migrată prin canal, recepția modulelor, proba țintită, `control_assert_diff`, «inainte» pe E și «dupa» + haiku_1 pe C, R12, `confirma_receptia_17_5_Z3.sh inainte_poarta`, poarta unică.
- Deschise: C469; AC674 (conversia de producție, la operator); din loturile anterioare C424, C430, C437, C438, C455, C468. Următorul C liber: C470.
- Raport `~/lot_17_5_Z3_raport.md`, ZIP `~/lot_17_5_Z3.zip`, dosar `~/dovezi_17_5_Z3/`.

## LOTUL 17.5-Z13 — continuarea Z12 din b935a152 și candidatul eca88538 (30 de poziții: 29 de ecran și migrarea AC674), pe Z9 publicat (ade1a3ec)
- STARE (21.12.2026): poarta 1 VERDE pe C 9a3dcaa5d8e46b16bf5c87d2e4454cdaf8aa6151 (2.889 de teste; regresie 0; 42 / 562 / 28 / 7.312 s), o singură rulare; recepția pe C rc 0 (30 / 30; core 5 + 12, ecran 226 + 2) pe imaginea migrată înaintea porții; R12 migrat 0 / 0 / 0; «dupa» a.1 / a.2 / b.1 / b.2 trec, haiku_1 a.1 / a.2 / b.1 «corespunde», b.2 «nejudecabil». Publicarea prin `sh scripts/publica_lot.sh` până la 75 (AȘTEAPTĂ MIGRAREA); rezultatul efectiv în faza «publicare» a jurnalului.
- E = ade1a3ec532c79369523c712680ce9f7c97826f2. Ramura `lucru/lot17-5z13` (ff la b935a152 → eca88538 → C 9a3dcaa5: baza 2.844 / 0, pragurile 70d617eb…, pașii, «inainte» → registrele), worktree `~/iconta_lot17_5z13`; lanțul `~/lant_Z13/{E_inainte,R12,V}`; probele din checkout-uri exclusive în `/tmp/z13_proba`.
- AC674 pe copie (C): PostgreSQL 15 / 15, canal 13 / 13, conversie 31 de facturi în 28 de scheme, revenire identică cu inițialul, registre 11 / 11; inventarul de producție al operatorului: `~/.iconta/z12_inventar.env` (necitit în Git / raport / ZIP). Continuarea, numai de operator după acord și backup: `sh scripts/publica_lot.sh --confirma-migrare 17.5-Z13 <E>`.
- Deschise: C468; AC674 (conversia de producție); din loturile anterioare C424, C430, C437, C438, C455. Următorul C liber: C469.
- Raport `~/lot_17_5_Z13_raport.md`, ZIP `~/lot_17_5_Z13.zip`, dosar `~/dovezi_17_5_Z13/`.

## LOTUL 17.5-Z12 — reluarea Z11 din e4a34749 și candidatul ba7e117b (30 de poziții: 29 de ecran și migrarea AC674), pe Z9 publicat (ade1a3ec)
- STARE (21.12.2026): poarta 1 VERDE pe C 741a62126a44bc802fc317de21e17fb826eca99a (2.889 de teste; regresie 0; 42 / 574 / 27 / 7.334 s), o singură rulare; recepția pe C rc 0 (30 / 30; core 5 + 12, ecran 226 + 2) pe imaginea migrată înaintea porții; R12 migrat 0 / 0 / 0; «dupa» a.1 / a.2 / b.1 / b.2 trec, haiku_1 a.1 / a.2 / b.1 «corespunde», b.2 «nejudecabil». OPRIT NEPUBLICAT la publicare — C467: `publica_lot.py --verifica` refuză 11 fișiere ale predării Z11 (`docs/dovezi/17_5_Z11/…`, `scripts/praguri_17_5_Z11.txt`) aduse de fast-forward-ul cerut, absente din `fisiere_permise`. `publica_lot.sh` nepornit; fără migrare, fără backup, nimic împins.
- E = ade1a3ec532c79369523c712680ce9f7c97826f2. Ramura `lucru/lot17-5z12` (ff la e4a34749 → ba7e117b → C 741a6212: baza 2.844 / 0, pragurile 86384a98…, pașii, «inainte» → registrele), worktree `~/iconta_lot17_5z12`; lanțul `~/lant_Z12/{E_inainte,R12,V}`; probele din checkout-uri exclusive în `/tmp/z12_proba`.
- AC674 pe copie (C): PostgreSQL 15 / 15, canal 13 / 13, conversie 31 de facturi în 28 de scheme, revenire identică cu inițialul, registre 11 / 11; inventarul de producție al operatorului: `~/.iconta/z12_inventar.env` (necitit în Git / raport / ZIP).
- De reluat după completarea listei permise (`docs/dovezi/17_5_Z11/`, `scripts/praguri_17_5_Z11.txt`): același C 741a6212 (poarta verde), `confirma_receptia_17_5_Z12.sh inainte_publicare` cu D `~/dovezi_17_5_Z12/receptie/741a6212…/receptie-01`, backup, inventarul `~/.iconta/z12_inventar.env`, `publica_lot.sh` până la 75.
- Deschise: C467; AC674 (conversia de producție nepornită); din loturile anterioare C424, C430, C437, C438, C455. Următorul C liber: C468.
- Raport `~/lot_17_5_Z12_raport.md`, ZIP `~/lot_17_5_Z12.zip`, dosar `~/dovezi_17_5_Z12/`.

## LOTUL 17.5-Z10 — reluarea Z1 din dc520aec (30 de poziții: 29 de ecran și migrarea AC674), pe Z9 publicat (ade1a3ec)
- STARE (21.12.2026): OPRIT NEPUBLICAT înaintea porții — proba țintită pe C e8f08d97: 22 de regresii, toate prin deciziile lotului; C459 (17 noduri în 12 fișiere e2e din afara listei permise: fixturi fără județul clientului / butoane acum inactive), C460 (regresie de produs: motivul «Emite factură» la firma fără formă juridică), C461 (5 noduri în fișiere permise, de actualizat), C462 (noduri nefolosibile pe E). Recepția, R12, verificatorul independent și poarta nu s-au pornit. Nicio scriere pe producție.
- E = ade1a3ec532c79369523c712680ce9f7c97826f2. Ramura `lucru/lot17-5z10` (169445bf: preluarea 962bd3a8, baza 2.844 / 0, pragurile, pașii, «inainte» → e8f08d97: canalul AC674 → registrele opririi), worktree `~/iconta_lot17_5z10`; lanțul `~/lant_Z10/{E,E_curat,E_inainte,R12}`; dovezile în `~/dovezi_17_5_Z10/` (proba țintită: `proba/`, scripturile: `scripturi/`).
- De reluat după decizie pe C459 / C460 (autorizarea celor 12 fișiere de test sau altă decizie de produs pentru județ): reparația C460 în `emitere_ecran.js`, actualizarea C461, proba țintită numai pe nodurile reparației (martorul E `proba/<C>/E-direct/rezultat.json` rămâne valabil pe același E), apoi recepția pe imaginea migrată (`scripturi/receptie_8019.sh`), R12 (`r12_C.sh`, `r12_migrat.sh`), verificatorul (`verificare_C.sh`), poarta și publicarea în doi timpi (inventarul fixat al operatorului cerut la prima trecere).
- Deschise: C459, C460, C461, C462, C456–C458, AC674; din loturile anterioare C424, C430, C437, C438, C455. Următorul C liber: C463.
- Raport `~/lot_17_5_Z10_raport.md`, ZIP `~/lot_17_5_Z10.zip`, dosar `~/dovezi_17_5_Z10/`.

## LOTUL 17.5-Z1 — 30 de poziții (29 de ecran și migrarea AC674), pe Z9 publicat (ade1a3ec)
- STARE (20.12.2026): OPRIT NEPUBLICAT înaintea porții — C456 (AC786: textele de ajutor F219/F220/F226/F228/F245 cu nume interne de câmp, înghețate de R2, contra gărzii `test_ajutor_fara_termeni_tehnici`), C457 (AC776: D101G/D108/D120 complete din Date firmă la deschidere, testul cere «Generează» inactiv). Recepția ecranului pe arborele de lucru (8029 / 55433, K56_C): 218 / 226 la rularea completă, apoi AC782 7 / 7; roșii rămase numai cele 6 noduri AC776 (C457). Core Z1 5 / 5, AC674 12 / 12; e2e AC674 1 / 2 (b.2 cere copia migrată). Poarta, recepția oficială, verificatorul independent, R12 și publicarea nu s-au pornit. Fără migrare; nimic împins.
- E = ade1a3ec532c79369523c712680ce9f7c97826f2. Ramura `lucru/lot17-5z1`, worktree `~/iconta_lot17_5z1`; baza oficială a lotului pe E în `docs/dovezi/17_5_Z1/baza.json` (refolosibilă pe același E). Dosar `~/dovezi_17_5_Z1/` (scripturile mediului privat, JUnit-urile lucrului).
- De reluat după decizii: C456 și C457 (arhitectul), apoi canalul AC674 (adaptorul de inventar în `evalueaza`, conectorul `context_z1` din `ruleaza_declarata`, `core/test_canal_17_5_z1.py` cu cele 13 cazuri, repetiția pe copie și recepția pe imaginea migrată), proba țintită, recepția oficială, R12, verificatorul, poarta.
- Deschise: C456, C457, C458; din loturile anterioare C424, C430, C437, C438, C455. Următorul C liber: C459.
- Raport `~/lot_17_5_Z1_raport.md`, ZIP `~/lot_17_5_Z1.zip`.

## LOTUL 17.5-Z11 — reluarea Z10 din c605761c și candidatul 61d8b61d (30 de poziții: 29 de ecran și migrarea AC674), pe Z9 publicat (ade1a3ec)
- STARE (21.12.2026): OPRIT NEPUBLICAT înaintea recepției integrale, a R12, a verificatorului independent și a porții — C465: patru teste istorice din `frontend_test/e2e/e2e_lot13_ops.py` (în afara listei permise; def_544, def_524 ×2, def_541), verzi pe E, pică pe C prin decizia AC424 (refuzul serverului lângă câmp, zona formularului spune numai «corectează câmpul marcat»). Fără migrare; nimic împins.
- E = ade1a3ec532c79369523c712680ce9f7c97826f2. Ramura `lucru/lot17-5z11` (dc3109bd preluarea: baza 2.844 / 0, pragurile, pașii, «inainte» → C a930396d: C463 + C464 → registrele opririi), worktree `~/iconta_lot17_5z11`; lanțul `~/lant_Z11/{E_inainte,C0,R12,V}`.
- Proba țintită pe C a930396d: 0 regresii în cele 416 (după trei remăsurări de mediu, C466); AC674 pe copie: PostgreSQL 15 / 15, canal 13 / 13, conversie 31 / 28 scheme, revenire identică, registre 11 / 11.
- De reluat după decizia pe C465 (autorizarea lui `e2e_lot13_ops.py` pentru cele patru teste, refuzul citit la câmpul lui): commit corectiv, proba celor patru plus a cititorilor diferenței, recepția integrală pe imaginea migrată, R12, verificatorul independent, poarta, publicarea la 75. Baza Z11 rămâne valabilă pe același E.
- Deschise: C465, C466, C463 (reparată, neconfirmată), C456–C458, AC674; din loturile anterioare C424, C430, C437, C438, C455. Următorul C liber: C467.
- Raport `~/lot_17_5_Z11_raport.md`, ZIP `~/lot_17_5_Z11.zip`, dosar `~/dovezi_17_5_Z11/`.

## LOTUL 17.5-Z9 — 28 de poziții (cele 27 ale predării C3 Z8 și AC931), pe K65 publicat (1e14da99)
- STARE (20.12.2026): poarta 1 VERDE pe C 49e36ed808ceb9e94ece54ab7dfaeebddc040eae (2.886 de teste; regresie 0; 43 / 571 / 28 / 7.293 s), o singură rulare; recepția pe C rc 0 (28 / 28; 27 + 78 + 6 noduri) înaintea porții și reconfirmată înaintea publicării; «dupa» a.1 / a.2 trec, haiku_1 a.1 / a.2 «corespunde»; R12 0 / 0 / 0. Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = 1e14da99e1a7cc4b2f51e7c8e0aab430eceaef22. Ramura `lucru/lot17-5z9` (ff la C3 3f8c1da8 → C 49e36ed8: corecțiile C452–C454 și AC931 + praguri, bază, pași, «inainte» → registrele), worktree `~/iconta_lot17_5z9`; lanțul `~/lant_Z9/{E,E_curat,E_inainte,V,R12}`.
- Deschise: C455; din loturile anterioare C424, C430, C437, C438. Următorul C liber: C456.
- Raport `~/lot_17_5_Z9_raport.md`, ZIP `~/lot_17_5_Z9.zip`, dosar `~/dovezi_17_5_Z9/`.

## LOTUL 17.5-Z8 — continuarea lui 17.5-Z7 din lucrul comis 5bcaf89a (27 de poziții), pe K65 publicat (1e14da99)
- STARE (20.12.2026): OPRIT NEPUBLICAT după poarta 1 ROȘU pe C3 3f8c1da89a312ecf013f7c7950cb90881f69eb87 (2.886 de teste; regresie 162, nou_regresie 1). Cauze: C452 (160 de noduri `e2e_focus_17_5_S6`: numele firmei din bara «În lucru» intră în ciclul Tab al ferestrei, cum cere C445; testul fix cere ciclul închis în fereastră), C453 (x05: parcursul fix `docs/dovezi/16_8/parcurs_16_8.py` apasă «Continuă» la D104 fără «Da», AC446), C454 (AC818 din modulul ghidului cere `PROBE` în mediul porții), C436 (F12 h.15 la 603×590, nedeterminist: verde la reluarea izolată pe C3). Recepția pe C3 rc 0 (27 / 27; 27 + 78 noduri); proba țintită verde; R12 0 / 0 / 0; «dupa» a.1 / a.2 trec, haiku_1 a.1 / a.2 «corespunde». Fără migrare; nimic împins.
- E = 1e14da99e1a7cc4b2f51e7c8e0aab430eceaef22. Ramura `lucru/lot17-5z8` (5bcaf89a → C 95ed8223: revenirea C444, modulul de ecran 3ce73605, pragurile e042dd06, baza Z7 f9e3ff43, pașii, «inainte» pe E → C2 7dde1e6a: C450 → C3 3f8c1da8: C451 → registrele opririi), worktree `~/iconta_lot17_5z8`; lanțul `~/lant_Z8/{E,E_curat,E_inainte,V,R12}`; mediul de recepție privat 55433 / 8029.
- De reluat după decizie pe C452 (C445 tastatură contra S6) și autorizarea lui `docs/dovezi/16_8/parcurs_16_8.py` (C453), cu `PROBE` pentru C454: un commit corectiv distinct (C3 e oprit, AC197), proba țintită a diferenței, recepția (confirma_receptia), haiku_2 (a doua și ultima rundă, `runde_verificator_max: 2`), a doua rulare completă (ultima) cu `PROBE` exportat; baza Z8 rămâne valabilă pe același E.
- Deschise: C452, C453, C454; din loturile anterioare C424, C430, C436, C437, C438. Următorul C liber: C455.
- Raport `~/lot_17_5_Z8_raport.md`, ZIP `~/lot_17_5_Z8.zip`, dosar `~/dovezi_17_5_Z8/`.

## LOTUL 17.5-Z7 — continuarea lui 17.5-Z2 din lucrul comis 40668ea4 (27 de poziții), pe K65 publicat (1e14da99)
- STARE (19.12.2026): OPRIT NEPUBLICAT înaintea porții — C448: C444 aplicat după decizie (emailul secundar pe factura obișnuită) face roșu testul fix `e2e_pilot_17_5_F157.py` C164 (390×844 și 1366×768): cadrul alege «Emite chitanță» ca principal și îl scoate din antet. Recepția de ecran pe arborele de lucru 78 / 78 (8029, copia privată 55433); core neatins (27 / 27 pe predare, auditorul). Poarta, verificatorul independent și R12 nu s-au pornit. Fără migrare.
- E = 1e14da99e1a7cc4b2f51e7c8e0aab430eceaef22. Ramura `lucru/lot17-5z7` (40668ea4 → C1 252a3659: pragurile Z7 d4eb7e6a, baza Z2 preluată f9e3ff43 = docs/dovezi/17_5_Z7/baza.json, modulul de ecran corectat 4019f27c, pașii, «inainte» pe E → commitul lucrului C444 / C445 / C449 și al registrelor), worktree `~/iconta_lot17_5z7`; «inainte» din `~/lant_Z7/E_inainte`.
- De reluat după decizia pe C448: principalul facturii obișnuite emise (sau C164), apoi recepția completă, proba țintită, R12, verificatorul independent și o poartă pe același C; baza Z7 rămâne valabilă pe același E.
- Deschise: C448; din loturile anterioare C424, C430, C436, C437, C438. Următorul C liber: C450.
- Raport `~/lot_17_5_Z7_raport.md`, ZIP `~/lot_17_5_Z7.zip`, dosar `~/dovezi_17_5_Z7/`.

## LOTUL 17.5-Z2 — 27 de poziții (declarații, contabilitate, resturi de recepție), pe K65 publicat (1e14da99)
- STARE (19.12.2026): OPRIT NEPUBLICAT înaintea porții — recepția pe arborele final 22 / 27 rezolvate (core 27 / 27, ecran 70 / 78); cinci poziții blocate (C442 CSP în testul AC784, C443 AC792 cere fișiere din afara listei, C444 AC802 email contra F8 e.11, C445 bara «În lucru» sub fundalul ferestrelor, C446 AC812 fără administrator pe firma de probă, C447 AC785 răspunsuri întârziate). Poarta, verificatorul independent și publicarea nu s-au pornit. Fără migrare.
- E = 1e14da99e1a7cc4b2f51e7c8e0aab430eceaef22 (17.5-K65 publicat). Ramura `lucru/lot17-5z2`, worktree `~/iconta_lot17_5z2`; «inainte» din `~/lant_Z2/E_inainte`; dosar `~/dovezi_17_5_Z2/` (baza, recepția finală, diagnostice, scripturi); copia privată 55433, serverul 8029.
- Baza nativă Z2 pe E: `docs/dovezi/17_5_Z2/baza.json` (2.844 / 0, snapshot f16f7faf) — refolosibilă pentru un lot de corecție pe același E. «inainte»: a.1 trece, a.2 pică.
- Deschise: C424, C430, C436, C437, C438, C442–C447. Următorul C liber: C448.
- Raport `~/lot_17_5_Z2_raport.md`, ZIP `~/lot_17_5_Z2.zip`.

## LOTUL 17.5-K65 — continuarea lui 17.5-K64 (nouă poziții de produs), pe U757 publicat (f5968792)
- STARE (19.12.2026): poarta VERDE pe C 304682492af4add1a4d626a3c5be4df382ea0720 (2.899 de teste; regresie 0; 42 / 558 / 28 / 7.271 s), o singură rulare; recepția pe C rc 0 (9 / 9) înaintea porții; «dupa» a.1 / a.2 trec, haiku_1 a.1 «corespunde», a.2 «nejudecabil». Publicarea prin `sh scripts/publica_lot.sh`, fără migrare; rezultatul efectiv în faza «publicare» a jurnalului.
- E = f5968792bc135fb75f27f044c1b29204874b284e (17.5-U757 publicat). Ramura `lucru/lot17-5k65` (fast-forward la predarea K64 fbccf0bf, apoi C 304682492af4add1a4d626a3c5be4df382ea0720 + registrele), worktree `~/iconta_lot17_5k65`; lanțul `~/lant_K65/{E_inainte,RC,V}`; Postgres privat 55433 pentru recepție.
- Baza K65 = baza nativă K64 / K63 preluată (`docs/dovezi/17_5_K65/baza.json`, 04b90fbb…, 2.844 / 0, copia f16f7faf). «inainte» pe E: a.1 trece, a.2 pică; «dupa» și haiku_1 pe C.
- Recepția pe C rc 0 (D `~/dovezi_17_5_K65/receptie/receptie-304682492af4add1a4d626a3c5be4df382ea0720-TR9JKOD5`): 22 / 22, 55 / 55, 9 / 9.
- Deschise: C424, C430, C436, C437, C438. Următorul C liber: C442.
- Raport `~/lot_17_5_K65_raport.md`, ZIP `~/lot_17_5_K65.zip`, dosar `~/dovezi_17_5_K65/`.


## LOTUL 17.5-K64 — nouă poziții de produs (continuarea lui 17.5-K63), pe U757 publicat (f5968792)
- STARE (19.12.2026, 12:18): OPRIT NEPUBLICAT la publicare — `publica_lot.py` STOP «pragurile s-au modificat după pornire» (C441: rândul «pornire» are pragurile pachetului fără `plasa_modificabile`, pe care poarta le cere în ramură); nimic împins, main / producția la f5968792. Înainte: poarta 1 VERDE pe C3 2a86dd0f345a511a951fb11d60f04d96102f5630 (2.899 de teste; regresie 0, invalid 0, infra 0, noi verzi 55; 43 / 553 / 27 / 7.281 s); recepția pe C3 rc 0; de reluat: o nouă pornire cu pragurile montate (`scripts/praguri_17_5_K64.txt` de pe ramură), apoi poarta pe același produs și publicarea; fără migrare.
- E = f5968792bc135fb75f27f044c1b29204874b284e (17.5-U757 publicat). Ramura `lucru/lot17-5k64` (C 75d6f226 → C2 1c1d402a → C3 2a86dd0f + registrele), worktree `~/iconta_lot17_5k64`; lanțul `~/lant_K64/{E_curat,E_receptie,E_inainte,C,RC,V,R12}`; Postgres privat 55433 (copia de lucru, recepția, core).
- Baza K64 = baza nativă K63 (`docs/dovezi/17_5_K64/baza.json`, 04b90fbb…, 2.844 / 0, copia f16f7faf). «inainte» pe E: a.1 trece, a.2 pică; «dupa» și haiku pe C3.
- Proba țintită: E 1.825 noduri, 90 roșii (`~/dovezi_17_5_K64/ghid_K64_C437/rosii_E_17_5_K64.txt`); C seria 1: regresie F12 h.15 (C436, nedeterministă); C2: regresie c182 (C440); C3 incremental: «fără regresii pe C» (37 roșii, toate și pe E). Recepția pe C3 rc 0 (D `~/dovezi_17_5_K64/receptie/receptie-2a86dd0f…-TJrJRi08`). R12 pe C3: 1 / 0 / 0 (Stocuri F1 603×590, C381), DS cap. 2 TRECE 327 / 327, calibrarea 18 ATINS.
- Deschise: C424, C430, C436, C437, C438, C441. Următorul C liber: C442.
- Raport `~/lot_17_5_K64_raport.md`, ZIP `~/lot_17_5_K64.zip`, dosar `~/dovezi_17_5_K64/`.

## LOTUL 17.5-K63 — nouă poziții de produs (continuarea lui 17.5-K62), pe U757 publicat (f5968792)
- STARE (18.12.2026, ~19:4x): OPRIT NEPUBLICAT după proba țintită pe C 5cf85995ce8580c6fbfe4a9ba482c67fe4e5f356: 7 regresii (C432–C436); C432 (`FILTRE_DS` pentru `rf-perioada`) și C435 (`harta_bara_jos.txt` pentru «Hotărâri AGA») cer fișiere în afara listei permise. Recepția pe C: core 22 / 22, ecran 55 / 55, `verifica_receptie_completa.py` rc 0. Verificatorul independent și poarta nu s-au pornit. Fără migrare.
- E = f5968792bc135fb75f27f044c1b29204874b284e (17.5-U757 publicat). Ramura `lucru/lot17-5k63` (C 5cf85995 + commitul reparațiilor C433 / C434 și al registrelor), worktree `~/iconta_lot17_5k63`; lanțul `~/lant_K63/{E,C,R12,baza-K63.*}`; Postgres privat 55432 / 55433.
- Baza nativă K63 pe E: `docs/dovezi/17_5_K63/baza.json` (2.844 / 0; 59,7 / 732,8 / 75,3 / 8.345,5 s, copia f16f7faf). «inainte» pe E: a.1 trece, a.2 pică. R12 pe C: 0 / 0 / 0 (refuz DS cap. 2 = C432).
- Proba țintită: E 1.811 noduri, 396 roșii (318 = C431); C: core 15 roșii (toate și pe E), plasa 6, e2e 22; regresii: D, O, bara de jos, S6 regfiscal, S7 aj, F12 h.15, K60 AC831 (`~/dovezi_17_5_K63/impact/`).
- Deschise: C424, C425, C430, C431, C432, C435, C436. Următorul C liber: C437.
- Raport `~/lot_17_5_K63_raport.md`, ZIP `~/lot_17_5_K63.zip`, dosar `~/dovezi_17_5_K63/`.

## LOTUL 17.5-U757 — 27 de poziții de unelte și metodă, pe G4 publicat (c3640454)
- STARE (18.12.2026, ~03:1x): poarta 2 VERDE pe C4 ef3092ae8a38d0649a531fcf6a9b7abfc92bb571 (3.070 de teste; regresie 0; 40 / 556 / 28 / 7.243 s); poarta 1 pe C3 833c71aa ROȘU numai «invalid» 3. Publicarea prin publicatorul de pe E (`sh ~/backup_17_5_U757/scripts/publica_lot.sh`), fără migrare.
- Pozițiile lucrate pe ramura `lucru/lot17-5u757`, worktree `~/iconta_lot17_5u757`; baza nativă U757 pe E; impactul pe E în `~/lant_U757/E` (Postgres privat 55432, copia f16f7faf); dovezile în `docs/dovezi/17_5_U757/` și `~/dovezi_17_5_U757/`.
- Rezolvate: AC700, AC669, AC679, AC696, AC820, AC821, AC822. Parțiale peste prag: AC709, AC710, AC683, AC684, AC670, AC678, AC665, AC667, AC668, AC673, AC675, AC676, AC689, AC691, AC692, AC701. Sub prag / neîncepute: AC819, AC699, AC823, AC887 (motivele la DEFICIENTE «Lotul 17.5-U757»).
- Activări după publicare: AC700 (verdictul pe ambele destinații) e opozabil de la lotul următor; U757 însuși se publică prin publicatorul de pe E (`~/backup_17_5_U757/scripts/publica_lot.sh`).
- Deschise: C416 (sub-invalidare supervizor_cache / firma_rezumat), C417, C418, C419 (inventarul de impact vs martorii XFAIL). Următorul C liber: C420.
- Raport `~/lot_17_5_U757_raport.md`, ZIP `~/lot_17_5_U757.zip`, dosar `~/dovezi_17_5_U757/` (impact E / C, e2e nativ, ghid, scripturi).

## LOTUL 17.5-G4 — continuarea lui 17.5-G1 pe C2 4fb49689 (C414, C411), pe K61 publicat (ef3c060d)
- STARE (17.12.2026, ~18:2x): poarta 1 pe C 7ebcf80de4ebb778f19dbb1d65e30c03d6214a1d ROȘU numai pe S8 b.8 (C415, nedeterminist, în afara deltei) → rezerva punctuală AC753: VERDE consolidat (2.893 de teste; 42 / 550 / 27 / 7.259 s). Proba de impact: E 7 roșii, C2 4, C 0 (17 noduri, aserțiuni proprii); recepția e2e G1 pe C 13 / 13; «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». Fără migrare; publicarea prin `publica_lot.sh`.
- E = ef3c060d (17.5-K61 publicat). Ramura `lucru/lot17-5g4`, worktree `~/iconta_lot17_5g4`; lanțul `~/lant_G4/{E,C2}` (martorul G1 numai în arborele E, neversionat). Baza nativă G4 pe E: `docs/dovezi/17_5_G4/baza.json` (2.843 / 0; copia f16f7faf).
- Rămân deschise: AC688, AC690 (C413), AC642, AC640, AC662 [EXTERN]; AC655 amânată prin decizie; C401, C402, C405, C406, C407, C408, C409, C410, C412, C413, C415. Următorul C liber: C416.
- Raport `~/lot_17_5_G4_raport.md`, ZIP `~/lot_17_5_G4.zip`, dosar `~/dovezi_17_5_G4/` (probele E / C2 / C, recepția, amprentele C2 / C).

## LOTUL 17.5-G1 — stat de plată, facturi și ecrane de produs (18 poziții active, AC655 condiționată), pe K61 publicat (ef3c060d)
- STARE (17.12.2026, ~11:5x): OPRIT NEPUBLICAT după poarta 1 ROȘU pe C2 4fb4968990795cf160f9c871a3fd5d02fa1118a7 (2.893 de teste; regresie 0; nou_regresie 4 = C411, invalid 3 = C414; 43 / 565 / 7.257 s, plasa verde). C = 450afc34 (prima candidatură; proba țintită: 8 regresii e2e, reparate în C2). Reparația cere C3 și a treia rundă Haiku, peste `runde_verificator_max: 2`; o rulare completă rămâne. «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». Recepția C: modulele arhitectului core 11 / 11, e2e 13 / 13. Proba țintită (pct. 8) pe C2: «fără regresii pe C» (626 de noduri, 23 roșii). R12 pe C2: 1 / 0 / 0 (C381), calibrarea 18 / 18 ATINS. Fără migrare.
- E = ef3c060d (17.5-K61 publicat). Ramura `lucru/lot17-5g1` (la C2), registrele opririi pe `lucru/lot17-5g1-oprire`, worktree `~/iconta_lot17_5g1`; lanțul `~/lant_G1/{E,C}` (modulele arhitectului numai în arborele E, neversionate).
- Baza nativă pe E: `docs/dovezi/17_5_G1/baza.json` (2.843 / 0; 41,8 / 570 / 7.380 s, copia f16f7faf). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (neatinsă). R12: profilul `~/.iconta/test_K58_R12.env`.
- Proba țintită: martorul E în `~/dovezi_17_5_G1/impact/ef3c060d…/impact_E/` (626 de noduri, 47 roșii; lista în `~/ghid_incoming/rosii_E_17_5_G1.txt`), C în `~/dovezi_17_5_G1/C/receptie/impact/`; grupul e2e numai prin învelișul `~/dovezi_17_5_G1/scripturi/impact_e2e_invelis.py` (C408, C409).
- Rămân deschise: AC688 (REZOLVAT cere inventarul 159 / 44), AC690 (R99, C413), AC642 (validarea Google), AC640 (livrarea, operatorul), AC662 (SPV real, operatorul); AC655 amânată prin decizie; C401, C402, C405, C406, C407 (din K61); C408–C414. Următorul C liber: C415.
- Raport `~/lot_17_5_G1_raport.md`, ZIP `~/lot_17_5_G1.zip`, dosar `~/dovezi_17_5_G1/` (recepția E / C, probele, proba țintită, R12).

## LOTUL 17.5-K61 — AC856 (CIM din 30.11, alegerea contabilului) și AC885 (TVA în trimestrul înregistrării), pe A5 publicat (d99aaa9a); corecția 1 (criteriul probei țintite)
- STARE (17.12.2026, ~01:3x): poarta 1 VERDE pe C 77882cee0f4ef13146ce51222dd5598898b7f4af (2.870 teste; regresie 0; noi verzi 27; 40 / 554 / 7.275 s). Proba țintită după corecția 1: niciun nod roșu pe C și verde pe E («fără regresie», tabelul în docs/dovezi/17_5_K61/registre_17_5_K61.md). «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». R12 pe C: 1 / 0 / 0 (Stocuri F1, C381, ca A5). Publicarea prin `publica_lot.sh`, fără migrare.
- E = d99aaa9a (17.5-A5 publicat). Ramura `lucru/lot17-5k61`, worktree `~/iconta_lot17_5k61`; commitul registrelor de la oprire (cu dovezile recepției și ale probei țintite) păstrat pe `lucru/lot17-5k61-oprire`; lanțul `~/lant_K61/{E,C,W,R12}` (R12 = copia de măsurare, commit detașat 9ec3c8c6, nepublicat).
- Baza nativă pe E: `docs/dovezi/17_5_K61/baza.json` (2.843 / 0; 40 / 578 / 7.331 s, copia f16f7faf). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (neatinsă). R12: profilul `~/.iconta/test_K58_R12.env`.
- Rămân deschise, la arhitect: C401, C402, C403 (a 11-a referință, «Confirmă alegerea»), C405, C406, C407. Următorul C liber: C408.
- Raport `~/lot_17_5_K61_raport.md`, ZIP `~/lot_17_5_K61.zip`, dosar `~/dovezi_17_5_K61/` (raportul opririi: raport_oprire_16_12.md; R12 în `R12/`).

## LOTUL 17.5-K60 — 13 poziții (sesizările cabinetului AC831–AC834, AC837, AC838, AC856; dosarele 2 / 6 / 7: AC841–AC844, AC858, AC866), pe A4 publicat (71fea222)
- STARE (16.12.2026, ~07:0x): poarta 2 VERDE pe C2 f808584d0bb9f55929524d0e354266739b9105e4 (2.859 teste; regresie 0; 39 / 540 / 7.209 s); poarta 1 pe C c47edde0 ROȘU (e2e_pilot_luna::test_pilot_29_balanta — celula contului 4111, AC834). «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». Recepția C: core 16 / 16, Chromium 22 / 23. R12: 1 / 0 / 0 (C381, ca A4). Publicarea prin `publica_lot.sh`, fără migrare.
- E = 71fea222 (17.5-A4 publicat). Ramura `lucru/lot17-5k60`, worktree `~/iconta_lot17_5k60`; lanțul `~/lant_K60/E` (testele arhitectului numai în arbore, necomise).
- Baza nativă pe E: `docs/dovezi/17_5_K60/baza.json` (2.843 / 0, copia f16f7faf). «inainte» pe E: a.1 trece, a.2 pică. Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (neatinsă).
- Validatorul D112 J27.0.8 (oficial, 03.11.2026) e instalat separat în `~/duk_K60/dist` (K60_DUK_DIST); `~/duk` și manifestul nu s-au atins — instalarea în `~/duk` + `anaf_surse/duk_instalat.json` rămân ale operatorului.
- Rămân deschise: AC856 (încadrarea CIM-ului din 30.11, a cabinetului, termen 21.12.2026), AC842 la micro (C388), AC844 (DDL, C389); C386–C390. Următorul C liber: C391.
- Raport `~/lot_17_5_K60_raport.md`, ZIP `~/lot_17_5_K60.zip`, dosar `~/dovezi_17_5_K60/` (recepția E / C, dosarul 2 E / P / C, DUK, probele).

## LOTUL 17.5-A4 — 32 de poziții (operațiuni, declarații, salarii, cabinet, lansare), pe K59 publicat (c367a62a)
- STARE (15.12.2026, ~22:3x): poarta 2 VERDE pe C 58ba6525fe538a61164cd9d619cf24e89cfda4b0 (2.849 teste; regresie 0; 40 / 554 / 7.214 s); poarta 1 pe C2 1b87daa9 ROȘU (bara_jos H BB4, cabinet M a.15, F12 h.2; invalid test_AC711_garda_istorica). «dupa» a.1 / a.2: trec; haiku_1: «corespunde» / «corespunde». Publicarea prin `publica_lot.sh`, fără migrare.
- E = c367a62a (17.5-K59 publicat). Ramura `lucru/lot17-5a4`, worktree `~/iconta_lot17_5a4`; lanțul `~/lant_A4/E` («inainte»), `~/lant_A4/R12` (măsurarea R12 cu registrul corectat local, commit de măsurare 11116a9d, nepublicat).
- Baza nativă pe E: `docs/dovezi/17_5_A4/baza.json` (2.843 / 1: S8 b.8, nenumerotat). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (f16f7faf…, neatinsă). R12: profilul `~/.iconta/test_K58_R12.env`.
- Testele arhitectului: `frontend_test/e2e/e2e_receptie_17_5_A4.py` în depozit (în afara plasei); `core/test_regresii_17_5_A4.py` probă externă (`~/dovezi_17_5_A4/test_regresii_17_5_A4.py`, identic): în poartă ar fi «invalid» (test_AC711 fără aserțiuni proprii).
- Rămân deschise: AC511, AC426, AC429, AC612, AC720, AC656, AC657, AC659, AC660, AC661, AC738 (parțiale, motivul la DEFICIENTE «Lotul 17.5-A4»); C382–C385. Următorul C liber: C386.
- Pași ai operatorului: revizuirea juridică (AC656 / AC657), exercițiile (AC659 / AC660), măsurarea F202 (AC661), nginx (AC738) — fiecare cu tabelul de consemnare din docs/lansare/.
- Raport `~/lot_17_5_A4_raport.md`, ZIP `~/lot_17_5_A4.zip`, dosar `~/dovezi_17_5_A4/` (recepția pe 32 de rânduri: `receptie/C/`).

## LOTUL 17.5-K59 — 21 de poziții (declarații, operațiuni, stocuri), pe U756 publicat (4123b1f3)
- STARE (15.12.2026, ~13:xx): poarta 2 VERDE pe C 16e8138759bb0548ec15c8139bb00b515abeff31 (2.843 teste; regresie 0; 39 / 539 / 7.184 s); poarta 1 pe C2 3201f9b7 ROȘU (Q2, Q4, F7, F12), reluarea pe C curată. «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». Publicarea prin `publica_lot.sh`, fără migrare.
- E = 4123b1f3 (17.5-U756 publicat). Ramura `lucru/lot17-5k59`, worktree `~/iconta_lot17_5k59`; lanțul `~/lant_K59/{E,C}` (testele externe ale arhitectului numai în arborele C).
- Baza nativă pe E: `docs/dovezi/17_5_K59/baza.json` (2.843 / 0, copia f16f7faf). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (neatinsă). R12: profilul `~/.iconta/test_K58_R12.env`.
- Rămân deschise: AC447, AC432, AC444, AC446, AC789, AC792, AC797, AC802 (parțiale, motivul la DEFICIENTE «Lotul 17.5-K59»), C374–C378, C380, C381 (R12: cardul stocului tăiat la 603×590 pe firma cu două conturi de stoc). Următorul C liber: C382.
- Raport `~/lot_17_5_K59_raport.md`, ZIP `~/lot_17_5_K59.zip`, dosar `~/dovezi_17_5_K59/`.

## LOTUL 17.5-U756 — zece poziții de unelte, pe K58 publicat (cfb0f6f9)
- STARE (15.12.2026, ~02:xx): poarta 1 VERDE pe C2 bca4908ed2b0877006643de754870db9d57e85c6 (2.985 teste; regresie 0, nou_regresie 0, infra 0, noi verzi 144; 74 / 746 / 7.348 s). Închise: AC756, AC810, AC759, AC753, AC705, AC707, AC708, AC758; NEÎNCEPUTE: AC709, AC710. Publicarea prin `publica_lot.sh`, fără migrare.
- E = cfb0f6f9 (17.5-K58 publicat). Ramura `lucru/lot17-5u756`, worktree `~/iconta_lot17_5u756`; lanțul `~/lant_U756/{E,C}`. C 093402ea (fără poartă) → C2 bca4908e (AC758: scoaterea schemelor pe tranzacții, după R12).
- Baza nativă pe E: `docs/dovezi/17_5_U756/baza.json` (2.841 / 0, snapshot f16f7faf). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_K56_C` (f16f7faf…, neatins).
- Activările ulterioare publicării (le consemnează arhitectul la lotul următor): AC759 (semnalul anterior arhivat la 75), AC753 (`poarta_lot.sh --reluare-punctuala`). Instalarea de operator: AC708 (unitățile systemd), opțional lansatorul AC707 (`docs/dovezi/17_5_U756/INSTALARE.md`).
- Deschise: C367 (13 SELECT * pe traseele GARZI cat.2, lot de produs), C369, C370, C371, C372, C373; AC709, AC710. Următorul C liber: C374.
- Raport `~/lot_17_5_U756_raport.md`, ZIP `~/lot_17_5_U756.zip`, dosar `~/dovezi_17_5_U756/` (probele E / C în `probe/`, R12 în `R12/`).

## LOTUL 17.5-K58 — continuarea K57 de la fdd43201 (20 de poziții, migrarea K56), pe L23 publicat (29cf5e7a)
- STARE (14.12.2026, ~20:2x): poarta 1 VERDE pe C 71b48f2b48f3b9d94fe28bba56acff51d8b6e790 (2.908 teste; regresie 0, nou_regresie 0, infra 0; 38 / 579 / 7.171 s). «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». R12 pe C: 109 × 3, 0 tăieturi, storno F1 deschis × 3; refuzul DS cap. 2 numai pe «Detaliu factură F1» (`fd-n-judet`), preexistent. Publicarea prin `publica_lot.sh` până la «AȘTEAPTĂ MIGRAREA» (75); backupul verificat, `ruleaza --productie` și `--confirma-migrare` pe aceeași operație sunt ale operatorului și ale lui Costin.
- E = 29cf5e7a (17.5-L23 publicat). Ramura `lucru/lot17-5k56`, worktree `~/iconta_lot17_5k56`; lanțul E: `~/lant_K58/E` (modulul REAL K56 numai în index).
- P6 28981143 = vârful K57 fdd43201 + cele șase patch-uri ale fișei + dosarul K58 (baza K57 octet cu octet, 2.841 / 0; declarația migrării; oracolul; «inainte» pe E: a.1 trece, a.2 pică) + pragurile. C 71b48f2b = P6 + dovezile calificării pauzei 75 și ale probelor de la pct. 5.
- Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_L22` (b5e1def9…, neatins), readusă după fiecare probă prin `revenire_K56.sql` + restaurarea nativă. Copia migrată a porții: `~/.iconta/test_K57_C.env` → `~/snapshot_17_5_K56_C` (f16f7faf…). Copia R12 a lotului: `~/.iconta/test_K58_R12.env` → `~/snapshot_17_5_K58_R12` (3ae49118…, din L22_R12b 7a1c2cbb… + migrarea K56).
- Rămân deschise: subcazurile din contract (AC783 fereastra, AC790 ajutorul / programul / CNP, AC798 Bancă, AC799 ecranele HG și plata, AC800 data balanței, AC803 D394 după D390), cele 37 de transferuri și C348 (pe 17_5_A5). Următorul C liber: C367.
- Raport `~/lot_17_5_K58_raport.md`, ZIP `~/lot_17_5_K58.zip`, dosar `~/dovezi_17_5_K58/`.

## LOTUL 17.5-K57 — continuarea K56 (55 de poziții și C348, cu migrare), pe L23 publicat (29cf5e7a): OPRIT NEPUBLICAT (C365)
- STARE (14.12.2026, 11:3x): oprit nepublicat după poarta 2 (ROȘU, OPRIT „a doua regresie de lot nouă”) pe C2 0559b2cfbbcce009558eee03e309186807d95e34. Nicio rulare completă rămasă în K57 (2 / 2). Oprirea de fond: C365 — testul arhitectului test_ac804 nu poate trece (cursul simulat din 17.11 face reevaluarea obligatorie); C366 — două teste ANAF vii din test_scrieri_pana_in_declaratie.
- E = 29cf5e7a. Ramura `lucru/lot17-5k56`, worktree `~/iconta_lot17_5k56`; P4 0db3b43c (patch-urile fișei, declarația K57, baza K56 preluată 2.841 / 0, «inainte» K57 pe E: a.1 trece, a.2 pică), P5 f89df1f1, C c939bb9b (poarta 1 ROȘU), C2 0559b2cf (poarta 2 ROȘU / OPRIT).
- Poarta pe copia migrată: `BAZA_TEST_ENV=~/.iconta/test_K57_C.env` (`BAZA_TEST_DIR=~/snapshot_17_5_K56_C`, f16f7faf…). La oprire iconta_test e readusă la snapshotul aprobat b5e1def9 (revenire_K56.sql + restaurarea nativă; martorii identici, `~/dovezi_17_5_K57/restaurare_finala/`).
- De făcut în lotul următor: corecția test_ac804 (C365), soarta celor două teste ANAF (C366), pasul de reblocare din pilot_39 (caseta AC804), apoi pozițiile neîncepute (lista în DEFICIENTE, lotul 17.5-K57). Următorul C liber: C367.
- Raport `~/lot_17_5_K57_raport.md`, ZIP `~/lot_17_5_K57.zip`, dosar `~/dovezi_17_5_K57/`.

## LOTUL 17.5-K56 — dosarul firmei la închiderea lunii, pe L23 publicat (29cf5e7a): OPRIT NEPUBLICAT (C362, perimetrul ecranelor)
- STARE (14.12.2026): oprit nepublicat după pct. 2. Migrarea (AC793 / AC794 / AC796) gata și probată pe copie (aplicare, reaplicare, concurență, revenire: VERZI; calificarea pauzei 75: «asteapta_migrare» înainte, structura la șablon după). Motivul opririi: C362 — 18 din cele 26 de fișiere statice din `fisiere_permise` au importatori (jetonul `?v=`, IMPORT_VERSIUNE) în afara listei; lista: `docs/dovezi/17_5_K56/importatori_lipsa.txt`.
- E = 29cf5e7a. Ramura `lucru/lot17-5k56`, worktree `~/iconta_lot17_5k56`; P1 9d10bbdd (migrarea, probele, oracolul, «inainte» pe E: a.1 trece, a.2 pică), P2 = lucrul de produs de până la oprire (AC793, AC794, AC788, AC795, patch-urile AC805 / AC806 / AC807 / AC783 / AC794 numerar). Lanțul `~/lant_K56/E`.
- Copia C migrată: `~/snapshot_17_5_K56_C/iconta_test.dump` (f16f7faf…; registrul fără cele 4 migrări vechi, C364). Snapshotul aprobat neschimbat (b5e1def9). Postgres privat de lucru: scratchpad, port 55432 (oprit la sfârșit).
- Baza nativă pe E: `docs/dovezi/17_5_K56/baza.json` (2.841 teste, 0 picate; 63 / 570 / 7.232 s, 02:23–04:38) — refolosibilă de lotul care reia K56 cu același E. La oprire iconta_test e readusă la snapshotul aprobat (martorii identici cu cei de dinaintea migrării, `~/dovezi_17_5_K56/restaurare_finala/`).
- Următorul C liber: C365. Raport `~/lot_17_5_K56_raport.md`, dosar `~/dovezi_17_5_K56/`.

## LOTUL 17.5-L23 — lista unică și jurnalul după L22, pe K55 publicat (a53740e1)
- STARE (14.12.2026, ~01:xx): poarta 2 VERDE pe C 8f638d15a5ce209d91ddaf1bb0fca5bb7b3c1d99 (2.851 de teste, 0 regresii; 45 / 535 / 7.153 s); poarta 1 pe C3 c1e15d50 ROȘU (e2e_pilot_x06 a.12 / e.7: scurtăturile AC433 numărate ca carduri, reparat în C4). «dupa» a.1 / a.2 trec; haiku_1 a.1 «corespunde», a.2 nejudecabil automat (interval_px). Publicarea prin `publica_lot.sh`, fără migrare.
- E = a53740e1 (17.5-K55 publicat). Ramura `lucru/lot17-5l23`, worktree `~/iconta_lot17_5l23`; lanțul `~/lant_L23/{E,C}` (modulele externe numai în index).
- Baza nativă pe E: `docs/dovezi/17_5_L23/baza.json` (2.841 / 1: `e2e_fundatie_17_5_F8` e.12, numerotat R038 / C361). «inainte» pe E: a.1 trece, a.2 pică (44 px).
- C = c1e15d50 (C3; C1 003467d5, C2 c5df17ad). Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_L22` (b5e1def9…, neatins).
- Rămân deschise: AC420, AC421, AC422, AC423, AC424 (decizie DS 440), AC425, AC426, AC429, AC430 (decizie), AC431, AC435, AC450, AC452, AC453 (destinațiile), AC770 (comunicarea perioadei), C353 (restul AC457); C348 pe 17.5-K56. Următorul C liber: C362.
- Raport `~/lot_17_5_L23_raport.md`, ZIP `~/lot_17_5_L23.zip`, dosar `~/dovezi_17_5_L23/`.

## LOTUL 17.5-K55 — publicarea lucrării K54 (C54 d57a372b) după refacerea oracolului și a verificării independente, pe L22 publicat (39189ac9)
- STARE (13.12.2026, ~15:xx): poarta 1 VERDE pe C55 1cef46f7d4f9ad42be37bb55ea31c121a6fa79cb (2.891 de teste, 0 regresii; 39 / 534 / 7.145 s). «dupa» a.1 / a.2 trec; haiku_1 a.1 / a.2 «corespunde». R12 pe C55: 0 tăieturi × 3, storno F1 deschis × 3; refuzul DS cap. 2 «Detaliu factură F1» preexistent. Publicarea prin `publica_lot.sh`, fără migrare.
- E = 39189ac9 (17.5-L22 publicat). Ramura `lucru/lot17-5k54` (aceeași cu K54), worktree `~/iconta_lot17_5k54`; worktree-ul E pentru «inainte»: `~/lant_K55/E`.
- C55 = HEAD-ul K54 83c6c12b + `docs/dovezi/17_5_K55/` (baza K54 octet cu octet, 2.793 / 0; oracolul și parcursul arhitectului; fișa oracolului; «inainte» pe E: a.1 trece, a.2 pică) + `scripts/praguri_17_5_K55.txt`. Produsul, testele și manifestul plasei = C54.
- Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_L22` (b5e1def9…); copia matricei R12: `~/.iconta/test_L22_R12b.env` → `~/snapshot_17_5_L22_R12b` (7a1c2cbb…).
- Transferate pe 17.5-K56: AC428, AC432, AC438, AC439, AC440, AC443–AC449, AC451 a) c), AC540, AC538 (5121.02), AC541, AC542, AC521, notele-limită AC442, restul AC459, AC773 (C360), AC774 (C359). Următorul C liber: C361.
- Raport `~/lot_17_5_K55_raport.md`, ZIP `~/lot_17_5_K55.zip`, dosar `~/dovezi_17_5_K55/`.

## LOTUL 17.5-K54 — 32 de poziții deschise după K53 și C344, pe L22 publicat (39189ac9)
- STARE (13.12.2026, 09:5x): OPRIT NEPUBLICAT după poarta 2 VERDE pe C d57a372b49881f8e80fe315f243e48547b955770 (2.891 de teste, 0 regresii; 37 / 517 / 7.158 s): `publica_lot.py --verifica` dă STOP pe verificatorul independent — haiku_1 «neefectuată» (lansatorului i s-a dat `docs/dovezi/17_5_K54/pasi.txt`, fără descrieri; lecția C9) și haiku_2 «dezacord oracol–verificator» pe a.1 (reperul «Suport în banda cabinetului»: ambele instanțe «nu corespunde»); a.2 (AC436) «corespunde». Poarta 1 pe C1 9d3a2a00 ROȘU (e.5 din `e2e_ferestre_17_5_Q5.py` vs AC537, actualizat). Nicio altă rulare completă permisă (2 / 2). «dupa» a.1 / a.2 trec. R12 pe C: 109 / 109 × 3, 0 tăieturi, storno F1 deschis × 3 (C344 închisă); REFUZ numai pe DS cap. 2 «Detaliu factură F1» (`fd-n-judet`), identic în R12 L22.
- E = 39189ac9 (17.5-L22 publicat, migrarea confirmată). Ramura `lucru/lot17-5k54`, worktree `~/iconta_lot17_5k54`; lanțul E pentru probe: `~/lant_K54/E` (modulele de probă numai în index).
- Baza nativă pe E: `docs/dovezi/17_5_K54/baza.json` (2.793 / 0). «inainte» pe E: a.1 trece, a.2 pică. Copia de test: `~/.iconta/test.env` → `~/snapshot_17_5_L22` (b5e1def9…, neatins).
- C = d57a372b (C2; C1 9d3a2a00 = poarta 1 roșie) (produsul, probele E / C, pragurile, oracolul, parcursul și baza). Pre-poarta a–c: 3 încercări (dosarul `~/dovezi_17_5_K54/prepoarta/`), c) cu 11 teste roșii identic pe E în module vechi din afara listei (C360).
- Reparate în cod (probe E / C în raport): AC713, AC436 (căutarea celor 18), AC531, AC532, AC533, AC534, AC536, AC537, AC538, AC541, AC542, AC543, AC521 (geometria), AC451 d), C344. Martori verzi pe E și C: AC513, AC715, AC459, AC441 / AC442.
- Deschise: AC428, AC432, AC439, AC443, AC444 (D104 / D216 pe ecran), AC445, AC446, AC447, AC448 (cronometrarea), AC449 b), AC451 a) c), AC540 (NEPROBAT), C322 / AC715, C333, C345–C349, C352, C353, C355, C356, C358, C359, C360. Următorul C liber: C361.
- Raport `~/lot_17_5_K54_raport.md`, ZIP `~/lot_17_5_K54.zip`, dosar `~/dovezi_17_5_K54/`.

## LOTUL 17.5-L22 — continuarea lui 17.5-L2 (C350), de la HEAD 1fb3a36b, pe K53 publicat, cu migrarea core/migrare_17_5_l2.py
- STARE (12.12.2026, 17:2x): poarta 2 VERDE pe C 6337120e678c2ffbb73e3402113bdc25472e23c7 (2.835 de teste, 0 regresii; 39 / 525 / 6.759 s); poarta 1 pe 52642ec4 ROȘU (f072 / AC437, h.15 / C357, reparate în teste). «dupa» a.1 / a.2 trec, haiku_1 2 / 2 «corespunde». R12: 0 tăieturi × 3, storno F1 nedeschis × 3 (C344). Publicarea prin `publica_lot.sh` până la «AȘTEAPTĂ MIGRAREA» (75); pașii de producție (backup verificat, `ruleaza --productie`, `--confirma-migrare` pe aceeași operație) sunt ai operatorului și ai lui Costin. La un refuz terminal nepublicat: REVENIRE.md numai pe copie (`docs/dovezi/17_5_L22/revenire_S8.sh`).
- E = fb860fd4 (17.5-K53 publicat). Ramura `lucru/lot17-5l2` (aceeași cu L2), worktree `~/iconta_lot17_5l2`; lanțul `~/lant_L22/{E,P,C}` (modulele externe numai în index).
- C = 52642ec4 (C354 + AC757 / 808 + dosarul docs/dovezi/17_5_L22 + pragurile L22). Baza: `docs/dovezi/17_5_L22/baza.json` = L2 octet cu octet (2.793 / 0). «inainte» pe E: a.1 trece, a.2 pică.
- Copia de test: `~/.iconta/test.env` → S8 (dddb0f7e…); snapshotul de lucru al candidatului `~/snapshot_17_5_L22` (generația 1, b5e1def9…, S8 + migrarea) prin profilul `~/.iconta/test_L22.env` (BAZA_TEST_ENV). Restaurarea S8 peste copia migrată cere întâi REVENIRE (`docs/dovezi/17_5_L22/revenire_S8.sh`).
- Probe pe copia privată: Postgres local 127.0.0.1:55432 în scratchpad (S8 + migrarea; copiile `l22_*`).
- Copia matricei R12 (C358): `~/snapshot_17_5_L22_R12b` (7a1c2cbb…, S8 + copia firmelor de test + migrarea; profilul `~/.iconta/test_L22_R12b.env`), R12 fără `--sincronizeaza-copia`. ATENȚIE: după migrarea de producție, orice `--sincronizeaza-copia` cade pe `operatori` până la reparația uneltei `dovada_firme_test.py` (lot de unelte).
- Raport `~/lot_17_5_L22_raport.md`, ZIP `~/lot_17_5_L22.zip`, dosar `~/dovezi_17_5_L22/`. Deschise: vezi DEFICIENTE (C355, C356, C358, AC424 lichidare, AC431 adeverință, AC453 rețetar F1, C348 / C353 în L23). Următorul C liber: C359.

## LOTUL 17.5-L2 — lista unică L1, jurnalul acțiunilor J1 (cu migrare), Raportări / Anunțuri în Admin, retestul S83 și sesizarea 3576, pe K53 publicat
- STARE (12.12.2026, ~08:5x): OPRIT NEPUBLICAT după poarta 1 pe C 5233f5657382ba49a3dba1b848ef00ea6066afc9: «eroare de infrastructură rămasă după o reluare: plasa_e2e::sesiune» (proba de mediu căzută în teardown din cauza C350) și roșul C351. Lotul e OPRIT: nicio altă rulare a porții în 17.5-L2.
- E = fb860fd4 (17.5-K53 publicat). Ramura `lucru/lot17-5l2`, worktree `~/iconta_lot17_5l2`; lanțul `~/lant_L2/{E,C,P}` (modulele externe L2 numai în index).
- P 4dbfacb9 = C + reparația C350 (coloanele `cont_id` / `firma_id`) + garda «fără funcții noi» readusă la main (C351). Pe P: proba de mediu și 26 de probe ale pozițiilor trec (27 / 27), «dupa» a.1 / a.2 trec. O continuare pornește de pe P, cu baza nativă `docs/dovezi/17_5_L2/baza.json` (2.793 / 0, aceeași E, același manifest) și «inainte» pe E (a.1 trece, a.2 pică).
- Migrarea: `core/migrare_17_5_l2.py`, digest a54ca99c… (în `docs/dovezi/17_5_L2/migrare_asteptata.json`), planul `migrari_registru._plan_l2` / `_schema_l2`; snapshotul de lucru al candidatului `~/snapshot_17_5_L2` (S8 + migrarea P, 4ac02380…); curățarea de revenire `~/dovezi_17_5_L2/revenire_L2.sql`. Copia de test e acum pe S8 (dddb0f7e…), `BAZA_TEST_DIR` = `~/snapshot_17_5_S8`.
- Deschise: C322, C333, C344, AC540, AC705, C334 / AC712, C338 / C342 (AC713), C345–C353 și pozițiile L2 nefăcute (raportul, B). Următorul C liber: C354.
- Raport `~/lot_17_5_L2_raport.md`, ZIP `~/lot_17_5_L2.zip`, dosar `~/dovezi_17_5_L2/`.

## LOTUL 17.5-K53 — continuarea lui 17.5-K52 (C343 / AC754), de la 445bde28, pe S83 publicat
- STARE (12.12.2026, ~03:xx): poarta 1 VERDE pe C53 1a1d0c810679409489807d9814f136eed9f2472c (2.928 de teste, 0 regresii; 38 / 601 / 6.812 s). «dupa» 2 / 2, haiku_1 2 / 2 «corespunde». Publicarea prin `publica_lot.sh`, fără migrare.
- E = e982d364 (17.5-S83 publicat). Ramura `lucru/lot17-5k5` (aceeași cu K5 / K52), worktree `~/iconta_lot17_5k5`. Serverul «dupa» e exportat din indexul C53 (`verificator_design.py porneste`), iar statica servită e egală cu C53 (R118).
- C53 = C52 + reparația testului `test_ac348_semnale` (AC754) + amprenta manifestului + `scripts/praguri_17_5_K53.txt` + `docs/dovezi/17_5_K53/` (baza K52 preluată, oracolul, parcursul, «inainte» K52 preluat, proba AC754).
- R12 pe C53: 0 tăieturi la 3 rezoluții; storno F1 nedeschis × 3 (C344, traseul uneltei pe copia de dovadă).
- Deschise: C322, C333, C344, AC540, AC705, P2 / AC714, C334 / AC712, C338 / C342 (AC713). D1 rămas și probele individuale K4 trec la realocare. Următorul C liber: C345.
- Raport `~/lot_17_5_K53_raport.md`, ZIP `~/lot_17_5_K53.zip`, dosar `~/dovezi_17_5_K53/`.

## LOTUL 17.5-K52 — continuarea lui 17.5-K5 (C341), de la C_K5 926efcbb, pe S83 publicat
- STARE (11.12.2026, ~23:5x): OPRIT NEPUBLICAT după poarta 1 ROȘU pe C52 760e0518c267ae2fce26bf9286faf9529fe9338c: o singură regresie, `e2e_pilot_17_5_V.py::test_ac348_semnale[F162]`, nedeterministă (C343: testul numără rândul istoricului auditului înainte de răspunsul cererii asincrone; pe C52 izolat 1 pică / 1 trece, pe E 3 / 3 trec). Fișierul e în afara listei permise și a `plasa_modificabile`; poarta refuză a doua rulare pe același commit. Decid arhitectul și Costin: `plasa_modificabile` pentru `e2e_pilot_17_5_V.py` sau altă cale; o continuare pe același produs poate prelua baza (2.793 / 0), «inainte» și probele E / C ale K5 și K52.
- E = e982d364 (17.5-S83 publicat). Ramura `lucru/lot17-5k5` (aceeași cu K5), worktree `~/iconta_lot17_5k5`; lanțul K52: `~/lant_K52/E` (E) și `~/lant_K52/C` (C52), în afara vecinătății `~/iconta_publicat`.
- C52 = produsul C_K5 neschimbat + `scripts/praguri_17_5_K52.txt` + `docs/dovezi/17_5_K52/` (baza K5 preluată octet cu octet, pasi.txt / pasi.json, parcursul, «inainte» pe E: a.1 trece, a.2 pică). Hook 52 s; proba de contract verde; `oracol_stop` = [] (C341 rezolvată de oracolul cu titlu).
- Probele K52 pe C52: AC712 (proba cu codul corectat) trece, `verifica_rezultate` integral; AC714 16 / 1 istoric, 5 / 5 cu identități separate; AC715 6 / 6; AC713 rămâne roșu (C342). Dosar `~/dovezi_17_5_K52/`.
- Deschise: C322, C333, AC540, AC705, P2 / AC714, C334 / AC712, C338 / C342 (AC713), C343. D1 rămas și probele individuale K4 neexecutate (raportul, E). Următorul C liber: C344.
- Raport `~/lot_17_5_K52_raport.md`, ZIP `~/lot_17_5_K52.zip`.

## LOTUL 17.5-K5 — retestul cabinetului (K4, confruntarea B/F, A) și declarațiile (D1), pe S83 publicat
- STARE (11.12.2026, 19:5x): OPRIT NEPUBLICAT după poarta 2 VERDE pe C 926efcbb234fed8b6700572039cb6a7f30966219 (2.928 de teste, 0 regresii; 37 / 600 / 6.824 s), «dupa» a.1 / a.2 trec, haiku_1 a.2 «corespunde», a.1 «nejudecabil». Oprirea: C341 — `pasi_17_5_K5.txt` fără antet, deci `publica_lot.py` dă STOP «oracol modificat» (a.1). Decid arhitectul și Costin: oracolul corectat (cu antet) pentru o pornire nouă pe același C, sau altă cale. C, baza (2.793 / 0) și dovezile sunt pe ramură; probele E / C nu cer reluare dacă C rămâne același.
- E = e982d364 (17.5-S83 publicat). Ramura `lucru/lot17-5k5`, worktree `~/iconta_lot17_5k5`; lanțul în `~/lant_K5/{E,C,dev}` (în afara vecinătății `~/iconta_publicat`, C333).
- Baza nativă K5 pe E: 2.793 / 0 (`docs/dovezi/17_5_K5/baza.json`). «inainte» pe E: a.1 trece, a.2 pică.
- C = 926efcbb (delta neschimbată 51929fd8 + D1 + materialele K4 + C335 + C339 / C340). Poarta 1 pe 18149b50 ROȘU (9 regresii pytest, plasa curată); poarta 2 pe C VERDE.
- Probele E / C, R12 (327 / 327, 0 tăieturi), C333 (QR decodat cu zxing-cpp offline) și D1 pe ecran: `~/dovezi_17_5_K5/` (receptie/, R12/, diag_d1/).
- D1 parțial: făcute AC436, AC438, AC440, AC441, AC442, AC444 (parțial), AC445 (parțial), AC448, AC449 a), AC451 b), AC459, AC418; rămase AC439, AC443, AC446, AC447, AC449 b), AC451 a) c) d), AC428, AC432 și catalogul / căutarea celor 18 (C338).
- Deschise: C322, C333 (măsurarea R118 în unelte), AC540 (lipsește PDF-ul real), P2 (cere calificarea arhitectului), C334 (proba B vs codul RAPOARTE_Z_NEVALIDATE), C338 (garda registrului roșie pe E). Deschisă și C341 (oprirea). Următorul C liber: C342.
- Raport `~/lot_17_5_K5_raport.md`, ZIP `~/lot_17_5_K5.zip`, dovezi `~/dovezi_17_5_K5/`.

## LOTUL 17.5-S83 — AC411, AC413, AC414, AC415 pe K3 publicat (continuarea lui 17.5-S8 / S82), cu migrarea core/migrare_securitate_s8.py
- STARE (11.12.2026): poarta 1 VERDE pe C 1927ca086fa5e4c3562d04ba8bd6b3b0d76d8ea1, apoi `publica_lot.sh` până la «AȘTEAPTĂ MIGRAREA» (exit 75). Pașii de producție (acordul lui Costin, configurarea iconta-backup verificată de operator, backup-inainte, `ruleaza --productie`, `--confirma-migrare`) sunt ai operatorului.
- E = 3ff5e235 (17.5-K3 publicat). Ramura `lucru/lot17-5s83`, worktree `~/iconta_lot17_5s83`. Worktree-urile detașate ale lanțului: `~/lant_S83/C` (C) și `~/lant_S83/E` (E), în afara vecinătății lui `~/iconta_publicat` (C333).
- C = delta S83 (arborele 06ef5193) + pragurile (6e170db9) + baza.json refolosită din S82 (c3bab248…, 2.785 / 0) + «inainte» pe E (a.1 trece, a.2 pică). Hook 51 s, proba_contract verde.
- Pe C: poarta 1 VERDE (3.026 de teste, 0 regresii; 38 / 664 / 6.813 s); REAL 8 / 8 trec; serviciu 35 / 35; K1 6 / 6; b.25 și b.25 la plafon epuizat trec; concurența AC524 cu o singură expediere; probele suplimentare (incident, plafon, plan, mutația D1 roșie) verzi; AC524 19 / 19 pe E și C; înregistrarea liberă 6 / 6 (Turnstile); R12 109 × 3 ok, 0 tăieturi; «dupa» 2 / 2; haiku_1 2 / 2 «corespunde».
- Snapshotul de lucru: `BAZA_TEST_DIR=~/snapshot_17_5_S8` (dddb0f7e…). Ținta de revenire la o oprire definitivă nepublicată: `~/snapshot_17_5_K1` (f4b05e8c…). Pauza «AȘTEAPTĂ MIGRAREA» păstrează copia.
- Raport `~/lot_17_5_S83_raport.md`, ZIP `~/lot_17_5_S83.zip`, dosar `~/dovezi_17_5_S83/`. Rămân deschise C322 și C333. Următorul C liber: C334.

## LOTUL 17.5-S82 — AC411, AC413, AC414, AC415 pe K3 publicat (continuarea lui 17.5-S8) — OPRIT NEPUBLICAT înaintea lui C (C332)
- E = 3ff5e235 (17.5-K3 publicat). Ramura `lucru/lot17-5s82` (worktree `~/iconta_lot17_5s82`) e încă la E, fără commit; necomise: `docs/dovezi/17_5_S82/` (baza.json, «inainte», parcursul și pasi.json din fișă).
- Pe E: baza nativă 2.785 / 0; REAL 8 / 8 «pica» (AssertionError); b.25 trece; K1 6 / 6; concurența cu o expediere; «inainte» a.1 trece / a.2 pică. Statice pe candidat: arbore d0ef8aa4 / d08798ee, recepția VERDE, R11 0 neacoperite (C325), X07 cu meniul nou (C326), C328 închisă.
- Oprirea: C332, `scripts/baza_test.sh` (din deltă) e în PAZITE, iar lotul e «produs». Decide arhitectul. Baza nativă și «inainte» sunt pe același E și se pot refolosi dacă E, manifestul și snapshotul rămân aceleași.
- Copia de test e la ținta K1 (pct. 9), cu `BAZA_TEST_DIR=~/snapshot_17_5_K1`. O corecție S82 cere din nou snapshotul S8.
- Raport `~/lot_17_5_S82_raport.md`, ZIP `~/lot_17_5_S82.zip`, dosar `~/dovezi_17_5_S82/`. Următorul C liber: C333.

## LOTUL 17.5-K3 — AC535, citirea bonurilor pe producție (10.12.2026)
- Baza E = ad201375 (17.5-K1 publicat). Ramura `lucru/lot17-5k3`, worktree `~/iconta_lot17_5k3`. C cd3c6925 (poarta 1 VERDE, haiku_1 dezacord a.2 → C330), C2 2107bddf (poarta 2 VERDE, 2.785 / 0; «dupa» 2 / 2; haiku_2 2 / 2 «corespunde»); un commit de dovezi după C2.
- Probele externe (antet CSP integral): E 7 conform contractului, C2 7 / 7; REAL local C2 b.1 / b.2 trec. Dosare: `~/dovezi_17_5_K3*`.
- Publicarea prin `publica_lot.sh`, fără migrare. Raport `~/lot_17_5_K3_raport.md`, ZIP `~/lot_17_5_K3.zip`.
- Rămân deschise: C329 (recepția --instalat), clasa C330 (`text_vizibil` fără acoperire), C331 (butonul principal în reluare). Următorul C liber: C332. Ordinea: K3 → S82 → K4 (garda AC535.2, P2, b.20).

## LOTUL 17.5-S8 — AC411, AC413, AC414, AC415 pe K1 publicat, cu migrarea core/migrare_securitate_s8.py
- STARE (10.12.2026, 09:45): OPRIT NEPUBLICAT după poarta 1 ROȘU pe C 1d2a58dfa3527b04f40021d3cbbb98c2e4846b00 (o rulare completă consumată din 2). Candidatul e oprit de AC197: faza poarta_pytest 757 s > 740 s (C327, probele E în paralel pe 2 nuclee, nereclasificabile G2). Regresia de lot C326: `e2e_pilot_x07.py` b.3 / f.4 față de cardul AC414 din Setări cont; `docs/dovezi/17_5_F6/x07_pasi.json` e în afara listei permise.
- E = ad20137502c590afa176a0c07be60d043f6c171b (17.5-K1 publicat). Ramura `lucru/lot17-5s8`, worktree `~/iconta_lot17_5s8`; worktree-ul E pentru «inainte»: `~/iconta_E_lot17_5s8`. Mediul E paralel (/var/tmp/s8_E) e desființat.
- Pe E: baza 2.785 / 0 (docs/dovezi/17_5_S8/baza.json), REAL 8 / 8 «pica», «inainte» a.1 trece / a.2 pică. Pe C: b.1–b.8 8 / 8, Pilot lună 40 / 40, hook 50 s, proba_contract verde.
- Pentru continuare decid arhitectul și Costin: C326 (x07_pasi.json în fișă), C327 (pragul poarta_pytest sau lanțul E înaintea porții), C325 (rândul hărții pentru static/js/factor.js), C328 (capturile probe/E, probe/C în ghid). Apoi un commit corectiv și rularea completă rămasă.
- Raport `~/lot_17_5_S8_raport.md`, ZIP `~/lot_17_5_S8.zip`, dovezi `~/dovezi_17_5_S8/`. Următorul C liber: C329.

## LOTUL 17.5-K1 — sesizările 3575–3578 (AC500–AC530) și C316, cu migrarea unică core/migrare_17_5_k1.py
- STARE (10.12.2026, 00:20): OPRIT NEPUBLICAT înaintea lui `publica_lot.sh`, din cauza C324. Scanarea ZIP-ului nu dă zero pe trei valori `de_test = false` ale unui cabinet de test, care sunt deja pe main; lotul a introdus 0. Decid arhitectul și Costin: marcajul în producție, lista sau domeniul scanării. Corecția 1 (C323) e făcută. Istoria ramurii e rescrisă din B într-un singur commit, C = 8737c8a5b7600b5b48520c1d851fdfc2724ca980, cu arborele lui 9e0e2053; vechiul C e5a73ce2 și commiturile lui nu mai sunt pe ramură.
  - Pe C: poarta 3 (completă, cu excepția arhitectului) VERDE; dovezile «dupa» / haiku_2 sunt după C.
  - După decizie: ZIP-ul refăcut și scanat, `--verifica "$C" HEAD 17.5-K1`, apoi `publica_lot.sh` până la «AȘTEAPTĂ MIGRAREA» (exit 75). Poarta 3 pe C e verde, deci o schimbare numai în registre sau dovezi nu cere rulare nouă.
  - Garda externă a numelor reale e activă pe depozit (`core.hooksPath` = `~/.garda_nume/hooks`, lista în `~/.garda_nume/lista.txt`, în afara depozitului).
- Baza e 17.5-S73, publicat pe 43b15bf5a5c9bb5ad0070d3447111a56f93acf7b. Ramura e `lucru/lot17-5k1`, worktree-ul `~/iconta_lot17_5k1`, iar worktree-ul E e `~/iconta_E_lot17_5k1` (cu cele șase module K1 numai în index).
- Snapshotul de lucru: `~/snapshot_17_5_K1` (S1 b89521f5 + migrarea K1; dump f4b05e8c…), `BAZA_TEST_DIR` din `~/.iconta/test.env`. Dovezile din afara depozitului: `~/dovezi_17_5_K1/`.
- C = 8737c8a5b7600b5b48520c1d851fdfc2724ca980 (rescris în corecția 1). Pe C:
  - poarta 3 VERDE (2.850 de teste, 0 regresii; 36 / 535 / 6.373 s);
  - Pilot lună 40 / 40;
  - R12: 109 × 3 ok, 0 tăieturi, DS cap. 2 327 / 327 TRECE;
  - b.1–b.31: 31 / 31 perechi E «pica» / C «trece», toate la prima rulare (C322 rămâne deschisă);
  - modulele istorice: 17 / 17 (527 de noduri); C316: garda 17.5-T 0 erori, bloc A 44 / 44;
  - «dupa»: 6 / 6; haiku_2: 6 / 6 «corespunde».
- Vechiul C e5a73ce2 (în afara ramurii) a avut: poarta finală VERDE, «dupa» 6 / 6, haiku_1 6 / 6.
- Publicarea: `sh scripts/publica_lot.sh` până la «AȘTEAPTĂ MIGRAREA» (exit 75). Pașii de producție (backup-inainte, ruleaza --productie, --confirma-migrare) sunt ai operatorului și ai lui Costin.
- Raportul e `~/lot_17_5_K1_raport.md`, ZIP-ul `~/lot_17_5_K1.zip`.
- Rămân deschise:
  - C317: F12 h.15 roșu pe bază, verde pe C;
  - C318: gărzile de formă roșii pe E;
  - C320: Bancă la 603×590;
  - C322: proba b.14 nedeterministă;
  - C324: un cabinet de test marcat `de_test = false` în producție.

## LOTUL 17.5-S73 — continuarea lui 17.5-S7 (C309–C314) și a lui 17.5-S72 (C315), același worktree
- Baza e 17.5-S6 (e360d8d9). Ramura e `lucru/lot17-5s7`, worktree-ul `~/iconta_lot17_5s7`, iar worktree-ul E e `~/iconta_E_lot17_5s7`. Peste C fa27e0b2 și registrele S7 ecd48ca5 vine C2 e3ceb878 (testele vechi și harta 17.5-H citesc DS cap. 2, `selectie_initiala` scutește bifele din De validat, traseul confirmării storno, pragurile și dosarul S73).
- Pe C2:
  - diagnosticul 1 / 1 / 38 / 196;
  - R12: 109 ×3 ok, 0 tăieturi, DS 327 / 327;
  - poarta S73 VERDE (2.811 teste, 0 regresii; 38 / 589 / 6.431 s);
  - 17 / 17 module din afara plasei;
  - «dupa» 2 / 2;
  - haiku_2 2 / 2 «corespunde».
- Publicarea se face prin `publica_lot.sh`, fără migrare. Raportul e `~/lot_17_5_S73_raport.md`, ZIP-ul `~/lot_17_5_S73.zip`, dosarul `~/dovezi_17_5_S7/` (subdosarul `S73/`).
- Rămâne C316: garda `verifica_lista_17_5_T.py` pe `e2e_bloc_a.py::test_def_4` (marker 17.5-T lipsă în delta S7).

## LOTUL 17.5-S7 — panoul cabinetului (AC380), DS cap. 2, corecții și R12 — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C fa27e0b2
- Baza este 17.5-S6, publicat pe e360d8d91debd62de863384c051f98eaccff57d3. Snapshotul e S1 b89521f5. Fără migrare.
- Ramura este `lucru/lot17-5s7` (worktree `~/iconta_lot17_5s7`); worktree-ul E e `~/iconta_E_lot17_5s7`.
- C `fa27e0b2`:
  - delta + praguri = arborele 5720a544;
  - baza nouă pe E: 2.749 / 0;
  - «inainte» pe E: a.1 trece, a.2 pică;
  - hook 52 s; proba_contract verde.
- Poarta 1 pe C: ROȘU, cu 4 regresii de lot, toate efecte ale DS cap. 2 asupra testelor vechi din plasă:
  - C309: bara de jos față de harta 17.5-H;
  - C310: K a.2, filele e-Transport;
  - C311: F157 AC326, Țara în Clienți;
  - C312: focus «De validat» 603×590, bifele de selecție numărate de `selectie_initiala`; depinde de starea plasei.
  - Restul porții: 2.811 teste; b.1–b.36 36 / 36; Pilot lună 40 / 40; fazele 36 / 595 / 6.421 s.
- Alte rezultate pe C:
  - «dupa»: 2 / 2;
  - haiku_1: «neefectuată» (C313: pasi_17_5_S7.txt fără descrieri);
  - modulele din afara plasei: 17 / 17;
  - R12: tăieturi 0 / 0 / 0 pe 327 de deschideri, dar refuz (C314: «confirmare storno F1» nedeschisă ×3; DS cap. 2 «PICĂ» ×9, clasa C312).
- Pentru continuare decide arhitectul:
  - C309–C311: testele și harta în `fisiere_permise` și `plasa_modificabile`, cu forma nouă, sau altă decizie de produs;
  - C312: scutirea bifelor de rând în `selectie_initiala`;
  - C313: descrierile oracolului;
  - C314: pașii sau datele pentru «confirmare storno F1».
- Apoi urmează un commit corectiv C2, rularea completă rămasă (1 din 2 consumată), «dupa» și haiku_2.
- Raportul e `~/lot_17_5_S7_raport.md`, ZIP-ul `~/lot_17_5_S7.zip`, iar dosarul extern `~/dovezi_17_5_S7/`.

## LOTUL 17.5-S6 — AC375, AC376, AC377, AC379, C307 și corecțiile istorice
- Bază 17.5-S5 publicată la 06.12.2026 22:40 pe 0e13a34df2f996136ba201f581d30334e868c5c4. Snapshot S1 b89521f5. Fără migrare.
- S-au recuperat secțiunile S4 și S5. Rândul C307 din s5_DEFICIENTE.md lipsea din diferența inițială. S6 preia ambele forme ale tăierii listei de rezultate.
- Contractul include a.1 și a.2, 196 de destinații, 10 probe de dialog și 3 probe de căutare. F154, C194 și 313 se rulează separat.
- Ramura `lucru/lot17-5s6` (worktree `~/iconta_lot17_5s6`), worktree E `~/iconta_E_lot17_5s6`. C `6fa86a77` (delta + praguri = 92ffb448; baza nouă 2.540 / 0; «inainte» pe E: a.1 trece, a.2 pică; hook 105 s; proba_contract verde). OPRIT NEPUBLICAT după poarta 1 ROȘU numai pe «invalid» 196 (C308: `e2e_focus_17_5_S6.py` are aserțiunile numai în `limite()`); regresii 0, plasa 853 / 853, fazele 91 / 568 / 6.300 s. «dupa» 2 / 2; haiku_1 a.1 «corespunde», a.2 «nejudecabil»; istoricele 19 / 19; R12 21 / 0 / 0. Corecția 1 (C308): C2 `5d212dfe` (aserțiunea de focus în corpul testului, SHA-ul în manifest; arborele 8273a656; hook 105 s; REAL nou pe E 196 / 196 «pica»). Poarta 2 (ultima) pe C2 VERDE: 2.749 de teste, 0 regresii, invalid 0, noi_verzi 209; 92 / 501 / 6.237 s. «dupa» 2 / 2; haiku_2 2 / 2 «corespunde»; R12 21 / 0 / 0 (aceleași 21 de ecrane de cabinet ca pe C, clasa C291; nedeschis «Declarație D177 F1 pasul 2» ×3). Rulări complete consumate: 2 din 2. Publicarea prin `publica_lot.sh`, fără migrare. Raport `~/lot_17_5_S6_raport.md`, ZIP `~/lot_17_5_S6.zip`, dosar `~/dovezi_17_5_S6/`.

## LOTUL 17.5-S5 (produs, 06.12.2026) — AC374, C300–C306, continuarea lui 17.5-S4; ramura `lucru/lot17-5s5` (worktree `~/iconta_lot17_5s5`), din E c2739e0d (= 17.5-S3)
- C `651593a2` (delta S5 + praguri = arborele 966c26b4; baza.json copiată din 4d675f07: 2.096 / 0; «inainte» pe E: a.1 trece, a.2 pică; hook 105 s; proba_contract verde). Poarta unică pe C VERDE (2.567 de teste, 0 regresii; 92 / 574 / 5.727 s, praguri 111 / 714 / 6.910); «dupa» 2 / 2; haiku_1 2 / 2 «corespunde»; istoricele 20 / 20; R12 21 / 0 / 0 (C300, C302, C306 închise; D177 F1 pasul 2 nedeschis). Apoi registrele și dovezile «dupa» / haiku_1; publicarea prin publica_lot.sh (fără migrare). Worktree E: `~/iconta_E_lot17_5s5`. Raport `~/lot_17_5_S5_raport.md`, ZIP `~/lot_17_5_S5.zip`, dosarul extern `~/dovezi_17_5_S5/`. Detalii: DECIZII «Lotul 17.5-S5».

## LOTUL 17.5-S4 (produs, 06.12.2026) — AC374, C300, C301, C302; ramura `lucru/lot17-5s4` (worktree `~/iconta_lot17_5s4`), din E c2739e0d (= 17.5-S3) — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C 4d675f07
- C `4d675f07` (delta S4 + praguri = arborele d6201cb2; baza.json nouă pe c2739e0d: 2.096 / 0; «inainte» pe E: a.1 trece, a.2 pică; hook 105 s; proba_contract verde). Poarta 1 pe C ROȘU: plasa 5.711 s > prag 5.112 (C303, modulele noi +1.456 s, fără încărcare străină) și două noduri noi dependente de starea plasei (C304 `e2e_meniuri…[produs.nou]`, C305 `e2e_rezumate…b.8`); candidat oprit (AC197). «dupa» 2 / 2, haiku_1 2 / 2 «corespunde»; istoricele D205 / 492 / F6 20 / 20; R12 20 / 0 / 0 (C300, C302 închise pe C; C306 «Alege firma» nedeschis în matrice).
- Pentru continuare: arhitectul decide pragul plasei (sau forma probelor S4), C304 / C305 (testele presupun snapshotul proaspăt) și C306 (pașii verificatorului pentru «Alege firma»); apoi un commit corectiv distinct și rularea completă rămasă (1 din 2 consumată). Worktree E: `~/iconta_E_lot17_5s4`. Raport `~/lot_17_5_S4_raport.md`, ZIP `~/lot_17_5_S4.zip`, dosar `~/dovezi_17_5_S4/`.

## LOTUL 17.5-S3 (produs, 05–06.12.2026) — AC360, AC370 (R1+R2), AC371, AC348.1, AC372, AC373, C293, C296–C299; ramura `lucru/lot17-5s3` (worktree `~/iconta_lot17_5s3`), din E a33d8131 (= 17.5-Y2)
- C `af12708b` (delta S3 + praguri = arborele 8fc95a58; baza.json 5bf82f5c refolosită; «inainte» pe E: a.1 trece, a.2–a.5 pică; hook 105 s; proba_contract și control_contract_S3.py verzi). Poarta unică pe C VERDE (2.140 de teste, 0 regresii; 91 / 496 / 4.192 s); «dupa» 5 / 5; haiku_1 a.1–a.3 «corespunde», a.4–a.5 «nejudecabil»; R12 24 / 0 / 0 (C300–C302, nereparate în lot). Apoi registrele și dovezile «dupa» / haiku_1; publicarea prin publica_lot.sh până la AȘTEAPTĂ MIGRAREA (public.sesiuni_revocate, pasul operatorului). Worktree E: `~/iconta_E_lot17_5s3`. Raport `~/lot_17_5_S3_raport.md`, ZIP `~/lot_17_5_S3.zip`, dosarul extern `~/dovezi_17_5_S3/`. Detalii: DECIZII «Lotul 17.5-S3».

## LOTUL 17.5-S2 (produs, 05.12.2026) — AC360, AC370 (R1+R2), AC371, AC348.1, AC372, AC373, C293, C296; ramura `lucru/lot17-5s2` (worktree `~/iconta_lot17_5s2`), din E a33d8131 (= 17.5-Y2) — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C 85306f24
- C `85306f24` (delta S2 + praguri = arborele bd0edc84; baza.json 5bf82f5c refolosită; «inainte» pe E: a.1 trece, a.2–a.5 pică; hook 105 s; proba_contract și control_contract_S2.py verzi). Poarta 1 pe C ROȘU: C297 (testul de sesiune prinde comentariul din api.js, reparat pe ramură), C298 (X05 a.1 / 759 vs «Emite factură» principal în bara firmei), C299 (F12 h.5 vs butonul firmei în antetul ferestrelor de cabinet); 2.140 de teste; 91 / 495 / 4.196 s; cele 17 noduri noi verzi.
- Pentru continuare: arhitectul decide 759 vs AC370 și F12 h.5 vs AC370 și pune `frontend_test/e2e/e2e_pilot_x05.py`, `docs/dovezi/16_8/` (dacă e cazul) și `frontend_test/e2e/e2e_fundatie_17_5_F12.py` în `fisiere_permise` și în `plasa_modificabile` (sau schimbă delta). Rulări complete consumate: 1 din 2. Worktree E: `~/iconta_E_lot17_5s2`. Raport `~/lot_17_5_S2_raport.md`, ZIP `~/lot_17_5_S2.zip`, dosar `~/dovezi_17_5_S2/`.

## LOTUL 17.5-Y2 (produs, 05.12.2026) — codul lui 17.5-Y C2 a24a9e5c publicat sub nume nou (C295); ramura `lucru/lot17-5y2` (worktree `~/iconta_lot17_5y2`), din E df082d33 (= 17.5-V2)
- C `705950dd` (delta arhitectului, arborele P 2acafa77; baza.json refolosită din Y; «inainte» pe E: a.1, a.2 trec, a.3 pică; hook 106 s). Poarta unică pe C VERDE (2.086 de teste, 0 regresii; 92 / 595 / 4.030 s); «dupa» a.1–a.3 trec; haiku_1 3 / 3 «corespunde»; R12 20 / 0 / 0. Apoi registrele și dovezile «dupa» / haiku_1; publicarea prin publica_lot.sh. Worktree auxiliar: `~/iconta_E_lot17_5y2` (E curat). Raport `~/lot_17_5_Y2_raport.md`, ZIP `~/lot_17_5_Y2.zip`, dosarul extern `~/dovezi_17_5_Y2/`. Detalii: DECIZII «Lotul 17.5-Y2».

## LOTUL 17.5-Y (produs, 05.12.2026) — AC358–AC369 (fără AC360), C252, C283, curățarea concurentă; ramura `lucru/lot17-5y` (worktree `~/iconta_lot17_5y`), din E df082d33 (= 17.5-V2) — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C1 188800d3 (C294)
- Prima pornire (05:08–06:45) oprită pe C292 (orfanul tenant_9731, șters de arhitect). Corecția 1: C1 `188800d3` (delta r3, pragurile, baza 2.065 / 0, «inainte» pe E: a.1, a.2 trec, a.3 pică; hook 108 s; proba_contract verde), apoi registrele și «dupa».
- Poarta 1 pe C1: ROȘU numai pe `core/test_salariati_blocaj_vizibil.py::test_sepa_reges_au_nota_vizibila` (C294: textul REGES al AC367 vs numărătoarea «e indisponibil»; testul nu e în `fisiere_permise`); plasa verde (b.1–b.14), cele 7 gărzi noi verzi; 91 / 487 / 3.961 s. «dupa» pe C1: a.1–a.3 trec; haiku_1 nerulat (runda păstrată).
- Pentru continuare: arhitectul pune `core/test_salariati_blocaj_vizibil.py` în `fisiere_permise` (sau decide altfel); apoi actualizarea testului cu marcajul 17.5-T, C2, `--reia` sau rulare completă, haiku_1, R12, publicarea. test.env are BAZA_TEST_DIR=snapshot_17_5_F156. Raport `~/lot_17_5_Y_raport.md`, dosar `~/dovezi_17_5_Y/` (poarta1.out, diag_atinse/).

## LOTUL 17.5-V2 (produs, 04–05.12.2026) — continuarea lui 17.5-V r6; ramura `lucru/lot17-5v2` (worktree `~/iconta_lot17_5v2`), din E 6c93ac90 (= 17.5-F158)
- Commituri: C1 `e9510bbf` (delta cumulată V2, pragurile, «inainte» pe E: a.1 / a.2 trec, a.3 / a.4 pică), C `590d11f2` (C289: motivul «Validează selectate» în bara de jos), apoi dovezile «dupa» / haiku_1 și registrele. Worktree auxiliar: `~/iconta_E_v2` (E curat).
- Poarta 1 pe C1 ROȘU (C289 17.5-G, C290 F12 h.5 la miezul nopții); reluarea pe C REIA_CURAT; poarta finală pe C VERDE (2.074 de teste, 0 regresii; 92 / 504 / 3.958 s). «dupa» 4 / 4; haiku_1 4 / 4 «corespunde»; R12 20 / 0 / 0 (C291). Raport `~/lot_17_5_V2_raport.md`, ZIP `~/lot_17_5_V2.zip`, dosarul extern `~/dovezi_17_5_V2/` (cu `livrare_versiuni_externe/`). Detalii: DECIZII «Lotul 17.5-V2».

## LOTUL 17.5-F158 (produs, 03.12.2026) — închiderea C284 și păstrarea C280; ramura `lucru/lot17-5f158` (worktree `~/iconta_lot17_5f158`), de la 3016d9b0 (vârful F157), E 572b2d99 (= 17.5-F153)
- Commituri: C `4d1b2567` (delta arhitectului: scripts/baza_test.sh readus la E, poarta_baza.py C280, curatenie.py LOCK audit_log; pragurile F158; «inainte» pe E: f.1–f.7 trec, a.1–a.4 pică; hook 104 s), apoi dovezile «dupa» / haiku_1 și registrele. Worktree auxiliar: `~/iconta_E_f158` (E curat, «inainte»).
- Pe C: poarta VERDE (2.145 de teste, 0 regresii, invalid 0, noi_verzi 139; 93 / 596 / 4.075 s); «dupa» 11 / 11; haiku_1 11 / 11 «corespunde»; R12 19 / 0 / 0 (identic cu F157); PAZITE E..C goală. Publicarea prin `publica_lot.sh`, cu migrarea declarată clienti.tara (pasul operatorului). Raport `~/lot_17_5_F158_raport.md`, ZIP `~/lot_17_5_F158.zip`, dosarul extern `~/dovezi_17_5_F158/`. Detalii: DECIZII «Lotul 17.5-F158».

## LOTUL 17.5-F157 (produs, 03.12.2026) — continuarea Pilotului după oprirea F156 pe C282; ramura `lucru/lot17-5f157` (worktree `~/iconta_lot17_5f157`), de la 94a3e3fc (vârful F156), E 572b2d99 (= 17.5-F153) — OPRIT NEPUBLICAT la publicare (C284: scripts/baza_test.sh în PAZITE)
- Commituri: C `f818b719` (delta C282 a arhitectului, pragurile F157, «inainte» pe E: f.1–f.7 trec, a.1–a.4 pică; hook 104 s), apoi dovezile «dupa» / haiku_1 și registrele. Worktree auxiliar: `~/iconta_E_f157` (E curat, «inainte»).
- Pe C: poarta VERDE (2.145 de teste, 0 regresii, invalid 0, noi_verzi 139; 93 / 604 / 4.075 s); «dupa» 11 / 11; haiku_1 11 / 11 «corespunde»; R12 19 / 0 / 0 (identic cu F156). `publica_lot.sh` = STOP: diff-ul E..C atinge `scripts/baza_test.sh` (C280, delta F156), interzis unui lot «produs» (`publica_lot.py::PAZITE`); main = E neatins, backup `~/backup_17_5_F157/`, migrarea clienti.tara nerulată, test.env restabilit.
- Rămân: C284 (decizia arhitectului: C280 într-un lot «unelte» înaintea produsului, lot marcat «unelte», sau baza_test.sh readus la E), publicarea produsului C cu migrarea declarată, C283 (proba contractului din post-commit pe ramuri continuate), C266 (lotul Pilot de clasă), C252 / C254 (V), AC222.1 / AC320 / AC243.1 (F18). Ordinea: F153 → F157 → V. Raport `~/lot_17_5_F157_raport.md`, ZIP `~/lot_17_5_F157.zip`, dosarul extern `~/dovezi_17_5_F157/`. Detalii: DECIZII «Lotul 17.5-F157».
## LOTUL 17.5-F156 (produs, 03.12.2026) — continuarea Pilotului după F155; ramura `lucru/lot17-5f156` (worktree `~/iconta_lot17_5f156`), de la Q 461edb34, E 572b2d99 (= 17.5-F153) — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C2 b84cb703 (C282)
- Commituri: P3 `5048b6f1` (delta + praguri), C `a87ca1ae` (baza C280, «inainte», producătorul C266 calibrat), C2 `b84cb703` (producătorul reparat), apoi registrele și dovezile pe C2. Worktree-uri auxiliare: `~/iconta_E_f156` (lansatorul bazei, E + delta C280 necomisă), `~/iconta_E_f156b` (E curat, «inainte», C266 E).
- Pe C2: poarta ROȘU numai pe «invalid» 23 (teste re-exportate prin import, C282), regresii 0, plasa 149 / 149; «dupa» 11 / 11; haiku_1 8 «corespunde» / a.3 «nu corespunde» (instanța 2 «nejudecabil») / f.1, a.4 «nejudecabil»; R12 19 / 0 / 0; baza E 2.006 / 0 (C279, C280 închise pe bază); C266 E și C cu producătorul v3 (`~/dovezi_17_5_F156/c266_sursa`).
- Rămân: C282 (clasificatorul sau forma testelor fișei), publicarea și migrarea declarată (clienti.tara), C252 / C254 (V), AC222.1 / AC320 / AC243.1 (F18). Ordinea: F153 → F156 → V. Raport `~/lot_17_5_F156_raport.md`, ZIP `~/lot_17_5_F156.zip`, dosarul extern `~/dovezi_17_5_F156/`. Detalii: DECIZII «Lotul 17.5-F156».
## LOTUL 17.5-F155 (produs, 02.12.2026) — continuarea F154 (AC322–AC340, F169 / F031, restanțele F153); ramura `lucru/lot17-5f155` (worktree `~/iconta_lot17_5f155`), de la P 576a247c, E 572b2d99 (= 17.5-F153) — OPRIT NEPUBLICAT înaintea porții (C279)
- Faza: baza nativă pe E (2.006 / 3 picate, snapshot df70d249), delta F155 aplicată pe P (arbore 8e07187b, verifica_fisa TRECE), AC326 / AC327 reparate și comise (P2 1d65f800); diagnosticul nativ pe P2: proba F155 36 / 36.
- Oprirea: snapshotul F155 (martorul AC325, factura PROBA155 din 11/2026) mută pe roșu, pe E și pe P2, `e2e_piese_17_5_H2`, `e2e_portal_17_5_L`, `e2e_ferestre_firma_17_5_N`, nenumerotate (C279); antetul bazei numește alt dump (C280).
- De decis de arhitect: martorul AC325 mutat sau cele trei probe autorizate (plasa_modificabile + listă) sau numerotate în inventar; apoi poarta pe un candidat nou (oracolul, haiku, R12, C266, publicarea cu migrarea declarată). Raport `~/lot_17_5_F155_raport.md`, ZIP `~/lot_17_5_F155.zip`, dosar `~/dovezi_17_5_F155/`.
## LOTUL 17.5-F154 (produs, 02.12.2026) — corectarea Pilotului și probele rămase din F153; ramura `lucru/lot17-5f154` (worktree `~/iconta_lot17_5f154`), de la E 572b2d99 (= 17.5-F153) — OPRIT NEPUBLICAT înaintea porții
- Faza: baza nativă pe E (2.006 / 0), delta arhitectului aplicată (arbore 293859ef), reparațiile din perimetru comise pe ramură (P); diagnosticul nativ: 10 / 12 fișiere trec; proba F154 cade pe AC325, AC326, AC327, AC328, AC334 (singură), AC335; F8 e.9 (C276).
- Blocaje de fișă: C271 (AC326 cere `clienti_ecran.js` + țara pe fișa clientului), C272 (AC327 cere `migrare.js`), C273 / C274 (martorii AC325 / AC328 lipsesc din snapshotul 054cd769), C275 (AC335: `details summary` vs meniul «Acțiuni»), C276 (F8 e.9 apasă Z inactiv), C277 (`core/test_pilot_17_5_X.py` fixează data goală, în afara listei), C278 (AC334 dependentă de ordinea plasei).
- Neexecutate: «inainte» / «dupa», pct. 5, 8, 9 (C266), poarta, publicarea. Raport `~/lot_17_5_F154_raport.md`, dosar `~/dovezi_17_5_F154/` (baza, diagnosticele, R11). Detalii: DECIZII «Lotul 17.5-F154», DEFICIENTE «Constatările lotului 17.5-F154».
## LOTUL 17.5-F153 (produs, 02.12.2026) — publicarea produsului păstrat după F152, cu delta arhitectului C267–C270; ramura `lucru/lot17-5f15` (worktree `~/iconta_lot17_5f15`), de la K 1f6d758e, bază main dbe84e48 (E = 17.5-F17)
- Faza: delta `60f0adea` (K + delta_17_5_F153.diff, arborele calificat 42c2104b), C `40dd5925` (suportul, «inainte» pe E f.1–f.10 trec / a.1–a.7 pică, proba_contract verde), apoi registrele și dovezile pe C; publicarea prin publica_lot.sh.
- Pe C: poarta VERDE (2.233 de teste, 0 regresii; 92 / 628 / 3.906 s), j 8 / 8 și k 6 / 6 trec (cititorii arhitectului rc 0), R12 19 / 0 / 0, «dupa» 17 / 17 trec, haiku_1 15 «corespunde» + a.1 / f.7 «nejudecabil».
- Rămân: C266 (lotul Pilot de clasă după V), C252 / C254 (V), AC222.1 / AC320 / AC243.1 (F18); nodurile selecției nerulate în lot (C104 ×4, AC316 / AC317, AC248, 606 / 691) și a.1 / f.7 fără verdict independent merg în lotul Pilot. Ordinea: F17 → F153 → V → Pilot de clasă → F18. Raport `~/lot_17_5_F153_raport.md`, ZIP `~/lot_17_5_F153.zip`, dosarul extern `~/dovezi_17_5_F153/`. Detalii: DECIZII «Lotul 17.5-F153».
## LOTUL 17.5-F15 (produs, 01–02.12.2026) — fișa de construcție r6 pe E dbe84e48; ramura `lucru/lot17-5f15` (worktree `~/iconta_lot17_5f15`) — OPRIT NEPUBLICAT înaintea porții (C262)
- Commituri: P `dd98c8a9` (cele 43 de patch-uri, arborele 14ec48a2, «preluare» TRECE), `bc00f9ad` (registrul AC222.1, suplimentele C259 / AC248 / 502.2.1 / AC294 → 5de12ae9, jetoanele), `a73ab3ce` (pregătirea candidatului: coerența preluării C263, k.1 / k.3, a.7, C264, probele j / liste / martor / consultanță, plasa 45 / 111, pragurile, oracolul, «inainte» pe E: f.1–f.10 trec, a.1–a.7 pică), apoi registrele. Baza porții pe E: 2.003 teste, 0 picate (`docs/dovezi/17_5_F15/baza.json`).
- Oprire: F289 / F291 (ajutor_F287_F291.diff) cer EXCLUDE în `genereaza_grupe_functii.py`, în afara `fisiere_permise` (C262); diff-ul complet al pregătirii cu F287–F291: `~/dovezi_17_5_F15/c1_complet_cu_F287_F291.diff`. Neexecutate: modul `verificator_design_lot.py --f15-poarta`, k integral pe E / C, i.1–i.23, 4 a–m, R12, poarta, «dupa» / haiku_1.
- Pentru lotul următor: arhitectul pune `genereaza_grupe_functii.py` în listă (sau decide altfel clasificarea F289 / F291) și fixează măsurile A1–A10 pe fereastră (subregulile și valorile așteptate) pe care le cere `verifica_pilot_final_17_5_F15.pair`. Raport `~/lot_17_5_F15_raport.md`, dosarul extern `~/dovezi_17_5_F15/`. Detalii: DECIZII «Lotul 17.5-F15».

## LOTUL 17.5-F152 (produs, 02.12.2026) — publicarea produsului păstrat după F151; ramura `lucru/lot17-5f15` (worktree `~/iconta_lot17_5f15`), de la K d9a3d47e, bază main dbe84e48 (E = 17.5-F17) — OPRIT NEPUBLICAT după poarta 1 ROȘU pe C 6f7979f3
- Commituri: 6f7979f3 (= C: suportul F152 — baza 2.003 / 0 din K, pasi, parcurs, pragurile — și «inainte» pe E: f.1–f.10 trec, a.1–a.7 pică; hook 104 s; «candidat» TRECE), apoi registrele.
- Poarta 1 pe C: ROȘU, 2.233 de teste; C267 (garda funcțiilor noi: delta F287–F291 neautorizată în fișă), C268 (proba fixă F11 g.5 vs a.7 «Adaugă ajustarea» inactiv), C269 (proba fixă 17.5-J vs textul C205.1 din P 40), C270 (test fără aserțiuni, «invalid»). 90 / 633 / 3.898 s, sub praguri. j și martorul scurt trec în plasă.
- Pentru lotul următor: arhitectul dă delta gărzii (cheile F287–F291 și numărul), decide pentru e2e_fundatie_17_5_F11.py și e2e_declaratii_17_5_J.py (plasa_modificabile cu forma nouă sau alt tratament) și pentru testul C270; apoi poarta completă, «dupa» + haiku_1 pe C. Bugetul porții pe sha-ul 6f7979f3: o rulare completă consumată. Worktree-ul auxiliar al lui E: `~/iconta_E_f152`. Raport `~/lot_17_5_F152_raport.md`, ZIP `~/lot_17_5_F152.zip`, dosarul extern `~/dovezi_17_5_F152/`. Detalii: DECIZII «Lotul 17.5-F152», DEFICIENTE «Constatările lotului 17.5-F152».

## LOTUL 17.5-F151 (produs, 02.12.2026) — fișa de continuare r8: reluarea ramurii F15; ramura `lucru/lot17-5f15` (worktree `~/iconta_lot17_5f15`), bază main dbe84e48 (E = 17.5-F17) — OPRIT NEPUBLICAT la pct. 5, înaintea porții (C266)
- Commituri: 296e184d (reluarea: arborele calificat c4c62f5a, părinte unic 5e4adacb, hook 106 s), 0fd28771 (pregătirea: pragurile F151, oracolul, baza.json remăsurată nativ pe E — 2.003 / 0 —, «inainte» pe E f.1–f.10 trec / a.1–a.7 pică; proba_contract verde, «candidat» TRECE), apoi registrele. Diagnostic pe 0fd28771: f.1–f.10, a.1–a.7 trec.
- Oprire: C266 — referințele cerute de `criterii_brute_F15.py` pentru cele 604 poziții (dicționarul aprobat A10, contractul operațiilor A3 / A4 / A7, destinațiile A9, valoarea documentului) lipsesc din fișă; producătorul `--f15-poarta` nu se poate scrie fără ca Code să fixeze etalonul.
- Pentru lotul următor: arhitectul dă referințele (sau decide că sunt observații brute); apoi producătorul, A1–A10 pe E / C, 4 a–m, pct. 6, j / martor / k pe C, poarta. Worktree-ul auxiliar al lui E: `~/iconta_E_f151`. Raport `~/lot_17_5_F151_raport.md`, ZIP `~/lot_17_5_F151.zip`, dosarul extern `~/dovezi_17_5_F151/`. Detalii: DECIZII «Lotul 17.5-F151».
## LOTUL 17.5-F17 (produs, 01.12.2026) — continuarea F16 sub nume nou: arborele întreg al lui S e74223ed plus cele două probe fixe ale pct. 3 (C260, patch-ul arhitectului teste_fixe_17_5_F17.patch); ramura `lucru/lot17-5f17` (worktree `~/iconta_lot17_5f17`), bază main b8307fd2 (E_F11)
- Faza: P0 `d61266ea` (pragurile F17, baza porții măsurată nativ pe E: 2.002 teste, R021 / R027 și C260; oracolul f.1–f.6, parcursul, R11 rc 0, «inainte» pe E f.1–f.6 trec, C252 rc 0), preluarea `8d556103` / `2fce0134` / `992d6ec5` (= commitul de preluare, controlul «preluare» TRECE), P = C `9b3a9b9b` (pct. 3; pe C: R12 20 / 0 / 0, REAL h.1–h.28 trec, test_contract_f12 318 / 318, «candidat» TRECE; poarta VERDE: 2.259 de teste, 0 regresii, reparat R021 / R027 / C260; 91 / 683 / 3.883 s; «dupa» f.1–f.6 trec, haiku_1 6 / 6 «corespunde»), E = registrele și dovezile finale; publicarea prin publica_lot.sh. Rămân: C252, C254 (lotul de unelte), AC248, C259 (17.5-F15). Raportul `~/lot_17_5_F17_raport.md`, ZIP `~/lot_17_5_F17.zip`, dosarul extern `~/dovezi_17_5_F17/`. Detalii: DECIZII «Lotul 17.5-F17».
## LOTUL 17.5-F16 (produs, 30.11–01.12.2026) — continuarea F14 sub nume nou: arborele întreg al lui S c26a0b0f plus cele două probe fixe ale pct. 3 (patch-ul arhitectului teste_fixe_17_5_F16.patch); ramura `lucru/lot17-5f16` (worktree `~/iconta_lot17_5f16`), bază main b8307fd2 (E_F11) — OPRIT NEPUBLICAT după poarta roșie pe C 13b1f252
- Commituri: P0 `babfd84a` (pragurile F16 octet cu octet, baza.json refolosită din S — 13dc01b7…, 2.002 noduri, R021 / R027 —, oracolul, parcursul, R11 rc 0 pe 307 căi, «inainte» pe E: f.1–f.6 trec, f.7 / f.8 pică, restaurarea la intrare rc 0), preluarea `100cd550` / `b947c3f9` / `496505d1` (= commitul de preluare; `verifica_preluare … preluare` TRECE; arborele = S + căile F16), P = C `13b1f252` (patch-ul pct. 3 cu git apply, numai cele două SHA-uri din manifest; arborele S + cele trei căi = 4cbe903a, cel calificat).
- Pe C: R12 20 / 0 / 0 (C259: «Bancă F1» 603×590, date din copia clonată), REAL 27 / 27 (cititorul faza C rc 0), `test_contract_f12` 318 / 318 + «ACOPERIRE F12: TRECE (318 noduri)», `verifica_preluare … candidat` TRECE. Poarta 1: ROȘU — 2.259 de teste, pytest 2.149 / 0 pică, plasa 107 / 109 (cele două probe ale pct. 3, REAL F12, R021, R027 trec); regresii `e2e_cabinet_17_5_M.py` (a.7) și `e2e_fundatie_17_5_F6.py` (C260: pică identic și pe E la 01.12 — depind de data calendarului); pragurile poarta_verificator 138 s > 110 și poarta_pytest 785 s > 702 depășite (jobul cron al veghii arhitectului suprapus cu începutul porții) → candidat oprit (AC197). «dupa» pe C: f.1–f.6 trec, f.7 / f.8 pică (C261: rândurile F1A11 / F1A9 nu intră în fereastra 1366×768; parcursul nu derulează); haiku_1: f.1–f.6 «corespunde», f.7 / f.8 «nejudecabil».
- Pentru lotul următor: produsul C e întreg (nicio picătură a lotului); de decis C260 (cele două teste ale plasei după data de azi), C261 (parcursul / oracolul f.7–f.8) și pornirea porții în afara ferestrei veghii (:X0 / :X5). Rămân deschise AC248, C252 (restaurările lotului: toate rc 0, permisiunea nefolosită), C254. Raport `~/lot_17_5_F16_raport.md`, dosarul extern `~/dovezi_17_5_F16/`. Detalii: DECIZII «Lotul 17.5-F16».

## LOTUL 17.5-F14 (produs, 30.11.2026) — continuarea F12 / F13 sub nume nou: produsul S 0a874740 cu registrele K bb4ce096 și corecțiile F14 (h.21, AC247, 502.2, R2, vigoarea, REAL bd54998a); ramura `lucru/lot17-5f14` (worktree `~/iconta_lot17_5f14`), bază main b8307fd2 (E_F11) — OPRIT NEPUBLICAT înaintea porții (C257, C258)
- Faza: P0 `07cf94c7` (pragurile F14 octet cu octet, baza.json refolosită din K / S, oracolul, parcursul, R11 rc 0, «inainte» pe E: f.1–f.6 trec, f.7 / f.8 pică; restaurarea la intrare rc 0), preluarea `afe3a426` / `788af976` / `4a2c5add` (= commitul de preluare, `verifica_preluare … preluare` TRECE), P `6d80cb92` (corecțiile F14, REAL pe index 27 / 27 trec), P2 `af2458d6` (punctele temeiurilor `impozit_dividend_pj`), apoi registrele și dovezile (diagnosticul plasei pe P2: 40 / 43 trec; R027 reparat în test). Poarta nu a pornit: C257 (`e2e_actiune_principala_17_5_D.py` cere zero principali în Mișcări) și C258 (`e2e_fundatie_17_5_F11.py` g.7 cere prima configurare la o firmă cu serie) contrazic F12 pct. 6 / pct. 5 b și nu sunt pe plasa_modificabile / în fisiere_permise.
- Pentru lotul următor: arhitectul pune cele două probe pe plasa_modificabile și în fisiere_permise (sau decide altfel comportamentul); restul e gata: REAL r2 27 / 27 pe index, proba țintită completă (h.26 citește diagnosticul F14), R11 rc 0. Nerulate: R12 (textul tăiat la 3 rezoluții), REAL și proba țintită pe C, verificarea acoperirii, poarta, «dupa» / haiku_1.
- Rămân deschise: AC248 (listele goale ale ferestrelor de operațiuni, piesa cadru.js:74, lotul de consolidare DS), C252 (lotul de unelte V), C254 (`scripts/vigoare_articol.py` taie articolele la un «Articolul …» citat într-o notă). Raport `~/lot_17_5_F14_raport.md`, ZIP `~/lot_17_5_F14.zip`, dosarul extern `~/dovezi_17_5_F14/`. Detalii: DECIZII «Lotul 17.5-F14».

## LOTUL 17.5-F13 (produs, 30.11.2026) — continuarea F12 (S 0a874740) sub nume nou; ramura `lucru/lot17-5f13` (worktree `~/iconta_lot17_5f13`), bază main b8307fd2 (E_F11) — OPRIT NEPUBLICAT în preluare (3 din 7)
- Commituri: P0 7f5a060f (pornirea: praguri, baza refolosită, oracol, R11, «inainte» f.1–f.6 trec / f.7–f.8 pică, restaurarea rc 0), fb0b0e17 (registre S), 5a5ea2d4 (dovezi F12), fc34d317 (teste S).
- Oprit: hook fc34d317 171 s > max hook 130 (proces străin `grep -o CHITANȚA…` pe anaf_surse, ~97% CPU în fereastra hook-ului). De preluat din S: scripturile, anaf_surse/, serverul (core, main.py, catalogul), interfața (static/, DS, verificator). Apoi corecțiile F13 pct. 3–5, REAL, poarta. Raport `~/lot_17_5_F13_raport.md`.

## LOTUL 17.5-F12 (produs, 30.11.2026) — toate restanțele Pilotului (AC241, AC238.b, AC234, AC243, AC245, inventarul la dată, probele F8, 501.1–501.4, 502.1–502.4, Mișcări, AC242 / R021 / R027 / e.6, diagnosticul plasei); ramura `lucru/lot17-5f12` (worktree `~/iconta_lot17_5f12`), bază main b8307fd2 (E_F11) — OPRIT NEPUBLICAT, înaintea porții
- Faza: P0 `83583f6d` (pragurile F12 octet cu octet, baza.json pe E: 2.002 teste, R021 / R027; oracolul, parcursul, cititorul, acoperirea, anexa, R11 rc 0; «inainte» pe E: f.1–f.6 trec, f.7 / f.8 pică — minusul storno; REAL pe E: cititorul faza E rc 0), P (produsul, testele, registrele; vezi DECIZII «Lotul 17.5-F12»).
- Oprire: delta de catalog a anexei (F269–F286, LIVE) cere (1) clasificarea pe pagina publică a funcțiilor (`genereaza_grupe_functii.py`, F278 / F283 / F286 fără cuvânt-cheie) și pe roluri (`core/ansamblu.py`, F269–F275), fișiere în afara `fisiere_permise`; (2) roșește prin construcție proba fixă a plasei `frontend_test/e2e/e2e_ajutor_17_5_R2.py` (rândul 35 al manifestului, verde pe bază): inventarul ID-urilor înghețat la R2 (`docs/dovezi/17_5_R2/`) nu admite ID-uri noi. Plus două gărzi ale registrului de cote cu prag fix în afara listei (`core/test_citate_verbatim.py::VERBATIM_BASELINE` 78 → 86, `core/scan_valoare_in_citat.py` numeralele în litere). Toate patru sunt în P, numite în raport la E.
- Pentru lotul următor: arhitectul decide lista permisă (cele patru fișiere) și forma probei R2 față de rândurile noi de catalog (referința `docs/dovezi/17_5_R2/` sau `plasa_modificabile`); `frontend_test/e2e/e2e_lot17_5_f12.py` (318 noduri) e scris, nerulat; poarta, REAL pe C, acoperirea și verificatorul independent nu s-au rulat.

## LOTUL 17.5-F11 (produs, 29.11.2026) — constatările retestului de pe iconta.eu (AC237, AC238, AC238.a, AC239, AC240, AC242, AC219.1): «←» după intrarea directă din cabinet, antetul «Detaliu firmă», un singur principal în Registrul de evidență fiscală, semnul «?» la titlu, «Schimbă seria / numerotarea»; ramura `lucru/lot17-5f11` (worktree `~/iconta_lot17_5f11`), bază main b2ff68ba (E = 17.5-F8)
- Faza: P0 `c8ef45d6` (pragurile F11, baza.json pe E: 2.001 teste, R021 / R027; oracolul, parcursul, cititorul, R11 rc 0; «inainte» pe E f.1–f.6 trec; REAL r4 pe E = predicția: g.1, g.8 trec, g.2–g.7 pică), P `497f17b4` (produsul: `nav.deschideLaFirma` și pasul `auto` în navigator, AC240, AC242, semnele «?», piesa `.btn-link`; DS v2.138, garda `reguli_f11`, testele; REAL pe P g.1–g.8 trec, probele țintite 14 / 14; plasa fixă în diagnostic 106 trec, R021 / R027; R12 19 / 0 / 0), C `0ca78349` (registrele și probele; poarta unică VERDE: 2.016 teste, 0 regresii, R021 / R027; 91 / 581 / 3.443 s; REAL pe C g.1–g.8 trec; «dupa» f.1–f.6 trec; haiku_1 6 / 6 «corespunde»), E = dovezile finale, publicarea prin publica_lot.sh. Pentru arhitect: `core/test_lot10_rezumat_fix.py` (ancorele vechi ale lui `aj-adauga` / `rf-adauga`) și textele de ajutor ale ferestrelor din `FARA_AJUTOR_F11`. Raportul `~/lot_17_5_F11_raport.md`, ZIP `~/lot_17_5_F11.zip`, dosarul extern `~/dovezi_17_5_F11/`. Detalii: DECIZII «Lotul 17.5-F11».
## LOTUL 17.5-F8 (produs, 29.11.2026) — constatările Pilot C9 AC214–AC236 (stocul la CMP, bara globală, remediul statului, emiterea deodată, Produse, Salariat nou, Bancă, Mișcări, minusul tipografic); ramura `lucru/lot17-5f8` (worktree `~/iconta_lot17_5f8`), bază main f7b6b519 (E = 17.5-F10)
- Faza: P0 `48ae8261` (pragurile F8, baza.json pe E: 2.000 de teste, R021 / R027; oracolul, parcursul, cititorul, R11 rc 0; «inainte» pe E f.1–f.6 trec), P `2d4b7053` (produsul, DS v2.137, garda F8, testele; REAL pe P: e.1–e.12 trec; probele țintite 24 / 24 pe P, 19 / 22 pică pe E), P2 `a83be6ba` (AC221 în ecranele constatării, `bani` ca pe bază: plasa fixă), C `1485da62` (registrele și probele; poarta unică VERDE: 2.024 de teste, 0 regresii, R021 / R027; 91 / 585 / 3.300 s; REAL pe C e.1–e.12 trec; «dupa» f.1–f.6 trec; haiku_1 6 / 6 «corespunde»), E = dovezile finale, publicarea prin publica_lot.sh. Raportul `~/lot_17_5_F8_raport.md`, ZIP `~/lot_17_5_F8.zip`, dosarul extern `~/dovezi_17_5_F8/`. Detalii: DECIZII «Lotul 17.5-F8».
## LOTUL 17.5-F10 (produs, 28.11.2026) — continuarea lui 17.5-F7 sub nume nou (Emite factură: AC203–AC207, 792.1; C248 / C249 reparate de arhitect; testul 109 scos); ramura `lucru/lot17-5f10` (worktree `~/iconta_lot17_5f10`), bază main b3f4a7f4 (E = 17.5-F9)
- Faza: P0 `ad21b275` (pragurile F10, baza.json din F7 — commit_baza = E —, oracolul F10, parcursul și cititorul arhitectului, R11 rc 0, «inainte» pe E f.1–f.6 trec), P `375b3f28` (produsul P 0dd1b23e fără e2e_bloc_d.py + REAL reparat; REAL pe P e.1–e.7 trec), `ad474216` (regula CLAUDE.md §10 cu registrele), P2 `f7c136b6` (C250, C251, jetoanele; pe P2: REAL e.1–e.7 trec, martorii 4 / 4, R12 19 / 0 / 0 — numele cabinetului scurtat cu «…» la 603 px, decizia AC207), C `9c183865` (registrele și probele; poarta unică VERDE: 2.005 teste, 0 regresii, R021 / R027; 89 / 558 / 3.181 s; REAL pe C e.1–e.7 trec; «dupa» f.1–f.6 trec; haiku_1 6 / 6 «corespunde»), E = dovezile finale, publicarea prin publica_lot.sh. Raportul `~/lot_17_5_F10_raport.md`, ZIP `~/lot_17_5_F10.zip`, dosarul extern `~/dovezi_17_5_F10/`. Detalii: DECIZII «Lotul 17.5-F10».
## LOTUL 17.5-F7 (produs, 28.11.2026) — Emite factură (AC203–AC207, 792.1) și testul 109; ramura `lucru/lot17-5f7` (worktree `~/iconta_lot17_5f7`), bază main b3f4a7f4 (E = 17.5-F9) — OPRIT NEPUBLICAT; produsul continuat de 17.5-F10
- Faza: P0 `68aacd7e` (baza.json pe E: 1.999 teste, R021 / R027; oracolul, parcursul, cititorul, R11 rc 0; «inainte» pe E f.1–f.6 trec), P `0dd1b23e` (produsul AC203–AC207, 792.1, pct.8; DS v2.136; garda F7-ANTET; clasificarea bifei în `scripts/scan_selecturi_ecrane.py`), apoi registrele și dovezile. REAL pe P: e.1–e.3, e.5–e.7 trec; e.4 pică numai pe `near` (C248, testul arhitectului). Poarta nu a rulat. Oprire: C249 (`scripts/scan_selecturi_ecrane.py` în afara `fisiere_permise`) și C248. Raportul `~/lot_17_5_F7_raport.md`, dosarul extern `~/dovezi_17_5_F7/`. Detalii: DECIZII.
## LOTUL 17.5-F9 (produs, 28.11.2026) — continuarea lui 17.5-F6 sub nume nou (produsul C2 49462ffc: 501, 502, AC202, „▾ detalii”, secțiunea «Consultanță», corecția 1, C246, C247), pe baza 17.5-U2; ramura `lucru/lot17-5f9` (worktree `~/iconta_lot17_5f9`), bază main a6336243 (E = U2)
- Faza: P0 `4a49e600` (pragurile F9, baza.json din F6 — commit_baza = E, manifestul lui E —, oracolul F9, «inainte» pe E f.1–f.6 trec, registrele și dovezile F5 / F6), preluarea C2 în commiturile `d0bfadba` (testele), `5c780b54` (static), `08889260` (core); căile de produs = C2 (diff gol). REAL pe E = predicția (e.2, e.4, e.6, e.8, e.9 pică); testele lotului 99 / 99; R11 rc 0. C `4052054e` (registrele, regula CLAUDE.md §10); pe C: limitele 8 / 8 respectă 1a, REAL e.1–e.9 trec, poarta unică VERDE (2.104 teste, 0 regresii, R021 / R027; 91 / 621 / 3.203 s), «dupa» f.1–f.6 trec, haiku_1 6 / 6 «corespunde»; E = dovezile finale; publicarea prin publica_lot.sh (backup `~/backup_17_5_F9/`). Raportul `~/lot_17_5_F9_raport.md`, ZIP `~/lot_17_5_F9.zip`, dosarul `~/dovezi_17_5_F9/`. F6 rămâne oprit nepublicat (ramura `lucru/lot17-5f6u` neatinsă). Detalii: DECIZII.md «Lotul 17.5-F9».
## LOTUL 17.5-U2 (unelte, 28.11.2026) — excepția numerică unică aprobată la „max hook” (recipisa F6, amprenta 3c6fbf70…) în scripts/publica_lot.py; ramura `lucru/lot17-5u2` (worktree `~/iconta_lot17_5u2`), bază main 6ad08381 (C9)
- Faza: baza U2 pe C9 (`poarta_lot.sh --baza`: 1.998 teste, R021 / R027), C `28aca62a` = codul + probele `core/test_exceptie_hook_17_5_U2.py` + registrele; poarta U2 pe C VERDE (2.033 de teste, 0 regresii, 35 noi verzi); E = registrele; publicarea prin publica_lot.sh (backup `~/backup_17_5_U2/`). Limitele 501 / 502 pe copia C1: 5 din 8 subcazuri încalcă decizia 1a (DECIZII «Lotul 17.5-U2»), deci F6 se oprește nepublicat; dovezile în `~/dovezi_17_5_F6/limite_F6b/`. Arhiva F6 de la oprire (raport, ZIP, semnal, stare, praguri, oracol, dovezi H1, cu amprente): `~/dovezi_17_5_U2/arhiva_F6_oprire/`; referințele `refs/arhiva/17_5_F6/C1` și `/H1`. Urmează continuarea 17.5-F6 pe U (comanda 17.5-U2 pct.5–7). Raportul `~/lot_17_5_U2_raport.md`. Detalii: DECIZII.md «Lotul 17.5-U2».
## LOTUL 17.5-F6 — CONTINUAREA PE U (corecția 1, 28.11.2026): ramura `lucru/lot17-5f6u` (worktree `~/iconta_lot17_5f6u`), bază main a63362435f5a (U = 17.5-U2 publicat)
- Faza: P0' `ea57961e` (baza F6 pe U: 1.998 teste, R021 / R027; «inainte» pe U f.1–f.6 trec; REAL pe U = predicția bazei; dovezile H1), C2 = produsul C1 + corecția 1 (PJ, T5, acordarea împrumutului, M1 cu mai mulți asociați, M5 estimare, C246 / C247) + registrele (501.1–501.4, 502.1–502.4); proba limitelor 8 / 8 pe produsul lui C2; apoi poarta 2 pe C2, «dupa» și haiku_1 pe C2, H2, publicarea prin publica_lot.sh. Detalii: DECIZII «Lotul 17.5-F6 — corecția 1 și continuarea pe U».

## LOTUL 17.5-F6 (produs, 28.11.2026) — continuarea lui 17.5-F5 (501, 502, AC202, „▾ detalii”) și secțiunea «Consultanță» a cabinetului; ramura `lucru/lot17-5f6` (worktree `~/iconta_lot17_5f6`), bază main 6ad08381 (C9), sursa preluării S = ed2c910d (F5)
- Stare: preluarea `e39489f1` (arborele lui S), apoi candidatul C (produsul F6, testele, registrele, dovezile). Dosarul extern: `~/dovezi_17_5_F6/`; raportul `~/lot_17_5_F6_raport.md`; ZIP `~/lot_17_5_F6.zip`.
- Pentru lotul următor: cerințele 501 / 502 rămase deschise (DECIZII «Lotul 17.5-F6», ultimul paragraf) cer decizii sau valori ale arhitectului: regimul PJ, votul fără unanimitate, T5, alin. (2³), M1, M2 (plafonul voucherelor), M4 (sursa întreprinderilor legate), M5. Diagnostic: `sh docs/dovezi/17_5_Q9/rulare_8019.sh --restaureaza <ies> --doar=…`; copia izolată: Postgres privat din `~/backups_test/iconta_test.dump` (port 55432) pentru `scripts.scan_dependente` și pentru testele core pe bază.

## LOTUL 17.5-F5 (produs, 27.11.2026) — funcțiile 501 (hotărârea AGA, Word și PDF) și 502 (Consultanță fiscală, M1–M5), AC202, «▾ detalii»; ramura `lucru/lot17-5f5` (worktree `~/iconta_lot17_5f5`), bază main 6ad08381 (C9) — OPRIT NEPUBLICAT
- Faza: P0 `543cb2af` (baza.json 1998 / R021, R027; intrările normative; REAL pe C9 = predicția; «inainte» f.1–f.6 trec), P `d443ecd6`, P2 `adb7089b`, P3 `1a35b5b3` (produsul și testele; REAL pe P2: cititorul în faza C dă e.1–e.8 trec; pytest-ul porții în diagnostic, după P3: verde), C = registrele și dovezile diagnosticului. Poarta NU a rulat.
- Oprire: `frontend_test/e2e/e2e_pilot_x06.py` (plasa fixă) cere 37 de carduri pe F1; cardul «Consultanță fiscală» (Cabinet 6, REAL e.4) aduce 38 — fișierul nu e în `fisiere_permise` / `plasa_modificabile`; `e2e_bara_jos.py` (BB6) cere fereastra nouă în `docs/dovezi/17_5_H/harta_bara_jos.txt` (a arhitectului). Plasa întreagă în diagnostic pe P3: 101 verzi, roșii numai R021, R027, X06, BB6. Reluare: arhitectul adaugă fișierul (și, dacă vrea, `DEPENDENTE_P2.md` + `masuratori/p2/` pentru secțiunea «Consultanță» a cabinetului, `core/test_fara_functii_noi.py` cu numărul rutei Q12 `operatiune-n`), apoi un lot nou din coadă pe acest cod. Raportul `~/lot_17_5_F5_raport.md`, dosarul extern `~/dovezi_17_5_F5/`. Detalii: DECIZII.md «Lotul 17.5-F5».

## LOTUL 17.5-C9 (produs + unelte, 26.11.2026) — consolidarea regulilor Pilot (DS v2.134, matricea PC9), verificatorul pe toate ecranele, unealta de măsurare Pilot, C-ghid (dividende), AC200 / AC201; ramura `lucru/lot17-5c9` (worktree `~/iconta_lot17_5c9`), bază main 31181eec (E12)
- Stare: P0 `523f670a`, P `41c51c89`, C `79b766bd` (poarta 1 ROȘU: garda TVA unică pe `ghid_poarta`), C2 `a923e34b` (corectura; poarta 2 VERDE: 2.087 de teste, 0 regresii, R021/R027; REAL pe C2 e.1–e.3 trec; «dupa» 2/2, haiku_1 2/2 «corespunde»), E = dovezile finale; publicarea prin publica_lot.sh (backup `~/backup_17_5_C9/`).
- Faza: P0 (baza.json pe E12, intrările normative octet cu octet, REAL al lanțului pe E12: e.1 trece / e.2 pică / e.3 trece, «inainte» f.1, f.2 pe E12), P (produsul, uneltele, DS, ghidul, testele), C (registrele și probele), poarta unică pe C, «dupa» și haiku_1 pe C, E = dovezile finale, publicarea prin publica_lot.sh. Raportul `~/lot_17_5_C9_raport.md`, ZIP `~/lot_17_5_C9.zip`, dosarul extern `~/dovezi_17_5_C9/`. Predare către F501 / F502: DS cap.4–9 (ancorele PC9), `verificator_conformitate.py` (C9-*), `scripts/masurare_pilot.py` (comanda și schema în docstring; exemplul în `docs/dovezi/17_5_C9/masurare/`). Rămân la Costin: F179 real (factura nouă către 55229657), AC193, AC195 live, X02, alegerea formei titlului la celelalte declarații (D1). Detalii: DECIZII.md «Lotul 17.5-C9», DEFICIENTE.md «Constatările lotului 17.5-C9».

## LOTUL 17.5-Q12 (produs, 26.11.2026) — cele 45 de celule Pilot 0 pe E11, dependențele și AC189 / AC191–AC197; ramura `lucru/lot17-5q12` (worktree `~/iconta_lot17_5q12`), bază main 19fea1b4 (E11)
- Faza: P0 `4b5243cd` (baza.json pe E11: 1996 teste, R021/R027; intrările normative; REAL r2 al lanțului pe E11 e.1 trece / e.2 pică / e.3 trece; «inainte» f.1, f.2, a.1 trec), P `1a6f53cb` (produsul și testele lotului), C12 `7081bda7` (titlul lunii F028 / 727.2, registrele; poarta unică VERDE: 2030 teste, 0 regresii, R021/R027; REAL pe C12 e.1–e.3 trec; proba: 45 de celule 1, 10 «-»), «dupa» (code) 3/3 și haiku_1 (f.1, f.2 corespunde; a.1 nejudecabil) pe C12, E12 = dovezile finale, publicarea prin publica_lot.sh. Raportul `~/lot_17_5_Q12_raport.md`, ZIP `~/lot_17_5_Q12.zip`. După publicare: acțiunile lui Costin F179 / X02 (FINAL.11), operația live AC195, decizia AC193 și remăsurarea celor 540 de poziții pe versiunea servită (Claude). Notele lucrului și martorii probei: `~/dovezi_17_5_Q12/`. Detalii: DECIZII.md «Lotul 17.5-Q12», DEFICIENTE.md «Constatările lotului 17.5-Q12».

## LOTUL 17.5-Q11 (produs, 26.11.2026) — publicarea codului verificat în 17.5-Q10 (produsul și testele lui C2 30ecf5e2, fără nicio schimbare de produs); ramura `lucru/lot17-5q11` (worktree `~/iconta_lot17_5q11`) din E10 38118d4c, bază main 830d7c55 (E_Q9)
- Faza: C11 = E10 + pragurile Q11 (copia înghețată de coadă) + dovezile Q11 (baza.json preluat din Q10 cu același SHA 5d82c6f1…, pașii și parcursul normative, lista R11, «inainte» pe E_Q9: f.1, f.2 trec, a.1 pică; REAL de pregătire al lanțului pe E_Q9: e.1 trece, e.2 pică, e.3 trece) + registrele; poarta completă unică pe C11 `335a8049` VERDE (1999 teste, 0 regresii, R021/R027; 87 / 562 / 2.975 s în jurnal), «dupa» (code) 3/3 trece și haiku_1 (f.1, f.2 «corespunde»; a.1 «nejudecabil», interval_px) pe C11, REAL pe C11 e.1–e.3 trec; E = dovezile finale, o singură `publica_lot.sh`. Controlul identității: `~/ghid_incoming/control_continuare_17_5_Q11.py` (pregatire / candidat / publicare). Dosarul extern: `~/dovezi_17_5_Q11/` (diff-urile și SHA-urile). AC191–AC197 și remedierile Pilot aparțin lotului următor; retestul pe ecran după publicare revine lui Claude. Detalii: DECIZII.md «Lotul 17.5-Q11».


## LOTUL 17.5-Q10 (produs, 25.11.2026) — pozițiile Pilot rămase după 17.5-Q9 (96 de celule, acceptare_17_5_Q10.tsv); ramura `lucru/lot17-5q10` (worktree `~/iconta_lot17_5q10`), bază main 830d7c55 (E_Q9)
- Faza: P0 `7b602782` (baza.json, intrările normative, REAL al lanțului, «inainte» pe E), P `3150717b` (produsul), P′ `452d6256` (X02 Esc + probele pe P și pe E), C `afb01a4a` (F179, registrele; poarta 1 ROȘU: 2 regresii de lot), C2 `30ecf5e2` (cele două schimbări retrase; reluarea REIA_CURAT; poarta 2 VERDE: 1999 teste, 0 regresii, R021/R027), pe C2 «dupa» 3/3 trece și haiku_1 (f.2 corespunde; f.1, a.1 nejudecabil), E = dovezile finale. **OPRIT NEPUBLICAT** (26.11.2026 00:02): publica_lot.sh STOP — pragul poarta_verificator 114 s > 105 s (poarta 1); de hotărât de arhitect. Proba candidatului: `docs/dovezi/17_5_Q10/e2e_probe_q10.py` (rulată cu `rulare_8019.sh --restaureaza <ieșire> --doar=../../docs/dovezi/17_5_Q10/e2e_probe_q10.py`; pe E cu `--arbore` dintr-un worktree al lui E). Deschise cu motiv: vezi DEFICIENTE «Constatările lotului 17.5-Q10» și raportul `~/lot_17_5_Q10_raport.md`. Detalii: DECIZII.md «Lotul 17.5-Q10».

## LOTUL 17.5-Q9 (produs, 25.11.2026) — închiderea Pilotului într-o singură comandă (produsul C2 289f094f al lui 17.5-Q8 pe E_R2, P2 și REAL reparate); ramura `lucru/lot17-5q9` (worktree `~/iconta_lot17_5q9`), bază main 7d953658 (E al lui 17.5-R2)
- Faza: P0 `3f339c48` (baza.json, intrările normative, REAL și «inainte» pe E), P `751c21b5` (produsul C2 + patch-urile Q9 + C238), P′ `fa6436af` (C239 + F045), C `10c35128` (registrele și probele pe candidat; poarta VERDE: 2006 teste, 0 regresii, restanțe R021/R027), haiku_1 (f.1, f.2 «corespunde»; a.1 «nejudecabil») și «dupa» 3/3 pe C, E = commitul dovezilor finale, publicarea prin publica_lot.sh. După publicare: cele trei acțiuni ale lui Costin (F126 factura B2B din FISCALOS, F179 factura furnizorului la CUI 55229657, X02 prima autentificare junior) și remăsurarea celor 540 de poziții de către arhitect. Detalii: DECIZII.md «Lotul 17.5-Q9», raportul `~/lot_17_5_Q9_raport.md`. Q7 și Q8 rămân oprite nepublicate (worktree-urile neatinse).

## LOTUL 17.5-R2 (produs, 24.11.2026) — ajutorul contextual și curățenia registrului (produsul lui 17.5-R transferat din C istoric 6ec13eeb + corecția F043/F011); ramura `lucru/lot17-5r2` (worktree `~/iconta_lot17_5r2`), bază main ac99aaec (E al lui 17.5-Q6)
- Faza: P0 `d65da29d` (baza.json pe E, intrările normative, REAL/B4/c11b ale pregătirii, «inainte» pe E), transferul `d03db525` (51 de căi), P `787c9c36` (corecția celor două celule), C `eedd3b75` (registrele și probele pe P: e.1–e.5 trec; 308 și 276 trec; text tăiat 0/0/0; poarta VERDE: 1999 teste, 0 regresii), haiku_1 pe C 4 «corespunde» + 6 «nejudecabil» (ID-ul semnului nu se vede), «dupa» 10/10, E = commitul dovezilor finale; publicarea prin publica_lot.sh. Eroare posibilă de text raportată arhitectului: F109 (cont gratuit). Detalii: DECIZII.md «Lotul 17.5-R2».

## LOTUL 17.5-Q6 (produs, 23.11.2026) — Comanda 3 după Q (865/726/742, 864, P-F019-S, 867, r61, 848, 737, P-F172, P-F179, P-X02); ramura `lucru/lot17-5q6` (worktree `~/iconta_lot17_5q6`), bază main aca6f828 (E al lui 17.5-Q4)
- Faza: P0 `50177633` (praguri, baza.json nou pe E, oracolul B4, pachetul arhitectului, REAL r5, «inainte» 5/5), P `9405de3f` (DS v2.130: 865/726/742, F025-S, 867, P-F019-S; C237 consemnată; martorii E), C `42992f3f` (registre, matricea textului tăiat 0/0/0; poarta VERDE: 1993 teste, 0 regresii), haiku_1 5/5 «corespunde», «dupa» 5/5, martorii C în afara depozitului (în ZIP; matricea: reparat 13, trece pe E 4), E = commitul dovezilor finale. Pilot: țintă neatinsă (scorul cere re-proba F081/F089). Nerezolvate cu motiv: 864, 737, P-F172 (C237). Raportul `~/lot_17_5_Q6_raport.md`; publicarea cere acordul lui Costin pe perechea C/E. Detalii: DECIZII.md «Lotul 17.5-Q6».

## LOTUL 17.5-Q4 (produs, 23.11.2026) — Comanda 2 după Q (modelele DS aprobate de Costin, C235, 854 și cele 23 de ID-uri); ramura `lucru/lot17-5q4` (worktree `~/iconta_lot17_5q4`), bază main 566226fa (E al lui 17.5-Q5)
- Faza: P0 `76a32856` (praguri, baza.json nou pe E Q5, oracol, testul/parcursul/bilanțul/cititorul arhitectului, plasa 32 de intrări, «inainte» pe E: a.1 pică), P `e4938e81` (DS v2.129 + produsul: C235, 854, DS-814, 853, 866, AC187, 800, 865/726/742), C `0ddeacdc` (poarta 1 ROȘU: e2e_declaratii_17_5_J, cauza 865/726/742), C2 `de6569f59e1de2cdeffc02b4b52c0be446a1c27f` = 865/726/742 anulate; poarta 2 VERDE pe C2 (10:23, 1992 teste, 0 regresii, R021/R027); haiku_1 8/8 (Haiku 7 «corespunde», 1 «nejudecabil»), «dupa» 8/8; E = dovezile finale; Nerezolvate cu motiv: 864, P-F019-S, 867, r61-F025-S, 865/726/742; nejudecate / neexecutate: 737, 848, r61-F043/F078-F080/F085, P-F172, P-F179, P-X02. Detalii: DECIZII.md «Lotul 17.5-Q4», DEFICIENTE.md «Constatările lotului 17.5-Q4», raportul `~/lot_17_5_Q4_raport.md`; publicarea cere acordul lui Costin pe perechea C/E.

## LOTUL 17.5-Q5 (produs, 22.11.2026) — calificarea produsului C2 al lui 17.5-Q3 (fb5208ee) pe identitate proprie; ramura `lucru/lot17-5q5` (worktree `~/iconta_lot17_5q5`), bază main c3253235 (E al lui 17.5-Q2)
- Faza: P0 `560d92f1` (praguri, baza.json din Q3, oracol, testul/parcursul/bilanțul arhitectului, plasa 31, «inainte», proba_contract verde), P `7a5dce04` (cele 23 de fișiere din C2, bloburi identice), C `86d01984f3501f66f727940f6cae45ec04ae582e` (registrele cu proveniență + probele pe P: regresiile pilot_39/X09 verzi, e.1/e.2/e.4/e.5 trec, matricea 0/0/0, verificatorul de design fără litere noi, bilanțul Pilot 1/45 → 2/45); poarta VERDE pe C (23:17:01, 1991 teste, 0 regresii, restanțe R021/R027/R037); haiku_1 8/8 «corespunde»; «dupa» întreruptă la f.4 (restaurare cu 8019 pornit), diagnosticul extern 8/8 «trece»; E = commitul dovezilor finale. Raportul `~/lot_17_5_Q5_raport.md`; publicarea cere acordul lui Costin pe perechea C/E. Q3 rămâne oprit nepublicat (ramura și ZIP-ul păstrate); Q4 urmează după Q5. Detalii: DECIZII.md «Lotul 17.5-Q5».

## LOTUL 17.5-Q3 (produs, 22.11.2026) — OPRIT NEPUBLICAT (poarta 1 roșie pe f6792fcb, reluarea refuzată); produsul C2 preluat de 17.5-Q5 — Comanda 1 după Q (21 de deficiențe active + C236; 868 «nu e defect», decizia lui Costin); ramura `lucru/lot17-5q3` (worktree `~/iconta_lot17_5q3`), bază main c3253235 (E al lui 17.5-Q2)
- Faza: P0 `8c09fc4b` (praguri, baza.json nou, oracolul și testul arhitectului, «inainte», reproducerea pe E), P (produsul: 852, 855, 858–863, 761, F172, F252, C236), C (registre și probe pe P), poarta pe C, haiku_1 / «dupa», E. Nerezolvate cu locul în afara perimetrului: 694.1, r61-F122 (piesa `ds_piese.js`); neexecutat: 857. Detalii: DECIZII.md «Lotul 17.5-Q3», `docs/dovezi/17_5_Q3/reproducere_E.tsv`, raportul `~/lot_17_5_Q3_raport.md`.

## LOTUL 17.5-Q2 (produs, 22.11.2026) — continuarea lui 17.5-Q (AC088, AC091, AC093, AC104, AC133, F084-incarca, 749.1) pe codul P al lui Q; ramura `lucru/lot17-5q2` (worktree `~/iconta_lot17_5q2`), bază main b0e9821c (E al lui 17.5-P2)
- Faza: P0 `17cf57e0`, P `8ba7b68d` (produsul Q exportat + corecția 626 + testele + R037), C `9492184ae8b5fac62914aa82992f34638b6179c9` (registrele + probele pe P; poarta VERDE pe C, rularea completă 06:52:14: 1996 teste, 0 regresii, 3 restanțe numerotate R021 / R027 / R037; e2e_ferestre_17_5_Q2: 3 noduri verzi); parcurgerile pe C: haiku_1 (Haiku: 11 «corespunde», a.4 «nu corespunde» → a doua instanță «nejudecabil», 0 STOP) și dupa (code: 12/12 trec); E = commitul dovezilor finale. Raportul `~/lot_17_5_Q2_raport.md`; publicarea cere acordul lui Costin pe C și E. Ramura Q (`lucru/lot17-5q`, worktree `~/iconta_lot17_5q`) rămâne neatinsă. Detalii: DECIZII.md «Lotul 17.5-Q2».

## LOTUL 17.5-P2 (produs, 21.11.2026) — continuarea lui 17.5-P (AC153, AC154; bonul pozat: codul firmei cumpărătoare, verdictul TVA, blocul #d-fiscal), cu migrare declarată; ramura `lucru/lot17-5p2` (worktree `~/iconta_lot17_5p2`), bază main 420b0f13 (17.5-P0)
- Faza: P0 `e2a5cd3d`, P `3a2ae2ba`, C `ae3a5821` (poarta VERDE pe C, rularea completă 19:00:14: 2319 teste, 0 regresii, 2 restanțe numerotate R021 / R027); parcurgerile pe C: haiku_1 (Haiku: f.1–a.3 «corespunde», 0 nejudecabile) și dupa (code: 6/6 trec); E = commitul dovezilor finale (rândurile jurnalului, capturile, ieșirile lansatorului, acest registru). Raportul `~/lot_17_5_P2_raport.md`; publicarea cere acordul distinct al lui Costin pe C și E. Starea publicării: `python3 scripts/jurnal_lot.py publicare-stare 17.5-P2`.
- Pasul operatorului după PASS: prima `sh scripts/publica_lot.sh` iese 75 «AȘTEAPTĂ MIGRAREA 17.5-P2 pe <E> — operația <id>»; apoi, în `~/iconta_nou` cu main = origin/main = E: aprobarea semnată de Costin (lot, C, E, id, digest 43a4c7da…), `./venv/bin/python -m core.migrari_registru backup-inainte --productie core/migrare_bon_cui_cumparator.py`, backupul manual `iconta-backup.service`, `./venv/bin/python -m core.migrari_registru ruleaza --productie core/migrare_bon_cui_cumparator.py`, `sh scripts/publica_lot.sh --confirma-migrare 17.5-P2 <E>`. Q rămâne ținut. Detalii: DECIZII.md «Lotul 17.5-P2».

## LOTUL 17.5-P0 (unelte, 21.11.2026) — publicarea unui lot cu migrare declarată (A–D, B1–B5); ramura `lucru/lot17-5p0` (worktree `~/iconta_lot17_5p0`), bază main 30d485ed (17.5-N4)
- C `36928332` (poarta VERDE), E = registrele. Operatorul unei migrări declarate: prima publicare iese 75 «AȘTEAPTĂ MIGRAREA <lot> pe <E> — operația <id>»; apoi acordul semnat (aprobare.json + .sig în `<git-common-dir>/operatii-migrare/<E>/<id>/`), `python -m core.migrari_registru backup-inainte --productie <fișier>`, `sudo systemctl start iconta-backup.service` (Costin), `python -m core.migrari_registru ruleaza --productie <fișier>`, `sh scripts/publica_lot.sh --confirma-migrare <lot> <E>`. Raportul: `~/lot_17_5_P0_raport.md`. Detalii: DECIZII.md «Lotul 17.5-P0». P și Q rămân ținute.

## LOTUL 17.5-N4 (produs, 20.11.2026) — continuarea lui 17.5-N3 (AC041 cu bara de jos adaptivă, AC050, AC058, AC060, AC061, AC077, AC117, AC118); ramura `lucru/lot17-5n4` (worktree `~/iconta_lot17_5n4`), bază main 6ddc059e (17.5-M4)
- P0 `2b0403de`, P `7d1eabb1` (cele 28 de căi din P_N3 1a5eb318 + cadru.js, patch-ul barei adaptive, versionarea, straturi.py 41, harta e-Transport, SHA pilot X, CLAUDE.md 8019 N4), apoi C (registre, dovezi), complementul de 25 de e2e și poarta pe C, haiku_1 și «dupa», E. Raportul: `~/lot_17_5_N4_raport.md`. Detalii: DECIZII.md «Lotul 17.5-N4». Ramurile N, N2, N3 rămân neatinse.

## LOTUL 17.5-L (produs, 19.11.2026) — portalul clientului, 26 de constatări AC; ramura `lucru/lot17-5l` (worktree `~/iconta_lot17_5l`), bază main a6833622 (17.5-K2)
- P0 `559e4efc`, CLAUDE.md `0b508d9e` (regula v22), P `5838f947` + `e85c6692`, C `043a113ff260ac65b7021b50205196c72eb24a5e` (poarta VERDE), apoi E (haiku_1, «dupa», registre). Raportul: `~/lot_17_5_L_raport.md`. Detalii: DECIZII.md «Lotul 17.5-L». Rămân de făcut de arhitect: `core/test_p7_uc.py` (2 teste) în lista permisă a unui lot următor.

## LOTUL 17.5-K2 (produs, 19.11.2026) — continuarea lui 17.5-K (zece constatări AC); ramura `lucru/lot17-5k2` (worktree `~/iconta_lot17_5k2`), bază main bf81b4e4 (17.5-Z)
- P0 `d7c7d1bb` (praguri, baza, oracol, testul arhitectului, «inainte»), P `e97c830a` (codul K preluat din fbddf964 + test_def_122 actualizat), apoi C, haiku_1/«dupa», E. Raportul: `~/lot_17_5_K2_raport.md`. Detalii: DECIZII.md «Lotul 17.5-K2». Lotul 17.5-K (`lucru/lot17-5k`) rămâne nepublicat, ca istoric.

## LOTUL 17.5-Z (unelte, 18.11.2026) — oprire sigură a serverului de lucru; ramura `lucru/lot17-5z` (worktree `~/iconta_lot17_5z`), bază main 254b3ec1 (17.5-J3)
- P_Z `f66d0a52` (praguri + baza), C `6ec19b13` (cod, gardă, nucleu; poarta VERDE), apoi E_Z (registre). Raportul: `~/lot_17_5_Z_raport.md`. Detalii: DECIZII.md «Lotul 17.5-Z». Următorul: 17.5-K (ținut până la publicarea Z).

## LOTUL 17.5-J2 (produs, 17.11.2026) — J (zece corecții) + J2-R1…R4; ramura `lucru/lot17-5j2` (worktree `~/iconta_lot17_5j2`), bază main aabc1f31 (17.5-X8)
- Stare: P_J2 `dc972549` (dovezi, praguri, «inainte» pe X8), apoi C_J2 (J2-R1/R2/R3/R4 + cascada ?v=); urmează poarta, haiku_1, «dupa», E_J2, publicarea. Raportul: `~/lot_17_5_J2_raport.md`. Detalii: DECIZII.md «Lotul 17.5-J2».

## LOTUL 17.5-J (produs, 17.11.2026) — zece corecții din auditul pe ecran (AC052, AC053, AC109, AC129, AC130, AC134, AC135, AC137, AC139, AC141); ramura `lucru/lot17-5j` (worktree `~/iconta_lot17_5j`), bază main aabc1f31 (17.5-X8)
- P_J (5b522df4): baza.json, oracolul J (14 aserțiuni), praguri, parcurgerea «inainte» (f.* trec, a.* pică din motivul AC). C_J: codul zece corecții + `core/test_17_5_J.py` + `frontend_test/e2e/e2e_declaratii_17_5_J.py` (în plasa fixă) + ruta GET `.../salariati/{id}/baza-cm` (AC109 = 803). Starea publicării: `~/lot_17_5_J_raport.md`.

## LOTUL 17.5-X3 (produs, 16.11.2026) — continuă 17.5-X2 pe codul din S (`00f1de33`); punctele P1–P5, P8, P9; ramura `lucru/lot17-5x3` (worktree `~/iconta_lot17_5x3`), bază main 846960cb
- Cod = S + două teste adaptate (`core/test_rosu_termen_depasit.py`, `core/test_p2_infrastructura.py`), nicio schimbare de produs. Cauza opririi lui 17.5-X2: limita de 150 de minute a bancului (a arhitectului). Starea publicării: `~/lot_17_5_X3_raport.md`.

## LOTUL 17.5-X2 (produs, 16.11.2026) — continuă 17.5-X (oprit nepublicat: două teste în afara listei permise) pe codul din S; punctele P1–P5, P8, P9; ramura `lucru/lot17-5x2` (worktree `~/iconta_lot17_5x2`), bază main 846960cb
- Cod = S (`901930360aa0`) + P (`612285ae`): testele adaptate (p7_v2_scrieri 460, c131 pe două ramuri, pasi.json t.4, de_validat_G (5), core/test_control_preluare.py cazul nou), `static/js/ecrane/control_verdict.js` (`ultimaCerere`, `pastreazaCampulActiv`), `firme.js` (`pe-randuri`), `core/uc_control_fiscal.py` (un refuz), `core/firma_rezumat.py` + `DEPENDENTE_P2.md` (trei tabele), `core/straturi.py` (48), `e2e_cursa_luna_17_5_X2.py` (plasa fixă, rând nou) și cascada `?v=`.
- Ramura `lucru/lot17-5x` și worktree-ul `~/iconta_lot17_5x` rămân neatinse. Starea publicării: `~/lot_17_5_X2_raport.md`.

## LOTUL 17.5-X (produs, 15.11.2026) — auditul Pilot, 7 puncte (P1–P5, P8, P9), ramura `lucru/lot17-5x` (worktree `~/iconta_lot17_5x`), bază main 846960cb — OPRIT, NEPUBLICAT
- Cod gata: P `5fff2ef0` + corecția `luni_comparabile` mutat în `control_fiscal_api.evalueaza_firma` (commitul de după P); testul arhitectului `e2e_pilot_17_5_X.py` pică pe bază (132 s) și trece pe lucru; parcurgerea «inainte» f.* trec, a.* pică; core nou `core/test_pilot_17_5_X.py` (18 teste, verzi). Poarta completă NU a rulat; parcurgerile haiku_1 și «dupa», verificatorul de design «dupa» și matricea textului tăiat NU s-au făcut.
- Oprire: lipsă fișier permis — `core/test_p7_v2_scrieri.py` (clichetul de apeluri repo: 460 față de 463) și `frontend_test/e2e/e2e_lot12_cx2.py` (test_def_c131 cere rândul «D300 … confirmă» scos de a.11). Detalii: DECIZII.md, `docs/dovezi/17_5_X/teste_atinse.txt`, `~/lot_17_5_X_raport.md`.
- Reluare: arhitectul adaugă cele două fișiere în `fisiere_permise` (cu `plasa_modificabile` neschimbat: niciunul nu e în plasă) și, dacă vrea, `core/test_p7_v2_scrieri.py` cu textul «clichetul coboară fiindcă…»; apoi se pornește un lot nou din coadă.

## LOTUL 17.5-I (produs, 13.11.2026) — texte: un singur limbaj pe toate ecranele (28 de constatări AC), ramura `lucru/lot17-5i` (worktree `~/iconta_lot17_5i`), bază main 017285b3
- Corecția 2 (13.11.2026): `static/js/ecrane/firme.js`, fereastra Salariați: linia de sub titlu «Stat de plată · Luna LL/AAAA» (h2 rămâne «Salariați»); P4 `e5060c61`; testele pct.2 verzi, matricea textului tăiat 0 la 3 rezoluții; urmează poarta, parcursurile haiku_1 și «dupa», publicarea.
- Ferestre cu text schimbat: Sinteza zilei, Termene, Consolidare, Cifrele firmei, Asistenți (drepturi), Capacitate («Deschide Asistenți»), Activitatea echipei, Tipare de erori, Salariați, Solicitări client, Bilanț anual, Rapoarte comerciale, Produse (temeiul cotei), Facturi (istoric, Model factură), Import date (balanțe, Solduri inițiale), Leasing, Bancă (semne), Certificat nou (titlul «Datele certificatului»), Declarații (D398, pasul 1), D101 în Supervizor; diferența în verificatorul de design: docs/dovezi/17_5_I/vd_diferenta.txt.
- Piese: `static/js/cadru.js` («Completează: … și încă N câmpuri»; «Deschide Asistenți» în catalogul acțiunii principale), `static/js/plural.js` (`cate`, `dupaNumar` refolosite), `core/coada_api.py` + `core/asistenti_api.py` (eticheta declarației cu perioada declarată). Test nou în plasă: `frontend_test/e2e/e2e_texte_17_5_I.py` (proba arhitectului). Starea publicării: `~/lot_17_5_I_raport.md`.

## LOTUL 17.5-T (unelte, 12.11.2026) — baza e2e curățată (120 → 18 roșii pe cele 49 de fișiere), G2, proba de mediu, proba de contract la începutul porții; ramura `lucru/lot17-5t` (worktree `~/iconta_lot17_5t`), nicio schimbare de produs
- Unelte noi: `scripts/infra_g2.py` (decizia pură G2), `scripts/verifica_lista_17_5_T.py` (garda aserțiunilor), `scripts/calibreaza_17_5_T.py`; `poarta_lib.ruleaza_trepte` (proba de mediu, `dupa_treapta`, `OprirePoarta`), `poarta_rulare.py` (`remasoara_g2`, proba de contract, infra ×3 cu aserțiune repetată), `publica_lot.py` (`proba_contract`, `depasiri_praguri` cu `infra_g2`), `jurnal_lot.py` (`infra_g2`, `marcaje_g2`). Teste: `core/test_unelte_17_5_T.py`.
- Ajutoare de test: `frontend_test/e2e/conftest.py::la_luna_ceruta`, `luna_de_lucru_azi`. Dovezi: `docs/dovezi/17_5_T/` (lista_reconfirmata.tsv, baza_e2e*, dupa_e2e*, instabile/, t3/, proba_mediu*, asertiuni.txt, calibrare_17_5_T.txt).
- Defecte găsite numai în citire: C232 (titlul cozii), C233 (bilanț, An precedent), C234 (#sp-cauta ascuns), C235 (Închidere lună la 1366×768).

## LOTUL 17.5-S (produs, 12.11.2026) — pozițiile Pilot deschise pe ecran (X04, Mișcări, 640.1, 563.1, 738, 752, 749, 603.1, 618.1, 607.1, emiterea pe firmă nouă, F023), ramura `lucru/lot17-5s` (worktree `~/iconta_lot17_5s`), bază main 5adcf61f
- Corecția 1 (12.11.2026): C nou = `75552185` (același cod ca `6468434b` + dovezile corecte), poarta VERDE (rularea 2 din 2, decizia arhitectului), parcurgerile «dupa» și haiku_1 pe el, commit E `656371d2`; starea publicării: vezi `~/lot_17_5_S_raport.md`.
- Stare: cod și teste gata pe ramură; poarta, parcurgerile haiku_1 și «dupa» și publicarea după; vezi raportul `~/lot_17_5_S_raport.md` pentru starea finală.
- Piese: `static/js/ecrane/tabel_note.js` + `validat.js` (coloana «Pregătit de»), `static/js/cadru.js` + `scripts/verificator_design.py` (Mișcări fără principal), `clienti_ecran.js` (`fiseDeAfisat`), `navigator.js` (rândul și insigna clopoțelului), `facturi_ecran.js` (pastila «fără scadență»), `firme.js` (statul cu «Diurnă peste plafon», `documentMiscare`, motivele liniilor Băncii), `control_verdict.js` (`motivFaraEticheta`), `core/uc_tenants.py`, `core/jurnal_api.py::raport_z_iso_afisat`, `core/capital_social.py` + `core/facturi_api.py` + `emitere_ecran.js` + `date_firma.js` (mesajul unic de lipsuri și marcarea câmpurilor), `static/stil.css` (linia facturii la 643×590).
- Teste: `core/test_pozitii_pilot_17_5_S.py` (15), `frontend_test/e2e/e2e_pilot_17_5_S.py` (proba arhitectului, în plasa fixă), `e2e_actiune_principala_17_5_D.py` actualizat (Mișcări: niciun principal), manifestul cu sha256 nou.
- Deficiențe: 797–800 noi; 640.1, 563.1, 603.1, 618.1, 607.1; 738, 749, 752 în «reparat, fără dovadă pe ecran» (închiderea o dă retestul arhitectului); 619 și 609 neschimbate, cu o linie spre pct.4.

## LOTUL 17.5-O (produs, 11.11.2026) — ferestre care spun adevărul (AC080, AC081, AC108, AC143, AC180, AC181, AC182, AC183), ramura `lucru/lot17-5o` (worktree `~/iconta_lot17_5o`), bază main 5d79070a
- Piese: `static/js/carduri.js` (`siraCarduri` primește `{ sageataSimpla }`), `static/js/navigator.js` (`_butonInapoi`: fără «←» la lat «mic», săgeată simplă la ferestrele de card), `static/js/cadru.js` (`_nuSeMuta`: «Trimite sesizarea» din `#rap-zona-sesizare` se mută; `_pdfulFerestrei` și urma exportului de rezervă: bara stabilă), `static/js/ecrane/firme.js` (`textArticolCV`, Analitică stoc, `#r-var-salveaza` secundar, `#ss-fluturas`). DS v2.118.
- Teste: `frontend_test/e2e/e2e_ferestre_17_5_O.py` (proba arhitectului, în plasa fixă), e2e_pilot_luna/x07/lot13_sal/lot13_sal_ajutor actualizate numai la AC108, `docs/dovezi/17_2/pasi.json` re-cheiat pe zece rânduri. Restanțe de bază întâlnite (nereparate): 58 de teste din 14 fișiere e2e în afara plasei (docs/dovezi/17_5_O/clasificare_teste_atinse.txt), aceleași pe main.
- Instabile în verificatorul de design, neatinse de lot: D301 F3 pasul 2 și Panou Admin › Sănătate server (docs/dovezi/17_5_O/vd_diferenta.txt).

## LOTUL 17.5-H2 (produs, 11.11.2026) — piesele cadrului (AC072, AC085, AC086, AC096, AC098, AC107, AC110, AC113, AC115, AC125, AC126, AC128, AC131, AC140, AC144, AC150, AC160, AC168), ramura `lucru/lot17-5h2` (worktree `~/iconta_lot17_5h2`); continuă 17.5-H (oprit de două ori înaintea primului commit)
- Piese: `static/js/ds_piese.js` (`.stare-goala` în afara tabelului, `LISTE_ASTEA` exportat), `static/js/cadru.js` (motivul butonului principal, un singur text: al ecranului, apoi «Completează: …» din «*» ale formularului numit; `data-formular`; «Descarcă PDF» de rezervă numai cu tabel cu înregistrări, inactiv pe lista goală; numele câmpului din `.camp-eticheta`), `static/stil.css` (capul lipit numai în zona de derulare; starea goală a listei mai joasă; rândul meniului de import `.mig-frand` la 50 px, ca cei 10 pași să încapă în zonă la 1366×768), `scripts/verificator_design_masuri.js` (litera b: principal «Completează …» pică; litera c nu numără `data-fara-piesa`). DS v2.117.
- Ecrane atinse (numai marcaje și stare): `firme.js` (Casă și Registru jurnal fără motiv în etichetă; Firmă nouă: CUI cu «*», fără `disabled` propriu, `data-formular`; Ore suplimentare `data-formular`; Pontaj «Confirmă pontajul lunii» principal marcat), `flux_concediu.js` (`data-formular`), `declaratii.js` (D104 `data-formular`; «Regenerează D301» secundar), `facturi_ecran.js` (storno: «*» și butonul inactiv cât alegerea e goală; «Verifică acum în SPV» inactiv și la «neacoperit»), `portal.js` («Trimite la contabil» principal marcat; listele din «Cifrele firmei» `data-fara-piesa`), `migrare.js` (`#mig-pasi` `data-fara-piesa`).
- Ferestre cu schimbare în verificatorul de design (înainte → după): docs/dovezi/17_5_H2/vd_diferenta.txt. Paza barei de jos: `frontend_test/e2e/e2e_bara_jos.py` (în plasă) cu harta docs/dovezi/17_5_H/harta_bara_jos.txt, ținută de arhitect.
- Restanțe ale bazei întâlnite (nereparate): core/test_p7_uc.py::test_NICIUN_APEL_nu_s_a_pierdut_pe_drum, core/test_lot10b_deschidere_aleasa.py (3 teste); detalii în docs/dovezi/17_5_H2/teste_atinse.txt.

## LOTUL 17.5-G (produs, 10.11.2026) — De validat și Control fiscal (824–828), ramura `lucru/lot17-5g` (worktree `~/iconta_lot17_5g`)
- Ferestre schimbate: De validat (coloana „Conturi” plină fără deschiderea rândului — `static/js/ecrane/validat.js`, `tabel_note.js` `conturiRand`; „Validează selectate” inactiv cu motivul lui în `title`; stările goale cu cauză și ieșire; textul de îndrumare al căutării scurt, cu `aria-label` întreg), Control fiscal (rândul firmei: «<eticheta> — nu se poate verifica», `core/uc_control_fiscal.py::motiv_neverificabil`), Casă, Bancă și Registru jurnal (textul scurt al căutării, `firme.js`); piesa comună `htmlCautare` + `static/stil.css` (`.tn-cautare > input.camp-input`, 320 px). DS v2.116.
- Rute schimbate: GET /coada (`core/coada_api.py::lista_coada`) și GET /eu/ciorne (`ciorne_proprii`) întorc pe fiecare notă `conturi` = perechile distincte «debit = credit» (`conturi_note`, citite din schema fiecărei firme, cu nume calificat); rămân numai de citit. Dovezi: docs/dovezi/17_5_G/ (masuri_17_5_G.py, masuri_1366_*/cautare_603_*, de_validat_*, vd_diferenta.txt, teste_atinse.txt, matrice/).
- Pe 8019 serverul pornește dintr-un export al indexului (/tmp/verificator_design/iconta_nou), cu altă amprentă de cod decât arborele; după restaurare, rândul F1 din Control fiscal rămâne „în recalculare” câteva minute (lucrătorul din aplicație); testul arhitectului (5) cere să fi trecut.

## LOTUL 17.5-F (produs, 10.11.2026) — butoanele la locul lor și acțiunile active fără rost (822, 823), ramura `lucru/lot17-5f` (worktree `~/iconta_lot17_5f`)
- Ferestre schimbate: Prime, sporuri, ore suplimentare (fără „Închide” în corp, `firme.js`); Încasări/plăți (cu formularul deschis, „Adaugă (ciornă)” e butonul principal din bară, „+ Operațiune nouă” se ascunde: `rip_ecran.js`); Capacitate („Adaugă asistenți” principal la orice număr de asistenți, iese din `FARA_ACTIUNE_PRINCIPALA` și din `EXCEPTII_B`); Facturi primite („Verifică acum în SPV” inactiv, cu motivul „Firma nu e conectată la SPV”, pe o firmă fără conexiune SPV).
- Piesa comună: `cadru.js` — o acțiune mutată în bară pe care ecranul a ascuns-o (`hidden`) se întoarce la locul ei și bara se eliberează pentru următoarea acțiune a ferestrei. DS v2.115. Dovezi: docs/dovezi/17_5_F/ (butoane_inainte/dupa.txt, vd_diferenta.txt, teste_atinse.txt, matrice/). 822 și 823 le scrie arhitectul în DEFICIENTE.md după retest.
- Testul arhitectului `e2e_butoane_la_loc_17_5_F.py` cere `JWT_SECRET` în mediul pytest (din ~/.iconta/api_keys.env), ca orice e2e rulat de mână; poarta îl pune singură. Roșii și pe bază, neatinse: 6 teste din e2e_lot12_cx1.py (c114, c120 a doua, c135, c144, c152 ×2).

## LOTUL 17.5-U (unelte, 10.11.2026) — poarta nu mai ratează un lot din cauza infrastructurii; ramura `lucru/lot17-5u` (worktree `~/iconta_lot17_5u`); nicio schimbare în aplicație
- U.1 `scripts/verificator_design.py::elibereaza_port` (8019: server al uneltelor = «uvicorn» + director sub ~/iconta_lot*, /tmp/verificator_design sau /tmp/e2e_poarta; producția și orice alt proces se refuză cu pid, comandă, director, oră); folosită de `opreste`, `porneste` (refuz cu 1 când portul e ocupat) și `poarta_lib.ruleaza_trepte` înaintea plasei; `e2e_poarta.py` refuză pe LISTEN, nu pe HTTP.
- U.2 treapta cu cod nenul fără raport junit e «infra» (nu `rosu_<cod>`); rularea «infra» nu consumă o rulare (`poarta_rulare.decide`, funcție pură): rând `INFRA` în poarta_verdicte.log, `stare[infra]`, ieșire 4, relansare în același proces de cel mult 3 ori, a treia = oprit «infra ×3: …».
- U.3 `scripts/asteapta_poarta.sh <lot> [secunde_max] [--dupa=<ISO>]` (ieșiri 0/1/2/3/4/5/6/7/9, CLAUDE.md R3). U.4 `genereaza_manifest_plasa.py` scrie numai la `--scrie`. U.5 motivul opririi ajunge în alertă (`scripts/motiv_oprire.py`; `incheie_lot.sh` nu mai refuză fără motiv). U.6 `scripts/teste_locuri_schimbate.py`. U.7 `scripts/inventar_rosii_baza.py` (docs/dovezi/17_5_U/inventar_rosii_baza.txt).
- Dovezi: docs/dovezi/17_5_U/ (calibrare_17_5_U.txt, replay_E/, publica_stop.out, teste_locuri_*.txt, inventar_rosii_baza.txt). Roșii pe bază, nu din lot: core/test_poarta_lot.py (16), core/test_fara_secrete_in_git.py (1), core/test_poarta_fara_slabire.py (1), core/test_poarta_ordine.py (1), core/test_dependente_ramuri.py (1).

## LOTUL 17.5-E2 (produs, 10.11.2026) — continuă 17.5-E (nepublicat, infra): lista cu o singură variantă anunță ecranul (820), intrarea „Import date — Preluare F7” (821), ramura `lucru/lot17-5e2` (worktree `~/iconta_lot17_5e2`)
- `static/js/api.js`: `alegereText` trimite `change` (care urcă, `setTimeout(0)`, o singură dată) când pune valoarea unei liste care nu o avea; `core/catalog_ecrane.json`: intrarea „Import date — Preluare F7” caută „Audit de preluare”. Cascada `?v=` (`versioneaza_assets.py --scrie`) a atins 61 de fișiere din static/js.
- Ferestre cu liste de o singură variantă atinse: cele pe care `_listeDerulante` (cadru.js) le dă lui `alegereText`; singura dovedită cu variantă unică pe F1 este Compensări. Detaliu: docs/dovezi/17_5_E2/vd_diferenta.txt (Compensări F1 primește „c”: tabelul perechilor e acum accesibil) și teste_atinse.txt (17_5_E2).

## LOTUL 17.5-D (produs, 09.11.2026) — acțiunea principală a ferestrei (819), ramura `lucru/lot17-5d` (worktree `~/iconta_lot17_5d`)
- `static/js/cadru.js`: `_alege` dă „Descarcă PDF” ferestrelor din `EXPORT_PDF` (`_pdfulFerestrei`, `_exportPdf`); „Import date” în `FARA_ACTIUNE_PRINCIPALA` și `EXCEPTII_B` („Import date F1”). Butoane de alegere a fișierului: Bancă „Importă extras” (`firme.js`, `#bk-alege`), cele 10 zone de import din `migrare.js` prin `_butonAlegeFisier` („Încarcă balanța” la Solduri inițiale); inputurile de fișier rămân în pagină, ascunse.
- Ferestre schimbate (docs/dovezi/17_5_D/vd_diferenta.txt): Bancă, Mișcări și fișe de magazie, Rapoarte comerciale, Import date (meniul), Import date › Solduri inițiale și celelalte importuri cu `.mig-drop`. Limită: trei teste e2e vechi (e2e_lot12_firme1 def_489, e2e_lot13_firme2 def_607_624, e2e_lot6 def_276) așteaptă `#bk-fisier` vizibil, nenumite în lista permisă (vezi teste_atinse.txt). Starea publicării: ~/lot_17_5_D_raport.md. 819 îl scrie arhitectul în DEFICIENTE.md după retest.

## LOTUL 17.5-C2 (produs, 09.11.2026) — continuă 17.5-C pe același cod P (615e295f), ramura `lucru/lot17-5c2` (worktree `~/iconta_lot17_5c2`)
- Cauza continuării: două rânduri „pornire” în jurnalul lui 17.5-C (publica_lot.py:103–104); decizia arhitectului: lot de continuare, jurnalul neatins. Fără modificare de produs. Poarta VERDE pe C, haiku_1 și dupa pe C; starea publicării: vezi ~/lot_17_5_C2_raport.md. Retestul pe producție îl face arhitectul; limitele lui 17.5-C rămân cele din ~/lot_17_5_C_raport.md.

## LOTUL 17.5-C (produs, 09.11.2026) — luna de lucru la ecranele lunare (817) și data de azi la ciorna veche (818), ramura `lucru/lot17-5c` (worktree `~/iconta_lot17_5c`)
- `static/js/luna_lucru.js` (nou): `lunaDeLucruDin`, `lunaDeLucru`, `uitaLunaDeLucru`; cele șapte ecrane lunare ale firmei pornesc pe luna trecută (nebocată), altfel pe luna de azi. Ciorna de factură veche se redeschide cu data de azi, cardul spune data veche. Starea publicării și sha-ul lui C: vezi `~/lot_17_5_C_raport.md`. 817 și 818 le scrie arhitectul în DEFICIENTE.md după retest.
- Fișierele e2e din afara porții care mai pornesc din luna de azi (apasă „*-prev” de un număr fix de ori; pică prin construcție odată cu luna nouă; nu s-au rulat în lot; aducerea lor la `_la_luna` e comanda de unelte de după 17.5-C, lista din `docs/dovezi/17_5_C0/neatinse.txt`): e2e_bloc_b.py, e2e_bloc_c.py, e2e_bloc_d.py, e2e_bloc_f.py, e2e_comanda_1410.py, e2e_lot10_valuta.py, e2e_lot11_c88.py, e2e_lot11_j.py, e2e_lot11_q.py, e2e_lot11_v.py, e2e_lot11_z.py, e2e_lot12_cx1.py, e2e_lot12_cx2.py, e2e_lot12_fe3.py, e2e_lot12_firme1.py, e2e_lot12_firme2.py, e2e_lot12_reev3.py, e2e_lot14_3.py, e2e_lot14.py, e2e_lot15_1.py, e2e_lot6.py, e2e_lot72_contab.py, e2e_lot81.py, e2e_lot91.py.
- Runda a doua (09.11.2026): e2e_pilot_f017, e2e_pilot_f054 (prin parcursurile 16_2_B, 16_6, 16_6_angajat) și e2e_pozitii_validate (f087 etc.) aduse la „luna afișată” (plasa_modificabile); la fel e2e_bloc_a def_24, e2e_bloc_e def_160/168 și core/test_lot13_firme2_ecrane def_673_676 (ieșire prin „←”). Roșii și pe bază, neatinse: e2e_bloc_a (def_4, def_8, def_29, def_193, def_203), e2e_pozitii_validate f081.
- Rămase roșii și pe bază (restanțe, nereparate): `core/test_lot10b_deschidere_aleasa.py` (2 teste) și `core/test_lot13_firme2_ecrane.py::test_def_673_676_dispozitia_noua_in_fereastra_ei_cu_tipul_din_butoane`.

## LOTUL 17.5-C0 (unelte, 09.11.2026) — plasa fixă cu rânduri modificabile numite de arhitect; testele de plasă din luna afișată
- `poarta_lib.plasa_modificabile` + `manifest_refuzuri(modificabile=)`; linia `plasa_modificabile` din praguri e a arhitectului (R14 în CLAUDE.md). `_la_luna` merge în ambele direcții din luna afișată; x09, C60, `_stat_09` și core/test_s2_salariu_de_la.py nu mai presupun luna de azi. Dovezi: docs/dovezi/17_5_C0/. Starea publicării: ~/lot_17_5_C0_raport.md.
- Rămase: fișierele din docs/dovezi/17_5_C0/neatinse.txt (în afara plasei, presupun luna de azi; comandă separată după 17.5-C); dovada că cele trei teste de plasă trec și cu luna nouă vine la 17.5-C.

## LOTUL 17.5-B (produs, 08.11.2026) — o singură derulare pe ferestrele de lucru (814, 815, 793)
- Piesa comună: `navigator._noteInZona` (static/js/navigator.js) + `--zona-min`, `.tn-cautare`, meniul „Acțiuni” pliat (static/stil.css); DS v2.111. Registru jurnal: `data-secundar` pe contoarele din bara fixă (firme.js). Dovezi: docs/dovezi/17_5_B/ (masuri_inainte.txt, masuri_dupa.txt, x09_*.txt, x06_*.txt, vd_diferenta.txt, teste_atinse.txt, matrice/).
- Rămase: pragul de 50% peste 700 px (816); Salariați F5 la 603×590 are zona de 201 px = chiar pragul (minim pus de piesă); testele e2e roșii și pe bază, neatinse: e2e_lot12_cx7 (6), e2e_lot12_emit (c84 + teardown), e2e_lot11_m (424, 447), e2e_lot15_e3 (725.3).

## LOTUL 17.5-B2 (produs, 09.11.2026) — continuă 17.5-B pe același cod (P = fe2ccb23)
- Numai oracolul s-a schimbat (f.1 rescrisă, h.1–h.3 noi); poarta VERDE pe C = 5e14d8f3, haiku_1 și dupa 14/14 «trece». Starea publicării: vezi ~/lot_17_5_B2_raport.md. Retestul pe producție îl face arhitectul.

## LOTUL 17.5-A (unelte, 08.11.2026) — praguri și timp de lot
- Praguri pentru un lot nou: `./venv/bin/python scripts/praguri_automate.py <lot> <produs|unelte> [--inainte-de <lot>] [--adauga <fișier>]` (scrie ~/ghid_incoming/praguri_<lot>.txt; `--suprascrie` rescrie). Pentru «produs» fisiere_permise vin prin `--adauga`.
- Timp: `./venv/bin/python scripts/raport_timp_lot.py <lot>` → ~/lot_<lot>_timp.md (se produce și la publicare); fazele de lucru: `jurnal_lot.py lucru <lot>`.
- Calibrare: docs/dovezi/17_5_A/ (control_independent.sh, comparatie.py, proba_B.py, strici.txt); fazele reale se probează la publicarea lui 17.6.

## ANTET — cât de veche e predarea asta

- **ultima rescriere**: **2026-10-27**, înaintea porții lotului 13 (loturile 12 + 13 pe ramură, fără poartă, fără publicare), în commitul care conține această
  predare — nepublicat; producția rămâne pe `d850db00`.
- **pe commit**: `d850db00` (producția, lotul 11 publicat; ultimul four-way al lotului 11 — DECIZII „Lotul 11, poarta 3”); pe ramură: lotul 12 = `ca518584` …
  `a2e648f3`, lotul 13 = commiturile de după el până la cel care conține această predare (SHA-ul în raportul 13.1, §2 și §11).
- **cine o rescrie și când**: se rescrie înainte de fiecare oprire (CLAUDE.md §8: registrele obligatorii DEFICIENTE, DECIZII, PREDARE_LANT).
  E fișier de STARE CURENTĂ, nu jurnal — jurnalul e `ISTORIC.md`, deciziile în `DECIZII.md`, starea fiecărui număr în `DEFICIENTE.md`.

## ÎN CE STARE E PROIECTUL

**08.11.2026 — COMANDA 17.5 (produs) pe `lucru/lot17-5` (worktree `/home/costin/iconta_lot17_5`): acțiunile din rânduri în meniul „Acțiuni” (DS v2.110, piesa `meniuActiuni` din `static/js/ds_piese.js`) pe Plan de conturi, Casă, Clienți, Produse și De validat; „Descarcă PDF” nu mai e acțiunea principală când fereastra are una proprie (`cadru.js::_exportTabel`); D104 are din nou „Profit(+)/pierdere(-)”; 789, 792, 795, 796 (măsuri în `docs/dovezi/17_5/locale.txt`). Lista de lucru rămasă: `docs/dovezi/17_5/randuri.txt` (admin.js:236 și date_firma.js:245 rămân pe pragul 3; celulele construite cu `butonRand(...)` nu se văd în gard). GARZI.md:11348 spune încă «≥3 butoane». Starea publicării: vezi ~/lot_17_5_raport.md.**

**07.11.2026 — COMANDA 17.3 (produs) pe `lucru/lot17-3` (worktree `/home/costin/iconta_lot17_3`): text tăiat 576 → 0 (603×590), 415 → 0 (1366×768), 374 → 0 (2133×1111) pe cele 105 intrări (matricea 17.2-B pe P = `a5fd7b387f73026617e82a7c6b147e4ebbdf07d5`, docs/dovezi/17_3/matrice/), «Renunță» scos din bara de jos (PASTREAZA_RENUNTA: Încasări/plăți, Invitații cabinete, Notificări, Pachete lunare). MATRICEA CA ȚINTĂ OBLIGATORIE LA ORICE LOT DE UI: numărul de text tăiat pe 3 rezoluții (`scripts/matrice_text_taiat.py calibreaza`, apoi `matrice --iesire <director> --eticheta <text>`), față de docs/dovezi/17_3/cifre_inainte_dupa.txt, 0 la fiecare; un lot care atinge aspectul și nu mai dă 0 se oprește. Limite și deviații: DECIZII.md «Comanda 17.3». Starea publicării: vezi ~/lot_17_3_raport.md.**
**08.11.2026 — COMANDA 17.3-B (produs) pe `lucru/lot17-3` (worktree `/home/costin/iconta_lot17_3`), publică și lotul 17.3: F054 și X06 verzi (parcursul 16_6 și testele 433/394 folosesc „←”, nota firmelor intră în zona de derulare sub 700 px), Fișa salariatului F5 fără derulare dublă la 1366×768; matricea «dupa» 0 / 0 / 0, «nedeschis» 0. Starea publicării: vezi ~/lot_17_3_B_raport.md.**

**07.11.2026 — COMANDA 17.2-B (unelte) pe `lucru/lot17-2b` (worktree `/home/costin/iconta_lot17_2b`): detectorul de text tăiat și baza măsurată a stării de azi, la 603×590, 1366×768 și 2133×1111, pe cele 105 intrări din catalog (docs/dovezi/17_2_B/: rezumat.txt, baza_text_taiat.csv, baza_text_taiat.json, calibrare.txt). Cum se rulează: `./venv/bin/python scripts/matrice_text_taiat.py calibreaza [--iesire D]`, apoi `matrice [--iesire D] [--eticheta T]` (8019 liber și ~/ghid_incoming/8019_liber_16_7.txt; calibrarea pe sha-ul curent, altfel matricea refuză; ~25 de minute). Nu atinge produsul. De făcut de arhitect: citește rezumat.txt și hotărăște excepțiile; lotul de produs 17.3 își dovedește „zero” cu aceeași matrice, `--iesire` propriu. C229 „neverificat”.**
**07.11.2026 — COMANDA 17.2-A (unelte) pe `lucru/lot17-2a` (worktree `/home/costin/iconta_lot17_2a`), C = `1d247bd4db8501c792f89c0116b235bd4ea066de`, poarta VERDE din prima rulare (1931 teste, regresie 0, restanță 2, 1761 s). Alertele PORNIT / publicat / OPRIT către Costin (scripts/alerta_whatsapp.py, chemat de incheie_lot.sh și de pornire-coada), lanț șablon–text–email; numărul WhatsApp CONNECTED / CLOUD_API; iconta_alerta_lot și iconta_notificare PENDING la Meta, iconta_cod_confirmare refuzat (100/2388060). De făcut de Costin/arhitect: adresa webhook-ului în panoul Meta (fișierul ~/ghid_incoming/whatsapp_webhook_pentru_costin.txt), un mesaj de la Costin către număr, verificarea livrării pe telefon; numărul destinatarului mai e într-un rând vechi de pe main (scos din ramură). C227 și C228 „neverificat”; 597 rămâne „nerezolvată”.**

**07.11.2026 — COMANDA 17.2 (produs) pe `lucru/lot17-2` (worktree `/home/costin/iconta_lot17_2`), C = `c59fc6893c8eb51bf843c82d22b9d506fdee423f`, poarta VERDE (rularea 2: 1891 teste, regresie 0, restanță 2), oracolul X07 65/65 „trece” pe C la Code și la Haiku, fără „nu corespunde”.** Pagina principală a cabinetului are secțiunea pliabilă „Pentru șeful de cabinet” (6 carduri), Setări cont are 3 secțiuni, cifrele zero din Sinteza zilei sunt text, numele asistentului deschide fișa, fișa salariatului are „+ Beneficiu” și „Mai multe”. Nicio deficiență numerotată. Starea publicării: vezi ~/lot_17_2_raport.md.

**07.11.2026 — COMANDA 17.1 (produs) pe `lucru/lot17-1` (worktree `/home/costin/iconta_lot17_1`), C = `0d7dad78fc860aaf48ae977c1b8a8a571205a931`, poarta VERDE (rularea 2: 2042 teste, regresie 0, restanță 2), oracolul 66/66 „trece” pe C, Haiku fără „nu corespunde”.** Fereastra firmei are 7 grupuri pliabile (implicit deschis „Zi de zi”), „Import în masă (CSV)” a dispărut din „Firme existente”, lista „Firme existente” e singura derulare (788), „←” și „✕” au 40 px (790). 788 și 790 rezolvate; 789, 791, 792, 793 nerezolvate, pentru 17.2/17.3. Starea publicării: vezi raportul ~/lot_17_1_raport.md.

**06.11.2026 — COMANDA 16.8-B (lot de unelte) pe `lucru/lot16-8b` (worktree `/home/costin/iconta_lot16_8b`), C = `dab347a71756a40f381b6d93baf28d7048558e0a`, poarta VERDE (1908 teste, regresie 0). Aplicația nu s-a schimbat.** Nou: `lanseaza_verificator.py::sectiune` acceptă orice cod literă + 2–3 cifre (C225) și `text_scenariu` refuză la lansare secțiunea negăsită; `scripts/verifica_liste_exceptii.py` compară în hook `cadru.js::FARA_ACTIUNE_PRINCIPALA` cu `EXCEPTII_B` (C226). «Tipare de erori» și «Panou Admin — Sănătate server» rămân roșii la b până la 17.3. Starea publicării: vezi `~/lot_16_8_B_raport.md`.

**06.11.2026 — COMANDA 16.8-C1 (produs; continuă 16.8) pe `lucru/lot16-8` (worktree `/home/costin/iconta_lot16_8`), C = `a5040c22c8745468f0e0403f2c9263a5cd96769d`, poarta VERDE (1899 teste, regresie 0), oracolul 84/84 «trece», Haiku fără «nu corespunde» confirmat.** 759 și 786 rezolvate; 760 nerezolvată (NU_MUTA cu 16 id-uri, D177 derulează cu 161 px la 1366 × 768). Starea publicării: vezi `~/lot_16_8_C1_raport.md`.

**06.11.2026 — COMANDA 16.8 (produs) pe `lucru/lot16-8` (worktree `/home/costin/iconta_lot16_8`), NEPUBLICAT.** Candidat bba5a7e2: matricea completă are 0 la a și b în afara lui Tipare de erori (fără date), Fișa salariatului F5, D177 și D398 (derulare la 1366 × 768) și a ferestrei mici; poarta ROȘIE numai pe test_pilot_X05 (a.6: oracolul cere „←” ascuns pe fereastra firmei, care are 3 ferestre dedesubt). Lipsește o decizie a arhitectului asupra a.6; vezi DECIZII „Comanda 16.8”.

**06.11.2026 — COMANDA 16.7 (unelte) pe `lucru/lot16-7` (worktree `/home/costin/iconta_lot16_7`), C = `237225c503d0a245807a4af960f7e2851947a0c1`, poarta VERDE (1905 teste, regresie 0).** Rândurile a (bara de sus: „✕”) și b (acțiunea principală o singură dată) ale verificatorului sunt calibrate; matricea pe tot registrul (105 intrări) e în `docs/dovezi/16_7/matrice_inainte.csv` și dă lista lotului de produs 16.8 (759, 760). Starea publicării: vezi `~/lot_16_7_raport.md`.

**05.11.2026 — COMANDA 16.6-C1 (produs; corecție la 16.6) pe `lucru/lot16-6` (worktree `/home/costin/iconta_lot16_6`), C = `c98ebb468cdfc110867a5aa6ec83f3df64986470`, poarta VERDE, oracolul 78/78 «trece», Haiku fără «nu corespunde».** Remediul 610 / 48 în `static/stil.css` (regula ferestrei cu buton principal acoperea starea inactivă), R3 nou, 759→781. Starea publicării: vezi `~/lot_16_6_C1_raport.md`.

**05.11.2026 — COMANDA 16.6 (produs, F054) pe `lucru/lot16-6` (worktree `/home/costin/iconta_lot16_6`), C = `d2175e6052fd8709913e19ab33cc2c1144845d16`, poarta VERDE, NEPUBLICAT.** 729.2 reparat în `ecranEditorNota` («Salvează» inactiv cu «Completează: …»); parcurgerile pe C trec la oracol, dar Haiku (ambele instanțe) dă «nu corespunde» pe f.2 și t.4: «Validează» inactiv (aria-disabled) arată activ pe ecran în tabelul notelor (cauza e în CSS/cadru, în afara listei permise) → STOP «dezacord oracol–verificator»; plus pragurile de durată depășite. Starea 729.2 / 602.1 rămâne «reparat, fără dovadă pe ecran»; 759 nou, nerezolvat.

**06.11.2026 — COMANDA 16.6-C2 (produs) pe `lucru/lot16-6` (worktree `/home/costin/iconta_lot16_6`): publică prin `scripts/publica_lot.sh` codul lui 16.6-C1 (F054, 610, 48, 729.2, 602.1, 617) cu pragul `hook` corectat. Produsul e identic cu 16.6-C1.**

**05.11.2026 — COMANDA 16.5 (lot de unelte) pe `lucru/lot16-5` (worktree `/home/costin/iconta_lot16_5`), publicată prin `scripts/publica_lot.sh`. Aplicația nu s-a schimbat.** Nou: măsura «valoare» în `scripts/verifica_pas.py` (C223), `core/test_oracol_valoare_16_5.py`, `scripts/calibreaza_16_5.py` → `docs/dovezi/16_5/calibrare/`. Urmează 16.6 (F054, produs).

**05.11.2026 — COMANDA 16.4 (lot de unelte) pe `lucru/lot16-4` (worktree `/home/costin/iconta_lot16_4`), C = `c5080343213cfc7932f4891bc5286f586452357a` cu VERDE; se publică prin `scripts/publica_lot.sh`. Aplicația nu s-a schimbat.** Nou: 278.1 «rezolvată» prin DOVADA_PRIN_E2E + DOVADA_PRIN_PILOT (test pilot + pașii oracolului, `core/test_deficiente.py`), handler SIGTERM în `scripts/lanseaza_verificator.py` (C221), C222; calibrarea: `scripts/calibreaza_16_4.py` → `docs/dovezi/16_4/calibrare.txt`.

**05.11.2026 — COMANDA 16.2-C (produs, F017; republicarea lui 16.2-B pe prag corectat) pe `lucru/lot16-2c` (worktree `/home/costin/iconta_lot16_2c`), C = `ec4f3cd3` cu VERDE; parcurgerile haiku_1 și dupa 51/51 „trece”; se publică prin `scripts/publica_lot.sh`. Produsul e identic cu 16.2-B (0 fișiere diferență).**

**05.11.2026 — COMANDA 16.2-B (produs, F017) pe `lucru/lot16-2b` (worktree `/home/costin/iconta_lot16_2b`), C = `3334015e` cu VERDE; parcurgerile haiku_1 și dupa 51/51 „trece”; se publică prin `scripts/publica_lot.sh`; reia 16.2-A (nepublicat, `lucru/lot16-2a`). Pornit de la `f259ca24`.**

**05.11.2026 — COMANDA 16.3-A (lot de unelte) pe `lucru/lot16-3a` (worktree `/home/costin/iconta_lot16_3a`). Aplicația nu s-a schimbat.** Nou: faza „verificator” o scrie lansatorul cu marcaj (C216), `pdf:` nejudecabil ca interval_px (C217), *.pdf și *.out după C (C218), lista `fisiere_permise` și la lotul „produs” (C219), STOP fără parcurgere haiku pe C la publicare (C220). 16.2-A (produs, F017) pornește din coadă numai după publicarea acestui lot. Calibrarea: `scripts/calibreaza_16_3_a.py` → `docs/dovezi/16_3_A/calibrare.txt`.

**05.11.2026 — COMANDA 16.3 (lot de unelte) pe `lucru/lot16-3` (worktree `/home/costin/iconta_lot16_3`; ramura și worktree-ul lui 16.2 șterse, rămășițele în `~/ghid_incoming/ramasite_16_2/`). Aplicația nu s-a schimbat.** Nou: parcursul (`docs/dovezi/<lot>/parcurs_<lot>.py`) + `verifica_pas.verifica_pagina` (starea paginii vii în sesiune autentificată), marcajul HMAC al rândurilor, capturi cu sha și cheie unică, verificatorul independent cu a doua instanță, contractul unelte fără oracol, lista permisă a uneltelor. 16.2a (produs, F017) pornește numai după publicarea lui 16.3, dintr-un worktree nou.

**05.11.2026 — COMANDA 16.1-C3 (lot de unelte) gata pe `lucru/lot16-1c3` (worktree `/home/costin/iconta_lot16_1c3`), C = `fe447bd13b80d163d5dd581155f807c8b98c15d4` cu VERDE complet; se publică prin `scripts/publica_lot.sh`. Aplicația nu s-a schimbat.** Nou: baza proprie a lotului, oracolul pașilor (pasi_<lot>.txt al arhitectului), `publica_lot.py --proba`, lacătul ~/.iconta/lacat_test, `scripts/lanseaza_verificator.py`, `scripts/incheie_lot.sh` (fișierul-semnal OPRIT_<nr>.txt citit de coadă), restartul producției numai prin `scripts/publica_prod.sh`. Ultimul pas al lotului: înlocuirea ~/coada_code.sh și ~/veghe_code.sh (copii `.inainte_C3`). Dovada cozii: pornirea lui 16.2 din OPRIT_16.1-C3.txt.

**04.11.2026 — COMANDA 16.1-C2 (lot de unelte) gata pe `lucru/lot16-1` (worktree `/home/costin/iconta_lot16_1`), C = `7f484b69ed24ad5589dd0027e6c57bee325fb606` cu VERDE complet; se publică împreună cu 16.1-C1 și 16.1 prin `scripts/publica_lot.sh`. Aplicația nu s-a schimbat.** `~/coada_code.sh` scrie rândul „pornire” cu marcaj (cheia din `~/ghid_incoming/cheie_coada.txt`); ~/iconta_nou are rămășițe ale publicării eșuate a lui C1 în arborele de lucru (indexul = arborele lui 8ec9f557), de curățat înainte de ff.

**04.11.2026 — COMANDA 16.1-C1 (lot de unelte): regula strămoșului în `scripts/publica_lot.py` (`--verifica`), C = `623fe734952a` cu VERDE complet (a treia rulare, autorizată în exceptii_16_1.txt); publicare prin `scripts/publica_lot.sh` din `lucru/lot16-1` (worktree `/home/costin/iconta_lot16_1`). Aplicația nu s-a schimbat.**

**04.11.2026 — COMANDA 16.0 (lot de unelte) gata pe ramura `lucru/lot16-p0a` (worktree `/home/costin/iconta_lot16`): `scripts/baza_test.sh` (salveaza / restaureaza / stare / verifica / identitate, refuz pe orice bază alta decât `iconta_test`), `scripts/porneste_8019.sh`, plasa fixă `scripts/plasa_16_2.manifest` cu `POARTA_PLASA_FIX` în `poarta_lot.sh`, inventarul restanței `scripts/poarta_e2e_restante.txt` (R001–R036). Poarta pe plasa fixă VERDE pe `3bccd8b1`. Aplicația nu s-a schimbat. Lotul E7 rămâne nepublicat pe `lucru/lot15-e7`.**

**03.11.2026 — COMANDA 15.1-E5 (bara de jos: acțiunea principală, grupul de butoane, bara de sus, lista cu căutare; 713.1, 727.2, 742, 740, 741, 733.1, 163.1) pe ramura `lucru/lot15-e5` (worktree `/home/costin/iconta_lot15e5`), la poartă; NEPUBLICATĂ încă.** `cadru.js`: catalogul acțiunii principale + excepții; `api.js`: comutator XS / text / `esteAlege`; hook `pre-commit` rulează `inainte_de_commit.sh`; `core/ceas_proba.py` (R10).

**03.11.2026 — COMANDA 15.1-E4 (piesele de afișare) pe ramura `lucru/lot15-e4` (worktree `/home/costin/iconta_lot15e4`), la poartă; NEPUBLICATĂ încă.** Tabelul DS și card-rezumatul sunt aplicate o singură dată, în `cadru.js` (`ds_piese.js::listeDSAplica / tabeleDSAplica / carduriDSAplica`); corecțiile verificatorului (RANDURI + `verificator_design_masuri.js`); R11 (`poarta_lot.sh --lista`); 736 (butonul Reevaluare valută lângă semnal); C210 (Audit de preluare în Import date). Măsurat pe registru la 1366×768 / 1920×1080: MIGRAT 42 din 94 (erau 23) — vezi raportul E4. Rămân: rândurile cu mai mult de 2 acțiuni, butonul principal din bara de jos (E5).

**02.11.2026 — COMANDA 15.1-E3 (reparațiile pe piese) pe ramura `lucru/lot15-e3` (worktree `/home/costin/iconta_lot15e3`), la poartă; NEPUBLICATĂ încă.** Piese: listă cu căutare permanentă (Declarații), semnale pe rând / card-rezumat / tabel DS în Control fiscal și Detaliu firmă (`ds_piese.js`, `control_verdict.js`), catalogul de ecrane al căutării (`core/catalog_ecrane.json`), catalogul de acțiuni (`ACTIUNI_REMEDIU`), titlul de grup și butonul ca clasă DS, grup de butoane pentru categoriile fără TVA, luna preluării ≥ înființarea (`luna_preluare.din_fapte`), Ctrl+R readuce orice fereastră (`navigator.js` + `restaurare.js`). Măsurat pe cele 83 de ecrane la 1366×768 înainte de poartă: 27 MIGRAT (erau 7), 2 b pică (Primii pași, Analitică stoc la o rulare). După publicare: verificatorul independent pe cele 83, raportul E3, registrele actualizate.

**02.11.2026 — COMANDA 15.1-E2 PUBLICATĂ pe `de144b12`, cu corecție după publicare pe ramura `lucru/lot15-e2` (poarta pe `main` a arătat 21 de teste de browser rupte de cadru și `--lf` care rula tot suitul; reparate, vezi DECIZII). Cadrul ferestrei (inițial) gata pe ramura `lucru/lot15-e2` (worktree `/home/costin/iconta_lot15e2`): bara de sus (56 px, fără traseu, firma / cabinetul cu CUI) în navigator, bara de jos (72 px, `static/js/cadru.js`), poarta sare `--lf` fără teste picate, `~/alerta_veghe.sh` (cronul de verificare pe log rămâne de instalat de Costin). Măsurat înainte de publicare pe cele 83 de ecrane (94 de intrări): a TRECE pe toate în afară de „Primii pași” (nu e fereastră); b pică pe 13 ecrane la 1366×768 / Analitică stoc la ambele (conținut care nu încape — E3). Urmează E3 (reparațiile pe numere).**

**01.11.2026 — COMANDA 15.1-E1 (verificatorul de design pe „migrat”) gata pe ramura `lucru/lot15-r`: poarta de bază VERDE pe `de4f5456`; unelte `scripts/verificator_design*`; măsurat: 0 ecrane migrate din 83 (34 + 49). Aplicația nu s-a schimbat. Urmează comanda E2 (reparațiile), scrisă de arhitect după tabelul din raport.**

**31.10.2026 — COMANDA 15.1: zonele A (`0e1f09e4`) și B (`a082c5b4`) PUBLICATE; zona C (687.1-a, 687.1-SPV, 713, 724 și 681.1) pe ramura `lucru/lot15-1c` (worktree `/home/costin/iconta_lot15`), la poartă. Rămân de făcut: retestul zonei B (673.2, 446.2, 634.2, 725.1, F-A.1, 726) și zona D. Raportul A–G vine o singură dată, la sfârșitul lui 15.1.**

**30.10.2026 — COMANDA 15.G (poarta nouă, mecanică) comisă pe ramura `lucru/lot15-g` (worktree `/home/costin/iconta_lot15g`), NEPUBLICATĂ (nu schimbă aplicația).** `poarta_lot.sh` = poarta implicită țintită; `poarta_completa.sh` cere cheia arhitectului; marcajul `POARTA_SARE=1` (scripts/poarta.env). Aplicația rămâne pe 15.0.

**30.10.2026 — COMANDA 15.0 executată pe ramura `lucru/lot15-0`: 712.1 (verificator: NU TRECE înainte, TRECE după), regulile noi în CLAUDE.md, poarta cu `scripts/poarta_forma.txt`. Se publică după poarta completă. Apoi OPRIRE; 15.1 abia după confirmarea lui Costin.**

**30.10.2026 — COMANDA 14.3 (lotul 14, completare) EXECUTATĂ PÂNĂ LA POARTĂ; NEPUBLICATĂ încă.** Ramura `lucru/lot14-3` (worktree `/home/costin/iconta_lot14`). Rezolvate cu e2e + mutație + dovadă pe copie: 715.1, 716, 717, 719, 688.1, 595.1 (D2), 527.1 (D1); parțiale: 694.1 (a = aspect, lotul 15), 696.1 (fără e2e), 268.2 (activare la repornire); 718 „nu se aplică”; 687.1 amânat în lotul 15. D1 rulat pe producție (backup `iconta_v2_pre_lot14_3_d1_20261030_0028.dump`); referința F1–F5: amprenta `7865a79b…`. La publicare: backup, migrarea `core/migrare_cabinet_de_test.py --productie`, ff, post-commit, four-way. După publicare: OPRIRE și așteptare comanda 15.0 (înaintea lotului 15).

**29.10.2026 — COMANDA 14.2 (lotul 14, completare) PUBLICATĂ pe `d88fa225408e202928c9619951fdc1a1063e6636`.** Poarta: completă (3 rulări roșii, fiecare 12.6xx s, cauze reparate pe fiecare) + compusă VERDE
(2.576 s). Backup `/home/costin/backups_db/iconta_v2_pre_lot14_2_20261029_1637.dump`; four-way închis (HEAD = origin/main = backup/lant-2026-10-29 = procesul viu, 2 din 2); nicio migrare nouă.
ZIP: `/home/costin/lot14_2_publicat_d88fa225.zip`. Rezolvate cu e2e + mutație + dovadă pe copie: 708, 712, 714, 559.1, 595.1; parțiale: 715 (dovada pe copie), 268.2 ([EXTERN]), 527.1 (soldurile
deja preluate pe 117). Deciziile cerute lui Costin: raportul 14.2 §5 și DECIZII „Comanda 14.2”. Referința F1–F5: amprenta `f6effe68…` (nota 199, retest 688). **Ce urmează:** comanda lotului următor;
registrele de după publicare (acest commit) stau pe ramura `lucru/lot14-2`, nepublicate.

**28.10.2026 — COMANDA 14.1 (lotul 14) EXECUTATĂ PÂNĂ LA POARTĂ; NEPUBLICATĂ.** Lucrul e pe worktree `/home/costin/iconta_lot14`, ramura `lucru/lot14-2026-10-27`
(din `52b63b73`, producția). Numerele din comandă (687, 683, 695, 688, 694, 696) au coliziune cu cele ale lotului 13 și sunt înregistrate ca C203–C208 (DECIZII).
Rezolvate cu dovadă pe copia firmelor de test + test de capăt la capăt: C203 (687, mecanismul `navigator._zonaDerulare` + carduri; scan 0 din 68 ferestre
derulează la 1920×1080 și 1366×768), C204 (683), C206 (688). Parțiale: C205 (695: D100 micro pe trimestrul cu luni dinainte de preluare rămâne refuzat și după import;
plafonul micro nu există în cod), C207 (694: verdictul nu e pe carduri), C208 (696: lipsește reconcilierea la global-valoric). Artefactele de browser sunt regenerate pe UI-ul
final. **Ce urmează:** comit pe nume, `sh scripts/poarta_lot.sh` (fundal, timeout 7200000); pe VERDE: backup, ff în `~/iconta_nou`, post-commit manual, restart, four-way, ZIP, raport.

**27.10.2026 — COMANDA 13.1 EXECUTATĂ PÂNĂ LA POARTĂ; NEPUBLICATĂ.** Costin a răspuns la 26.10 la lista de decizii (DECIZII „Comanda 13.1: deciziile lui Costin la lista din
26.10 — verbatim”) și a precizat 681 (căutarea e a funcțiilor, căsuța în fiecare fereastră + Ctrl+K). Făcut în tura asta: 536 la NIR (a); T34; ștergerea
generatoarelor D200 / D201 / D220 / D221 / D223 / D600 (660, cu actele de abrogare); 595 în Date firmă; valul 6 (683 Casă pe salariat, 696 avertisment SPV, cod mort);
suita pytest întreagă (11 932; 41 picături, toate reparate pe cauză, fără slăbiri — DECIZII „clichete urcate numai cu elementele numite”); plasa e2e întreagă (1 129; 12
picături: 3 defecte reale 701 / 702 / id-ul căutării, 9 teste puse la zi cu UI-ul); uneltele vizuale (703: contrast pe zebră, ținte pe telefon); dovezile pe copia
firmelor de test (211: 0 neîndeplinite, „imposibile azi” numite: 538 / 591 termenul D301 26.10 a trecut, 593 / C43 / C76 de la 01.11, 646 vechi, C110); registrele
(DEFICIENTE 249 rânduri + 682–703; DECIZII; GARZI; CONFORMITATE; F268). **533, închis de Costin la 27.10.2026:** cota impozitului pe lichidare rămâne 10%
(CF art.97 alin.(5), nemodificat de Legea 141/2025, care schimbă numai alin.(7), dividendele).

**Ce urmează (în ordine):** (1) regenerarea blocurilor din baza de test și a inventarului GARZI chiar înaintea porții (`l13_raport/regen_baza_test_garzi.py` din worktree-ul
`iconta_l13_garzi`; `scripts/scan_garzi_inventar.py --md`); (2) poarta lotului: `sh scripts/poarta_lot.sh`, în fundal, timeout 7200000, arbore curat, pe roșu repar cauza și
rulez din nou (regula 3d); (3) cu poarta VERDE: backup al bazei chiar înainte, apoi OPRIRE — publicarea (ff pe `main` cu aprobarea SHA-ului, post-commit manual, migrările
`--productie`, repornire, four-way) numai după ce Costin confirmă că cabinetul real nu lucrează (CLAUDE.md regimul pilot).

**De făcut la publicare (operații pe producție, cu backup chiar înainte; lista migrărilor se verifică cu `python -m core.migrari_registru verifica HEAD`):** migrările lotului 12 + 13
în ordinea registrului (cele 37 „nerulate pe producție”, între ele `migrare_inregistrat_oss`, `migrare_centru_cost_surse`, `migrare_lot13_salarii`, `migrare_vanzari_stoc`,
`migrare_mf_note`); cinci dintre ele ies cu `sys.exit` înainte de înregistrare (`patron_email`, `portal`, `termen_informative_decembrie`, `termene_anuale`,
`unic_numar_factura`): după rulare se marchează cu `python -m core.migrari_registru marcheaza <fișier> <motiv>`. Pe F1: `scripts/stoc2_409_1_dubluri_corectie.py --productie --scrie`,
`scripts/stoc2_619_documente_pe_jumatate.py --productie --scrie`, ștergerea ciornelor LIC-73 (691), deblocarea lunii 09/2026 cu motiv; `scripts/lot13_firme2_curata_731.py --productie
--proba`, apoi `--scrie --schema tenant_055` (confirmă schema F6); migrarea `core/migrare_explicatie_raport_z.py`; curățenia datelor de test; scriptul de citire C120 numai cu
aprobarea lui Costin (date ale cabinetului real). Tokenul Postmark se pune din `~/.iconta/postmark_de_activat.env` în `api_keys.env` NUMAI la publicare; cheia Anthropic „fiscalos3”
e deja instalată (procesul de producție o ia la repornire; „fiscalos” expiră 28.10, o șterge Costin din Console).

**Fronturi deschise:** 693 (VIES pe API-ul public și magazin: nu există decizie); 647 (WhatsApp: pașii în Meta, ai lui Costin); 268.1 / 560 (Postmark:
contul în mod de test până la verificarea domeniului — DKIM / Return-Path la furnizorul DNS); dovezile care se pot face abia de la 01.11.2026 (593, C43, C76, C19 / 629 / C172 / C173 pe D112 10/2026);
rămase din loturi vechi: C104, C161, C86, C70.

**Copia firmelor de test** a fost ȘTEARSĂ din baza de test (`dovada_firme_test.py --sterge`) după dovezi; capturile (262) sunt în `dovezi/lot13/` (nu în repo, ignorate de git),
manifestul `dovezi/lot13/AMPRENTE.json` e în commit, imaginile intră în ZIP-ul lotului.

**Rămase la Costin (nu le poate face executorul):** confirmarea că cabinetul real nu lucrează și aprobarea SHA-ului pentru publicare; `POSTMARK_SERVER_TOKEN` (verificarea domeniului);
ștergerea cheii vechi Anthropic din Console; pașii Meta pentru WhatsApp; comanda needrestart cu `sudo`; instalarea D112 J27.0.7 și crontab-ul `scripts/verifica_duk_publicat.py --zilnic`;
deciziile din raportul 13.1 §6.

### Anterior (lotul 11, păstrat ca istorie scurtă)

**22.10.2026 noaptea — LOTUL 11 (11.1, 11.2 forma a doua, 11.3) COMIS PE RAMURĂ, ÎNAINTEA PORȚII; NEPUBLICAT.** Ramura
`lucru/lot11-2026-10-21` (worktree `/home/costin/iconta_lot9`), un singur commit pe lot (registrele în el). 67 de rânduri din DEFICIENTE
atinse: 54 rezolvate cu e2e + mutație + dovadă pe ecran pe copia firmelor de test + datele existente (regula 3a); deschise: 247–248 (amânate
de Costin), C76 / C90 / C93 / C96 (dovada imposibilă înainte de 01.11.2026), C70 / C86 (fără ecran), C84, C97, 456 (decizii). Suita
întreagă rulată de două ori înaintea porții (46, apoi 5 picături, toate reparate pe cauză — DECIZII „Lotul 11: suita întreagă…” și „…suita
a doua”). Capturile de dovadă NU sunt în repo: manifestul `dovezi/lot11/AMPRENTE.json` (sha256) e în commit, imaginile intră în ZIP-ul lotului.
**23.10.2026 dimineața — porțile lotului 11 (confirmarea și aprobarea: comanda 11.4 pct.1 + „continuă: poarta 2 și, pe VERDE, publică”).**
Poarta 1 (`0dab561d`) ROȘIE: 5 picături pytest + cifrele necalculabile (ordinea migrărilor) — reparate în `d041b0ec`. Poarta 2 (`d041b0ec`)
ROȘIE numai pe plasă: 50 de erori din repornirea Postgres + `iconta-nou` de către needrestart la 06:24 (actualizarea automată a lui zlib) +
C102 (reparată) + garda 323 (citea și ciornele). Rularea țintită de după reparații a scos C103 — clasa din care C102 era o instanță
(răspunsul unei cereri vechi scris peste cel nou; câmpul înlocuit la re-desenare): 39 de funcții pe 20 de ecrane, trecute pe mecanismul unic
din `api.js`, cu gardă (DECIZII „C103”), comise în `ba2e04d4`. Poarta 3 (`ba2e04d4`) ROȘIE pe două teste din același fișier: firul de
fundal pornit după orice scriere (`uc_coada.reia_in_fundal`) lucra pe conexiunea comună a testului; cele trei fire cu bază trec acum prin
`db.fir_de_fundal`, oprit în suită, cu gardă (DECIZII „Lotul 11, poarta 3 ROȘIE”). Toate în commitul care conține această predare; urmează
poarta 4. Poarta se pornește DETAȘAT (`setsid nohup sh scripts/poarta_lot.sh`): cu plasa, durează peste 7200 s, limita unei sarcini
de fundal.
**Fronturi deschise:** (1) **poarta lotului** (`sh scripts/poarta_lot.sh`) și publicarea cer confirmarea lui Costin că cabinetul nu lucrează,
cu backup chiar înainte; regula 3d: pe roșu se repară și se rulează din nou, fără limită de rulări, fără a slăbi vreun test. (2) La publicare,
cele 10 migrări `--productie`, în ordinea registrului (`core.migrari_registru.in_ordine`; rulatorul refuză o migrare rulată înaintea celor din
`DUPA`): `borderou_storno_unic`, `borderou_tip_vechi`, `intocmitor_bilant`, `cui_fara_ro`, `curs_precizie`, `factura_tva_cote`,
`produse_categorie_tva`, `reevaluare_partener`, `serie_nr_descrieri`, `valoare_neta_linie`. (5) **needrestart repornește automat Postgres și
producția** după actualizările de securitate (fereastra `apt-daily-upgrade`, ~06:00–07:00): decizie cerută lui Costin (configurarea cere
`sudo`); până atunci, o poartă peste fereastră poate pica la fel. (3) Deciziile cerute (raportul lotului
11 §6): C97, 456, cursul mai vechi la validarea facturii primite în valută, B1_4 = 8 la norma parțială, C84 (a)/(b), dovada fără ecran C70 /
C86. (4) Pe producție se lucrează pe firmele de test (nota 186 a F1 a devenit „respinsă” între 21:07 și 21:09): referința F1–F5 poate
diferi la poartă din datele de retest — regula 7.3 pct.4.
**Ce urmează:** confirmarea lui Costin -> poarta -> pe VERDE: backup, `APROBARE_MAIN`, fast-forward, post-commit, migrările, restart,
four-way, ZIP, raportul §2.2.

**21.10.2026 — LOTUL 10 PUBLICAT INTEGRAL (comanda 10.3).** Producția e pe `22c71846` (four-way 16:24). La publicare, după backup: pasul
„borderou” al reparației F1, apoi cele 6 migrări `--productie`. După publicare, pe firmele de test (F1 = tenant_049; F1–F5 = tenant_049–053,
cabinetul „Cabinet Test Sesiunea B SRL”): localitatea / județul partenerilor pe 8 facturi F1–F3; 409 (stornare 168 + nota 169 cu „Factură 2
din 05.10.2026”); 7j (retur F1A9 — nota 170, ciornă, o validează contabilul —, lipsa 205,90 neimputabilă: nota 171 635=4427 43,24, cota
Marfei B 21); al doilea BA-1 -> BA-2 (C75). Referința F1–F5 refăcută: amprenta `a8e833cd…` (DECIZII „Comanda 10.3”). Scripturile de reparație
(în raport): fiecare pas se oprește dacă găsește datele deja reparate; nu se rulează a doua oară.
Commitul care conține această predare (registrele de după publicare) stă pe ramură, nepublicat.
**Fronturi deschise:** (1) acordul de publicare din 10.3 s-a consumat; orice publicare nouă cere confirmarea lui Costin. (2) **Lotul 11** —
răspunsurile din DECIZII „Comanda 10.3” pct.4 (422 clasa 286, C70 D101G v2, compensarea în valută refuzată, localitatea în fișa
partenerului, întocmitorul bilanțului, D205 fără rectificative, 8c, reorganizarea ecranelor fără derulare, cursul BNR verbatim, o singură
rotunjire TVA, NIR repetat refuzat, borderoul prin stornare, CUI fără „RO”, semaforul D205 cu 457, reevaluarea pe soldul partenerului).
(3) Deciziile cerute în raportul 10.3 §6: **C75** (borderourile dinainte de lotul 9 cu `tip = 'factura'` — migrare pe datele cabinetului
pilot) și **C76** (ajustarea TVA a lipsei la inventar nu ajunge în D300). (4) Nota 170 (retur F1A9) pe F1 e ciornă; F1 mai are ciornele
135 și 157 (borderourile), deci depunerea pe F1 10/2026 rămâne oprită până la validare (436).
**Ce urmează:** comanda lotului 11; fără publicare și fără repornire până la un acord nou al lui Costin (cu confirmarea că nu lucrează cabinetul).

**20.10.2026 dimineața — LOTUL 9 PUBLICAT INTEGRAL.** Producția e pe `5907e639` (four-way 05:06). La publicare, după backup: cele cinci
migrări `--productie`; validarea unică a ciornelor PFA (`scripts/valideaza_note_interne_pfa.py --productie`): 0 validate, 0 refuzate (nu era
nicio ciornă de validat); reparația 409 pe datele cabinetului (aprobată: „Aprob reparația pe date”): nota veche rămâne (R1), stornarea ei +
nota corectă cu documentul „Factură 2 din 05.10.2026”, amândouă validate; rulajul 607=371 al zilei rămâne 100,00. Scriptul reparației nu e
idempotent — NU se rulează a doua oară.
**Fronturi deschise:** (1) acordul de publicare s-a consumat; orice publicare nouă cere confirmarea lui Costin. (2) §6 al raportului de
închidere a lotului 9 (deciziile cerute acolo). (3) Cursa 500 din `/eu/ciorne` în curățenia e2e (firma ștearsă în timpul cererii) —
neatinsă de lot, de tratat ca fir propriu.
**Ce urmează:** comanda următoare a lui Costin (lotul 10); regulile: poarta o dată pe lot (§2.3 pct.13), subagenți în paralel numai pe
fișiere disjuncte, testele grele secvențial (§2.3 pct.14).

**20.10.2026 noaptea — LOTUL 9 COMIS, LA POARTĂ.** Rularea țintită (113 min) a prins 14 pytest + 23 e2e: o regresie a lotului (chitanța
furnizorului fără factură era refuzată ca avans fără destinație — reparată, DECIZII 20.10), gărzi pe codul nou, migrările lipsă de pe baza de
test și teste vechi care descriau comportamentul de dinainte; toate reparate, reluarea 76 / 76 e2e, verificator TOTAL 0, uneltele vizuale
refăcute. Comanda 9.4: regula de permisiuni pentru producție — pusă de Costin în `/permissions` (clasificatorul refuzase scrierea ei de către
sesiune). Pe VERDE: backup, `APROBARE_MAIN`, fast-forward, post-commit, cele CINCI migrări `--productie` (`migrare_plan_conturi_omfp`,
`migrare_cont_linie_primita`, `migrare_borderou_achizitie`, `migrare_avans_nir_ajustare_nota`, `migrare_cim_salariat`), validarea unică a
ciornelor PFA (`scripts/valideaza_note_interne_pfa.py --productie`, numai numărători), reparația 409, four-way. Pe ROȘU: §2.3 pct.13.

**19.10.2026 noaptea — LOTUL 9 ÎNCHIS DE COSTIN („Lotul 9 se închide așa cum am stabilit”, DECIZII „Închiderea lotului 9”): tot ce rămăsese, făcut pe ramură (405, 404, 412, 394, 368 + C65–C67, C61 în formular, C63 cu „Pleacă marfa acum?”); urmează commitul, poarta lotului 9 (o dată) și, numai pe VERDE, backup + publicare — cu confirmarea că cabinetul nu lucrează. 409 (reparația pe datele cabinetului) cere permisiunea de a citi producția.** (Starea de dinainte: lotul 9 lucrat, nepublicat, fără poartă.)
Aceeași ramură `lucru/lot9-2026-10-19` (worktree `/home/costin/iconta_lot9`), un commit pe tot lotul (registrele în el). 9.2: 398–417
(prioritarele 406, 410, 411, 417 rezolvate; 403, 408, 417 cu e2e; 404, 412 parțial; 405, 409 cer decizie); 9.3: 418 a/b/c și 419 rezolvate;
C57–C64 (C61: XML-ul facturii către un client român fără județ — FACT1 `nok` — completat din ANAF la trimitere; C62: stornarea se trimite în
SPV; C63: transformarea proformei păstrează documentul, parțial — stocul e decizie; C64: confirmarea transformării nu mai șterge detaliul). `e2e_lot92.py` + mutațiile (raportul). Două migrări noi: `migrare_cont_linie_primita`, `migrare_borderou_achizitie` (plus
`migrare_plan_conturi_omfp` din 9.1) — la publicare, toate trei cu `--productie`. **Poarta lotului 9: o singură dată, numai la comanda lui
Costin** (9.2: „Fără poartă, fără publicare, fără repornire”; 9.3: poarta după 9.1, 9.2 și 9.3). **Publicarea și restartul: numai cu acordul
lui** (backup, `APROBARE_MAIN`, fast-forward, post-commit, cele trei migrări `--productie`, four-way). Deciziile cerute: raportul §6 (9.1:
394 Migrare cabinet, Search Console, notele la PFA; 9.2: 405, 409, 412, 404; închiderea: stocul la factura din proformă / aviz — C63,
stornarea unei facturi 751, adresa clientului român în formular — C61).

**19.10.2026 seara — LOTUL 9 (comanda 9.1) LUCRAT, NEPUBLICAT; oprit pentru raport (E.3).** Ramura `lucru/lot9-2026-10-19` (worktree
`/home/costin/iconta_lot9`, din `lucru/dupa-lot8-2026-10-19`): deciziile A.1 (359 — amortizarea continuă de la cifra preluată, în motor),
A.2 (362 — 2112 liniar pe 10 ani), A.3 (nomenclatorul obligațiilor); nerezolvatele lotului 8 (378, 359, 362, 368, 371, 349, 323; 321 / 322
probate pe un cabinet nou de test); 382–397 (394 parțial: Migrare cabinet cere decizia de rearanjare); 387 planul de conturi întreg (+
`migrare_plan_conturi_omfp`, rulată NUMAI pe baza de test — la publicare: `--productie`); C52–C57; cheile: WhatsApp în `api_keys.env`
(numărul refuzat de Meta — EXTERN), Search Console (10 adrese retrase + robots), Brevo -> Postmark (EXTERN). `e2e_lot91.py` 28 de teste.
Poarta lotului 9: o singură dată pe lot (E.1) — rezultatul în raportul 9.1. **Publicarea și restartul: numai cu acordul lui Costin (E.2)**;
la publicare: backup, `APROBARE_MAIN`, fast-forward, post-commit, migrarea `migrare_plan_conturi_omfp` cu `--productie`, four-way. Restartul
aduce în procesul viu și cheile WhatsApp (webhook-ul de producție răspunde abia atunci tokenului nou).

**19.10.2026 dimineața — LOTUL 8 PUBLICAT INTEGRAL.** Producția e pe `27f4fab3` (lotul 8, 8.2; four-way 07:32). Publicat din ramura
`lucru/lot8b-2026-10-18` (worktree `/home/costin/iconta_lot8b`): 341–381 rezolvate, fiecare cu e2e în
`frontend_test/e2e/e2e_lot82.py` (43 de teste) și mutație roșie (`mut82.json`); regula importurilor de migrare (pct.4) pe toate importurile;
R95 închisă (D100 la profit pe semafor); 46 de articole din ghid corectate; restul lotului 8 (bara de stare fixă; lista cheilor Meta /
WhatsApp, Postmark, Search Console în LANSARE). Trei migrări noi (`migrare_partener_linie`, `migrare_ajustari_fiscale`,
`migrare_mf_amortizare_preluata`), rulate pe producție la publicare (19.10.2026 07:31–07:32).
**Fronturi deschise:** (1) acordul de publicare din 18.10 seara s-a consumat (lotul 8 publicat la 07:32, înainte de 08:00); orice publicare
nouă cere confirmarea lui Costin. (2) §6 al raportului 8.2: 359 (care cifră continuă când amortizarea
preluată diferă de cea calculată), 362 (2112 se amortizează — confirmare), denumirile obligațiilor D100 / D112 (nomenclatorul ANAF complet
nu e local). (3) Cheile Meta / WhatsApp, Postmark și exporturile Search Console — de la Costin (LANSARE „Lotul 8, comanda 8.2 pct.5”).
## FRONTURI DESCHISE, cu blocajul fiecăruia

- **RESTARTUL OPRIT — ÎNCHIS (10.10.2026, 06:49)**: Costin a rulat `~/ghid_incoming/reguli_fond_2_productie.sh` — backup
  `iconta_v2_pre_reguli_fond_2_20261010_0649.dump`, regulile R6–R10 pe 5/5 scheme + triggerul declarațiilor, rulatorul a publicat
  statica lui `6f2a8d26` și a repornit aplicația (06:49:28). Fereastra de nepotrivire JS/backend (04:56–06:49) s-a închis.
- **Deciziile cerute de „Retestul plasei” (§6) — ÎNCHISE** de comanda „Răspunsul §6” (10.10.2026, verbatim în DECIZII), executate.
- **DECIZIE CERUTĂ (raportul „Răspunsul §6”, §6):** uneltele de probă și de măsurare cu adresa implicită pe 8010 (producția) — 22 de
  fișiere în `frontend_test/` + `scripts/` (lista în raport; cele 7 din `core/` sunt legitime: adresa aplicației în linkuri, sonda producției, agenda). `scan_casete.py` trecut pe `PROBA_BAZA` (8011) în lot; restul așteaptă
  regula: implicitul tuturor = instanța de probă (cu producția numai cerută explicit), sau rămâne cum e.
- **Deciziile cerute de raportul „Registrul deficiențelor” (09.10, §6) — ÎNCHISE** de comanda „Retestul plasei” (DECIZII 09.10.2026).
- **Registrul de parametri fiscali**: R0, R1, R2a (`e798335b`), R2b (`5c4a3161`), R3 (`e69198fb`) comise; **R4 BLOCAT: „Oprește R4. Nu e
  aprobat.” (Costin, 11.10.2026)** — se reia numai cu aprobarea lui. La R8: declarațiile — „înainte” cu
  `--cod-din=<arbore al commitului R2a>` (unealta refuză un arbore din care nu vine `core` sau cu alt API); suita — commitul R2b dintr-un
  worktree și HEAD, în aceeași zi, `amprente_suita.py --compara` (verdict pe amprentele distincte).
- **Deciziile cerute de raportul R3 / comanda 10.10 seara (§6) — ÎNCHISE** de comanda „Oprește R4” (11.10.2026): (1) fereastra = cele 4 stări
  ale cardului, executat; (2) 221: din bilanțul anului precedent, altfel manual cu avertisment, niciodată gol — executat; **pe producție,
  F1/F2/F3 nu au bilanțul 2025 în aplicație: bilanțul 2026 cere acum completarea manuală a coloanei „An precedent” pe ecranul Bilanț**;
  (3) /tmp curățat (25 de fișiere găsite, nu 26).
- **Deciziile cerute de raportul „Oprește R4” (§6) — ÎNCHISE** de comanda Costin 12.10.2026 (verbatim în DECIZII): (1) poarta rămâne la 63
  de minute, fără server nou; accelerarea testelor lente (`test_frecventa_…`, `test_prag_per_articol`, `test_scan_instrumente`,
  `test_reverificare`, `test_trasee`) numai când nicio deficiență nu e deschisă (CLAUDE.md §2.3 pct.12 e); (2) 221 interpretarea (b)
  aprobată; (3) cele 11 bife CF art.17 confirmate; (4) F1–F5 completează manual „An precedent” pe 2026, S1005 2025 al lui F1 nefolosit;
  (5) mutația scăpată închisă, executat.
- **MIGRAREA `data_infiintare` — RULATĂ** (12.10.2026 11:28, de Code, cu autorizarea explicită a lui Costin pentru ea; copie a tabelelor
  în `~/iconta_backups/firma_profil_pre_data_infiintare_20261012_1128.sql`). Regula generală rămâne: migrările pe producție le rulează
  Costin. Rulatorul cheamă acum și four-way-ul după restart.
- **C10 — ÎNCHISĂ** (`6dea8a28`): F20 S1003 pe rândurile formularului oficial 2025, cu denumirile lui; interpretările 6811 / 6818-7818
  confirmate; sinteticele 658, 681, 741, 761, 781 opresc generarea cu analiticul cerut (lotul care conține această predare).
- **741 fără analitic — DECIS** (Costin 12.10.2026 seara, pct.3): „rămâne decizia din 12.10. Generarea se oprește și cere contul
  analitic.” Extinsă la clasa calculată pe F30 cap.XIX pentru S1005 (658, 681, 761).
- **233–236, C12, C13 — ÎNCHISE** (lotul care conține această predare): totalurile fără câmp, calculate ca în formular; denumirile din
  formular, curate, în ordinea lui; primul exercițiu după OMFP 1802/2014 pct.22 alin.(1); tipul bilanțului reținut pe firmă; F10 și F20
  S1005 pe listele formularului 2025 (436 — CAM-ul de plată — intră la rd.13).
- **C15 — ÎNCHISĂ, varianta (c)** (decizia Costin 12.10.2026 seara; lotul care conține această predare): bilanțul se oprește cu „închide
  clasele 6/7 în 121 la 31.12”, cu rezultatul și conturile; închiderea în 121 nu mai e numărată ca rulaj nicăieri (bilanț, D100, D101,
  centre de cost). **Pe producție: toate cele 5 firme de test au 6 / 7 neînchise la 31.12.2026 — bilanțul lor se oprește până la nota de
  închidere.**
- **VARIANTA (a) — ÎNCHISĂ** (aprobată 13.10.2026; lotul 1 al comenzii de azi): butonul „Propune nota de închidere la 31.12.<an>” de
  lângă refuz scrie două note ciornă (regularizarea TVA, închiderea 6/7), validate apoi în Jurnal. **242 — ÎNCHISĂ**: refuzul bilanțului
  arată toate motivele deodată.
- **LOTUL 2 — /ghid/ (a–e) — ÎNCHIS** (lotul care conține această predare): 45 de grupuri / 90 de pagini măsurate (`ghid_suprapuneri.csv`,
  nimic comasat); denumirile și expresiile din cod scoase din 1.056 ghiduri; „Actualizat la …” pe fiecare ghid; `X-Robots-Tag: noindex` pe
  rutele aplicației; publicarea ÎNGHEȚATĂ la cele 6.558 de sluguri din `ghid_publicate.txt` — **un ghid nou nu se publică până la decizia
  lui Costin** (gard `core/test_ghid_publicare.py`). **C17** (contrastul paginilor publice) și **C18** („0” pe listele cu buline din
  procedură) — ÎNCHISE.
- **§6 COMANDA_13_10 — ÎNCHIS** (lotul care conține această predare): 45 de ghiduri comasate (301, `ghid_comasate.csv`, publicate 6.513);
  proza despre cod numită de Costin = 0 peste tot (gard absolut); 69/71 ghiduri cu temei literal; măsurarea semantică raportată;
  294 de ghiduri corectate pe fond (rânduri D300 2026, IMCA 0,5%, trimestrul I 2026, casete cu proză, contradicții). Citatele literale:
  `core/ghid_citate.py` + clichet. **C20** rezolvată (e2e `test_def_c20_…`). Poarta din 13.10 respinsă la cifre (ciorne pe F2) ->
  decizia Costin 14.10 varianta (c): lunile numai din notele validate, referința rescrisă (amprenta în DECIZII).
- **PCT.2 al comenzii din 14.10 — ÎNCHIS** (lotul care conține această predare): **243** nota de închidere numai după 31.12 (varianta
  aleasă, motivul în DECIZII) + validarea refuză nota care nu mai corespunde soldurilor; **244** motivul „Notele de închidere propuse
  așteaptă validarea” cu legătura spre Registrul jurnal pe decembrie; **245** sursa notei în cuvinte (11 surse). Pe drum: bomba de
  calendar din `core/test_retest2.py` (ar fi oprit poarta din 01.11.2026) reparată + gard. **Ciornele de închidere pe 31.12.2026 de pe
  F2 (producție, 13.10) rămân ciorne** — nevalidabile până după 31.12.2026; nu le-am șters (date de producție).
- **PUBLICAREA CU APROBARE (Costin, 14.10.2026, după raportul pct.2):** „Când termini pct.2, NU publica și nu reporni producția. Comite pe
  main local, oprește-te înainte de publicare și raportează. Publicarea o aprob eu, după ce confirm că acel cabinet pilot nu lucrează în
  aplicație.” Executat: poarta pct.2 verde (14:27–15:36) cu `post-commit` neexecutabil (git l-a sărit; hook-ul n-are oprire), bitul pus
  la loc imediat; publicarea aprobată 15:52 („Publică 12998290 acum (cabinetul pilot nu lucrează în aplicație)”) și rulată cu
  `sh scripts/githooks/post-commit` (15:52:46–15:53:05). **De reținut pentru loturile următoare: orice commit pe main publică și
  repornește automat — dacă regula „publicarea o aprob eu” rămâne în vigoare, întreabă înainte de fiecare commit / poartă.**
- **REGIM PILOT (14.10.2026, verbatim în DECIZII):** publicare / restart / migrări / poartă NUMAI după ce Costin confirmă că cabinetul nu lucrează, cu backup chiar înainte; nicio citire / scriere în datele cabinetului fără aprobare; observațiile „expert contabil” au prioritate absolută. Lucrul în `/home/costin/iconta_lucru`; commit pe ramura de lucru tot prin poartă (commit-msg) -> tot cu acord.
- **CE E ÎN LUCRU ACUM (15.10, seara): LOTUL 5**, pe `lucru/lot5-2026-10-15`, worktree `/home/costin/iconta_lucru` (comanda în DECIZII
  „Poarta o dată pe lot”; firul L5 în TESTE): (1) **poarta o dată pe lot** — commitul NU mai rulează suita; poarta completă = `sh
  scripts/poarta_lot.sh` NUMAI la „Lotul 5 e complet”, iar `main` cere `VERDE <sha>` în `<git-common-dir>/poarta_verdicte.log` (CLAUDE.md
  §2.3 pct.13; în `~/iconta_nou` intră la publicarea lotului 5); între comenzi `scripts/poarta_scurta.py`; (2) **257 Cloudflare
  Turnstile** — cod + e2e gata (cheile de test în plasă); cheile de producție în `~/.iconta/api_keys.env` și nginx-ul cu CSP-ul nou puse
  de Costin (15.10 seara, verificate fără afișarea cheilor; `core/test_nginx_csp.py` verde); activ pe producție la publicarea lotului 5; (3) DEFICIENTE 247–257
  aliniate la răspunsul lui Costin. Lotul 4 publicat 18:01 (`48465e7d`); scriptul de backup instalat de Costin (11:42, identic).
- **Comanda 3 a lotului 5 (15–16.10.2026):** 258–270 rezolvate (e2e + mutații), 271 cauza aflată (nereparată, la cerere), 6b alerta
  de load; găsite pe drum C36–C40 (C38, C40 „neverificat”). Deciziile de confirmat: DECIZII „Lotul 5, comanda 3: ce s-a hotărât pe drum”.
- **Comanda 4 a lotului 5 (16.10.2026, ultima; DECIZII „Lotul 5, comanda 4”):** 268 corectat (dezabonarea numai pe recomandări și sinteza
  zilnică), 271 reparat (sonda citește commitul procesului din `public.instante`), migrarea numelor (269), „scadențe apropiate”. **„Lotul 5 e
  complet”** + acordul de publicare dat pe poarta VERDE (cabinetele de pe producție sunt toate de test — pilotul nu există încă). Ce s-a
  întâmplat la publicare (poarta, backup, four-way) e în raportul comenzii 4 și în ISTORIC.
- **LOTUL 5 — PUBLICAT (16.10.2026 12:45, `6c4917d0`, acordul din comanda 4 pct.4):** backup 12:43, ff `48465e7d..6c4917d0`, post-commit,
  migrările `sanatate_load15`, `emailuri_dezabonate`, `fisiere_private` (0 capturi de mutat: pe producție `raportari` e goală, iar
  `static/raportari` nu există), `ciorne_proprii`, `reguli_fond`, `reguli_fond_2` (5 / 5 scheme), `nume_conturi_vechi` (2 conturi);
  restartul de către rulator. Șterse cu `gdpr_sterge` (log 58, 59): „Cabinet Test Inregistrare” (48766), „Cabinet Test Inregistrare 253”
  (48767) și cererea neconfirmată costin.hateganu+test253c@gmail.com; alte 2 cereri în așteptare au rămas (necerute). Sonda (271) la 13:00:
  `repornit=True (deploy)`, fără alertă. Turnstile (257) activ pe producție de la această publicare.
- **URMEAZĂ:** comanda următoare a lui Costin (lotul 6). Nimic în lucru; ramura `lucru/dupa-lot5-2026-10-16` poartă registrele de după publicare.
- **CE ERA ÎN LUCRU (până la 14.10 15:53):** nimic. Arborele are o singură modificare: această predare (necomisă — un commit trece prin poarta de ~70 min și
  repornește producția la final; se comite odată cu lotul următor sau când aprobă Costin).
- **URMEAZĂ (comanda 14.10, în ordine, fiecare lot cu raport și ZIP) — NUMAI după comanda lui Costin („După raport, nu porni pct.3;
  aștepți”):** pct.3 C19 (D394 E / F după OPANAF 2194/2025, citat verbatim) ->
  4a proza despre cod (clasa largă) -> 4b cele 1.348 de citate -> 4c comasarea nivelului A (324 de grupuri). Nimic din afara comenzii.
- **DECIZII CERUTE (raportul lotului §6) — RĂSPUNSE 14.10.2026 (verbatim în DECIZII): C19 se corectează (lot separat); 4a, 4b, 4c (nivelul A)
  aprobate, în loturi separate; nivelul B nu se comasează. Ordinea: pct.2 (243–245) -> pct.3 (C19) -> 4a -> 4b -> 4c. Erau:** (1) **C19** — D394 E / F declară exporturile și livrările intracomunitare și omite
  serviciile non-UE cu taxare inversă (OPANAF 2194/2025 pct.8–10); corectura schimbă ce se depune la ANAF; (2) clasa largă de proză despre
  cod (1.312 ghiduri, sub clichet); (3) cele 1.348 de citate vechi care nu se regăsesc literal (1.089 de ghiduri, sub clichet); (4) grupurile
  semantice (324 / 82 de familii) — comasare sau nu.
- **C14 — ÎNCHISĂ** (lotul care conține această predare): F30 cap.XIX scris pe listele și calculele formularului (`Table8_an_micro`), pe
  ambele coloane; S1005 cu activitate valid pe DUK; „An precedent” manual cere și cap.XIX, verificat cu F20 la salvare.
- **237, 238, C16 — ÎNCHISE** (lotul care conține această predare): refuzul o singură dată pe ecran; refuzul soldurilor fără loc rescris
  pentru contabil (un rând pe cont, acțiunea, temeiul OMFP 1802/2014); S1003 F30 rd.01 / 02 din profitul net.
- **Deficiențele găsite de Code au prefixul C** (decizia Costin 10.10.2026): fostele 220–226 sunt C1–C7; 220–225 sunt ale lui Costin.

- **ÎNCHIS în lotul „registrul deficiențelor” (09.10.2026) — fostul front URGENT al notei de corecție:** pe tenant_049, fișa de magazie arată 0 pentru NIR 2 și
  NIR 1, iar 371 ține 1.150 lei — stornările 8 și 9 din `miscari_stoc`, scrise greșit la respingerea notelor 121/122. Codul e reparat
  (nu se mai poate repeta); datele NU. Propunerea (ștergerea celor două rânduri, apoi retrimiterea 121/122) e în DECIZII 09.10.2026;
  scrierea ei a fost refuzată de permisiunile sesiunii — o rulează Costin sau o autorizează. Tot acolo: gardul „migrarea înainte de
  restart” (clasa care a lăsat Casă căzută între restart și migrare) — LIPSĂ în GARZI 09.10.

- **DECIZIE CERUTĂ (lotul „Retest 2”, raportul §6):** pct.8 — clic pe firmă în lista Control fiscal deschide, pe cabinetul de test,
  „Detaliu firmă” cu grupurile fiscale (nereprodus, captura `b8_click_firma.png` în ZIP): pe ce ecran / din ce loc a apărut meniul
  general al firmei? Fără răspuns nu se schimbă nimic (nu se ghicește un defect).
- **DECIZIE CERUTĂ (lotul „Retest 08.10”, raportul §6 — fără răspuns încă, repusă în raportul „Retest 2”):**
  1. **Nota 118 a F1 (chitanța CHF1-1) e validată**, cu descrierea veche („DANTE INTERNATIONAL SA”). Codul scrie de acum descrierea
     întreagă (felul, chitanța, factura stinsă, clientul); nota validată n-a fost rescrisă (istoria nu se atinge). De ales: rămâne așa,
     sau i se rescrie descrierea (numai textul, nu sumele).
  2. **Mesajele de validare ale generatoarelor manuale (31 de fișiere, 271 de mesaje)** poartă nume interne de câmp (`d_temei=1 cere
     IBAN`, `categ_venit`) — aceeași clasă ca pct.14, pe clichet din 19.08 (`test_mesaje_generare_fara_camp_intern`, nu crește). De ales:
     campanie de rescriere acum (etichetă umană câmp cu câmp, din structura ANAF) sau rămâne pe clichet.
- **Bilanțul 4428 numărat de două ori — ÎNCHIS** de „Retest 08.10” pct.1 (analiticul 4428.02; datoria strictă scoasă).
- **Deciziile cerute de lotul „Deciziile 08.10” (§6, 1–7) — ÎNCHISE** de „Deciziile 08.10 §6” (DECIZII 08.10.2026, executarea).
- **Constatările parcurgerii g11/g08/g09 (06.10)** — C1, C2, C7, C5, C6 reparate și C3, C4, C11 decise și executate pe 07.10 (GARZI
  07.10.2026). **Rămân deschise** (fără comandă nu se iau la rând): C8, C10, C12, C14, C15, C16 în GARZI 06.10.2026 (marja turism negativă,
  reevaluarea cu cont lipsă, „nimic de amortizat” fără motiv, declarația față de balanța validată, F248 „fără ecran”).
- **Deciziile cerute de lotul 07.10 B (metodele de stoc, NIR-ul legat, Z-ul la cantitativ-valoric) — ÎNCHISE** de „Deciziile 07.10”
  (DECIZII 07.10.2026; D1 cu restanța `test_datorie_stoc_cantitativ_la_pret_de_vanzare_si_fifo`).
- **Search Console (Costin):** de șters vechiul `sitemap.xml` și de trimis `https://iconta.eu/sitemap-index.xml` — namespace-ul și
  declarația XML verificate pe răspunsul servit (T9, 08.10): nimic de reparat în cod; retrimiterea e a lui Costin.
- **Notificările fără element** (44, 45, 46, 48) — ÎNCHIS de „Deciziile 08.10” pct.4: `rezolvata = 'inexistent'` prin
  `core/migrare_decizii_0810.py` (rulată pe producție după publicare, cu backup — rezultatul în raport); gardul
  `notificari_element_ck` nu mai primește altele.
- **Termenele de depunere nesursate (07.10, datorie nouă)**: 29 de tipuri n-au termen în `core/scadente.py`; coada le pune perioada
  de raportare („anul 2025”), nu un termen ghicit. Ratchet `test_niciun_tip_nou_fara_termen_de_depunere` + xfail strict
  `test_datorie_toate_tipurile_au_termen_sursat` (lista `_FARA_TERMEN_07_10`). Se închide tip cu tip, cu temeiul citat.
- **Validatoarele DUK**: comparația cu ANAF expiră la 30 de zile (`core/test_duk_instalat.py` pică singur din 07.11.2026) —
  atunci `scripts/verifica_duk_publicat.py`, instalarea celor în urmă, `--scrie`, probele DUK.

- **Contract uniform A1**: pasul D1 (d112) EXECUTAT în lotul 07.10 (`CONTRACT_BASELINE` 3 -> 2). Rămân d406 (D2) și d390 — „nu acum”,
  fără declanșator scris (nu e o restanță care se ia la rând; vezi „Fără o comandă a lui Costin nu se pornește nimic”).
- **F1 etapele 9–11** (depunere reală prin SPV, ieșiri externe): **[EXTERN]** — certificat/token ANAF, depunere efectivă.
- **D212**: validatorul ANAF pentru OPANAF 2736/2025 (agricol pe normă, opțiunea CAS lit.B, CASS pe pensiile din străinătate) —
  **[EXTERN]**, datorii stricte în `core/test_datorie.py`.
- **R40**: nicio declarație depusă efectiv la ANAF prin aplicație — se închide prin folosire, nu prin cod. **R121**: P300/RO e-TVA fără
  acces programatic — **[EXTERN]**.
- **Contul Ana din producție**: „Poate pregăti” e acum bifat (de Costin, din Asistenți; citit 06.10: pregăti = da, valida = nu,
  depune = nu). Consecință: orice notă ciornă pe care o scrie intră în coada de validare a cabinetului (coada de producție: goală la
  06.10). Datele ei nu se ating din cod (decizia 04.10, pct.6).
- **Restul restanțelor**: numărul se DERIVĂ (`scripts/raport_b.py`, `scripts/scan_ramas.py`), nu se scrie aici.

## DECIZII ÎN VIGOARE care schimbă cum se lucrează (detaliul în DECIZII.md)

- **Retest 2**: textul se judecă pe ECRANUL afișat (decizia Costin, pct.2) — orice lot care atinge ecrane reface
  `frontend_test/vizual/text_ecran_scan.py --artefact` (gard `core/test_text_ecran.py`: UI-ul și instrumentul de acum, zero defecte);
  regula E18: proba unui ecran atins = captura + fraza contabilului, altfel „neverificat”; perioadele în trei forme (`LL/AAAA`,
  `T3/2026`, `2026`); un rând de declarație se numește cu rândul formularului (`d300_randuri`, `d101_randuri`); o operațiune de casă cu
  notă validată se stornează (`POST …/casa/operatiuni/{id}/storneaza`); „la zi” = ultima lună încheiată; un `raise` care nu ajunge la
  contabil poartă `# invariant-intern-ok: <motiv>` (plafon 27).
- **Retest 08.10**: TVA-ul din prețul de raft pe `4428.02` (NIR GV `371 = 4428.02`, descărcarea inversă), bilanțul îl scade numai la rd.05;
  o lună (perioadă și evidența facturilor) se închide după ultima ei zi; închiderea evidenței facturilor numai din cardul „Închidere
  lună”; textul afișat fără cod / fără majuscule de accent (gard `core/test_text_afisat_limbaj.py`); în fereastra largă nu se strânge
  nimic în afara zonelor declarate (`FER_LARG_STRIVIT`); acțiunile de rând (≥3 butoane) într-un meniu (`ACTIUNI_RAND_LIBERE`); 731–738
  nu mai sunt în șablon.
- **Deciziile 08.10 §6**: NIR-ul fără factură scrie 371 = 408 și 4428.01 = 408; factura legată: 408 = 401, 4426 = 4428.01, diferența de
  preț în luna facturii (378 / ajustare în fișă / 607); se leagă pe ambele metode și între exerciții (forma veche: stornare, numai în
  exercițiu); luna preluării = câmpul din Date firmă, altfel propunerea (cel mult luna primei note); **R36 — evidența = ce a validat un
  om**: nicio rută nu scrie `validata` direct (amortizarea, bonul, Z-ul tastat intră ciornă), a doua generare înlocuiește ciorna
  nevalidată (T1), balanța arată numai validatul, porțile declarațiilor avertizează (nu blochează) când perioada are ciorne.
- **Deciziile 08.10**: factura de marfă (371, global-valoric) peste un NIR „fără factură” nelegat al aceluiași furnizor cere alegerea
  (NIR-ul propus — stornarea în roșu a costului lui — sau „altă livrare”, consemnată); poarta verifică întâi mesajul, apoi pytest;
  notificarea de acțiune poartă mereu elementul; **registrele intră în commitul lotului** (o poartă pe lot, CLAUDE.md §2.3 pct.10).

- **Ghidurile**: metoda arhitectului — Claude în chat redactează și verifică, Costin aprobă titlurile, Code publică.
- **Bifa C&D**: cere «Poate valida» (PIVOT 08.10, W4 — schimbă regimul fiscal al activului); fiecare schimbare se jurnalizează în
  `mijloace_fixe_jurnal`.
- **Factura din bon**: marcată în toate ieșirile (nu omisă, nu vânzare nouă); se naște încasată.
- **Chitanța fără factură**: la firma exceptată de la AMEF = vânzare cu cotă (Î2); la cea neexceptată = încasare de creanță (5311=4111).
- **Drepturile pe rol (04.10, „varianta 2”)**: „Poate pregăti” = munca curentă; „Poate valida” = validări, înregistrarea amortizării,
  închiderea lunii; „Poate depune” = depunerea; administratorul = firme, asistenți, chei API, GDPR, abonament, datele cabinetului,
  deblocarea perioadei; mereu pe firmele alocate. Lista administratorului e exhaustivă; restul scrierilor pe firmă = „Poate pregăti”.
- **Confirmările (04.10, PIVOT)**: fluturașul, PDF-ul chitanței, poza bonului = „Poate pregăti” (R52 răsturnat); regimul de TVA =
  „Poate pregăti”, fiecare schimbare în `firma_profil_jurnal` (utilizator, dată, vechi → nou); REGES: cheile = administrator, trimiterea
  și răspunsurile = „Poate depune”; planul de conturi = „Poate pregăti”; aprobarea bonului din portal și Z manual = „Poate valida”.
- **Lotul 06.10**: seria facturii obligatorie (refuzul o cere în mesaj, emiterea continuă); notele automate fără document extern
  primesc document intern numerotat; metoda de stoc e setare explicită (NULL = refuz la orice ieșire de marfă); Date firmă
  jurnalizate; salariile = sumele din D112 (rotunjite aritmetic pe salariat, CAM împărțit pe cartele = cod 480); povestea = text
  simplu, „Rezultat înainte de impozit”, fără restanțe (decizia A).
- **Povestea lunii (05.10)**: generarea, editarea, ciorna = „Poate pregăti”; aprobarea (rută proprie) și trimiterea = „Poate valida”.
  Textul generat folosește exact „venituri” / „cheltuieli” / „rezultat” și sumele pachetului (verificat după generare).
- **Ferestrele**: cele informative se închid din X și cu Esc (`inchidereDialog`); cele cu câmpuri doar din X (DS cap.9 v2.64).
- **Deciziile 07.10 (08.10 în producție)**: stocul la preț de vânzare și FIFO „nesuportat încă” (restanță); NIR-ul legat de factură scrie
  numai adaosul și TVA neexigibilă; Z-ul la cantitativ-valoric se validează numai cu descărcare pe articol sau „fără marfă”; faptele
  salariatului (normă, funcția de bază, scutirea) se cer pe orice drum; seria chitanței se cere la prima folosire; respingerea stornează
  stocul (în roșu) și documentul se reface; retrimiterea neschimbată cere confirmare; notificarea se rezolvă la schimbarea stării;
  primele / sporurile / orele suplimentare intră în brut și în baze; o singură poartă completă pe lot.

- **Deciziile 08.10, completările (seara)**: balanța are cinci egalități — `rul_*` = luna (aceeași mulțime ca jurnalul), cumulatul anului
  se cere pe nume (`documente_api.rulaje_cumulate`); D300/D394/D390 și D406 au porți în coadă (4427/4426, respectiv GL = rulajul
  balanței); Control fiscal numără de la luna preluării, „de urmărit” = 30 de zile, „depusă în afara iConta” (`declaratii_depuse.sursa =
  'extern'`, `recipisa`); rezumatul declarației stă pe `sinteza`, nu pe `avertismente`; închiderea lunii cere amortizarea lunii.

## DACĂ CONTINUI DE AICI

1. **Ritualul de început** (CLAUDE.md §5): `pwd; hostname; git log --oneline -1; git rev-parse --is-inside-work-tree;
   ./venv/bin/python -m core.agenda` — trebuie `/home/costin/iconta_nou`, `iconta-prod`, arbore git valid.
2. **Comanda deschisă**: registrul unic de parametri fiscali + interdicția 26 (DECIZII 08.10.2026, „Comanda Costin: registrul unic …”).
   Pașii R0–R16 sunt în TESTE.md („În lucru acum”); R0, R1, R2a, R2b, R3 comise; **R4 e BLOCAT până la aprobarea lui Costin** —
   regula 4a (CLAUDE.md §2.3 pct.12): deficiențele numerotate trec înaintea firelor interne.
   **Fără o comandă a lui Costin nu se pornește nimic altceva** (secțiunea de mai sus). Cu o comandă: firul se scrie întâi în TESTE.md
   („În lucru acum”, cu pașii), decizia în DECIZII.md (verbatim), apoi codul.
3. **Fiecare temă se încheie la fel**: gard + mutație (backup cu `cp`, niciodată `git checkout`; `__pycache__` curățat) + probă pe
   portofoliu vechi→nou (output brut) + cele trei unelte vizuale dacă s-a atins un ecran + verificatorul ÎNAINTE de commit + registrele
   (GARZI, DECIZII, TESTE, ISTORIC, PREDARE; FUNCTIONALITATI/TRASEE după caz) + commit pe nume (`git commit -F`) + four-way + ZIP + raportul
   cu cele 11 secțiuni (CLAUDE.md §2.2).
3b. **Înainte de poartă, testele fișierelor atinse includ și SCANERELE GLOBALE** (testele care citesc tot `core/` sau tot `static/js` —
   `test_versionare_assets`, `test_parametru_transmis`, `test_acoperire_vizuala` …), nu doar cele care numesc fișierul: pe 14.10 poarta
   pct.2 a fost respinsă de două dintre ele. **Ordinea la un JS atins:** `versioneaza_assets.py --scrie` ÎNTÂI, apoi uneltele vizuale și
   probele (re-ștampilarea schimbă amprenta UI și îmbătrânește scanurile).
4. **Când poarta respinge, prima ipoteză e că are dreptate.** Pe 03–04.10 a respins fiecare temă cel puțin o dată și de fiecare dată a prins ceva
   real (o coloană NULL nedeclarată, un registru nesincronizat, o tabelă neclasificată, un import nefolosit, un `bool(corp…)`).

## ATENȚIONĂRI — efecte recente care schimbă ce se întâmplă în probe și teste

- **(10.10.2026, R1) Constantele ancorate sunt intrări în `COTE`** (cheia „<modul>.<NUME>”): `ancoreaza` refuză un temei fără `data_in`.
  Orice cititor al registrului ÎNTREG cheamă `common.registru_complet()`, nu `COTE` direct — altfel vede doar ce s-a importat înaintea
  lui. Gărzile registrului întreg (etichete, vigoarea articolului, id de portal, forma sursei, reverificarea) se aplică și unei constante
  ancorate noi: una nouă cere eticheta, măsurarea articolului (`scripts/vigoare_articol.py`), id-ul actului în `PORTAL_IDS.json`.

- **(10.10.2026, „Răspunsul §6”) Poarta citește PRODUCȚIA**: treapta „cifrele de referință” confruntă F1–F5 de pe producție (read-only)
  cu `scripts/cifre_referinta_aprobate.json`. O notă nouă pusă de Costin pe F1–F5 la retest OPREȘTE publicarea — ieșirea e aprobarea
  lui, cu `scripts/cifre_referinta.py --productie --scrie-referinta` și amprenta noului fișier scrisă în DECIZII în același commit
  (`verifica-mesaj` o cere). Fără DSN de producție, treapta iese 2 și poarta e roșie (fail-closed).
- **(10.10.2026) Emiterea nu mai întreabă modelul AI**: `facturi_api.emite_factura` / `produse_api.creeaza` primesc răspunsurile
  (`raspunsuri_ai=` / `raspunsuri=`), cerute înainte de conexiune (`uc_comun._intreaba_modelul`, `facturi_api.intrebari_model` +
  `cote_tva.intreaba`). Un apelant nou care nu le dă primește, pe o linie fără cotă (produs nou) sau fără cont de venit decis din
  denumire, refuzul „nedeterminat” — nu o întrebare. Testele care emit cu AI-ul simulat construiesc răspunsurile cu `cote_tva.intreaba`.
- **(10.10.2026) Vocea**: orice text nou al aplicației la persoana întâi („nu pot”, „Nu am putut”, „am primit”, „aștept”) pică
  `test_text_afisat_limbaj::test_aplicatia_vorbeste_la_persoana_a_treia` — și în JS, inclusiv în șabloane imbricate.
- **(10.10.2026) Un buton se leagă cum apare**: o legare de clic după un `await` / `.then` pe un element deja randat pică
  `core/test_legari_await.py` (detectorul e Node + acorn din `/usr/share/nodejs`; fără el testul pică, nu sare).
- **(10.10.2026) Plasa rulează cu AI SIMULAT** (`ICONTA_AI_SIMULAT`, fără cheia reală): o probă care atinge modelul își pregătește
  răspunsul (`conftest.ai_pregateste`); fără el, întrebarea eșuează (de ex. contul de venit al unei linii fără cuvânt-cheie — de-aia
  produsul din bloc_a se numește „Servicii de consultanță contabilă E2E”).
- **(10.10.2026) Regulile R6–R10 sunt în șablon**: o probă nu mai poate șterge o factură emisă (în afara ciornei), o chitanță, o
  declarație depusă prin iConta (cu `iconta.regula_declaratii = 'activa'`), nici scoate din stoc mai mult decât e. Fixturile intră
  întâi marfa, iar „firma fără facturi” se face cu facturi `ciorna`.
- **(10.10.2026) Salariile și amortizarea se contează după ce luna s-a încheiat (216)**: probele de salarii lucrează pe ultima lună
  încheiată (ecranul se deschide pe luna curentă — o lună înapoi), iar o probă rulată peste miezul nopții de 1 a lunii își schimbă luna.

- **(08.10 seara) Recalcularea rezumatelor după scriere**: după orice cerere de modificare reușită pornește un fir de fundal
  (`firma_rezumat.recalculeaza_in_fundal`); în suită e oprit (`ICONTA_RECALCUL_FUNDAL=0`, conftest). O probă manuală pe 8011 îl are
  pornit — rândurile `firma_rezumat` se reîmprospătează singure. Migrarea `core/migrare_decizii_0810.py` adaugă și
  `declaratii_depuse.recipisa` (rulată pe TEST; pe producție la publicare).

- **(08.10, „Deciziile 08.10”) Poarta: `pre-commit` = ruff; `commit-msg` = `verifica-mesaj` (fostul `commit-msg`) apoi `poarta-suita`
  (pytest + verificatorul).** Un mesaj greșit e respins în secunde, ÎNAINTEA suitei. Un test care probează verificările mesajului cheamă
  `scripts/githooks/verifica-mesaj` — NU `commit-msg`, care ar porni toată suita.
- **(08.10) Contarea unei facturi primite pe 371 la global-valoric** de la un furnizor (CUI) cu NIR „fără factură” nelegat în același
  exercițiu întoarce 422 `cod: NIR_DE_LEGAT` (candidați, `propus`) și nu scrie nimic; se reia cu `?nir_id=` / `?alta_livrare=true`
  (SPV: `nir_id` / `alta_livrare` în corp). O fixtură care contează o factură de marfă după un NIR al aceluiași furnizor alege.
- **(08.10) `public.notificari` refuză o notificare `de_validat` / `respinsa` nerezolvată fără element** (`notificari_element_ck`):
  `link` = `validat:<id>` sau `jurnal:…`. `uc_comun._link_element(None)` ridică `ValueError`.
- **(08.10) Butonul cu elemente nu mai primește „Se lucrează...”** în timpul scrierii (doar `disabled` + `aria-busy`); o probă care
  aștepta textul pe un rând-buton / card se schimbă.
- **(08.10) Scanul vizual „după” cu lucru NECOMIS**: worktree la HEAD + fișierele schimbate / noi copiate peste (scriptul
  `scan_0810.sh` din ZIP-ul lotului); artefactele cu `ui_hash` se copiază înapoi din worktree.

- **(08.10, „Deciziile 07.10”) Seria chitanței nu mai are implicit**: pe producție toate cele 5 firme au `serie_chitanta` NULL (F1 avea
  „CH” fără nicio chitanță). Prima chitanță e refuzată (`SERIE_CHITANTA_LIPSA`, buton spre Date firmă). Fixturile pun `serie_chitanta='ZC'`.
- **(08.10) Salariatul pe API / import cere `tip_norma`, `functie_baza`, `scutit_contrib_minim`** (fără implicit); importul cere și orele
  la normă parțială. O fixtură care creează salariați le dă explicit.
- **(08.10) NIR la global-valoric: formularul cere alegerea `#sn-factura`** („fără factură” / factura); pe API lipsa `factura_id` = NIR
  complet. NIR-ul legat: numai 371=378 și 371=4428, costul = netul facturii (refuzuri cu `cod`).
- **(08.10) Raportul Z scris de mână la cantitativ-valoric intră CIORNĂ** și nu se validează fără ieșiri legate (`z_id` pe ieșire / rețetă)
  sau `fara_marfa` (refuz `Z_NEDESCARCAT`). La global-valoric — neschimbat.
- **(08.10) Respingerea unei note cu stoc STORNEAZĂ mișcarea** (rând cu cantitate negativă și `anuleaza_id`); refuz `STOC_IESIT` dacă
  marfa a ieșit; nota stornată nu se mai validează din jurnal (`DOCUMENT_STORNAT`). O probă care respinge un NIR la cost vede stocul scăzut.
- **(08.10) Retrimiterea / recontabilizarea identică cu nota respinsă întoarce `cod: NESCHIMBATA`** (200, nimic scris); se reia cu
  `?confirma=true` (NIR: `confirma_neschimbata`).
- **(08.10) Notificările au `rezolvata`** (validat / respins / inlocuit): triggerul de pe `public.declaratii_coada` le rezolvă; contorul și
  sumarul nu le numără.
- **(08.10) Salariul lunii primește `elemente_variabile` și `venit_cm`** în cei trei apelanți ai lunii (gard AST
  `test_calcul_salariu_apelanti`); facilitatea cere venitul REALIZAT ≤ plafon pe ambele ramuri — o mărire în lună peste plafon dă 0.
- **(08.10) `--gri-clar` nu e culoare de text** (DS v2.80, `CULOARE_SEMAFOR_TEXT`); textul secundar = `--gri`.
- **(08.10) Refuzurile noi poartă `cod`** — testele asertează pe cod / câmp, nu pe text (`test_garzi_pe_text` e clichet).

- **(07.10, ecranele scrise de mână) Un fapt fiscal ales dintr-o listă pornește cu „— alege —”** (`ALEGE`, marcată `data-alege`) și
  handlerul îl cere (`cereAlegerile`): o probă care emite o factură alege moneda, țara, tipul operației și documentul; o probă care
  completează o declarație manuală alege fiecare listă (starea inițială a Declarațiilor e nulă). Clasificarea fiecărui select:
  `scripts/scan_selecturi_ecrane.py::CLASIFICARE` — un select nou fără „— alege —” și neclasificat oprește poarta.
- **(07.10, cele 33) NICIUN select din Operațiuni nu mai vine preselectat** (motorul pune „— alege —”), iar câmpurile al căror gol era
  un implicit al serverului sunt obligatorii (sume: scrie 0; conturi: scrie contul; data faptului generator la AIC, data PIF). O
  probă care trimite un formular de operațiune alege felul operației și completează tot ce e vizibil (`OPTIONALE_PERMISE` = cele 5
  rămase opționale).
- **(07.10, cele 33) Șapte DA/NU noi se citesc pe server prin `bifa`** (`dobanda_angajata`, `cu_plata`, `intermediar`,
  `optiune_normal`, `tva_inclus`, `optiune_taxare`, `beneficiar_in_registru`): un integrator care trimitea „false” ca text primea
  „adevărat” — acum primește „nu”.
- **(07.10, C6) Fiecare DA/NU din Operațiuni e obligatoriu și NEpreselectat** (`DN(...)`, „— alege —”): o probă care trimite un formular
  de operațiune alege explicit Da/Nu (provizion › creanță cere și `zile_depasire`; export, import, perisabilități, decontare, LIC ›
  bunuri, inventariere › minus, obiect de inventar › achiziție au bife noi).
- **(07.10, C5) `POST reges-poll` întoarce `primit`, `message_id`, `salvat`, referințele** (pe lângă `http_status`, `raspuns`).
- **(07.10, C5) O scriere al cărei răspuns e citit în ecran trece prin `core/test_raspuns_citit.py`**: o cheie citită pe care ruta n-o
  produce pică; o cale dinamică nouă (`${…}` care nu e parametru) se declară în `DINAMICE`.
- **(07.10) O eroare DUK nu intră în coadă, nici cu `motiv_trecere`** (422 `ERORI_DUK`); o atenționare cere `motiv_trecere` =
  confirmarea scrisă (422 `ATENTIONARI_NECONFIRMATE` fără ea), păstrată în `payload.confirmare_atentionari` {text, de_id, la,
  amprenta}; aprobarea/depunerea o recunosc cât timp XML-ul e același. `duk.severitate` decide (A: = atenționare; altfel eroare).
- **(07.10) Validatoarele DUK noi**: D112 J27.0.6, D100, D101, D710, B230 (copiile vechi: `~/duk/dist/lib/*.bak_pre_20261007`).
  **D101 pe 2026 are termenul 25 iunie** (OUG 8/2026 art.6 pct.12; validatorul publicat respinge martie cu R17).
- **(07.10) S1005/S1003 sunt în `declaratii_api.SITUATII_FINANCIARE`**, nu în `DECLARATII`: trec prin dispecer și coadă (`_inregistrare`),
  dar nu intră în cele 50 de declarații. Termenul: Legea 82/1991 art.36 alin.(1) lit.a) + alin.(1^1).
- **(07.10) Un singur drum spre coadă în ecrane**: `ecrane/coada_trimite.js` (`trimiteInCoada`); verificatorul `COADA_UN_SINGUR_DRUM`
  respinge un `api.post("/coada")` scris de mână. Corpul cozii = `corpGenerare()` (`CoadaIn` primește și `obligatii`).
- **(07.10) Un câmp de ID intern tastabil e respins** (verificator `ID_INTERN_TASTABIL`); mijlocul fix se alege din
  `GET /tenants/{id}/mijloace-fixe` (`op-mijloc_fix_id`, doar cele active).
- **(07.10) La autentificare, fila veche se reîncarcă singură dacă nu există formular început** (`versiune.js`, `verifica(true)`);
  o probă care vrea să vadă anunțul „Versiune nouă” la autentificare începe întâi un formular.
- **(07.10) `Unde` / `Temei` moștenesc `core/text_structurat.TextStructurat`** — o subclasă nouă de `str` cu constructor propriu
  o moștenește și pe ea (`core/test_text_structurat.py`).
- **(07.10) Un cod HTTP adăugat unui refuz existent se declară în `core/test_p7_uc.py::CODURI_ADAUGATE`.**

- **(06.10 seara) Linia de factură fără preț se REFUZĂ** (`linii_campuri_lipsa`: `em-l{i}-pret_unitar` / `fr-l{i}-pret_unitar`;
  `LinieEmitereIn.pret_unitar` fără 0 implicit) — o fixtură sau un integrator care trimite linii fără `pret_unitar` primește 422 cu
  câmpul. 0 scris rămâne permis. La fel intrarea în stoc fără preț (refuz ÎNAINTE de a crea articolul).
- **(06.10 seara) Ingredientul nou al rețetei, transferul și reclasificarea pornesc fără articol** (opțiunea goală); o probă care
  apasă „+ ingredient” și salvează fără să aleagă articolul primește refuzul `rt-l{i}-articol`.
- **(06.10 seara, plătit de DOUĂ ori în poartă) După `versioneaza_assets.py --scrie`, TOATE cele trei artefacte cu `ui_hash` se
  regenerează pe codul final**: `frontend_test/vizual/interactiune_scan.py` (`acoperire_vizuala.json`),
  `frontend_test/proba_pagina_principala.py`, `frontend_test/proba_decl50.py` — gărzile `test_acoperire_vizuala`,
  `test_pagina_principala`, `test_declaratii_50`. Scanarea rulată ÎNAINTEA versionării lasă amprenta veche și poarta respinge.
- **(06.10 seara) „Versiune nouă” compară cu amprenta de la ÎNCĂRCAREA paginii** (`versiune.js`, `laIncarcare`): o probă care
  schimbă `.publicat.json` după încărcare vede anunțul și înainte de autentificare.

- **(lotul 07.10) `d112.pull` / `genereaza` / `obligatii` primesc `Perioada(an=, luna=)`**; calculul e `calcul_d112(prof, salariati, an,
  luna)` (întoarce `CalculD112`), XML-ul `build_xml(calc)`; `_d112_genereaza` rămâne compunerea lor. Un apelant nou cu `(an, luna)`
  pozițional primește `TypeError`. **Alias-urile pe mai multe module** (`_g` în `control_incrucisat`) nu se rescriu orbește.
- **(lotul 07.10) D112 numără zilele CERTIFICATULUI** (`concedii_medicale.zile`), ca statul: o fixtură care inserează un certificat
  fără `zile` (0 zile, N plătite — date imposibile) nu mai dă concediu medical în D112.
- **(lotul 07.10) Nota la validare (`la_senior`) nu se editează, nu se șterge, nu se dezleagă și nu dispare cu operațiunea de casă**
  (`NOTA_LA_VALIDARE`, în funcțiile de domeniu). O probă care vrea să șteargă o notă pusă în coadă o respinge întâi (sau o șterge
  direct în SQL — triggerul curăță coada).
- **(lotul 07.10) Coada grupează notele aceleiași facturi** (`payload.grup = factura-<id>`): `lista_coada` dă UN element cu
  `membri_ids`, iar aprobarea / respingerea / retrimiterea lucrează pe document. Numărătorile de „pregătite” merg pe PREGĂTIRE
  (`coada_api.sql_cheie_pregatire`), nu pe rânduri.
- **(lotul 07.10) Factura începută stă în `localStorage`** (`iconta_ciorna_factura:<uid>:<firmă>`): o probă care deschide „Emite factură”
  pe același cont poate găsi o ciornă restaurată; „Renunță la factură” o șterge (cu confirmare).
- **(lotul 07.10) Refuzul care trimite în alt ecran e STRUCTURAT** (`detail = {cod, mesaj, ecran}`, prin `_uc_comun._mesaj_intrare`):
  un test care citea `detail` ca șir trebuie să citească `detail["mesaj"]`. `api.js` pune singur butonul spre ecran.
- **(lotul 07.10) `[hidden]` e invizibil global** (`stil.css`): un element `hidden` nu se mai vede din nicio clasă / `style`.
- **(lotul 07.10) Notele lunare (salarii, amortizare) poartă ULTIMA zi a lunii** (`_uc_comun.ultima_zi_a_lunii`), nu ziua 28.
- **(lotul 07.10) Proba `frontend_test/proba_lot0710.py`** completează profilul Panificatie (formă, capital, registru, bancă, IBAN) și
  face o copie a ÎNTREGULUI rând `firma_profil`, pusă la loc la final; luna 08/2026 e închisă pe firma de test (folosește 09/2026).
- **(lotul 07.10) `index_titluri_ghid.csv` e păzit față de `ghid/`** (`core/test_ghid_registru_sincron.py`): un ghid publicat cere rândul
  lui pe „publicat” (sau „asemanator”, dacă titlul e live ca alt ghid) în același commit.

- **(06.10, validarea notelor) Orice notă ciornă scrisă de un utilizator FĂRĂ „Poate valida” intră în coada de validare** după
  cererea care a scris-o (middleware `_autor_si_note_in_coada`). O probă care scrie note ca asistent lasă rânduri în
  `public.declaratii_coada` (fel='nota') și în `public.notificari`; le șterge. Autorul notei = `inregistrari.creat_de_id`,
  din `iconta.utilizator` (pus de `db.get_conn` din `core/autor_cerere.py`).
- **(06.10) Fluturașul / statul / SEPA citesc indemnizația CM prin `stat_plata_api.stat_final`** (reținerile declarate în D112);
  `stat_plata` rămâne neajustat fiindcă îl citește `d112.pull`.
- **(06.10) Use-case-ul unei rute noi poartă NUMELE funcției rutei** (`main.jurnal_retrimite` -> `uc_coada.jurnal_retrimite`): scanerul
  de atribuire (`scan_functionalitati.scrie_functia`) caută după nume; altfel cade pe modul și „scrie” 20 de tabele (plafon 14).
- **(06.10) Autorul pe conexiune se scrie cu `SET iconta.utilizator TO …`**, nu cu `SELECT set_config` — un `SELECT` în `core/db.py`
  îl face „modul cu SQL fără strat” (E2a) și urcă amestecul observat.

- **(06.10) Producția are `metoda_stoc` NULL pe toate cele 5 firme și seria facturii goală**: după deploy, prima factură de marfă
  sau prima ieșire de stoc e refuzată cu trimitere la Date firmă, iar prima emitere cere seria în mesaj. Fixturile de test pun
  `serie_factura='ZT'` și metoda explicit.
- **(06.10) Niciun `quantize` fără `rounding=`** (`core/test_rotunjire_explicita.py`); un test care fixa o sumă de salariu cu bani
  pe CAS/CASS/impozit/suprataxă se aduce la suma declarată (leu, aritmetic).
- **(06.10; D1 executat în lotul 07.10) `core/d112.py`** e acum pe contractul uniform (vezi atenționarea de sus). Regula de
  rotunjire e dublată intenționat în `numere.leu_aritmetic`, gardată prin echivalență în `core/test_lot0610_p3.py`.
- **(06.10) Probele de browser NU mai publică în `/home/costin/iconta_publicat`** (îl servește și producția): lanțul lotului rulează
  serverul 8011 dintr-un worktree separat (`/home/costin/proba_vn/iconta_nou` la validarea notelor; scos la final), care își publică
  static-ul lângă el.

- **Registrul jurnal cere confirmare la validarea unei ciorne fără document justificativ** — o probă care validează o notă manuală
  fără document apasă și „Validează fără document” (`#caseta-atentie-activa #ca-ok`), sau scrie documentul în notă.
- **Notele automate scriu `document_ref`** (stoc din factură, bancă, casă, NIR, bon, raport Z, stat de plată): un test care număra notele
  „fără document” pe aceste surse se schimbă.
- **În teste, emiterea nu întreabă ANAF** de statutul de TVA al beneficiarului: fixtura autouse `_fara_anaf_la_emitere` din
  `core/conftest.py` îl neutralizează (None); un modul care-l probează pune `ANAF_LA_EMITERE_REAL = True`.
- **Cota schimbată la emitere lasă un rând în `factura_cota_jurnal`** (tabel nou, clasificat în ISTORIC_TENANTI pe 001 „poate primi”, pe 006
  „gol”). O probă care emite cu altă cotă decât cea propusă și apoi șterge factura șterge întâi rândul de jurnal (FK).
- **Salariul contractual trăiește NUMAI în `salariu_istoric`** (coloana `salariati.salariu_brut` nu mai există — gard `core/test_2b_coloana.py`).
  Un test/seed care inserează un salariat pune salariul în istoric (`valabil_din` = data angajării).
- **Schimbarea salariului la o dată deja în istoric e REFUZATĂ** (`SALARIU_DATA_OCUPATA`); înlocuirea cere `inlocuieste: true`.
  O schimbare care atinge o lună închisă e refuzată, chiar datată înaintea ei.
- **O societate fără formă juridică / capital în Date firmă nu emite facturi** (lotul 19, decizia 12). Probele care emit pe F1–F5 își
  completează profilul ÎN TRANZACȚIA anulată; testele pe schemă efemeră pun `forma_juridica='SRL'`, `capital_subscris=200`.
- **La o firmă marcată exceptată de la AMEF, chitanța fără factură cere cota**; la una neexceptată, chitanța cu cotă e refuzată.
- **Orice câmp nou de formular are nume accesibil** (`for` pe etichetă sau `aria-label`) — gard `core/test_etichete_campuri.py`.
- **Baza de producție are 5 scheme = cei 5 tenanți** (tenant_049–053); reziduurile de test au fost șterse 04.10 (backup
  `~/backup_scheme_test_prod_20261004_0048.sql.gz`). Baza de test (`iconta_test`) are 35 de scheme cu salariați, inclusiv `ztest_*`.
- **Orice rută de SCRIERE pe o firmă (`{tenant_id}`) stă pe `cere_drept(_drepturi.NIVEL)`** — nu `cere_cabinet`/`cere_context`/`cere_rol`
  (gard `core/test_drepturi_rol.py`). Testele HTTP care cheamă rute de firmă ca `angajat` au nevoie de bifa potrivită și de firma în
  `user_tenants`; ca `client`, rutele de cabinet răspund 403.
- **Orice buton care cheamă o rută restrânsă poartă `data-actiune="METODĂ /cale"`** (șablonul din `main.py`), pe ELEMENTUL al cărui
  handler face apelul (gard `core/test_drepturi_ui.py`, instrument `scripts/scan_drepturi_ui.py`). Un câmp care arată și o valoare
  poartă `data-actiune-camp` (se dezactivează). Declarațiile „METODĂ /cale” NU se numără ca apelanți (R70/R80, `_static()`).
- **Un refuz din `catch` trece prin `arataMesaj(…, "eroare")` / `eroareCamp`**, nu prin `.textContent` / `.innerHTML` direct.
- **Orice scriere a `platitor_tva` / `tip_decont` / `inreg_art317` după crearea firmei cheamă `repo_firma_profil.jurnalizeaza_regim_tva`**
  cu utilizatorul (gard `core/test_jurnal_regim_tva.py`); `vector_fiscal_api.salveaza` fără `user_id` refuză scrierea. Un test care
  salvează vectorul pe o schemă efemeră dă `user_id=`.
- **Un mesaj de eroare de la server pus într-un șablon HTML trece prin `esc()`** (verificator `MESAJ_SERVER_NEESCAPAT`).
- **Poarta drepturilor pune singură motivul** (`.drept-motiv`) în fereastra unde ascunde acțiuni; un ecran care își scrie propriul mesaj
  îi dă clasa `drept-motiv`. `GET /eu/drepturi` întoarce și `motive` + `nume_niveluri`.
- **Un 401 cu sesiune NU mai iese din cont**: `api.js` cere parola peste ecran și reia cererea (`_cuSesiune`); o probă care vrea să vadă
  ecranul de logare la token expirat trebuie să apese „Ieși din cont”. Tokenul trecut de jumătatea duratei se reînnoiește singur.
- **Navigatorul păstrează ecranul tastat** (`.fereastra-corp` + `nav:revenire`): un ecran care trebuie să-și reîmprospăteze datele la
  revenire ascultă `nav:revenire`, nu se bazează pe redesenare.
- **Bifele administratorului nu se mai editează** (`ADMIN_TOATE_DREPTURILE`); toate trei sunt adevărate (B3).
- **Nicio parolă / cheie în fișiere urmărite** (gard `core/test_fara_secrete_in_git.py`, trei trepte). Contul de cabinet al uneltelor
  din `frontend_test` = `contabil.b@sesiuneab.test` pe PRODUCȚIE (8010), din `~/.iconta/fe_test.env`, citit prin
  `frontend_test/cont_test.py`. Seed-urile cer `SEED_CABINET_PAROLA` (`~/.iconta/test.env`). O configurație de bază care pleacă
  spre un fișier trece prin `db.config_fara_parola`.
- **Parola rolului `iconta_user` s-a rotit 05.10.2026** (stătea în istoria git). Tot ce o citește o ia din `~/.iconta/db.env`
  (serviciul + cele 11 joburi cron); backup-urile `db.env.bak*` țin parole MOARTE.
- **Pozele bonurilor stau în `~/iconta_date/bonuri/<schemă>/<bon>/img_<n>.*`, director COMUN cu producția** (separat doar pe numele
  schemei). O probă care pune o poză pe o schemă de test o scoate în `trap`.
- **„adresa are deja cont”** are o singură formulare: `uc_comun._refuza_email_ocupat` (alt rol / client activ / asistent existent).
- **Staging necomis, deliberat:** `import_fiscalos/` (urcat de Costin 21.09) — nu se comite, nu se șterge.

## STAREA LA PREDARE

**01.11.2026 — comanda 15.1, zona D: D1 711bbf2a, D2 04f125c8, D3 c331b035 publicate; D4 (cabinet + Panou Admin: ferestre de lucru pe tot ecranul, titluri fără majuscule) în lucru pe ramura lucru/lot15-1h. Rămân: ZIP-ul cu capturi, raportul A–G unic; nemigrat (cu motiv în DECIZII): listele de cabinet și Admin ca tabel DS, restanțele/constatările din Detaliu firmă (3e, 3h, 3i), emailuri, PDF-uri.**

**01.11.2026 — comanda 15.1, retestul zonei B (publicat după poartă): 673.2, 446.2, 634.2, 725.1, 726, F-A.1 — TRECE la verificator (726 și 446.2 în runda 2). Zona D (restul aplicației) și raportul A–G sunt următoarele; răspunsurile verificatorilor sunt în `~/lot15_1_verificator/zona_B_retest/`.**

**Ultima poartă completă a unui lot: `22c71846` (21.10.2026, lotul 10, rularea 2)** — `9567 passed, 10 skipped, 15 xfailed in
4368.19s`, verificator TOTAL 0, cifrele identice (5 firme), e2e 553 passed; poarta întreagă 7166 s (pytest 4369 s, plasa 2797 s).
Înainte: **`12998290` (14.10.2026, pct.2: 243–245)** — `8129 passed, 10 skipped, 15 xfailed in 3044.81s`, COLLECTED 8154,
verificator TOTAL 0, cifrele identice (5 firme), e2e 254 passed; poarta întreagă 4131 s (pytest 3045 s, plasa 1086 s). Prima trecere
(12:44–13:35) respinsă: 2 failed (versionarea `firme.js`, un parametru netransmis) — WIP `wip/2026-10-14-1335-pct2`.
Înainte: **`5e260e3c` (14.10.2026, §6 COMANDA_13_10 + pct.1)** — `8117 passed, 10 skipped, 15 xfailed in 3204.52s`,
COLLECTED 8142, verificator TOTAL 0, cifrele identice (5 firme), e2e 250 passed; poarta întreagă 4258 s (pytest 3206 s, plasa 1052 s).
Înainte: **`13856f1f` (13.10.2026, lotul 1: varianta (a) + 242)** — `8092 passed, 10 skipped, 15 xfailed`, COLLECTED 8117,
verificator TOTAL 0, e2e 247 passed; poarta întreagă 4070 s (pytest 3024 s, plasa 1046 s). Cifrele lotului 2 sunt în raportul lui.
Înainte: **`41aaf93d` (12.10.2026, lotul „Oprește R4”)** — `8003 passed, 10 skipped, 15 xfailed in 2847.62s (0:47:27)`,
COLLECTED 8028 (confirmat cu `--collect-only`), verificator TOTAL 0, cifrele identice cu referința (5 firme), e2e 225 passed; poarta
întreagă 3784 s = 63 de minute (01:40 -> 02:43), în paralel (pytest-xdist, 3 procese; verificatorul și cifrele simultan, plasa după
pytest) — linia `DURATE` din `.poarta_jurnal.log`. Înainte, serială: `e69198fb` (R3), COLLECTED 8021, ~82 de minute. 63 de minute e
ținta acceptată (decizia Costin 12.10.2026 pct.1).

**Cifrele de aici se copiază din IEȘIREA PORȚII**, nu din predarea de dinainte. Ultima poartă completă ÎNAINTEA acestei rescrieri, pe
`876e87a2` (08.10.2026):

```
7613 passed, 9 skipped, 15 xfailed in 3286.55s (0:54:46)      -> COLLECTED 7637 (confirmat cu --collect-only)
verificator: TOTAL: 0 candidate
```

Ultima poartă completă după ea, pe `0d89286f` (lotul „Deciziile 08.10”): `7695 passed, 9 skipped, 16 xfailed` — COLLECTED 7720;
verificator TOTAL 0. Poarta lotului „Deciziile 08.10 §6” rulează la commitul care CONȚINE această predare (pct.5) — cifrele ei sunt în
raportul turei, nu aici.

**Poarta durează ~55 de minute** (pytest complet ~7600 de teste; 08.10: 3286 s). **Din 08.10 mesajul se verifică ÎNAINTEA suitei**
(`commit-msg` -> `verifica-mesaj`, apoi `poarta-suita`; decizia Costin pct.3, gard `core/test_poarta_ordine.py`): `# diff-citit:`
(fișiere normative), `# multe-fisiere-ok:` (peste 8 fișiere noi), locul unui defect pomenit ca nereparat și octeții de control resping
commitul în secunde. Regula veche „trece mesajul întâi manual” nu mai e necesară — a fost ignorată de două ori (06.10, 08.10) și de-aia
a devenit ordine în hook. **Regula practică rămâne:** după ORICE schimbare de cod de după ultima rulare țintită, se rulează din nou
setul de vecinătate (lista de la „CE CERE POARTA”, plus `test_trasee`, `test_p7_v2_scrieri`, `test_tranzactii_clasificate`,
`test_atribuire_scrieri`, `test_e2a_univers`, `test_refuz_tacut`, `test_clichete_generate`, `test_raspuns_citit`, `test_p7_uc`) — la
08.10, 913 teste în 17 minute, care au prins 7 roșii înaintea porții.

**Four-way-ul se închide la `post-commit`**: publică pe `origin/main`, `public/main`, `backup/lant-<zi>`, publică statica din HEAD,
restartează necondiționat și verifică brațele. Confirmarea independentă: `scripts/toate_poarta_head.py <SHA COMPLET>` (cu SHA scurt
raportează fals), `systemctl show iconta-nou -p ExecMainStartTimestamp` după data commitului, sentinelele `.git/PUSH_*_ESUAT` absente.

**CLICHETELE VII — blocul de mai jos e GENERAT** (`scripts/scan_ramas.py --clichete-md`; nu se editează cu mâna).

<!-- CLICHETE-VII:START (generat de scripts/scan_ramas.py --clichete-md) -->

*Generat din COD. **Nu se scrie cu mâna** — `core/test_clichete_generate.py` recalculează și compară caracter cu caracter. Regenerare: `./venv/bin/python scripts/scan_ramas.py --clichete-md`.*

| cod | acum | ce se numără | instrument |
|---|---|---|---|
| **77** | **224** | refuzuri fără temei în module care citează legea | `scripts/scan_refuzuri.datorie()` |
| **77u** | **1597** | UMBRA: refuzuri în module care nu citează legea (nedeplafonat) | `scripts/scan_refuzuri.umbra()` |
| **50** | **1845** | aserțiuni ancorate pe text, nu pe structură | `core/scan_garzi_pe_text.pe_fel()` |
| **R80** | **11** | rute despre care detectorul de apelanți nu poate afirma nimic | `scripts/scan_ancore_rute.verdicte()` |

<!-- CLICHETE-VII:STOP -->

## CIFRELE DESPRE DATE SUNT INTEROGATE, NU SCRISE

Blocul următor e **generat** de `scripts/scan_predare_cifre.py`, iar `core/test_predare_cifre.py` îl compară cu interogarea de la
rulare. **Descrie baza în care rulează poarta — `iconta_test` (din R68), nu producția.**

<!-- CIFRE-DATE:START (generat de scripts/scan_predare_cifre.py --md) -->

*Generat din bază. **Nu se scrie cu mâna** — `core/test_predare_cifre.py` compară blocul cu interogarea curentă și pică dacă diferă. Regenerare: `./venv/bin/python scripts/scan_predare_cifre.py --md`.*

**Portofoliu**

| cifra | ce e |
|---|---|
| **20** | firme în portofoliu |
| **20** | din care active |
| **15** | la cabinete reale |
| **5** | la cabinete de test |
| **0** | perechi de firme cu același nume în același cabinet |

**Cabinete**

| cifra | ce e |
|---|---|
| **7** | cabinete |
| **4** | din care declarate de test (tipar pe nume: TEST / PROBA) |

**Denumirea firmei (R81)**

| cifra | ce e |
|---|---|
| **0** | divergențe portofoliu ↔ fiscal, pe populația declarată |
| **0** | divergențe pe TOATĂ populația, fără nicio excludere |
| **2** | firme cu instantaneu ANAF (`nume_anaf`) |
| **2** | din care cu denumirea DIFERITĂ de cea de la ANAF |
| **1** | din care cu alegerea deja consemnată (deci caseta nu apare) |

**Scoatere și scheme (R79)**

| cifra | ce e |
|---|---|
| **4** | rânduri în `public.firme_scoase` |
| **3** | nume de schemă distincte în ele |
| **20** | scheme `tenant_NNN` în bază |
| **9442** | contorul `tenant_schema_seq` |
| **48** | maximul istoric de nume de schemă |

**Clasificatorul de alerte**

| cifra | ce e |
|---|---|
| **2** | predicții de alertă confruntate cu faptul |
| **2** | din care greșite |

**Referințe moarte**

| cifra | ce e |
|---|---|
| **0** | rânduri care trimit la o firmă inexistentă |
| **22** | tabele din `public` cu `tenant_id`, numărate |

<!-- CIFRE-DATE:STOP -->

## BUCLA DE LUCRU — citește înainte de prima probă

- **Se lucrează pe server**, `~/iconta_nou`, branch `main` (ritualul de început din CLAUDE.md §5). Python: `./venv/bin/python`.
- **Mediul**: baza de producție `set -a; . ~/.iconta/db.env; set +a`; baza de test `~/.iconta/test.env`; pentru probe cu browser și
  `api_keys.env` (fără `BREVO_API_KEY`). Pytest sursează singur `test.env` (`conftest.py`, R68) — suita nu poate atinge producția.
- **Probele pe producție**: numai în tranzacție anulată (proxy cu `commit` neutralizat peste `db.get_conn`, `ROLLBACK` în `finally`),
  `observare.alerteaza` neutralizat. Codul vechi se probează dintr-un `git worktree` temporar la HEAD, scos după.
- **R118 — ce se servește NU e ce e în lucru.** `/static` vine din `../iconta_publicat/static`, scris din HEAD la `post-commit`. O
  editare de JS nu e live: înainte de orice probă pe ecran, `scripts/publica_static.py --din-arbore`, iar la final republicarea HEAD.
- **O schimbare de JS cere, în ordine**: `versioneaza_assets.py --scrie` (în rădăcina repo-ului) după ULTIMA editare · rescanarea vizuală
  (artefactele `proba_pagina_principala.json`, `proba_decl50.json`, `acoperire_vizuala.json` se comit cu lucrul).
- **Scanul vizual — rețeta, ca script cu `trap`** (exemplu: `scan_sal.sh` din scratchpad-ul turei, în ZIP-ul `iconta_salariu_in_timp.zip`):
  `publica_static.py --din-arbore` → `uvicorn main:app --port 8011` pe `iconta_test` (așteaptă 200) → `proba_pagina_principala.py`,
  proba UI a temei, `vizual/interactiune_scan.py`, `proba_decl50.py`, `vizual/axe_scan.py`, `vizual/mobil_scan.py` →
  `vizual/curata_proba_ecrane.py` → oprește 8011 **pe PID** → `publica_static.py` (republică HEAD). Durată ~9 minute. **Nu se editează
  arborele cât rulează** poarta sau scanarea.
- **`pkill -f "<tipar>"` își omoară propriul shell** dacă tiparul apare în comandă — se oprește după PID.
- **Pachetul de livrare** (cerut la capătul fiecărei teme): ZIP în `/home/costin/ghid_incoming/<nume cerut>.zip`, cu fișierele atinse la
  căile lor (`git archive <commit> <fișiere>`), registrele, output-ul brut al probelor (vechi/nou), mutațiile, logurile porții și ale
  scanului — făcut DUPĂ ce poarta a trecut și four-way-ul e închis.

## RESTANȚELE — unde se citesc

**Numărul se derivă** (`scripts/raport_b.py`, `scripts/scan_ramas.py`), nu se scrie aici. Registre: `CONFORMITATE.md` (restanțele cu
stare), `core/test_datorie.py` (datoria verificabilă, `xfail(strict=True)` — 13 după lotul 07.10: D112 ziua de diminuare închisă), `GARZI.md` (limitele declarate ale gărzilor).
O restanță se închide **doar când o atinge altă lucrare**.

## CIFRE INVALIDATE — se păstrează, nu se șterg

*O cifră ai cărei termeni nu se mai pot reconstitui se **INVALIDEAZĂ**, nu se corectează. Tabelul se
POARTĂ, nu se deleagă în istoric.*

**Clasa asta are un mecanism, nu doar un tabel:** cifrele despre **date** nu mai pot îmbătrâni,
fiindcă sunt generate. Tabelul rămâne pentru cele despre **cod** și **proces** — și ca istorie.

| cifra | unde apărea | de ce e INVALIDATĂ |
|---|---|---|
| **131** (valori fiscale în afara registrului) | predarea din 22.08 | termeni recalculați pe domeniu lărgit de trei ori. Clichetul viu: `core/test_constante_nesursate.py` |
| **„25 de trasee"** | comenzile din 24 și 25.08 | nu exista instrument. Cifra care se poate reface e **36** |
| **„129 de rute schimbă date fără rol"** | predarea din 26.08 dimineață | raza nu se mai poate reconstitui |
| **17** (coloane citite și scrise de nimic) | instrument din 26.08 seara | INVALIDATĂ înainte de publicare |
| **13 / 6** (rute de citire fără apelant) | raportul din 26.08 seara | ancoră greșită; real, prin citire: **5** |
| **„4 din 5 rute nedeclarate"** | R70, 26.08 | **2**, nu 4 |
| **12** (tabele cu `tenant_id`) | R50, 25.08 | **13** din 26.08 |
| **25** (scrieri care refuză fără motiv) | prima măsurătoare, 27.08 | **16** după calibrare |
| **623** (404-uri primite de Googlebot) | raportul din 27.08 | **11**; restul sunt scanere — 70,3%, prin rDNS cu confirmare |
| **„2" (aritmetică pe nume neutre)** | clichet din 24.08 | cifra e tot 2, dar **termenii** erau greșiți |
| **8** (coloane `tenant_id NOT NULL`) | 27.08, R79, în mesajul commitului `0963d7f` | **10**. Numărată pe drum, fără instrument |
| **„1 din 411" (rute oarbe la detector)** | prima măsurătoare a orbirii, 27.08 | **51**. `_static()` întoarce un **șir** |
| **„toate cele 13 firme au evidență"** | prima sondă de scoatere, 27.08 | clasificator pe text, care citea ecranele rămase în DOM |
| **„0 din 17 firme au `nume_anaf`"** | predarea din 27.08 dimineața | **1 din 18** din 19:12 |
| **„4 din 17 divergențe de denumire"** | R81, 27.08 seara | **4 din 18**, și **0 din 14** firme reale — restul e cabinetul de test 4163 |
| **„patru locuri scriu `tenants.nume`"** | `555d606`, 27.08 | **trei**. Al patrulea scria în `firma_profil` |
| **„lista pe denumire fiscală ar cere o citire în fiecare schemă"** | `555d606`, 27.08 | bucla per-schemă **există deja** (`tip_firma_v1`) |
| **„4 din 6 acte de nivel firmă"** | R82, 27.08 | **4 din 7**, măsurat pe calea rutei, nu pe fișier. Cele patru tăcute sunt aceleași |
| **„4 divergențe de denumire"** (clichet pe date) | `test_nume_firma_unic.py`, 27.08 | **0** pe populația declarată. Vechea valoare era clichet pe **fixturi** — instrumentul citea toate firmele, fără filtru de cabinet |
| **„0 din 18 firme au `nume_anaf`"** | prima formă a predării din 28.08, 04:2x | **1 din 18** — `Antibiotice Iasi`. Cifra fusese invalidată o dată pe 27.08 și a reapărut din memorie |
| **„divergența nu se poate naște la creare"** | R81, 28.08 dimineața | adevărat despre `POST /tenants`, **fals** despre `POST /auth/register`, unde `precompleteaza_din_anaf(seteaza_nume=True)` scria un singur loc. Găsit de garda de simetrie, la prima rulare |
| **„51 de rute oarbe" citit ca „51 GRI"** | R80, 27.08 | **45**. Din cele 51, șase erau deja `EXCLUS`. Orbirea instrumentului (51) și clasa GRI (45) sunt două întrebări, nu două măsurători ale aceleiași |
| **„caseta de divergență din LISTA de firme"** | R81, 27–28.08 | caseta e pe ecranul **firmei** (`meniuFirma`), nu în listă. Scris din memoria structurii; a produs o măsurătoare falsă în proba W înainte de a fi prinsă |
| **43** (facturi declarabile — numitorul lui „28 din 43, 65%") | R35, 24.08; purtată de-atunci în R87, R88 și în predare | **41**, cu instrument (`scripts/sonda_facturi_necontate.py`). Termenii lui „43" nu se reconstituie: în bază sunt 41 de facturi **în total**, iar în **aceeași zi** cealaltă măsurătoare — R36 — scria „41 de facturi, 34 de note". Două cifre despre același obiect, în aceeași zi. *Numărătorul (28) și TVA-ul (102.260,00) se refac exact.* |
| **44 de restanțe deschise · prag 2 = 15** | predarea din 29.08 dimineață | **45** și **17** atunci, numărate mecanic pe câmpul `unde intră`. Vechea defalcare (15+12+16=43) nu se închidea cu totalul ei |
| **13** (regimuri fiscale reale) | prima formă a lui `scan_regimuri.py`, 29.08 | **12**. Scanul număra `tip_decont` **brut**, iar în date există patru scrieri pentru două lucruri — `L`, `lunar`, `T`, `trimestrial`. **Verificat la sursă: nu e un defect** — `core.common.perioada_tva_tip` le parsează pe toate fără default tăcut. Era naivitatea instrumentului: două firme cu aceeași periodicitate apăreau ca două regimuri |
| **„PREDARE_LANT.md e cu 12 commituri în urmă"** | comenzile din 27.08 seara, 27.08 târziu, **și 29.08** | **2**, apoi **0**, măsurat cu formula din `pre-commit`. Pragul e 10; avertismentul n-a apărut niciodată. **A patra apariție a aceleiași cifre**, de fiecare dată fără măsurătoare în spate |
| **66 de câmpuri tăcute, pe 17 rute** (clasa R97) | raportul și registrele din 30.08 dimineața | **54 pe 16**. Instrumentul căuta „randat" pe NUME și nu vedea parcurgerea **generică** (`Object.keys`, `Object.entries`), care afișează cheile fără să le numească — deci dădea drept tăcute câmpuri care **se afișează** (`randuri_de_sters.*`, cele 9 `marcaje.*`). **Greșeala era în direcția OPUSĂ celei declarate de instrument** („randat e supra-numărat, deci clasa e plafon inferior"), ceea ce o face mai rea decât o imprecizie: cine o citea o corecta mental în partea greșită. Reparat în aceeași zi, `randat_generic()` |
| **„nu arată ce anume s-ar șterge"** (previzualizarea scoaterii) | raportul din 30.08 dimineața | **fals** — `randuri_de_sters` **se afișează**, „N × tabel", generic; la fel motivele, inclusiv *„nu pot decide"*. Afirmația era făcută pe ieșirea instrumentului, **fără citirea codului**. Ce tace, cu adevărat, e altceva și mai mic: **ce s-a verificat și a ieșit gol** (R99) |
| **„rute 411 = … + EXCLUS 32"** | predările din 28 și 29.08, inclusiv **prima formă a rescrierii complete de azi** | **413** și **34**, citit din ieșirea porții care a produs `471368c`. *Cifra a fost **copiată din documentul de dinainte** în timpul unei rescrieri al cărei scop era să scoată exact afirmațiile purtate din memorie. A treia clasă de cifră care se strecoară prin copiere, după `nume_anaf` și `43`. De-asta rândul „starea la predare" spune acum, în text, de unde se ia.* |
| **„Bilanț (S1005) · CPP — zero rute"** | lista 3 din verdictul 1d, scrisă 22.08 și purtată prin două revizuiri, inclusiv cea din 30.08 dimineața | **FALSĂ DE LA NAȘTERE.** Măsurat: **patru rute** (`s1005-xml`, `s1005-valideaza`, plus perechea `s1003`) **și un ecran** (`ecranBilant`). Datat cu `git log -S`: rutele au intrat pe **04.07.2026** (`671a09f`), ecranul în aceeași zi (`8e450fa`) — **cu aproape două luni înainte** ca rândul să fie scris. *Contradicția era vizibilă în chiar același document: o secțiune din 26.08 discută pe larg cele două rute pe care tabelul le declara inexistente.* Rândul s-a **scos**: ce rămâne nerezolvat la bilanț e categoria de mărime, care e deja alt rând al aceleiași liste (`R3`) |
| **„cele 9 declarații sunt scumpe, fiindcă nici ruta nu trimite"** | verdictul 1c (29.08), purtat în verdictul 1d, în decizia de ordine din 30.08 și în predare | **falsă ca estimare de cost, adevărată ca observație.** Ruta chiar nu trimitea — dar componentele **existau deja** pe obiectele de rezultat ale motoarelor (`d100.obligatii`, `d300.R`, `d390.ops`, `d394.op1`, …). Reparația a cerut **o hartă de transport**, nu nouă generatoare. *Termenii nu se pot reconstitui fiindcă nimeni nu i-a măsurat: „scump" a fost dedus din „ruta nu trimite" fără să se fi întrebat dacă motorul are ce trimite. Cele două nu sunt același lucru, și nu fuseseră deosebite.* Ce rămâne adevărat: **0 din 92** de ieșiri își arătau componentele |
| **„lista 3 — 5 artefacte deschise din 8"** | titlul listei 3, scris 30.08 dimineața, purtat prin patru reparații | **1 deschis din 7**, derivat cu `scan_lista3.py`. Titlul e acum **generat**; `core/test_lista3.py` îl compară caracter cu caracter |
| **„19 din 19 firme dau `nedeterminata`, fiindcă niciuna n-are două exerciții consecutive"** | raportul din 30.08 și predarea de atunci | **calificativul „cu rulaje" lipsea.** Trei firme AU două exerciții consecutive cu note; ce n-aveau erau **rulajele de clasă 6/7**. Numărul era corect; ce anume număra, nu |
| **„64 → 62" la prima coborâre a clichetului** | comanda din 31.08, luată din **proza mea** din raportul precedent | **64 → 61.** Proza numea două MODULE; instrumentul numără REFUZURI: 2 + 1 |
| **„patru găuri în calea jurnalului"** | raportul din 31.08 | **trei.** A patra — „notă dezechilibrată" — era o etichetă greșită a sondei mele: schema ține debit, credit și sumă pe aceeași linie, deci nota nu poate fi dezechilibrată |
| **„16 din 16 refuzuri fără temei"** (prima rulare a exercițiului) | măsurătoarea proprie, 31.08 | **sonda era oarbă**: token de alt cabinet, toate 16 erau `404 fără acces`. Cererile n-au ajuns la gărzile testate |
| **„INSTRUMENT: 0" în lista a ce a rămas** | prima rulare a `scan_ramas.py`, 31.08 | **6.** Roadmapul le ține ca listă, parserul căuta un tabel. *Un zero greșit e mai rău decât o lipsă: se citește ca terminat* |
| **„778 din umbră"** (și **779**, și **781**) | comanda din 31.08 · predarea și `GARZI.md` · codul | **niciuna nu era o greșeală de transcriere: toate trei fuseseră adevărate.** Reconstituit mecanic, pe worktree-uri detașate: `2200432` → 778 (commitul care a născut instrumentul, cifra din mesajul lui) · `edaada7^` → 779 · `edaada7` → 781 (reparația căii jurnalului a adăugat două refuzuri într-un modul care nu citează legea). *Ce lipsea nu era grija, era clichetul: din cele patru clichete ale tabelului, cele **trei plafonate** erau corecte, iar singura greșită era singura **nedeplafonată**.* Cifra nu se mai scrie nicăieri: `core/test_clichete_generate.py` |
| **„119 din 1341 (8,9%)"** | `METODA_VERIFICARE.md` §23 și `CONFORMITATE.md` 18 | **1342 și 120.** Aceeași clasă, găsită prin generalizare în aceeași tură: din cele trei cifre ale propoziției, **1222** — singura plafonată — era corectă, celelalte două crescuseră tăcut. **Șterse, nu corectate** — corectate, ar fi îmbătrânit iar; argumentul („semnul de rău e plafon superior") nu depindea de ele |
| **„PREDARE_LANT.md e cu 12 commituri în urmă”** | comenzile din 27.08 (de două ori), 29.08, și **30.08** | **0**, măsurat cu formula din `pre-commit`: fișierul e atins de HEAD însuși (`05f8790`). Pragul e **10**, iar avertismentul `[pre-commit] ATENTIE` are **0 apariții** în `.poarta_jurnal.log`. **A cincea apariție a aceleiași cifre**, de fiecare dată fără măsurătoare în spate. *Rescrierea de azi s-a făcut oricum — dar pe motivul REAL, care e stratificarea: documentul spunea în trei locuri că R101 e „parcată”, după ce fusese rezolvată.* |
| **„374 / 209 obiecte · A∩E 5% · 95% din backlog"** | măsurătoarea de suprapunere, 01.09, prima formă | **224 / 252 · 11% · 89%.** Două cauze, amândouă tăcute: cheile dicționarului se ciocneau la trunchiere și **pierdeau 54 din 500 de secțiuni**, iar cele două sonde pe care le rulasem defineau `A` **diferit**. Concluzia — listele nu se suprapun, se ratează — **n-a mișcat**; cifrele, da |
| **„68 de apeluri de producție omit data"** | alegerea pasului, 01.09 | **4**, din care 2 fiscale. Sonda socotea „omis" orice apel fără **cuvânt-cheie**, deci cele **310** care dau data **pozițional** intrau în clasă. *A doua formă a aceleiași greșeli în aceeași alegere: prima căuta numai apeluri pe NUME, nu pe atribut, și dăduse „1"* |
| **„11 funcții din supervizor fără apelant de producție"** | măsurarea supervizorului, 01.09 | **0.** Sonda cerea o paranteză după nume; `main.py` le pasează ca **referință** (`_incrucisat(_ci.verifica_d390, …)`). Refăcută cu AST: 13 referite din afară, 9 interne, niciuna moartă |
| **„perechea orizontală e moartă: 1 din 55 de depuneri are rânduri"** | construcția supervizorului, 01.09 | **cifra e reală, concluzia era falsă.** Calea CURENTĂ persistă rândurile (F163v2, `coada_api`); cele 54 sunt istorie dinainte. *Diferența dintre „stricat" și „gol" se vede citind calea de scriere, nu numărând rândurile* |
| **„1 din 55 de depuneri are rânduri"** ca NUMITOR al perechii orizontale | antetul lui `core/supervizor.py`, 01.09, tura întâi | **numitorul e greșit, și-l alesesem eu.** Perechea citește **numai d300**; cele 55 sunt toate tipurile. Măsurat pe tip: d300 = **3 depuneri, 0 cu rânduri**; singura depunere cu rânduri din bază e un **d301**. Deci populația utilizabilă a perechii e **0 din 3**, nu „1 din 55" — cifra suna ca și cum ar exista un caz viu, și nu există niciunul. *A patra instanță a aceleiași clase într-o zi: am numărat mulțimea largă în loc de cea pe care se uită efectiv codul* |
| **„modulul e complet și probat: 13 teste, mutație pe trei direcții"** | `test_module_nelegate.PIN` și predarea, 01.09, tura întâi | **„complet" era fals.** Gardul proba cele patru căi ale funcției PURE; comparația avea **cinci**, iar a cincea trăia un nivel mai sus și n-avea gard — **13 constatări pierdute tăcut pe portofoliu**. Numărul de teste era corect; ce acopereau, nu. *Un gard care se uită exact unde codul e corect raportează verde despre o lume pe care n-o vede — [[gard-care-nu-se-verifica-pe-sine]], a doua instanță* |

---
| **„coada are 3 elemente, toate în `la_senior`" · „calea n-a fost folosită niciodată"** | R40, purtată în registru și **citată de mine în raportul din 01.09 fără remăsurare** | **2 elemente, dintre care unul** în `la_senior`. Iar calea **fusese folosită din 24.08.2026**, când Costin depusese un d301 (`coada 2411`, `tenant_006`) — chiar singurul rând cu `randuri` din bază. *Am citat o restanță din registru ca pe un fapt curent. Registrul e sursa a ce s-a măsurat ATUNCI, nu a ce e adevărat ACUM* |
| **„toate patru perechile sunt corecte și calibrate"** | rescrierea completă a predării, 02.09 dimineața, și antetul lui `core/supervizor.py` | **falsă pentru una din cinci.** `D101 rd.50 ↔ Σ D100` era calibrată în amândouă direcțiile și **oarbă**: testele își fabricau `randuri` cu cheia `suma_plata`, pe care generatorul **nu o scria** (trăia doar în formatarea XML-ului). Pe orice depunere făcută prin aplicație perechea aduna **0**. **R125.** *„Calibrat" descria relația dintre test și funcție, nu dintre funcție și aplicație — iar propoziția nu spunea care.* |
| **„R1_1 / R5_1 sunt MANUAL-ONLY (le introduce contabilul la generare)"** | antetul secțiunii F163 din `core/control_incrucisat.py`, din naștere | **fals, și contrazis de funcția de dedesubt**, al cărei mesaj scrie că rândul „se derivă AUTOMAT din facturile cu partener din UE". Măsurat pe `tenant_004`: o achiziție IC de 12.000 lei a produs `R5_1 = 12000` în rectificativă, fără nicio intrare manuală. *A doua instanță în două zile a aceleiași clase — un text fals despre rândurile IC.* |
| **„D394 nu-și expune facturile, deci perechea cere o schimbare mare de generator"** | R119, la deschidere, 02.09 | **schimbarea e mică**, și am aflat-o abia măsurând: toate cele **cinci** căi de acumulare trec printr-un singur `_adauga`, care ținea deja un dicționar paralel curățat la aceleași ștergeri. *„Cere schimbare de generator" era adevărat; „e mare" era o presupunere pe care n-o măsurasem* |

---
| **„elementul 8052 e blocat definitiv, nu se mai poate depune din aplicație"** | diagnosticul de la prima apăsare reală, 02.09 | **blocat pe ECRAN, nu în date.** Măsurat: `poate_tranzitiona('aprobata','depune')` e `True`, iar lista mono randează și elementele `aprobata`. Blocajul era al FILEI — `c.stare` rămăsese `la_senior` în memoria listei, deci a doua apăsare re-chema `aproba`. *Din scaunul omului, fundătură; în date, nu — iar deosebirea schimbă reparația* |
| **„perimetrul de documente rulează în ~1,5 minute"** | regula 5, prima ei formă scrisă, 03.09 | **976 s — 16 minute.** Scrisesem o **estimare** acolo unde regula cerea o măsurătoare, iar cronometrarea a dat un ordin de mărime diferit. Cauza: numărasem ca „document" orice fișier neexecutabil urmărit de git, deci și actele din `anaf_surse/` pe care le citează orice test fiscal într-un temei — **137 de fișiere, 1.314 teste**. Cu registrele propriu-zise (`.md` din rădăcină): **25 de fișiere, 253 de teste, 396–575 s** (două cronometrări). *A treia oară în trei zile când o cifră scrisă fără cronometru s-a dovedit falsă; de data asta am prins-o eu, măsurând înainte de a o raporta* |
| **„numerotarea firmei a fost pusă la loc"** | tipărit de hamul campaniei la prima trecere a lotului 2, 03.09 | **nu fusese.** `finally` citea alte chei decât cele întoarse de rută (`serie_factura` / `urmator_numar_factura`, numele coloanelor, în loc de `serie` / `urmator_numar`), trimitea două `None`, primea „nimic de setat" — **și tipărea că a reușit**. Firma a rămas fără serie și cu contorul la 101, iar starea asta a fost citită ca „proba n-a schimbat nimic". *Un `finally` care raportează că a ÎNCERCAT, nu că a REUȘIT, e cea mai bună ascunzătoare pentru o schimbare de stare: apare exact acolo unde te uiți ca să te liniștești.* Reparat: verifică acum starea, nu cererea |
| **„`moneda=XYZ` primește un mesaj despre alt câmp"** | prima trecere a lotului 2, 03.09 | **proba era oarbă.** Trimitea `tert_nume` fără `tert_cui`, deci emiterea se oprea — legitim — la codul de partener, iar răspunsul notat era la ALTĂ întrebare. Cu codul completat, proba a ajuns la monedă și a scos un defect pe care prima formă nu-l putea vedea: „nu e disponibil **momentan**" pentru o monedă care nu există. *A doua instanță a clasei „sonda era oarbă", după cea din 31.08 — și, ca atunci, ieșirea instrumentului părea un rezultat, nu o ratare* |
| **„R118 a stricat producția azi"** | comanda din 02.09 care a deschis tema | **nu s-a putut reconstitui.** Instanța documentată a clasei e cea din **01.09** (desktopul oprit, 15 ecrane). Pentru 02.09 logurile nu pot arăta o cădere de JS — o eroare de sintaxă nu ajunge niciodată la server. Ce **se poate** măsura e expunerea: `static/js` a fost rescris de zeci de ori în ziua aia, fiecare scriere live în aceeași secundă. *Clasa era reală și decizia a rămas bună; cifra „azi" nu se poate confrunta cu nimic* |
| **16** (scrieri care refuză fără motiv) și **2** (aritmetică pe nume neutre) | clichetele din `test_refuz_tacut` (27.08) și `test_aritmetica_in_prezentare` (24.08) | **18** și **1**, remăsurate pe ACELAȘI commit cu cititorul de JS reparat — **R133**. Amândouă stăteau pe un cititor care albea sute de rânduri la o linie cu trei ghilimele; unul ieșea prea MIC, celălalt prea MARE. *A doua instanță în care aceeași greșeală mișcă două cifre în direcții OPUSE — semnul că instrumentul n-are **niciun** plafon (METODA §22). Prima a fost cititorul defazat din 27.08, în chiar unul din cele două fișiere.* |
| **„312 probate · 52 rămase · 34 la nivel de fișier"** | predarea din 04.09, la capătul lotului 11 | **310 · 54 · 33**, numărate mecanic parcurgând coloana «stare probare» din `LISTA_FUNCTIONALITATI.md`. Toate trei erau scrise de mână, iar toate trei erau greșite **cu două**, respectiv **cu una** — în direcții care se anulau reciproc în total, deci suma `probate + rămase = 364` ieșea corectă și nimic nu părea stricat. *O cifră care se verifică doar prin totalul ei nu e verificată: două greșeli de sens contrar arată exact ca zero greșeli.* Rândul „cum se numără" din tabelul campaniei spune acum de unde se ia |
| **„proba de ecran n-a schimbat nimic"** | raportul sondei din lotul 10, și prima rulare a lotului 11 | **falsă ca metodă, adevărată din noroc.** Sonda declara starea schemei ca `count(*)` pe cele 52 de tabele — deci vedea inserările și era **oarbă la modificări**. La prima rulare pe ecranele de firmă a redenumit firma în două tabele și a raportat SCHIMBARI-DE-STARE-niciuna. Pentru lotul 10 propoziția rămâne adevărată (verificată acum cu amprentă), dar era adevărată fiindcă acele ecrane **inserau**. **R137**; starea e acum `count/amprentă`. |

| **„49 de cioturi din 50"** (generatoare neimplementate) | prima sondă a verificării celor 50, 07.09 | **0.** Sonda socotea „ciot" orice adaptor de cel mult două rânduri — dar adaptoarele din `DECLARATII` **sunt** învelișuri de un rând, prin arhitectură. Așa a ieșit că `d406`, cu 1639 de linii și 422 de teste, n-ar fi implementat. *O sondă care judecă după lungime măsoară lungimea, nu funcția* |
| **„37 de generatoare crapă"** | a doua sondă a aceleiași verificări, 07.09 | **0.** Refoloseam o singură conexiune și făceam `rollback()` după fiecare apel, ceea ce reseta `search_path`; de la a doua declarație încolo toate „crăpau" cu `firma_profil does not exist`. **Era harnașamentul, nu aplicația.** Cu conexiune proaspătă per declarație: 0 crăpături, 8 produc, 42 refuză cu motiv |
| **„22 din 50 validate de DUKIntegrator"** | a treia formă a aceleiași verificări, 07.09 | **50 din 50.** Expresia cerea tipul ca **literal în apelul** de validare; cele cinci fișiere-lot sunt **parametrizate** și îl iau dintr-o listă `CAZURI`. *Era să raportez „28 fără validare oficială" despre declarații validate zilnic de poartă* |
| **„175 de supraviețuitori din 175"** (mutation testing) | auditul de suită, 07.09 | **75 uciși din 175.** Rulasem pytest cu `-rN`, care suprimă exact liniile `FAILED` pe care le parsam, deci **tot** apărea trecut. *Un instrument care nu poate raporta un eșec raportează numai succese.* De atunci harnașamentul se calibrează întâi pe un test care trece **și** unul care cade |
| **„96 de gărzi care nu pot cădea"** | auditul de suită, 07.09, a doua trecere | **0 confirmate.** 77 din 96 asertează pe **structură** (chei, mulțimi, vocabulare), pe care operatorii mei — întoarcerea comparațiilor și `n+1` — nu le ating **prin construcție**; restul de 19, citite cu ochiul, sunt teste bune. `test_partime_minim_rotunjeste_aritmetic_nu_bancar` supraviețuiește la **226** de mutații în `core/d112.py` fiindcă ținta lui, `_d112int`, n-are nici comparație, nici literal numeric. *Rata de 43% e o proprietate a operatorilor mei, nu o notă a suitei* |
| **„12 fișiere cu referințe moarte"** (căi și rute) | auditul de suită, 07.09 | **0.** Căile erau **date de test** date unui clasificator, nu căi folosite; rutele erau **sufixe** ale unor rute reale (`/facturi/emite` există ca `/tenants/{id}/facturi/emite`), iar potrivirea mea era întoarsă pe dos. Plus: citeam doar `main.py`, deși rutele stau și în `core/spv_rute.py` |
| **„toate cele 12 funcții din `test_cashflow.py` să se colecteze"** | comanda din 07.09, luată din **raportul meu de audit** | **9.** Cele trei umbrite erau **identice caracter cu caracter** cu cele vii; a le redenumi ar fi fabricat trei teste care verifică aceeași condiție pe aceeași cale de cod — chiar clasa pe care auditul o numise dublură. *„12" era numărătoarea mea de DEFINIȚII, nu o țintă de acoperire — și a intrat în comandă prin raportul meu* |
| **„perimetrul de registre e singura scurtare"** | regula 5, așa cum era scrisă | **incomplet.** Regula 4 (perimetrul derivat din graful de import) exista în `perimetru.py` din 02.09, dar **fără lansator**, deci nu se folosea. Măsurat abia pe 07.09: 168 s pe felia doar-cod a lui R94, față de ~1.550 s |
| **„cele 5 căi C5 rămase · patru rute de fișier"** | proza cu care **eu** am închis P5, `PLAN_HARDENING.md`, 11.09 | **6** și **cinci**. Lipsea `GET /tenants/{id}/d390-clasificare`. Datat: `main.py` e **neschimbat** de la `f61df1b8`, iar ruta e din **27.07.2026** — deci cifra era greșită **când am scris-o**, nu s-a stricat între timp. *Contractul (`ACTION_REQUIRED=0`) a rămas adevărat tot timpul: ce s-a stricat a fost o numărătoare de mână într-un text care descrie un instrument.* |
| **„poarta durează ~32s"** | comentariul din `scripts/githooks/pre-commit`, purtat de la începuturi până pe **16.09.2026** | **~36 de minute** (2.156–2.216 s pe șase rulări). Cifra n-a îmbătrânit: era falsă cu **trei ordine de mărime** și a stat în chiar fișierul pe care îl citește oricine vrea să afle cât costă o respingere. *Nicio gardă nu se uita la ea, fiindcă e un comentariu — iar un comentariu care afirmă o măsurătoare e o cifră, nu o explicație* |
| **„cele 45 de unități-nucleu neprobate"** | comanda din 16.09 și predarea dinainte | **29**, re-derivat cu `scan_lanturi_declaratie`. Cifra veche (72 − 27) era corectă pe `c125e0ed` și se poate reproduce acolo; s-a schimbat fiindcă **valul use-case al lui P7 a mutat codul sub instrument**, iar instrumentul a fost reancorat abia pe 15.09 (`357a4d8a`). *Un perimetru se re-derivă la fiecare folosire, nu se citează dintr-o comandă* |
| **„133 (etapa 1) + 15 (etapa 2) defecte"** | tema din 03.09, purtată în comenzi până pe 16.09 | **nu se pot reconstitui, deci sunt INVALIDATE.** Recalculat din `LISTA_FUNCTIONALITATI.md`: etapa 1 are **145** de rânduri cu defect reparat, iar etapa 2 numea **12** coduri R înainte de 15.09. Singura care se reproduce exact e **27** — unitățile atinse de etapa 2 până atunci |
| **„35 de nume la nivel de modul se pot schimba la rulare"** | `PLAN_HARDENING.md`, secțiunea P6, măsurat ad-hoc pe 07.09 | **nu se poate reconstitui — n-a existat instrument.** Refăcut pe 12.09 cu unul: `P6_SCANNED_NAMES=3828`, din care **15** se schimbau la rulare. Cele două cifre nu măsoară același lucru, iar „35" n-are cum fi confruntat cu nimic. *A doua oară în trei zile când o cifră dintr-un plan se dovedește o amintire: [[o-cifra-care-nu-se-poate-recalcula]].* |

---
## CE NU E ADEVĂRAT DESPRE STAREA ASTA, ȘI SE SPUNE

- **Verdele a trei din cele cinci comparații e SLAB, și temeiul o spune.** D390↔D300, D300↔D394 și,
  parțial, D101↔D100 compară lucruri derivate din aceleași fapte. **Singura al cărei verde afirmă
  ceva e e-Factura ↔ D394**: stânga e o recipisă de la ANAF, dreapta e ce a declarat generatorul.
- **Populația e construită, nu trăită.** Cele cinci au subiect fiindcă **eu** am construit datele.
  *Ce s-a schimbat azi: mecanismul nu mai e nedovedit — a fost apăsat de un om. Datele, tot ale mele.*
- **Din cele trei constatări care cer confirmare, două sunt fixtura unei probe**, nu starea
  portofoliului. *O cifră de tablou de bord care numără și fixturi e adevărată și înșelătoare.*
- **Anunțul de versiune nu ajunge la rolul `client`.**
- **Cât timp o fereastră modală e deschisă, anunțul de versiune se vede dar nu se poate apăsa.**
- **Punctul orb e FIRMA, nu ecranul.**
- **`main.py` e cel mai atins fișier din repo**, și e numit de mai multe restanțe deschise.

---
## AL DOILEA: TREI LUCRURI DE MEDIU care nu se văd din cod

1. **Depozitul e PUBLIC** — `CostinHat/iconta-nou-review`; `origin` e cel privat
   (`CostinHat/iconta-v2`). `post-commit` împinge **automat pe amândouă**, fast-forward, niciodată
   `--force`. `public` **nu** intră în four-way, deliberat.
   **REGULA DE RAPORT, născută dintr-o divergență reală (R176):** „publicat" înseamnă **amândouă** —
   sau se spune explicit care a rămas în urmă și de ce.
   **[17.09.2026] Pe oglinda publică există și o ramură care NU e cod:**
   `audit/pachet-2026-09-17` — pachetul pentru un audit independent, cu istorie proprie (un singur
   commit, fără strămoș comun), tocmai ca să nu poată ajunge într-un `merge` în `main`. Se
   reconstruiește cu `bash audit/pachet.sh`.
2. **Contul de asistent e ACTIV** (`asistent@prisma-cont.test`), cu `poate_pregati`/`poate_valida`.
   Consecință: `patru_ochi_posibil` e **true** în cabinetul 1968 — mecanismul rămâne **neactivat**,
   deci comportamentul nu se schimbă, dar afirmația din `TRASEE.md` că „nu se poate exercita un
   traseu care cere doi oameni" **nu mai e adevărată**.
3. **Modelul de citire are un lucrător, și lipsa lui a fost cea mai instructivă greșeală a lui P2.**
   `*/5 * * * * python3 -m core.firma_rezumat`. P2 mutase calculul din cerere în recalculare și
   **măsurase corect câștigul** — dar **nimic nu chema recalcularea**. La prima factură editată,
   firma trecea pe `invalidat` și rămânea așa la nesfârșit. *Criteriul de acceptare al lui P2 era
   îndeplinit, și totuși ce livrasem nu funcționa: **un criteriu de acceptare măsoară ce ai cerut, nu
   ce ai livrat**.* Pragul lui e în `cron.RITMURI` (1 h), deci lipsa bătăii lui se vede la deadman.

---
## CE CERE POARTA CÂND ADAUGI CEVA NOU

**Un lucru nou nu e gata când trec testele lui; e gata când trece gărzile care nu știau că vine.**

| ce adaugi | ce cere poarta | gardul |
|---|---|---|
| **un fișier JS** | `versioneaza_assets.py --scrie` **după ULTIMA editare**, apoi `interactiune_scan.py` | `test_versionare_assets` · `test_acoperire_vizuala` |
| **un ecran** | intrare în harta ecranelor **și** în `nav_ecrane.ECRANE`, plus cele trei unelte vizuale rulate pe el | `test_harta_ecrane` · `test_acoperire_vizuala` |
| **o captură comisă** | numele ei, scris în `CONFORMITATE.md`, la restanța pe care o probează | `test_capturi_numite` |
| **o rută** | apartenența la un traseu (sau la suprafața ne-documentară), antetele și blocul din `TRASEE.md` **regenerate** | `test_trasee` (patru gărzi) |
| **o fixtură pe tabel partajat** | anul **2099**, sau markerul `# fixtura-sintetica-ok:` cu motivul | `test_fixturi_shared_period` |
| **o constantă numerică** | un `Temei(...)`, sau un nume pe care `scan_constante.NOM` îl recunoaște ca nomenclator, **plus** de unde vine | `test_constante_nesursate` |
| **o afirmație despre datele firmei** | să fie **obiect cu `fel`**, nu proză într-un dicționar | `test_afirmatii_tipate` |
| **o aserțiune de gardă** | pe **structură**, nu pe text; și cu premisă anti-vacuu | `test_garzi_pe_text` (clichetele 50 și 19) |
| **o restanță** | toate câmpurile; iar la `EXTERN`, cererea specifică (**ce trebuie · de la cine · ce blochează**) pe **PRIMA linie** a câmpului — se citește până la capătul rândului | `test_conformitate` |
| **orice atingere de registru** | dacă ziua s-a schimbat între timp, **antetul cere data de azi** | `test_conformitate::test_antetul_nu_e_stale` |
| **orice ratchet atins** | blocurile generate **regenerate ULTIMELE**, după toate celelalte schimbări | `test_clichete_generate` · `test_predare_cifre` |
| **un fișier de gardă NOU** | clichetul de aserțiuni-pe-text îl pornește **de la zero**: orice `x in text` îl urcă. Se scrie pe **numărătoare** (`count`) sau pe mulțime (`>=`) | `test_garzi_pe_text` (clichetele 50 și 19) |
| **o editare de JS** | pe lângă versionare și scan: **publicare din arbore**, altfel proba testează altceva decât ai scris | R118 — nimic nu pică, dar măsori altceva |
| **SQL într-o rută** | nu trece: se scrie o funcție de repository care primește `cur`, sau una din `core/tranzactie.py` pentru control de tranzacție | `test_p7_v2_scrieri` (zece mutanți) |
| **un modul nou sub HTTP** | o declarație de strat, exact una, în `core/straturi.py` | `test_p7_straturi` |
| **o cifră scrisă în motivul unei declarații de strat** | se recalculează la fiecare rulare — «N instrucțiuni SQL» și «N rute montate in modul» se confruntă cu modulul | `test_p7_straturi::test_cifra_din_motiv_nu_imbatraneste_tacut` |

| **o tabelă nouă în `tenant_template.sql`** | clasificarea ei în perimetrul firmelor de probă (`ISTORIC_TENANTI.md`, ca tabelele surori) + `scripts/trasee_tabele.json` regenerat (`scan_trasee.py --tabele`) | `test_perimetru_firma_declarat` · `test_trasee` |
| **un refuz HTTP nou într-un use-case** | perechea în `PERECHI_ADAUGATE` (`core/test_p7_uc.py`), cu motivul | `test_p7_uc::test_perechile_cod_mesaj_sunt_NESCHIMBATE` |
| **un apel nou către repository din `uc_tenants`** | cifra din `test_p7_v2_scrieri` urcată, cu apelurile numite | `test_p7_v2_scrieri` |
| **o rută nouă cu use-case** | use-case-ul cu ACELAȘI nume ca funcția rutei; dacă are mai multe tranzacții care scriu, rând individual în `core/p4_clasificare.CLASIFICARE` | `test_atribuire_scrieri` · `test_tranzactii_clasificate` (06.10) |
| **o rută care pune o notă în coadă / o creează** | `_cere_luna_deschisa` sau `_cere_perioada_deschisa` în use-case | `test_r42_criteriu` (06.10) |
| **un câmp de formular** | nume accesibil: `for` pe etichetă sau `aria-label` | `test_etichete_campuri` (04.10) |
| **o rută de scriere pe o firmă** | `cere_drept(_drepturi.NIVEL)` după decizia „varianta 2” (lista administratorului e exhaustivă) | `test_drepturi_rol` (04.10) |
| **un buton care cheamă o rută restrânsă** | `data-actiune="METODĂ /cale"` pe ELEMENTUL legat de handler; o cale dinamică nouă se pinează cu motiv | `test_drepturi_ui` (04.10) |
| **un buton care DESCHIDE un formular cu acțiune restrânsă** | aceeași `data-actiune` (sau `data-fara-actiune="<motiv>"`), oricare ar fi eticheta | `test_drepturi_ui::test_intrarea_intr_un_formular_restrans…` + verificator (04.10) |
| **o scriere a regimului de TVA** | prin `repo_firma_profil.jurnalizeaza_regim_tva`, în aceeași funcție, cu utilizatorul | `test_jurnal_regim_tva` (04.10) |
| **o iconiță pe un card / nod** | o cheie care există în `ICOANE` | verificator `ICOANA_INEXISTENTA` (05.10) |
| **alegerea firmei într-un formular** | un singur `<select>` „— alege firma —” | verificator `ALEGERE_FIRMA_DUBLA` (05.10) |
| **o credențială de probă** | în `~/.iconta/*.env`, citită din mediu (`frontend_test/cont_test.py`); o mostră sintetică nouă se declară în lista închisă, cu motiv | `test_fara_secrete_in_git` (05.10) |
| **o fereastră suprapusă nouă** | `inchidereDialog` (X + Esc), sau marcajul `fereastra-de-lucru: doar X — <motiv>` dacă are câmpuri | verificator `DIALOG_FARA_INCHIDERE` (04.10) |
| **o citire de bifă din corp** | prin `_uc_comun.bifa`, nu `bool(corp…)` (`bool("false")` e True) | `test_formulare_operatiuni_campuri::test_bifele_se_citesc_doar_prin_bifa` |
| **un fixture care scrie SQL fals într-un fișier temporar** | construit din jetoane — altfel `test_schema_coloane` îl citește drept SQL al aplicației | `test_schema_coloane` |
| **o funcție de test citată în Inventarul A (TESTE) modificată** | bifa re-ancorată cu `bump: <motiv>` ÎNAINTE de commit — garda citește data commitului, deci devine roșie abia la commitul URMĂTOR | `test_agenda::test_verificarile_A_nu_sunt_in_urma_codului` |

*Cel mai ieftin drum: rulează gărzile de registru **înainte** de commit (`perimetru.py`), nu după —
o respingere costă 22 de minute, perimetrul de registru costă 7–10.*

---
## OPERAȚIONAL — ce se rupe repetat

- Serverul e `ssh iconta`; `psql` direct e **blocat** — script prin stdin, cu `db.init_pool()`.
- **Repornirea o pot rula EU**: `sudo -n systemctl restart iconta-nou`. **`usermod` și `install` sunt
  ținute AFARĂ, deliberat.**
- **Un `ssh` scris după `&&` într-o comandă `ssh` rulează PE SERVER**, unde `iconta` nu se rezolvă.
- **Env obligatoriu**: `set -a && . ~/.iconta/db.env && . ~/.iconta/api_keys.env && set +a`
  (+ `PYTHONPATH=/home/costin/iconta_nou` pentru scripturile din `frontend_test/`).
- **Mesajul de commit se trimite prin FIȘIER**, nu prin heredoc în argumentul ssh.
- **Un patch rulează PE SERVER** — pe Windows, `io.open(..., "w")` trece fișierul la CRLF în tăcere.
- **Ghilimelele românești rup șirul Python**; **backtick-urile dintr-un `<<EOF` neghilimetat sunt
  executate de shell** — se folosește `<<'EOF'`.
- **Scriptul de commit sursează `test.env`** — deci TOT ce rulează din `pre-commit` și
  `post-commit` vede baza de TEST, nu producția. Orice unealtă chemată de-acolo care vrea să
  vorbească despre producție trebuie să-și ia singură acreditarea.
- **Aplicația rulează din ARBORELE DE LUCRU.** Cu `Restart=always`, o repornire oarecare ridică
  cod NECOMIS. Pe 12.09 asta a produs un proces înregistrat cu codul valului 3 și commitul valului
  2 — care arăta exact ca un proces rămas în urmă.
- **[13.09] `A && B && C & sleep 5` BACKGROUNDEAZĂ TOT LANȚUL, nu doar ultima verigă.** Am trimis
  prin ssh `cat > MESAJ.txt && git add … && git commit -F MESAJ.txt &` — iar `git commit` a pornit
  înainte ca `cat` să fi terminat de scris fișierul. Poarta a rulat **29 de minute** și a trecut, iar
  commitul a căzut la capăt cu *„Aborting commit due to empty commit message"*. *Scrierea fișierului
  de mesaj e un pas separat, verificat cu `wc -c`, înainte de commit.*
- **Stage pe nume, niciodată `git add -A`.** Escape declarat: `# multe-fisiere-ok:`.
- **O probă care ține o tranzacție deschisă nu poate deschide o a doua conexiune pe același rând.**
- **O probă care blochează o lună trebuie s-o deblocheze în `finally`.**
- **În probe, `observare.alerteaza` se patch-uiește** — altfel se trimit alerte REALE prin Brevo.
- **O schimbare de JS cere TREI lucruri, în ordine**: `versioneaza_assets.py --scrie` după **ULTIMA**
  editare · **`publica_static.py --din-arbore`** · `interactiune_scan.py` (~7 min, artefactul se comite).
- **O probă care publică din arbore trebuie să REPUBLICE în `finally`.**
- **Uneltele vizuale se pot îndrepta către o instanță proaspătă**: `PROBA_BAZA=http://127.0.0.1:8011`
  (`w_auth.BAZA`, din lotul 11). Până atunci adresa era scrisă în cod, deci regula „reprobarea NU se
  face pe producție" era **imposibil** de respectat pentru orice probă cu browser.
- **După fiecare rulare a sondei de ecran**: `frontend_test/vizual/curata_proba_ecrane.py`. Un `INSERT`
  se desface; un `UPDATE` **nu** — acolo unealta refuză și numește tabelul.
- **PATRU blocuri generate cer regenerare**, nu trei: `TRASEE_VERIFICARI.md` (antetele de
  traseu, din `scan_trasee.antet_traseu`) · `GARZI.md` (`scan_garzi_inventar.py --md`) ·
  `PREDARE_LANT.md` (`scan_predare_cifre.py --md` + `scan_ramas.py --clichete-md`) · și
  **`CONFORMITATE.md`** — tabelul de probă al listei 3, din `scan_lista3.proba_md()`.
  *Al patrulea lipsea din lista asta, și a picat poarta lotului 12: adăugarea unei firme a
  mutat „2 din 19” în „2 din 20”. O listă de blocuri generate care se scrie de mână e ea
  însăși un bloc care îmbătrânește tăcut.*

**PRODUCȚIA SERVEȘTE DIN DOUĂ PROCESE** (`Environment=WEB_CONCURRENCY=2` în unitatea systemd,
editată de Costin — pasul cere root; `sudo -n -l` dă doar `systemctl restart|status` și
`journalctl`). *Se scrie aici, la operațional, fiindcă e ce trebuie verificat la fiecare repornire,
nu o etapă încheiată.*

- **ce se verifică la orice repornire**: `pgrep -f multiprocessing-fork` dă **DOUĂ** PID-uri
  *(atenție: `pgrep -f "uvicorn main:app"` dă doar supervizorul — cu `--workers`, workerii poartă
  linia de comandă a lui `multiprocessing.spawn`)* · registrul `instante` are două rânduri cu același
  commit · `scripts/toate_poarta_head.py` închide brațul · zero `ERROR` în `uvicorn.log` la pornire ·
  `iconta.eu` răspunde 200;
- **cum se dă înapoi, dacă apare un incident**: se scoate linia `Environment=WEB_CONCURRENCY=2` din
  `/etc/systemd/system/iconta-nou.service` (cere root), `daemon-reload`, `restart`. La un singur
  worker totul se comportă ca înainte — pragul de conexiuni dă tot 20, blocajul de pornire e
  necontestat, liderul e singurul candidat;
- **ce a scos bascularea, și suita verde nu putea vedea**: blocajul de pornire se lua, dar
  `migrare_api.asigura_tabel` comitea o linie mai jos și îl elibera, deci instalarea P2 rula
  NESERIALIZAT și un worker murea la **fiecare** repornire (4 din 4). *Un blocaj legat de tranzacție
  moare la primul `commit` din interiorul secțiunii pe care o apără — chiar dacă acel commit e
  într-o funcție chemată.* De-aia `instante.confirma_blocaj` cere, la CAPĂTUL secțiunii, dovada că
  blocajul mai e ținut.

---
## CAPCANE DE PROCEDURĂ, ÎNVĂȚATE PE PIELEA MEA

1. **Un `str.replace` fără aserțiune nu e o modificare, e o speranță.** `scripts/inlocuieste.py`;
   `METODA_VERIFICARE.md` **§28**.
2. **Poarta testează ARBORELE DE LUCRU, nu indexul.** *[SUPERSEDAT 08.10.2026, decizia Costin pct.5: registrele intră în commitul
   lotului — o poartă pe lot; SHA-ul stă în raport, nu în registru. Forma veche: „Ordinea celor două commituri — lucrul întâi,
   registrul după, cu hash-ul real — nu e stil, e o constrângere”.]* Ce rămâne adevărat: arborele de lucru nu se editează cât rulează
   poarta.
3. **Raționamentul care ține o restanță DESCHISĂ cere aceeași verificare ca cel care o închide.**
4. **Un scan pe forma BRUTĂ a datelor supra-numără.**
5. **Regenerează blocul cu comanda pe care o NUMEȘTE gardul, nu cu una echivalentă.**
6. **Ziua se poate schimba sub tură.** Antetul registrului cere data de azi; la 00:00 „azi" devine
   altceva, iar `test_antetul_nu_e_stale` o prinde — dar costă o rulare.
7. **[03.09] O cifră pusă într-o regulă fără cronometru e o estimare deghizată.** Scrisesem „~1,5
   minute" pentru perimetrul regulii 5; măsurat: **976 s**. Corect abia la a treia definiție.
8. **[03.09] Un instrument care refuză MEREU învață pe cineva să-l ocolească.** `perimetru.py`
   socotea „cod atins" și cele **299** de fișiere neurmărite ale arborelui, deci refuza să scurteze
   la fiecare tură — iar la prima folosire reală a regulii 5 **l-am ocolit**, dându-i fișierele pe
   linia de comandă. *Costin: „nu-l suprascrie cu judecata ta — o excepție luată o dată face regula
   o formalitate."* **Se repară instrumentul, nu se ia excepția.**
9. **[03.09] O probă care schimbă starea portofoliului o lasă schimbată.** Cele două roșii de pe
   `tenant_014` sunt fixtura probei de ecran. *Înainte de a citi un tablou de bord ca stare, întreabă
   ce din el e fixtură.*
10. **[03.09] Un `finally` care raportează că a ÎNCERCAT nu spune că a REUȘIT.** Refacerea
    numerotării din hamul lotului 2 tipărea „pus la loc" după o cerere pe care serverul o refuzase.
    *Curățenia de după o probă se afirmă comparând STAREA cu cea de dinainte, nu constatând că
    s-a trimis cererea.* Acum `finally` recitește și, la nepotrivire, o strigă.
11. **[04.09] Un CACHE care răspunde mereu face inutilă orice reparație a sursei.** `curs_pentru`
    era cache-first necondiționat: găsea cursul din 10.07 și îl întorcea, fără să mai încerce
    rețeaua **niciodată**. Am cablat gazda nouă a BNR și drumul tot nu trecea pe acolo. *O
    scurtătură care nu se uită la vechimea a ceea ce are e o sursă care minte.*
12. **[04.09] Reparând o sursă stricată, aprinzi defectele pe care ea le ținea ascunse.**
    `_salveaza_cache` făcea `commit` pe conexiunea apelantului — adică pe tranzacția facturii. Cât
    timp BNR era inaccesibil, funcția nu se chema și `rollback`-ul părea să meargă. Din prima zi în
    care fluxul a mers din nou, un refuz de curs a lăsat în bază o factură numerotată și contată,
    fără curs și fără TVA în lei. *Înainte de a repara o cale moartă, întreabă ce se schimbă pe ea
    când învie.*
13. **[04.09] „Restul" dintr-un dispecer fiscal e o cifră inventată.** `_procent_cm_l141_2025` se
    termina cu `return Decimal("0.75")  # 13, 15, rest`. Pentru codurile din nomenclator, „restul"
    înseamnă șapte coduri reale; pentru orice altceva, o cotă pe care n-o cere nicio normă. `cod=99`
    primea 75%. *Un dispecer care are o ramură finală fără nume trebuie întrebat ce ajunge pe ea.*
14. **[04.09] O gardă nouă trebuie probată pe TOATE drumurile care ajung la ea.** Pragul de vechime
    se aplica doar pe drumul din cache; bucla de rețea returna înainte de el. Prins cerând
    instrumentului să REFUZE (`prag_zile=0`), nu cerându-i să accepte.
14. **[03.09] O probă care se oprește mai devreme decât crede măsoară altă întrebare.** `moneda=XYZ`
    n-a ajuns niciodată la monedă: se oprea la codul de partener, un câmp pe care eu nu-l
    completasem. *Când răspunsul unei probe vorbește despre alt câmp decât cel probat, prima ipoteză
    e că proba e oarbă — nu că aplicația confundă câmpurile.*
15. **[12.09] O gardă despre PRODUCȚIE trebuie să întrebe producția — și n-o face singură.**
    Brațul four-way redefinit citea `DATABASE_URL` din mediu. `post-commit` moștenește mediul
    scriptului de commit, iar acela sursează `test.env`, **fiindcă exact asta cere R68**. Deci o
    afirmație despre procesele de producție se făcea, în tăcere, pe `iconta_test`: o rulare a numit
    „rătăcit" un proces de TEST (`TestClient` rulează `lifespan`, deci se înregistrează), alta a
    raportat „niciun proces" acolo unde producția avea unul corect. *Aceeași clasă cu gazda greșită
    din P5 — și o clasă pe care o măsurasem deja o dată.* Reparat: întrebarea își citește singură
    acreditarea de producție și **refuză** să răspundă altfel. **Izolarea de test și măsurarea
    producției trag în direcții opuse: unde se întâlnesc, cineva trebuie să spună care e care.**
16. **[12.09] M-am înșelat de DOUĂ ori înainte să mă uit unde trebuie.** La aceeași defecțiune am
    zis întâi „e o cursă", apoi „răbdarea e prea scurtă" — și abia a treia oară am întrebat *în ce
    bază s-a uitat*. Ambele ipoteze erau plauzibile și amândouă false. *Când o măsurătoare dă un
    răspuns ciudat, prima întrebare nu e «de ce s-a purtat așa lumea», ci «la ce lume se uita».*
17. **[12.09] `pkill -f "<tipar>"` peste ssh își omoară propriul shell** dacă tiparul apare în
    comanda trimisă. Mi s-a întâmplat de două ori în aceeași zi; a doua oară a înghițit un heredoc
    care rescria un script, iar zborul de probă a rulat cu versiunea veche și a picat pe un motiv
    care nu mai exista. *Se sparge tiparul (`"80""11"`) sau se omoară după PID.*
18. **[14.09] Un roadmap propus într-un raport de audit NU e comandă de execuție — se pornește doar
    pasul numit explicit de Costin; și invers, o reparație pe care am propus-o rămâne în coadă cu o
    condiție scrisă, nu dispare fiindcă s-a comandat altceva.** Instanța: cele trei reparații din
    audit (importul inversat, cele 8 coduri DUK, probele de rută) au stat netrecute printr-un E1 și
    un E6 comandate explicit, fiindcă le scrisesem într-un raport și le socotisem astfel programate.

---
## CE AM ÎNVĂȚAT DESPRE GĂRZI ȘI DESPRE PROBE

1. **O gardă care nu poate cădea nu apără nimic.** *Întreabă prin ce mutație devine roșie.*
2. **Un răspuns primit poate GOLI o gardă**, fără ca nimic să se strice.
3. **Un scaner pe text nu deosebește codul de comentariu.**
4. **O aserțiune pe formulare păzește fraza, nu proprietatea.**
5. **O calibrare pe subiect FABRICAT dovedește că funcția e corectă pe intrarea pe care i-o dai TU**,
   nu că intrarea aia e cea pe care o produce aplicația (**R125**). De aici regula 3.
6. **O mutație care nu mută nimic n-are ce dovedi.** Proba R118 introducea o „eroare" care era JS
   valid.
7. **Un mesaj de reușită care pierde o cursă cu re-randarea e mai rău decât niciunul.**
8. **Un argument bun poate fi bătut de o măsurătoare.** Anunțul de versiune, mutat din bara de sus
   după `body.scrollWidth = 424`. *Am retras locul, nu argumentul: amândouă sunt scrise.*
9. **[03.09] Un prag pe o mărime care crește prin regulă nu e un clichet, e un ceas cu alarmă.**
   Garda scutirii cerea ca tabelul cifrelor invalidate să fie sub o treime din predare — dar tabelul
   doar crește, iar predarea se rescrie și se scurtează. Proxy-ul s-a înlocuit cu proprietatea.

10. **[03.09] Calibrarea prinde și supra-respingerea, dacă o ceri în ambele direcții.**
    `cote_tva_in_vigoare` dădea, pentru 01.06.2016, mulțimea `{0, 5, 9}` — fără cota standard, care
    atunci era 20% și nu e în registru. O factură corectă de-atunci ar fi fost **refuzată**. Prins
    cerându-i patru date, nu una. *Repararea nu e „adaugă 20%": dacă lipsește chiar cota standard,
    tabloul perioadei e INCOMPLET, nu gol — iar răspunsul corect e „nu pot ști", nu o listă mai
    scurtă.* Aceeași deosebire ca la `firma_verificari` în lotul 1.
11. **[03.09] O reparație scrisă poate fi inertă în fapt.** Deosebirea „moneda nu e cotată" /
    „cursul nu se poate lua acum" citea nomenclatorul din XML-ul BNR proaspăt — iar BNR nu mai
    răspunde, deci lista ieșea goală și refuzul rămânea cel vechi. *Reprobarea a arătat-o; citirea
    codului n-ar fi arătat-o.* Nomenclatorul se ia acum din cache, cu limita scrisă lângă el.

12. **[04.09] Verifică la sursă și ce NU ți s-a spus.** Adresa nouă a BNR a fost dată; verificarea
    cerută înainte de cablare a confirmat-o — și a scos o a doua schimbare pe care adresa n-o
    arăta: **namespace-ul XML**. Pe conținutul nou, parserul întorcea zero zile. *Cablând numai ce
    mi s-a spus, aș fi „reparat" fluxul și aș fi raportat verde despre un drum gol.*
14. **[04.09] Aceeași aplicație poate ști un răspuns într-un loc și să nu-l aibă în altul.** `GET
    /fluturas` răspundea `404 salariat inexistent`; `GET /concedii`, pe **același id**, întorcea
    `200 {"concedii": []}`. La fel: `POST /jurnal` refuza contul 9999 ca fiind în afara planului,
    iar `GET /fisa-cont` îi făcea fișă. *Când o rută tace despre ceva, întreabă dacă sora ei o
    spune — de patru ori din patru, răspunsul exista deja în casă.*
15. **[04.09] O probă cu corp incomplet măsoară primul câmp lipsă, nu ce scrie în eticheta ei.**
    În lotul 5, patru grupuri de probe se opreau la un câmp obligatoriu pe care nu-l trimisesem —
    iar cele trei defecte GRAVE ale lotului (cotă inventată, încadrare tăcută, procent de 500%) au
    ieșit la iveală **abia după corectare**. Până atunci arătau ca refuzuri cuminți. *Regula
    hamului: corp de bază VALID, minus o singură abatere — cea probată.*
16. **[04.09] Un instrument care întoarce „gol" acolo unde ar trebui să spună „nu recunosc" ascunde
    schimbări de format.** `parse_xml` întorcea `{}` pentru orice XML necunoscut; luni în șir asta
    s-a citit ca „BNR n-are cursul". Acum ridică `FormatNecunoscut`.
17. **[05.09] O aserțiune păzită de `if <s-a găsit>:` nu e o aserțiune, e o observație.** Proba
    lotului E verifica antetul SAF-T căutând `<SelectionStartDate>` — cealaltă ramură a lui
    `<xs:choice>` din schemă, pe care fișierul nu o emite. Negăsind-o, a sărit verificarea și a
    tipărit liniștit `{"start": null}`, ascunzând R165c o rulare întreagă. **Când norma dă mai
    multe forme, proba cere UNA DIN ELE și pică dacă nu găsește niciuna.**
18. **[05.09] „La sursă" înseamnă la linia care produce valoarea, nu la textul care o rezumă.**
    Două așteptări greșite în același lot, din docstringuri **corecte ca descriere a normei**:
    `divid_D1` (schița pe coloane) în loc de `divid_D` (ce emite `build_xml`), și
    `SelectionStartDate` în loc de tuplul `Period*`. Norma dă `<xs:choice>`; codul alege o ramură.

19. **[12.09] `all([])` e `True`, iar un braț care se închide pe mulțime vidă afirmă mai puțin
    decât pare.** Întrebarea „toate procesele poartă HEAD?" trebuie să ceară explicit să existe
    cel puțin unul; altfel răspunde „da" tocmai când nu se știe nimic despre niciunul.
20. **[12.09] Un registru care află de moarte numai din lipsa bătăii păstrează fantome exact când e
    întrebat.** Fereastra era de 900 s, iar cu `Restart=always` intervalul dintre două reporniri e
    mai mic. *Pe gazda proprie, moartea nu se ghicește — o știe sistemul de operare.* Găsit de
    propria mea gardă, la prima ei rulare pe date reale.
21. **[12.09] Un prag calibrat pentru un proces devine alarmă falsă permanentă la N procese.**
    `_PRAG_CONEXIUNI_DB = 20` era corect cu un worker și pool maxim 10; la doi, aplicația inactivă
    atinge pragul din prima clipă. *Un prag care poate fi depășit de propria pornire nu măsoară o
    problemă.* Rescris ca **consecință** — `workeri × maxconn + 10` —, formulă care la un worker dă
    tot 20: o reformulare, nu altă decizie luată pe furiș.
22. **[12.09] Zborul de probă se face pe port separat ȘI fără cheile care produc efecte în afară.**
    Două instanțe pe 8011, cu `BREVO_API_KEY` scoasă dinadins: a pornit o alertă reală, care n-a
    putut pleca. *Dacă o probă ar putea trimite ceva unui om, scoate-i mai întâi mijlocul.*
23. **[12.09] Un blocaj legat de tranzacție moare la primul `commit` din interiorul secțiunii pe
    care o apără — chiar dacă acel commit e într-o funcție chemată.** `main.py` lua
    `pg_advisory_xact_lock`, iar linia următoare (`migrare_api.asigura_tabel`) se termina cu
    `conn.commit()`. Instalarea P2 rula neserializată, și la fiecare repornire cu doi workeri unul
    murea cu `tuple concurrently updated`. *Blocajul nu se vedea NICIODATĂ în `pg_locks` — de acolo
    s-a aflat, nu din citirea codului.* De reținut: **întreabă la capăt dacă blocajul mai e al tău**;
    o gardă care probează funcția care ia blocajul nu poate afla că altcineva i l-a luat din mână.
24. **[12.09] O probă care nu-și produce propria condiție măsoară altceva decât scrie pe ea.** Proba
    „patru procese cer conducerea în aceeași clipă" a picat cu două câștigătoare — și avea dreptate:
    copiii mureau imediat după ce cereau, deci al doilea găsea un lider *real* mort și îl retrăgea
    corect. Nu codul era greșit, ci hamul: fără barieră de ceas și fără să rămână în viață, „în
    aceeași clipă" era o vorbă, nu o stare.
25. **[13.09] O SUBMULȚIME nu e o mulțime, iar un verificator care numără doar ce găsește nu
    știe ce-i lipsește.** Brațul four-way a tipărit *„TOATE procesele de producție poartă HEAD: 1
    din 1"* pe o producție cu **doi** workeri: cei doi se înregistrează la ~0,8 s distanță, iar
    întrebarea a nimerit fereastra dintre ele. N-a mințit despre ce a văzut — a mințit prin ce nu
    s-a întrebat: *câți ar fi trebuit să fie.* Aceeași clasă cu `all([])`, cu un pas mai departe.
    *Un verificator de acceptanță are nevoie de CARDINALITATEA AȘTEPTATĂ, citită din configurația
    canonică, nu de mulțimea pe care o găsește.* Și: „nu știu câți" nu are voie să devină „da".
26. **[13.09] Un registru scris de mână îmbătrânește tăcut, iar un detector care îl citește dă
    cifra veche drept DOVADĂ.** `core/straturi.py` spunea, pentru `main.py`, *„421 rute montate in
    modul si 295 instructiuni SQL"* — adevărat la V3, când a fost scris. V1 a mutat 107 instrucțiuni,
    V2 încă 150, și nimic n-a întrebat registrul. `D4` a continuat să tipărească `295`. Diferența e
    exact ce s-a mutat: **295 − 257 = 38**. *Ce contează nu e că cifra era greșită, ci că arăta
    măsurată.* Reparat cu o gardă care recalculează, la fiecare rulare, fiecare motiv care poartă o
    cifră — iar faptul că 27 din 28 coincideau deja e dovada că metrica nu s-a ales azi ca să iasă.
    **Și are o coadă, care e partea mai bună a lecției** (`5223d8f7`): în aceeași linie pe care o
    corectam am atins și a doua cifră și am scris-o greșit — `424` în loc de `421`, fiindcă 424 e
    totalul rutelor pe TOATE modulele, nu pe `main.py`. Garda pe care tocmai o scrisesem recalcula
    numărul de instrucțiuni, nu numărul de rute, deci a trecut peste. *O gardă scrisă pentru cifra
    care tocmai a îmbătrânit nu acoperă cifra de lângă ea* — iar cea mai probabilă mână care strică
    a doua cifră e a celui care o corectează pe prima. Garda s-a lărgit: ambele măsuri, fiecare cu
    tiparul și cu pragul ei de anti-vacuum.
27. **[13.09] Când o comandă își cere singură două lucruri care nu pot fi adevărate deodată, alegi
    și SPUI care.** V2 cerea ca use-case-ul să dețină tranzacția și, două paragrafe mai jos,
    `P4_TRANSACTION_OWNERSHIP_CHANGED=NO`. Am ținut proprietatea unde era și am mutat doar
    instrucțiunile. *A muta hotarele tăcut ar fi arătat ca o separare completă și ar fi redeschis P4
    fără să scrie nimeni asta.*

28. **[13.09] O trimitere pe NUMĂR DE LINIE e o cifră scrisă de mână, cu toate bolile ei.** Mutând
    cod din `efactura_send.py` am stricat trei registre care îi citau liniile; adăugând paisprezece
    rânduri în `PLAN_HARDENING.md` am mutat sub picioare **toate** citările de dedesubt, printre care
    cele 116 din `core/straturi.py`. Iar măsurând ca să le repar, zona P6 era stătută dinainte.
    *O citare care nu se poate confrunta nu e un temei, e o amintire.* Gardat:
    `core/test_citari_plan.py` — fiecare ancoră poartă textul pentru care e citată, în amândouă
    direcțiile, cu mutație pe un plan simulat deplasat cu un rând. **Și limita, declarată:** un
    interval tolerează o deplasare mai mică decât înălțimea lui — cine citează un interval cumpără
    toleranța lui.
29. **[13.09] Când o fază bagă un strat, instrumentele care citeau codul încep să TACĂ, nu să mintă.**
    `scan_trasee` face o închidere de un pas de la rută la modul; P7 a mutat SQL-ul cu doi, iar
    adnotarea rutei de trimitere în SPV a trecut de la «efactura_trimiteri (INSERT/UPDATE)» la
    **nimic**. O tăcere se citește ca „ruta n-are efect". Reparat cu un pas în plus **mărginit de
    registrul de straturi** (`USE_CASE` → `REPOSITORY`) — prima formă, nemărginită, lărgea 12
    adnotări deodată și făcea clasa inutilă.

30. **[13.09] O cifră de contabilitate poate fi zero peste o fază care mai are un val întreg.**
    După D4: `D1`=`D2`=`D4`=0, `P7_ACTION_REQUIRED`=0 — și totuși 385 din 421 de rute își deschid
    singure tranzacția, adică stratul use-case aproape că nu există. *Un `ACTION_REQUIRED=0` care nu
    acoperă un criteriu canonic nu e o stare, e o lipsă de detector.* Gardat:
    `scripts/p7_criterii.py` + `core/test_p7_criterii.py`, care interzice și planului să declare
    închis ce codul contrazice.
31. **[13.09] O justificare ancorată prin VECINĂTATE nu se mută odată cu codul.** Trei
    `ON CONFLICT DO UPDATE` au trecut în depozit, iar `# upsert-ok:` a rămas în modulul vechi, la
    douăsprezece linii deasupra unui cod care nu mai e acolo. Aceeași clasă cu trimiterea pe număr de
    linie (lecția 28) — și, ca atunci, a prins-o un instrument, nu eu.
32. **[13.09] O mutare de 215 poziții se face cu un instrument, iar instrumentul greșește de trei
    ori înainte să meargă.** Separatorul a luat variabila unei comprehensiuni drept nume liber
    (prins de `ruff`), a numit trei depozite `insert_set` fiindcă nu citea tabelul prin interpolare,
    iar reancoratorul a cerut unicitate pe tot planul și a luat reperul din fișierul deja editat.
    *Fiecare greșeală a fost prinsă de o poartă, niciuna de citire — ceea ce e chiar argumentul
    pentru care mutarea n-a fost făcută cu mâna.*

**Și una despre registre:** o restanță din `CONFORMITATE.md` e sursa a ce s-a măsurat **atunci**, nu
a ce e adevărat **acum**.

## LOTUL 17.5-G3 (produs, 10.11.2026) — continuare a lui 17.5-G2 pe același cod P, ramura `lucru/lot17-5g3` (worktree `~/iconta_lot17_5g3`)
- Același cod ca P (9d2319a5, lotul 17.5-G); diferă numai scripts/praguri_17_5_G3.txt și docs/dovezi/17_5_G3/. G2 s-a oprit nepublicat la 10.11.2026 18:56 pe praguri de fază (arhitectul rula o scanare pe același server) și pe lipsa secțiunii «Rulări „intrerupt” pe fază». Poarta completă pe C și verificarea independentă (haiku_1, dupa) s-au refăcut sub 17.5-G3. Ramura `lucru/lot17-5g` și `~/iconta_lot17_5g` neatinse.

**17.5-O, 11.11.2026 14:00:** corecția 2 aplicată; C = faf4b14a, poarta a doua rulare completă VERDE (regresie 0, restanță 2); haiku_1 (11 corespunde, 4 nejudecabile a.5–a.8, 0 „nu corespunde”) și «dupa» (15 trece) pe C; urmează publicarea.

## LOTUL 17.5-O3 (produs, 11.11.2026) — continuă 17.5-O pe același cod V (faf4b14a), ramura `lucru/lot17-5o3` (worktree `~/iconta_lot17_5o3`), bază main 5d79070a
- Același cod ca 17.5-O (nicio modificare în static/, core/, frontend_test/, scripts/ în afara pragurilor); cauza: pragurile s-au schimbat după pornirea lui 17.5-O (refuz scripts/publica_lot.py:361). Ramura `lucru/lot17-5o` și `~/iconta_lot17_5o` rămân neatinse.
- Poarta completă pe C = 1e68a31c: VERDE (1900 teste, regresie 0, 2 restanțe de bază, infra 0). Verificarea: «inainte» f.1–f.6 trec, a.1–a.9 pică; haiku_1 și «dupa»: 15 «trece»; Haiku: 11 corespunde, 4 nejudecabil (a.5–a.8).

## LOTUL 17.5-W (produs, 11.11.2026) — decontul care spune ce îi lipsește (AC184), Control fiscal care explică diferența (AC185), lămurirea AC186; ramura `lucru/lot17-5w` (worktree `~/iconta_lot17_5w`), bază main 01770762; NEPUBLICAT
- Piese: `core/repo_d300.py::select_rapoarte_z_ciorna`, `core/coada_api.py` (`fereastra_decontului`, `rapoarte_z_in_ciorna`, `avertisment_rapoarte_z`, `blocaj_rapoarte_z`, `avertisment_rapoarte_z_decont`; refuzul pe pasul 2, «De depus» și marcarea ca depusă), `core/uc_coada.py::coada_adauga` (refuzul Z înaintea porții de balanță), `core/d300.py` și `core/d394.py` (avertismentul, primul), `core/control_incrucisat.py` + `core/repo_control_incrucisat.py` (`explicatie_ciorne`, cheia `cont` la rezultatul decontului), `static/js/ecrane/coada_trimite.js` (eticheta și pe butonul inactiv al refuzului), `static/js/ecrane/control_verdict.js` (rândul informativ). DS v2.119.
- Teste: `core/test_ciorne_decont_17_5_W.py` (17 teste, verzi), proba arhitectului `frontend_test/e2e/e2e_d300_ciorne_17_5_W.py` (în plasa fixă; corectat de arhitect la corecția 1, 11.11.2026 20:31: e.5/e.11 cer `aria-describedby="dec-blocaj"`): pică pe bază, trece pe P (98478f4a); oracolul pasi_17_5_W trece 15/15 pe P.
- Dovezi: docs/dovezi/17_5_W/ (baza.json, poarta_baza.txt, ciorne_inainte/dupa.txt, inainte/, vd_*, lamurire_ac186 — lămurit: comportament prin decizia A, nu eroare). Restanțe de bază întâlnite: core/test_p7_uc.py::test_NICIUN_APEL_nu_s_a_pierdut_pe_drum.

## LOTUL 17.5-J3 (produs, 17.11.2026) — fără cod nou, ramura `lucru/lot17-5j3` (worktree `~/iconta_lot17_5j3`), bază C_J2 `be809eb7`, predecesor X8 `aabc1f31`
- P `bbb7de49`, C `e76d7824` (poarta verde), E = vârful ramurii (numai dovezi). Starea publicării: `~/lot_17_5_J3_raport.md`.

## LOTUL 17.5-M4 (produs, 20.11.2026) — cabinetul: 11 constatări AC, continuă 17.5-M3; ramura `lucru/lot17-5m4` (worktree `~/iconta_lot17_5m4`), bază main 2ab9ae5d (17.5-L)
- P0 `1097f781`, P `3ba214d2` (preluare de pe C M3 + zona de derulare a Sintezei zilei), apoi dovezi, C, poarta, haiku_1, «dupa», E. Raportul: `~/lot_17_5_M4_raport.md`. Detalii: DECIZII.md «Lotul 17.5-M4».
