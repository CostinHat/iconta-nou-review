# C266 · F156 — calibrarea producătorului (03.12.2026)

Sursa recuperată: `~/dovezi_17_5_F155/c266/` (F155, nerulată), sha256 în `~/dovezi_17_5_F156/c266_sursa_F155.sha256`
(driver_f15.py d5a24ce5…, producator_c266.py 62f5a1b7…, server_privat.py 7cc45ebf…). Calibrarea rulează pe serverul privat 8029
(cluster Postgres privat restaurat din snapshotul F156, 7f44e063…), nu pe 8019 / iconta_test. Scriptul: `../calibreaza.sh`.

Pozițiile de calibrare (ambele rezoluții): L2_03, L2_16, L2_81, L2_82, catalog_contabil_registru_jurnal_nota_noua_f1, catalog_asistent_activitate,
catalog_asistent_balanta_de_verificare_f1, catalog_asistent_banca_f1, catalog_asistent_control_fiscal, catalog_asistent_emite_factura_f1 — 292 de chei documentate.

## Cazurile greșite (mutanți ai arborelui E, `mutanti.diff`)
| Mutant | Ce schimbă | Cheia care trebuie să pice |
|---|---|---|
| M1 | setari.js: «Salvează» → «Salvare» (Setări › Notificări) | L2_03 · acțiune principală · text A10 |
| M2 | asistent.js: cardul «Pachete lunare» deschide «Termene» | catalog_asistent_activitate · cab-card pachete · efect (traseu pachete_lunare) |
| M3 | FUNCTIONALITATI.csv: «care nu a venit prin SPV» → «care nu a sosit prin SPV» | L2_82 · ajutor F287 §3 |
| M4 | firme.js: «+ Notă nouă» mută registrul cu o lună înapoi înainte de deschidere | nota nouă F1 · «←» · stare_asteptata_inainte |

## Rezultatul final (calibrarea 10, sursa comisă în C2)
- Cazuri bune (E): 266 TRECE, 4 PICĂ, 22 NEEXECUTAT.
  - PICĂ (observație reală, identică pe mutant): în Control fiscal (cabinet) acțiunea principală vizibilă e «Descarcă PDF», nu «Rerulează auditul»
    (text și număr de activări, ×2 rezoluții).
  - NEEXECUTAT: 12 × L2_16 «Ionescu · …» (condiția cere afișarea sumei în stat / fișă 11/2026; fereastra poziției, «Salariat nou», n-o afișează);
    8 × cardul Bancă (#bk-carduri, «numai la starea testului»: proba interceptează răspunsul băncii, starea nu se reproduce); 2 × rolul după
    «Rerulează auditul» (fără efect observat).
- Mutanți: exact cele 8 chei vizate (M1–M4 × 2 rezoluții) dau PICĂ; restul identic cu E.

## Defectele găsite și reparate în runda F156
Calibrările 1–8 (înainte de C a87ca1ae):
1. Căi fixe ale sesiunii F155 (cluster, dump `~/ghid_incoming/snapshot`) → dumpul din BAZA_TEST_DIR (regula baza_test.sh), cluster creat la nevoie.
2. Socket-ul Unix în scratchpad depășea 107 octeți → director scurt /tmp/c266s.
3. Producătorul nu avea mediul serverului (JWT_SECRET) → același mediu ca serverul (e2e_poarta._env_test, încărcat după cale, fără să umbrească
   frontend_test/e2e/curatenie.py).
4. Cheile «… traseu X» (948) erau măsurate printr-un singur clic comun → traseul X se parcurge din catalog; fereastra atinsă = cea confirmată de
   martorul catalogului; la identitate neconfirmată se măsoară fereastra efectiv deschisă (abatere observată, marcată distinct).
5. Ferestre omonime (Control fiscal cabinet / firmă) și ferestre cu martor de stare fără titlu → identitatea confirmată decide, firma din antet desparte.
6. «stare_asteptata_inainte» intra în grupul clicului pe «←» și citirea «înainte» se făcea înaintea încărcării părintelui.
7. «obligatoriu_contract» nu citea steaua din eticheta care învelește câmpul.
8. «←» pe o poziție «stare a părintelui» (L2_81) nu deschidea întâi subfereastra.
9. «lipseste_din_operatie» nemăsurat în F155 → câmpul golit, celelalte valide (conturi fără partener), motivul vizibil «Completează: …».
10. Recensământul: pozițiile fără referință documentată nu erau parcurse → toate cele 604 au o navigare în recensamant.jsonl.
După faza E v1 (pe C a87ca1ae; exportul v1 păstrat în ~/dovezi_17_5_F156/c266_faze_v1, faza C v1 oprită) și calibrările 9–10:
11. Selectorii care numesc fereastra («.fereastra h2.pf-titlu», «.fereastra .fereastra-jos» …) se căutau în interiorul ferestrei → stratul ferestrei de sus (172 de chei).
12. Efectul unui clic: documentul PDF se generează peste 4 s (al doilea clic era numărat ca a doua activare) → 12 s pentru primul clic; alegerea de fișier,
    fereastra nouă și răspunsul PDF / atașament sunt efecte.
13. Cardul Bancă cu date simulate de probă («numai la starea testului») era măsurat în starea reală (abatere falsă) → nemăsurat, numit în rezumat.
