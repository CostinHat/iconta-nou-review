# -*- coding: utf-8 -*-
"""NOMENCLATORUL STĂRILOR unei facturi — un adevăr, un loc (P1).

DE CE EXISTĂ (22.08.2026, prag 1). Starea `de_preluat` era definită în două module cu conținut OPUS:

  - `core/d300.py:50`          o clasa ca *staging* și o EXCLUDEA din decont;
  - `core/export_winmentor.py` scrie, cu referință la F187-fix: «'de_preluat' e starea NORMALĂ a
                               facturii emise, nu una de exclus»;
  - `core/facturi_api.py:309`  `emite_factura(..., status="de_preluat")` — adică starea e produsă
                               chiar de calea de EMITERE.

Consecința, măsurată pe date reale înainte de reparație: **4 facturi emise, la 3 plătitori de TVA,
cu 3.052,00 lei TVA colectată, nu intrau în D300**. Pe t013 decontul nu ieșea gol, ci INCOMPLET —
18 operațiuni și a 19-a omisă tăcut, ceea ce e mai greu de văzut decât un zero.

CE A DECIS ÎNTREBAREA, și de ce nu e o alegere la cap și pajură: în tot repo-ul **nimic nu scoate o
factură din `de_preluat`** — nu există niciun `UPDATE ... SET status='emisa'` pe `facturi`. Deci, cu
clasificarea veche, **orice factură emisă prin aplicație rămânea nedeclarabilă pentru totdeauna**.
Una dintre cele două citiri produce o cifră greșită azi; cealaltă nu.

DECIZIE DE INTERPRETARE (P11), consemnată aici fiindcă alegerea nu era determinată de text:
  - varianta ALEASĂ:  `de_preluat` e stare FINALĂ a unei facturi emise → DECLARABILĂ;
  - varianta RESPINSĂ: `de_preluat` e staging → nedeclarabilă (citirea veche din d300);
  - motivul:           calea de emitere o produce, și nimic n-o schimbă; varianta respinsă face
                       emiterea proprie a aplicației invizibilă în decont;
  - cine și când:      Code, 22.08.2026, sub pragul 1 (efect greșit la un om acum).
  - **CONFIRMAT (Costin, 22.08.2026).** Argumentul decisiv, cu vorbele lui: *„nimic nu setează
    'emisa', deci starea alternativă nu există în practică, iar un decont care o presupune omite tăcut
    tot ce a emis firma."*

VARIANTA RESPINSĂ, ȚINUTĂ VIE (cerut explicit, nu doar consemnată). Întrebarea: *dacă intenția
originală era ca `emisa` să existe, atunci defectul e că `emite_factura` n-o setează, iar reparația de
acum ascunde asta.* **Verificat în tot repo-ul — răspunsul e mai fin decât „nu există nicăieri":**

  - **TRANZIȚIE nu există.** Niciun `UPDATE ... SET status='emisa'` pe `facturi`, nicăieri — nici în
    UI, nici în import, nici în e-Factura (`spv_receive` scrie doar `descarcata` / `ciorna`).
    **[RECTIFICAT — observat 15.12.2026, consemnat 21.12.2026, 17.5-Z10 · AC674]** Afirmația de mai sus, păstrată
    ca citat istoric, nu mai e exactă: `core/repo_facturi.py::marcheaza_emisa` (`UPDATE … SET status='emisa'`) are un
    apelant executabil, `core/uc_tenants.py::factura_recunoaste` (ruta POST `/tenants/{id}/facturi/{id}/recunoaste`,
    dreptul PREGATI): numai o factură emisă importată în starea `de_recunoscut`, după `contabilizeaza(automat=True)`,
    trece în `emisa`, în aceeași tranzacție cu nota. Facturile `de_preluat` nu intră pe această ramură. Din 17.5-Z10
    toate căile de emitere scriu `emisa` (decizia R14 din 23.08.2026: supraviețuiește `emisa`), iar facturile vechi
    `de_preluat` din perioade deschise se convertesc o singură dată prin migrarea declarată `core/migrare_17_5_z1.py`;
    cele din luni blocate rămân `de_preluat` și declarabile (decizia de mai jos rămâne în vigoare pentru ele).
  - **DAR `emisa` se produce la CREARE, în cealaltă funcție:** `facturi_api.creeaza_factura` are
    `status="emisa"` implicit (7 apelanți), iar modelul `FacturaIn` (`main.py:811`) la fel;
    `emite_factura` are `de_preluat` (6 apelanți).

**Deci intenția a fost implementată — dar în cealaltă cale de creare.** Nu există un flux în care o
factură *trece* în `emisa`; există două funcții de creare pentru același obiect, cu stări implicite
diferite. D7 rămâne definitiv, iar divergența dintre cele două funcții e restanța **R14**: după D7 nu
mai produce cifre greșite (amândouă sunt declarabile), dar rămâne un adevăr scris în două locuri.

CE NU FACE fișierul ăsta: nu decide ce se întâmplă cu stările care NU apar aici (necunoscute). Ele
sunt tratate ca `emisa` de `COALESCE`, la fel ca înainte — comportament păstrat deliberat, ca
reparația să nu schimbe tăcut altceva decât ce a fost măsurat.
"""

# stare -> (declarabilă în declarații fiscale?, ce înseamnă)
STARI = {
    "emisa":       (True,  "factură emisă, formă finală"),
    "importata":   (True,  "adusă din e-Factura/import, formă finală"),
    # [R91, 29.08.2026 — decizia lui Costin, varianta (iii)] O factură EMISĂ care se întoarce prin
    # import a fost emisă în ALTĂ parte: sosirea documentului nu e faptul economic al firmei. Ea intră
    # ca **ciornă de recunoaștere** și capătă nota abia prin actul de recunoaștere
    # (`POST /facturi/{id}/recunoaste`), simetric cu validarea unei primite.
    #
    # DECLARABILĂ, și motivul e cel mai important lucru din intrarea asta: **exigibilitatea TVA nu
    # așteaptă recunoașterea noastră.** Pe o factură emisă, TVA-ul e datorat la emitere (art. 281 CF),
    # oricât de nerecunoscută ar fi ea în evidența internă. O stare nedeclarabilă ar scoate-o TĂCUT
    # din D300 — exact defectul 1.1 din 22.08.2026, care a omis 4 facturi și 3.052,00 lei. *„Ciornă"
    # se referă la NOTA CONTABILĂ, nu la caracterul fiscal al documentului.*
    "de_recunoscut": (True, "factură EMISĂ adusă prin import, recunoscută ca DOCUMENT dar nu încă "
                            "drept fapt al firmei; nota vine din actul de recunoaștere (R91)"),
    "de_preluat":  (True,  "starea în care `facturi_api.emite_factura` produce o factură emisă; "
                           "de preluat ÎN CONTABILITATE, nu «neemisă». Vezi decizia din antet"),
    "ciorna":      (False, "nefinalizată — nu s-a emis nimic"),
    "descarcata":  (False, "descărcată din stoc/flux, nu e document fiscal de declarat"),
    "anulata":     (False, "anulată"),
    "stornata":    (False, "stornată printr-un document nou; stornarea se declară separat"),
}

IMPLICITA = "emisa"

#: Eticheta de AFISARE per stare - SURSA UNICA (interdictia 31: eticheta se deriva din stare, nu o alege
#: cine randeaza). Ecranele NU-si mai scriu propria harta: `core/test_eticheta_status_factura.py` confrunta
#: STATUS_ETICHETA din facturi_ecran.js cu aceasta lista, in AMBELE directii (stare fara eticheta / eticheta
#: fara stare). Cheile trebuie sa acopere exact STARI.
ETICHETE = {
    "emisa": "emisă",
    "importata": "importată",
    "de_recunoscut": "de recunoscut",
    "de_preluat": "de preluat",
    "ciorna": "ciornă",
    "descarcata": "descărcată",
    "anulata": "anulată",
    "stornata": "stornată",
}


def eticheta(stare):
    """Eticheta de afisare a unei stari de factura (SURSA UNICA). KeyError pe o stare necunoscuta -
    o stare fara eticheta e chiar interdictia 31; nu se defalteaza pe tokenul brut."""
    return ETICHETE[stare]


def declarabile():
    """Stările care INTRĂ în declarații. Ordonate, ca SQL-ul generat să fie stabil."""
    return tuple(sorted(s for s, (d, _) in STARI.items() if d))


#: Tipul unui document în `facturi.tip`. Implicit (coloană goală / lipsă) = `factura`, fiindcă așa
#: s-au scris rândurile înainte ca proformele și avizele să existe ca tip.
TIP_IMPLICIT = "factura"
#: documentele fiscale: factura și [deficiențele 401–402, 19.10.2026] borderoul de achiziție de la persoana fizică (OMFP 2634/2015, cod
#: 14-4-13: „document justificativ de înregistrare în contabilitate a valorii bunurilor cumpărate”) — numai la achiziție
TIPURI_FISCALE = (TIP_IMPLICIT, "borderou")
#: [lotul 12, deficiența 252] factura DESCHISĂ adusă la preluarea firmei (soldurile pe parteneri: o factură a programului vechi cu restul ei
#: neîncasat / neplătit la data preluării, sau soldul întreg al partenerului când fișierul n-are facturile). NU e document fiscal al
#: perioadei din iConta.eu: soldul ei stă DEJA în soldurile inițiale (balanța de deschidere) — nu se contează, nu intră în D300 / D394 /
#: D390 / D406 / D100 / balanță (lipsește din `TIPURI_FISCALE`). E o creanță / datorie deschisă: scadențarul o arată cu restul ei, iar
#: banca, casa și compensările o sting prin aceeași legătură notă–factură ca pe orice factură (`TIPURI_CU_INCASARE`).
TIP_SOLD_PRELUAT = "preluata"
#: documentele care au o stare de încasare (încasată / parțial / neîncasată): factura și factura deschisă preluată (252)
TIPURI_CU_INCASARE = (TIP_IMPLICIT, TIP_SOLD_PRELUAT)
#: [252] refuzul oricărei acțiuni de document fiscal (stornare, transformare, PDF, e-mail, SPV, ștergere, contare) pe o factură preluată
MESAJ_SOLD_PRELUAT = ("E o factură deschisă preluată din programul vechi, cu soldul ei din soldurile inițiale: nu e o factură emisă în "
                      "iConta.eu, deci nu se stornează, nu se transformă, nu se trimite și nu se contează. Se stinge din Bancă, Casă sau "
                      "Compensări; dacă e greșită, corectează fișierul soldurilor pe parteneri și încarcă-l din nou.")


def e_sold_preluat(tip):
    """[252] Documentul e o factură deschisă preluată (`TIP_SOLD_PRELUAT`)."""
    return (tip or TIP_IMPLICIT) == TIP_SOLD_PRELUAT


def clauza_fara_sold_preluat(alias="f", coloana="tip"):
    """[252] Fragmentul SQL care scoate facturile deschise preluate — pentru cititorii care nu filtrează documentul fiscal
    (`clauza_tip_document`) dar n-au ce face cu ele: lista „Istoric facturi”, controlul încrucișat al facturilor fără notă."""
    pref = ("%s." % alias) if alias else ""
    return "COALESCE(%s%s, '%s') <> '%s'" % (pref, coloana, TIP_IMPLICIT, TIP_SOLD_PRELUAT)


def clauza_tip_cu_incasare(alias="f", coloana="tip"):
    """[252] Fragmentul SQL al documentelor cu stare de încasare (`TIPURI_CU_INCASARE`): scadențarul, potrivirea bonului."""
    pref = ("%s." % alias) if alias else ""
    return "COALESCE(%s%s, '%s') IN (%s)" % (pref, coloana, TIP_IMPLICIT, ", ".join("'%s'" % t for t in TIPURI_CU_INCASARE))


def nedeclarabile():
    return tuple(sorted(s for s, (d, _) in STARI.items() if not d))


def clauza_sql(alias="f", coloana="status"):
    """Fragmentul SQL care păstrează doar facturile declarabile.

    De ce îl generează nomenclatorul și nu fiecare modul: lista trăia textual în TREI locuri
    (`d300.py:52`, `d300.py:1095`, `d300_reconciliere.py:80`) — un adevăr scris de trei ori dă trei
    răspunsuri la prima divergență.

    NU e o încălcare a lui P7 (verificatorul nu-i copiază constantele celui verificat): cele două căi
    nu se citesc una pe alta, ci **amândouă citesc registrul**. Asta e chiar P1.
    """
    pref = ("%s." % alias) if alias else ""
    lista = ", ".join("'%s'" % s for s in nedeclarabile())
    return "COALESCE(%s%s, '%s') NOT IN (%s)" % (pref, coloana, IMPLICITA, lista)


#: [Retestul plasei 09.10.2026, regula a (R6) — CF art.330 alin.(1)] Stările în care o factură EMISĂ se poate ȘTERGE: numai ciorna
#: („nefinalizată — nu s-a emis nimic”). Orice altă stare e un document emis (inclusiv `de_preluat`, starea emiterii din aplicație, și
#: `anulata`/`stornata`, care se păstrează) și se corectează prin stornare, nu se șterge.
STERGIBILE = ("ciorna",)


def clauza_sql_nestergibila(prefix="OLD.", coloana="status"):
    """Fragmentul SQL (pentru triggerul R6) adevărat când factura NU se poate șterge, generat din `STERGIBILE`."""
    lista = ", ".join("'%s'" % s for s in STERGIBILE)
    return "COALESCE(%s%s, '%s') NOT IN (%s)" % (prefix, coloana, IMPLICITA, lista)


def clauza_tip_document(alias="f", coloana="tip"):
    """Fragmentul SQL care păstrează doar DOCUMENTELE FISCALE: `tip = 'factura'`.

    [DECIZIA lui Costin, 15.09.2026 — DECIZII 46] O **proformă** nu e document fiscal: TVA-ul nu e
    exigibil pe ea (faptul generator / factura, art. 281 CF). Până azi D300 o număra ca livrare
    taxabilă, fiindcă filtra pe dată și pe status — iar proforma primește un status DECLARABIL
    (`de_preluat`). Măsurat: o proformă de 500+105 lei, singura din lună, dădea `R9_1=500`,
    `R9_2=105`. Iar după transformare, factura rezultată intra ȘI ea — aceeași operațiune
    economică declarată de două ori.

    De ce aici și nu scris în fiecare interogare: același adevăr scris în două locuri dă două
    răspunsuri la prima divergență. `clauza_sql` (statusul) trăiește aici din același motiv; D394
    avea deja filtrul, literal, în trei locuri — acum îl cere tot de aici.

    NU e o încălcare a lui P7: cele două căi nu se citesc una pe alta, ci **amândouă citesc
    registrul**.
    """
    pref = ("%s." % alias) if alias else ""
    return "COALESCE(%s%s, '%s') IN (%s)" % (pref, coloana, TIP_IMPLICIT, ", ".join("'%s'" % t for t in TIPURI_FISCALE))


def e_declarabila(stare):
    d, _ = STARI.get(stare or IMPLICITA, STARI[IMPLICITA])
    return d


def inteles(stare):
    return STARI.get(stare, (None, ""))[1]
