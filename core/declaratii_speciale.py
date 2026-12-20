# -*- coding: utf-8 -*-
"""core/declaratii_speciale.py — cele 18 declarații speciale (AC436, contractul 17.5-D1, executat în lotul 17.5-K5).

Decizia lui Costin din 09.12.2026, ora 09:29 (contract_D1 pct. 1): cele 18 poziții din `declaratii_fara_ecran.tsv` primesc ecran, în același
ecran Declarații, într-un grup separat «Declarații speciale». Fiecare are deja `core/<cod>.py`, `POST /declaratii/<cod>` și
`POST /declaratii/<cod>/valideaza`; aici stă numai ce le trebuie ecranului comun:
  - «Pentru cine este» (prima propoziție din «Cine și când» a fișei) și întrebarea concretă «Firma este …?», cu răspuns «Da»/«Nu» fără
    răspuns pus din oficiu; răspunsul și perioada stau pe ciorna declarației (`ciorne_formular`, formularul `decl_<cod>`), fără câmp nou în
    Date firmă și fără migrare;
  - excluderea automată numai când profilul dovedește incompatibilitatea (forma de organizare: PFA) sau perioada o dovedește (obligația
    istorică inactivă, depunerea suspendată, regimul MOSS încheiat) — motivul «nu se datorează — …»;
  - câmpurile formularului comun (cheile generatorului, eticheta pentru contabil, ce se preia din Date firmă) și termenul legal afișat.

Temeiurile sunt cele din fișele contractului (anaf_surse/; copiile surselor D1 în anaf_surse/ au aceeași amprentă cu surse_D1/).
"""
import datetime as _dt

from core.pdf_util import data_ro as _data_ro
import calendar as _cal

#: Ce se preia din Date firmă (`repo_declaratii.antet_firma`) — cheia antetului; „adresa_completa” = adresa, localitatea și județul.
DIN_FIRMA = ("cui", "nume", "adresa", "adresa_completa", "caen", "telefon", "email", "iban", "banca",
             "declarant_nume", "declarant_prenume", "declarant_functie", "declarant_complet")


def _c(cheie, eticheta, tip="text", din=None, optiuni=None, oblig=True, ajutor=None):
    d = {"cheie": cheie, "eticheta": eticheta, "tip": tip, "obligatoriu": oblig}
    if din:
        d["din"] = din
    if optiuni:
        d["optiuni"] = [{"valoare": v, "eticheta": e} for v, e in optiuni]
    if ajutor:
        d["ajutor"] = ajutor
    return d


def _l(cheie, eticheta, campuri, subliste=(), singular="rând"):
    return {"cheie": cheie, "eticheta": eticheta, "campuri": list(campuri), "subliste": list(subliste), "singular": singular}


_DECLARANT_3 = [_c("nume_declar", "Nume declarant", din="declarant_nume"),
                _c("prenume_declar", "Prenume declarant", din="declarant_prenume"),
                _c("functie_declar", "Funcția declarantului", din="declarant_functie")]

#: Cele 18 fișe (contract_D1 pct. 4), în ordinea fișelor. `perioada` = unitatea perioadei formularului.
SPECIALE = {
    "d101g": {
        "titlu": "D101G — Impozitul pe profit al grupului fiscal",
        "pentru_cine": "persoana juridică responsabilă de grupul fiscal de impozit pe profit.",
        "intrebare": "Firma este persoana juridică responsabilă a unui grup fiscal de impozit pe profit?",
        "motiv_nu": "firma nu este responsabilă de un grup fiscal (un simplu membru depune numai D101)",
        "exclus_pfa": True,
        "temei": "Codul fiscal, art. 41, 42, 42⁹ alin. (4) și 45 alin. (21⁴); OUG 8/2026",
        "campuri": [_c("cui", "CUI responsabil", din="cui"), _c("nume", "Denumire responsabil", din="nume"),
                    _c("adresa", "Adresă", din="adresa_completa"), _c("caen", "Cod CAEN", din="caen"),
                    _c("declarant_nume", "Nume declarant", din="declarant_nume"),
                    _c("declarant_prenume", "Prenume declarant", din="declarant_prenume"),
                    _c("declarant_functie", "Funcția declarantului", din="declarant_functie"),
                    _c("P02", "Pierderi fiscale de recuperat din anii precedenți (lei)", "numar", oblig=False),
                    _c("P02a", "Pierderi recuperate în anul curent (lei)", "numar", oblig=False),
                    _c("P13", "Impozit declarat de grup prin D100 (lei)", "numar", oblig=False)],
        "liste": [_l("membri", "Rezultatele fiscale ale membrilor (din D101 ale lor)",
                     [_c("denumire", "Membru"), _c("cui", "CUI membru"),
                      _c("rezultat", "Rezultat fiscal (lei; pierdere cu minus)", "numar")], singular="membru")],
    },
    "d106": {
        "titlu": "D106 — Dividendele cuvenite acționarilor",
        "pentru_cine": "societatea sau compania din sfera OG 64/2001 care a aprobat repartizarea dividendelor.",
        "intrebare": "Firma este societate sau companie la care statul este acționar unic, majoritar ori deține controlul (OG 64/2001)?",
        "motiv_nu": "firma nu este în sfera OG 64/2001 (societate privată)",
        "exclus_pfa": True,
        "temei": "OG 64/2001; OPANAF 1292/2014, anexa 2",
        "campuri": [_c("data_hotarare", "Data hotărârii de repartizare (ZZ.LL.AAAA)", "data", oblig=False)],
        "liste": [_l("actionari", "Acționarii din hotărâre și din registrul acționarilor",
                     [_c("denumire", "Acționar"), _c("cif", "CIF acționar"), _c("cota", "Cotă de participare (%)", "numar"),
                      _c("dividend", "Dividend cuvenit (lei)", "numar")], singular="acționar")],
    },
    "d108": {
        "titlu": "D108 — Impozitul pe reprezentanță",
        "pentru_cine": "reprezentanța autorizată în România a unei persoane juridice străine.",
        "intrebare": "Firma este reprezentanța autorizată în România a unei persoane juridice străine?",
        "motiv_nu": "firma nu este reprezentanța unei persoane juridice străine (o filială românească nu depune D108)",
        "exclus_pfa": True,
        "temei": "Codul fiscal, art. 235–237",
        "campuri": [_c("cif", "CIF reprezentanță", din="cui"), _c("den", "Denumire", din="nume"),
                    _c("adresaS", "Domiciliu fiscal", din="adresa_completa"),
                    _c("nume", "Nume reprezentant legal", din="declarant_nume"),
                    _c("prenume", "Prenume reprezentant legal", din="declarant_prenume"),
                    _c("functie", "Funcția", din="declarant_functie"),
                    # [17.5-Z1, AC776] situația decide numai termenul (`termen_eveniment`); necompletată, termenul e al activității pe tot anul
                    _c("tip", "Situația", "alegere", optiuni=(("anual", "activitate tot anul"), ("infiintare", "înființare în cursul anului"),
                                                              ("desfiintare", "desființare în cursul anului")), oblig=False,
                       ajutor="Necompletată: activitate tot anul (termenul anual)."),
                    _c("datai", "Data înființării (ZZ.LL.AAAA)", "data", oblig=False),
                    _c("dataincetarii", "Data desființării (ZZ.LL.AAAA)", "data", oblig=False)],
        "liste": [],
    },
    "d119": {
        "titlu": "D119 — Declarația specială a BNR",
        "pentru_cine": "Banca Națională a României, pentru cota din veniturile nete.",
        "intrebare": "Firma este Banca Națională a României?",
        "motiv_nu": "declarantul nu este BNR",
        "exclus_pfa": True,
        "temei": "Legea 312/2004, art. 43 alin. (1)–(2)",
        "campuri": [_c("cif", "CIF", din="cui"), _c("den", "Denumire", din="nume"), _c("adresaS", "Adresa sediului", din="adresa_completa"),
                    _c("banca", "Banca", din="banca"), _c("Cont", "Cont (IBAN)", din="iban"),
                    _c("nume", "Nume semnatar", din="declarant_nume"), _c("prenume", "Prenume semnatar", din="declarant_prenume"),
                    _c("functie", "Funcția semnatarului", din="declarant_functie"),
                    _c("suma_dat", "Suma datorată (lei)", "numar"), _c("suma_ded", "Sume deduse (lei)", "numar")],
        "liste": [],
    },
    "d120": {
        "titlu": "D120 — Decontul anual de accize",
        "pentru_cine": "operatorul economic plătitor de accize.",
        "intrebare": "Firma este operator economic plătitor de accize (titlul VIII din Codul fiscal)?",
        "motiv_nu": "firma nu este plătitoare de accize",
        "exclus_pfa": False,
        "temei": "Codul fiscal, titlul VIII; OPANAF 1330/2024 modificat prin OPANAF 326/2026",
        "campuri": [_c("cif", "CIF", din="cui"), _c("den", "Denumire", din="nume"), _c("adresa", "Adresă", din="adresa_completa"),
                    _c("caen", "Cod CAEN", din="caen")] + _DECLARANT_3,
        "liste": [_l("accize", "Rândurile produsului din registrul de accize",
                     [_c("rand", "Rândul formularului (ex. R1_C3 = rândul 1, accize de plată)"), _c("valoare", "Suma (lei)", "numar")],
                     singular="rând")],
    },
    "d130": {
        "titlu": "D130 — Decontul impozitului la țițeiul din producția internă",
        "pentru_cine": "operatorul care datora impozitul la țițeiul din producția internă în anul istoric ales.",
        "intrebare": "Firma era operator plătitor al impozitului la țițeiul din producția internă în anul ales?",
        "motiv_nu": "firma nu este operatorul plătitor al impozitului la țiței (un cumpărător de carburanți nu depune D130)",
        "exclus_pfa": True,
        "temei": "Legea 571/2003, art. 215 și 219; OPANAF 1950/2012, anexa 10; Legea 227/2015, art. 502 alin. (1) pct. 1",
        "campuri": [_c("cui", "CIF", din="cui"), _c("denumire", "Denumire", din="nume")] + _DECLARANT_3 + [
                    _c("cantitate_titei", "Cantitatea de țiței livrată (tone)", "numar"),
                    _c("impozit_datorat", "Impozitul datorat din fișa de calcul (lei)", "numar")],
        "liste": [],
    },
    "d169": {
        "titlu": "D169 — Înregistrarea contractului de fiducie",
        "pentru_cine": "fiduciarul desemnat sau persoana cu poziție echivalentă supusă înregistrării în România.",
        "intrebare": "Firma este fiduciarul desemnat (sau are o poziție echivalentă) al unui contract de fiducie supus înregistrării în România?",
        "motiv_nu": "firma nu este fiduciar (simpla calitate de beneficiar nu obligă la D169)",
        "exclus_pfa": False,
        "temei": "Codul civil, art. 780; Legea 129/2019, art. 19; OPANAF 1193/2021 modificat prin OPANAF 2175/2025",
        "campuri": [_c("cif", "CIF fiduciar declarant", din="cui"), _c("nume", "Nume semnatar", din="declarant_complet"),
                    _c("functie", "Funcția semnatarului", din="declarant_functie"),
                    _c("nr_contract_I", "Numărul contractului de fiducie"), _c("data_contract_I", "Data contractului (ZZ.LL.AAAA)", "data"),
                    _c("data1_I", "Data de început a fiduciei (ZZ.LL.AAAA)", "data"),
                    _c("data2_I", "Data de sfârșit a fiduciei (ZZ.LL.AAAA)", "data", oblig=False),
                    _c("scop_fiducie", "Scopul fiduciei")],
        "liste": [_l("fiduciari", "Fiduciari", [_c("den_F", "Denumire"), _c("cif_F", "CIF"), _c("localit_F", "Localitate"),
                                               _c("adresa_F", "Adresă")], singular="fiduciar"),
                  _l("constituitori", "Constituitori", [_c("den_Ct", "Nume / denumire"), _c("cif_Ct", "CNP / CIF"),
                                                       _c("judet_Ct", "Cod județ", "numar"), _c("localit_Ct", "Localitate"),
                                                       _c("adresa_Ct", "Adresă")], singular="constituitor"),
                  _l("beneficiari", "Beneficiari", [_c("den_B1", "Nume / denumire"), _c("cif_B1", "CNP / CIF"),
                                                   _c("judet_B1", "Cod județ", "numar"), _c("localit_B1", "Localitate"),
                                                   _c("adresa_B1", "Adresă")], singular="beneficiar"),
                  _l("beneficiari_reali", "Beneficiari reali", [_c("den_B", "Nume"), _c("cif_B", "CNP"),
                                                               _c("data_nasterii_B", "Data nașterii (ZZ.LL.AAAA)", "data"),
                                                               _c("actId_B", "Act de identitate"), _c("adresa_B", "Adresă"),
                                                               _c("mod_control_B", "Modul de control"), _c("natura", "Natura interesului"),
                                                               _c("calitati", "Calitățile de beneficiar real (1–4, separate prin virgulă)")],
                     singular="beneficiar real")],
    },
    "d169n": {
        "titlu": "D169N — Neconcordanțe privind beneficiarul real al fiduciei",
        "pentru_cine": "autoritatea sau entitatea raportoare care a constatat o neconcordanță privind beneficiarul real al unei fiducii.",
        "intrebare": "Firma este entitate raportoare (Legea 129/2019) care a constatat o neconcordanță privind beneficiarul real al unei fiducii?",
        "motiv_nu": "nu există neconcordanță constatată",
        "exclus_pfa": True,
        "temei": "Legea 129/2019, art. 19; OPANAF 2175/2025, anexa 6",
        "campuri": [_c("den_E", "Denumirea entității raportoare", din="nume"), _c("cif", "CIF", din="cui"),
                    _c("judet_E", "Cod județ", "numar"), _c("sector_E", "Sector (numai București)", oblig=False),
                    _c("localit_E", "Localitate"), _c("adresa_E", "Adresă", din="adresa"),
                    _c("codp_E", "Cod poștal", oblig=False), _c("tel_E", "Telefon", din="telefon", oblig=False),
                    _c("email_E", "E-mail", din="email", oblig=False),
                    _c("nume", "Nume semnatar", din="declarant_complet"), _c("functie", "Funcția semnatarului", din="declarant_functie"),
                    _c("den_R", "Reprezentantul legal"), _c("calit_R", "Calitatea reprezentantului"),
                    _c("den_F", "Fiduciarul"), _c("cif_F", "CIF fiduciar"), _c("judet_F", "Cod județ fiduciar", "numar"),
                    _c("sector_F", "Sector fiduciar (numai București)", oblig=False), _c("localit_F", "Localitate fiduciar"),
                    _c("adresa_F", "Adresă fiduciar"), _c("nr_contract", "Numărul contractului"),
                    _c("data_contract", "Data contractului (ZZ.LL.AAAA)", "data")],
        "liste": [_l("beneficiari", "Beneficiarii reali cu neconcordanțe",
                     [_c("den_B", "Nume"), _c("cif_B", "CNP / NIF"), _c("data_nasterii_B", "Data nașterii (ZZ.LL.AAAA)", "data"),
                      _c("actId_B", "Act de identitate"), _c("stat_cetatenie_B", "Cetățenie (cod țară)"),
                      _c("stat_resedinta_B", "Statul de rezidență (cod țară, dacă nu e România)", oblig=False), _c("adresa_B", "Adresă"),
                      _c("mod_control_B", "Modul de control"), _c("natura", "Natura controlului"),
                      _c("calitati", "Calitățile de beneficiar real (1–4, separate prin virgulă)"),
                      _c("mentiuni", "Diferența constatată față de registru")], singular="beneficiar real")],
    },
    "d213": {
        "titlu": "D213 — Vânzarea pachetului de control al unei societăți cu terenuri agricole în extravilan",
        "pentru_cine": "vânzătorul pachetului de control al societății cu terenuri agricole eligibile din extravilan.",
        "intrebare": "Firma a vândut pachetul de control (peste 50%) al unei societăți cu terenuri agricole eligibile din extravilan?",
        "motiv_nu": "firma nu este vânzătorul unui pachet de control eligibil",
        "exclus_pfa": False,
        "temei": "Legea 17/2014, art. 4²; OPANAF 216/2023, anexa 1",
        "campuri": [_c("cif_c", "CNP / CUI vânzător", din="cui"), _c("nume_c", "Nume / denumire vânzător", din="nume"),
                    _c("adresa_c", "Adresă", din="adresa_completa"), _c("nume_d", "Nume semnatar", din="declarant_complet"),
                    _c("functie_d", "Funcția semnatarului", din="declarant_functie"),
                    _c("act_instrainare", "Actul de înstrăinare"), _c("data_act", "Data actului (ZZ.LL.AAAA)", "data"),
                    _c("procent_pachet", "Procentul cesionat (%)", "numar", oblig=False),
                    _c("procent_terenuri", "Ponderea terenurilor eligibile în active (%)", "numar", oblig=False),
                    _c("data_dobandire", "Data dobândirii terenurilor (ZZ.LL.AAAA)", "data", oblig=False)],
        "liste": [_l("terenuri", "Diferențele pe UAT (din studiile aplicabile)",
                     [_c("judet", "Cod județ", "numar"), _c("cif_uat", "CIF UAT"), _c("uat", "Cod UAT", "numar"),
                      _c("valoare", "Diferența valorii (lei)", "numar")], singular="UAT")],
    },
    "d214": {
        "titlu": "D214 — Cererea de stabilire a impozitului după hotărârea judecătorească",
        "pentru_cine": "vânzătorul eligibil care solicită stabilirea impozitului după transfer prin hotărâre judecătorească.",
        "intrebare": "Firma a transferat un teren agricol din extravilan sau un pachet de control eligibil printr-o hotărâre judecătorească care ține loc de contract?",
        "motiv_nu": "nu există un transfer prin hotărâre judecătorească",
        "exclus_pfa": False,
        "temei": "Legea 17/2014, art. 4²; Ordinul 396/2022/883/2023, art. 5; OPANAF 216/2023, anexa 2",
        "campuri": [_c("cif_c", "CNP / CUI solicitant", din="cui"), _c("nume_c", "Nume / denumire solicitant", din="nume"),
                    _c("adresa_c", "Adresă", din="adresa_completa"),
                    _c("optiuneInstrainare", "Obiectul transferului", "alegere",
                       optiuni=(("1", "teren agricol din extravilan"), ("2", "pachet de control"))),
                    _c("actInstrainare", "Numărul hotărârii"), _c("dataAct", "Data hotărârii definitive (ZZ.LL.AAAA)", "data"),
                    _c("data_primire", "Data primirii documentației de organul competent (ZZ.LL.AAAA)", "data", oblig=False),
                    _c("data_cerere", "Data cererii (ZZ.LL.AAAA)", "data", oblig=False),
                    _c("numeD", "Nume semnatar", din="declarant_complet"), _c("functieD", "Calitatea semnatarului", din="declarant_functie")],
        "liste": [],
    },
    "d393": {
        "titlu": "D393 — Bilete pentru transportul rutier internațional de persoane",
        "pentru_cine": "transportatorul înregistrat în scopuri de TVA, pentru bilete internaționale cu plecare din România în perioada activă.",
        "intrebare": "Firma prestează transport rutier internațional de persoane cu bilete cu plecare din România?",
        "motiv_nu": "firma nu prestează transport rutier internațional de persoane",
        "exclus_pfa": False,
        "temei": "OPANAF 522/2016; Codul fiscal, art. 324 alin. (6); OUG 115/2023, art. LXII",
        "campuri": [_c("cif", "CUI operator", din="cui"), _c("nume1", "Denumire operator", din="nume"),
                    _c("adresa1", "Adresă", din="adresa_completa"),
                    _c("nume_declarant", "Nume declarant", din="declarant_nume"),
                    _c("prenume_declarant", "Prenume declarant", din="declarant_prenume"),
                    _c("functia_declarant", "Funcția declarantului", din="declarant_functie"),
                    _c("venituri_bilete", "Total din registrul biletelor cu plecare din România (lei)", "numar",
                       ajutor="Numai biletele cu plecare din România; contul de venituri poate cuprinde și alte rute.")],
        "liste": [],
    },
    "d395": {
        "titlu": "D395 — Trimiteri poștale contra ramburs și fluxuri extracomunitare",
        "pentru_cine": "furnizorul autorizat de servicii poștale supus raportării.",
        "intrebare": "Firma este furnizor autorizat de servicii poștale?",
        "motiv_nu": "firma nu este furnizor autorizat de servicii poștale (un magazin care doar expediază prin curier nu depune D395)",
        "exclus_pfa": True,
        "temei": "OPANAF 1644/2022 modificat prin OPANAF 164/2026, instrucțiuni pct. 1 și 3.2",
        "campuri": [_c("cif", "CIF furnizor", din="cui"), _c("den", "Denumire", din="nume"), _c("adresa", "Adresă", din="adresa_completa"),
                    _c("telefon", "Telefon", din="telefon"), _c("mail", "E-mail", din="email"),
                    _c("cifR", "CIF reprezentant"), _c("denR", "Denumire reprezentant"), _c("adresaR", "Adresă reprezentant"),
                    _c("telefonR", "Telefon reprezentant"), _c("mailR", "E-mail reprezentant"),
                    _c("declarant", "Nume semnatar", din="declarant_complet"), _c("functie", "Funcția semnatarului", din="declarant_functie")],
        "liste": [_l("trimiteri", "Trimiterile contra ramburs (din evidența poștală)",
                     [_c("nr_doc", "AWB"), _c("data_doc", "Data (ZZ.LL.AAAA)", "data"), _c("val_ramb", "Suma ramburs (lei)", "numar"),
                      _c("den_expeditor", "Expeditor"), _c("cif_expeditor", "CIF expeditor"), _c("jud_preluare", "Cod județ preluare", "numar"),
                      _c("adresa_preluare", "Adresa preluării"), _c("iban", "Contul care primește suma"),
                      _c("den_destinatar", "Destinatar")], singular="trimitere")],
    },
    "d397": {
        "titlu": "D397 — Activități de transport alternativ prin platforme digitale",
        "pentru_cine": "operatorul platformei digitale avizate pentru transport alternativ.",
        "intrebare": "Firma este operatorul unei platforme digitale avizate pentru transport alternativ?",
        "motiv_nu": "firma nu este operator de platformă digitală (un șofer sau un transportator afiliat nu depune D397)",
        "exclus_pfa": True,
        "temei": "OUG 49/2019, art. 2 lit. j); OPANAF 382/2025, anexa 2",
        "campuri": [_c("den", "Denumire operator platformă", din="nume"), _c("cif", "CIF", din="cui"),
                    _c("adresa", "Adresă", din="adresa_completa"), _c("numeIntocmit", "Întocmit de", din="declarant_complet"),
                    _c("functiaIntocmit", "Funcția", din="declarant_functie")],
        "liste": [_l("operatori", "Operatorii de transport afiliați",
                     [_c("den_O", "Operator"), _c("cif_O", "CIF operator"), _c("data_accept", "Data afilierii (ZZ.LL.AAAA)", "data")],
                     subliste=[_l("auto", "Autoturismele și conducătorii",
                                  [_c("nr_auto", "Nr. înmatriculare"), _c("data_acceptA", "Data acceptării autoturismului (ZZ.LL.AAAA)", "data"),
                                   _c("nr_km", "Kilometri", "numar"), _c("durata", "Durata (ore)", "numar"),
                                   _c("venituri", "Venituri (lei)", "numar"), _c("sume_n", "Din care numerar (lei)", "numar"),
                                   _c("nume", "Conducător auto"), _c("cnp", "CNP conducător"),
                                   _c("data_accept_CA", "Data acceptării conducătorului (ZZ.LL.AAAA)", "data"),
                                   _c("statut", "Statut (1–4)")], singular="autoturism")],
                     singular="operator")],
    },
    "d399": {
        "titlu": "D399 — Declarația specială de TVA din vechiul regim MOSS",
        "pentru_cine": "prestatorul înscris în vechiul regim MOSS cu România ca stat de identificare.",
        "intrebare": "Firma era înscrisă în regimul special MOSS cu România ca stat de identificare în perioada aleasă?",
        "motiv_nu": "firma nu era înscrisă în regimul MOSS",
        "exclus_pfa": False,
        "temei": "Codul fiscal, art. 314 și 315 în forma perioadei; normele de trecere de la MOSS la OSS/IOSS (OUG 59/2021)",
        "campuri": [_c("moss_voes", "Regimul", "alegere", optiuni=(("RO", "regimul UE (MOSS)"), ("EU", "regimul non-UE"))),
                    _c("vat_id_num", "Codul de TVA pentru regimul special", din="cui"), _c("name", "Denumire", din="nume"),
                    _c("address", "Adresă", din="adresa_completa"), _c("family_name", "Nume semnatar", din="declarant_nume"),
                    _c("first_name", "Prenume semnatar", din="declarant_prenume"), _c("title", "Funcția", din="declarant_functie")],
        "liste": [_l("prestari", "Prestările pe statul de consum (bază în EUR)",
                     [_c("mscon_state", "Statul de consum (cod)"), _c("vat_rate_type", "Tipul cotei", "alegere",
                                                                      optiuni=(("0", "standard"), ("1", "redusă"))),
                      _c("vat_rate", "Cota (%)", "numar"), _c("taxable_amount", "Baza (EUR)", "numar")], singular="prestare")],
    },
    "d401": {
        "titlu": "D401 — Imobile din România deținute de rezidenții altor state UE",
        "pentru_cine": "organul fiscal local care raportează proprietățile din România ale rezidenților celorlalte state UE.",
        "intrebare": "Firma este organ fiscal local?",
        "motiv_nu": "declarantul nu este organ fiscal local",
        "exclus_pfa": True,
        "temei": "Ordinul comun 4031/2067/2015 modificat prin 1016/3824/2017",
        "campuri": [_c("cif", "CIF", din="cui"), _c("den_primarie", "Denumirea organului fiscal local", din="nume"),
                    _c("judet_primarie", "Cod județ", "numar"), _c("localitate_primarie", "Localitate"),
                    _c("adresa_primarie", "Adresă", din="adresa")] + _DECLARANT_3,
        "liste": [_l("detinatori", "Deținătorii rezidenți în alte state UE",
                     [_c("den_detinator", "Nume"), _c("tip_detinator", "Tip (1 = persoană fizică)", "numar"),
                      _c("stat_detinator", "Statul de rezidență (cod)"), _c("nationalitate", "Cetățenia (cod)"),
                      _c("data_nasterii", "Data nașterii (ZZ.LL.AAAA)", "data"), _c("localitate_sr", "Localitatea rezidenței"),
                      _c("strada_sr", "Strada"), _c("nr_sr", "Nr.")],
                     subliste=[_l("proprietati", "Imobilele deținute",
                                  [_c("tip_proprietate", "Tip (1 = clădire)", "numar"), _c("data_d", "Data dobândirii (ZZ.LL.AAAA)", "data"),
                                   _c("act_nr_d", "Actul dobândirii"), _c("act_emitent_d", "Emitentul actului"),
                                   _c("mod_d", "Modul dobândirii (cod)", "numar"),
                                   _c("data_i", "Data înstrăinării (ZZ.LL.AAAA)", "data", oblig=False),
                                   _c("act_nr_i", "Actul înstrăinării", oblig=False), _c("act_emitent_i", "Emitentul actului de înstrăinare", oblig=False),
                                   _c("mod_i", "Modul înstrăinării (cod)", "numar", oblig=False), _c("judet_prop", "Cod județ"),
                                   _c("localitate_prop", "Localitate"), _c("strada_prop", "Strada"), _c("nr_prop", "Nr."),
                                   _c("suprafata_cladire", "Suprafața (mp)", "numar"), _c("destinatie_cladire", "Destinația (cod)"),
                                   _c("val1", "Valoarea", "numar"), _c("moneda1", "Moneda"),
                                   _c("tip_unic_coprop", "Proprietar unic = 1", "numar"), _c("cota_proprietar", "Cota (%)", "numar")],
                                  singular="imobil")],
                     singular="deținător")],
    },
    "d402": {
        "titlu": "D402 — Salarii și remunerații ale rezidenților altor state UE",
        "pentru_cine": "plătitorul român al veniturilor salariale ori asimilate raportabile pentru rezidenții altor state UE.",
        "intrebare": "Firma a plătit venituri salariale sau asimilate (inclusiv remunerații ale administratorilor) unor rezidenți fiscali ai altor state UE?",
        "motiv_nu": "firma nu a plătit venituri salariale rezidenților altor state UE",
        "exclus_pfa": False,
        "temei": "OMFP 2727/2015, instrucțiunile D402",
        "campuri": [_c("cif", "CIF plătitor", din="cui"), _c("den_p", "Denumire", din="nume"), _c("adresa_p", "Adresă", din="adresa_completa"),
                    _c("tip_p", "Tip plătitor (cod)", "numar"), _c("forma_jurid_p", "Forma juridică (cod)", "numar")] + _DECLARANT_3,
        "liste": [_l("beneficiari", "Beneficiarii rezidenți în alte state UE",
                     [_c("nume", "Nume"), _c("stat_r", "Statul de rezidență (cod)"), _c("localitate_r", "Localitatea rezidenței"),
                      _c("cif_rom", "CNP / NIF"), _c("calitate_b", "Calitatea (cod)", "numar"), _c("tip_adr", "Tip adresă (cod)", "numar"),
                      _c("categ_b", "Categoria (cod)", "numar"), _c("impozit_venit", "Impozit reținut (lei)", "numar")],
                     subliste=[_l("venituri", "Veniturile",
                                  [_c("tip_venit", "Tip venit (cod)", "numar"), _c("da_nu", "Rezidență dovedită: 1 = da, 2 = nu", "numar"),
                                   _c("data_i", "Data (ZZ.LL.AAAA)", "data"), _c("per_venit", "Perioada (cod)", "numar"),
                                   _c("regim_fisc", "Regimul fiscal (cod)", "numar"), _c("suma_venit", "Suma", "numar"),
                                   _c("moneda_venit", "Moneda")], singular="venit")],
                     singular="beneficiar")],
    },
    "d403": {
        "titlu": "D403 — Asigurări de viață contractate de rezidenți ai altor state UE",
        "pentru_cine": "asigurătorul care raportează polițe de viață contractate în România de rezidenți ai altor state UE.",
        "intrebare": "Firma este asigurător care raportează polițe de viață ale rezidenților altor state UE?",
        "motiv_nu": "firma nu este asigurător",
        "exclus_pfa": True,
        "temei": "OMFP 2727/2015, instrucțiunile D403",
        "campuri": [_c("cif", "CIF", din="cui"), _c("den_rap", "Denumire", din="nume"), _c("judet_rap", "Cod județ"),
                    _c("localitate_rap", "Localitate"), _c("adresa_rap", "Adresă", din="adresa"), _c("tara_rap", "Țara (cod)"),
                    _c("forma_juridica", "Forma juridică (cod)"), _c("tip_adresa1", "Tip adresă (cod)", "numar"),
                    _c("sediu_dn1", "Sediu (cod)", "numar")] + _DECLARANT_3,
        "liste": [_l("polite", "Polițele de viață",
                     [_c("id_polita", "Numărul poliței"), _c("tip_polita", "Tip poliță (cod)", "numar"),
                      _c("trat_fisc_polita", "Tratament fiscal (cod)", "numar"), _c("tip_benef_polita", "Tip beneficiar (cod)", "numar")],
                     subliste=[_l("persoane", "Persoanele poliței",
                                  [_c("id_pers", "Id"), _c("calit_pers", "Calitatea (cod)", "numar"), _c("tip_pers", "Tip (cod)", "numar"),
                                   _c("den_pers", "Nume / denumire"), _c("stat_sr", "Statul de rezidență (cod)"),
                                   _c("localitate_sr", "Localitate"), _c("tip_pj", "Tip PJ (cod)", "numar"), _c("sediu_dn2", "Sediu (cod)", "numar"),
                                   _c("tip_ben_plat_contr", "Tip (cod)", "numar"), _c("unic_mm", "Unic = 1", "numar"),
                                   _c("cota_parte", "Cota (%)", "numar"), _c("stare_ben", "Stare (cod)", "numar")], singular="persoană"),
                               _l("evenimente", "Evenimentele din registru",
                                  [_c("id_eveniment", "Id"), _c("tip_ev", "Tip (cod)", "numar"), _c("periodicitate", "Periodicitate (cod)", "numar"),
                                   _c("regim_ev", "Regim (cod)", "numar"), _c("mod_imp1", "Mod impozitare 1 (cod)", "numar"),
                                   _c("mod_imp2", "Mod impozitare 2 (cod)", "numar")], singular="eveniment")],
                     singular="poliță")],
    },
    "d407": {
        "titlu": "D407 — Asigurări de viață și alte produse financiare ale persoanelor fizice rezidente",
        "pentru_cine": "entitatea din sfera ASF obligată să raporteze asigurări de viață sau alte produse financiare ale persoanelor fizice rezidente.",
        "intrebare": "Firma este entitate raportoare din sfera ASF (OPANAF 7158/2024, art. 1 alin. (2))?",
        "motiv_nu": "firma nu este entitate raportoare (deținerea de instrumente în nume propriu nu o face raportor)",
        "exclus_pfa": True,
        "temei": "Codul de procedură fiscală, art. 61²; OPANAF 7158/2024, art. 1, 2 și 7",
        "campuri": [_c("tip_doc", "Ce raportezi", "alegere", optiuni=(("1", "polițe de asigurare de viață (tipDoc 1)"),
                                                                     ("2", "alte produse financiare (tipDoc 2)"))),
                    _c("cif", "CIF", din="cui"), _c("den", "Denumire", din="nume"), _c("adresa", "Adresă", din="adresa"),
                    _c("localitate", "Localitate"), _c("judet", "Cod județ", "numar"), _c("tara_rap", "Țara (cod)"),
                    _c("forma_j", "Forma juridică"), _c("nume", "Nume semnatar", din="declarant_complet"),
                    _c("functia", "Funcția", din="declarant_functie")],
        "liste": [_l("persoane", "Deținătorii rezidenți și instrumentele (tipDoc 2)",
                     [_c("den_d", "Deținător"), _c("cif_d", "CNP"), _c("adresa_d", "Adresă"), _c("isin", "ISIN"), _c("simbol", "Simbol"),
                      _c("cantitatea", "Cantitatea", "numar"), _c("tip_instrument", "Tip instrument (cod)", "numar"),
                      _c("den_emitent", "Emitent")], singular="deținere"),
                  _l("polite", "Polițele eligibile (tipDoc 1)",
                     [_c("nr_polita", "Numărul poliței"), _c("nr_contract", "Numărul contractului"),
                      _c("status_polita", "Status (1 sau 2)", "numar"), _c("den_c", "Contractant"), _c("cif_c", "CNP contractant")],
                     subliste=[_l("beneficiari", "Beneficiarii", [_c("den_benef", "Beneficiar"), _c("cif_benef", "CNP")],
                                  singular="beneficiar")],
                     singular="poliță")],
    },
}

CODURI = tuple(SPECIALE)

#: [17.5-Z1, AC776] Listele fără de care generatorul nu produce declarația (măsurat pe martorii DUK ai celor 18 fișe, golind pe rând fiecare
#: listă: generatorul refuză „cel puțin un …”); `cand` = lista se cere numai la valoarea dată a unui câmp (D407: persoanele, la tipDoc 2).
#: Formularul (`declaratii.js::randeazaFormularSpecial`) ține «Generează» inactiv cât lipsește un rând, cu motivul în limba contabilului.
LISTE_CERUTE = {
    "d106": {"actionari": None},
    "d169": {"fiduciari": None, "constituitori": None, "beneficiari": None, "beneficiari_reali": None},
    "d169n": {"beneficiari": None},
    "d213": {"terenuri": None},
    "d395": {"trimiteri": None},
    "d397": {"operatori": None},
    "d401": {"detinatori": None},
    "d402": {"beneficiari": None},
    "d403": {"polite": None},
    "d407": {"persoane": ("tip_doc", "2")},
}
for _cod, _liste in LISTE_CERUTE.items():
    for _l in SPECIALE[_cod]["liste"]:
        if _l["cheie"] in _liste:
            _l["minim"] = 1
            if _liste[_l["cheie"]]:
                _l["cand"] = {"camp": _liste[_l["cheie"]][0], "valoare": _liste[_l["cheie"]][1]}


def periodicitate(cod):
    from core import declaratii_api as _d
    return _d.periodicitate(cod)


def _ultima_zi(an, luna):
    return _dt.date(an, luna, _cal.monthrange(an, luna)[1])


def _luna_urm(an, luna, zi):
    a, l = (an + 1, 1) if luna == 12 else (an, luna + 1)
    return _dt.date(a, l, min(zi, _cal.monthrange(a, l)[1]))


def _plus_luni(d, n):
    a, l = divmod(d.month - 1 + n, 12)
    an, luna = d.year + a, l + 1
    return _dt.date(an, luna, min(d.day, _cal.monthrange(an, luna)[1]))


def _data(v):
    s = str(v or "").strip()
    for f in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(s, f).date()
        except ValueError:
            continue
    return None


def _zi_lucratoare(d):
    """Termenul care cade într-o zi nelucrătoare (sâmbătă, duminică) se mută pe prima zi lucrătoare (Codul de procedură fiscală, art. 181
    alin. (4)). Sărbătorile legale nu sunt în corpus; se mută numai sâmbăta și duminica."""
    while d.weekday() >= 5:
        d += _dt.timedelta(days=1)
    return d


#: Perioadele în care formularul nu se datorează, dovedit de lege (fișele 06, 11, 14): (de la «AAAA-LL», până la «AAAA-LL», motivul). Aceeași
#: listă o citește ecranul (`pentru_ecran`), deci selectorul și generarea spun același motiv.
PERIOADE_INACTIVE = {
    "d130": (("2016-01", "2100-12", "nu se datorează — obligația istorică nu este activă pentru anul ales (Legea 571/2003, abrogată prin "
                                     "Legea 227/2015, art. 502 alin. (1) pct. 1)"),),
    "d393": (("2023-01", "2026-12", "nu se datorează — depunerea este suspendată până la 31.12.2026 (OUG 115/2023, art. LXII)"),),
    "d399": (("2021-07", "2100-12", "nu se datorează — perioada selectată este ulterioară regimului MOSS; din 01.07.2021 se depune D398 "
                                     "(OSS/IOSS)"),),
}


def eligibilitate(cod, an, luna=None, tip_firma=None):
    """Motivul «nu se datorează — …» dovedit de profil (forma) sau de perioadă; None = se cere răspunsul contabilului."""
    f = SPECIALE.get(cod)
    if not f:
        return None
    if f.get("exclus_pfa") and str(tip_firma or "").lower() in ("pfa", "pfi", "ii", "if"):
        return "nu se datorează — %s nu se depune de o persoană fizică autorizată: o depune %s" % (cod.upper(), f["pentru_cine"].rstrip("."))
    if not an:
        return None
    lp = "%04d-%02d" % (int(an), int(luna or 12))
    for de_la, pana_la, motiv in PERIOADE_INACTIVE.get(cod, ()):
        if de_la <= lp <= pana_la:
            return motiv
    return None


def termen(cod, an, luna=None, manual=None):
    """(data, text) — termenul legal de depunere al perioadei (sau al evenimentului din formular); None dacă depinde de o dată necompletată."""
    m = manual or {}
    an = int(an)
    luna = int(luna or 12)
    if cod in ("d119", "d395"):
        d = _luna_urm(an, luna, 25)
    elif cod == "d397":
        a, l = (an + 1, 1) if luna == 12 else (an, luna + 1)
        d = _ultima_zi(a, l)
    elif cod == "d101g":
        d = _dt.date(an + 1, 6, 25)
    elif cod == "d106":
        dh = _data(m.get("data_hotarare"))
        if not dh:
            return None
        d = _luna_urm(dh.year, dh.month, 25)
    elif cod == "d108":
        t = str(m.get("tip") or "anual")
        if t == "infiintare" and _data(m.get("datai")):
            d = _data(m.get("datai")) + _dt.timedelta(days=30)
        elif t == "desfiintare" and _data(m.get("dataincetarii")):
            d = _data(m.get("dataincetarii")) + _dt.timedelta(days=30)
        else:
            d = _ultima_zi(an, 2)
    elif cod in ("d120",):
        d = _dt.date(an + 1, 4, 30)
    elif cod == "d130":
        d = _dt.date(an + 1, 4, 30)
    elif cod == "d169":
        da = _data(m.get("data_contract_I"))
        if not da:
            return None
        d = _plus_luni(da, 1)
    elif cod == "d213":
        da = _data(m.get("data_act"))
        if not da:
            return None
        d = da + _dt.timedelta(days=10)
    elif cod == "d214":
        dp = _data(m.get("data_primire"))
        if not dp:
            return None
        d = dp + _dt.timedelta(days=60)
        return (d, "cererea se poate formula după %s (60 de zile de la primirea documentației, fără decizia organului competent)"
                % _data_ro(d))
    elif cod == "d393":
        d = _dt.date(an + 1, 2, 25)
    elif cod == "d399":
        q = (luna - 1) // 3 + 1
        d = _ultima_zi(an, q * 3) + _dt.timedelta(days=20)
    elif cod == "d401":
        d = _dt.date(an + 1, 4, 10)
    elif cod in ("d402", "d403"):
        d = _ultima_zi(an + 1, 2)
    elif cod == "d407":
        d = _luna_urm(an, 6 if luna <= 6 else 12, 25)
    elif cod == "d169n":
        return None
    else:
        return None
    d = _zi_lucratoare(d)
    return (d, "termen de depunere %s" % _data_ro(d))


def pregateste_manual(cod, manual, an, luna):
    """Valorile calculate de aplicație din ce a scris contabilul, înaintea generatorului; întoarce (manual, provenienta[])."""
    m = dict(manual or {})
    prov = []
    if cod == "d101g":
        membri = m.pop("membri", None) or []
        if membri and "P01" not in m and "P01a" not in m:
            from decimal import Decimal
            from core.numere import numar_fiscal
            total = sum((numar_fiscal(x.get("rezultat") or 0, "D101G") for x in membri), Decimal(0))
            if total >= 0:
                m["P01"] = str(total)
            else:
                m["P01a"] = str(-total)
            prov.append("Rândul %s = %s lei: suma rezultatelor fiscale ale celor %d membri (%s)." % (
                "1" if total >= 0 else "1a", _ro(abs(total)), len(membri),
                ", ".join("%s %s lei" % (x.get("denumire") or x.get("cui") or "membru", _ro(numar_fiscal(x.get("rezultat") or 0, "D101G")))
                          for x in membri)))
        for k in [k for k in m if k.startswith("P") and str(m[k]).strip() == ""]:
            m.pop(k)
    elif cod == "d106":
        m.pop("data_hotarare", None)
    elif cod == "d120":
        rand = m.pop("accize", None)
        if isinstance(rand, list):
            m["accize"] = {str(r.get("rand") or "").strip(): r.get("valoare") for r in rand if str(r.get("rand") or "").strip()}
        elif isinstance(rand, dict):
            m["accize"] = rand
    elif cod in ("d169", "d169n"):
        lista = "beneficiari_reali" if cod == "d169" else "beneficiari"
        for b in m.get(lista) or []:
            if isinstance(b.get("calitati"), str):
                b["calitati"] = [int(x) for x in b["calitati"].replace(";", ",").split(",") if x.strip().isdigit()]
    elif cod == "d213":
        for k in ("procent_pachet", "procent_terenuri", "data_dobandire"):
            m.pop(k, None)
        m.setdefault("an", an)
        m.setdefault("luna", luna or 12)
    elif cod == "d214":
        for k in ("data_primire", "data_cerere"):
            m.pop(k, None)
    elif cod == "d399":
        for p in m.get("prestari") or []:
            p.setdefault("fix_est", m.get("moss_voes") or "RO")
    elif cod == "d401":
        m.setdefault("an", an)
        m.setdefault("luna", 12)
    return m, prov


def refuz_eveniment(cod, manual):
    """Refuzul dovedit de datele scrise în formular (eveniment), înaintea generatorului; None = se poate genera."""
    m = manual or {}
    if cod == "d214":
        dp, dc = _data(m.get("data_primire")), _data(m.get("data_cerere"))
        if dp and dc and dc < dp + _dt.timedelta(days=60):
            return ("Cererea D214 din %s este prematură: organul competent are 60 de zile de la primirea documentației (%s) ca să stabilească "
                    "impozitul; cererea se poate formula după %s, dacă până atunci decizia nu s-a emis." % (
                        _data_ro(dc), _data_ro(dp), _data_ro((dp + _dt.timedelta(days=60)))))
    if cod == "d213":
        try:
            pp = float(str(m.get("procent_pachet") or "").replace(",", ".")) if str(m.get("procent_pachet") or "").strip() else None
            pt = float(str(m.get("procent_terenuri") or "").replace(",", ".")) if str(m.get("procent_terenuri") or "").strip() else None
        except ValueError:
            return "Procentele pachetului și ale terenurilor se scriu ca numere."
        if pp is not None and pp <= 50:
            return "D213 nu se datorează: pachetul cesionat (%s%%) nu depășește 50%% (Legea 17/2014, art. 4²)." % _ro_p(pp)
        if pt is not None and pt <= 25:
            return ("D213 nu se datorează: terenurile eligibile reprezintă %s%% din active, nu peste 25%% (Legea 17/2014, art. 4²)."
                    % _ro_p(pt))
    return None


def _ro(x):
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal(x).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    s = "{:,}".format(int(q)).replace(",", ".")
    return s


def _ro_p(x):
    return ("%g" % x).replace(".", ",")


def _firma_valori(antet):
    a = dict(antet or {})
    adresa = ", ".join(str(a.get(k)).strip() for k in ("adresa", "oras", "judet") if str(a.get(k) or "").strip())
    decl = " ".join(str(a.get(k)).strip() for k in ("declarant_nume", "declarant_prenume") if str(a.get(k) or "").strip())
    return {"cui": "".join(ch for ch in str(a.get("cui") or "") if ch.isdigit()) or None, "nume": a.get("nume"),
            "adresa": a.get("adresa"), "adresa_completa": adresa or None, "caen": a.get("caen"), "telefon": a.get("telefon"),
            "email": a.get("email"), "iban": a.get("iban"), "banca": a.get("banca"), "declarant_nume": a.get("declarant_nume"),
            "declarant_prenume": a.get("declarant_prenume"), "declarant_functie": a.get("declarant_functie"),
            "declarant_complet": decl or None}


def pentru_ecran(tip_firma, antet):
    """Fișele pentru ecran: titlu, «Pentru cine este», întrebarea, motivul «Nu», periodicitatea, excluderea dovedită de formă, câmpurile cu
    valoarea preluată din Date firmă (numai a firmei alese: `antet` e citit pe schema ei)."""
    val = _firma_valori(antet)
    out = []
    for cod, f in SPECIALE.items():
        exclus = eligibilitate(cod, None, None, tip_firma)
        campuri = [dict(c, valoare_firma=val.get(c["din"])) if c.get("din") else dict(c) for c in f["campuri"]]
        out.append({"cod": cod, "titlu": f["titlu"], "pentru_cine": f["pentru_cine"], "intrebare": f["intrebare"],
                    "motiv_nu": "nu se datorează — " + f["motiv_nu"], "temei": f["temei"], "periodicitate": periodicitate(cod),
                    "exclus": exclus, "campuri": campuri, "liste": f["liste"],
                    "inactiv": [{"de_la": a, "pana_la": b, "motiv": m} for a, b, m in PERIOADE_INACTIVE.get(cod, ())]})
    return out
