# Registrul dovezilor 17.5-U758 (E bfa6059e, C 847f27bd)

Generat din ~/dovezi_17_5_U758 (scripturi/registre.py). Rezultatele exteriorului: Postgres privat, același dump (152ddaf8…), restaurat înaintea fiecărei rulări.

## P1 / P2 — inventarul pe rând

| grup | linie | ID vechi | rezultat E | rezultat C2 | ID-uri curente | mesaj E (prima linie) | cauza | acțiunea | verdict |
|---|---|---|---|---|---|---|---|---|---|
| P1 | 1 | `core/test_317_320_alerta_notificari.py::test_317_emailul_de_alerta_are_diacritice` | pica | pica | 1 | AssertionError: [('alerta@exemplu.test', 'Alertă iConta.eu — sănătate server', {'intern': True})] assert [('alerta@exe...tern': True})] == [('alerta@exe... serv | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 2 | `core/test_325_deschideri.py::test_325_ferestrele_deschise_de_aplicatie_sunt_cele_aprobate` | pica | pica | 1 | AssertionError: fereastră deschisă fără clic, neaprobată (sau una aprobată a dispărut): ['static/js/factor.js'] assert {'static/js/e...ntificare.js'} == {'stati | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 3 | `core/test_394_migrare_cum_se_face.py::test_pasii_raman_in_aceeasi_ordine_si_nu_se_pliaza` | pica | pica | 1 | AttributeError: 'NoneType' object has no attribute 'group' def test_pasii_raman_in_aceeasi_ordine_si_nu_se_pliaza(): """Decizia pliază NUMAI instrucțiunile: paș | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 4 | `core/test_afirmatii_tipate.py::test_campul_mort_explicatie_nu_reapare` | pica | pica | 1 | AssertionError: randorul a început să citească `explicatie` — actualizează gardul assert '.explicatie' not in '// control_...Audit);\n}\n' '.explicatie' is cont | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 5 | `core/test_afirmatii_tipate.py::test_excluderea_nomenclatoarelor_ramane_tintita` | pica | pica | 1 | AssertionError: excluderea hărților de nomenclator scoate acum 4 situri (core/rip_migrare_api.py:68, core/rip_migrare_api.py:79, core/jurnal_actiuni.py:51, core | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 6 | `core/test_afirmatii_tipate.py::test_niciun_fisier_nou` | pica | pica | 1 | AssertionError: fișiere NOI cu afirmații netipate — decizia din 21.08 cere obiecte cu `fel`, nu proză în dicționar. Folosește `core/afirmatii.afirmatie()`: core | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 7 | `core/test_afirmatii_tipate.py::test_niciun_fisier_nu_creste` | pica | pica | 1 | AssertionError: afirmații netipate ÎN CREȘTERE (scrie-le ca obiecte, nu ridica baseline-ul): core/uc_tenants.py 16 > 2 assert not [' core/uc_tenants.py 16 > 2'] | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 8 | `core/test_agenda.py::test_bifele_nu_stau_pe_o_baza_schimbata` | pica | pica | 1 | AssertionError: BAZA SCHIMBATA SUB O BIFA (peste baseline 0): 'facilitate salariu minim' (√ 06.10) sta pe 'facilitate_salariu_minim' schimbata in COTE dupa √ -> | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 9 | `core/test_agenda.py::test_verificarile_A_nu_sunt_in_urma_codului` | pica | pica | 1 | AssertionError: AGENDA STALE (functie de test in urma docului): functia de test test_rand_incomplet_in_mijloc_nu_dispare s-a schimbat substantial -> reverifica  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 10 | `core/test_ancore_in_cod.py::test_nicio_ancora_absenta` | pica | pica | 1 | AssertionError: gărzi cu ancoră inexistentă în fișierul citit: test_drepturi_rol.py::test_exportul_hotararii_verifica_firma_si_anuleaza_tranzactia -> 'auth_api. | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 11 | `core/test_ancore_in_cod.py::test_nicio_ancora_nu_traieste_doar_in_proza` | pica | pica | 1 | AssertionError: gărzi ancorate în PROZĂ (șirul există doar în comentarii/docstring): test_consultanta_fiscala_17_5_F5.py::test_cabinet7_grila_principala_si_sect | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 12 | `core/test_ansamblu.py::test_numai_pe_pagina_cabinetului_e_adevarat` | pica | pica | 1 | AssertionError: ('F274', 'consolidare') assert not <re.Match object; span=(3674, 3694), match='consolidare: { titlu'> + where <re.Match object; span=(3674, 3694 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 13 | `core/test_aritmetica_in_prezentare.py::test_nicio_formula_noua_pe_nume_neutre` | pica | pica | 1 | AssertionError: aritmetica noua cu cota literala pe nume neutre — daca e fiscala, scanul de formule NU o vede: navigator.js:719 else if (libera && bara.scrollHe | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 14 | `core/test_atribuire_scrieri.py::test_atribuirea_nu_degenereaza` | pica | pica | 1 | AssertionError: unitati cu peste 14 tabele scrise — atribuirea a redevenit pe modul: {('POST', '/gdpr/sterge-cabinet/{}/executa'): 15, ('POST', '/tenants/{}/rip | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 15 | `core/test_atribuire_scrieri.py::test_o_ruta_de_citire_nu_imprumuta_scrieri` | pica | pica | 1 | AssertionError: rute de citire carora li se atribuie scrieri — atribuirea imprumuta iar de la modul: {'declaratii_tipuri': ['jurnal_actiuni'], 'facturi_lista':  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 16 | `core/test_bilant_f30.py::test_c15_inchiderea_in_121_nu_e_rulaj_in_nicio_interogare_pe_clasele_6_7` | pica | pica | 1 | AssertionError: [('corectii_z19.py', ' sum(suma) AS suma FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s '), ('deducere_...registr'), ('deducere_vehic | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 17 | `core/test_blocante_clasificate.py::test_multimea_ramasa_pe_bucla_e_cea_scrisa` | pica | pica | 1 | AssertionError: mulțimea căilor care țin bucla s-a mutat: apărut: ['middleware main.py::_autor_si_note_in_coada()', 'middleware main.py::_preview_readonly_guard | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 18 | `core/test_bon_cui_cumparator_17_5_P2.py::test_bonul_cu_codul_firmei_peste_100_euro_si_cel_vechi_isi_pastreaza_tva_cu_observatie` | pica | pica | 1 | core.erori.Conflict: Bonul pare deja înregistrat: bonul fără număr de la Magazin Test SRL din 02.11.2026, 60,50 lei, deja contat. Nu l-am contat, ca să nu se du | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 19 | `core/test_cabinet_consultanta_17_5_F6.py::test_firmele_neeligibile_nu_intra_in_liste` | pica | pica | 1 | AssertionError: assert 'capitalul social subscris' in 'Completează forma juridică în Date firmă.' @pytestmark_db def test_firmele_neeligibile_nu_intra_in_liste( | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 20 | `core/test_cai_creare_factura.py::test_seedurile_nu_cresc` | pica | pica | 1 | AssertionError: seeduri care inserează direct în `facturi`: 6 > 5 — date_test/seed/firma_grea_audit.py :: seed_cazuri_d300; date_test/seed/firma_grea_audit.py : | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 21 | `core/test_cerere_veche.py::test_campul_in_care_scrie_omul_nu_se_pierde_la_redesenare` | pica | pica | 1 | AssertionError: Răspunsuri de editare care re-desenează câmpurile fără `pastreazaCampulActiv` (api.js): static/js/ecrane/audit_ecran.js::incarca static/js/ecran | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 22 | `core/test_cerere_veche.py::test_nicio_cerere_din_editare_nu_scrie_un_raspuns_vechi` | pica | pica | 1 | AssertionError: Cereri din editare al căror răspuns vechi poate acoperi ecranul nou (mecanismul: `ultimaCerere()` din api.js): static/js/ecrane/audit_ecran.js:1 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 23 | `core/test_cerere_veche.py::test_scrierile_din_editare_sunt_clasificate` | pica | pica | 1 | AssertionError: Cereri de scriere din editare neclasificate (salvare -> SCRIERI_DIN_EDITARE cu motivul; calcul -> jetonul): static/js/ecrane/audit_ecran.js::des | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 24 | `core/test_chei_duplicate.py::test_nicio_cheie_duplicata` | pica | pica | 1 | AssertionError: chei duplicate în literale de dicționar — Python o păstrează pe ULTIMA și o aruncă tăcut pe prima: core/produse_api.py:165 cheia 'adaugata' apar | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 25 | `core/test_chei_unice.py::test_cheile_din_registrele_ecranelor_sunt_unice` | pica | pica | 1 | AssertionError: assert {'static/js/e...me.js': ['p']} == {} Left contains 2 more items: {'static/js/ecrane/cabinet.js': ['firma'], 'static/js/ecrane/firme.js':  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 26 | `core/test_chei_unice.py::test_dictionarele_literale_din_python_nu_repeta_chei` | pica | pica | 1 | AssertionError: assert [('core/produ...['adaugata'])] == [] Left contains one more item: ('core/produse_api.py', 158, ['adaugata']) Use -v to get more diff def  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 27 | `core/test_clichete_generate.py::test_blocul_e_IDENTIC_caracter_cu_caracter` | pica | pica | 1 | AssertionError: blocul de clichete nu mai e cel generat, prima diferență la linia 7: doc: '\| **77** \| **224** \| refuzuri fără temei în module care citează legea | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 28 | `core/test_clichete_generate.py::test_fiecare_CIFRA_din_bloc_e_cea_de_ACUM` | pica | pica | 1 | AssertionError: cifre de clichet învechite în PREDARE_LANT.md (cod, scris, acum): [('50', '1845', '2021'), ('77', '224', '252'), ('77u', '1597', '1796')] Nu le  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 29 | `core/test_comparatii_clasificate.py::test_neclasificatele_nu_cresc` | pica | pica | 1 | AssertionError: comparatii neclasificate pe valori de registru: 13 > 10. core/asistent_ai.py:547 if plafon == 0: core/coada_api.py:1737 return "%s%%" % (int(cot | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 30 | `core/test_cont_din_corp_normalizat.py::test_clichetul_celor_neconfruntate_nu_creste` | pica | pica | 1 | AssertionError: citiri de cont care nu se confrunta cu planul firmei si nu sunt in clichet (6): core/conturi_bancare.py::linii_operatiune::corp.get('cont_bancar | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 31 | `core/test_cont_din_corp_normalizat.py::test_orice_cont_din_corpul_cererii_trece_prin_strip` | pica | pica | 1 | AssertionError: 6 citire(i) de cont din corpul cererii NU trec prin strip() — un cont format din spatii ajunge verbatim in evidenta, iar acolo nu-l opreste nici | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 32 | `core/test_contrast_zebra.py::test_textul_colorat_pe_randul_zebra_al_tabelelor_are_contrast_aa` | pica | pica | 1 | AssertionError: regula zebrei tabelelor a dispărut assert None def test_textul_colorat_pe_randul_zebra_al_tabelelor_are_contrast_aa(): """[08.10.2026, găsit de  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 33 | `core/test_corpus_continut.py::test_actele_din_manifest_au_toate_documentele` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 34 | `core/test_corpus_continut.py::test_inventarul_anexelor_din_INDEX_e_cel_generat` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 35 | `core/test_corpus_continut.py::test_materialele_poarta_amprenta_actului_lor` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 36 | `core/test_cui_cnp_test_valid.py::test_cui_cnp_de_test_trec_checksum` | pica | pica | 1 | AssertionError: CUI/CNP de test cu cifra de control GREȘITĂ, folosit ca dată validă (capcană 16.07); corectează-l la o valoare validă sau marchează testul negat | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 37 | `core/test_d230_formular.py::test_d230_procent_plafonat_structural` | pica | pica | 1 | ValueError: D230 nu se poate genera: Procentul 10 depășește limita legală de 3,5% (CF art. 123^1 alin. (1)): scrie cel mult 3,5 (procent). def test_d230_procent | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 38 | `core/test_data_curenta.py::test_niciun_apel_nou_nu_OMITE_data` | pica | pica | 1 | AssertionError: apeluri de producție care omit data: 12 > clichet 9 avans_bancar.py:236 → emite_factura() canal_intern.py:100 → trimite() facturare_emitere.py:1 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 39 | `core/test_date_firma_alege_placeholder.py::test_placeholder_randat_la_valoare_lipsa` | pica | pica | 1 | AssertionError: campVector trebuie sa detecteze alege/neales && valoare lipsa assert None + where None = <function search at 0x753c2ab00b80>('\\(c\\.alege \\\|\\ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 40 | `core/test_decizii_0810_uvw.py::test_coada_cere_poarta_d406` | pica | pica | 1 | AttributeError: 'types.SimpleNamespace' object has no attribute 'data_inceput' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x753bfeb8f230> def test | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 41 | `core/test_decizii_0810_uvw.py::test_inchiderea_lunii_are_cardul_ei_in_grupul_zilnic` | pica | pica | 1 | AssertionError: ('zilnic', '\\u00cenchidere lun\\u0103') assert (<re.Match object; span=(50151, 50239), match='{ cheie: "inchidere", regim: "ambele", grup: "zil | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 42 | `core/test_dependente_ramuri.py::test_3D_sursa_publica_e_exercitata` | pica,trece | pica,trece | 2 | AssertionError: assert 'declaratii_coada' in {'cm_avize', 'curs_bnr_zilnic', 'declaratii_depuse', 'spv_token', 'tenants', 'users'} acoperire = {'baza_vector_com | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 43 | `core/test_dependente_ramuri.py::test_3F_garda_pica_daca_o_sursa_iese_din_registru` | pica | pica | 1 | AssertionError: cu 'miscari_stoc' scos din registru, verificarea NU l-a raportat ca nedeclarat — garda e tautologică și n-ar prinde o omisiune reală assert {'av | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 44 | `core/test_dependente_ramuri.py::test_nicio_sursa_observata_nu_lipseste_din_registru` | pica | pica | 1 | AssertionError: surse OBSERVATE și NEDECLARATE: {'baza_vector_complet': {'vector': ['salariati', 'vector_fiscal_perioade'], 'consultanta': ['asociati_istoric'], | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 45 | `core/test_dependente_ramuri.py::test_ramurile_acopera_tot_ce_declara_registrul` | pica | pica | 1 | AssertionError: surse declarate pe care nicio ramură nu le atinge: ['mf_linii'] Ori sunt de scos din registru, ori lipsește fixtura care le exercită. assert not | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 46 | `core/test_dependente_ramuri.py::test_sursele_publice_observate_sunt_clasificate` | pica | pica | 1 | AssertionError: surse din `public` neclasificate: {'salarii': {'control_fiscal': ['cm_avize']}, 'stoc': {'control_fiscal': ['cm_avize']}, 'facturi_emise': {'con | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 47 | `core/test_descarcare_muta.py::test_niciun_fetch_nu_inghite_motivul_serverului` | pica | pica | 1 | AssertionError: cereri directe care arunca motivul serverului: 1 (clichet 0) static/js/sesiune.js:93 const raspuns = await fetch("/auth/iesire", { method: "POST | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 48 | `core/test_diacritice_afisate.py::test_generatoare_declaratii_cu_diacritice` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 49 | `core/test_drepturi_ui.py::test_caile_nelegabile_sunt_pinate_cu_motiv` | pica | pica | 1 | AssertionError: căi noi pe care instrumentul nu le leagă — legă-le sau pinează-le cu motiv: [('static/js/ecrane/consultanta_ecran.js', 'GET', '/tenants/{}/consu | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 50 | `core/test_drepturi_ui.py::test_declaratiile_sunt_rute_reale` | pica | pica | 1 | AssertionError: [('static/js/ecrane/declaratii.js', 'POST /declaratii/${f.cod}/valideaza'), ('static/js/ecrane/declaratii.js', 'POST /declaratii/d300/valideaza' | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 51 | `core/test_drepturi_ui.py::test_intrarile_nelegabile_spre_ecrane_de_administrator_sunt_pinate_cu_motiv` | pica | pica | 1 | AssertionError: intrări noi spre ecrane numai ale administratorului, nelegabile de element — leagă-le sau pinează-le: [('static/js/ecrane/asistenti.js', ('DELET | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 52 | `core/test_drepturi_ui.py::test_marcajul_sta_pe_elementul_legat` | pica | pica | 1 | AssertionError: apeluri nelegabile pe element în creștere: 62 > 38 assert 62 <= 38 def test_marcajul_sta_pe_elementul_legat(): """Mutația care a cerut treapta a | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 53 | `core/test_duk_instalat.py::test_comparatia_cu_anaf_nu_e_mai_veche_de_o_luna` | pica | pica | 1 | AssertionError: comparația validatoarelor DUK cu ANAF are 83 zile (manifest 2026-10-07, stare zilnică /home/costin/dovezi_17_5_U758/home_privat/.cache/iconta_du | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 54 | `core/test_e2a_univers.py::test_ANTI_VACUU_universul_e_cel_real` | pica | pica | 1 | AssertionError: clasa de excludere MIGRARE_UNICA are 175 module — dacă crește necontrolat, universul se golește prin excludere assert 175 <= 164 + where 175 = l | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 55 | `core/test_e2a_univers.py::test_CLICHET_amestecul_observat_nu_creste` | pica | pica | 1 | AssertionError: [('core/acces_suport.py', 6, 0, None), ('core/alerta_acces.py', 2, 0, 'USE_CASE'), ('core/alerte_control_fiscal.py', 3...', 2, 2, 'USE_CASE'), ( | C512: crontab-ul asistentului AI e instalat (29.12), jobul e încă în cron.DE_PROGRAMAT | patch pregătit (core/cron.py în afara listei permise) | roșu: deschis |
| P1 | 56 | `core/test_e2a_univers.py::test_CLICHET_contradictia_declaratie_cod_nu_creste` | pica | pica | 1 | AssertionError: REPOSITORY care își deschid conexiunea sau comit: 1 > 0 core/auth_api.py (get_conn=4 commit=0) assert 1 <= 0 + where 1 = len([('core/auth_api.py | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 57 | `core/test_e2a_univers.py::test_CRITERIU_niciun_modul_cu_SQL_nu_e_nedeclarat` | pica | pica | 1 | AssertionError: module cu SQL fără strat declarat (38): core/acces_suport.py core/audit_statutar.py core/avans_bancar.py core/canal_intern.py core/conftest.py c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 58 | `core/test_e2a_univers.py::test_DEPOZITUL_nu_deschide_conexiunea_si_nu_comite` | pica,trece | pica,trece | 146 | AssertionError: core/auth_api.py: get_conn=4 commit=0 — tranzacția trebuie să vină de la apelant (PLAN_HARDENING.md:842) assert (4, 0) == (0, 0) At index 0 diff | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 59 | `core/test_e2e_azi_acum.py::test_fiecare_asertiune_cu_azi_spune_ce_data_compara` | pica | pica | 1 | AssertionError: [('e2e_lot10b_salarii_jurnal.py', 75, 'assert pg.input_value("#je-data") == AZI.isoformat()'), ('e2e_lot10b_salarii_jurnal.py', 86, 'assert pg.i | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 60 | `core/test_e2e_fara_date_fabricate.py::test_e2e_nu_fabrica_prin_sql_datele_aplicatiei` | pica | pica | 1 | AssertionError: frontend_test/e2e/e2e_banca_17_5_K1.py: 1 scrieri SQL nemarcate (plafon 0): linia 87 conturi_bancare — e2e-ul reface pașii contabilului pe ecran | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 61 | `core/test_email_html_dupa_commit.py::test_solicitarea_escapeaza_mesajul_in_html` | pica | pica | 1 | fastapi.exceptions.HTTPException: 409: Mesajul nu s-a trimis: firma n-are niciun cont de client activ, deci nimeni nu l-ar primi în portal. Invită clientul din  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 62 | `core/test_email_html_dupa_commit.py::test_solicitarea_trimite_dupa_commit` | pica | pica | 1 | fastapi.exceptions.HTTPException: 409: Mesajul nu s-a trimis: firma n-are niciun cont de client activ, deci nimeni nu l-ar primi în portal. Invită clientul din  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 63 | `core/test_emitere_randuri_dinamice.py::test_doua_randuri_cu_erori_simultan` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#em-emite") - locator resolved to <button id="em-e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 64 | `core/test_emitere_randuri_dinamice.py::test_noop_lista_nefiltrata_si_sha256_factura` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#em-emite") - locator resolved to <button id="em-e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 65 | `core/test_emitere_randuri_dinamice.py::test_rand_incomplet_in_mijloc_nu_dispare` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#em-emite") - locator resolved to <button id="em-e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 66 | `core/test_emitere_randuri_dinamice.py::test_revalidare_dupa_corectarea_unuia_singur` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#em-emite") - locator resolved to <button id="em-e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 67 | `core/test_exceptie_hook_17_5_U2.py::test_recipisa_reala_f6_pe_jurnalul_real` | sarit | sarit | 1 | recipisa sau jurnalul real lipsesc pe această mașină | - | - | verde pe E și pe candidat |
| P1 | 68 | `core/test_facturi_recurente_randuri_dinamice.py::test_doua_randuri_cu_erori_simultan` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 69 | `core/test_facturi_recurente_randuri_dinamice.py::test_noop_lista_nefiltrata_si_hash` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 70 | `core/test_facturi_recurente_randuri_dinamice.py::test_rand_incomplet_in_mijloc_nu_dispare` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 71 | `core/test_facturi_recurente_randuri_dinamice.py::test_revalidare_dupa_corectarea_unuia_singur` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 72 | `core/test_fara_probe_imagine.py::test_nicio_imagine_noua_nu_intra_in_repo` | pica | pica | 1 | AssertionError: imagini NOI în index: docs/dovezi/16_1/capturi/16_1_N1.png docs/dovezi/16_1/capturi/16_1_P1.png docs/dovezi/16_1_C2/capturi/16_1_C2_N1.png docs/ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 73 | `core/test_fara_probe_imagine.py::test_niciun_cod_nu_compara_doua_imagini` | pica | pica | 1 | AssertionError: cod care compară imagini: frontend_test/e2e/e2e_receptie_17_5_K63.py: importă `PIL` — Pillow — `ImageChops.difference` e chiar comparația pixel  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 74 | `core/test_fara_radacina_absoluta.py::test_nicio_cale_absoluta_spre_checkoutul_publicat_in_cod` | pica | pica | 1 | AssertionError: cale absolută spre checkout-ul publicat (C35) — din worktree ar judeca alt arbore decât commitul; calculeaz-o din fișier (os.path.dirname(os.pat | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 75 | `core/test_fara_secrete_in_git.py::test_tiparele_de_secrete_dau_exact_lista_inchisa` | pica | pica | 1 | AssertionError: secrete posibile în fișiere urmărite, nedeclarate: core/proba_cluster_n1.py [PGPASSWORD] x1 core/proba_cluster_n1.py [SIR_CONEXIUNE_CU_PAROLA] x | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 76 | `core/test_fereastra_firmei_grupuri.py::test_fereastra_firmei_are_titluri_cu_carduri_si_niciun_arbore` | pica,trece | pica,trece | 2 | AssertionError: {'titluri': ['ZI DE ZI', 'PERSONAL ȘI STOCURI', 'CONTABILITATE', 'REGISTRE', 'RAPOARTE ȘI CONSULTANȚĂ', 'TERMENE', ...], 'carduri': [12, 3, 1, 2 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 77 | `core/test_fixturi_shared_period.py::test_fixturi_shared_period_marcate` | pica | pica | 1 | AssertionError: fixtură pe tabel PARTAJAT period-keyed fără marker `# fixtura-sintetica-ok:` și fără an 2099 (risc de coliziune PK cu depunerea reală - bug 22.0 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 78 | `core/test_frecventa_document_care_raspunde.py::test_volumul_dupa_reparatie_e_CEL_MASURAT` | pica | pica | 1 | AssertionError: volumul în plus s-a mutat: ['chirie_pf_forfait', 'chirie_pf_impozit', 'impozit_dividend', 'impozit_micro', 'impozit_special_valoare_mare', 'impo | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 79 | `core/test_front_e_editare_identitate.py::test_ui_cableaza_editarea_identitatii` | pica | pica | 1 | AssertionError: editarea identitatii (nume/prenume/CNP) nu mai e cablata assert ('ed-cnp' in 'function ecranCorecteazaDatele(corp, nav, t, s, dupa) {\n const si | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 80 | `core/test_gard_masca_zero.py::test_module_bani_fara_except_masca_zero` | pica | pica | 1 | AssertionError: except-masca (inghite eroarea -> 0/gol tacut) in module de bani - inlocuieste cu ridicare/semnalare: {'d112': [(323, 'return False')], 'd300': [ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 81 | `core/test_garzi_17_5_S1.py::test_schema_publica_si_plan` | pica | pica | 1 | AttributeError: 'types.SimpleNamespace' object has no attribute 'lot' def test_schema_publica_si_plan(): from types import SimpleNamespace from core import db,  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 82 | `core/test_garzi_17_5_Y.py::test_t2_t4_inventar_si_semantica` | pica | pica | 1 | AssertionError: static/js/ecrane/etransport_ecran.js:127 T2: motiv mutat DOM #et-motiv-xml — motiv fără curățare sau reutilizare în fereastră static/js/cadru.js | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 83 | `core/test_garzi_17_5_Y.py::test_t5_matricea_monografiei_si_alocarea` | pica | pica | 1 | TypeError: 'NoneType' object is not subscriptable monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b306e56e540> def test_t5_matricea_monografiei_si_a | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 84 | `core/test_garzi_17_5_Y.py::test_t8_catalogul_se_gaseste_pe_sine` | pica | pica | 1 | AssertionError: ('declaratiile firmelor alocate', 'asistent.declaratii') assert False + where False = any(<generator object test_t8_catalogul_se_gaseste_pe_sine | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 85 | `core/test_garzi_inventar.py::test_blocul_din_GARZI_e_identic_cu_ce_genereaza_instrumentul` | pica | pica | 1 | AssertionError: inventarul din GARZI.md diferă de ce generează scan_garzi_inventar.py --md, prima diferență la linia 3: doc: '**1204 gărzi și instrumente.** Afi | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 86 | `core/test_garzi_inventar.py::test_fara_docstring_nu_creste` | pica | pica | 1 | AssertionError: gărzi fără docstring de modul: 20 (clichetul e 12). core/test_ai_incredere.py core/test_ajutor_texte_17_5_R2.py core/test_api_public.py core/tes | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 87 | `core/test_garzi_mesaje_afisabile.py::test_niciun_test_aserteaza_pe_sir_de_mesaj_afisabil` | pica | pica | 1 | AssertionError: Aserție FRAGILĂ pe șir de mesaj afișabil (o rescriere cap.6 ar sparge testul). Rescrie pe cod/tip/status SAU pe SUBSTRING (`"cuvant-cheie" in .. | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 88 | `core/test_garzi_pe_text.py::test_ancorele_pe_ceva_ce_apare_oricum_nu_cresc` | pica | pica | 1 | AssertionError: aserțiuni ancorate pe ceva ce apare oricum: 2021 > 1345 — caută un semn care apare DOAR când comportamentul testat s-a produs, sau asertează pe  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 89 | `core/test_garzi_pe_text.py::test_cele_trei_categorii_se_numara_separat` | pica | pica | 1 | AssertionError: categoria «sursa» a crescut: 106 -> 161 assert 161 <= 106 + where 161 = <built-in method get of dict object at 0x7b306aa6c040>('sursa', 0) + whe | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 90 | `core/test_garzi_pe_text.py::test_niciun_fisier_nu_creste` | pica | pica | 1 | AssertionError: aserțiuni pe text în creștere: core/test_ajutor_ac202_17_5_F5.py 0 -> 3 core/test_alerta_whatsapp_17_2_A.py 0 -> 5 core/test_asistent_ai_17_5_Z6 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 91 | `core/test_garzi_pe_text.py::test_suprapunerea_cu_19_nu_creste` | pica | pica | 1 | AssertionError: aserțiuni care trec și pe iterabil gol: 343 > 215 — o gardă nouă care nu-și verifică nici premisa, nici locul potrivirii assert 343 <= 215 pin = | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 92 | `core/test_garzi_pe_text.py::test_un_fisier_NOU_porneste_de_la_zero` | pica | pica | 1 | AssertionError: fișiere-gardă NOI care asertează pe text: core/test_ajutor_ac202_17_5_F5.py 3 aserțiuni core/test_alerta_whatsapp_17_2_A.py 5 aserțiuni core/tes | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 93 | `core/test_ghid_publicare.py::test_niciun_link_din_paginile_publice_spre_aplicatie` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 94 | `core/test_hotarare_dividende_17_5_F5.py::test_f6c_pj_propunerea_fara_impozit_net_si_total_iar_nota_refuzata` | pica | pica | 1 | KeyError: 'cota_beneficii' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x753c14a660f0> @pytest.mark.skipif(not _copia_ok(), reason="copia de test i | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 95 | `core/test_identitate_acte.py::test_titlul_din_document_confirma_numele_fisierului` | pica | pica | 1 | AssertionError: 143 fisiere fara bloc de titlu verificabil (clichet 127) — acoperirea gardului a scazut assert 143 <= 127 def test_titlul_din_document_confirma_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 96 | `core/test_id_intern_afisat.py::test_niciun_text_pentru_om_nu_numeste_o_inregistrare_prin_id_intern` | pica | pica | 1 | AssertionError: 5 texte arată id-ul intern cu „#” (deficiența 258) — numește înregistrarea cum o vede omul: nota prin `core/eticheta_nota.py` („nr. crt. N din Z | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 97 | `core/test_importuri_nefolosite.py::test_baseline_nu_e_stat` | pica | pica | 1 | AssertionError: clichetul e mai larg decât realitatea — coboară-l: core/banca.py: clichet 3, real 2 core/lichidare.py: clichet 1, real 0 core/test_mesaje_genera | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 98 | `core/test_importuri_nefolosite.py::test_clichetul_nu_creste` | pica | pica | 1 | AssertionError: importuri nefolosite în plus față de clichet: core/avans_bancar.py: 2 > 0 core/repartizare_an.py: 1 > 0 core/test_audit_17_5_Z20.py: 2 > 0 core/ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 99 | `core/test_lista3.py::test_tabelul_de_proba_e_GENERAT_nu_scris` | pica | pica | 1 | AssertionError: tabelul de probă diferă de ce generează instrumentul. scris: '\| rândul \| ce cere ca să se poată delimita \| măsurat acum \| distanța \|\n\|---\|---\|- | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 100 | `core/test_liste_exceptii_16_8_B.py::test_refuza_marcaj_si_conditie_meniu` | pica | pica | 1 | AssertionError: \|\| _esteMeniu(corp, bara); assert 0 == 1 + where 0 = <built-in method count of str object at 0x396ce940>('\|\| _esteMeniu(corp, bara);') + where < | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 101 | `core/test_lot10b_436_note_nevalidate_blocheaza.py::test_ecranul_pasului_2_tine_butonul_inactiv_cu_motivul_sub_el` | pica | pica | 1 | AssertionError: ['_blocaj ? `<div class="dec-bara"> <button class="buton-primar" id="dec-trimite" data-actiune="POST /coada" disabled ...? "Documentele avertism | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 102 | `core/test_lot10b_deschidere_aleasa.py::test_adeverinta_si_contabilizarea_nu_deschid_formularul_cor` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.wait_for_selector: Timeout 15000ms exceeded. Call log: - waiting for locator(".fer-proba [data-adev]") to be visible | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 103 | `core/test_lot10b_deschidere_aleasa.py::test_clicurile_programatice_sunt_numai_cele_alese_de_om` | pica | pica | 1 | AssertionError: clicuri programatice schimbate: găsite {'static/js/api.js': 1, 'static/js/cadru.js': 1, 'static/js/cautare.js': 4, 'static/js/ds_piese.js': 1, ' | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 104 | `core/test_lot10b_deschidere_aleasa.py::test_formularul_cor_ales_vine_cu_codul_salariatului` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.wait_for_selector: Timeout 15000ms exceeded. Call log: - waiting for locator(".fer-proba [data-adev]") to be visible | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 105 | `core/test_lot10b_stoc_mesaje.py::test_def_zstoc_iesirea_pe_articol_refuza_cu_unitatea_articolului` | pica | pica | 1 | AssertionError: {'eroare': 'Ieșire de 1.000 buc peste stocul de 139 buc la 20.10.2099'} assert {'eroare': 'I...a 20.10.2099'} == {'eroare': 'I...l de 139 buc'}  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 106 | `core/test_lot10_c73_chei_unice.py::test_gardul_cheilor_unice` | pica | pica | 1 | AssertionError: scriere pe o cheie unică fără tratarea dublurii (refuza_dublura / reincearca_la_dublura / ON CONFLICT), deci 500 la dublură: [('core/jurnal_api. | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 107 | `core/test_lot10_inlocuire_clasa.py::test_def_426_clasa_ecranul_cere_confirmarea_la_fiecare_import_care_inlocuieste` | pica | pica | 1 | AssertionError: assert [('zona', '`$...veaza(true)')] == [('zona', 'es...veaza(true)')] At index 0 diff: ('zona', '`${esc(date.avertisment_inlocuire)} ${esc(int | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 108 | `core/test_lot10_operatiuni_frecventa.py::test_ecranul_separa_lunarele_de_cele_rare` | pica | pica | 1 | AssertionError: ['o.simpla', 'permis(actiuneOp(o))'] assert ['o.simpla', ...ctiuneOp(o))'] == ['o.cat === c...ctiuneOp(o))'] At index 0 diff: 'o.simpla' != 'o.c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 109 | `core/test_lot10_rezumat_fix.py::test_cadrul_previzualizarilor_fara_rezumat_e_prins` | pica | pica | 1 | AssertionError: ANTI-VACUU: `_cadruPrev` nu mai e în migrare.js assert 0 == 1 + where 0 = <built-in method count of str object at 0x40dd7b20>('return `<div clas | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 110 | `core/test_lot10_rezumat_fix.py::test_fara_niciun_rezumat_toate_ecranele_cu_tabel_sunt_prinse` | pica | pica | 1 | AssertionError: assert {('admin.js',...rtener'), ...} >= {('activitate...ensari'), ...} Extra items in the right set: ('activitate_cabinet.js', 'randeazaActivit | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 111 | `core/test_lot10_search_path_pool.py::test_niciun_test_nou_nu_lasa_search_path_in_pool` | pica | pica | 1 | AssertionError: SET search_path de sesiune într-un test nou (folosește SET LOCAL sau db.get_conn(schema)): ['core/test_audit_z20_scrieri.py', 'core/test_ciorne_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 112 | `core/test_lot11_cf_cui_forma_unica.py::test_garda_nicio_normalizare_locala_a_prefixului_ro` | pica | pica | 1 | AssertionError: Normalizare LOCALĂ a prefixului „RO” al codului fiscal în afara formei unice. Folosește `core.cui_forma.stocare` (Python) / `cui_forma.SQL` (SQL | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 113 | `core/test_lot11_g2_pre_line.py::test_fiecare_caseta_a_textului_serverului_pastreaza_randurile` | pica | pica | 1 | AssertionError: casete care afișează textul unui refuz al serverului FĂRĂ `white-space: pre-line` — un refuz cu mai multe motive (440: unul pe rând, `\n`) s-ar  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 114 | `core/test_lot11_migrare_o_data.py::test_a_doua_rulare_pe_productie_e_refuzata` | pica | pica | 1 | Failed: DID NOT RAISE SystemExit monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x753c1a71bbc0> def test_a_doua_rulare_pe_productie_e_refuzata(monkeyp | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 115 | `core/test_lot11_migrare_o_data.py::test_prima_rulare_pe_productie_merge` | pica | pica | 1 | AssertionError: assert (1 == 0) + where 1 = <function main at 0x753c1d5f0f40>(['ruleaza', '--productie', 'core/migrare_borderou_tip_vechi.py']) + where <functio | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 116 | `core/test_lot11_n_443_existente.py::test_443_sql_nu_lipeste_seria_de_numar` | pica | pica | 1 | AssertionError: ["rip_api.py: .extras_linii e ON e.id = r.banca_linie_id WHERE r.status = 'valid", 'rip_api.p... ', "rip_api.py: SELECT r.id, r.data_operatiune, | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 117 | `core/test_lot11_p_cui.py::test_fiecare_coloana_de_cod_fiscal_are_trigger` | pica | pica | 1 | AssertionError: [('bonuri', 'cui_cumparator')] assert {('bonuri', '...ficiar'), ...} <= {('asociati',...ficiar'), ...} Extra items in the left set: ('bonuri', ' | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 118 | `core/test_lot11_sql_fara_schema.py::test_nicio_functie_cu_schema_nu_numeste_tabelul_firmei_fara_ea` | pica | pica | 1 | AssertionError: SQL cu tabelul firmei FĂRĂ schemă, într-o funcție care primește `schema`: d101.py:pull.ajustari_fiscale (linia 573) d101.py:pull.inregistrari (l | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 119 | `core/test_lot11_u0_serie_nr.py::test_nicio_lipire_de_mana_a_seriei_de_numar` | pica | pica | 1 | AssertionError: seria lipită de număr de mână (443) — folosește pdf_util.serie_nr: ['asistent_ai.py:361', 'reconciliere.py:113', 'stocuri_cv_api.py:499'] assert | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 120 | `core/test_lot11_v_curs.py::test_garda_un_singur_loc_alege_cursul` | pica | pica | 1 | AssertionError: cursul BNR ales în afara `curs_bnr`: ['consultanta_fiscala.py'] assert ['consultanta_fiscala.py'] == [] Left contains one more item: 'consultant | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 121 | `core/test_lot11_w3_ratchet.py::test_cifra_clasei_nu_creste` | pica | pica | 1 | AssertionError: 440: 331 funcții refuză iar la prima eroare (pragul e 242). Adună refuzurile cu `core.erori.ErorileFormularului` și trimite-le pe toate (`erori_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 122 | `core/test_lot11_w4_verificator.py::test_stilul_si_navigatorul_fara_lipirea_totalului_sunt_prinse` | pica | pica | 1 | AssertionError: ANTI-VACUU: navigatorul nu pune `--bara-h` (patch-ul W4 neaplicat?) assert 0 == 1 + where 0 = <built-in method count of str object at 0x438140e0 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 123 | `core/test_lot11_x_c78_vanzare_ic.py::test_GARDA_c78_cine_emite_o_factura_nu_mai_scrie_o_nota_proprie` | pica | pica | 1 | AssertionError: emit o factură și scriu încă o notă (contarea emiterii e singura, OMFP 2634/2015 pct.58 lit.c): [('core/facturi_api.py', 'storneaza', [2310])] a | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 124 | `core/test_lot12_emit_ciorna.py::test_transportul_comun_citeste_serverul_si_urca_ciorna_veche_din_browser` | pica | pica | 1 | AssertionError: assert [[('url',)], ...,), ('url',)]] == [[('url',)], ...], [('url',)]] At index 2 diff: [('url',), ('url',)] != [('url',)] Use -v to get more d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 125 | `core/test_lot12_emit_recurente.py::test_firma_fara_forma_juridica_nu_poate_salva_sablonul` | pica | pica | 1 | AssertionError: {'eroare': 'Factura lunară ar fi refuzată la emitere: în Date firmă lipsește forma juridică a firmei — de ea depinde c...ă forma și capitalul în | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 126 | `core/test_lot12_fe3_ecrane.py::test_9_cota_scoasa_de_pe_zero_goleste_categoria_iar_neplatitorul_are_cota_zero` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 127 | `core/test_lot12_fe3_ecrane.py::test_9_sablonul_platitorului_alege_cota_si_categoria_pe_linie_ca_la_factura` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fr-salveaza") - locator resolved to <button id="f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 128 | `core/test_lot12_fe3_ecrane.py::test_def_c164_pe_fereastra_scunda_antetul_e_un_rand_iar_actiunile_raman_jos` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#fd-email-send") - locator resolved to <button id= | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 129 | `core/test_lot12_notif_317_alerte_diacritice.py::test_def_317_alertele_operatorului_au_diacritice` | pica | pica | 1 | AssertionError: alerte către operator fără diacritice: [('core/sinteza_zilnica.py:162', ['zilnica'])] assert not [('core/sinteza_zilnica.py:162', ['zilnica'])]  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 130 | `core/test_lot12_notif_598_mesaje_canale.py::test_def_598_garda_nicio_exceptie_a_unui_canal_extern_nu_ajunge_pe_ecran` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 131 | `core/test_lot12_p252_garda_cititori.py::test_def_252_fiecare_cititor_al_facturilor_spune_ce_face_cu_facturile_preluate` | pica | pica | 1 | AssertionError: cititori ai `facturi` fără filtru pe tip (facturile preluate ar intra): core/avans_bancar.py:68 disponibil :: FROM {schema}.{avansuri} a JOIN {s | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 132 | `core/test_lot12_scad_primita.py::test_def_477_factura_de_mana_are_forma_facturii_din_xml` | pica | pica | 1 | AssertionError: {'creditare', 'factura_referita', 'tert_judet'} assert not {'creditare', 'factura_referita', 'tert_judet'} def test_def_477_factura_de_mana_are_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 133 | `core/test_lot12_scad_primita.py::test_def_477_tipul_furnizorului_necunoscut_se_cere` | pica | pica | 1 | KeyError: 'cod' conn = <connection object at 0x753c104cd010; dsn: 'user=iconta_test_user password=xxx dbname=iconta_test host=127.0.0.1 port=55432 options='-c l | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 134 | `core/test_lot12_stare_ecran.py::test_aduinvedere_lasa_pe_loc_linia_de_stare_a_ecranului` | pica | pica | 1 | ValueError: substring not found def test_aduinvedere_lasa_pe_loc_linia_de_stare_a_ecranului(): > corp = _corp_functie(_citeste("static/js/api.js"), "export func | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 135 | `core/test_lot12_ui2_ecrane.py::test_def_622_validarea_ramane_pe_loc_cu_confirmarea_in_rezumat` | pica | pica | 1 | AssertionError: 0 assert 0 > 300 browser = (<Browser type=<BrowserType name=chromium executable_path=/home/costin/dovezi_17_5_U758/home_privat/.cache/ms-playwri | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 136 | `core/test_lot13_ds_ferestre.py::test_def_581_caseta_din_bara_de_jos_nu_mananca_tabelul` | pica | pica | 1 | AssertionError: {'eroare': 720, 'bara': 743, 'corp': 632} assert 720 <= ((0.35 * 720) + 2) pg = <Page url='http://127.0.0.1:55137/harness.html'> def test_def_58 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 137 | `core/test_lot13_firme2_ecrane.py::test_440_dispozitia_refuzata_pastreaza_ambele_erori_dupa_previzualizare` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#c-adauga") - locator resolved to <button id="c-ad | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 138 | `core/test_lot13_firme2_ecrane.py::test_def_589_plan_de_conturi` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.fill: Timeout 30000ms exceeded. Call log: - waiting for locator("#pcf-simbol") - locator resolved to <input type="te | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 139 | `core/test_lot13_firme2_ecrane.py::test_def_602_563_610_registrul_jurnal` | pica | pica | 1 | AssertionError: assert [] == ['Validează',... la validare'] Right contains 2 more items, first extra item: 'Validează' Use -v to get more diff browser = (<Brows | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 140 | `core/test_lot13_firme2_ecrane.py::test_def_605_raport_z` | pica | pica | 1 | AssertionError: assert ('Total la cot...să principală' == 'Total 11%' - Total 11% + Total la cota redusă principală) browser = (<Browser type=<BrowserType name= | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 141 | `core/test_lot13_infra_o_conexiune.py::test_nicio_functie_nu_tine_doua_conexiuni_in_afara_celor_permise` | pica | pica | 1 | AssertionError: C201: funcții care țin o conexiune și mai deschid una (o cerere lucrează pe O SINGURĂ conexiune — dă conexiunea ținută mai departe, sau închide- | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 142 | `core/test_lot13_migr_previzualizare.py::test_581_refuzurile_stau_in_pagina_deasupra_tabelului_nu_in_bara_de_jos` | pica | pica | 1 | AssertionError: gateazaPartial: refuzurile grupate pe motiv (624) assert 'listaRefuzuri(erori)' in 'function gateazaPartial(corp, butonId, erori, total, etichet | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 143 | `core/test_lot13_ops_dovezi.py::test_mutatiile_au_ancora_unica_si_testul_lor` | pica | pica | 1 | AssertionError: frontend_test/e2e/e2e_lot13_ops.py::test_def_601_mijlocul_fix_intra_in_registru_din_factura_primita assert 0 == 1 + where 0 = <built-in method c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 144 | `core/test_lot13_portal_p1_forme.py::test_mutatiile_au_ancora_o_data_si_testul_lor` | pica | pica | 1 | AssertionError: ['static/js/ecrane/firme.js: ancora apare de 0 ori'] assert (11 >= 11 and not ['static/js/ecrane/firme.js: ancora apare de 0 ori']) + where 11 = | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 145 | `core/test_lot13_portal_p3_ecrane.py::test_def_525_deschide_date_firma_din_refuz_duce_la_asociati` | pica | pica | 1 | AssertionError: ('asociati', False) assert ('asociati' == 'asociati' asociati and False) browser = (<Browser type=<BrowserType name=chromium executable_path=/ho | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 146 | `core/test_lot13_portal_p3_ecrane.py::test_def_525_dupa_salveaza_fereastra_ramane_unde_lucrai` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#df-salveaza") - locator resolved to <button id="d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 147 | `core/test_lot13_sal_alegeri.py::test_fiecare_lista_care_poarta_un_fapt_se_cere_la_salvare` | pica | pica | 1 | AssertionError: liste scurte ale salarizării (676) pe care salvarea nu le cere (`cereAlegerile`): ['firme.js:sn-functie_baza', 'firme.js:sn-scutit_contrib_minim | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 148 | `core/test_lot14_rulaje_refuz.py::test_695_d100_micro_pe_trimestrul_cu_luni_dinainte_de_preluare_se_refuza` | pica | pica | 1 | AssertionError: None assert None == 'import_solduri' + where None = RefuzGenerare('D100 pe T3/2026 nu se poate genera: perioada începe înainte de preluarea firm | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 149 | `core/test_lot14_stocuri_validat.py::test_stocul_validat_separa_ciorna_si_se_potriveste_cu_371` | pica | pica | 1 | AssertionError: [{'cont': '371', 'sold_contabil': '410.00', 'valoare_validata': '410.00', 'valoare_ciorna': '20.00', ...}] assert [{'cont': '37...'20.00', ...}] | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 150 | `core/test_lot15_e4.py::test_import_date_are_intrarea_audit_de_preluare_cu_butonul_ei` | pica | pica | 1 | assert None + where None = <function search at 0x753c2ab00b80>('titlu: "Audit de preluare".*deschideControlFirma', 'import { insereazaFragmentUnic } from "../ds | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 151 | `core/test_masti.py::test_nicio_masca_tacuta_peste_query` | pica | pica | 1 | AssertionError: masti TACUTE peste query (un query rupt -> zero randuri -> rezultat gol, valid): docs/dovezi/17_5_L22/J1/proba_j1_L22.py:99 -> fa handlerul sa S | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 152 | `core/test_mesaje_fara_camp_intern.py::test_niciun_mesaj_user_facing_cu_nume_intern_de_camp` | pica | pica | 1 | AssertionError: Mesaj(e) USER-FACING cu nume intern de câmp (snake_case). Contabilul vede eticheta umană, nu numele coloanei (Regula 14 pct.4). Înlocuiește cu e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 153 | `core/test_mesaje_valueerror_publicat.py::test_diacritice_clichet_per_fisier` | pica | pica | 1 | AssertionError: Mesaje publicate FARA diacritice, peste clichet (rescrie-le, nu ridica baseline-ul): - core/contracte_speciale.py: 2 mesaje fara diacritice (bas | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 154 | `core/test_module_nelegate.py::test_setul_nu_creste` | pica | pica | 1 | AssertionError: MODUL DE PRODUCTIE NOU, nelegat: ['core/proba_cluster_n1.py']. Ori primeste un apelant, ori intra in PIN cu motivul scris. assert not {'core/pro | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 155 | `core/test_p7_clasificare.py::test_D1_ANTI_VACUUM_universul_real_nu_e_gol_si_contine_un_item_cunoscut` | pica | pica | 1 | AssertionError: [V2, 13.09.2026] După V2 nu mai există NICIUN item D1: ancora de anti-vacuum s-a mutat de la «detectorul vede un item cunoscut» la «universul e  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 156 | `core/test_p7_criterii.py::test_cele_trei_detectoare_sunt_ZERO_si_raman` | pica | pica | 1 | assert 1 == 0 def test_cele_trei_detectoare_sunt_ZERO_si_raman(): n = C.numaratori() > assert n["D1_SQL_IN_RUTA"] == 0 E assert 1 == 0 core/test_p7_criterii.py: | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 157 | `core/test_p7_criterii.py::test_P7_e_INCHISA_si_planul_o_spune` | pica | pica | 1 | AssertionError: ['ruta nu contine SQL', 'use-case-ul detine tranzactia, nu ruta'] assert not ['ruta nu contine SQL', 'use-case-ul detine tranzactia, nu ruta'] d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 158 | `core/test_p7_criterii.py::test_use_case_ul_DETINE_tranzactia_si_asa_ramane` | pica | pica | 1 | AssertionError: 4 rute își deschid singure tranzacția, iar stratul HTTP n-are voie s-o dețină: ['avansuri_disponibile', 'eu_cod_operator', 'partener_din_evident | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 159 | `core/test_p7_straturi.py::test_cele_37_de_module_separate_chiar_nu_mai_au_SQL` | pica | pica | 1 | AssertionError: module care și-au recăpătat SQL-ul după ce l-au dat depozitului: [('core/control_fiscal_api.py', 1), ('core/control_incrucisat.py', 1), ('core/d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 160 | `core/test_p7_straturi.py::test_cifra_din_motiv_nu_imbatraneste_tacut` | pica | pica | 1 | AssertionError: registrul poarta cifre care nu mai sunt adevarate (cale, masura, scris, real): [('core/control_fiscal_api.py', '(\\d+) instructiuni SQL', 0, 1), | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 161 | `core/test_p7_straturi.py::test_D2_SE_APRINDE_pe_un_univers_sintetic` | pica | pica | 1 | AssertionError: D2 nu se mai aprinde nici pe un modul care CHIAR importă `db`: [Item(detector='D2_MOTOR_FISCAL_CU_DB', fisier='main.py', linie=37, simbol='from  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 162 | `core/test_p7_straturi.py::test_fiecare_modul_din_univers_are_un_strat_declarat` | pica | pica | 1 | AssertionError: module relevante fără strat declarat (adaugă-le în `core/straturi.py`): ['core/audit_statutar.py', 'core/avans_bancar.py', 'core/baza_cm.py', 'c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 163 | `core/test_p7_straturi.py::test_un_modul_NOU_in_univers_FARA_declaratie_pica` | pica | pica | 1 | AssertionError: assert {'core/audit_...acte.py', ...} == {'core/zt_mod...edeclarat.py'} Extra items in the left set: 'core/avans_bancar.py' 'core/consultanta_fi | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 164 | `core/test_p7_v1_citiri.py::test_READ_SQL_IN_HTTP_ROUTE_e_zero` | pica | pica | 1 | AssertionError: au reapărut citiri SQL în corpul rutelor: [('main.py', 7970, 'eu_cod_operator (app.get:7966)')] assert [Item(detecto...orpul rutei')] == [] Left | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 165 | `core/test_p7_v2_scrieri.py::test_D1_e_zero_pe_toate_clasele_si_UNKNOWN_ramane_zero` | pica | pica | 1 | AssertionError: assert {'READ': 1, '... 'UNKNOWN': 0} == {'READ': 0, '... 'UNKNOWN': 0} Omitting 3 identical items, use -vv to show Differing items: {'READ': 1} | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 166 | `core/test_p7_v2_scrieri.py::test_numarul_de_instructiuni_se_conserva` | pica | pica | 1 | assert 493 == 465 + where 493 = _apeluri_catre_repository() def test_numarul_de_instructiuni_se_conserva(): """257 de instrucțiuni SQL stăteau în rute înainte d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 167 | `core/test_parametri_umbriti.py::test_niciun_parametru_interior_nu_acopera_unul_exterior` | pica | pica | 1 | AssertionError: Parametri care acoperă parametrul funcției exterioare (corpul interior citește alt obiect decât crezi): static/js/ecrane/control_verdict.js:461  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 168 | `core/test_perimetru_firma_declarat.py::test_perimetrul_declarat_e_valid_si_complet` | pica | pica | 1 | AssertionError: tenant_006: tabele GOALE neclasificate: `avansuri_bancare_incasate`, `avansuri_numerar`, `cantitati_stornate_linii`, `contracte_speciale_persoan | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 169 | `core/test_periodicitate_declaratii.py::test_CALIBRARE_garda_selectorului_prinde` | pica | pica | 1 | Failed: DID NOT RAISE AssertionError per = 'semestrial' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x753c0b177c50> @pytest.mark.parametrize("per", | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 170 | `core/test_plural_dupa_numar.py::test_py_niciun_numar_cu_forma_scrisa_fix` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 171 | `core/test_poarta_citire_istorica.py::test_poarta_de_citire_are_exact_cei_13_apelanti_numiti` | pica | pica | 1 | AssertionError: poarta de citire-istorica are alti apelanti decat cei 13 declarati. in plus: ['_perimetru_firma', 'cabinet_balanta_parteneri', 'jurnal_storno_in | C516: 5 apelanți noi ai porții de citire (L2, K60, K63) fără decizia scrisă | deschis — decizia de produs a arhitectului | roșu: deschis |
| P1 | 172 | `core/test_poarta_citire_istorica.py::test_poarta_de_citire_e_ceruta_NUMAI_de_GET_uri` | pica | pica | 1 | AssertionError: poarta de CITIRE e ceruta de rute care nu sunt GET: {'_perimetru_firma': ['(nedecorata)'], 'rapoarte_firma': ['(nedecorata)']} assert not {'_per | C516: 5 apelanți noi ai porții de citire (L2, K60, K63) fără decizia scrisă | deschis — decizia de produs a arhitectului | roșu: deschis |
| P1 | 173 | `core/test_poarta_fara_slabire.py::test_niciun_test_slabit_ocolit_sau_sters_fata_de_intrarea_lotului` | pica | trece | 1 | AssertionError: excepții MOTIVATE fără abatere (scoate-le): ['scripts/githooks/poarta-suita::<colectare>'] assert not ['scripts/githooks/poarta-suita::<colectar | excepția MOTIVATE a comenzii 15.0 perimată în orice lot care nu atinge poarta-suita | reparat în C1 (core/test_poarta_fara_slabire.py) | roșu: deschis |
| P1 | 174 | `core/test_poarta_scurta.py::test_js_atins_nu_porneste_suita_ci_verificatorul_e2e_si_garzile_statice` | pica | pica | 1 | AssertionError: ['--doar=e2e_dialog_17_5_S6.py', '--doar=e2e_inregistrare_libera.py', '--doar=e2e_invitatii.py', '--doar=e2e_lot11_w2.py', '--doar=e2e_lot12_cx7 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 175 | `core/test_portal_ids.py::test_actele_din_registru_au_id` | pica | pica | 1 | AssertionError: acte citate de registru fără id de portal: ['OG 22/2025'] (scrise: Legea 227/2015 (Codul fiscal) \| Legea 141/2025 \| Legea 201/2025 \| Legea 296/2 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 176 | `core/test_pozitii_validate.py::test_fiecare_test_al_pozitiilor_are_mutatia_lui_si_randul_lui` | pica | pica | 1 | AssertionError: ancora mutației lui frontend_test/e2e/e2e_pozitii_validate.py::test_pozitie_f008_autentificarea_deschide_numai_firmele_contului nu e unică în st | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 177 | `core/test_pozitii_validate.py::test_plasa_portii_colecteaza_toate_fisierele_e2e` | pica | pica | 1 | AssertionError: frontend_test/e2e/conftest.py ignoră / deselectează teste (pytest_ignore_collect) assert not ['frontend_test/e2e/conftest.py ignoră / deselectea | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 178 | `core/test_pozitii_validate.py::test_suita_portii_colecteaza_testele_din_core` | pica | pica | 1 | AssertionError: conftest.py ignoră / deselectează teste (pytest_ignore_collect) conftest.py ignoră / deselectează teste (pytest_collection_modifyitems) conftest | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 179 | `core/test_predare_cifre.py::test_blocul_de_cifre_e_identic_cu_interogarea_de_ACUM` | pica | pica | 1 | AssertionError: blocul de cifre din PREDARE_LANT.md nu mai descrie baza, prima diferență la linia 9: doc: '\| **20** \| firme în portofoliu \|' acum: '\| **29** \| f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 180 | `core/test_predare_cifre.py::test_orice_test_care_creeaza_firme_readuce_contorul_de_scheme` | pica | pica | 1 | AssertionError: teste care creează o firmă și nu readuc `tenant_schema_seq` (cer fixtura `contor_schema_pastrat`): core/test_receptie_stergere_17_5_Z16.py::cree | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 181 | `core/test_provenienta.py::test_fiecare_fisier_isi_stie_clasa` | pica | pica | 1 | AssertionError: 2 fisiere de corpus fara clasa. Un fisier fara provenienta nu poate fi nici confirmat, nici acuzat - se poate schimba sub noi fara sa se aprinda | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 182 | `core/test_raspuns_citit.py::test_ecranul_citeste_din_raspunsul_scrierii_numai_ce_ruta_intoarce` | pica | pica | 1 | AssertionError: static/js/ecrane/firme.js:2637 POST /tenants/{}/salariati/{}/elemente citește `avertisment`, pe care ruta n-o întoarce static/js/ecrane/operatiu | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 183 | `core/test_reevaluare_registru.py::test_ANTI_VACUU_validarea_notei_CHEAMA_aplicarea` | pica | pica | 1 | AssertionError: `jurnal_valideaza` nu mai cheama `_aplica_reevaluarea` — cablul e taiat assert [] def test_ANTI_VACUU_validarea_notei_CHEAMA_aplicarea(): """Leg | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 184 | `core/test_refuz_tacut.py::test_citirile_mute_raman_declarate_nu_uitate` | pica | pica | 1 | AssertionError: citirile tăcute au crescut de la 95 la 121 — dacă e deliberat, urcă pragul cu motivul assert 121 <= (95 + 5) def test_citirile_mute_raman_declar | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 185 | `core/test_refuz_tacut.py::test_clichetul_de_scrieri_mute_nu_ramane_peste_realitate` | pica | pica | 1 | AssertionError: sunt doar 19 — coboară `_SCRIERI_MUTE` la 19 assert 19 == 16 def test_clichetul_de_scrieri_mute_nu_ramane_peste_realitate(): n = len(scan.masoar | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 186 | `core/test_refuz_tacut.py::test_scrierile_mute_nu_cresc` | pica | pica | 1 | AssertionError: scrieri NOI care pot refuza fără să spună motivul: 19 > 16 navigator.js:1212 ecrane/admin.js:231 ecrane/cabinet.js:742 ecrane/control_verdict.js | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 187 | `core/test_refuzuri.py::test_datoria_nu_creste_pe_niciun_fisier` | pica | pica | 1 | AssertionError: refuzuri fără temei ÎN CREȘTERE, în module care citează legea: core/common.py 16 -> 17 core/contracte_speciale.py 4 -> 11 core/facturi_api.py 29 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 188 | `core/test_refuzuri.py::test_un_fisier_NOU_porneste_de_la_zero` | pica | pica | 1 | AssertionError: fișier(e) care citează legea și refuză fără temei, neînregistrate: core/inchidere_lunara.py 2 core/jurnal_api.py 5 core/ong.py 3 core/registru_e | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 189 | `core/test_registru_17_5_CAT.py::test_nicio_fereastra_sau_actiune_fara_destinatie` | pica | pica | 1 | AssertionError: 10 referințe fără destinație. Primele exemple: ['asistenti.js\|_aiPlafon\|control\|#asi-ai-plafon-salveaza', 'asistenti.js\|_aiPlafon\|fereastra\|desc | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 190 | `core/test_registru_exceptii.py::test_datoria_reala_e_in_ACEEASI_unitate_ca_clichetul` | pica | pica | 1 | AssertionError: baseline-ul (13) și inventarul (128) nu mai sunt în aceeași unitate assert 13 == 128 + where 13 = sum(dict_values([1, 3, 1, 2, 1, 1, 1, 2, 1]))  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 191 | `core/test_regresii_17_5_Z2.py::test_AC818_audit3_numar_pe_traseu_id_si_coloana_inexistenta` | pica | pica | 1 | AssertionError: [{'traseu': 'rip_api', 'fisier': 'core/rip_api.py', 'linie': 545, 'motiv': 'SELECT * pe traseul cu proiecție explicită obligatorie (interogare d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 192 | `core/test_regresii_17_5_Z2.py::test_AC818_proiectii_explicit_nominale` | pica | pica | 1 | AssertionError: [{'traseu': 'rip_api', 'fisier': 'core/rip_api.py', 'linie': 545, 'motiv': 'SELECT * pe traseul cu proiecție explicită obligatorie (interogare d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 193 | `core/test_retest_0810_s6.py::test_pct13_lunile_lipsa_se_strang_in_intervale` | pica | pica | 1 | AssertionError: node:internal/errors:496 ErrorCaptureStackTrace(err); ^ Error [ERR_MODULE_NOT_FOUND]: Cannot find module '/tmp/pytest-of-costin/pytest-1074/pope | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 194 | `core/test_retest_0810_s6.py::test_pct16_validarea_si_generarea_spun_acelasi_lucru_despre_rezultat` | pica | pica | 1 | AssertionError: assert {'declaratie_genereaza'} == {'declaratie_...ie_valideaza'} Extra items in the right set: 'declaratie_valideaza' Use -v to get more diff d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 195 | `core/test_retest2.py::test_pct12_ciornele_proprii_se_vad` | pica | pica | 1 | AssertionError: static/js/ecrane/cabinet.js assert [] == ['/eu/ciorne'] Right contains one more item: '/eu/ciorne' Use -v to get more diff lume = 'efemer_retest | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 196 | `core/test_reverificare.py::test_ANTI_VACUU_si_distributia_pinata` | pica | pica | 1 | AssertionError: clasificarea s-a mutat: acum: {('MISCATOR', 'CALCULAT'): 12, ('MISCATOR', 'DEPUS'): 6, ('NECUNOSCUT', 'NECUNOSCUT'): 38, ('STABIL', 'CALCULAT'): | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 197 | `core/test_reverificare.py::test_nicio_valoare_nu_devine_verificata_MAI_RAR` | pica | pica | 1 | AssertionError: 4 valori DIN REGISTRU ar fi verificate MAI RAR decât azi: asta cere o decizie scrisă, nu un tabel. {'mai_strict': 18, 'mai_larg': 4, 'la_fel': 1 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 198 | `core/test_rosu_termen_depasit.py::test_detaliul_nu_coloreaza_rosu_decat_restantele` | pica | pica | 1 | AssertionError: esc=(s)=>String(s),focusFaraSalt=0;export {cate} from %22file:///tmp/pytest-of-costin/pytest-1074/popen-gw0/test_detaliul_nu_coloreaza_ros0/plur | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 199 | `core/test_rotunjire_fiscala.py::test_rotunjirea_in_toata_aplicatia_e_aritmetica_sau_motivata` | pica | pica | 1 | AssertionError: `round()` (la par) fără motiv: o sumă nouă se rotunjește cu `common._q()` (ROUND_HALF_UP); o sumă de valori cu bani sau un indicator se marcheaz | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 200 | `core/test_rute_fiscale_lot3b.py::test_A_DOUA_contare_a_aceleiasi_linii_se_REFUZA` | pica | pica | 1 | AssertionError: assert 400 == 200 + where 400 = <Response [400 Bad Request]>.status_code + where <Response [400 Bad Request]> = post(('/tenants/%d/banca/reconci | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 201 | `core/test_rute_fiscale_lot3b.py::test_LINIA_DE_EXTRAS_contata_ajunge_in_rulajul_bancii` | pica | pica | 1 | AssertionError: {"detail":"Alege clientul: pe contul 4111 analiticul se ține pe partener."} assert 400 == 200 + where 400 = <Response [400 Bad Request]>.status_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 202 | `core/test_schema_coloane.py::test_coloane_sql_exista_in_schema` | pica | pica | 1 | AssertionError: Coloane referite in SQL care NU exista in schema tenant: test_regresii_17_5_Z2.py: facturi.coloana_inexistenta_ac818 -> SELECT coloana_inexisten | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 203 | `core/test_stare_nota_salvata.py::test_niciun_mesaj_de_ecran_nu_afirma_ciorna_scris_de_mana` | pica | pica | 1 | AssertionError: ['firme.js:1365 el.value = v; // fără evenimente: precompletarea nu se salvează nici ca ciornă a formularului (lista...p.querySelector("#r-toggl | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 204 | `core/test_stare_proces.py::test_clichetul_de_actiune_nu_creste` | pica | pica | 1 | KeyError: ('core.asistent_ai_furnizor', '_IMPLICIT') inv = {'fisiere_in_proces': ['core/abonament.py', 'core/acces_suport.py', 'core/activitati_amef.py', 'core/ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 205 | `core/test_stare_proces.py::test_fiecare_nume_mutabil_e_clasificat` | pica | pica | 1 | AssertionError: stare noua in memoria procesului, neclasificata: ['core.asistent_ai_furnizor::_IMPLICIT', 'core.cautare::declaratii_admise', 'core.cautare::stra | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 206 | `core/test_stocuri_situatie.py::test_situatia_stocului_e_prima_si_formularele_la_cerere` | pica | pica | 1 | AssertionError: assert [['Pâine albă...'37,50', '—']] == [['Pâine albă...'37,50', ...]] At index 0 diff: ['Pâine albă', 'buc', '110', '2,00', '220,00', '—'] !=  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 207 | `core/test_supervizor.py::test_FARA_SUBIECT_nu_se_poate_citi_ca_VERIFICAT_SI_CURAT` | pica | pica | 1 | AssertionError: firmele fără subiect au căzut în alt contor — «0 constatări» ar deveni «am verificat 3 firme și sunt curate», ceea ce nimeni n-a verificat asser | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 208 | `core/test_supervizor.py::test_o_CERTA_ROSIE_cere_confirmare_iar_confirmarea_RAMANE_SCRISA` | pica | pica | 1 | TypeError: _cu_producatori.<locals>.<lambda>() takes 3 positional arguments but 4 were given monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b308df8 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 209 | `core/test_supervizor.py::test_o_confirmare_pe_ALTA_amprenta_nu_stinge_cererea` | pica | pica | 1 | TypeError: _cu_producatori.<locals>.<lambda>() takes 3 positional arguments but 4 were given monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b308eff | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 210 | `core/test_supervizor.py::test_o_EURISTICA_nu_cere_NIMIC_la_depunere` | pica | pica | 1 | TypeError: _cu_producatori.<locals>.<lambda>() takes 3 positional arguments but 4 were given monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b30834f | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 211 | `core/test_supervizor.py::test_o_firma_care_RIDICA_e_NUMITA_nu_tacuta` | pica | pica | 1 | AssertionError: assert 'exceptie' == 'axa_nu_a_rulat' - axa_nu_a_rulat + exceptie monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b308cd96ba0> def t | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 212 | `core/test_supervizor.py::test_TOATE_CELE_TREI_rezultate_apar_si_SUMA_lor_e_domeniul` | pica | pica | 1 | AssertionError: assert 'NEVERIFICAT' == 'CONSTATARI' - CONSTATARI + NEVERIFICAT monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7b308df8d190> def tes | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 213 | `core/test_tenant_stergere.py::test_niciun_orfan_NOU_dupa_ultima_stergere` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P1 | 214 | `core/test_text_afisat_limbaj.py::test_aplicatia_vorbeste_la_persoana_a_treia` | pica | pica | 1 | AssertionError: Text la persoana întâi (se scrie la persoana a treia: „nu se poate …”, „nu s-a putut …”): core/hotarare_dividende.py:180 «nu pot» <- 'Restituire | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 215 | `core/test_text_afisat_limbaj.py::test_cuvintele_singure_afisate_au_diacritice` | pica | pica | 1 | AssertionError: Cuvânt afișat fără diacritice: static/js/api.js:199 [optiune] dezactiveaza <- 'dezactiveaza' static/js/ecrane/emitere_ecran.js:1038 [ternar] ate | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 216 | `core/test_text_afisat_limbaj.py::test_datele_din_textul_afisat_trec_prin_data_ro` | pica | pica | 1 | AssertionError: Dată pusă în textul afișat fără `data_ro` (DS cap.4: ZZ.LL.AAAA): core/abonament.py:62 reper.isoformat() core/d112.py:1672 c['data_ro'] core/fac | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 217 | `core/test_text_afisat_limbaj.py::test_ecranele_fara_majuscule_de_accent` | pica | pica | 1 | AssertionError: Text de ecran cu majuscule de accent / diacritice lipsă: static/js/ecrane/audit_ecran.js:80 [text-html] ASPAAS <- 'Nr. în Registrul public ASPAA | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 218 | `core/test_text_afisat_limbaj.py::test_perioada_afisata_are_o_singura_forma` | pica | pica | 1 | AssertionError: Perioadă afișată în altă formă decât LL/AAAA sau T3/2026: core/registru_evidenta_fiscala.py:621 trimestrul %d <- 'trimestrul %d/%d (%s – %s): ca | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 219 | `core/test_text_afisat_limbaj.py::test_textul_afisat_e_limba_romana` | pica | pica | 1 | AssertionError: Text afișat contabilului în limbaj de programator / fără diacritice / cu majuscule: core/common.py:1299 [cod] forma_la_data <- 'sursa %s e o for | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 220 | `core/test_text_afisat_limbaj.py::test_textul_js_compus_din_bucati_fara_majuscule_de_accent` | pica | pica | 1 | AssertionError: Text JS cu majuscule de accent (accentul se pune prin formulare): static/js/ecrane/audit_ecran.js:60 ASPAAS <- 'Exercițiul \n \n Categoria entit | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 221 | `core/test_tichet_cresa.py::test_cresa_impozit_fara_cass` | pica | pica | 1 | AssertionError: assert (Decimal('430.00') - Decimal('377.00')) == Decimal('40.00') + where Decimal('40.00') = Decimal('40.00') def test_cresa_impozit_fara_cass( | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 222 | `core/test_tichet_cultural.py::test_cultural_impozit_fara_cass` | pica | pica | 1 | AssertionError: assert (Decimal('406.00') - Decimal('377.00')) == Decimal('20.00') + where Decimal('20.00') = Decimal('20.00') def test_cultural_impozit_fara_ca | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 223 | `core/test_tranzactii_clasificate.py::test_contabilitatea_inventarului_brut_se_inchide` | pica | pica | 1 | AssertionError: contabilitatea inventarului brut NU se închide: 7 + 531 + 4 = 542, dar CLASSIFIED=542 și RAW=588 assert 542 == 588 inventar = ([{'fel': 'fundal' | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 224 | `core/test_tranzactii_clasificate.py::test_fiecare_candidat_brut_are_verdict` | pica | pica | 1 | AssertionError: candidați bruți fără verdict: ['core/sinteza_zilnica.py::__main__ -> ruleaza()', 'POST /admin/sanatate/test-alerta', 'PUT /portal/acces-cont/ema | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 225 | `core/test_tranzactii_clasificate.py::test_fiecare_efect_din_tranzactie_e_judecat` | pica | pica | 1 | AssertionError: locuri cu efect extern înăuntrul unei tranzacții care scrie, fără verdict scris în core/p4_clasificare.EFECTE_EXTERNE: ['core/asistent_ai_furniz | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 226 | `core/test_tranzactii_clasificate.py::test_fiecare_verdict_poarta_regula_si_motiv` | pica | pica | 1 | AssertionError: verdicte incomplete: [('core/sinteza_zilnica.py::__main__ -> ruleaza()', 'fără verdict'), ('POST /admin/sanatate/test-alerta', 'fără verdict'),  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 227 | `core/test_tranzactii_clasificate.py::test_regulile_care_cer_judecata_nu_au_regula_de_clasa` | pica | pica | 1 | AssertionError: [('core/sinteza_zilnica.py::__main__ -> ruleaza()', 'cere judecată și n-o are'), ('POST /admin/sanatate/test-alerta', 'cere judecată și n-o are' | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 228 | `core/test_trasee.py::test_adnotarea_din_TRASEE_VERIFICARI_e_IDENTICA_cu_ce_masoara_instrumentul` | pica | pica | 1 | AssertionError: adnotări care nu mai spun ce măsoară instrumentul: 86 diferite, 0 lipsă. POST /declaratii/{tip}/valideaza POST /api/v1/firme/{tenant_id}/facturi | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 229 | `core/test_trasee.py::test_antetul_fiecarui_traseu_e_GENERAT_nu_scris` | pica | pica | 1 | AssertionError: antete de traseu care difera de ce genereaza instrumentul: T01: scris: *clasa MECANIC · 21 rute · 13 schimba date · 9 firme il pot exercita azi* | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 230 | `core/test_trasee.py::test_blocul_din_TRASEE_e_identic_cu_ce_genereaza_instrumentul` | pica | pica | 1 | AssertionError: blocul din TRASEE.md diferă de ce generează scan_trasee.py --md, prima diferență la linia 9 a blocului: doc: '**Clasa:** MECANIC · **rute:** 21  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 231 | `core/test_trasee.py::test_clichet_documente_predate_fara_rol` | pica | pica | 1 | AssertionError: au aparut rute care predau un document fara verificare de rol (clichet 8, acum 12): /favicon.ico /jurnal-actiuni/pdf /portal/bon /portal/bon/{bo | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 232 | `core/test_trasee.py::test_fiecare_pas_care_schimba_ceva_are_LOC_de_verificare` | pica | pica | 1 | AssertionError: pași care schimbă ceva și n-au loc de verificare în TRASEE_VERIFICARI.md (17): T01: POST /declaratii/d216/previzualizare · T04: POST /tenants/{t | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 233 | `core/test_trasee.py::test_fisierul_de_tabele_cunoscute_nu_imbatraneste` | pica | pica | 1 | AssertionError: tabele REALE, in care codul scrie, taiate de filtrul invechit: ['abonament_cabinet', 'acces_suport', 'ai_acorduri', 'ai_actori', 'ai_actori_isto | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 234 | `core/test_trasee.py::test_nicio_ruta_in_afara_inventarului` | pica | pica | 1 | AssertionError: rute care nu aparțin niciunui traseu și nici unei suprafețe declarate ne-documentare: [('POST', '/securitate/factor'), ('GET', '/tenants/{tenant | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 235 | `core/test_upsert_motivat.py::test_do_update_are_justificare` | pica | pica | 1 | AssertionError: INSERT ... ON CONFLICT DO UPDATE fara justificare '# upsert-ok: <motiv>' (suprascriere TACITA, Regula 4). Daca e un 'adauga' de utilizator, folo | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 236 | `core/test_val3_contracte.py::test_clasa_C5_nu_creste` | pica | pica | 1 | AssertionError: cai C5 in crestere: 4 > 0. Fiecare inseamna o conexiune din cele zece, tinuta pe toata durata unui apel extern. assert 4 <= 0 def test_clasa_C5_ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 237 | `core/test_valori_fiscale_js.py::test_tabelul_nu_e_gol_si_ancorele_traiesc` | pica | pica | 1 | AssertionError: ancora moarta: static/js/ecrane/firme.js / 'TVA 11%:' assert [] + where [] = _linii_cu('import { uuidLocal } from "../uuid_local.js?v=dddd90d4d5 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 238 | `core/test_valori_fiscale_js.py::test_valoarea_din_ecran_e_cea_din_registru` | pica,trece | pica,trece | 12 | AssertionError: ancora 'TVA 11%:' nu mai exista in static/js/ecrane/firme.js — tabelul a ramas in urma codului assert [] rel = 'static/js/ecrane/firme.js', anco | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 239 | `core/test_vector_camp_marcat.py::test_frontend_colecteaza_multi_camp` | pica | pica | 1 | AssertionError: vector nu mai colecteaza campurile lipsa (fail-fast) assert '_lipsa.push' in 'import { insereazaFragmentUnic } from "../ds_piese.js?v=4a0c9a5450 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 240 | `core/test_vigoare_articole_registru.py::test_fiecare_articol_din_registru_e_masurat_la_sursa` | pica | pica | 1 | AssertionError: articole pe care stau valori din registru, nemăsurate la sursă: [('OG 22/2025', '310'), ('OUG 54/2026', '60')]. Rulează `scripts/vigoare_articol | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P1 | 241 | `core/test_zero_base_declaratii.py::test_d100_pe_zero_refuza` | pica | pica | 1 | Failed: DID NOT RAISE ValueError sch = <connection object at 0x7b307cc834d0; dsn: 'user=iconta_test_user password=xxx dbname=iconta_test host=127.0.0.1 port=554 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 2 | `core/test_bon_cui_cumparator_17_5_P2.py::test_bonul_cu_codul_firmei_peste_100_euro_si_cel_vechi_isi_pastreaza_tva_cu_observatie` | pica | pica | 1 | core.erori.Conflict: Bonul pare deja înregistrat: bonul fără număr de la Magazin Test SRL din 02.11.2026, 60,50 lei, deja contat. Nu l-am contat, ca să nu se du | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 3 | `core/test_e2a_univers.py::test_ANTI_VACUU_universul_e_cel_real` | pica | pica | 1 | AssertionError: clasa de excludere MIGRARE_UNICA are 175 module — dacă crește necontrolat, universul se golește prin excludere assert 175 <= 164 + where 175 = l | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 4 | `core/test_fara_secrete_in_git.py::test_tiparele_de_secrete_dau_exact_lista_inchisa` | pica | pica | 1 | AssertionError: secrete posibile în fișiere urmărite, nedeclarate: core/proba_cluster_n1.py [PGPASSWORD] x1 core/proba_cluster_n1.py [SIR_CONEXIUNE_CU_PAROLA] x | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 5 | `core/test_lot10_c73_chei_unice.py::test_gardul_cheilor_unice` | pica | pica | 1 | AssertionError: scriere pe o cheie unică fără tratarea dublurii (refuza_dublura / reincearca_la_dublura / ON CONFLICT), deci 500 la dublură: [('core/jurnal_api. | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 6 | `core/test_lot12_scad_primita.py::test_def_477_tipul_furnizorului_necunoscut_se_cere` | pica | pica | 1 | KeyError: 'cod' conn = <connection object at 0x753c104cd010; dsn: 'user=iconta_test_user password=xxx dbname=iconta_test host=127.0.0.1 port=55432 options='-c l | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 7 | `core/test_lot13_firme2_ecrane.py::test_def_602_563_610_registrul_jurnal` | pica | pica | 1 | AssertionError: assert [] == ['Validează',... la validare'] Right contains 2 more items, first extra item: 'Validează' Use -v to get more diff browser = (<Brows | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 8 | `core/test_lot13_portal_p3_ecrane.py::test_def_525_deschide_date_firma_din_refuz_duce_la_asociati` | pica | pica | 1 | AssertionError: ('asociati', False) assert ('asociati' == 'asociati' asociati and False) browser = (<Browser type=<BrowserType name=chromium executable_path=/ho | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 9 | `core/test_lot13_portal_p3_ecrane.py::test_def_525_dupa_salveaza_fereastra_ramane_unde_lucrai` | pica | pica | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#df-salveaza") - locator resolved to <button id="d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 10 | `core/test_p7_uc.py::test_INLOCUIRILE_declarate_chiar_exista` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 11 | `core/test_p7_uc.py::test_NICIUN_APEL_nu_s_a_pierdut_pe_drum` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 12 | `core/test_p7_uc.py::test_perechile_cod_mesaj_sunt_NESCHIMBATE` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 13 | `core/test_p7_v2_scrieri.py::test_numarul_de_instructiuni_se_conserva` | pica | pica | 1 | assert 493 == 465 + where 493 = _apeluri_catre_repository() def test_numarul_de_instructiuni_se_conserva(): """257 de instrucțiuni SQL stăteau în rute înainte d | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 14 | `core/test_poarta_citire_istorica.py::test_poarta_de_citire_are_exact_cei_13_apelanti_numiti` | pica | pica | 1 | AssertionError: poarta de citire-istorica are alti apelanti decat cei 13 declarati. in plus: ['_perimetru_firma', 'cabinet_balanta_parteneri', 'jurnal_storno_in | C516: 5 apelanți noi ai porții de citire (L2, K60, K63) fără decizia scrisă | deschis — decizia de produs a arhitectului | roșu: deschis |
| P2 | 15 | `core/test_refuz_generator_422.py::test_refuzul_emiterii_nu_ajunge_la_contabil_ca_500` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 16 | `core/test_trasee.py::test_CALIBRARE_un_nume_umbrit_local_NU_mai_e_alias_de_modul` | trece | trece | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 17 | `frontend_test/e2e/e2e_bloc_a.py::test_def_28_stocuri_arata_situatia_si_fara_retete_la_comert` | pica | nerulat | 1 | AssertionError: ['Articol', 'UM', 'Cantitate', 'CMP (lei)', 'Valoare (lei)', 'În ciornă (lei)'] assert ['Articol', '...ciornă (lei)'] == ['Articol', '...aloare  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 18 | `frontend_test/e2e/e2e_bloc_a.py::test_def_29_fereastra_firmei_grupata_sub_titluri` | trece | nerulat | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 19 | `frontend_test/e2e/e2e_bonuri_17_5_K1.py::test_ac521_dublura_facturii_validate_se_opreste_la_certificare[b.22]` | pica | nerulat | 1 | playwright._impl._errors.TimeoutError: Locator.click: Timeout 30000ms exceeded. Call log: - waiting for locator(".fereastra-overlay:not(.fundal)").locator("#d-c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 20 | `frontend_test/e2e/e2e_lot11_a453.py::test_def_454_salariat_nou_toate_erorile_deodata_cnp_si_norma_obligatorii` | pica | nerulat | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#sn-salveaza") - locator resolved to <button id="s | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 21 | `frontend_test/e2e/e2e_lot12_firme2.py::test_def_c133_salariatul_scutit_cere_motivul_scutirii` | pica | nerulat | 1 | playwright._impl._errors.TimeoutError: Page.click: Timeout 30000ms exceeded. Call log: - waiting for locator("#sn-salveaza") - locator resolved to <button id="s | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 22 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.2-kpi_absent-1366x768]` | pica | nerulat | 1 | AssertionError: h.2 / kpi_absent / 1366x768: măsurat PICĂ, cerut TRECE; măsura: {"api": {"an": 2026, "luna": 12, "total_partial": false, "firme_indisponibile":  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 23 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.2-kpi_absent-603x590]` | pica | nerulat | 1 | AssertionError: h.2 / kpi_absent / 603x590: măsurat PICĂ, cerut TRECE; măsura: {"api": {"an": 2026, "luna": 12, "total_partial": false, "firme_indisponibile": [ | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 24 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.22-ancora_veche-tehnic]` | trece | nerulat | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 25 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.22-garda_ineficienta-tehnic]` | trece | nerulat | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 26 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.22-parametru_sarit-tehnic]` | trece | nerulat | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 27 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.22-trei_mutatii_native-tehnic]` | trece | nerulat | 1 |  | - | - | verde pe E și pe candidat |
| P2 | 28 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-catalog_multilinie-1366x768]` | pica | nerulat | 1 | AssertionError: h.5 / catalog_multilinie / 1366x768: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL — c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 29 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-catalog_multilinie-603x590]` | pica | nerulat | 1 | AssertionError: h.5 / catalog_multilinie / 603x590: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL — co | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 30 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-ferestre_si_grup-1366x768]` | pica | nerulat | 1 | AssertionError: h.5 / ferestre_si_grup / 1366x768: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL — cop | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 31 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-ferestre_si_grup-603x590]` | pica | nerulat | 1 | AssertionError: h.5 / ferestre_si_grup / 603x590: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL — copi | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 32 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-raspunsuri_paralele-1366x768]` | pica | nerulat | 1 | AssertionError: h.5 / raspunsuri_paralele / 1366x768: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL —  | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 33 | `frontend_test/e2e/e2e_lot17_5_f12.py::test_contract_f12[h.5-raspunsuri_paralele-603x590]` | pica | nerulat | 1 | AssertionError: h.5 / raspunsuri_paralele / 603x590: măsurat PICĂ, cerut TRECE; măsura: {"trasee": {"C1": {"titlu": {"antet": "← Cabinet Test Sesiunea B SRL — c | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 34 | `frontend_test/e2e/e2e_receptie_17_5_K54.py::test_ac543_suma_articolelor_o_singura_explicatie_si_fara_contare` | pica | nerulat | 1 | playwright._impl._errors.TimeoutError: Timeout 30000ms exceeded while waiting for event "response" browser = <Browser type=<BrowserType name=chromium executable | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 35 | `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC842_controlul_impozitului_inainte_de_blocare[fara_nota]` | eroare | nerulat | 1 | failed on setup with "KeyError: 'EMAIL_TEST'" browser = <Browser type=<BrowserType name=chromium executable_path=/home/costin/.cache/ms-playwright/chromium-1234 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 36 | `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC842_controlul_impozitului_inainte_de_blocare[nota_validata]` | eroare | nerulat | 1 | failed on setup with "KeyError: 'EMAIL_TEST'" browser = <Browser type=<BrowserType name=chromium executable_path=/home/costin/.cache/ms-playwright/chromium-1234 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 37 | `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC843_profit_fara_P23_manual` | eroare | nerulat | 1 | failed on setup with "KeyError: 'EMAIL_TEST'" browser = <Browser type=<BrowserType name=chromium executable_path=/home/costin/.cache/ms-playwright/chromium-1234 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |
| P2 | 38 | `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC844_contul_celor_doua_facturi_de_servicii` | eroare | nerulat | 1 | failed on setup with "KeyError: 'EMAIL_TEST'" browser = <Browser type=<BrowserType name=chromium executable_path=/home/costin/.cache/ms-playwright/chromium-1234 | de diagnosticat (mesajul pe rând) | deschis | roșu: deschis |

## Reuniunea exteriorului

```
{
 "E_noduri": 13043,
 "C_noduri": 12569,
 "E_picate": 386,
 "C_picate": 328,
 "inventar_rosii_E": 259,
 "inventar_verzi_E": 18,
 "inventar_nerulate_E": 0,
 "caderi_noi_E_in_afara_inventarului": 135,
 "caderi_noi_C_in_afara_inventarului": 96,
 "disparute_E_la_C": 3077,
 "aparute_la_C": 2603,
 "rosu_E_verde_C": 8,
 "verde_E_rosu_C": 0
}
```

### caderi_noi_E_in_afara_inventarului (135)

- `core/test_acoperire_vizuala.py::test_scan_proaspat`
- `core/test_coduri_validator.py::test_ANTI_VACUU_scanul_chiar_vede_citarile_si_jarurile`
- `core/test_coduri_validator.py::test_CLICHET_citarile_necorelate_nu_cresc`
- `core/test_declaratii_50.py::test_proba_e_proaspata`
- `core/test_duk_instalat.py::test_jarurile_instalate_sunt_cele_din_manifest`
- `core/test_duk_instalat.py::test_manifestul_acopera_toate_validatoarele_instalate`
- `core/test_email_html_rezultat.py::test_functia_unica_semnaleaza_esecul_cu_alerta_ceruta[refuza]`
- `core/test_facturare_job.py::test_limita_gratuita_nu_anunta`
- `core/test_facturare_job.py::test_limita_un_singur_anunt`
- `core/test_facturare_job.py::test_mesajele_de_scadenta`
- `core/test_facturare_job.py::test_pasul_cazut_nu_opreste`
- `core/test_facturare_job.py::test_platile_din_extras`
- `core/test_facturare_job.py::test_sfarsitul_gratuitatii`
- `core/test_facturare_job.py::test_ziua_unu_si_reluarea`
- `core/test_fara_secrete_in_git.py::test_nicio_valoare_din_iconta_in_fisierele_urmarite`
- `core/test_firma_rezumat.py::test_o_sursa_invalideaza_exact_aspectele_care_o_citesc[salariati]`
- `core/test_firma_rezumat.py::test_o_sursa_invalideaza_exact_aspectele_care_o_citesc[solduri_initiale]`
- `core/test_firma_rezumat.py::test_sursele_publice_sunt_urmarite`
- `core/test_heartbeat.py::test_fiecare_job_din_crontab_are_prag`
- `core/test_incape_ecran.py::test_masuratoarea_e_proaspata_si_la_ambele_rezolutii`
- `core/test_joburi_supravegheate.py::test_fiecare_job_de_fundal_din_SISTEM_are_prag`
- `core/test_jurnal_actiuni_17_5_L2.py::test_schema_dupa_migrare_e_completa_pe_baza_de_test`
- `core/test_lot10_c73_chei_unice.py::test_gardul_cheilor_unice_public`
- `core/test_p2_infrastructura.py::test_p2_worker_no_lock_leak_in_pool`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[asociati]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[parteneri]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[salariati]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[solduri]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[vector]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[asociati]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[mijloace_fixe]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[parteneri]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[plan_conturi]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[salariati]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[solduri]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[vector]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[asociati]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[mijloace_fixe]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[parteneri]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[plan_conturi]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[salariati]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[solduri]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[vector]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[asociati]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[mijloace_fixe]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[parteneri]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[salariati]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[solduri]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[vector]`
- `core/test_pagina_principala.py::test_proba_e_proaspata`
- `core/test_parametru_transmis.py::test_nicio_valoare_primita_nu_se_pierde_pe_drum`
- `core/test_poarta_lot.py::test_acelasi_sha_rosu_nu_se_reia`
- `core/test_poarta_lot.py::test_acelasi_sha_verde_nu_se_mai_ruleaza`
- `core/test_poarta_lot.py::test_arborele_murdar_e_refuzat`
- `core/test_poarta_lot.py::test_compus_fara_rulare_completa_rosie_e_refuzat[verdicte0]`
- `core/test_poarta_lot.py::test_compus_fara_rulare_completa_rosie_e_refuzat[verdicte1]`
- `core/test_poarta_lot.py::test_compus_refuzat_cand_cazutele_lui_x_nu_se_pot_numara`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[NOTE.txt-x\n-NOTE.txt \u2014 niciun test nu-l nume\u0219te]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[core/nou.py-Z = 1\n-core/nou.py \u2014 fisier Python adaugat]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[main.py-# atins\n-main.py \u2014 rutele sunt citite de scanere]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[scripts/e2e_poarta.py-# atins\n-plasa atins\u0103 integral]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_x_care_nu_e_stramos`
- `core/test_poarta_lot.py::test_compus_rosu_scrie_rosu_compus`
- `core/test_poarta_lot.py::test_compus_verde_reruleaza_cazutele_lui_x_plus_perimetrul_reparatiei`
- `core/test_poarta_lot.py::test_pe_main_e_refuzat`
- `core/test_poarta_lot.py::test_rularile_continua_pana_la_verde`
- `core/test_poarta_lot.py::test_verde_scrie_verdictul_commitului`
- `core/test_proba_fara_trimitere.py::test_mediul_probei_nu_are_cheile`
- `core/test_regresii_17_5_Z4.py::test_AC647_toate_expresiile_au_decizie_si_temei`
- `core/test_regresii_17_5_Z4.py::test_procedura_curata_doar_orfana_inainte_de_restaurare`
- `core/test_regresii_17_5_Z5.py::test_AC690_previzualizare_goala_cu_evidenta_si_sursa_lipsa`
- `core/test_regresii_17_5_Z5.py::test_AC928_clientii_text_si_imagine_jurnalizeaza_aceeasi_lucrare`
- `core/test_regresii_17_5_Z5.py::test_AC928_migrare_consum_si_revenire`
- `core/test_tenant_stergere.py::test_nicio_tabela_cu_tenant_id_neclasificata`
- `core/test_teste_decuplate.py::test_niciun_test_nu_depinde_de_firma_persistenta`
- `core/test_text_ecran.py::test_scanul_e_proaspat_fata_de_instrument`
- `core/test_text_ecran.py::test_scanul_e_proaspat_fata_de_ui`
- `core/test_verde_derivat.py::test_ANTI_VACUU_scanul_vede_cazul_derivat_corect`
- `core/test_verde_derivat.py::test_niciun_verdict_pozitiv_din_contoare_sau_fallback`
- `core/test_verificator_f11_17_5_F11.py::test_semnul_cu_id_gresit_pica`
- `frontend_test/e2e/e2e_bloc_a.py::test_def_203_cardurile_cabinetului_ordine_raporteaza_si_cifre`
- `frontend_test/e2e/e2e_bloc_a.py::test_def_8_asistentul_cu_poate_pregati_face_munca_zilnica`
- `frontend_test/e2e/e2e_bonuri_17_5_K1.py::test_ac519_poza_a4_de_1_7_mb_trece_prin_proxy[b.20]`
- `frontend_test/e2e/e2e_fundatie_17_5_F12.py::test_fundatie_17_5_F12`
- `frontend_test/e2e/e2e_lot12_firme2.py::test_def_143_nicio_fereastra_a_cabinetului_nu_deruleaza_lateral`
- `frontend_test/e2e/e2e_lot12_firme2.py::test_def_143_nicio_fereastra_a_firmei_nu_deruleaza_lateral_la_1366`
- `frontend_test/e2e/e2e_lot12_firme2.py::test_def_475_nirul_cu_doua_linii_ale_aceluiasi_articol_nou_face_un_singur_articol`
- `frontend_test/e2e/e2e_lot12_firme2.py::test_def_475_vechi_doua_articole_grau_dublate_se_unesc`
- `frontend_test/e2e/e2e_lot13_ops.py::test_def_532_sponsorizarea_duce_cheltuiala_in_d101`
- `frontend_test/e2e/e2e_lot13_ops.py::test_def_537_achizitia_intracomunitara_in_moneda_facturii`
- `frontend_test/e2e/e2e_lot13_ops.py::test_def_548_marja_si_aurul_ies_din_stoc_cu_clientul`
- `frontend_test/e2e/e2e_lot13_ops.py::test_def_552_importul_cere_dvi_si_furnizorul`
- `frontend_test/e2e/e2e_lot13_ops.py::test_def_601_mijlocul_fix_intra_in_registru_din_factura_primita`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC831_previzualizare_pe_un_iban`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC833_stornare_in_detaliul_notei_validate`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC834_detaliu_balanta[401-KL Furnizor B-420,00]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC834_detaliu_balanta[4551-KL Asociat B-200,00]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC837_martor_garda_serverului`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC837_preaviz_in_luna_blocata`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC838_martor_luna_817`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC838_preia_numai_trei_campuri`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC838_ultimul_contract_part_time_si_alt_brut`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC841_D100_lunar_dividende_PF`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC856_D112_noiembrie_DUK[angajat27]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC856_D112_noiembrie_DUK[angajat30]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC856_D112_noiembrie_DUK[cfp]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[data_goala-preluare09]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[data_goala-preluare10]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[tva_nov-preluare09]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[tva_nov-preluare10]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[tva_oct-preluare09]`
- `frontend_test/e2e/e2e_receptie_17_5_K60.py::test_AC866_datorate_si_inchidere_cu_zero_perioade[tva_oct-preluare10]`

### caderi_noi_C_in_afara_inventarului (96)

- `core/test_acoperire_vizuala.py::test_scan_proaspat`
- `core/test_coduri_validator.py::test_ANTI_VACUU_scanul_chiar_vede_citarile_si_jarurile`
- `core/test_coduri_validator.py::test_CLICHET_citarile_necorelate_nu_cresc`
- `core/test_declaratii_50.py::test_proba_e_proaspata`
- `core/test_duk_instalat.py::test_jarurile_instalate_sunt_cele_din_manifest`
- `core/test_duk_instalat.py::test_manifestul_acopera_toate_validatoarele_instalate`
- `core/test_email_html_rezultat.py::test_functia_unica_semnaleaza_esecul_cu_alerta_ceruta[refuza]`
- `core/test_fara_secrete_in_git.py::test_nicio_valoare_din_iconta_in_fisierele_urmarite`
- `core/test_firma_rezumat.py::test_o_sursa_invalideaza_exact_aspectele_care_o_citesc[salariati]`
- `core/test_firma_rezumat.py::test_o_sursa_invalideaza_exact_aspectele_care_o_citesc[solduri_initiale]`
- `core/test_firma_rezumat.py::test_sursele_publice_sunt_urmarite`
- `core/test_heartbeat.py::test_fiecare_job_din_crontab_are_prag`
- `core/test_incape_ecran.py::test_masuratoarea_e_proaspata_si_la_ambele_rezolutii`
- `core/test_joburi_supravegheate.py::test_fiecare_job_de_fundal_din_SISTEM_are_prag`
- `core/test_jurnal_actiuni_17_5_L2.py::test_schema_dupa_migrare_e_completa_pe_baza_de_test`
- `core/test_lot10_c73_chei_unice.py::test_gardul_cheilor_unice_public`
- `core/test_p2_infrastructura.py::test_p2_worker_no_lock_leak_in_pool`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[asociati]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[parteneri]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[salariati]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[solduri]`
- `core/test_p3_val_b.py::test_CURENT_gol_ramane_gol[vector]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_ERROR_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[asociati]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[mijloace_fixe]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[parteneri]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[plan_conturi]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[salariati]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[solduri]`
- `core/test_p3_val_b.py::test_INVALIDATED_nu_se_randeaza_ca_CURENT[vector]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_MISSING_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[asociati]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[mijloace_fixe]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[parteneri]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[plan_conturi]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[salariati]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[solduri]`
- `core/test_p3_val_b.py::test_NEVER_COMPUTED_nu_se_randeaza_ca_gol[vector]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[asociati]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[mijloace_fixe]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[parteneri]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[plan_conturi]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[salariati]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[solduri]`
- `core/test_p3_val_b.py::test_starile_sunt_DISTINCTE_intre_ele[vector]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[asociati]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[mijloace_fixe]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[parteneri]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[salariati]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[solduri]`
- `core/test_p3_val_b.py::test_sumarul_nu_topeste_necunoscutul_in_numitor[vector]`
- `core/test_pagina_principala.py::test_proba_e_proaspata`
- `core/test_parametru_transmis.py::test_nicio_valoare_primita_nu_se_pierde_pe_drum`
- `core/test_poarta_lot.py::test_acelasi_sha_rosu_nu_se_reia`
- `core/test_poarta_lot.py::test_acelasi_sha_verde_nu_se_mai_ruleaza`
- `core/test_poarta_lot.py::test_arborele_murdar_e_refuzat`
- `core/test_poarta_lot.py::test_compus_fara_rulare_completa_rosie_e_refuzat[verdicte0]`
- `core/test_poarta_lot.py::test_compus_fara_rulare_completa_rosie_e_refuzat[verdicte1]`
- `core/test_poarta_lot.py::test_compus_refuzat_cand_cazutele_lui_x_nu_se_pot_numara`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[NOTE.txt-x\n-NOTE.txt \u2014 niciun test nu-l nume\u0219te]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[core/nou.py-Z = 1\n-core/nou.py \u2014 fisier Python adaugat]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[main.py-# atins\n-main.py \u2014 rutele sunt citite de scanere]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_perimetru_nesigur[scripts/e2e_poarta.py-# atins\n-plasa atins\u0103 integral]`
- `core/test_poarta_lot.py::test_compus_refuzat_pe_x_care_nu_e_stramos`
- `core/test_poarta_lot.py::test_compus_rosu_scrie_rosu_compus`
- `core/test_poarta_lot.py::test_compus_verde_reruleaza_cazutele_lui_x_plus_perimetrul_reparatiei`
- `core/test_poarta_lot.py::test_pe_main_e_refuzat`
- `core/test_poarta_lot.py::test_rularile_continua_pana_la_verde`
- `core/test_poarta_lot.py::test_verde_scrie_verdictul_commitului`
- `core/test_proba_fara_trimitere.py::test_mediul_probei_nu_are_cheile`
- `core/test_regresii_17_5_Z4.py::test_AC647_toate_expresiile_au_decizie_si_temei`
- `core/test_regresii_17_5_Z4.py::test_procedura_curata_doar_orfana_inainte_de_restaurare`
- `core/test_regresii_17_5_Z5.py::test_AC690_previzualizare_goala_cu_evidenta_si_sursa_lipsa`
- `core/test_regresii_17_5_Z5.py::test_AC928_clientii_text_si_imagine_jurnalizeaza_aceeasi_lucrare`
- `core/test_regresii_17_5_Z5.py::test_AC928_migrare_consum_si_revenire`
- `core/test_tenant_stergere.py::test_nicio_tabela_cu_tenant_id_neclasificata`
- `core/test_teste_decuplate.py::test_niciun_test_nu_depinde_de_firma_persistenta`
- `core/test_text_ecran.py::test_scanul_e_proaspat_fata_de_instrument`
- `core/test_text_ecran.py::test_scanul_e_proaspat_fata_de_ui`
- `core/test_verde_derivat.py::test_ANTI_VACUU_scanul_vede_cazul_derivat_corect`
- `core/test_verde_derivat.py::test_niciun_verdict_pozitiv_din_contoare_sau_fallback`
- `core/test_verificator_f11_17_5_F11.py::test_semnul_cu_id_gresit_pica`

### rosu_E_verde_C (8)

- `core/test_facturare_job.py::test_limita_gratuita_nu_anunta`
- `core/test_facturare_job.py::test_limita_un_singur_anunt`
- `core/test_facturare_job.py::test_mesajele_de_scadenta`
- `core/test_facturare_job.py::test_pasul_cazut_nu_opreste`
- `core/test_facturare_job.py::test_platile_din_extras`
- `core/test_facturare_job.py::test_sfarsitul_gratuitatii`
- `core/test_facturare_job.py::test_ziua_unu_si_reluarea`
- `core/test_poarta_fara_slabire.py::test_niciun_test_slabit_ocolit_sau_sters_fata_de_intrarea_lotului`

### Nodurile dispărute / apărute E -> C2 (reconciliere)

```
dispărute E→C2 brute: 3077 | apărute brute: 2603
după normalizarea căii arborelui în parametri: dispărute 478 apărute 4
din dispărute: noduri e2e (rulate numai pe E, prin diagnostic): 478
dispărute core: []
apărute core: ['core/test_gazda_productie.py::test_niciun_fisier_de_verificare_nu_cere_alt_domeniu_al_nostru[<ARB>/core/test_contract_17_5_U758.py]', 'core/test_gazda_productie.py::test_niciun_fisier_de_verificare_nu_cere_alt_domeniu_al_nostru[<ARB>/scripts/garda_obligatii.py]', 'core/test_gazda_productie.py::test_niciun_fisier_de_verificare_nu_cere_alt_domeniu_al_nostru[<ARB>/scripts/garda_perechi.py]', 'core/test_gazda_productie.py::test_niciun_fisier_de_verificare_nu_cere_alt_domeniu_al_nostru[<ARB>/scripts/refolosire_baza.py]']
```

## P4 — rezumatul regenerării

```
{
 "regenerari_identice": true,
 "sha_1": "b7fa17cf96b88561546b17ee52d11568c7cdfdfd5f64bb9cc3f4efe7dec2a370",
 "sha_2": "b7fa17cf96b88561546b17ee52d11568c7cdfdfd5f64bb9cc3f4efe7dec2a370",
 "numitor": 73,
 "complete": 72,
 "partiale": [
  "OPANAF 394/2017"
 ],
 "neverificate": null,
 "pe_populatie": {
  "corpus propriu": 2,
  "import extern FiscalOS": 71
 }
}
```

## P12 — martorul

```
{
 "C": "513a2c37df30772a862affd3190cfc02f8f44132",
 "E": "bfa6059e4cdd17a02f81126596582041de34299a",
 "decizie": {
  "decizie": "nativ",
  "motive": [
   "dependența de DEFICIENTE.md, PREDARE_LANT.md, docs/dovezi/17_5_Z6/dupa/code/capturi/17_5_Z6_dupa_a.1_513a2c37.png, docs/dovezi/17_5_Z6/dupa/code/capturi/17_5_Z6_dupa_a.2_513a2c37.png, docs/dovezi/17_5_Z6/haiku_1/haiku/capturi/17_5_Z6_haiku_1_a.1_513a2c37.png, docs/dovezi/17_5_Z6/haiku_1/haiku/capturi/17_5_Z6_haiku_1_a.2_513a2c37.png, docs/dovezi/17_5_Z6/jurnal_verificare.csv nu se poate izola: nicio înregistrare a citirilor la poarta-sursă (inventar textual: 28 fișiere, ex. core/agenda.py, core/conftest.py, core/p4_clasificare.py) -> treapta e2e se reexecută întreagă",
   "identitatea «dump_sha256_inainte» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «dump_sha256_dupa» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «ordinea_sha256» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «profil_test» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «profil_r12» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «chromium» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «ceas» nu e înregistrată în dovada sursei: neidentificabilă",
   "identitatea «runner» nu e înregistrată în dovada sursei: neidentificabilă"
  ],
  "activ": false
 },
 "varianta_experimentala": {
  "noduri_refolosibile": 233,
  "noduri_native_junit": 233,
  "noduri_native_baza_json": 233,
  "comparatie_cu_junit_nativ": {
   "lipsa": [],
   "surplus": [],
   "duplicate_ref": [],
   "duplicate_nat": [],
   "stare": [
    "frontend_test/e2e/e2e_securitate_17_5_S8.py::test_banda_pana_numai_proprietar[1366-768-b.8]"
   ],
   "mesaje": [],
   "comune": 233
  },
  "comparatie_cu_baza_json": {
   "lipsa": [],
   "surplus": [],
   "duplicate_ref": [],
   "duplicate_nat": [],
   "stare": [
    "frontend_test/e2e/e2e_securitate_17_5_S8.py::test_banda_pana_numai_proprietar[1366-768-b.8]"
   ],
   "mesaje": [],
   "comune": 233
  },
  "sarite_ref": 0,
  "picate_ref": 0
 },
 "durate": {
  "total_ref_s": 2494.581,
  "total_nativ_s": 2559.96,
  "plasa_nativa_treapta_s": 2626.9
 },
 "caz_durata_istoric": {
  "modul": "frontend_test/e2e/e2e_pilot_luna.py",
  "noduri": 40,
  "suma": {
   "suma": 322.732,
   "rotunjit": 323
  },
  "nativ": {
   "suma": 360.659,
   "rotunjit": 361
  }
 },
 "praguri_automate_identic": true
}
```

## SHA-256 al dovezilor (~/dovezi_17_5_U758)

```
0a530959ef413e44c1866dddb11ac8468e46bdf78722e2f3c766efe91f0be349  raport_ciorna.md
112753dbdd3607fa67dd6a4f7a81b729c116139b98ada1f65e7d915cab909652  P1/C2_lansare.out
60464fddb07a67622537f427365ff09797ef6629bc3dc4c93cc23351a2a9166a  P1/E_lansare.out
dc3c3ad22d4d87126fad4ca3c11e90e84e59a193b3bec5bbedc1b67c64b26c63  P1/garzi_E_initial.out
af6fb59819b98a245b8ba456d3b6008d2ad3b7a0202567a4ed8c99da5a7c263d  P1/obligatii_E.json
305c2721c5c30802e0220b97155906f88931d39f73946eb4d558761a2fc4559b  P1/C2/exterior.log
90e3c3d2e39cd58fd87ee7abb685ae443374ca8f774bb0debdf6fcb932f203da  P1/C2/exterior.txt
98238449bcdcf0ba8c0645e912569b67ef434ab6615e19c0d8062e2a7adc18f1  P1/C2/exterior.xml
ed2f516542e996ae30f21c0888df1b10881c88d0aabf6393cf27c94e5f4304fa  P1/C2/nucleu_E.txt
de748aa44c887d257e831cf3f20bda71745330591bdace04cd03c6bbe3b349cd  P1/C2/restaurare.out
512fbccf32ff6dd097e409176b8dd1ea2026fb780895ee24789e8f29bee6c035  P1/C2/rezultat.txt
91608fd5c73a1fc59fe4acae2778d5dc28151242163b5cceb16c75db4f451778  P1/C2/toate.txt
d2fc571c3410c4f13ca940a671c9c2b16953904132bf32f59b6d4806a97fa268  P1/E/exterior.log
90e3c3d2e39cd58fd87ee7abb685ae443374ca8f774bb0debdf6fcb932f203da  P1/E/exterior.txt
403e7efc96ae967f74a9f13953e918968c4babffbccab27b3b69d2a5c8dcbc1d  P1/E/exterior.xml
ed2f516542e996ae30f21c0888df1b10881c88d0aabf6393cf27c94e5f4304fa  P1/E/nucleu_E.txt
fe73911194e294f39a527dad57052fda284f7cd428fe3c538f7c6ad3327fa8ad  P1/E/restaurare.out
001c1e6e10e102e1cf4625c514fb04042787255ab4a3ff7e436dccbe1bc46ebd  P1/E/rezultat.txt
f6e67e4f742c6c72a49c1308e6543ec35894c8f9ce37f14d200de5a62bae8cd8  P1/E/toate.txt
5c5cda25924615b4da237f1545f09f9a3e95e06791edaa0a3a705f264d285801  P1/E_infra_1/exterior.log
90e3c3d2e39cd58fd87ee7abb685ae443374ca8f774bb0debdf6fcb932f203da  P1/E_infra_1/exterior.txt
ed2f516542e996ae30f21c0888df1b10881c88d0aabf6393cf27c94e5f4304fa  P1/E_infra_1/nucleu_E.txt
fe73911194e294f39a527dad57052fda284f7cd428fe3c538f7c6ad3327fa8ad  P1/E_infra_1/restaurare.out
9ff32df9ae6f51beda994f8a6ebf5674a513d7e00b733e1f8859677006821579  P1/E_infra_1/rezultat.txt
f6e67e4f742c6c72a49c1308e6543ec35894c8f9ce37f14d200de5a62bae8cd8  P1/E_infra_1/toate.txt
7cd285aa738cdadabe405783c9d566613d103bc7577ab8242ab82727ee65769b  P1/tabel_C2/reconciliere_noduri.txt
8f83007cf6ecff50309f4179dc3ce0b3046e124f92c81b68671e448935117cb0  P1/tabel_C2/reuniune.json
96907276f0b3acb60027f5b5a84739a3763369674af7c3285388aa10029daabf  P1/tabel_C2/tabel_P1_P2.tsv
5d87f3c37dbeffe700138183eced9fe83dd33e9ce702286fac1920a50f8ce8dd  P1/tabel_E/reuniune.json
835ca1e43f9a1433d1555ce11d0b92e500786e6b8a03140facd5146884b61474  P1/tabel_E/tabel_P1_P2.tsv
5b9d9c5fa164a400809bb2d984196efdab0ba0b61a4911e694d3cfb71e955a88  P11/sonda.json
966a865b42877e7e57e8f41b6ce194f84cbca3ff0fa0b9f06e8c7955d7628aaa  P12/jurnal_independent.tsv
022d702f80f352316b77f01a1d8983cb1fecd73707bee61b92d033beebfce140  P12/martor/jurnal_oficial_copie.log
099ea150f854d5aa8873c1167882cb90b332557def7c6c87c09bff59156025a5  P12/martor/martor.json
6e00d5196e6dd73a7a9c512c07837975827faa4146c3952a099b40955d43d573  P12/martor/praguri_0.txt
6e00d5196e6dd73a7a9c512c07837975827faa4146c3952a099b40955d43d573  P12/martor/praguri_1.txt
3830e6e8e5f9084c2759288eac389839038d7245c0c03e741b3a6eff9c5ecf87  P12/selectie_E/SHA256SUMS
9bdb00e36e5d5325c98a4eb6c7833b5ea215f2f785bae495206e397c4a5b82b5  P12/selectie_E/colectie_nucleu.txt
be15cf6c6c33fb4164153843096c7ed939e85846d17ec9ab1854918352f5a6aa  P12/selectie_E/nucleu_ordine.txt
38d45de3f51c428a6ab303cf58bfe6cda925695335a63a622e16f2bd3d827e12  P12/selectie_E/plasa_16_2.manifest
494d8581eca2d8810a715d5a2b65421dda92d22386196c55997dd056723e7895  P12/selectie_E/proba_mediu.txt
840c737e4a3a6c794ce6adc6445f2cd125720816f2fd06502e44afd33700c630  P12/sursa_L/SHA256SUMS
6480fbcac1d4ef6b90dd295e16d3584e42d2136761c0fdb849609a264609c387  P12/sursa_L/lot_picate_17_5_Z6.json
d5103bd57ed0c42f8a25ce02a17dafdb6736e050338a05acab48bd3cdb5af955  P12/sursa_L/lot_stare_17_5_Z6.json
774626f0d540675d8d7022c5b04a624e2759bf2b5338e471e78cc2660071c253  P12/sursa_L/mtime.txt
4b2061d79f2ef9ca5f31fda0e6901f62e69ef88d039eb363849cfc6b8a2c30f1  P12/sursa_L/poarta_e2e.log
a96b1cb53617266f3e3e06e58c5d16d6f855711584967ce7b0e44eec65f1ce30  P12/sursa_L/poarta_e2e.xml
58306d1926f2c10bb1135b21ed211affc5654dbb3322fb70a9fa79af79a2475f  P12/sursa_L/poarta_proba_mediu.log
7d63751ebfe2cab4db7f11da356129cc6aedd5f3dcd4ab447316642f68452c98  P12/sursa_L/poarta_proba_mediu.xml
a7f29b769ecb9eb99c268a6e76ead6ac43c40012027af132d1f4a4a468b45ff7  P12/sursa_L/poarta_pytest.log
3e4ceda296b4aa00da094fe8414e605e4510f3f68c4f6a2db4bc05e7936d772f  P12/sursa_L/poarta_pytest.xml
7cc8c7ff7b25c54aaa51059024d11a05dc64228e509565858bcd812063aba078  P12/sursa_L/poarta_restaurare_e2e.log
af9570fd4a6d139b483e096c1aa9bb3261304d8dee3b170b486c8013eed5633c  P12/sursa_L/poarta_restaurare_pytest.log
73164f1b5b28dc2530c0212d91020398530c7cbb7c207122c7dbbcf3fcf3e383  P12/sursa_L/poarta_verificator.log
70eaa9e30c153be78e6895f65843893e46826d0c2d69e120744eaae66500ae74  P12/sursa_L/verdicte_C.txt
92abda25f009fcf48fa0a8d6e91c8627a9a53d7eb291537a947bafd2d0e959e2  P2/e2e_E.txt
24063575779e23a326141ece11a447edb81fe1868e9d13fbb92f2b14f7565f84  P2/mutatie_C436.txt
0400740bef023eaf152406a8f80f507a08f007dc26148080d5b356b78444a923  P2/E_F12/diagnostic.out
dc2c4485773706c888e994aff550d1d4b7f5a55ecc6216759e691aecc1d0460a  P2/E_F12/e2e.out
9f4af17af80e86094871df3f123733d2bf327affc2c92b8bb088dfe08de572d0  P2/E_F12/junit.xml
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_F12/opreste_dupa.out
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_F12/opreste_inainte.out
4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865  P2/E_F12/rc.txt
af9570fd4a6d139b483e096c1aa9bb3261304d8dee3b170b486c8013eed5633c  P2/E_F12/restaurare_dupa.out
7cc8c7ff7b25c54aaa51059024d11a05dc64228e509565858bcd812063aba078  P2/E_F12/restaurare_inainte.out
f0824c69b0267b68b445c03f550f530099851f1dd5ef59b03ee53da86c3e2d28  P2/E_F12/rulare.meta
875347f3bdfbe93598998eb8e34ee6ab9ecf2f89db156f8fca2179d9c4bbef77  P2/E_P2/diagnostic.out
6351447725185ef1d3c1f701f322fe580a769afefe8700b4c5a8722da861f3f1  P2/E_P2/e2e.out
4ba03235d974d736213cc0fa4f05bfdc5b7f23887b9b57726b29d1b19c5c03be  P2/E_P2/junit.xml
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_P2/opreste_dupa.out
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_P2/opreste_inainte.out
4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865  P2/E_P2/rc.txt
9e433d56b8c6b1172b86783df5582c5c4ebfcfcb97a1e5bdfe962d6352114bd0  P2/E_P2/restaurare_dupa.out
b33f698cff82ebc1f2a7c81b25fb97920f542d6238e5d38472587dde12ecd819  P2/E_P2/restaurare_inainte.out
c4b3d704e601107b12b9c1fddd6cf2dd5c33aab5a4d5e825745d884d4dd56aaa  P2/E_P2/rulare.meta
bd407a81578ff5154f18dd6323465d27bb8d42f375277a89f1f67bdaa2306591  P2/E_S8/diagnostic.out
06300adea6591e518ce459b359d295812a22ce745925cefdb4295c4b3704e49a  P2/E_S8/e2e.out
7225abdcaea36fa04609db3eec4e5d3688c09349d83d059c545d83b2d7bb718b  P2/E_S8/junit.xml
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_S8/opreste_dupa.out
6cfdc621e095a5cb18023370b9953f739f1abd379ddef9f88bfb99c0fbd3aa84  P2/E_S8/opreste_inainte.out
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  P2/E_S8/rc.txt
95e11c702ba38cc20eb15c9060f2c2a8d5d97be9ef5dbae7f4da9d89db33fe9b  P2/E_S8/restaurare_dupa.out
d33d16d3d9ad18e7934223e38828bea7d6e28a3b2c4b5dc75fea1d4132bf112a  P2/E_S8/restaurare_inainte.out
013c85d8a2895864c249b0cfd399414d2275b8476289ade8bdf012fcbf21f858  P2/E_S8/rulare.meta
926d5d08e81c70aa2491399e650b7b1c4e8685cca106806d90548bc7a62662e9  P2/manifeste/F12.manifest
722d34dd89b361c29084e12ea6772c23842c7e64d9a06b2b7bc5dd43aa2fd6f7  P2/manifeste/P2.manifest
75c9938a591e748ee55c64442b4180fbeb2b7c5d6c96a5b04b4cc3a307ab971e  P2/manifeste/S8.manifest
31a57c1ea91a0567b65253dbb59ca313869ccd6e7587b13bfbbc68b683716e03  P3/injectie.out
b1415da6ef4ceb939b4cfb112aa4afeaec495f5c8660c8250ea7e1f6c3faf34a  P3/plan.txt
e33c32680800769eaef05add8b0e48f1778d7de712e698ec64b5382a37cf7424  P3/0_martor/poarta_pytest.log
60ab9823bfc148ae822ff691c9678be2917d0f3eceed7365df61acd8c4a08fd6  P3/0_martor/poarta_pytest.xml
93af973d0d8b1e5a365ddfb29544d1799ebd3dd8332fc3749a3f5c1eda44821e  P3/0_martor/poarta_restaurare_pytest.log
fd7a55acda35aa07ab3b8ec64f1e892f7ed0104faae4c2352d07361bc3ad67b7  P3/0_martor/rezultat.json
fba43c7631cbe4da5cfa561aad90baccfc281d05ba20dc8007d14010e6db114e  P3/1_ruta/poarta_pytest.log
918c77e6e74a6f176f0c50d0960f6287c34081f4cc7ad7b9bde6210ac269b815  P3/1_ruta/poarta_pytest.xml
64bfa56b7c4ea70b7ad280124eba7758831ea4fbdaf78b9678db2bbf894f3d2b  P3/1_ruta/poarta_restaurare_pytest.log
28d501bf94ce6b95db64ba9da7c1d7cd9fbade9dd8a788b268e25b62f0cf2db4  P3/1_ruta/rezultat.json
da40c81cf7a101267b8df2d80d82063eccd024e9d476302ee6f07d53d2446687  P3/2_id/poarta_pytest.log
0371a39be8d9741a6b0a36e4ddd6f6f9464f8033dec2761da0ac144c614d4397  P3/2_id/poarta_pytest.xml
2718b9bc91e19aa6208059a50b370ed230943accdb8a8a554f705edfd756c495  P3/2_id/poarta_restaurare_pytest.log
73eedb8d354bd9dfb8fa9493a4e4af014ab765612ddac79d8a81a1866600b9c1  P3/2_id/rezultat.json
c0f2b449dda14ad53bc492bc6aa9ad65eee6f6a36a9e3af4e33d6cd101ea4a55  P3/3_live/poarta_pytest.log
3732b4e5bc734290db8d8fbe72764cab368292661762469216e84c07f9ed6441  P3/3_live/poarta_pytest.xml
d04f673d627c44bf21629dbeeacd76af12179b0142dfe88f6bc30bd0ef7ad54b  P3/3_live/poarta_restaurare_pytest.log
ff74159636341d50652c9647add989292a55aa94b6bb370346a13e37668f33e1  P3/3_live/rezultat.json
2db928e5928bf89d23f4d01e96e81a0b6d21aa15a19ca1093b3983d236d85569  P3/4_revenire/poarta_pytest.log
d10d1c3c1f70cb26fb2cd109f92756a549cc8907ccdd86703c7c553f8e0c9d40  P3/4_revenire/poarta_pytest.xml
f75d34897409c9bad3d392da324df90201624f272c63baa8f6f294ca2bb52c48  P3/4_revenire/poarta_restaurare_pytest.log
33b94d62e4afe89465d1ff15c019e8013367507107dc26d7aa5c1341ebaa817f  P3/4_revenire/rezultat.json
48c29a20223d7b4bb60cecaa6962a9f21468879137a29db4c2ee98309541f0c6  P4/E/acte_cu_anexe_nedeclarate.tsv
a0dfae96471ccd3bf5d732633dfc954b86fc2e0bd062f731fe684ea925caa314  P4/E/inventar_acte.tsv
3f5a0a1c4cf82954784c2f6f7142b244dee2f6177954f550fe7f47ff357d9a78  P4/E/rezumat.json
ee3284a0f0d39b9b4c44e6960f14129c63f59308f5900080c122d78cf1e013a2  P8/firme_dupa.txt
7988fb2319cb76424999fdfd431df3c3e0d99f7706ec4c6503c327e117eca2bb  P8/firme_pe_traseu_dupa.txt
05e64fbf1d79fb890aebb2ce1800f015c3b6d869fb029d8a50ba49ae21acb9ec  P8/json_inainte.sha
9de285b19d285f4d6a77772355683616bafc8f4e23d02172c4da27f59bb5bb81  P8/scan_dupa.txt
a561757b9688df2684e76d3110f9f57d55addd3ff53a0af93a19c2f54432d6a7  P8/scan_inainte_golit.txt
92dca24333b414ab4229c7a10e87ffce91d3abb0dab7a1522ab5eed5446c59e9  P8/sql_dupa_incarcare.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  P9/c416.err
93516bf3648e64e420b4a6414354e8da87bda0deee18656d2a724e88647119cb  P9/c416.json
c01a376549af0cb85954bcd114711e3de7e240eeca61b7d1cbdb0e566372423f  baza_nativa/baza.out
19b0cfc3925b77a4943ecb04f1726a1c91ae135e2c61d1616e4e6610e8700634  baza_nativa/poarta_e2e.log
5bfa0fb2eb6a5b426aae33b275b0c67031529ee179db00262d3e19c6bdd749ed  baza_nativa/poarta_e2e.xml
02361305372b66a3b1e9aff5a62672ce283726043157b193abaad4e21a5b085c  baza_nativa/poarta_proba_mediu.log
aa7b679ad1c1abf41b526db9708f719ebd23ce2c1d4feeaa71e0b01db92bbaa2  baza_nativa/poarta_proba_mediu.xml
c9130be2522186798e3869df0af772eb2b899278211f60dab322896888fcb92d  baza_nativa/poarta_pytest.log
f389c60716e30c2b2e2d0becda1186da6740255a581e5b38f5bee60b06ac66ff  baza_nativa/poarta_pytest.xml
1745615f06f764d27c82c770f75b902cef2fe2d197455e73b11a7531bcc2ff07  baza_nativa/poarta_restaurare_e2e.log
e0ec3059127d443da5424a25c3b93d45f029056147cdefb262c387a8774dc91b  baza_nativa/poarta_restaurare_pytest.log
73164f1b5b28dc2530c0212d91020398530c7cbb7c207122c7dbbcf3fcf3e383  baza_nativa/poarta_verificator.log
666769fc766f6599b93b2d652957b34e7770be79a49e8ab3c487e2798ed92556  baza_nativa/pornire.txt
48c22747cce3530ea2e3e0e80b10bda05a2511609860159777d33c4a3229868b  intrare/cron_asistent_ai.patch
85247d9fb1c9bdf627d4a14a68f4d0ebc3c67a102ff5cbfcbb4687d093ba7188  intrare/intrare.out
652e7c158d2c66ced256dfdaef6a076a2902af470c18a3116c3873a29bbfa413  intrare/lista_R11.txt
8aab3e329d3e9eff85a9d94855b820822152d4746aebc9932e66d6800dfa041c  poarta1/ora_lansare.txt
59caeb03ee630ca6b78e30a3a02d2aa53101aea580565569860c7a332492321d  poarta1/poarta.out
465e565adf8f105846ce370b20b22696c51e5f0493a7cb682f35f832bf67ab5a  poarta1/poarta_e2e.log
b38afa2da52cabf767b7d21e2704b99d490800d607a209dcaf097f029fb1f7bb  poarta1/poarta_e2e.xml
9f1830de971de27bf3344f8104f42ed39ba758c3557205cb667331c38388abe8  poarta1/poarta_proba_mediu.log
f55ad8cbf80efbf974b91999fb7a06bd9f3098d6442e30e6afd16799ec2c5236  poarta1/poarta_proba_mediu.xml
00c39e1d8e832a1cc5d7ed9cbf9b4e20a1795c2e4346ad312e807a8108876305  poarta1/poarta_pytest.log
d282f8d85cc2ccd774ceb515830925c9cbf779f81e6f5bcf9c678a3c8b1fb85f  poarta1/poarta_pytest.xml
64bfa56b7c4ea70b7ad280124eba7758831ea4fbdaf78b9678db2bbf894f3d2b  poarta1/poarta_restaurare_e2e.log
3d66da05c8024087f20f0bf174831d884700947c86d11404ea65f8dffb13f696  poarta1/poarta_restaurare_pytest.log
73164f1b5b28dc2530c0212d91020398530c7cbb7c207122c7dbbcf3fcf3e383  poarta1/poarta_verificator.log
a7118e0a1c30ba43c6f0776fa84cc3d1ca6cfa1e609e0d4a92887fccbba293e1  poarta2/ora_lansare.txt
a529779af7686f696f9b64d3f3ae948e77b68d12940875fa2aa6c9cf6be55b6b  poarta2/poarta.out
0611e20504904767690ec57cfed61592c1ed153f81cfd401f366004282094ba9  poarta2/poarta_e2e.log
134d43e3aabc6e80dad38c49b9010361a95e0aa71d275c6f15b3338035f4b171  poarta2/poarta_e2e.xml
09e3577b474b93bc12c9f8eecb719bde7d293ddfb42a1a4b91415b2d5ae78e06  poarta2/poarta_proba_mediu.log
2980a990d6c91044eec7ee0c9f10b77989ca899dab5373d35980189904405e93  poarta2/poarta_proba_mediu.xml
7f7b65cc9b9e5d08b65c2aa2d0af5e52b45b9c09695f6cc3e31e4f53ed383aad  poarta2/poarta_pytest.log
cdb0b1f0daac01bdf7ed25b1fbbf745818cb4248a5a51d5e39b31fc3006a863d  poarta2/poarta_pytest.xml
18d55aac89062c4b417683164182ec37ca3d80ec075b1f8c3d0efe869449f2ff  poarta2/poarta_restaurare_e2e.log
198ce465361338ed298c198eedda2f6d26b5a323b5b6a00f8fa02519b4bd8071  poarta2/poarta_restaurare_pytest.log
73164f1b5b28dc2530c0212d91020398530c7cbb7c207122c7dbbcf3fcf3e383  poarta2/poarta_verificator.log
9e8ed9c36f02cf429356faa0b4786011668228d6e53d709005d50197cb4e865f  registre/DECIZII.md
f1a47b898a43e99bd578716c1418a159cff2c62e8af4f149a6a52228a64d34df  registre/DEFICIENTE.md
11572fdc12166764f0596ca0406c716439cc817154cb231bf0bb9be594e173e4  registre/PREDARE_LANT.md
7d2f0ae8a90e2c99dbbfb923af021276e412f18542a8b0c8c7947b4a4b62b202  scripturi/intrare.py
cec298a1338ec08bf495f21a5bd18e2f7076f247d1b6e689c986abbba9cef7b5  scripturi/p12_martor.py
abcb599da31fbdb015d6f145a918d4f9aa938467862ff582134608eda1eb07cb  scripturi/p1_exterior.sh
c652ad4f8d6b52a7ff412dd0e753303226de1c4982af199a3a078585ff517a3f  scripturi/p1_tabel.py
239fb356d5e05c2d1fa1fc10ebdc665443756d71d07f3c1ae7433213aa460df1  scripturi/p2_e2e.sh
e7eb9a4f3e7a83d54d10b9348a5d429fe27161f24422489d7168390b09bdca8c  scripturi/p3_injectie.sh
f7da27300b5f434f560d817fd6655170f9367d6f24de7213a7706e8f4a823594  scripturi/p4_inventar.py
83b6217e946be8c3b491a3e07d2fdce2df52fa5e46c5d099f26316c7d12851ba  scripturi/p9_c416.py
760cd1ef50f518e39d7467ef306142f6f65161ba05a2e3af517560b191f64a08  scripturi/pg_privat.sh
213ab2b9864855729f8defda27ee1ce29c66333c1e646399b04e9abd2098e9f2  scripturi/registre.py
```
