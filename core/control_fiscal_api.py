"""
core/control_fiscal_api.py — semafor de conformare fiscala per firma (cross-portfolio).

Pentru fiecare firma:
  1. citeste vectorul fiscal (firma_profil: regim_fiscal, platitor_tva, tip_decont, operatiuni_ic)
     + are_salariati (din tabelul salariati)
  2. deriva ce declaratii sunt DATORATE pe perioadele trecute (scadentar in cod)
  3. compara cu public.declaratii_depuse
  4. intoarce semafor (verde/galben/gri/rosu) + lista lipsuri + lista neclar

Principiu (v2, dupa 5 patch-uri): semaforul NU inventeaza un raspuns plauzibil cand
nu stie. Un atribut de vector necompletat -> declaratia care depinde de el iese GRI
cu cauza declarata, NU un default tacut. "Nu stiu" e o stare vizibila, nu verde.

Scadentar: sursa UNICA e core/scadente.py (F081, verificat la calendarul oficial ANAF
2026) — 25 ale lunii urmatoare pentru D100/D112/D300/D390, 25 martie an urmator pentru
D101, mutat la prima zi lucratoare cu SARBATORILE legale (Paste mobil inclus). Nu se
mai reimplementeaza aici (D1: weekend-only ignora sarbatorile -> fals rosu; D4: ziua 25
hardcodata cu D101 lipit pe langa).
"""
from __future__ import annotations
import datetime

from core import afirmatii as _af   # [P3] afirmatiile despre datele firmei sunt obiecte, nu siruri

from core import scadente  # sursa unica de scadente + zile lucratoare (fara import circular)
from core.common import azi_ro, pastila_firma, perioada_tva_tip, perioada_d406_tip  # [fus] ziua RO; [semafor] escaladare; [ruptura] normalizare tip_decont
from core import firma_profil_api as _fp  # [F180] stare_tva_anaf (comparatie platitor_tva vs snapshot)
from core import repo_control_fiscal_api as _repo
from core import luna_preluare as _lp   # [432] predicatul unic „înainte de preluare”

# [08.10.2026, decizia Costin U2, verbatim in DECIZII] „Declarațiile scadente în următoarele 30 de zile apar la «de urmărit»
# (acum arată 0, deși sunt 4 scadente pe 26.10).” Era 7.
PRAG_URMARIT_ZILE = 30   # termen in <= 30 zile, nedepus -> galben


#: periodicitatea declarațiilor care pot ajunge în „Înainte de preluare” ca NECUNOAȘTERE pe un an (existența firmei, dividendele):
#: anuale (D205, D101), trimestriale (D100; D406 la neplătitor — singurul caz în care D406 ajunge aici), altfel lunare.
_PERIODICITATE_NECLAR = {"d205": "an", "d101": "an", "d100": "trim", "d406": "trim"}


def luna_confruntata(an, luna):
    """[deficiența 484, lotul 12: „Control încrucișat: confruntarea declarații–contabilitate nu rulează”] Luna pe care se confruntă
    declarațiile cu evidența, pentru ziua din luna (an, luna): ULTIMA LUNĂ ÎNCHEIATĂ — luna a cărei declarație e datorată acum
    (D300 / D112 / D390 pe luna trecută se depun până pe 25 a lunii curente, `core/scadente.py`). Confruntarea pe luna în curs,
    neîncheiată, compara un decont care încă nu există cu o evidență pe jumătate: 0 cu 0, „coincid”, pe orice firmă, adică o
    confirmare fără subiect, în timp ce luna care chiar se declară nu se confrunta nicăieri pe ecran. SURSA UNICĂ a perioadei, pentru
    toți cei care confruntă: reconcilierea surse–declarații (de mai jos), „Declarație vs contabilitate” (`uc_comun._construieste_contabil`),
    alertele zilnice (`alerte_control_fiscal.ruleaza`) și supervizorul (cronul de 08:00 și ecranul). Gard:
    `core/test_lot12_ctrl_484.py`."""
    return (an - 1, 12) if luna == 1 else (an, luna - 1)


def _luni_comparabile(conn_schema, schema, comparata, implicita, preluare=None):
    """[17.5-X, 484] `luna_comparata` (luna aleasă) și `luni_comparabile` (opțiunile selectorului «Luna comparată»): de la luna celei mai vechi note a firmei până la ultima lună
    încheiată (`implicita`), cele noi întâi; fără nicio notă, numai luna implicită. {luna_comparata: {an, luna, eticheta «LL/AAAA»}, luni_comparabile: [{…}]}.
    [17.5-Q7, FISC.8 / F022] nicio lună dinaintea preluării (luna efectivă, `luna_preluare.din_fapte`, care nu coboară sub înființare): o notă mai veche decât
    preluarea nu mai deschide luni în care firma nu era în evidența iConta."""
    from core import control_incrucisat as _ci
    prima = _ci.luna_primei_note(conn_schema, schema)
    if preluare and prima and tuple(prima) < tuple(preluare):
        prima = tuple(preluare)
    eticheta = lambda a, l: {"an": a, "luna": l, "eticheta": "%02d/%d" % (l, a)}  # noqa: E731
    out, (a, l) = [], implicita
    while prima and (a, l) >= prima:
        out.append(eticheta(a, l))
        a, l = (a - 1, 12) if l == 1 else (a, l - 1)
    return {"luna_comparata": eticheta(*comparata), "luni_comparabile": out or [eticheta(*implicita)]}


def perioada_canonica(an, luna, fel):
    """Perioada unei declarații, în forma ecranelor (DS cap.4 v2.85): luna „LL/AAAA”, trimestrul „T3/2026”, anul „2026”.
    [Retest 2, pct.14] „perioade în trei formate («iun», «T3», «03.2026», «04/2026»)” — una, produsă aici."""
    if fel == "an":
        return "%d" % an
    if fel == "trim":
        return "T%d/%d" % ((int(luna) + 2) // 3, an)
    return "%02d/%d" % (int(luna), an)


def perioada_declaratiei(conn_schema, tip, an, luna):
    """[deficiența 213, clasa: „confirmarea anulării scrie «D406 03/2026» pentru T1/2026”] Perioada unei declarații marcate (tip + luna
    de ancoră, cum o ține jurnalul depunerilor) în forma ecranului: „T1/2026”, „2025”, „09/2026” — după periodicitatea REALĂ a firmei
    (`declaratii_api.periodicitate_firma`, sursa unică a selectorului și a dispecerului). Pentru mesajele serverului despre marcări; o
    lună de ancoră care nu e a periodicității (ex. luna 5 la trimestrial) rămâne „LL/AAAA”, nu se inventează un trimestru."""
    from core.declaratii_api import periodicitate_firma
    with conn_schema.cursor() as cur:
        row = _repo.select_firma_profil(cur)
    prof = {"platitor_tva": row[1], "tip_decont": row[2]} if row else None
    fel = {"trimestrial": "trim", "anual": "an"}.get(periodicitate_firma(tip, prof), "luna")
    if (fel == "trim" and int(luna) % 3) or (fel == "an" and int(luna) != 12):
        fel = "luna"
    return perioada_canonica(an, luna, fel)


#: [deficiența 463] temeiul termenului de transmitere în SPV, citat (anaf_surse/oug_120_2021.txt) — același cu `facturi_api.termen_spv`
TEMEI_TERMEN_SPV = ("OUG 120/2021 art.10 alin.(7): „Termenul-limită pentru transmiterea facturilor în sistemul național privind factura "
                    "electronică RO e-Factura este de 5 zile lucrătoare de la data emiterii facturii”.")


def facturi_spv_netransmise(conn_schema, preluare, azi):
    """[deficiența 463, lotul 12: „Termene SPV absente din Control fiscal; lipsa dreptului aflată târziu”] Facturile emise care TREBUIE
    transmise în RO e-Factura (`facturi_api.spv_obligatorie`) și nu sunt (netrimise, sau respinse de ANAF), de la luna preluării — ce e
    dinainte s-a emis de contabilul anterior, deci nu e treaba iConta.eu (ca restanțele declarațiilor). Starea și termenul vin din
    `facturi_api._cu_stare_spv` (sursa unică a istoricului facturilor și a detaliului): o factură venită din XML-ul e-Factura e deja
    transmisă, deci nu apare. [{id, numar, data_emitere, client, termen, depasit, stare, eroare}], cele mai vechi întâi."""
    from core import facturi_api as _fa
    from core.pdf_util import serie_nr
    import psycopg2.extras as _ex
    de_la = datetime.date(preluare[0], preluare[1], 1) if preluare else None
    with conn_schema.cursor(cursor_factory=_ex.RealDictCursor) as cur:
        rows = [dict(r) for r in _repo.select_facturi_emise_spv(cur, de_la)]
        _fa._cu_stare_spv(cur, rows)
    out = []
    for f in rows:
        st = f.get("stare_spv") or {}
        if not st.get("obligatorie") or st.get("stare") not in ("netrimisa", "respinsa") or not st.get("termen"):
            continue
        termen = datetime.date.fromisoformat(st["termen"])
        out.append({"id": f["id"], "numar": serie_nr(f.get("serie"), f.get("numar")),   # „F6 nr. 1” (deficiența 443)
                    "data_emitere": f["data_emitere"].isoformat(), "client": f.get("tert_nume") or "",
                    "termen": termen.isoformat(), "depasit": azi > termen, "stare": st["stare"], "eroare": st.get("eroare")})
    return out


def _fel_din_text(txt):
    t = str(txt or "")
    if t.startswith("anual") or t.isdigit():
        return "an"
    if len(t) == 2 and t[0] == "T" and t[1].isdigit():
        return "trim"
    return "luna"


def separa_neclar_inainte_de_preluare(neclar, preluare):
    """(neclar, inainte) — [08.10.2026, retest pct.8] o NECUNOAȘTERE al cărei domeniu se încheie înaintea lunii preluării (D100 / D205
    pe 2025 la o firmă preluată în 09/2026) nu e „Nu se poate verifica” al iConta.eu: e dinaintea preluării și stă în grupul acela, cu
    motivul ei. Domeniul vine pe intrare (`domeniu_pana`, „AAAA-LL”); o intrare fără domeniu rămâne unde era.
    [Retest 2, pct.10] „D100 / D406 / D205 au «termen» fără dată, n-au perioada pe rând și n-au buton individual de marcare.” Domeniul
    se desface în PERIOADELE declarației (an / trimestru / lună, `_PERIODICITATE_NECLAR`), fiecare rând cu perioada, termenul și
    (prin `luna`) butonul de marcare — ca rândurile obligațiilor."""
    if not preluare:
        return neclar, []
    prag = "%04d-%02d" % preluare
    ramase, inainte = [], []
    for x in neclar:
        dp = str(x.get("domeniu_pana") or "")
        dd = str(x.get("domeniu_de") or dp)
        # [deficiența 212: „D100 T1–T2/2026 în alt grup decât D406 T1/2026, deși sunt aceeași perioadă”] un domeniu care ÎNCEPE înaintea
        # preluării se desface și când trece peste ea: perioadele dinainte merg în grupul preluării (ca D406 T1/2026), restul rămâne
        # „Nu se poate verifica”, cu domeniul de la luna preluării
        if dp and dd and dd < prag:
            fel = _PERIODICITATE_NECLAR.get(x.get("tip"), "luna")
            pas = {"an": 12, "trim": 3}.get(fel, 1)
            a, m = int(dd[:4]), int(dd[5:7])
            m = ((m - 1) // pas + 1) * pas          # luna de ancoră a perioadei (3/6/9/12, 12 la an)
            while "%04d-%02d" % (a, m) <= dp and (a, m) < tuple(preluare):
                # rândul nu repetă necunoașterea de după preluare („nu pot demonstra …”): pentru o perioadă dinainte, ce contează e
                # depunerea, pe care contabilul o marchează (explicația e sub titlul grupului — deficiența 212)
                inainte.append(dict(x, an=a, luna=m, perioada=perioada_canonica(a, m, fel),
                                    termen=_termen(a, m, tip=x.get("tip")).isoformat(), motiv=""))
                m += pas
                if m > 12:
                    a, m = a + 1, m - 12
            if dp >= prag:
                ramase.append(dict(x, domeniu_de=prag))
        elif not dp and dd and dd < prag:
            # [deficiența 157, clasa] o necunoaștere DESCHISĂ (toată fereastra, „din 12/2025”: vector incomplet, periodicitate
            # necunoscută) care începe înaintea preluării: partea dinainte nu e a iConta.eu — rândul rămâne „Nu se poate verifica”,
            # dar de la luna preluării; perioadele dinainte nu se pot desface (tocmai periodicitatea lipsește)
            ramase.append(dict(x, domeniu_de=prag))
        else:
            ramase.append(x)
    return ramase, inainte


def separa_inainte_de_preluare(lipsa, urmarit, preluare):
    """(lipsa, urmarit, inainte) — obligațiile NEDEPUSE pe perioade dinaintea lunii preluării nu se numără la restanțe și nici la
    „de urmărit”: stau separat, fiecare cu motivul, și se pot marca „depusă în afara iConta”. Perioada unei declarații
    trimestriale/anuale e luna ei de ancoră (3/6/9/12), deci un trimestru care cuprinde luna preluării SE numără."""
    if not preluare:
        return lipsa, urmarit, []
    inainte = []

    # [deficiența 212, retestul Costin 09.10: „«Înainte de preluare»: text la persoana întâi, repetat pe fiecare rând”] explicația grupului
    # („nu se numără la restanțe; dacă a fost depusă în afara iConta.eu, marcheaz-o”) stă O DATĂ, sub titlul grupului (ecranul); rândul
    # păstrează doar faptul lui, dacă are unul

    def _imparte(lst):
        rest = []
        for e in lst:
            if _lp.inainte(e["an"], e.get("luna"), preluare):   # predicatul unic (și lista termenelor, 432)
                inainte.append(dict(e, motiv=e.get("motiv") or ""))
            else:
                rest.append(e)
        return rest
    return _imparte(lipsa), _imparte(urmarit), inainte

def separa_inainte_de_evidenta(conn_schema, schema, vector, lipsa, urmarit):
    """[17.5-Z17, AC951] (lipsa, urmarit, inainte) — D300, D394, D406, D390 și D301 (`rulaje_preluate.DIN_OPERATII`) pe o perioadă încheiată până la
    data soldurilor de preluare nu sunt restanțe: evidența perioadei e în programul vechi, iar generarea lor se refuză (`declaratii_api.genereaza`).
    Stau cu cele „înainte de preluare”, marcabile „depusă în afara iConta.eu”. Aceeași regulă ca generarea (`rulaje_preluate.perioada_preluata`)."""
    import datetime as _dt
    from psycopg2.extras import RealDictCursor
    from core import bilant_api as _ba, declaratii_api as _da, rulaje_preluate as _rp
    from core.pdf_util import data_ro
    candidati = [e for e in lipsa + urmarit if str(e.get("tip") or "").lower() in _rp.DIN_OPERATII and e.get("luna")]
    if not candidati:
        return lipsa, urmarit, []
    with conn_schema.cursor(cursor_factory=RealDictCursor) as cur:
        ref = _ba.data_soldurilor(cur, schema)
        if ref is None:
            return lipsa, urmarit, []
        mutate = set()
        for e in candidati:
            tip = str(e["tip"]).lower()
            luni = _rp.LUNI_PERIOADA.get(_da.periodicitate_firma(tip, vector), 1)
            if e["luna"] < luni:
                continue
            de_la, pana_la = _rp.fereastra_perioadei(e["an"], e["luna"], luni)
            if pana_la - _dt.timedelta(days=1) <= ref:
                lipsa_ = _rp.perioada_preluata(cur, schema, de_la, pana_la)
                if lipsa_ and lipsa_["intreaga"]:
                    mutate.add(id(e))
    motiv = "evidența perioadei e în programul vechi (soldurile de preluare la %s)" % data_ro(ref)
    inainte = [dict(e, motiv=e.get("motiv") or motiv) for e in lipsa + urmarit if id(e) in mutate]
    return [e for e in lipsa if id(e) not in mutate], [e for e in urmarit if id(e) not in mutate], inainte


#: [17.5-F154, AC330] categoriile obligațiilor reconciliate, în ordinea în care se arată
CATEGORII_DATORATE = (("depusa", "depusă la termen"), ("depusa_cu_intarziere", "depusă după termen"), ("restanta", "restanță"),
                      ("de_urmarit", "de urmărit"), ("in_termen", "în termen"))


def reconciliaza_datorate(datorate, lipsa, urmarit, confirmate, cu_intarziere, inainte_de_preluare, preluare):
    """[17.5-F154, AC330] Numărătoarea „datorate” pe CHEI (tip / an / lună), după separarea grupei dinainte de preluare: fiecare obligație o
    singură dată, cu categoria ei efectivă (depusă la termen / după termen, restanță, de urmărit, în termen). O cheie din grupa dinainte de
    preluare (inclusiv cele necunoscute) nu intră în număr; diferența nu se atribuie aritmetic unei categorii. PURĂ -> {numar, obligatii,
    categorii, de_la}."""
    def cheie(e):
        if not e.get("tip") or not e.get("an"):
            return None
        return "%s-%04d-%02d" % (str(e["tip"]).lower(), int(e["an"]), int(e.get("luna") or 0))
    inainte = {cheie(e) for e in inainte_de_preluare} - {None}
    din_categorie = {}
    for nume, lista in (("restanta", lipsa), ("de_urmarit", urmarit), ("depusa", confirmate), ("depusa_cu_intarziere", cu_intarziere)):
        for e in lista:
            k = cheie(e)
            if k and k not in din_categorie:
                din_categorie[k] = nume
    obligatii, vazute = [], set()
    for d in datorate:
        k = cheie(d)
        if not k or k in vazute or k in inainte:
            continue
        vazute.add(k)
        obligatii.append({"cheie": k, "tip": d["tip"], "an": d["an"], "luna": d.get("luna"), "termen": d.get("termen"),
                          "categorie": din_categorie.get(k, "in_termen")})
    categorii = {nume: sum(1 for o in obligatii if o["categorie"] == nume) for nume, _et in CATEGORII_DATORATE}
    return {"numar": len(obligatii), "obligatii": obligatii, "categorii": categorii,
            "de_la": ("%02d/%d" % (preluare[1], preluare[0])) if preluare else None}


# nume scurt de perioada pentru afisare
_LUNI_NUME = ["", "ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "noi", "dec"]


def _sfarsit_luna(an, luna):
    import calendar as _cal
    return datetime.date(an, luna, _cal.monthrange(an, luna)[1])


def _termen(an, luna=None, tip="d300"):
    """Termenul de depunere al declaratiei `tip` pentru perioada (an, luna), delegat la
    core/scadente.py (25/martie per tip + prima zi lucratoare cu sarbatori legale).
    Semnatura pastreaza forma (an, luna) folosita de termene_api._termen."""
    return scadente.scadenta_data(tip, an, luna=luna)


# [G1] SURSA UNICA a temeiului de excludere PRIN FORMA (partida simpla -> declaratii de persoana juridica).
# Constanta de modul: consumata de neaplicabile_forma (API publica) SI de obligatii_datorate (inline, pe
# partida_simpla). Temei nedupli­cat, un singur loc. Vezi DECIZII 23.07.
_NEAP_FORMA_SIMPLA = {
    "d100": "D100 nu se datorează — impozitul pe veniturile microîntreprinderilor e al persoanelor "
            "juridice; PFA (partidă simplă) depune Declarația unică (D212).",
    "d101": "D101 nu se datorează — impozitul pe profit e al persoanelor juridice; PFA (partidă "
            "simplă) depune Declarația unică (D212).",
    # [17.5-K54, AC451 d)] OPANAF 3562/2024, Procedura, pct. 1: „Plătitorii de impozit pe profit pot dispune redirecţionarea unor sume din
    # impozitul datorat” (anaf_surse/OPANAF_3562_2024_D177.txt) — PFA (partidă simplă) nu e plătitor de impozit pe profit
    "d177": "D177 nu se datorează — redirecționarea o dispun plătitorii de impozit pe profit (OPANAF 3562/2024, Procedura, pct. 1); "
            "PFA (partidă simplă) nu datorează impozit pe profit.",
    "d406": "D406 (SAF-T) nu se datorează — OPANAF 407/2025, Anexa 5 pct.4 lit.a)–d) exclude "
            "persoanele fizice (PFA, II, IF, PFL) de la obligația SAF-T (enumerare necondiționată).",
    # [lotul 10, C71] Legea 82/1991 art.28 alin.(1): „Persoanele prevăzute la art. 1 alin. (1)-(4) au obligația să întocmească situații
    # financiare anuale.” — persoana fizică în partidă simplă e la art.1 alin.(5), nu la (1)-(4)
    "bilant": "Bilanțul nu se depune — situațiile financiare anuale le întocmesc persoanele de la art.1 alin.(1)–(4) din Legea "
              "82/1991 (art.28 alin.(1)); PFA (partidă simplă) e la art.1 alin.(5).",
}


# [deficiența 301, comanda Costin 17.10.2026 7.2 pct.4, verbatim în DECIZII] „«Alte declarații» pliată, deschisă doar la cerere, numai
# declarațiile pe care un SRL le poate datora.” Declarațiile de mai jos le depune o PERSOANĂ FIZICĂ (sau asocierea / notarul), niciodată
# o persoană juridică — denumirea fiecăreia, din antetul generatorului ei (`core/dNNN.py`). Pentru o persoană juridică ies din selector și
# generarea lor e refuzată; la PFA (partidă simplă) rămân.
_NEAP_PERSOANA_JURIDICA = {t: "%s nu se depune de o persoană juridică — e declarația %s." % (t.upper(), cine) for t, cine in (
    ("d204", "asocierilor fără personalitate juridică (venitul anual distribuit pe asociați)"),
    ("d208", "notarilor (impozitul pe transferul proprietăților imobiliare din patrimoniul personal)"),
    ("d212", "unică a persoanelor fizice (impozitul pe venit și contribuțiile sociale)"),
    ("d230", "persoanelor fizice pentru redirecționarea a până la 3,5% din impozitul pe venit"),
    ("d603", "persoanelor fizice pentru exceptarea de la plata CASS"),
)}


def neaplicabile_forma(tip_firma):
    """Declaratiile NEaplicabile PRIN FORMA pentru o firma cu acest tip_firma (independent de fereastra/fapt).
    Partida simpla (PFA/II/PFL) -> D100/D101/D406 (declaratii de persoana juridica); {} pentru persoane
    juridice (aplicabilitatea lor depinde de FAPTE - platitor_tva/salariati/dividende - nu de forma).
    Refolosit de obligatii_datorate (semafor+termene) SI de declaratii_api (selector + poarta backend).
    O mapare (_NEAP_FORMA_SIMPLA), trei consumatori. Vezi DECIZII 23.07."""
    from core.migrare_api import regim_contabil
    return dict(_NEAP_FORMA_SIMPLA) if regim_contabil(tip_firma) == "simpla" else dict(_NEAP_PERSOANA_JURIDICA)   # [301]


def neaplicabile_selector(vector, *, ic_fapt=None):
    """[S1 plimbare 14.08.2026] NEaplicabile pt SELECTORUL de declaratii: forma + VECTORUL TVA.

    FAPTUL BATE VECTORUL (21.08.2026, decis de Costin - tiparul tenant_006). `ic_fapt` e un callback
    fara argumente care intoarce True (s-au gasit operatiuni intracomunitare REALE), False (nu s-au
    gasit, iar evidenta e completa cat putem sti) sau None (evidenta e INCOMPLETA - exista documente
    neprocesate, deci absenta nu se poate afirma). D390/D301 se blocheaza DOAR pe False.

    DE CE. Vectorul e o AFIRMATIE a cuiva; faptul e o OBSERVATIE. Cand se contrazic, faptul castiga si
    vectorul devine ce trebuie corectat - altfel un selector care blocheaza pe bifa il impiedica pe
    contabil sa declare o obligatie pe care firma o ARE (exact ce s-a intamplat pe tenant_006: vectorul
    zicea fara IC, firma avea achizitii intracomunitare reale).

    Cand faptul LIPSESTE si vectorul spune nu, blocajul RAMANE - si nu devine „nu pot verifica", ca la
    cele trei D301. Diferenta e reala: acolo tacea un TABEL (absenta unei observatii), aici a raspuns
    un OM. Masurat 21.08: campul e tri-stare cu placeholder gol, iar salvarea e refuzata cu mesaj
    propriu daca ramane necompletat (`date_firma.js`), backendul respinge None (IC_LIPSA), si 17 din 17
    firme il au completat. Vectorul NEcompletat produce deja gri in semafor, nu blocaj.

    LIMITA declarata: sonda de fapt citeste facturile IC (ambele directii) si tabelul manual D301; NU
    citeste `d390_manual`. O firma care are DOAR linii manuale D390 ramane blocata in selector - dar
    semaforul ii arata obligatia, si remediul (corecteaza Vectorul) e in mesaj.
    """
    neap = neaplicabile_forma(vector.get("tip_firma"))
    platitor = vector.get("platitor_tva")
    ic = vector.get("operatiuni_ic")
    # [R94 06.09.2026] REGIMUL, a treia sursa de neaplicabilitate. Pana azi selectorul stia doar forma
    # (partida simpla) si vectorul TVA, iar semaforul stia regimul - doua mecanisme care raspundeau
    # DIFERIT la aceeasi intrebare. Aceeasi ramura ca in obligatii_datorate: micro -> D100, profit -> D101.
    #
    # DE CE DOAR O DIRECTIE. Oglinda («profit -> D100 neaplicabil») ar fi GRESITA, si e masurat de ce:
    # D100 nu e declaratia impozitului micro, e «obligatiile de plata la bugetul de stat» si poarta si
    # codul 103 = impozit pe PROFIT (avansul trimestrial) - vezi `core/d100.py` nomenclator si gardul
    # `core/test_d100_profit_baza.py`, care calculeaza baza de profit tocmai pentru D100. O firma pe
    # profit isi DATOREAZA D100-ul; semaforul i-l cere pe trimestrele I-III (obligatii_datorate, deficienta 376 — R95 inchisa).
    # D101 insa e exclusiv al regimului de profit, deci blocarea lui pe micro e exacta.
    #
    # BLOCAJ PE O AFIRMATIE DE OM, cu remediul in mesaj - acelasi tipar ca la D390/D301 (21.08.2026):
    # `regim_fiscal` l-a completat cineva, nu tace un tabel. Aplicatia NU cunoaste plafonul de iesire
    # din micro (masurat: nicio constanta de plafon micro in `core/`), deci nu exista fapt care sa
    # contrazica bifa; atunci blocajul ramane, dar spune UNDE se corecteaza. Regim necompletat (None)
    # -> NIMIC blocat: semaforul il arata deja gri, iar un gol nu e un raspuns.
    regim = (vector.get("regim_fiscal") or "").strip().lower()
    if regim == "micro":
        neap.setdefault("d101", "D101 nu se datorează — Regimul fiscal declară firma pe impozitul pe "
                                "veniturile microîntreprinderilor, iar D101 e declarația impozitului pe "
                                "profit. Dacă firma a ieșit din regimul micro, corectează Regimul fiscal "
                                "la Date firmă.")
        # [17.5-J, AC135] D177 e redirecționarea impozitului pe PROFIT: aceeași sursă de aplicabilitate, lângă D101
        neap.setdefault("d177", "D177 nu se datorează — Regimul fiscal declară firma pe micro, iar D177 e "
                                "redirecționarea impozitului pe profit (redirecționarea de la micro e abrogată "
                                "din 2024, art. 56 alin. (2^5)). Dacă firma a ieșit din regimul micro, corectează "
                                "Regimul fiscal la Date firmă.")
    if platitor is False:
        neap.setdefault("d300", "D300 nu se datorează — firma nu e înregistrată în scopuri de TVA (art. 316).")
        neap.setdefault("d394", "D394 nu se datorează — firma nu e plătitoare de TVA.")
    if platitor is True:
        neap.setdefault("d301", "D301 nu se datorează — e pentru neînregistrații în scopuri de TVA (firma e plătitoare).")
    if ic is False:
        fapt = ic_fapt() if ic_fapt else False
        if fapt is True:
            return neap          # faptul contrazice bifa -> NU blocam; semaforul semnaleaza contradictia
        if fapt is None:
            return neap          # evidenta incompleta -> absenta nu se poate afirma
        # [absenta_observatie 21.08.2026] Motivul isi numeste SURSA si poarta remediul: nu afirma despre
        # lume dintr-o bifa, spune cine a declarat si unde se corecteaza.
        neap.setdefault("d390", "D390 nu se datorează — Vectorul fiscal declară că firma nu are "
                                "operațiuni intracomunitare. Dacă firma a avut livrări sau achiziții "
                                "intracomunitare, corectează Vectorul fiscal.")
        if platitor is False:
            neap.setdefault("d301", "D301 nu se datorează — Vectorul fiscal declară că firma nu are "
                                    "operațiuni intracomunitare. Dacă firma a avut achiziții de la "
                                    "furnizori din UE, corectează Vectorul fiscal.")
    return neap


def ic_fapt_din_db(conn, schema, an):
    """Sonda de FAPT pentru selector: exista operatiuni intracomunitare in `an-1`..`an`?
    True = da (facturi IC pe oricare directie, sau linii manuale D301).
    None = nu am gasit, DAR evidenta e incompleta (e-Facturi descarcate de la SPV, neinregistrate inca)
           -> absenta nu se poate afirma.
    False = nu am gasit si nu stiu de nimic in asteptare.
    Citire pura (SELECT); nu scrie nimic."""
    import datetime as _dt

    from core import control_incrucisat as _ci
    try:
        fic = _ci.facturi_ic(conn, schema, _dt.date(an - 1, 1, 1), _dt.date(an + 1, 1, 1), cu_servicii=True)   # [300] și serviciile
        if any(fic.get(k) for k in ("primita", "emisa")):
            return True
        for a in (an - 1, an):
            if _ci.d301_luni_operatiuni(conn, schema, a):
                return True
    except Exception:
        return None                      # nu pot citi faptul -> nu afirm absenta (fail-safe)
    try:
        with conn.cursor() as cur:
            _repo.select(cur, schema)
            if cur.fetchone()[0]:
                if _repo.select_schema(cur, schema)[0]:
                    return None          # documente descarcate, neinregistrate -> evidenta incompleta
    except Exception:
        # MASCA MOTIVATA: daca nu pot CITI faptul, nu am voie sa afirm absenta lui. Tacerea aici
        # inseamna None = „nu pot sti", care DEBLOCHEAZA selectorul - deci esecul citirii nu poate
        # produce niciodata un blocaj. Directia opusa (except -> False) ar transforma o eroare de
        # citire intr-o afirmatie despre lume, exact clasa absenta_observatie.
        return None
    return False


def obligatii_datorate(vector, are_salariati, azi=None, *, jos=None, sus_zile=PRAG_URMARIT_ZILE, d390_fapt=None, d112_fapt=None, existenta_fapt=None, d100_fapt=None, d390_incomplet=None, d390_luni_neplatitor=None):
    """
    SURSA UNICA a mapicarii 'cine ce declaratie datoreaza' (regim/TVA/decont/IC/salariati),
    inclusiv marginirea la inregistrarea TVA (B1) si D390 art.317 gri la neplatitor (B2).
    Intoarce {"datorate": [...], "neclar": [...], "neaplicabile": [...]}, cu termenul in fereastra:
      - sus = azi + sus_zile   (semafor PRAG_URMARIT_ZILE=7 / termene ORIZONT_ZILE=60)
      - jos = None -> fara limita inferioara (semafor: include restantele, 'privire inapoi')
              data -> termen >= jos (termene: doar viitorul, 'privire inainte')
    Consumatori: declaratii_datorate (semafor, wrapper) + termene_api.termene_firma. Maparea obligatiilor
    traieste AICI, intr-un singur loc - NU se recopiaza (drift = bug; ex. termene fabrica candva D100 pe PFA).
      - datorate: declaratiile cu termen in fereastra (fapt cunoscut).
      - neclar:   declaratiile pe care NU le pot stabili fiindca lipseste un atribut din vector
                  (fiecare cu {tip, cauza}). Se afiseaza GRI, cu buton catre Vectorul fiscal.
    vector = dict cu regim_fiscal, platitor_tva, tip_decont, operatiuni_ic, partida_simpla, tva_data_inceput
             (oricare poate fi None; partida_simpla derivat de caller din tip_firma, ca la semafor).
    d390_fapt = callback optional (an, luna) -> bool|None pentru D390 pe FAPT lunar (nu bifa statica):
             True=luna cu operatiuni IC -> datorat; False=luna inchisa fara -> nu se datoreaza (cu temei);
             None=luna deschisa -> apelantul decide dupa directie (jos): semafor gri, termene afiseaza.
             d390_fapt=None (implicit) -> comportament vechi (bifa operatiuni_ic decide), apara matricea de 64.
    d100_fapt = callback optional (an, luna_final_trim) -> bool|None pentru D100 micro pe FAPT (baza de venituri),
             simetric cu d390_fapt/d112_fapt. D100 pe zero e STRUCTURAL invalid la DUKIntegrator (sectiunea
             <obligatie> obligatorie >=1, anaf_surse/d100_struct_anaf.txt) -> un trimestru INCHIS fara venituri NU
             are D100 de depus (nu e restanta falsa). True=are baza venituri -> restanta; False=trimestru inchis
             fara venituri (si fara facturi nefacturate) -> neaplic cu temei; None=nu se poate sti (ex. facturi
             necontabilizate) -> emit (reminder). Consultat DOAR pe restante (jos None, termen<azi); obligatia
             curenta/viitoare se emite normal. d100_fapt=None (implicit) -> comportament vechi (regim decide),
             apara matricea de 64. Gateaza DOAR micro (impozit pe venituri); profit (D101) neatins.
    """
    azi = azi or azi_ro()   # [fus] verdict de zi (lipsa vs urmarit) = zi RO
    an = azi.year
    # ultima luna INCHISA (perioada de raportare curenta pt D390 pe fapt) - relativ la azi
    ultima_inchisa = (an - 1, 12) if azi.month == 1 else (an, azi.month - 1)
    limita = azi + datetime.timedelta(days=sus_zile)
    datorate, neclar, neaplicabile = [], [], []

    def _in_fereastra(term):
        # sursa UNICA de adevar pentru 'ce intra in fereastra' (jos optional, sus obligatoriu)
        return (jos is None or term >= jos) and term <= limita

    # D2: perioadele candidate pornesc de la decembrie / T4 al anului precedent (termen 25 ian
    # an curent), altfel decembrie an-1 e invizibil PERMANENT (in an-1 termenul e viitor, in an
    # bucla nu-l acopera). Filtrul term<=limita taie singur ce e in viitor.
    # [T4] +an+1: fereastra de termene (60z) poate trece in anul urmator (dec -> termene in ian/feb an+1);
    # bucla veche an=azi.year le rata. Filtrul _in_fereastra e sursa unica de adevar - supra-generarea NU
    # adauga fals la semafor (fereastra de 7z taie orice perioada an+1). Vezi test_termene decembrie 15/28.
    per_luni = [(an - 1, 12)] + [(an, m) for m in range(1, 13)] + [(an + 1, m) for m in range(1, 13)]
    per_trim = ([(an - 1, 4, 12)]
                + [(an, tri, lf) for tri, lf in enumerate([3, 6, 9, 12], start=1)]
                + [(an + 1, tri, lf) for tri, lf in enumerate([3, 6, 9, 12], start=1)])

    # [tip_lowercase] tip = CHEIE de join (canonic lowercase, ca dispecerul/CHEIE_DUK); forma ANAF
    # uppercase traieste in CHEIE_DUK + se face upper() DOAR la randare, nu in coloana. Vezi DECIZII.
    def adauga(tip, a, luna_perioada, perioada_txt, tip_scad, incert=False, fapt=None):
        term = _termen(a, luna_perioada, tip=tip_scad)
        if _in_fereastra(term):
            item = {"tip": tip.lower(), "an": a, "luna": luna_perioada,
                    "termen": term.isoformat(), "perioada": perioada_canonica(a, luna_perioada, _fel_din_text(perioada_txt))}
            if incert:
                item["incert"] = True   # [P4] perioada DESCHISA (D390 posibil, nu ferm) -> marcaj gri-semafor in UI
            if fapt:
                item["fapt"] = fapt     # [Retest 2 pct.9] pe ce se bazează obligația (ca la D301)
            datorate.append(item)

    # [P3 / R2′ 21.08.2026] Fiecare producator isi NUMESTE felul afirmatiei; nu se deduce din campuri.
    # Sapte producatori in loc de trei, fiindca numele lor E declaratia: `gri_fereastra` spune ca
    # necunoasterea acopera toata fereastra evaluata, `neaplic_fapt` spune ca e un fapt pe o perioada
    # anume si CERE temeiul completitudinii. Domeniul nu se mai deduce la randare din nimic.
    _dom_de = "%04d-12" % (an - 1)          # fereastra evaluata incepe la dec. anului precedent

    def gri_fereastra(tip, cauza):
        """Necunoastere pe toata fereastra evaluata (vector incomplet, periodicitate necunoscuta)."""
        neclar.append(_af.afirmatie("necunoastere", tip.lower(), cauza,
                                    domeniu_de=_dom_de, domeniu_pana=None))

    def gri_luna(tip, a, m, cauza):
        """Necunoastere pe o LUNA anume (perioada inca deschisa, evidenta incompleta)."""
        neclar.append(_af.afirmatie("necunoastere", tip.lower(), cauza,
                                    domeniu_de="%04d-%02d" % (a, m), domeniu_pana="%04d-%02d" % (a, m)))

    def gri_an(tip, a, cauza):
        """Necunoastere pe un AN (existenta/activitatea firmei in anul ala)."""
        neclar.append(_af.afirmatie("necunoastere", tip.lower(), cauza,
                                    domeniu_de="%04d-01" % a, domeniu_pana="%04d-12" % a))

    def neaplic_statut(tip, motiv, statut, statut_din=None):
        """Obligatia nu exista cat tine un STATUT (forma juridica, regim TVA). Relatie, nu interval:
        capatul de sus e deschis prin natura afirmatiei."""
        neaplicabile.append(_af.afirmatie("statut", tip.lower(), motiv,
                                          statut=statut, statut_din=statut_din))

    def neaplic_fapt(tip, a, luna_p, motiv, temei_completitudine, fel="luna"):
        """Fapt constatat pe o perioada ANUME. Temeiul completitudinii e OBLIGATORIU: un fapt negativ
        („nicio operatiune IC in luna") se sprijina pe ce ne face sa credem ca am vazut tot."""
        neaplicabile.append(_af.afirmatie("fapt", tip.lower(), motiv, an=a, luna=luna_p,
                                          perioada=perioada_canonica(a, luna_p, fel),   # [Retest 2 pct.14]
                                          temei_completitudine=temei_completitudine))

    # [C - regula 4] declaratie de EXISTENTA (D100/D101/D406-neplatitor): o RESTANTA pe un an in care NU pot
    # demonstra ca firma exista/era activa NU se emite ca lipsa (verdict nesustinut) -> GRI "necunoscut
    # declarat" o data pe (declaratie, an). existenta_fapt(an) -> "da" (activitate demonstrabila, emite) sau
    # MOTIV (string gri). None in teste/matrice -> comportament vechi. Doar restantele (termen < azi) se
    # filtreaza (jos None); obligatia curenta/viitoare (termen >= azi) se emite normal.
    _gri_ex = set()
    def _adauga_existenta(tip, a, luna_perioada, perioada_txt, tip_scad):
        if existenta_fapt is not None and jos is None and _termen(a, luna_perioada, tip=tip_scad) < azi:
            st = existenta_fapt(a)
            if st != "da":
                k = (tip.lower(), a)
                if k not in _gri_ex:
                    _gri_ex.add(k)
                    gri_an(tip, a, st)
                return
        adauga(tip, a, luna_perioada, perioada_txt, tip_scad)

    def _adauga_d100(a, luna_final, perioada_txt, cu_baza_venituri=True):
        # [#d100_fapt - audit tenant_006 18.08.2026] D100 micro pe FAPT (baza venituri), simetric cu d390_fapt.
        # Intai poarta de EXISTENTA (an nedemonstrabil -> gri, ca _adauga_existenta). Apoi, pe RESTANTE (jos None,
        # termen<azi), poarta de VENITURI: un trimestru INCHIS fara venituri NU are D100 (nil-ul D100 e structural
        # invalid la DUK - sectiunea <obligatie> obligatorie). d100_fapt False -> neaplic (nu restanta falsa);
        # True/None -> emit. Obligatia curenta/viitoare (termen>=azi) se emite normal (reminder), fara poarta.
        if existenta_fapt is not None and jos is None and _termen(a, luna_final, tip="d100") < azi:
            st = existenta_fapt(a)
            if st != "da":
                k = ("d100", a)
                if k not in _gri_ex:
                    _gri_ex.add(k)
                    gri_an("d100", a, st)
                return
        # [deficiența 376, 18.10.2026] la impozitul pe profit poarta de venituri NU se aplică: trimestrul cu pierdere se declară cu 0
        # (OPANAF 587/2016 anexa 4 pct.3.1.2: „În situația în care, în perioada de raportare s-a înregistrat pierdere fiscală [...] la
        # rândul 1 din formular se va înscrie cifra 0”) — `cu_baza_venituri=False`
        if cu_baza_venituri and d100_fapt is not None and jos is None and _termen(a, luna_final, tip="d100") < azi:
            if d100_fapt(a, luna_final) is False:
                neaplic_fapt("D100", a, luna_final,
                    "D100 nu se datorează pe %s — fără venituri în trimestru (bază 0). Impozitul pe veniturile "
                    "microîntreprinderilor se declară numai pentru trimestrele cu venituri; declarația fără "
                    "obligație e respinsă de validatorul ANAF (secțiunea obligație e obligatorie)." % perioada_canonica(a, luna_final, "trim"),
                    temei_completitudine="trimestrul nu are nici venituri, nici facturi emise — nu doar venituri 0; "
                                         "dacă evidența nu putea spune, declarația ar fi rămas datorată", fel="trim")
                return
            # True (are bază) sau None (nu se poate ști, ex. facturi necontabilizate) -> emit (reminder)
        adauga("D100", a, luna_final, perioada_txt, "d100")

    def emite_tva(tip, tip_scad, cauza_periodicitate, marginit=False, perioada=perioada_tva_tip):
        """Emite `tip` pe perioada fiscala TVA (lunar/trimestrial dupa tip_decont). tip_decont necunoscut la
        un platitor -> gri cu cauza (principiul D3). [B1] marginit=True (D300/D394): sare perioadele DE
        DINAINTE de inregistrarea in scopuri de TVA (tva_inreg, fapt ANAF) - nu sunt restante, nu apar deloc."""
        def _dupa_inreg(a, luna_final):     # perioada e datorata daca firma era inregistrata pana la finalul ei
            return not (marginit and tva_inreg and (a, luna_final) < tva_inreg)
        # [ruptura seed<->control 14.08.2026] tip_decont vine ca litera ("T"/"L" - seed/generatoare) SAU
        # cuvant intreg ("trimestrial"/"lunar" - calea de productie vector_fiscal_api). Egalitatea stricta pe
        # cuvant respingea litera -> gri "necompletat" la TOTI platitorii seed. Normalizam prin acelasi
        # perioada_tva_tip ca generatoarele (imun la ambele conventii).
        try:
            d = perioada({"tip_decont": tip_decont, "platitor_tva": True})    # "T"/"L"/"S"/"A" sau ridica
        except ValueError:
            gri_fereastra(tip, cauza_periodicitate)
            return
        # [A - regula 4] platitor CU marginit dar FARA data de inregistrare TVA cunoscuta (tva_inreg None):
        # nu pot demonstra DE CAND e inregistrata -> NU emit RESTANTA pe lunile trecute (verdict nesustinut).
        # Suprim restanta necunoscuta si emit UN singur GRI "necunoscut declarat"; obligatia curenta/viitoare
        # (termen >= azi, in fereastra) se emite normal. Doar la semafor (jos None): la termene (jos set,
        # privire inainte) restantele-s deja excluse de fereastra, deci nimic de gri-uit.
        necunoscut_data = marginit and tva_inreg is None and jos is None
        supr = [False]
        def _emite(a, luna_final, txt):
            if necunoscut_data and _termen(a, luna_final, tip=tip_scad) < azi:
                supr[0] = True   # restanta pe luna necunoscuta -> suprimata; GRI o data mai jos
                return
            adauga(tip, a, luna_final, txt, tip_scad)
        if d == "T":
            for a, tri, lf in per_trim:
                if _dupa_inreg(a, lf):
                    _emite(a, lf, f"T{tri}")
        elif d == "L":
            for a, m in per_luni:
                if _dupa_inreg(a, m):
                    _emite(a, m, _LUNI_NUME[m])
        else:
            gri_fereastra(tip, cauza_periodicitate)   # S/A: periodicitate TVA neuzuala, nesuportata in semafor
            return
        if necunoscut_data and supr[0]:
            gri_fereastra(tip, "necunoscut declarat: nu se poate demonstra de când e firma înregistrată în scopuri de TVA "
                     "pentru restanțele trecute — completați „Data înregistrării în scopuri de TVA” "
                     "în Vectorul fiscal.")

    platitor_tva = vector.get("platitor_tva")
    tip_decont = vector.get("tip_decont")
    regim_fiscal = vector.get("regim_fiscal")
    operatiuni_ic = vector.get("operatiuni_ic")
    inreg_art317 = vector.get("inreg_art317")   # [art.317] inregistrare speciala scopuri TVA -> D390 satisfiabil la neplatitor
    # [B1] (an, luna) de la care D300/D394 se datoreaza = inceperea inregistrarii TVA (fapt ANAF). None = fara margine.
    _tvi = vector.get("tva_data_inceput")
    if hasattr(_tvi, "year"):
        tva_inreg = (_tvi.year, _tvi.month)
    elif isinstance(_tvi, str) and len(_tvi) >= 7:
        tva_inreg = (int(_tvi[:4]), int(_tvi[5:7]))
    else:
        tva_inreg = None
    # partida_simpla (PFA/II/PFL): derivat din tip_firma prin migrare_api.regim_contabil (fapt UNIC, NU
    # atribut nou). D406: PFA/persoane fizice sunt excluse NECONDITIONAT (OPANAF 407/2025 Anexa 5 pct.4 lit.a);
    # nici PFA in partida dubla nu datoreaza (conditia de partida dubla e doar la lit.n asociatii). DECIZII 23.07.
    partida_simpla = bool(vector.get("partida_simpla"))

    # D300 TVA — depinde de platitor_tva (DACA datoreaza) + tip_decont (PERIODICITATEA)
    if platitor_tva is None:
        gri_fereastra("D300", "Plătitor de TVA necompletat în Vectorul fiscal — nu se poate ști dacă datorezi D300.")
    elif platitor_tva:
        emite_tva("D300", "d300", "Tip decont TVA necompletat — nu se poate ști periodicitatea D300 (lunar/trimestrial).", marginit=True)
    # platitor_tva == False -> nu se datoreaza D300 (cunoscut)

    # D394 informativa livrari/achizitii nationale — doar platitori normali de TVA (art.316),
    # periodicitate = perioada fiscala TVA. Termen 30 luna urmatoare (scadente.py d394).
    # OPANAF 3769/2015, actualizat OPANAF 2194/2025.
    if platitor_tva is None:
        gri_fereastra("D394", "Plătitor de TVA necompletat — nu se poate ști dacă datorezi D394.")
    elif platitor_tva:
        emite_tva("D394", "d394", "Tip decont TVA necompletat — nu se poate ști periodicitatea D394.", marginit=True)
    # neplatitor -> fara D394

    # D112 salariati (lunar) — datorat per-luna DOAR daca firma avea >=1 salariat ACTIV in luna respectiva.
    # [#6] are_salariati era un snapshot boolean pe CURRENT_DATE aplicat la TOATE lunile -> o firma cu primul
    # salariat angajat la mijloc de an primea D112 restant pe lunile de dinainte de angajare. d112_fapt =
    # callback (an, luna)->bool dat de evalueaza_firma (are conn_schema); None in teste/matrice -> comportament
    # vechi (are_salariati boolean pe toate lunile, apara matricea de 64). Simetric cu d390_fapt.
    # [AC863] opțiunea D112 trimestrial (CF art. 147 alin. (4)–(5), (8)), din perioadele «112» ale vectorului: în lunile în care
    # periodicitatea în vigoare la sfârșitul lunii e «trimestrial», D112 se depune o dată pe trimestru (luna a treia, cu lunile lui);
    # fără perioade, regula de bază: lunar.
    from core import vector_fiscal_perioade as _vp112
    _per112 = vector.get("d112_perioade") or []
    def _luni_112():
        for a, m in per_luni:
            per = _vp112.periodicitate_din(_per112, _sfarsit_luna(a, m)) if _per112 else None
            if per == "trimestrial":
                if m % 3 == 0:
                    yield a, m, f"T{m // 3}", (m - 2, m - 1, m)
                continue
            yield a, m, _LUNI_NUME[m], (m,)
    if d112_fapt is None:
        if are_salariati:
            for a, m, txt, _l in _luni_112():
                adauga("D112", a, m, txt, "d112")
    else:
        for a, m, txt, luni in _luni_112():
            term = _termen(a, m, tip="d112")
            if _in_fereastra(term) and any(d112_fapt(a, x) for x in luni):   # interogam faptul DOAR pentru lunile din fereastra
                adauga("D112", a, m, txt, "d112")

    # D100 (micro, trimestrial) / D101 (profit, anual) — declaratii de PERSOANA JURIDICA (impozit micro/
    # profit). PFA/partida simpla NU le datoreaza: impozitul pe venit PFA se depune prin Declaratia unica
    # (D212), rutata separat (rip_api/d212_engine). Deci "nu se datoreaza" (cunoscut), NU gri. Vezi DECIZII 23.07.
    if partida_simpla:
        neaplic_statut("D100", _NEAP_FORMA_SIMPLA["d100"], statut="partida_simpla")   # [G1]
        neaplic_statut("D101", _NEAP_FORMA_SIMPLA["d101"], statut="partida_simpla")
    elif regim_fiscal is None:
        cauza_r = "Regim fiscal necompletat — nu se poate ști dacă datorezi D100 (micro) sau D101 (profit)."
        gri_fereastra("D100", cauza_r)
        gri_fereastra("D101", cauza_r)
    else:
        regim = regim_fiscal.strip().lower()
        if regim == "micro":
            for a, tri, lf in per_trim:
                _adauga_d100(a, lf, f"T{tri}")
        elif regim == "nonprofit":
            # [AC863] organizația nonprofit: impozitul pe profit se declară și se plătește ANUAL (CF art. 41 alin. (5) lit. a)), în D101, până la
            # termenul art. 42 — fără D100 trimestrial
            _adauga_existenta("D101", an - 1, 12, f"anual {an-1}", "d101")
        elif regim == "profit":
            # [deficiența 376, 18.10.2026 — R95] D100 cod 103 pe trimestrele I–III: CF art.41 alin.(1) „Calculul, declararea și plata
            # impozitului pe profit [...] se efectuează trimestrial, până la data de 25 inclusiv a primei luni următoare încheierii
            # trimestrelor I-III. Definitivarea [...] până la termenul de depunere a declarației [...] prevăzut la art. 42” — T4 se
            # definitivează în D101. Sistemul anual cu plăți anticipate (art.41 alin.(2)) e o opțiune pe care vectorul nu o ține:
            # nedeclarată, se aplică regula de bază.
            for a, tri, lf in per_trim:
                if tri <= 3:
                    _adauga_d100(a, lf, f"T{tri}", cu_baza_venituri=False)
            # D101 pentru anul precedent, termen 25 iunie an curent (scadente; existenta an-1 demonstrabila -> altfel gri)
            _adauga_existenta("D101", an - 1, 12, f"anual {an-1}", "d101")

    # D390 operatiuni intracomunitare — pe FAPT lunar (nu obligatie fixa). Se depune NUMAI pentru lunile in care ia
    # nastere exigibilitatea operatiunilor IC (instr. completare D390, anexa OPANAF 705/2020 anexa 2 pct.1.2 (anterior OPANAF 394/2017, abrogat)).
    # FAPTUL PRIMEAZA: d390_fapt=True -> datorat INDIFERENT de bifa operatiuni_ic; bifa conteaza DOAR cand faptul e
    # None (luna deschisa, nu se poate sti inca). Fara callback (matrice/teste) -> bifa decide (compat istoric).
    if d390_fapt is None:
        # COMPAT — comportament istoric NESCHIMBAT (matricea de 64 il apara): bifa decide.
        if operatiuni_ic is None:
            gri_fereastra("D390", "Operațiuni intracomunitare necompletat — nu se poate ști dacă datorezi D390.")
        elif operatiuni_ic:
            if platitor_tva:
                for a, m in per_luni:
                    adauga("D390", a, m, _LUNI_NUME[m], "d390")
            elif inreg_art317:
                for a, m in per_luni:
                    adauga("D390", a, m, _LUNI_NUME[m], "d390")   # [art.317] neplatitor inregistrat -> datorat
            else:
                gri_fereastra("D390", "D390 se depune de persoanele înregistrate conform art. 316 sau art. 317 "
                            "(OPANAF 705/2020, pct. 1.1). Firma nu are marcată înregistrarea art. 317 în profil — "
                            "completați-o dacă firma e înregistrată.")
        # operatiuni_ic False -> nimic (istoric)
    elif platitor_tva:                          # art. 316: FAPTUL primeaza; bifa decide doar pe luna deschisa
        for a, m in per_luni:
            term = _termen(a, m, tip="d390")
            if not _in_fereastra(term):
                continue                        # in afara ferestrei -> nici nu intrebam faptul (economie interogari)
            fapt = d390_fapt(a, m)
            if fapt is True:
                # [17.5-X, 484] profil „fără IC” vs facturi IC reale: firma apare O SINGURĂ DATĂ, la «De urmărit», cu UN motiv care spune și nepotrivirea
                # cu profilul (înainte: și un rând la «Nu se poate verifica», care contrazicea «De urmărit»)
                adauga("D390", a, m, _LUNI_NUME[m], "d390",     # datorat, INDIFERENT de bifa
                       fapt=f"operațiuni intracomunitare înregistrate în {perioada_canonica(a, m, 'luna')}"
                            + ("; profilul firmei spune fără operațiuni intracomunitare — corectează în Date firmă" if operatiuni_ic is False else ""))
            elif fapt is False:
                # luna INCHISA fara operatiuni -> nu se datoreaza (cost asimetric: restanta falsa = acuzatie).
                # Semafor confirma cu temei doar pe ULTIMA luna inchisa; termene skip tacit.
                if jos is None and (a, m) == ultima_inchisa:
                    # [21.08.2026] POARTA INTARITA: „luna inchisa" inseamna doar ca luna calendaristica
                    # s-a terminat, NU ca evidenta e completa. Daca stim de documente in asteptare pe
                    # luna aia, nu AFIRMAM absenta - dar nici nu convertim toata clasa in necunoastere:
                    # gri doar pe lunile cu semnal CONCRET (vezi d390.evidenta_incompleta).
                    _inc = d390_incomplet(a, m) if d390_incomplet else None
                    if _inc:
                        gri_luna("D390", a, m, _inc)
                    else:
                        neaplic_fapt("D390", a, m,
                            "D390 nu se datorează pe %s — nicio operațiune intracomunitară în lună. Se depune numai "
                            "pentru lunile în care ia naștere exigibilitatea (instr. completare D390, anexa OPANAF "
                            "705/2020 anexa 2 pct.1.2 (anterior OPANAF 394/2017, abrogat))." % perioada_canonica(a, m, "luna"),
                            temei_completitudine="lună calendaristică încheiată, confirmată doar pe "
                                                 "ultima lună închisă, fără documente primite de la "
                                                 "ANAF și neînregistrate pe ea")
            else:
                # None = luna DESCHISA -> BIFA decide (faptul nu se poate sti inca; cost asimetric: termen ascuns = amenda).
                if operatiuni_ic:               # profil declara IC -> nu putem exclude: termene afiseaza, semafor gri
                    if jos is not None:
                        adauga("D390", a, m, _LUNI_NUME[m], "d390", incert=True)   # [P4] perioada deschisa = posibil, nu ferm
                    else:
                        gri_luna("D390", a, m,
                                 "Perioada %s încă deschisă — nu se poate stabili încă exigibilitatea "
                                 "operațiunilor intracomunitare." % perioada_canonica(a, m, "luna"))
                elif operatiuni_ic is None:      # profil necompletat -> gri necompletat (doar semafor)
                    if jos is None:
                        gri_fereastra("D390", "Operațiuni intracomunitare necompletat — nu se poate ști dacă datorezi D390.")
                # operatiuni_ic False + luna deschisa -> profil declara fara IC -> nu emitem
    else:                                        # NEplatitor: D390 e neaplicabil PRIN FORMA pe fapt.
        # POARTA: faptul D390 (d390_fapt -> DB per luna) se consulta DOAR la platitori (art. 316). Un neplatitor nu are
        # D390 pe fapt - obligatia depinde de inregistrarea art. 317, pe care n-o urmarim (facturile IC nu o dovedesc).
        # Decizie pe FLAG, fara DB -> nu atinge tabele care pot lipsi la un tenant de partida simpla (ex. d301_operatiuni).
        if operatiuni_ic is None:
            gri_fereastra("D390", "Operațiuni intracomunitare necompletat — nu se poate ști dacă datorezi D390.")
        elif operatiuni_ic:                      # flag True -> art. 317: datorat daca inregistrat (pe lunile cu fapt), altfel gri
            if inreg_art317 and d390_luni_neplatitor:
                # [Retest 2, pct.9] „Restanțele D390 arată pe ce se bazează (lunile cu operațiuni intracomunitare), ca D301.”
                # Pe FAPT (d301_operatiuni + faptul D390 al lunii, [lotul 12, C155] — `control_incrucisat.d390_luni_neplatitor`): D390
                # se depune numai pentru lunile în care ia naștere exigibilitatea (instr. completare D390, anexa OPANAF 705/2020 anexa 2
                # pct.1.2).
                _luni = {}
                for a, m in per_luni:
                    if m in _luni.setdefault(a, d390_luni_neplatitor(a)):
                        adauga("D390", a, m, _LUNI_NUME[m], "d390",
                               fapt=f"operațiuni intracomunitare înregistrate în {perioada_canonica(a, m, 'luna')}")
            elif inreg_art317:
                for a, m in per_luni:
                    adauga("D390", a, m, _LUNI_NUME[m], "d390")
            else:
                gri_fereastra("D390", "D390 se depune de persoanele înregistrate conform art. 316 sau art. 317 "
                            "(OPANAF 705/2020, pct. 1.1). Firma nu are marcată înregistrarea art. 317 în profil — "
                            "completați-o dacă firma e înregistrată.")
        # operatiuni_ic False -> neplatitor fara IC declarate -> nimic (D390 neaplicabil prin forma)

    # D406 SAF-T — obligatorie tuturor din 2025 (mici de la 01.01.2025). Periodicitate:
    # la PLATITORII de TVA = perioada fiscala TVA (lunar/trimestrial); la NEplatitori =
    # TRIMESTRIAL (nu au perioada fiscala TVA). Sursa: OPANAF 1783/2021 Anexa nr.4,
    # verificat 17.07.2026 la legislatie.just.ro/public/DetaliiDocument/248326 ("Contribuabilii
    # care nu sunt inregistrati in scopuri de TVA transmit Declaratia D406 trimestrial").
    # Termen: ultima zi a lunii urmatoare perioadei (scadente.py d406).
    # PFA/II/PFL EXCLUSE NECONDITIONAT de la D406 (OPANAF 407/2025, Anexa 5 pct.4 lit.a), enumerare
    # neconditionata; conditia de partida dubla e DOAR la lit.n) pt asociatii fara scop patrimonial; pct.3
    # lit.s) vizeaza doar persoane juridice). Deci nici PFA in partida dubla nu datoreaza. Restul: dupa TVA.
    if partida_simpla:
        neaplic_statut("D406", _NEAP_FORMA_SIMPLA["d406"], statut="partida_simpla")   # [G1]
    elif platitor_tva is None:
        gri_fereastra("D406", "Plătitor de TVA necompletat — nu se poate ști periodicitatea D406.")
    elif platitor_tva:
        # [C2, 10.10.2026] perioada SAF-T din sursa unică (`common.perioada_d406_tip`): S/A depun D406 trimestrial (pct.2 teza a
        # doua) — până azi ieșea „gri, nesuportat”, ca decontul S/A.
        emite_tva("D406", "d406", "Tip decont TVA necompletat — nu se poate ști periodicitatea D406.", marginit=True,
                  perioada=perioada_d406_tip)
    else:
        for a, tri, lf in per_trim:   # neplatitor de TVA (partida dubla) -> trimestrial
            _adauga_existenta("D406", a, lf, f"T{tri}", "d406")

    return {"datorate": datorate, "neclar": neclar, "neaplicabile": neaplicabile}


def declaratii_datorate(vector, are_salariati, azi=None, *, d390_fapt=None, d112_fapt=None, existenta_fapt=None, d100_fapt=None, d390_incomplet=None, d390_luni_neplatitor=None):
    """Semaforul (privire inapoi): fereastra [restante ... azi+7], fara limita inferioara.
    Wrapper subtire peste obligatii_datorate - comportament NESCHIMBAT fara callback-uri de fapt
    (matricea de 64 il apara). d390_fapt/d112_fapt/existenta_fapt/d100_fapt = callback-uri pe fapt, date de
    evalueaza_firma (are conn_schema); None in teste/matrice."""
    return obligatii_datorate(vector, are_salariati, azi, d390_fapt=d390_fapt, d112_fapt=d112_fapt,
                              existenta_fapt=existenta_fapt, d100_fapt=d100_fapt,
                              d390_incomplet=d390_incomplet, d390_luni_neplatitor=d390_luni_neplatitor)


def _dmy(iso):
    """'YYYY-MM-DD' -> 'zz.ll.aaaa' (pentru motiv, text afisat)."""
    if not iso:
        return ""
    s = str(iso)[:10]
    return "%s.%s.%s" % (s[8:10], s[5:7], s[0:4]) if len(s) == 10 else s


def declaratii_fapt(conn_schema, schema, vector, azi, *, jos=None, sus_zile=PRAG_URMARIT_ZILE):
    """Declaratiile care se datoreaza pe FAPT, nu pe vector: D205 (dividende = rulaj 457) si D301
    (operatiuni IC pe luna). Citeste faptul prin PUNTEA din control_incrucisat (motoare separate -
    DECIZII 18.07 B: semaforul CHEAMA functia de fapt, n-o absoarbe). Intoarce {datorate, neaplicabile,
    neclar}; datorate poarta `fapt` (de ce se datoreaza)."""
    from core import control_incrucisat as _ci, scadente
    an = azi.year
    # [lotul 13, 538 / 591] `jos` / `sus_zile`: fereastra termenelor (privire înainte, `termene_api.termene_firma`); implicit, semaforul
    limita = azi + datetime.timedelta(days=sus_zile)
    datorate, neaplicabile, neclar = [], [], []
    platitor_tva = vector.get("platitor_tva")

    # D205 — anuala pentru anul precedent (termen ultima zi februarie an curent). Fapt: rulaj 457.
    Y = an - 1
    term205 = scadente.scadenta_data("d205", Y)
    if term205 <= limita and (jos is None or term205 >= jos):
        fapt205, are_note = _ci.dividende_distribuite(conn_schema, schema, Y)
        from core import d205 as _d205
        _prel205 = _d205.dividende_preluate(conn_schema, Y) if fapt205 else None
        if _prel205 and not _d205.completata_manual(conn_schema, schema, Y):
            # [lotul 11, decizia Costin 10.3, verbatim în DECIZII] „Semaforul D205 numără 457 preluat ca incomplet până la completarea
            # manuală.” Generarea automată e refuzată pe anul ăsta (`d205.refuz_preluate`): fără beneficiarii scriși manual D205 nu are
            # cum să fie „de depus” ca celelalte, deci stă la „nu se poate verifica”, cu motivul; depusă sau în coadă cu beneficiarii
            # manuali, redevine obligație obișnuită (verde la depunere).
            neclar.append(_af.afirmatie("necunoastere", "d205", _d205.motiv_incomplet_preluate(Y, _prel205),
                                        domeniu_de=f"{Y}-01", domeniu_pana=f"{Y}-12"))
        elif fapt205:   # [lotul 10, deciziile A și B] afirmația tipată: distribuite (și neplătite), plătite, preluate din balanță
            datorate.append({"tip": "d205", "an": Y, "luna": 12, "perioada": perioada_canonica(Y, 12, "an"),
                             "termen": term205.isoformat(), "fapt": fapt205["motiv"], "afirmatie": fapt205})
        elif are_note:
            # [absenta_observatie 21.08.2026 — a PATRA instanta a clasei, dupa cele trei D301 (R2')]
            # „niciun rulaj pe 457" NU e un fapt despre lume: e absenta unei inregistrari in registrul
            # NOSTRU. Poarta `are_note` cere o SINGURA nota validata pe an - o nota din ianuarie face
            # din tacerea restului anului un „fapt". Criteriul de separare e REMEDIUL (harta casetelor):
            # aici omul are de verificat DACA faptul a existat (hotarare AGA, extras de cont), nu de
            # completat un atribut - deci apartine lui „Nu se poate verifica", NICIODATA lui „Nu se datoreaza".
            # PROBA care a fortat reincadrarea (sonda R6, 21.08): BETA PROFIT (t8397) are D205/12-2025
            # DEPUS, in timp ce semaforul spunea ca nu se datoreaza. Depunerea e proba vie a incadrarii
            # gresite. PRECEDENT: tenant_006, unde acelasi tipar a produs „nu se datoreaza" pe o firma
            # cu achizitii intracomunitare REALE.
            neclar.append(_af.afirmatie(
                "absenta_observatie", "d205",
                domeniu_de=f"{Y}-01", domeniu_pana=f"{Y}-12",
                surse_consultate=f"registrul de note validate pe {Y} (rulaj cont 457)",
                motiv=f"D205 — nu se poate verifica: există note validate pe {Y}, dar niciun rulaj "
                                    f"pe contul 457 (dividende). Absența unei înregistrări nu dovedește "
                                    f"absența distribuirii — verifică hotărârea AGA și extrasul de cont "
                                    f"pentru {Y}."))
        else:
            neclar.append(_af.afirmatie(
                "necunoastere", "d205",
                f"D205 — nu se poate verifica: lipsesc note validate pe {Y} (nu se știe dacă s-au distribuit dividende)",
                domeniu_de=f"{Y}-01", domeniu_pana=f"{Y}-12"))

    # [17.5-K60, AC841] D100 al reținerilor la sursă (dividende plătite persoanelor fizice — 604, bacșiș — 690), pe luna faptului generator
    # înregistrat (nota validată 457 / 462 = 446), oricare ar fi periodicitatea impozitului pe profit / micro; termenul: 25 a lunii următoare
    # (structura D100, „L 25 a lunii urmatoare”), mutat la zi lucrătoare ca toate termenele (aceeași regulă ca D301 lunar)
    from core import d100 as _d100r
    _are_jurnal = False
    if conn_schema is not None:
        with conn_schema.cursor() as _c:
            _c.execute("SELECT to_regclass(%s)", ("%s.inregistrari_linii" % schema,))
            _r = _c.fetchone()
            _are_jurnal = bool(_r and (list(_r.values())[0] if isinstance(_r, dict) else _r[0]))
    for a, m in ([(an - 1, 12)] + [(an, mm) for mm in range(1, 13)]) if _are_jurnal else []:
        try:
            ret = _d100r.retineri_lunare(conn_schema, schema, a, m)
        except Exception:   # noqa: BLE001 — o citire ratată nu inventează și nu ascunde: se spune, o dată
            neclar.append(_af.afirmatie("necunoastere", "d100", "D100 lunar (rețineri la sursă) nu s-a putut verifica de la %02d/%d." % (m, a),
                                        domeniu_de="%04d-%02d" % (a, m), domeniu_pana=None))
            break
        if not ret:
            continue
        term = scadente.scadenta_data("d301", a, luna=m)
        if term <= limita and (jos is None or term >= jos):
            datorate.append({"tip": "d100", "an": a, "luna": m, "perioada": perioada_canonica(a, m, "luna"), "termen": term.isoformat(),
                             "retineri": True,
                             "fapt": "impozit reținut la sursă în %s: %s" % (perioada_canonica(a, m, "luna"), ", ".join(
                                 "%s %s lei" % ({"604": "dividende persoane fizice (604)", "690": "bacșiș (690)"}[o["cod_oblig"]],
                                                o["suma_dat"]) for o in ret))})

    # D301 — lunar, DOAR neplatitori de TVA cu operatiuni IC (fapt: tabelul d301_operatiuni pe luna).
    if platitor_tva is True:
        neaplicabile.append(_af.afirmatie(
            "statut", "d301",
            "D301 nu se datorează — firma e plătitoare de TVA (D301 e pentru neînregistrați în scopuri de TVA)",
            statut="platitor_tva", statut_din=None))
    else:
        # [ruptura D301<->facturi 14.08.2026] union: tabelul manual d301_operatiuni SI facturile IC primite
        # (fluxul normal). Altfel un neplatitor cu achizitii IC reale ca facturi primea "nicio operatiune IC".
        luni_an = {a: (_ci.d301_luni_operatiuni(conn_schema, schema, a)
                       | _ci.d301_luni_facturi_ic(conn_schema, schema, a)) for a in (an - 1, an)}
        vreo = False
        for a, m in [(an - 1, 12)] + [(an, mm) for mm in range(1, 13)]:
            if m in luni_an.get(a, set()):
                term = scadente.scadenta_data("d301", a, luna=m)
                if term <= limita and (jos is None or term >= jos):
                    datorate.append({"tip": "d301", "an": a, "luna": m, "perioada": perioada_canonica(a, m, "luna"),
                                     "termen": term.isoformat(),
                                     "fapt": f"operațiuni intracomunitare înregistrate în {perioada_canonica(a, m, 'luna')}"})
                    vreo = True
        if not vreo:
            # [absenta_observatie 20.08.2026] NU „nu se datorează", ci „nu pot verifica". Tabelul gol
            # nu e un fapt despre lume — e absența unei OBSERVAȚII în datele noastre, iar absența unei
            # înregistrări nu e absența unui fapt. Spre deosebire de d100_fapt/d390_fapt, calea asta
            # n-are NICIO verificare de completitudine: nici lună închisă, nici „nimic în așteptare".
            # PRECEDENT: pe tenant_006 exact asta a produs „nu se datorează" pe baza vectorului, în
            # timp ce firma avea achiziții intracomunitare REALE — verificam conformarea la vectorul
            # declarat, nu realitatea operațiunilor. Decis 20.08 (R2′), vezi DECIZII.
            neclar.append(_af.afirmatie(
                "absenta_observatie", "d301",
                surse_consultate="tabelul d301_operatiuni + facturile intracomunitare primite, pe "
                                 "anul curent și cel precedent",
                motiv="nu există nicio înregistrare de operațiune intracomunitară — "
                                    "verifică dacă firma a avut achiziții de la furnizori din UE "
                                    "(facturi primite, e-facturi, extrase). Absența înregistrărilor "
                                    "nu dovedește absența operațiunilor."))
    return {"datorate": datorate, "neaplicabile": neaplicabile, "neclar": neclar}


def _clasifica(datorate, depuse, azi):
    """Pur: din datorate + depuse -> (lipsa, urmarit, confirmate), FIECARE cu `motiv` (de ce culoarea,
    inclusiv verde). depuse: dict (tip,an,luna) -> data_depunere (date) sau None."""
    # [C1] motiv = doar ce NU e in antet (tip·perioada·termen se randeaza structurat in rand). Confirmate:
    # data depunerii + la/dupa termen (info noua). Lipsa/urmarit: DOAR faptul (D205/D301 "de ce e datorat");
    # statusul "nedepusa/termen depasit" e implicit din sectiune (Restante) + termenul rosu din antet.
    lipsa, urmarit, confirmate, cu_intarziere = [], [], [], []
    for d in datorate:
        cheie = (d["tip"], d["an"], d["luna"])
        fapt = d.get("fapt") or ""
        fapt_sufix = (" · " + fapt) if fapt else ""
        term = datetime.date.fromisoformat(d["termen"])
        e = dict(d)
        if cheie in depuse:
            dd = depuse[cheie]
            data_txt = (" " + _dmy(dd.isoformat())) if dd else ""
            tarziu = bool(dd) and dd > term
            la_termen = ("" if not dd else (" la termen" if not tarziu else " după termen"))
            e["motiv"] = f"Depusă{data_txt}{la_termen}{fapt_sufix}"
            # [09.08.2026] Depusă DUPĂ termen -> coş separat cu_intarziere, NU confirmate/La zi.
            # Faptul (dd>term) era deja în motiv, dar categoria o înghiţea la La zi -> "LA ZI (N)"
            # ascundea întârzierile. NU e restanţă (e depusă) -> _stare neatins, nu urcă pastila.
            (cu_intarziere if tarziu else confirmate).append(e)
        elif term < azi:
            e["motiv"] = fapt                 # restanta: temeiul e structurat (antet + sectiune); doar faptul e nou
            lipsa.append(e)
        else:
            e["motiv"] = fapt                 # de urmarit: idem
            urmarit.append(e)
    return lipsa, urmarit, confirmate, cu_intarziere


def depuneri_fara_obligatie(datorate, neaplicabile, neclar, depuse):
    """TRECEREA INVERSA (R6, 21.08.2026): peste `depuse`, nu peste `datorate`. PURA.

    `_clasifica` itereaza pe obligatii si consulta `depuse` ca DICTIONAR - deci o depunere care
    n-are obligatie pereche nu e VIZITATA niciodata. Nu e o omisiune, e o proprietate a formei:
    „nu se datoreaza" si „s-a depus" nu se ciocneau nicaieri, deci o contradictie era invizibila
    PRIN CONSTRUCTIE. Masurat pe baza (17 firme): 7 depuneri contraziceau un „nu se datoreaza".

    Intoarce lista de {tip, an, luna, data, fel, mesaj}:
      fel="contrazice"  depunere pe o perioada declarata NEAPLICABILA. Cele doua afirmatii nu pot
                        fi amandoua adevarate. Semnal, nu blocare - aceeasi forma ca `contradictie`
                        de la D390 (profil fara IC vs facturi IC reale).
      fel="opinie"      depunere pe un tip aflat in „nu pot verifica". NU stinge necunoasterea: ca
                        s-a depus dovedeste ca firma a CONSIDERAT ca datoreaza, nu ca a considerat
                        corect, si nu spune nimic despre perioadele in care N-A depus - care e chiar
                        intrebarea. Daca ar stinge-o, firma care a depus tot ar parea complet
                        verificata, desi ea e tocmai cea despre care nu stii daca a depus tot.
                        Se ARATA ca informatie; NU se numara ca obligatie stinsa.
    O depunere in afara ferestrei `datorate` nu e niciuna: fereastra e o alegere de AFISARE, nu o
    afirmatie despre obligatie.

    MESAJUL nu citeaza motivul; citatul sta separat, in `motiv_citat`. Pe ecran motivul e randat
    imediat deasupra semnalului, iar citatul il dubla - acelasi paragraf de patru randuri de doua ori
    la rand, vazut in captura. Consumatorii care NU afiseaza motivul (audit_tenant) il compun ei.

    PERIOADA se scrie „luna/an", nu „decembrie 2025": pentru declaratiile trimestriale/anuale luna
    din inregistrare e ANCORA de codificare ANAF (D394 T3 -> luna 09), nu luna calendaristica. A o
    traduce in nume de luna ar repeta exact misdiagnosticul D394/003.
    """
    dat = {(d["tip"], d["an"], d["luna"]) for d in datorate}
    neap_per = {(n["tip"], n.get("an"), n.get("luna")) for n in neaplicabile if n.get("an")}
    neap_tip = {n["tip"] for n in neaplicabile if not n.get("an")}
    # Motivul se ia de la INTRAREA POTRIVITA, nu de la prima cu acelasi tip. Prima versiune tinea un
    # dictionar pe tip si a produs „D100 pe 3/2026 ... nu se datoreaza: «nu se datoreaza pe T4 2025»" -
    # un mesaj care citeaza alta perioada, adica exact clasa de defect pe care gardul asta o vaneaza.
    motive_per, motive_tip = {}, {}
    for n_ in list(neaplicabile) + list(neclar):
        m_ = (n_.get("motiv") or n_.get("cauza") or "").strip()
        if n_.get("an"):
            motive_per[(n_["tip"], n_.get("an"), n_.get("luna"))] = m_
        else:
            motive_tip.setdefault(n_["tip"], m_)

    def _motiv(t_, an_, luna_):
        return motive_per.get((t_, an_, luna_)) or motive_tip.get(t_) or "—"

    neclar_tip = {n["tip"] for n in neclar}

    out = []
    for (tip, an, luna), data in sorted(depuse.items(), key=lambda k: (str(k[0][0]), k[0][1] or 0, k[0][2] or 0)):
        t = (tip or "").lower()
        if (t, an, luna) in dat:
            continue                       # are obligatie pereche - o trateaza _clasifica
        per = "%s/%s" % (luna, an)
        d_txt = (" (%s)" % _dmy(data.isoformat())) if data else ""
        if (t, an, luna) in neap_per or t in neap_tip:
            out.append({"tip": t, "an": an, "luna": luna, "data": data, "fel": "contrazice",
                        "motiv_citat": _motiv(t, an, luna),
                        "mesaj": ("Neconcordanță în iConta: %s pe perioada marcată %s e depusă%s, deși "
                                  "motivul înregistrat spune că nu se datorează — cele două nu pot fi "
                                  "amândouă adevărate. Nu e o greșeală a ta și n-ai ce retrage: cel mai "
                                  "probabil motivul nostru e greșit." % (t.upper(), per, d_txt))})
        elif t in neclar_tip:
            out.append({"tip": t, "an": an, "luna": luna, "data": data, "fel": "opinie",
                        "motiv_citat": _motiv(t, an, luna),
                        "mesaj": ("%s pe perioada marcată %s e depusă%s. Cineva a considerat că se "
                                  "datorează — e o informație în plus, nu un răspuns: nu spune nimic "
                                  "despre perioadele în care nu s-a depus."
                                  % (t.upper(), per, d_txt))})
    return out


def _stare(lipsa, urmarit, neclar):
    """Prioritate: rosu (restanta cunoscuta) > galben (termen apropiat) > gri (nu pot sti) > verde.
    Gri nu poate fi ascuns ca verde."""
    if lipsa:
        return "rosu"
    if urmarit:
        return "galben"
    if neclar:
        return "gri"
    return "verde"


def constatare_regim_tva(local, anaf, data=None):
    """[F180] Constatare 'Regim TVA vs ANAF' din platitor_tva(local) vs snapshot ANAF(anaf).
    PURA. Contract control_incrucisat: stare(verde/rosu/gri) + temei + limita, iar pe rosu
    +mesaj +remediu (investigatie — NICIODATA buton auto pe regimul fiscal). Vezi DECIZII 22.07 F180."""
    st = _fp.stare_tva_anaf(local, anaf)
    _txt = lambda b: "plătitoare TVA" if b else "neplătitoare TVA"
    data_txt = data.isoformat() if hasattr(data, "isoformat") else (data or "—")
    c = {"eticheta": "Regim TVA vs ANAF", "stare": st, "local": local, "anaf": anaf,
         "data_anaf": data_txt,
         "temei": "Plătitor de TVA setat manual în firmă vs. starea din snapshot ANAF v9 (scpTVA)."}
    if st == "gri":
        c["mesaj"] = "Regimul TVA nu a fost comparat cu ANAF (fără snapshot)."
        c["limita"] = ("Fără valoare ANAF stocată — se populează la onboarding sau la "
                       "salvarea regimului TVA.")
    elif st == "verde":
        c["mesaj"] = "Regimul TVA din iConta coincide cu ANAF."
        c["limita"] = ("Comparat cu snapshot ANAF de la %s; ANAF poate fi în urmă cu o "
                       "mențiune recentă." % data_txt)
    else:  # rosu
        c["mesaj"] = ("Regim TVA în iConta: %s; la ANAF: %s (snapshot %s)."
                      % (_txt(local), _txt(anaf), data_txt))
        c["limita"] = ("Comparat cu snapshot ANAF de la %s; ANAF poate fi în urmă cu o "
                       "mențiune recentă." % data_txt)
        c["remediu"] = {"fel": "investigatie",
                        "actiune": ("Verifică în SPV statutul de plătitor TVA. Corectează Vectorul "
                                    "fiscal dacă valoarea din iConta e greșită, sau depune mențiuni la ANAF.")}
    return c


def limite_verificarii(azi, jos=None, sus_zile=PRAG_URMARIT_ZILE, vc=None, inchide_luni=None):
    """[P4, 21.08.2026] CE NU POATE SPUNE verificarea asta. DESIGN_SYSTEM cap.25.4.

    DE CE EXISTĂ. Câmpul `limita` există de mult pe constatări — dar se randează DOAR când există o
    constatare. Pe o firmă curată limitele dispar, adică exact când verdictul e cel mai ușor de citit
    greșit: verdele arată ca „am verificat tot" fiindcă n-are nimic sub el care să spună ce nu.
    E aceeași eroare ca `absenta_observatie`, mutată un nivel mai sus.

    CE NU INTRĂ (asta o salvează de la a fi coș de gunoi):
      - necunoașterea legată de un OBIECT rămâne lângă obiect („Nu se poate verifica", cu tipul și perioada);
      - datoriile noastre de dezvoltare (xfail) — sunt ale noastre, nu ale contabilului.
    Intră doar ce nu poate afirma INSTRUMENTUL, indiferent de date. E despre CAPACITATE.

    NU SE SCRIE DE MÂNĂ. Se compune: acoperirea (constantă, ține de ce compară semaforul), perimetrul
    (calculat din fereastra reală) și limitele DECLARATE de fiecare verificator prezent în payload.
    Un text redactat separat ar descrie peste șase luni un instrument care s-a schimbat.

    Întoarce [{fel, text}] cu fel ∈ acoperire | perimetru | intarire.
    """
    limita_sus = azi + datetime.timedelta(days=sus_zile)
    de_la = jos.isoformat() if jos else ("%04d-12-01" % (azi.year - 1))
    out = [
        {"fel": "acoperire",
         "text": "Compar obligațiile cu evidența din iConta și cu declarațiile înregistrate aici. "
                 "Nu compar cu ce are ANAF în SPV: o declarație depusă direct la ANAF și "
                 "neînregistrată în aplicație nu apare ca depusă — o marchezi «depusă în afara iConta.eu»."},
        {"fel": "perimetru",
         "text": "Am privit perioada %s → %s. Surse: facturile, notele validate, e-Factura primită "
                 "și operațiunile intracomunitare înregistrate. Documentele care există doar pe "
                 "hârtie sau la client nu ajung aici."
                 % (_dmy(de_la), _dmy(limita_sus.isoformat()))},
    ]
    # Limitele DECLARATE de verificatorii prezenți — sursa lor, nu o repovestire.
    for cheie, v in sorted((vc or {}).items()):
        if isinstance(v, dict) and v.get("limita"):
            out.append({"fel": "acoperire", "text": v["limita"], "sursa": cheie})
    # Ce ar face afirmația mai tare — invitație, nu disclaimer.
    if not inchide_luni:
        out.append({"fel": "intarire",
                    "text": "Închide lunile pe facturi (Istoric facturi → Închide luna) și pot spune "
                            "„nu se datorează” cu acoperire, nu doar pe calendar."})
    return out


def inceput_tva_efectiv(cur, platitor_tva, inceput):
    """[17.5-K60, AC866] Data de la care se socotesc D300 / D394 pentru motorul obligațiilor, cu mesajul pentru contabil:
    -> (data sau None, mesaj sau None). Cu data înregistrării în scopuri de TVA în Date firmă: ea, fără mesaj. La plătitorul fără dată:
    ipoteza documentată și provizorie = luna preluării firmei în iConta (`luna_preluare.din_fapte`, același calcul ca termenele), cu mesajul
    care cere data reală; fără lună de preluare, nimic (restanțele rămân suprimate) și mesajul care cere data. Data reală a înregistrării nu
    se deduce din luna preluării: ipoteza se spune ca ipoteză, în ambele locuri în care s-ar vedea obligațiile (Datorate și Închidere lună)."""
    if not platitor_tva or inceput:
        return inceput, None
    from core import luna_preluare as _lp, repo_firma_profil as _rfp
    try:
        luna = _lp.din_fapte(_rfp.fapte_preluare(cur))
    except Exception:   # noqa: BLE001 — fără faptele preluării rămâne regula veche (suprimare + cererea datei)
        luna = None
    if luna and not hasattr(luna, "year"):   # `din_fapte` -> (an, lună)
        luna = datetime.date(int(luna[0]), int(luna[1]), 1)
    if luna:
        return luna.replace(day=1), (
            "Data înregistrării în scopuri de TVA lipsește din Date firmă: D300 și D394 se socotesc provizoriu de la luna preluării "
            "(%02d/%d), nu de la o dată dovedită. Completează în Date firmă › Vectorul fiscal data reală a înregistrării și confirm-o; "
            "lista se recalculează." % (luna.month, luna.year))
    return None, ("Data înregistrării în scopuri de TVA lipsește din Date firmă și firma n-are lună de preluare: nu se poate stabili de când "
                  "datorează D300 și D394. Completează în Date firmă › Vectorul fiscal data reală a înregistrării.")


def evalueaza_firma(conn_schema, conn_public, tenant_id, schema, azi=None, *, cu_reconciliere=True, luna_comparata=None):
    """
    Intoarce {stare, datorate, depuse, lipsa, urmarit, confirmate, neclar, neaplicabile}.
    stare: 'verde' / 'galben' / 'gri' / 'rosu'. Fiecare linie poarta `motiv` (pe orice culoare).
    Acopera 9/9: D100/D101/D112/D300/D390/D394/D406 (vector) + D205/D301 (fapt, punte control_incrucisat).
    conn_schema: search_path pe schema firmei; conn_public: public (declaratii_depuse).
    [C201, lotul 13] Într-o cerere, `conn_public` E `conn_schema` (aceeași conexiune, `db.get_conn(schema)`: căutarea e
    „schema firmei, public”, iar tabelele publice se citesc aici numai calificat, `public.*`). Două conexiuni ale aceleiași cereri
    făceau, cu o operație de structură pe firmă (`DROP SCHEMA`, o migrare), un blocaj pe care PostgreSQL nu-l vede.
    """
    azi = azi or azi_ro()   # [fus] verdict de zi (lipsa vs urmarit) = zi RO

    # vector + salariati
    with conn_schema.cursor() as cur:
        row = _repo.select_firma_profil(cur)
        vector = {}
        if row:
            from core.migrare_api import regim_contabil
            vector = {"regim_fiscal": row[0], "platitor_tva": row[1],
                      "tip_decont": row[2], "operatiuni_ic": row[3],
                      "platitor_tva_anaf": row[4], "platitor_tva_anaf_data": row[5],
                      "tip_firma": row[6],
                      # [B1] data inceperii inregistrarii TVA (fapt ANAF) -> margineste fereastra D300/D394
                      "tva_data_inceput": row[7], "inreg_art317": row[8],
                      # partida_simpla din regim_contabil (FAPTUL intr-un singur loc, nu recopiat). DECIZII 23.07.
                      "partida_simpla": regim_contabil(row[6]) == "simpla"}
            # [17.5-K60, AC866] plătitorul fără dată de început: ipoteza provizorie (luna preluării), spusă
            vector["tva_data_inceput"], vector["tva_inceput_mesaj"] = inceput_tva_efectiv(cur, row[1], row[7])
            # [AC863] opțiunea D112 (periodicitatea pe perioade, din vectorul fiscal)
            from core import vector_fiscal_perioade as _vp112
            vector["d112_perioade"] = _vp112.perioade(cur, None, "112")
        _repo.select_2(cur)
        are_sal = False
        if cur.fetchone()[0]:
            are_sal = _repo.select_salariati(cur)[0] > 0

    if not vector:
        return {"stare": "gri", "datorate": 0, "depuse": 0, "lipsa": [], "urmarit": [],
                "confirmate": [], "cu_intarziere": [], "neaplicabile": [],
                # [P3a, ratat la prima trecere si gasit masurand clasa pe 21.08] Randul asta e o
                # AFIRMATIE ca oricare alta: fara `fel` si fara domeniu ar fi picat garda hartii pe
                # prima firma cu vector gol care ajungea in scanare.
                "neclar": [_af.afirmatie(
                    "necunoastere", "—",
                    "Vector fiscal necompletat — nu se pot evalua obligațiile firmei.",
                    domeniu_de="%04d-12" % (azi.year - 1), domeniu_pana=None)],
                "limite": limite_verificarii(azi),
                # [P8] `mesaj` se DERIVA din afirmatia de mai sus, nu se scrie a doua oara: pana azi
                # erau doua surse ale aceluiasi lucru, si puteau sa se despartă la prima rescriere.
                "mesaj": "vector fiscal necompletat"}

    # [D390-fapt] semaforul intreaba faptul lunar (facturi IC + manual + d301), nu bifa statica operatiuni_ic.
    from core import d390 as _d390
    from core import control_incrucisat as _ci_sal
    _d390_fapt = lambda a, l: _d390.d390_are_operatiuni(conn_schema, schema, a, l, azi)
    # [#6] D112 pe FAPT lunar (salariat activ in luna), nu snapshot are_sal pe CURRENT_DATE.
    _d112_fapt = lambda a, l: _ci_sal.are_salariat_activ_luna(conn_schema, schema, a, l)
    # [C - regula 4] existenta/activitate demonstrabila pe an: creat_la (public.tenants) + activitate reala din
    # schema (facturi/salariati/note, prin puntea control_incrucisat.existenta_firma_an). D100/D101/D406-neplatitor
    # pe un an nedemonstrabil -> GRI "necunoscut declarat", NU restanta.
    with conn_public.cursor() as _curt:
        _rt = _repo.select_public(_curt, tenant_id)
        _creat_la = _rt[0] if _rt else None
    def _existenta_fapt(an):
        if _ci_sal.existenta_firma_an(conn_schema, schema, an):
            return "da"                                  # activitate reala in an -> restanta sustinuta
        if _creat_la and an < _creat_la.year:
            return ("necunoscut declarat: nu se poate demonstra că firma exista/era activă în %d — firma a fost "
                    "creată în aplicație în %d, iar pentru %d nu există facturi, salariați sau note." % (an, _creat_la.year, an))
        return ("necunoscut declarat: nu se poate demonstra că firma exista/era activă în %d — nu există facturi, "
                "salariați sau note pe %d în evidență; completați vectorul/activitatea firmei." % (an, an))
    def _d100_fapt(a, luna_final):
        # [#d100_fapt] D100 micro pe baza de venituri a trimestrului (aceeasi sursa ca generatorul d100:
        # pull + deriva_obligatii). True=are obligatie (venituri>0); False=trimestru fara venituri SI fara
        # facturi emise (genuin gol -> D100 pe zero = structural invalid la DUK, nu restanta); None=venituri 0
        # dar exista facturi emise (posibil necontabilizate) -> nu pot sti, emit reminder.
        from core import d100 as _d100
        from core.common import Perioada as _Per
        try:
            trim = (luna_final + 2) // 3
            per = _Per(a, trim=trim)
            obl, _det = _d100.obligatii_perioada(conn_schema, schema, per)   # sursa unica a obligatiilor D100 (micro: venituri)
            if obl:
                return True
            inc, sf = per.interval()
            with conn_schema.cursor() as _cf:
                nf = _repo.select_facturi(_cf, inc, sf)[0]
            return None if nf else False
        except Exception:
            # MASCA MOTIVATA: fail-safe DELIBERAT - daca nu pot calcula baza de venituri (pull/DB esueaza),
            # intorc None -> semaforul EMITE D100 (reminder), NU suprima. Suprimarea (neaplic) se face DOAR pe
            # False (fapt DEMONSTRAT fara venituri), niciodata pe o eroare de citire (ar ascunde o obligatie reala).
            return None
    # [21.08.2026] Inainte de a AFIRMA ca o luna n-a avut operatiuni IC, intrebam daca evidenta lunii
    # e completa cat putem sti (e-Facturi descarcate si neinregistrate). Poarta intarita, nu convertita.
    _d390_incomplet = lambda a, l: _d390.evidenta_incompleta_sau_neinchisa(conn_schema, schema, a, l)
    # [Retest 2 pct.9] neplătitorul înregistrat art.317: lunile cu operațiuni IC. [lotul 12, C155] faptul pe facturi e al D390 (și
    # prestările de servicii emise, CF art.325 alin.(1) lit.c), nu al D301 (numai achizițiile de bunuri primite)
    _d390_luni_neplat = lambda a: _ci_sal.d390_luni_neplatitor(conn_schema, schema, a, azi)   # noqa: E731
    rez = declaratii_datorate(vector, are_sal, azi, d390_fapt=_d390_fapt, d112_fapt=_d112_fapt,
                              existenta_fapt=_existenta_fapt, d100_fapt=_d100_fapt,
                              d390_incomplet=_d390_incomplet, d390_luni_neplatitor=_d390_luni_neplat)
    datorate = list(rez["datorate"])
    neclar = list(rez["neclar"])

    # D205/D301 pe fapt (punte)
    fapt = declaratii_fapt(conn_schema, schema, vector, azi)
    datorate += fapt["datorate"]
    # neaplicabile = D100/D101/D406 (partida simpla, din declaratii_datorate) + D205/D301 pe fapt.
    neaplicabile = list(rez.get("neaplicabile", [])) + fapt["neaplicabile"]
    neclar += fapt["neclar"]
    # [D2, comanda 14.3] firma cu cod de TVA românesc care n-a răspuns la „Înregistrată în regimul special OSS”: D398 apare „de lămurit”, cu trimitere directă
    # la Date firmă — nu lipsește tăcut din verificare. „Nu” -> nu apare; „Da” -> se judecă ca orice declarație
    if vector.get("platitor_tva") is True or vector.get("inreg_art317"):
        from core import declaratii_api as _da, repo_declaratii as _rd
        with conn_schema.cursor() as _cur:
            _oss = _rd.inregistrat_oss(_cur)
        if _da.starea_oss({"inregistrat_oss": _oss}) == "de_lamurit":
            neclar.append(_af.afirmatie("necunoastere", "d398", "D398: " + _da.DE_LAMURIT_OSS + ". Fără răspuns nu se știe dacă firma are D398 de depus "
                                        "(CF art.315 alin.(3)).", domeniu_de="%04d-%02d" % (azi.year, azi.month), domeniu_pana=None, ecran="date_firma", eticheta_ecran="Răspunde în Date firmă"))

    # [15.1-D, 3f/3k] nimic nu se datorează pentru perioade dinaintea înființării firmei (Date firmă › Data înființării): D101/2025 la o firmă înființată
    # pe 15.03.2026 nu e restanță. Același predicat ca „înainte de preluare” (o perioadă care cuprinde luna înființării SE datorează)
    from core import bilant_api as _ba_inf, luna_preluare as _lp_inf   # alias propriu: `_lp` e variabilă locală (importul de mai jos) în toată funcția
    with conn_schema.cursor() as _cur_inf:
        _infiintare = _ba_inf.data_infiintare(_cur_inf, schema)
    if _infiintare:
        datorate = [d for d in datorate if not _lp_inf.inainte(d["an"], d.get("luna"), (_infiintare.year, _infiintare.month))]
        def _dupa_infiintare(a_):   # o necunoaștere cu domeniu (AAAA sau AAAA-LL) care se termină înainte de înființare nu se mai arată
            dom = str(a_.get("domeniu_pana") or a_.get("domeniu_de") or "")
            if not dom[:4].isdigit():
                return True
            luna_ = int(dom[5:7]) if len(dom) >= 7 and dom[5:7].isdigit() else 12
            return not _lp_inf.inainte(int(dom[:4]), luna_, (_infiintare.year, _infiintare.month))
        neclar = [x for x in neclar if _dupa_infiintare(x)]

    # depuse din public (cu data depunerii, pentru motivul verde)
    with conn_public.cursor() as cur:
        _repo.select_public_2(cur, tenant_id)
  # [F163v2] vederea = depunerea curentă (nr_depunere max)
        depuse = {}
        for t, a, l, dd, sursa in cur.fetchall():
            # [retest 08.10 pct.9] „depusă de contabilul anterior” n-are dată cunoscută: rândul poartă data MARCĂRII, care nu se
            # judecă față de termen (ar face orice declarație veche „depusă după termen”) — confirmată, fără dată
            depuse[(t, a, l)] = None if sursa == "contabil_anterior" else (dd.date() if hasattr(dd, "date") else dd)

    lipsa, urmarit, confirmate, cu_intarziere = _clasifica(datorate, depuse, azi)
    # [08.10, decizia Costin U2] restanțele se numără de la luna preluării; ce e înainte stă separat, marcabil
    # [08.10 §6 pct.4] luna EFECTIVĂ: cea din Date firmă, altfel propunerea (dedusă, plafonată la luna primei note) — `luna_preluare`
    from core import luna_preluare as _lp, repo_firma_profil as _rfp
    with conn_schema.cursor() as _cur_p:
        _fp = _rfp.fapte_preluare(_cur_p)
    preluare = _lp.din_fapte(_fp, _creat_la)
    lipsa, urmarit, inainte_de_preluare = separa_inainte_de_preluare(lipsa, urmarit, preluare)
    lipsa, urmarit, _din_vechi = separa_inainte_de_evidenta(conn_schema, schema, vector, lipsa, urmarit)   # [17.5-Z17, AC951]
    inainte_de_preluare += _din_vechi
    neclar, _neclar_inainte = separa_neclar_inainte_de_preluare(neclar, preluare)   # [retest 08.10 pct.8]
    inainte_de_preluare += _neclar_inainte
    with conn_public.cursor() as _cur_e:
        extern = {(t, a, l): (rec, sursa) for t, a, l, rec, sursa in _repo.select_depuse_extern(_cur_e, tenant_id)}
    for e in confirmate + cu_intarziere + inainte_de_preluare:   # marcate: „în afara iConta.eu” / „de contabilul anterior”
        k = (e["tip"], e["an"], e["luna"])
        if k in extern:
            rec, sursa = extern[k]
            if sursa == "contabil_anterior":
                e["motiv"] = "Depusă de contabilul anterior (marcată în iConta.eu, fără dată de depunere)"
            else:
                # [deficiența 194, probele blocurilor F și E: „rândul marcat «depusă în afara iConta.eu» își păstrează textul «nu pot
                # verifica…» / «necunoscut declarat: nu pot demonstra…»”] un rând venit din „Nu se poate verifica” (D205 / D100 dinaintea
                # preluării) n-avea „Depusă” în motiv: marcarea se lipea la un text care o contrazicea. Marcarea îl înlocuiește.
                if not str(e.get("motiv") or "").startswith("Depusă"):
                    dd = depuse.get(k)
                    e["motiv"] = "Depusă" + ((" " + _dmy(dd.isoformat())) if dd else "")
                e["motiv"] = (e.get("motiv") or "Depusă").replace("Depusă", "Depusă în afara iConta.eu", 1) + (
                    " · recipisă %s" % rec if rec else "")
            e["extern"] = sursa   # [retest 08.10 pct.10] marcarea se poate modifica / anula — ecranul o știe după asta
    # [P3 21.08.2026] Randurile sunt deja AFIRMATII normalizate (fel + motiv + domeniul lor).
    # Vechea normalizare le reconstruia cu doar {tip, motiv} — arunca exact felul si domeniul.
    neclar_m = list(neclar)
    # [R6 21.08.2026] Trecerea INVERSA peste `depuse`. NU escaladeaza pastila si NU se randeaza inca:
    # ecranul Control fiscal e STOP pana la confirmarea lui Costin asupra a CE se vede. Consumator viu
    # azi: frontend_test/audit_tenant.py (F7) + gard. Ramane in raspuns ca sa fie un singur loc unde se
    # calculeaza, nu doua cand se cabla si UI-ul.
    depuneri_contra = depuneri_fara_obligatie(datorate, neaplicabile, neclar_m, depuse)
    # [P4] Limitele PROPRII ale semaforului. Cele ale verificatorilor contabili se adauga in ruta,
    # dupa ce `vc` e construit — fiecare isi declara limita lui, nu le repovesteste altcineva.
    jos_ferestra = None
    try:
        from core import inchidere_luna as _il4
        _firma_inchide_luni = _il4.prima_luna_inchisa(conn_schema, schema) is not None
    except Exception:
        # MASCA MOTIVATA: daca nu pot citi, presupun ca firma NU inchide luni -> se afiseaza invitatia
        # de intarire. Directia sigura: o invitatie in plus nu strica, una lipsa ascunde ce se poate face.
        _firma_inchide_luni = False
    stare = _stare(lipsa, urmarit, neclar_m)

    # [F180] regim TVA local vs snapshot ANAF — divergenta = constatare cu remediu investigatie. Escaladarea
    # peste starea de declaratii se face prin pastila_firma (severitatea vine din constatare, NU literal) -
    # un singur loc unde se decide severitatea, cf. DECIZII 23.07. _stare(lipsa,urmarit) de mai sus e SURSA
    # axei de declaratii, nu escaladare - ramane neatins.
    regim_tva_anaf = constatare_regim_tva(vector.get("platitor_tva"), vector.get("platitor_tva_anaf"),
                                          vector.get("platitor_tva_anaf_data"))
    stare = pastila_firma(stare, [regim_tva_anaf])

    # [Tura4] Reconciliere SURSA<->DECLARATIE, VIZIBILA in Control fiscal prin ACELASI mecanism ca poarta
    # de generare (control_incrucisat.reconciliaza_declaratii - refoloseste dXXX_reconciliere.reconciliaza,
    # NU un motor nou). Punte, ca declaratii_fapt (motoare separate). Perioada = ultima luna INCHISA
    # (declaratiile se reconciliaza pe perioade incheiate). Escaladeaza pastila prin constatari (rosu urca,
    # gri NU - filozofia control_incrucisat). ANTI-"D300 mort": daca PUNTEA insasi se rupe, NU se inghite
    # tacit -> constatare ROSIE zgomotoasa (nu gri). cu_reconciliere=False dezactiveaza (consumatori usori).
    reconciliere = None
    if cu_reconciliere:
        an_r, luna_r = luna_comparata or luna_confruntata(azi.year, azi.month)   # [17.5-X, 484] luna aleasă în «Luna comparată»; implicit, ultima lună încheiată
        from core import control_incrucisat as _ci_rec
        try:
            reconciliere = _ci_rec.reconciliaza_declaratii(conn_schema, schema, an_r, luna_r)
        except Exception as _e:
            # [lotul 12] textul pentru contabil, fără numele excepției și fără codul ei (`perioada.text_exceptie`); detaliul tehnic
            # rămâne în `eroare` (anti-D300 mort: ruptura se arată, nu se ascunde)
            from core import perioada as _per
            _rupt = dict(_af.afirmatie(
                "verificare_rupta", "reconciliere",
                "Reconcilierea declarațiilor cu contabilitatea nu a rulat (%s). Reîncarcă pagina; dacă se repetă, semnalează."
                % _per.text_exceptie(_e).rstrip("."),
                eroare="%s: %s" % (type(_e).__name__, _e)))
            reconciliere = {"an": an_r, "luna": luna_r, "stare": "rosu", "constatari": [dict(
                _rupt,
                stare="rosu", eticheta="Reconcilierea surse-declarații nu a rulat",
                mesaj=_rupt["motiv"],
                temei=("Verificarea surse-declarații s-a oprit cu o eroare a aplicației, deci rezultatul ei "
                       "lipsește. Se arată roșu, nu gri: un gri ar ascunde defectul ca verdict permanent."),
                remediu=None)],
                "limita": "Reconcilierea surse<->declarații nu a rulat.",
                "modul": "control_incrucisat", "reguli": ""}
        # severitatea vine din constatari (pastila_firma), NU dintr-un literal - un rosu de reconciliere urca
        # pastila firmei; gri-ul (nu pot verifica) NU o urca. Vezi DECIZII 23.07 + common.pastila_firma.
        stare = pastila_firma(stare, [regim_tva_anaf] + list(reconciliere.get("constatari") or []))

    # [17.5-X, 484] selectorul «Luna comparată» (numai cererea cu luna aleasă sau implicită a Control fiscal; portofoliul nu o cere): luna comparată și opțiunile ei
    comparare = _luni_comparabile(conn_schema, schema, luna_comparata, luna_confruntata(azi.year, azi.month), preluare) if luna_comparata else {}
    return {**comparare, "stare": stare, "datorate": len(datorate), "depuse": len(depuse),
            # [17.5-F154, AC330] datoratele de la preluare, pe chei, fiecare cu categoria ei (componentele se deschid pe ecran)
            "datorate_reconciliate": reconciliaza_datorate(datorate, lipsa, urmarit, confirmate, cu_intarziere, inainte_de_preluare, preluare),
            "depuneri_fara_obligatie": depuneri_contra,
            # [P4 21.08.2026] Ce nu poate spune verificarea asta — PERMANENT, nu doar cand exista o
            # constatare. Daca ar aparea doar cateodata, prezenta ei ar deveni semnal si absenta ar minti.
            "limite": limite_verificarii(azi, jos=jos_ferestra, inchide_luni=_firma_inchide_luni),
            "lipsa": lipsa, "urmarit": urmarit, "confirmate": confirmate,
            "cu_intarziere": cu_intarziere,
            "inainte_de_preluare": inainte_de_preluare,
            "luna_preluare": ("%02d/%d" % (preluare[1], preluare[0])) if preluare else None,
            # [deficiența 232] grupul „Înainte de preluare” = perioadele PÂNĂ LA luna dinaintea preluării; luna preluării se numără.
            # Antetul spune ultima lună dinainte și de unde vine luna preluării (datele firmei), ca să nu se citească invers.
            "luna_inainte_de_preluare": ("%02d/%d" % tuple(reversed(_lp.luna_dinainte(preluare)))) if preluare else None,
            "luna_preluare_din": _lp.de_unde_fapte(_fp, _creat_la)
                                 if preluare else None,
            "neclar": neclar_m, "neaplicabile": neaplicabile,
            "regim_tva_anaf": regim_tva_anaf,
            "tva_inceput_mesaj": vector.get("tva_inceput_mesaj"),   # [17.5-K60, AC866] ipoteza / lipsa datei de început TVA, spusă
            "reconciliere_surse": reconciliere}
