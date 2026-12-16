# Lotul 17.5-K61 — corecția 1 (pct. 8 al comenzii): proba țintită, tabelul E / C pe nod

Criteriul arhitectului (corectie_17_5_K61_1.txt, pct. 2): proba țintită trece când niciun nod din impact_17_5_K61.tsv nu e roșu pe C și verde pe E;
nodurile roșii identic pe E și pe C nu țin de lot; grupul e2e se judecă pe inventarul normalizat (fără sufixul [chromium]).
Dovezile (strânse la 16.12.2026, nerepetate): grupul core pe C 660 / 660 colectate (657 trec, 3 pică), nodurile roșii pe E (4); grupul e2e normalizat
pe C și pe E (188 de rezultate fiecare); diagnosticul oficial al plasei pe e2e_reorganizare_17_5_S1 pe C (17 / 17). Fișierele: ramura
`lucru/lot17-5k61-oprire` (0b3b9e60), docs/dovezi/17_5_K61/impact/, și dosarul ~/dovezi_17_5_K61/.

## Nodurile care nu trec pe E sau pe C (toate celelalte trec pe ambele)

| Grup | Nod | E d99aaa9a | C 77882cee | Judecată |
|---|---|---|---|---|
| core | core/test_control_incrucisat.py::test_tva_perioada_neconfirmata_da_cauza_precisa | pică | pică | identic E / C (C402), nu ține de lot |
| core | core/test_control_incrucisat.py::test_tva_exceptie_necunoscuta_pastreaza_remediu_generic | pică | pică | identic E / C (C402), nu ține de lot |
| core | core/test_registru_17_5_CAT.py::test_nicio_fereastra_sau_actiune_fara_destinatie | pică | pică | identic E / C (C403), nu ține de lot |
| core | core/test_lot10b_383_perioada_neincheiata.py::test_niciun_drum_nou_de_generare_nu_ocoleste_poarta | pică | trece | reparat pe C (C404) |
| e2e | e2e_fundatie_17_5_F5.py::test_fundatie_17_5_F5 | pică | pică | comun E / C (mediu / ordinea runnerului; verde în baza nativă) |
| e2e | e2e_fundatie_17_5_F6.py::test_fundatie_17_5_F6 | pică | pică | comun E / C |
| e2e | e2e_import_saga.py::test_def_c25_istoricul_randul_problema_se_arata_restul_se_salveaza | pică | pică | comun E / C |
| e2e | e2e_lot10_inlocuire.py::test_def_426_istoricul_al_doilea_import_arata_perioadele_si_cere_confirmare | pică | pică | comun E / C |
| e2e | e2e_lot11_s9.py::test_def_c92_cod10_cere_avizul_medicului_expert | pică | pică | comun E / C |
| e2e | e2e_lot12_ctrl.py::test_def_484_confruntarea_ruleaza_pe_luna_incheiata_si_arata_reconcilierea | pică | pică | comun E / C |
| e2e | e2e_lot13_admin2.py::test_def_576_analiza_ai_sub_prag_nu_intreaba_modelul | pică | pică | comun E / C |
| e2e | e2e_pilot_17_5_F154.py::test_pilot_17_5_F154 | pică | pică | comun E / C |
| e2e | e2e_pilot_17_5_X.py::test_pilot_17_5_X | pică | pică | comun E / C |
| e2e | e2e_lot6.py::test_def_285_nicio_fereastra_cu_derulare_laterala_iar_actiunea_se_vede | pică | trece | numai pe E |
| e2e | e2e_receptie_17_5_K60.py::test_AC856_D112_noiembrie_DUK[angajat30] | pică | trece | numai pe E (alegerea AC856 nu există pe E) |
| e2e | e2e_reorganizare_17_5_S1.py::test_masura_permanenta | trece | pică în runnerul de impact; trece în diagnosticul oficial al plasei (17 / 17) | trece pe C (corecția 1, pct. 3) |

Noduri roșii pe C și verzi pe E: niciunul. Verdictul probei țintite: **fără regresie**.

Poarta 1 pe C 77882cee (16.12.2026 22:35:54 → 17.12.2026 00:50:27): VERDE — 2.870 de teste, regresie 0, restanță 0, nou_regresie 0, invalid 0, infra 0,
noi verzi 27; verificator 40 s, pytest 554 s (faza 627 s), proba de mediu 29 s, plasa 7.275 s (faza 7.357 s).
