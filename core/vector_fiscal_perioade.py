# -*- coding: utf-8 -*-
"""core/vector_fiscal_perioade.py — [17.5-K1, AC511 / AC510] perioadele vectorului fiscal al firmei: TVA (lunar / trimestrial) și obligațiile
salariale (412, 432, 480, 602 — D112), fiecare cu «de la» și «până la», din PDF-ul «Vector fiscal», din ANAF (perioadele de înregistrare în
scopuri de TVA, prin sursa disponibilă) sau introduse de contabil. Sesizarea 3575/1: „Lipsesc datele de început/sfârșit și istoricul. La
această firmă vectorul ANAF are TVA lunar 01.04.2024–01.04.2026, apoi TVA trimestrial din 12.11.2026, plus obligații salariale (412, 432,
480, 602) din 23.11.2026.”

Reguli (CF art. 322: perioada fiscală a TVA e luna sau, prin excepție, trimestrul; perioadele vin din vectorul firmei, nu se deduc):
  - un interval [de_la, pana_la] e închis la ambele capete; «până la» gol = în vigoare;
  - pe aceeași obligație intervalele nu se suprapun (refuz, cu perioadele numite);
  - reimportul aceluiași document nu dublează (rândul identic e „deja în vector”);
  - valorile curente din firma_profil rămân sursa când obligația n-are perioade (nicio dată istorică inventată).
Tabela `vector_fiscal_perioade` o creează core/migrare_17_5_k1.py."""
import datetime as _dt
import re

from core.pdf_util import data_ro as _data_ro   # formatul unic al datelor din mesaje
import subprocess
import tempfile

from core import chei_unice   # [AC980]
from core import db
from core import erori as _erori

PERIODICITATI = ("lunar", "trimestrial", "semestrial", "anual")
#: obligațiile salariale ale D112 citite din vector (nomenclatorul obligațiilor: core/nomenclator_obligatii.py)
SALARIALE = ("412", "432", "480", "602")


def _s(schema):
    if not db.schema_valida(schema):
        raise ValueError("schema invalidă: %r" % schema)
    return '"%s"' % schema


def _data(v, camp):
    if v in (None, ""):
        return None
    if isinstance(v, _dt.date):
        return v
    s = str(v).strip()
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s)
    try:
        return _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else _dt.date.fromisoformat(s[:10])
    except (ValueError, AttributeError):
        raise _erori.DateInvalide("%s: „%s” nu e o dată (zz.ll.aaaa)." % (camp, s))


def eticheta(obligatie):
    if obligatie == "tva":
        return "TVA"
    from core import nomenclator_obligatii as _no
    try:
        d = _no.denumire("d112", obligatie) or ""
    except Exception:   # noqa: BLE001 — codul în afara nomenclatorului D112: rămâne numai codul
        d = ""
    return ("%s — %s" % (obligatie, d[:60])) if d else obligatie


def normalizeaza(randuri):
    """Rândurile primite (de la ecran, din PDF, din ANAF) în forma păstrată; refuz pe ce nu e o perioadă. -> listă de dict."""
    out = []
    for i, r in enumerate(randuri or [], 1):
        ob = str(r.get("obligatie") or "").strip().lower()
        if ob in ("taxa pe valoarea adaugata", "taxa pe valoarea adăugată"):
            ob = "tva"
        if not re.fullmatch(r"tva|[0-9]{3}", ob):
            raise _erori.DateInvalide("Rândul %d: obligația „%s” nu e TVA și nici un cod de obligație (de exemplu 412)." % (i, ob))
        per = (str(r.get("periodicitate") or "").strip().lower() or None)
        if per is not None and per not in PERIODICITATI:
            raise _erori.DateInvalide("Rândul %d: periodicitatea „%s” nu e lunar, trimestrial, semestrial sau anual." % (i, per))
        if ob == "tva" and per not in ("lunar", "trimestrial"):
            raise _erori.DateInvalide("Rândul %d: la TVA alege periodicitatea decontului, lunar sau trimestrial (art. 322 Cod fiscal)." % i)
        de_la, pana_la = _data(r.get("de_la"), "Rândul %d, de la" % i), _data(r.get("pana_la"), "Rândul %d, până la" % i)
        if de_la is None:
            raise _erori.DateInvalide("Rândul %d: lipsește data de început a perioadei." % i)
        if pana_la is not None and pana_la < de_la:
            raise _erori.DateInvalide("Rândul %d: perioada se termină (%s) înainte să înceapă (%s)." % (i, _data_ro(pana_la), _data_ro(de_la)))
        out.append({"obligatie": ob, "periodicitate": per, "de_la": de_la, "pana_la": pana_la})
    return out


def _se_suprapun(a, b):
    fa = a["pana_la"] or _dt.date.max
    fb = b["pana_la"] or _dt.date.max
    return a["obligatie"] == b["obligatie"] and a["de_la"] <= fb and b["de_la"] <= fa


def _txt(p):
    return "%s %s %s–%s" % (eticheta(p["obligatie"]), p["periodicitate"] or "", _data_ro(p["de_la"]),
                            _data_ro(p["pana_la"]) if p["pana_la"] else "în vigoare")


def lista(conn, schema):
    with conn.cursor() as cur:
        cur.execute("SELECT id, obligatie, periodicitate, de_la, pana_la, sursa FROM %s.vector_fiscal_perioade ORDER BY obligatie = 'tva' DESC, "
                    "obligatie, de_la" % _s(schema))
        return [{"id": r[0], "obligatie": r[1], "eticheta": eticheta(r[1]), "periodicitate": r[2], "de_la": r[3].isoformat(),
                 "pana_la": r[4].isoformat() if r[4] else None, "sursa": r[5]} for r in cur.fetchall()]


@chei_unice.operatiune_atomica
def salveaza(conn, schema, randuri, sursa, user_id=None):
    """Adaugă perioadele confirmate, atomic (o suprapunere oprește tot). Rândul identic cu unul existent nu se mai adaugă (reimportul nu
    dublează). -> {adaugate, deja, perioade}."""
    if sursa not in ("manual", "anaf", "pdf"):
        raise _erori.CerereGresita("sursa perioadelor: manual, anaf sau pdf")
    noi = normalizeaza(randuri)
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("vector_fiscal_perioade:" + schema,))
        cur.execute("SELECT obligatie, periodicitate, de_la, pana_la FROM %s.vector_fiscal_perioade" % _s(schema))
        existente = [{"obligatie": r[0], "periodicitate": r[1], "de_la": r[2], "pana_la": r[3]} for r in cur.fetchall()]
        adaugate, deja, conflicte = [], [], []
        for i, p in enumerate(noi):
            if p in existente or p in adaugate:
                deja.append(p)
                continue
            alt = [x for x in existente + adaugate if _se_suprapun(p, x)] + [x for x in noi[i + 1:] if _se_suprapun(p, x) and x != p]
            if alt:
                conflicte.append("%s se suprapune cu %s" % (_txt(p), _txt(alt[0])))
                continue
            adaugate.append(p)
        if conflicte:
            raise _erori.Conflict("Perioadele nu se salvează: " + "; ".join(conflicte) + ". Corectează datele (o perioadă se termină "
                                  "înainte să înceapă următoarea) și confirmă din nou.")
        for p in adaugate:
            with chei_unice.refuza_dublura(cur, ("vector_fiscal_perioade_unic",), lambda cur, e: _erori.Conflict(
                    "Obligația %s are deja o perioadă de la %s: altă salvare a scris-o între timp. Reîncarcă vectorul fiscal."
                    % (p["obligatie"], _data_ro(p["de_la"])))):   # [AC980]
                cur.execute("INSERT INTO %s.vector_fiscal_perioade (obligatie, periodicitate, de_la, pana_la, sursa, creat_de_id) "
                            "VALUES (%%s, %%s, %%s, %%s, %%s, %%s)" % _s(schema),
                            (p["obligatie"], p["periodicitate"], p["de_la"], p["pana_la"], sursa, user_id))
    return {"adaugate": len(adaugate), "deja": len(deja), "perioade": lista(conn, schema)}


def sterge(conn, schema, pid):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM %s.vector_fiscal_perioade WHERE id = %%s" % _s(schema), (int(pid),))
        return cur.rowcount


def periodicitate_la(cur, schema, obligatie, an, luna):
    """[AC510] Periodicitatea obligației în luna (an, luna), după perioadele vectorului: (periodicitate, perioada) dacă o perioadă cuprinde
    luna (cea care acoperă ultima zi a lunii, altfel oricare care o atinge); ("pauza", None) dacă obligația are perioade, dar niciuna nu atinge
    luna; None dacă obligația n-are perioade în vector (rămâne valoarea curentă din firma_profil)."""
    cur.execute("SELECT to_regclass(%s)", ("%s.vector_fiscal_perioade" % schema,))
    if cur.fetchone()[0] is None:
        return None
    cur.execute("SELECT periodicitate, de_la, pana_la FROM %s.vector_fiscal_perioade WHERE obligatie = %%s ORDER BY de_la" % _s(schema),
                (obligatie,))
    per = cur.fetchall()
    if not per:
        return None
    inceput = _dt.date(an, luna, 1)
    sfarsit = (_dt.date(an + (luna == 12), luna % 12 + 1, 1) - _dt.timedelta(days=1))
    ating = [p for p in per if p[1] <= sfarsit and (p[2] is None or p[2] >= inceput)]
    if not ating:
        return ("pauza", None)
    ultima = [p for p in ating if p[1] <= sfarsit and (p[2] is None or p[2] >= sfarsit)]
    p = (ultima or ating)[-1]
    return (p[0], {"de_la": p[1].isoformat(), "pana_la": p[2].isoformat() if p[2] else None})


def acopera_data(cur, schema, obligatie, la_data):
    """[17.5-K59, AC425] Obligația e în vigoare la data `la_data` după perioadele vectorului: True / False; None dacă obligația n-are perioade
    în vector (decide atunci valoarea curentă din firma_profil)."""
    cur.execute("SELECT to_regclass(%s)", ("%s.vector_fiscal_perioade" % schema,))
    if cur.fetchone()[0] is None:
        return None
    cur.execute("SELECT de_la, pana_la FROM %s.vector_fiscal_perioade WHERE obligatie = %%s" % _s(schema), (obligatie,))
    per = cur.fetchall()
    if not per:
        return None
    d = _dt.date.fromisoformat(str(la_data)[:10])
    return any(p[0] <= d and (p[1] is None or d <= p[1]) for p in per)


def tva_incheiata_la(cur, schema):
    """[17.5-K59, AC444] Data la care s-a încheiat înregistrarea în scopuri de TVA după vector (sfârșitul ultimei perioade TVA, când nu mai e
    nicio perioadă în vigoare): 'AAAA-LL-ZZ' sau None (fără perioade TVA ori cu o perioadă deschisă)."""
    cur.execute("SELECT to_regclass(%s)", ("%s.vector_fiscal_perioade" % schema,))
    if cur.fetchone()[0] is None:
        return None
    cur.execute("SELECT bool_or(pana_la IS NULL), max(pana_la) FROM %s.vector_fiscal_perioade WHERE obligatie = 'tva'" % _s(schema))
    r = cur.fetchone()
    if not r or r[0] is None or r[0] or r[1] is None:
        return None
    return r[1].isoformat()


def intervale_tva(cur, schema):
    """[17.5-K61, AC885] Intervalele în care firma e înregistrată în scopuri de TVA, ca [de_la, sfârșit) (sfârșitul exclusiv: «până la» + 1
    zi; None = în vigoare), lipite când se continuă (lunar până la 11.11, trimestrial de la 12.11 = un singur interval). Sursa: perioadele TVA
    ale vectorului; fără ele, data înregistrării din Date firmă (`platitor_tva_anaf_inceput`, de la ea încolo). [] = nicio dată și niciun
    interval: selecția declarației rămâne întreagă (AC866), nu se aproximează cu prima zi a lunii sau cu luna preluării. `schema` None =
    conexiunea e deja pe schema firmei (search_path), ca la reconcilieri."""
    q = (_s(schema) + ".") if schema else ""
    with cur.connection.cursor() as c:
        per = []
        c.execute("SELECT to_regclass(%s)", (q + "vector_fiscal_perioade",))
        if c.fetchone()[0] is not None:
            c.execute("SELECT de_la, pana_la FROM %svector_fiscal_perioade WHERE obligatie = 'tva' ORDER BY de_la" % q)
            per = [(r[0], (r[1] + _dt.timedelta(days=1)) if r[1] else None) for r in c.fetchall()]
        if not per:
            c.execute("SELECT to_jsonb(f) ->> 'platitor_tva_anaf_inceput' FROM %sfirma_profil f WHERE id = 1" % q)
            r = c.fetchone()
            if r and r[0]:
                per = [(_dt.date.fromisoformat(str(r[0])[:10]), None)]
    lipite = []
    for de_la, sf in per:
        if lipite and lipite[-1][1] is None:
            break   # intervalul în vigoare le cuprinde pe cele de după el
        if lipite and de_la <= lipite[-1][1]:
            lipite[-1] = (lipite[-1][0], None if sf is None else max(sf, lipite[-1][1]))
        else:
            lipite.append((de_la, sf))
    return lipite


def fereastra_inregistrata(cur, schema, inceput, sfarsit):
    """[17.5-K61, AC885] Fereastra perioadei fiscale a TVA [inceput, sfarsit) intersectată cu intervalul real de înregistrare în scopuri de
    TVA (data de început inclusivă), pentru D300, D394 și controalele lor independente: aceleași date de exigibilitate / deducere și de
    emitere / primire, numai în zilele în care firma e înregistrată (CF art. 310 alin. (10), art. 323 alin. (1)–(2); OPANAF 2194/2025, D394
    pct. 1 lit. a) și b), persoanele înregistrate conform art. 316). -> (inceput, sfarsit) ca `datetime.date`. Fără dată și fără interval:
    fereastra neschimbată. Fără nicio zi de înregistrare în perioadă: fereastra goală (inceput, inceput). Două intervale despărțite în aceeași
    perioadă (scoatere din evidență și reînregistrare) nu se lipesc tăcut: refuz cu perioadele numite."""
    inc = inceput if isinstance(inceput, _dt.date) else _dt.date.fromisoformat(str(inceput)[:10])
    sf = sfarsit if isinstance(sfarsit, _dt.date) else _dt.date.fromisoformat(str(sfarsit)[:10])
    intervale = intervale_tva(cur, schema)
    if not intervale:
        return inc, sf
    bucati = [(max(inc, a), min(sf, b) if b else sf) for a, b in intervale]
    bucati = [(a, b) for a, b in bucati if a < b]
    if not bucati:
        return inc, inc
    if len(bucati) > 1:
        raise ValueError("Perioada %s–%s cuprinde mai multe intervale de înregistrare în scopuri de TVA (%s): decontul nu se calculează "
                         "pe zile în care firma nu era înregistrată. Verifică perioadele TVA din Date firmă › Vectorul fiscal." % (
                             _data_ro(inc), _data_ro(sf - _dt.timedelta(days=1)),
                             "; ".join("%s–%s" % (_data_ro(a), _data_ro(b - _dt.timedelta(days=1))) for a, b in bucati)))
    return bucati[0]


def d112(conn, schema):
    """[AC511] Periodicitatea D112 din vector: obligațiile salariale (412, 432, 480, 602) în vigoare și de când. None fără ele."""
    p = [x for x in lista(conn, schema) if x["obligatie"] in SALARIALE]
    if not p:
        return None
    curente = [x for x in p if x["pana_la"] is None]
    pers = sorted({x["periodicitate"] or "lunar" for x in (curente or p)})
    return {"periodicitate": pers[0] if len(pers) == 1 else ", ".join(pers), "de_la": min(x["de_la"] for x in (curente or p)),
            "obligatii": sorted({x["obligatie"] for x in (curente or p)})}


# ---------- surse ----------
_RE_DATA = re.compile(r"\b(\d{2})[./-](\d{2})[./-](\d{4})\b")
_RE_PER = re.compile(r"\b(lunar|trimestrial|semestrial|anual)\b", re.IGNORECASE)


def din_text(text):
    """PURĂ. Rândurile perioadelor din textul unui «Vector fiscal» (PDF trecut prin pdftotext): pe fiecare rând, obligația (TVA sau codul ei),
    periodicitatea și una sau două date (de la / până la). Rândurile fără obligație sau fără dată se sar. -> listă de dict (de confirmat)."""
    out = []
    for ln in str(text or "").splitlines():
        jos = ln.lower()
        date = ["%s-%s-%s" % (m.group(3), m.group(2), m.group(1)) for m in _RE_DATA.finditer(ln)]
        if not date:
            continue
        if "valoarea ad" in jos or re.search(r"\btva\b", jos):
            ob = "tva"
        else:
            m = re.search(r"(?<![0-9.])(\d{3})(?![0-9.])", ln)
            if not m:
                continue
            ob = m.group(1)
        mp = _RE_PER.search(ln)
        out.append({"obligatie": ob, "periodicitate": mp.group(1).lower() if mp else None, "de_la": date[0],
                    "pana_la": date[1] if len(date) > 1 else None})
    return out


def din_pdf(continut):
    """Textul PDF-ului «Vector fiscal» (pdftotext, păstrând coloanele) -> rândurile perioadelor. Un PDF deteriorat sau fără text = refuz."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(continut)
        f.flush()
        try:
            r = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise _erori.FormatNeacceptat("PDF-ul nu s-a putut citi (%s)." % e)
    if r.returncode != 0:
        raise _erori.FormatNeacceptat("PDF-ul nu se poate citi: e deteriorat sau protejat. Descarcă din nou «Vector fiscal» din SPV.")
    rand = din_text(r.stdout.decode("utf-8", "replace"))
    if not rand:
        raise _erori.DateInvalide("În PDF nu s-a găsit nicio perioadă a vectorului fiscal (obligația cu datele ei). Verifică documentul "
                                  "sau introdu perioadele de mână.")
    return rand


def din_anaf(cui):
    """Perioadele de înregistrare în scopuri de TVA din ANAF (serviciul v9; în probe, răspunsul pregătit): fiecare perioadă devine un rând
    TVA cu «de la» / «până la»; periodicitatea decontului nu vine de la ANAF — o alege contabilul la previzualizare."""
    from core import anaf_api
    r = anaf_api.valideaza_cui([cui])
    z = r[0] if r else {}
    if not z.get("gasit"):
        raise _erori.Inexistent("ANAF nu are datele firmei cu CUI %s." % cui)
    out = []
    for p in z.get("tva_perioade") or []:
        if p.get("inceput"):
            out.append({"obligatie": "tva", "periodicitate": None, "de_la": p["inceput"][:10], "pana_la": (p.get("sfarsit") or "")[:10] or None})
    if not out:
        raise _erori.Inexistent("ANAF nu arată nicio perioadă de înregistrare în scopuri de TVA pentru CUI %s." % cui)
    return out


def _tab(schema):
    return ("%s.vector_fiscal_perioade" % _s(schema)) if schema else "vector_fiscal_perioade"


def perioade(cur, schema, obligatie):
    """[AC851 / AC863] Perioadele obligației, în ordinea începutului: [(periodicitate, de_la, pana_la)]; [] fără tabelă sau fără perioade.
    `schema` None = schema curentă a conexiunii (search_path-ul firmei)."""
    cur.execute("SELECT to_regclass(%s)", (_tab(schema),))
    r = cur.fetchone()
    if (r[0] if not isinstance(r, dict) else list(r.values())[0]) is None:
        return []
    cur.execute("SELECT periodicitate, de_la, pana_la FROM %s WHERE obligatie = %%s ORDER BY de_la" % _tab(schema), (obligatie,))
    return [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in cur.fetchall()]


def periodicitate_din(per, la_data):
    """[AC863] Periodicitatea în vigoare la `la_data` din lista `perioade(...)`, sau None (nicio perioadă nu o cuprinde)."""
    for periodicitate, de_la, pana_la in reversed(per or []):
        if de_la <= la_data and (pana_la is None or la_data <= pana_la):
            return periodicitate or "in_vigoare"
    return None


def seteaza_inceput(cur, schema, obligatie, periodicitate, de_la, user_id=None):
    """[AC851 / AC863] Perioada CURENTĂ a obligației, cum o declară contabilul în Date firmă (data de început și, unde e cazul,
    periodicitatea): fără perioadă -> se adaugă; aceeași -> nimic; o perioadă deschisă cu alt început / altă periodicitate -> dacă noul
    început e după ea, ea se închide în ajun și începe una nouă (istoricul rămâne); altfel e o corectură a perioadei deschise. O corectură
    care ar călca peste o perioadă închisă se refuză numit. Nu face commit."""
    de_la = _data(de_la, "Data de început")
    if de_la is None:
        return None
    per = periodicitate or None
    tab = _tab(schema)
    cur.execute("SELECT id, periodicitate, de_la, pana_la FROM %s WHERE obligatie = %%s ORDER BY de_la" % tab, (obligatie,))
    toate = [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in cur.fetchall()]
    deschisa = next((x for x in reversed(toate) if x[3] is None), None)
    if deschisa and deschisa[1] == per and deschisa[2] == de_la:
        return deschisa[0]
    if deschisa and de_la > deschisa[2]:
        cur.execute("UPDATE %s SET pana_la = %%s WHERE id = %%s" % tab, (de_la - _dt.timedelta(days=1), deschisa[0]))
    elif deschisa:
        inchise = [x for x in toate if x[0] != deschisa[0] and x[3] is not None and x[3] >= de_la]
        if inchise:
            raise _erori.Conflict("Data de început (%s) cade peste perioada %s–%s a aceleiași obligații. Alege o dată de după ea."
                                  % (_data_ro(de_la), _data_ro(inchise[-1][2]), _data_ro(inchise[-1][3])))
        cur.execute("UPDATE %s SET de_la = %%s, periodicitate = %%s WHERE id = %%s" % tab, (de_la, per, deschisa[0]))
        return deschisa[0]
    cur.execute("INSERT INTO %s (obligatie, periodicitate, de_la, pana_la, sursa, creat_de_id) VALUES (%%s, %%s, %%s, NULL, 'manual', %%s) "
                "RETURNING id" % tab, (obligatie, per, de_la, user_id))
    r = cur.fetchone()
    return r[0] if not isinstance(r, dict) else r["id"]


def inregistrat_317_la(cur, schema, la_data):
    """[AC851] Firma e înregistrată în scopuri de TVA conform art. 316 (plătitor) sau art. 317 la `la_data`? Plătitorul: da. Neplătitorul:
    perioadele «317» ale vectorului decid la dată; fără perioade, marcajul din profil (istoric incomplet: dovada datei lipsește).
    -> True / False; None când nici perioadele, nici marcajul nu spun (înregistrarea neleasă în Date firmă)."""
    p = ("%s." % _s(schema)) if schema else ""
    cur.execute("SELECT count(*) FROM pg_attribute WHERE attrelid = to_regclass(%s) AND attname IN ('platitor_tva', 'inreg_art317') "
                "AND NOT attisdropped", ("%sfirma_profil" % p,))
    r = cur.fetchone()
    if (r[0] if not isinstance(r, dict) else list(r.values())[0]) != 2:
        return None   # fără profilul firmei (ori fără coloanele regimului) regimul nu se poate citi: nu se decide nimic în locul contabilului
    cur.execute("SELECT platitor_tva, inreg_art317 FROM %sfirma_profil WHERE id = 1" % p)
    r = cur.fetchone()
    plat, art317 = (r["platitor_tva"], r["inreg_art317"]) if isinstance(r, dict) else (r or (None, None))
    if plat:
        return True
    per = perioade(cur, schema, "317")
    if per:
        return periodicitate_din(per, la_data) is not None
    return None if art317 is None else bool(art317)
