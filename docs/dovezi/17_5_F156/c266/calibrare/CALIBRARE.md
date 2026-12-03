# C266 · F156 — calibrarea producătorului (03.12.2026)

Sursa recuperată: `~/dovezi_17_5_F155/c266/` (F155, nerulată), sha256 în `~/dovezi_17_5_F156/c266_sursa_F155.sha256`
(driver_f15.py d5a24ce5…, producator_c266.py 62f5a1b7…, server_privat.py 7cc45ebf…). Calibrarea rulează pe serverul privat 8029
(cluster Postgres privat restaurat din snapshotul F156, 7f44e063…), nu pe 8019 / iconta_test. Scriptul: `../calibreaza.sh`.

Pozițiile de calibrare (ambele rezoluții): L2_03, L2_16, L2_81, L2_82, catalog_contabil_registru_jurnal_nota_noua_f1,
catalog_asistent_activitate — 130 de chei documentate.

## Cazurile greșite (mutanți ai arborelui E, `mutanti.diff`)
| Mutant | Ce schimbă | Cheia care trebuie să pice |
|---|---|---|
| M1 | setari.js: «Salvează» → «Salvare» (Setări › Notificări) | L2_03 · acțiune principală · text A10 |
| M2 | asistent.js: cardul «Pachete lunare» deschide «Termene» | catalog_asistent_activitate · cab-card pachete · efect (traseu pachete_lunare) |
| M3 | FUNCTIONALITATI.csv: «care nu a venit prin SPV» → «care nu a sosit prin SPV» | L2_82 · ajutor F287 §3 |
| M4 | firme.js: «+ Notă nouă» mută registrul cu o lună înapoi înainte de deschidere | nota nouă F1 · «←» · stare_asteptata_inainte |

## Rezultatul final (calibrarea 8)
- Cazuri bune (E): 118 TRECE, 0 PICĂ, 12 NEEXECUTAT — cele 12 sunt L2_16 «Ionescu · …» (valoare_document): condiția cere afișarea sumei
  Ionescu în stat / fișă 11/2026, iar fereastra poziției («Salariat nou») nu o afișează; producătorul nu inventează altă fereastră.
- Mutanți: exact cele 8 chei vizate (M1–M4 × 2 rezoluții) dau PICĂ; restul TRECE / aceleași 12 NEEXECUTAT.

## Defectele găsite și reparate în runda F156 (calibrările 1–8)
1. Căi fixe ale sesiunii F155 (cluster, dump `~/ghid_incoming/snapshot`) → dumpul din BAZA_TEST_DIR (regula baza_test.sh), cluster creat la nevoie.
2. Socket-ul Unix în scratchpad depășea 107 octeți → director scurt /tmp/c266s.
3. Producătorul nu avea mediul serverului (JWT_SECRET) → același mediu ca serverul (e2e_poarta._env_test, încărcat după cale, fără să umbrească
   frontend_test/e2e/curatenie.py).
4. Cheile «… traseu X» (948) erau măsurate printr-un singur clic comun → traseul X se parcurge din catalog; fereastra atinsă = cea confirmată de
   martorul catalogului; la identitate neconfirmată se măsoară fereastra efectiv deschisă (abatere observată, marcată distinct).
5. Ferestre omonime (Control fiscal cabinet / firmă) și ferestre cu martor de stare fără titlu → identitatea confirmată decide, firma din antet desparte.
6. «stare_asteptata_inainte» intra în grupul clicului pe «←» (ordinea din `grupuri`) și citirea «înainte» se făcea înaintea încărcării părintelui.
7. «obligatoriu_contract» nu citea steaua din eticheta care învelește câmpul.
8. «←» pe o poziție «stare a părintelui» (L2_81) nu deschidea întâi subfereastra.
9. «lipseste_din_operatie» nemăsurat în F155 → câmpul golit, celelalte valide (conturi fără partener), motivul vizibil «Completează: …».
10. Recensământul: pozițiile fără referință documentată nu erau parcurse → toate cele 604 au o navigare în recensamant.jsonl.
