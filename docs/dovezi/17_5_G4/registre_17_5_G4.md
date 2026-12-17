# Registrele lotului 17.5-G4

E ef3c060d338f5944aa2b1a1e461e9b2e11713e16 · C2 4fb4968990795cf160f9c871a3fd5d02fa1118a7 · C 7ebcf80de4ebb778f19dbb1d65e30c03d6214a1d

## Proba de impact (control_17_5_G4.py), verdict (aserțiuni proprii) pe nod

| nod | E (aserțiuni) | C2 (aserțiuni) | C (aserțiuni) |
|---|---|---|---|
| core/test_regresii_17_5_G1.py::test_AC642_exportul_si_limita_googlebot | trece (3) | trece (3) | trece (3) |
| core/test_regresii_17_5_G1.py::test_AC662_recipisa_si_raspuns_neasteptat | trece (0) | trece (0) | trece (2) |
| core/test_regresii_17_5_G1.py::test_AC672_al_doilea_exemplar_pastreaza_primul | trece (0) | trece (0) | trece (5) |
| core/test_regresii_17_5_G1.py::test_AC688_calibrarea_detectorului | trece (1) | trece (1) | trece (1) |
| core/test_regresii_17_5_G1.py::test_AC690_lipsa_evidentei_nu_devine_zero | trece (0) | trece (0) | trece (4) |
| core/test_regresii_17_5_G1.py::test_AC695_sursa_pe_data[data0-cote0] | trece (1) | trece (1) | trece (1) |
| core/test_regresii_17_5_G1.py::test_AC695_sursa_pe_data[data1-cote1] | trece (1) | trece (1) | trece (1) |
| core/test_regresii_17_5_G1.py::test_AC718_refuzul_numeste_partile_si_drumul[False-True-parti0] | pica (2) | trece (2) | trece (2) |
| core/test_regresii_17_5_G1.py::test_AC718_refuzul_numeste_partile_si_drumul[True-False-parti1] | pica (2) | trece (2) | trece (2) |
| core/test_regresii_17_5_G1.py::test_AC718_refuzul_numeste_partile_si_drumul[False-False-parti2] | pica (2) | trece (2) | trece (2) |
| core/test_regresii_17_5_G1.py::test_AC718_ambii_inregistrati | trece (1) | trece (1) | trece (1) |
| core/test_nir_randuri_dinamice.py::test_noop_lista_nefiltrata_si_hash | pica (3) | pica (3) | trece (5) |
| core/test_nir_randuri_dinamice.py::test_rand_adaugat | trece (2) | trece (2) | trece (2) |
| core/test_nir_randuri_dinamice.py::test_rand_sters_din_mijloc_pastreaza_valori_si_reindexeaza | trece (4) | trece (4) | trece (4) |
| core/test_nir_randuri_dinamice.py::test_doua_randuri_cu_erori_simultan | pica (3) | pica (3) | trece (3) |
| core/test_nir_randuri_dinamice.py::test_revalidare_dupa_corectarea_unuia_singur | pica (4) | pica (4) | trece (4) |
| core/test_nir_randuri_dinamice.py::test_rand_incomplet_in_mijloc_nu_dispare | pica (3) | pica (3) | trece (6) |

junit_sha256: E 3a01dec6df337d10e61f0a09435d00e14a4cdb4109eb80030e003a92264a38e3, C2 77f9067158d470b24e28a9b131b68b8a9fb80258b7323e866bcca026a962ad05, C 17c822d18645e9429530f0054a73722b6684d2310fa0d7fcf8b52796ceccefbc

## Recepția e2e G1 pe C

scripts/e2e_poarta.py --doar=e2e_receptie_17_5_G1.py, port 8019: 13 teste, 0 eșecuri, 0 erori, 0 omise (junit SHA-256 05a2f227daf8480763cdc872950cd78430a1b4ce701461a4c65b994e0d35007f).

## Poarta

    ROSU 7ebcf80de4ebb778f19dbb1d65e30c03d6214a1d lucru/lot17-5g4 2026-12-17T18:05:05+02:00 manifest=a09f31e7845e78deeaa4241f00cd3270fb0ccb488a3e0de441ee09bc865cb4f6 completa lot=17.5-G4
    VERDE 7ebcf80de4ebb778f19dbb1d65e30c03d6214a1d lucru/lot17-5g4 2026-12-17T18:11:22+02:00 manifest=a09f31e7845e78deeaa4241f00cd3270fb0ccb488a3e0de441ee09bc865cb4f6 completa lot=17.5-G4 consolidat:reluare_punctuala nod=frontend_test/e2e/e2e_securitate_17_5_S8.py::test_banda_pana_numai_proprietar[1366-768-b.8]

Rezerva punctuală AC753: nodul e2e_securitate_17_5_S8.py::test_banda_pana_numai_proprietar[1366-768-b.8] trece (proba de mediu 27,2 s, plasa 56,1 s); C415.
