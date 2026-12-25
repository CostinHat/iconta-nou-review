# -*- coding: utf-8 -*-
"""core/audit_statutar.py — [17.5-Z14, AC378] cardul «Audit» din fereastra firmei.

Ce face, pe exercițiul ales:
  · ÎNCADRAREA: ultimele două bilanțuri (exercițiul și cel precedent) cu cele trei criterii (totalul activelor, cifra de afaceri netă,
    numărul mediu de salariați — aceleași calcule ca încadrarea pe mărime, `categorie_marime.indicatori`), pragurile citite din corpus
    (OMFP 1802/2014 pct. 563 alin. (2), `anaf_surse/omfp_1802_2014_reglementari_consolidat.txt`), diferența până la prag și avertizarea de
    apropiere. Regula, în ordinea normei: categoriile pct. 563 alin. (1) (entități mijlocii și mari, societăți/companii naționale, capital
    integral ori majoritar de stat, regii autonome) se auditează oricum; altfel «două din trei» depășite în două exerciții consecutive aduc
    obligația, iar nedepășirea în două exerciții consecutive o încetează (alin. (2), simetric); situațiile consolidate — pct. 564. Un
    exercițiu fără date (dinaintea preluării evidenței) nu se presupune: încadrarea cere datele lui.
  · FIȘA AUDITORULUI (public.audit_fise, pe firmă și exercițiu) și CERERILE auditorului cu termen și stare (public.audit_cereri).
  · TERMENUL situațiilor financiare cu raportul de audit: 31 mai al anului următor (Legea 82/1991 art. 36 alin. (1)), mutat pe prima zi
    lucrătoare când cade într-o zi nelucrătoare (alin. (1^1), în vigoare din 05.12.2024; zilele din `core.scadente`).
  · DOSARUL (un clic): un ZIP cu balanța, registrul jurnal, cartea mare, registrul-inventar, extrasele și jurnalul modificărilor, câte un
    CSV fiecare, cu «Firma», «CUI» și «Exercițiul» declarate deasupra capului de tabel.

Tabelele există numai după migrarea lotului (core/migrare_17_5_z3.py); până atunci încadrarea și termenul se arată, iar fișa și cererile
se refuză cu motivul (`activ` = False), fără să se creeze nimic.
"""
import csv
import datetime
import io
import re
import uuid
import zipfile
from decimal import ROUND_HALF_UP, Decimal

from core.pdf_util import data_ro   # DS cap.4: data pentru om, sursa unică

CORPUS = "anaf_surse/omfp_1802_2014_reglementari_consolidat.txt"
CRITERII = ("total_active", "cifra_afaceri_neta", "nr_mediu_salariati")
ETICHETE_CRITERII = {"total_active": "totalul activelor", "cifra_afaceri_neta": "cifra de afaceri netă",
                     "nr_mediu_salariati": "numărul mediu de salariați"}
#: avertizarea de apropiere (criteriul aplicației, spus pe ecran): un criteriu nedepășit care a ajuns la cel puțin 90% din prag
APROPIERE = Decimal("0.90")
STARI = ("de trimis", "trimis", "închis")
#: categoriile cu obligație proprie: (eticheta din listă, temeiul)
CATEGORII = {
    "": ("Entitate mică sau microentitate — după criteriile de mărime", None),
    "mijlocie": ("Entitate mijlocie", "OMFP 1802/2014 pct. 563 alin. (1)"),
    "mare": ("Entitate mare", "OMFP 1802/2014 pct. 563 alin. (1)"),
    "companie_nationala": ("Societate / companie națională", "OMFP 1802/2014 pct. 563 alin. (1)"),
    "stat": ("Societate cu capital majoritar de stat ori integral de stat", "OMFP 1802/2014 pct. 563 alin. (1)"),
    "regie": ("Regie autonomă", "OMFP 1802/2014 pct. 563 alin. (1)"),
    "consolidat": ("Situații financiare consolidate", "OMFP 1802/2014 pct. 564 alin. (1) și (1^1)"),
}
#: alin. (1^1) al art. 36 din Legea 82/1991 (mutarea pe prima zi lucrătoare) — în vigoare de la data publicării OUG 138/2024
ZI_LUCRATOARE_DE_LA = datetime.date(2024, 12, 5)


# ── pragurile, din corpus ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _cale_corpus():
    import os
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), CORPUS)


def _numar(text):
    return Decimal(text.replace(".", "").replace(",", "."))


def praguri(exercitiu):
    """Pragurile pct. 563 alin. (2), citite din textul consolidat: {criteriu: Decimal, "temei", "in_vigoare_de_la"} ori None când
    exercițiul e dinaintea formei din corpus (pragurile vechi nu sunt în corpus: încadrarea nu le presupune)."""
    with open(_cale_corpus(), encoding="utf-8") as f:
        text = f.read()
    # pct. 563 alin. (2) («Sunt supuse, de asemenea, auditului …») și nota portalului care datează forma lui («(la ZZ-LL-AAAA, Alineatul (2),
    # Punctul 563 …»): pragurile se citesc din acest alineat, nu din altă mențiune a punctului
    m = re.search(r"\(2\) Sunt supuse, de asemenea, auditului(.*?)\(la (\d{2})-(\d{2})-(\d{4}),\s*Alineatul \(2\), Punctul 563", text, re.S)
    if not m:
        raise ValueError("pct. 563 alin. (2) lipsește din corpus (%s)" % CORPUS)
    alin2, zi, luna, an = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    a = re.search(r"totalul activelor:\s*([\d.]+)\s*lei", alin2)
    b = re.search(r"cifra de afaceri net[ăa]:\s*([\d.]+)\s*lei", alin2)
    c = re.search(r"num[ăa]rul mediu de salaria[țţ]i[^:]*:\s*(\d+)", alin2)
    if not (a and b and c):
        raise ValueError("pragurile pct. 563 alin. (2) nu se citesc din corpus")
    de_la = datetime.date(an, luna, zi)
    if datetime.date(exercitiu, 12, 31) < datetime.date(de_la.year - 1, 12, 31):
        return None
    return {"total_active": _numar(a.group(1)), "cifra_afaceri_neta": _numar(b.group(1)), "nr_mediu_salariati": _numar(c.group(1)),
            "temei": "OMFP 1802/2014 pct. 563 alin. (2)", "in_vigoare_de_la": de_la.isoformat()}


# ── termenul situațiilor financiare ─────────────────────────────────────────────────────────────────────────────────────────────────
def termen_situatii(exercitiu):
    """(termenul, mutat) — 31 mai al anului următor; zi nelucrătoare -> prima zi lucrătoare (art. 36 alin. (1^1), de la 05.12.2024)."""
    from core import scadente
    nominal = datetime.date(exercitiu + 1, 5, 31)
    d = nominal
    if nominal >= ZI_LUCRATOARE_DE_LA:
        while not scadente.e_zi_lucratoare(d):
            d += datetime.timedelta(days=1)
    return d, d != nominal


# ── încadrarea ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _depasire(ind, prag):
    """True (cel puțin două criterii depășite) / False (cel puțin două nedepășite) / None (criteriile cunoscute nu ajung la două)."""
    if not ind:
        return None
    dep = [None if ind.get(c) is None else Decimal(str(ind[c])) > prag[c] for c in CRITERII]
    if dep.count(True) >= 2:
        return True
    if dep.count(False) >= 2:
        return False
    return None


def obligatie_din_istoric(depasiri):
    """PURĂ. `depasiri` = [(an, True/False/None)] în ordine crescătoare, cu exercițiul ales ultimul și anii consecutivi. Obligația
    exercițiului ales: două depășiri consecutive o aduc, două nedepășiri consecutive o încetează (pct. 563 alin. (2)), altfel rămâne
    starea anului precedent; fără istoric, firma pornește neauditată. None = unul dintre ultimii doi ani e necunoscut."""
    if len(depasiri) < 2 or depasiri[-1][1] is None or depasiri[-2][1] is None:
        return None
    stare = False
    for (_, ant), (_, cur) in zip(depasiri, depasiri[1:]):
        if ant is True and cur is True:
            stare = True
        elif ant is False and cur is False:
            stare = False
    return stare


def _ron(v):
    q = Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    s = "{:,}".format(int(q)).replace(",", ".")
    return s


def incadrare(conn, schema, exercitiu, categorie=""):
    """Încadrarea exercițiului ales, pentru ecran (vezi docstringul modulului)."""
    from core import categorie_marime
    if categorie not in CATEGORII:
        categorie = ""
    prag = praguri(exercitiu)
    ani, depasiri = [], []
    for an in range(exercitiu, exercitiu - 10, -1):
        ind = categorie_marime.indicatori(conn, schema, an)
        if an < exercitiu - 1 and ind is None:
            break
        ani.append((an, ind))
    ani.reverse()
    for an, ind in ani:
        depasiri.append((an, _depasire(ind, prag) if prag else None))
    ultimii = [(an, ind) for an, ind in ani if an >= exercitiu - 1]
    lipsa = [an for an, ind in ultimii if ind is None]
    randuri = []
    for an, ind in ultimii:
        r = {"an": an, "lipsa": ind is None}
        for c in CRITERII:
            r[c] = None if not ind or ind.get(c) is None else float(ind[c])
        dep = dict(depasiri).get(an)
        r["depaseste"] = dep
        r["criterii_depasite"] = None if not ind or not prag else sum(1 for c in CRITERII if ind.get(c) is not None and Decimal(str(ind[c])) > prag[c])
        randuri.append(r)
    eticheta_cat, temei_cat = CATEGORII[categorie]
    curent = dict(ultimii).get(exercitiu)
    diferente, apropiere = [], []
    if prag and curent:
        for c in CRITERII:
            v = curent.get(c)
            if v is None:
                continue
            v = Decimal(str(v))
            dif = prag[c] - v
            diferente.append({"criteriu": c, "eticheta": ETICHETE_CRITERII[c], "valoare": float(v), "prag": float(prag[c]),
                              "diferenta": float(abs(dif)), "depasit": dif < 0})
            if dif >= 0 and v >= prag[c] * APROPIERE:
                apropiere.append({"criteriu": c, "eticheta": ETICHETE_CRITERII[c], "ramas": float(dif)})
    if temei_cat:
        obligat = True
        motiv = "%s: %s se auditează oricum, indiferent de criteriile de mărime (%s)." % (
            eticheta_cat, "situațiile financiare consolidate" if categorie == "consolidat" else "situațiile financiare anuale", temei_cat)
        verdict = "Exercițiul %d: auditul este obligatoriu — %s (%s)." % (exercitiu, eticheta_cat.lower(), temei_cat)
    elif not prag:
        obligat = None
        motiv = ("Pragurile pentru exercițiul %d nu sunt în corpusul aplicației (forma din corpus se aplică de la %s); încadrarea nu se presupune."
                 % (exercitiu, data_ro(praguri(datetime.date.today().year)["in_vigoare_de_la"])))
        verdict = "Exercițiul %d: încadrarea nu se poate stabili — lipsesc pragurile exercițiului." % exercitiu
    elif lipsa:
        obligat = None
        ani_lipsa = ", ".join(str(a) for a in lipsa)
        motiv = ("Lipsesc datele exercițiului %s: evidența din aplicație nu acoperă anul (înainte de preluare). Completează balanța de "
                 "deschidere cu rulajele anului ori încarcă bilanțul acelui exercițiu (Import date), apoi revino aici." % ani_lipsa)
        verdict = "Exercițiul %d: încadrarea nu se poate stabili — lipsesc datele exercițiului %s." % (exercitiu, ani_lipsa)
    else:
        obligat = obligatie_din_istoric(depasiri)
        if obligat is None:
            motiv = ("Un criteriu nu se poate calcula pe unul dintre ultimele două exerciții, iar criteriile cunoscute nu ajung singure la "
                     "«două din trei»: completează datele lipsă (numărul de salariați, balanța).")
            verdict = "Exercițiul %d: încadrarea nu se poate stabili — criterii necunoscute." % exercitiu
        else:
            d_cur, d_ant = dict(depasiri)[exercitiu], dict(depasiri)[exercitiu - 1]
            if obligat and d_cur and d_ant:
                motiv = "Exercițiile %d și %d depășesc amândouă cel puțin două criterii: obligația de audit se aplică." % (exercitiu - 1, exercitiu)
            elif obligat:
                motiv = ("Firma era supusă auditului, iar exercițiile %d și %d nu sunt amândouă sub praguri: obligația încetează numai după două "
                         "exerciții consecutive fără depășire." % (exercitiu - 1, exercitiu))
            elif not d_cur and not d_ant:
                motiv = "Exercițiile %d și %d nu depășesc două criterii: nu există obligație de audit (ori obligația a încetat)." % (exercitiu - 1, exercitiu)
            else:
                motiv = ("Depășirea nu s-a produs în două exerciții consecutive (%d și %d): obligația de audit nu începe."
                         % (exercitiu - 1, exercitiu))
            verdict = ("Exercițiul %d: auditul este obligatoriu (OMFP 1802/2014 pct. 563 alin. (2))." % exercitiu if obligat
                       else "Exercițiul %d: auditul statutar nu este obligatoriu (OMFP 1802/2014 pct. 563 alin. (2))." % exercitiu)
    regula = None
    if prag:
        regula = ("Regula aplicabilă (OMFP 1802/2014 pct. 563): situațiile financiare ale entităților mijlocii și mari, ale societăților/companiilor "
                  "naționale, ale societăților cu capital integral ori majoritar de stat și ale regiilor autonome se auditează (alin. (1)). "
                  "Celelalte se auditează când depășesc la data bilanțului cel puțin 2 din 3 criterii — totalul activelor %s lei, cifra de "
                  "afaceri netă %s lei, numărul mediu de salariați %s — în două exerciții financiare consecutive; nedepășirea în două exerciții "
                  "consecutive încetează obligația (alin. (2)). Situațiile consolidate: pct. 564." % (
                      _ron(prag["total_active"]), _ron(prag["cifra_afaceri_neta"]), _ron(prag["nr_mediu_salariati"])))
    return {"exercitiu": exercitiu, "categorie": categorie, "obligat": obligat, "verdict": verdict, "motiv": motiv, "regula": regula,
            "praguri": None if not prag else {**{c: float(prag[c]) for c in CRITERII}, "temei": prag["temei"],
                                              "in_vigoare_de_la": prag["in_vigoare_de_la"]},
            "bilanturi": randuri, "lipsa": lipsa, "diferente": diferente, "apropiere": apropiere,
            "pct_apropiere": int(APROPIERE * 100)}


# ── fișa și cererile ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def tabele_active(cur):
    cur.execute("SELECT to_regclass('public.audit_fise') IS NOT NULL AND to_regclass('public.audit_cereri') IS NOT NULL")
    r = cur.fetchone()
    return bool(r[0] if not isinstance(r, dict) else list(r.values())[0])


NEACTIV = ("Fișa auditorului și cererile se activează după actualizarea bazei de date a aplicației (migrarea lotului 17.5-Z16); "
           "încadrarea și termenul de mai sus sunt deja calculate.")


def fisa_si_cereri(cur, tenant_id, exercitiu):
    if not tabele_active(cur):
        return False, None, []
    cur.execute("SELECT auditor, nr_aspaas, contract FROM public.audit_fise WHERE tenant_id=%s AND exercitiu=%s", (tenant_id, exercitiu))
    r = cur.fetchone()
    fisa = None if not r else dict(zip(("auditor", "nr_aspaas", "contract"), (r if not isinstance(r, dict) else list(r.values()))))
    cur.execute("SELECT id_cerere::text, obiect, termen, stare FROM public.audit_cereri WHERE tenant_id=%s AND exercitiu=%s "
                "ORDER BY termen, obiect", (tenant_id, exercitiu))
    cereri = [dict(zip(("id", "obiect", "termen", "stare"), (x if not isinstance(x, dict) else list(x.values())))) for x in cur.fetchall()]
    for c in cereri:
        c["termen"] = c["termen"].isoformat()
    return True, fisa, cereri


def _text(v, eticheta, maxim=200):
    v = " ".join(str(v or "").split())
    if not v:
        raise ValueError("Completează: %s." % eticheta)
    if len(v) > maxim:
        raise ValueError("%s are cel mult %d caractere." % (eticheta, maxim))
    return v


def salveaza_fisa(cur, tenant_id, exercitiu, corp):
    if not tabele_active(cur):
        raise LookupError(NEACTIV)
    auditor = _text(corp.get("auditor"), "Numele auditorului")
    aspaas = _text(corp.get("nr_aspaas"), "Nr. ASPAAS", 40)
    contract = _text(corp.get("contract"), "Contractul de audit", 120)
    cur.execute("INSERT INTO public.audit_fise (tenant_id, exercitiu, auditor, nr_aspaas, contract) VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT (tenant_id, exercitiu) DO UPDATE SET auditor=EXCLUDED.auditor, nr_aspaas=EXCLUDED.nr_aspaas, contract=EXCLUDED.contract "
                "WHERE (audit_fise.auditor, audit_fise.nr_aspaas, audit_fise.contract) IS DISTINCT FROM (EXCLUDED.auditor, EXCLUDED.nr_aspaas, EXCLUDED.contract)",
                (tenant_id, exercitiu, auditor, aspaas, contract))
    return {"auditor": auditor, "nr_aspaas": aspaas, "contract": contract}


def adauga_cerere(cur, tenant_id, exercitiu, corp):
    if not tabele_active(cur):
        raise LookupError(NEACTIV)
    cur.execute("SELECT 1 FROM public.audit_fise WHERE tenant_id=%s AND exercitiu=%s", (tenant_id, exercitiu))
    if not cur.fetchone():
        raise ValueError("Salvează întâi fișa auditorului pentru exercițiul %d; cererile se țin pe fișă." % exercitiu)
    obiect = _text(corp.get("obiect"), "Obiectul cererii", 300)
    try:
        termen = datetime.date.fromisoformat(str(corp.get("termen") or "").strip())
    except ValueError:
        raise ValueError("Completează: Termenul cererii (data).")
    idc = str(uuid.uuid4())
    cur.execute("INSERT INTO public.audit_cereri (tenant_id, exercitiu, id_cerere, obiect, termen, stare) VALUES (%s,%s,%s,%s,%s,'de trimis')",
                (tenant_id, exercitiu, idc, obiect, termen))
    return {"id": idc, "obiect": obiect, "termen": termen.isoformat(), "stare": "de trimis"}


def schimba_starea(cur, tenant_id, id_cerere, stare):
    if not tabele_active(cur):
        raise LookupError(NEACTIV)
    if stare not in STARI:
        raise ValueError("Starea cererii este una dintre: %s." % ", ".join(STARI))
    try:
        uuid.UUID(str(id_cerere))
    except ValueError:
        raise KeyError("Cererea nu există.")
    cur.execute("UPDATE public.audit_cereri SET stare=%s WHERE tenant_id=%s AND id_cerere=%s AND stare<>%s RETURNING obiect",
                (stare, tenant_id, str(id_cerere), stare))
    if cur.fetchone():
        return True
    cur.execute("SELECT 1 FROM public.audit_cereri WHERE tenant_id=%s AND id_cerere=%s", (tenant_id, str(id_cerere)))
    if not cur.fetchone():
        raise KeyError("Cererea nu există.")
    return False


# ── dosarul ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _s(v):
    """Suma în CSV: virgula zecimală, fără separator de mii (separatorul de câmpuri e «;»)."""
    if v is None or v == "":
        return ""
    return ("%.2f" % Decimal(str(v))).replace(".", ",")


def _d(v):
    """Data (ori data cu ora) pentru contabil, cu formatorul unic al aplicației (DS cap.4)."""
    if isinstance(v, datetime.datetime):
        return data_ro(v, "cu_ora")
    return data_ro(v)


def _csv(titlu, firma, cui, exercitiu, cap, randuri):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow([titlu])
    w.writerow(["Firma", firma])
    w.writerow(["CUI", cui])
    w.writerow(["Exercițiul", str(exercitiu)])
    w.writerow(cap)
    for r in randuri:
        w.writerow(r)
    return ("﻿" + buf.getvalue()).encode("utf-8")


#: rutele cardului (jurnalul acțiunilor) și cum se citește documentul lor în jurnalul modificărilor
RUTA_FISA = "PUT /tenants/{tenant_id}/audit/fise/{exercitiu}"
RUTA_CERERE = "POST /tenants/{tenant_id}/audit/cereri"
RUTA_STARE = "POST /tenants/{tenant_id}/audit/cereri/{cerere_id}/stare"


def dosar(conn, schema, tenant_id, exercitiu):
    """(numele arhivei, octeții ZIP). Citește numai: notele validate ale exercițiului, extrasele, registrul-inventar, jurnalul acțiunilor."""
    from core import documente_api, fisa_cont, registru_inventar, jurnal_actiuni
    di, ds = datetime.date(exercitiu, 1, 1), datetime.date(exercitiu + 1, 1, 1)
    with conn.cursor() as cur:
        cur.execute("SELECT nume, cui FROM public.tenants WHERE id=%s", (tenant_id,))
        nume, cui = cur.fetchone()
    cui = re.sub(r"\D", "", str(cui or ""))
    f = lambda titlu, cap, randuri: _csv(titlu, nume, cui, exercitiu, cap, randuri)
    fisiere = {}

    bal = [r for r in documente_api.balanta(conn, schema, exercitiu, 12)
           if any(r[k] for k in ("si_d", "si_c", "prec_d", "prec_c", "rul_d", "rul_c", "sf_d", "sf_c"))]
    fisiere["01_balanta_de_verificare_%d.csv" % exercitiu] = f(
        "Balanța de verificare la 31.12.%d (rulajele exercițiului)" % exercitiu,
        ["Cont", "Denumire", "Sold inițial debit", "Sold inițial credit", "Rulaj debit", "Rulaj credit", "Sold final debit", "Sold final credit"],
        [[r["cont"], r["denumire"], _s(r["si_d"]), _s(r["si_c"]), _s(r["prec_d"] + r["rul_d"]), _s(r["prec_c"] + r["rul_c"]),
          _s(r["sf_d"]), _s(r["sf_c"])] for r in bal])

    with conn.cursor() as cur:
        cur.execute(f"""SELECT i.id, i.data, COALESCE(NULLIF(btrim(i.document_ref), ''), NULLIF(btrim(i.numar), ''), %s), i.descriere,
                               l.cont_debit, l.cont_credit, l.suma
                          FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                         WHERE i.status = 'validata' AND i.data >= %s AND i.data < %s
                         ORDER BY i.data, i.id, l.id""", (fisa_cont.FARA_DOCUMENT, di, ds))
        linii = cur.fetchall()
    fisiere["02_registrul_jurnal_%d.csv" % exercitiu] = f(
        "Registrul jurnal (cod 14-1-1), exercițiul %d" % exercitiu,
        ["Nr. crt.", "Data", "Document", "Explicație", "Cont debitor", "Cont creditor", "Sumă"],
        [[k, _d(d), doc, expl or "", cd, cc, _s(s)] for k, (_, d, doc, expl, cd, cc, s) in enumerate(linii, 1)])

    carte = []
    for cont in sorted({x[4] for x in linii if x[4]} | {x[5] for x in linii if x[5]}):
        for _, d, doc, expl, cd, cc, s in linii:
            if cd == cont:
                carte.append([cont, _d(d), doc, expl or "", cc, _s(s), _s(0)])
            if cc == cont:
                carte.append([cont, _d(d), doc, expl or "", cd, _s(0), _s(s)])
    fisiere["03_cartea_mare_%d.csv" % exercitiu] = f(
        "Cartea mare (fișele conturilor), exercițiul %d" % exercitiu,
        ["Cont", "Data", "Document", "Explicație", "Cont corespondent", "Debit", "Credit"], carte)

    rinv = registru_inventar.randuri(conn, schema, exercitiu, "sfarsit_exercitiu")
    if rinv:
        inv = [[r.get("cont") or "", r.get("element") or "", _s(r.get("valoare_contabila")), _s(r.get("valoare_inventar")),
                _s(registru_inventar.diferenta(r.get("valoare_contabila"), r.get("valoare_inventar")))] for r in rinv]
        titlu_inv = "Registrul-inventar (cod 14-1-2) la 31.12.%d" % exercitiu
    else:
        inv = [[r["cont"], r["element"], _s(r["valoare_contabila"]), "", ""] for r in registru_inventar.solduri_de_pornire(conn, schema, exercitiu)]
        titlu_inv = "Registrul-inventar la 31.12.%d — fără rânduri înscrise: valoarea contabilă din balanță, valoarea de inventar necompletată" % exercitiu
    fisiere["04_registrul_inventar_%d.csv" % exercitiu] = f(
        titlu_inv, ["Cont", "Denumire", "Valoare contabilă", "Valoare de inventar", "Diferențe"], inv)

    with conn.cursor() as cur:
        cur.execute(f"""SELECT data, COALESCE(referinta, ''), COALESCE(descriere, ''), suma, COALESCE(fisier_sursa, '')
                          FROM {schema}.extras_linii WHERE data >= %s AND data < %s ORDER BY data, id""", (di, ds))
        ext = cur.fetchall()
    fisiere["05_extrase_de_cont_%d.csv" % exercitiu] = f(
        "Extrasele de cont importate, exercițiul %d" % exercitiu,
        ["Data", "Document", "Detalii", "Sumă", "Fișier"], [[_d(d), ref, det, _s(s), fis] for d, ref, det, s, fis in ext])

    with conn.cursor() as cur:
        cur.execute("""SELECT j.moment, j.cod_operator, j.descriere, j.felul, j.document_tip, j.document_ref
                         FROM public.jurnal_actiuni j WHERE j.firma_id = %s AND j.moment >= %s ORDER BY j.moment, j.id""",
                    (tenant_id, di))
        ev = cur.fetchall()
        activ, _, _ = fisa_si_cereri(cur, tenant_id, exercitiu)
        fise, cereri = {}, {}
        if activ:
            cur.execute("SELECT exercitiu, auditor, nr_aspaas, contract FROM public.audit_fise WHERE tenant_id=%s", (tenant_id,))
            fise = {str(a): (b, c, d) for a, b, c, d in cur.fetchall()}
            cur.execute("SELECT id_cerere::text, obiect, termen, exercitiu FROM public.audit_cereri WHERE tenant_id=%s", (tenant_id,))
            cereri = {a: (b, c, d) for a, b, c, d in cur.fetchall()}
    jurnal = []
    for moment, cod, descriere, felul, tip, ref in ev:
        detalii = "%s %s" % (tip, ref) if tip and ref else ""
        if felul == RUTA_FISA and ref in fise:
            detalii = "Fișa auditorului, exercițiul %s — %s, nr. ASPAAS %s, contractul %s" % ((ref,) + fise[ref])
        elif felul in (RUTA_CERERE, RUTA_STARE) and ref in cereri:
            o, t, e = cereri[ref]
            detalii = "Cererea auditorului «%s», termen %s, exercițiul %s" % (o, _d(t), e)
        jurnal.append([_d(moment), jurnal_actiuni.cod_afisat(cod) or "sistem", descriere, detalii])
    fisiere["06_jurnalul_modificarilor_%d.csv" % exercitiu] = f(
        "Jurnalul modificărilor firmei, de la 01.01.%d" % exercitiu, ["Data", "Operator", "Acțiunea", "Detalii"], jurnal)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in fisiere.items():
            z.writestr(n, b)
    return "dosar_audit_%s_%d.zip" % (cui or tenant_id, exercitiu), buf.getvalue()
