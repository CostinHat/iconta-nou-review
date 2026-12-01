"""17.5-F11 · proba REAL a arhitectului (Claude; r3 corectată după verificarea r2; fixată la fișă pe E_F8 = b2ff68ba, 29.11.2026), pe copia 8019 restaurată.
Model: e2e_fundatie_17_5_F8.py (măsuri pe ID și rezoluție în masuri.json, capturi cu SHA-256, analiza aici, reluată de citeste_rezultat_17_5_F11.py).
Fiecare g.ID se măsoară la 1366×768 și 603×590, cu captura lui.

  g.1 martor · firmă › Operațiuni speciale › Decontări asociați › «←» = Operațiuni speciale ale aceleiași firme; firmă › Consultanță fiscală › «←» =
      fereastra aceleiași firme (nume și CUI în antet).
  g.2 AC237 · Cabinet › Hotărâri AGA › rândul firmei alese › «←» = lista «Hotărâri AGA», cu rândul firmei și derularea de dinainte; fereastra deschisă
      poartă firma aleasă (nume, CUI, bara «În lucru») și operația dividend.
  g.3 AC239 · Cabinet › Consultanță fiscală › rândul firmei alese › «←» = lista cabinetului, cu rândul și derularea; fereastra deschisă e a firmei alese.
  g.4 AC240 · Cabinet › Control fiscal › «Deschide» pe firma aleasă, din două stări citite: altă firmă în lucru; aceeași firmă în lucru. Antetul
      «Detaliu firmă» poartă numele și CUI-ul firmei alese, iar bara «În lucru» firma aleasă.
  g.5 AC242 · Registrul de evidență fiscală: singurul principal e «Descarcă PDF», în bara de jos; «Adaugă ajustarea» e secundar, vizibil, activ, în corp.
  g.6 AC238 · «Control fiscal» al cabinetului: exact un semn «?» vizibil în titlu, pentru F022, pe rândul textului; clicul deschide ajutorul F022.
  g.7 AC219.1 · «Schimbă seria / numerotarea»: text în casetă pe ambele axe, normal și cu caseta strânsă până la rupere (independent de font);
      butonul activ; clicul deschide «Numerotare facturi».
  g.8 martor AC224 · Produse: un produs existent în nomenclator (ales din răspunsul API), scris și salvat din nou: răspunsul «existent» pentru acel
      produs, refuzul cu numele lui vizibil întreg, «Salvează» singurul principal în bară; aceleași produse înainte și după.
Pregătire: rezumatele «hotarari_aga» și «consultanta» lipsesc din snapshot; proba le calculează o dată pe copie (firma_rezumat.recalculeaza_firma) și
păstrează rezultatul. O pregătire imposibilă, o listă fără firmă sau un gest care nu se poate face = {"neexecutat": …} = NEEXECUTAT, niciodată PICĂ sau TRECE.
"""

import hashlib
import json
import math
from urllib.parse import urlsplit
import re
from pathlib import Path

LOT = "17_5_F11"
NOD = "test_fundatie_17_5_F11"
IDS = tuple("g.%d" % n for n in range(1, 9))
DIM = ((1366, 768), (603, 590))
CONT_PROBA = "dovada.71507@sesiuneab.test"
F1 = "F1 Comert Stoc SRL"
TOP = ".fereastra-overlay:not(.fundal) "
AJUTOR_CONTROL = "F022"
ACTIUNE_AJUSTARE = "POST /tenants/{tenant_id}/ajustari-fiscale"

SUS = "const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop();"
TXT = "const txt = e => (e ? e.textContent.replace(/\\s+/g, ' ').trim() : null);"
VIZ = ("const viz = e => !!e && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) && e.getClientRects().length > 0 "
       "&& (() => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })();")
ZONA = "const zona = t => t ? (t.querySelector('.fereastra-corp .zona-derulare') || t.querySelector('.fereastra-corp')) : null;"
STABIL = """() => new Promise((ok, rau) => { const t = setTimeout(() => rau(Error('pagina nedesenata')), 3000);
  requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); ok(true); })); })"""
JS_STARE = "(firma) => {" + TXT + VIZ + ZONA + """ const o = [...document.querySelectorAll('.fereastra-overlay:not(.fundal)')]; const t = o.length ? o[o.length - 1] : null;
  const bara = document.querySelector('.subbara-firma'); let lucru = null; try { lucru = JSON.parse(sessionStorage.getItem('iconta_firma_in_lucru') || 'null'); } catch (e) {}
  const s = {nivel: o.length, antet: t ? txt(t.querySelector('.fereastra-antet')) : null, titlu: t ? txt(t.querySelector('h2.pf-titlu, h2')) : null,
             bara_in_lucru: viz(bara) ? txt(bara) : null, in_lucru_id: lucru ? lucru.id : null};
  const num=t?.querySelector('.fereastra-antet .fir-firma-nume'), cui=t?.querySelector('.fereastra-antet .fir-firma-cui');
  s.entitate_vizibila = viz(num) && viz(cui);
  const u=JSON.parse(sessionStorage.getItem('iconta_user')||'{}');
  s.cabinet_nume=u.nume_firma||null; s.cabinet_cui=String(u.cui_firma||'');
  if (t && firma) { const z = zona(t); s.derulare = z ? Math.round(z.scrollTop) : null; s.zona = z ? [String(z.className).slice(0, 60), z.clientHeight, z.scrollHeight] : null;
    s.randuri = [...t.querySelectorAll('#cc-lista tbody tr')].map(r=>[...r.cells].map(txt));
    s.rand = s.randuri.filter(r => r[0]===firma.nume+' · CUI '+firma.cui).length===1; }
  return s; }"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def _titlu(s):
    return re.sub(r"\s*\?\s*$", "", (s or {}).get("titlu") or "")


def _entitate(s):
    """Entitatea din antet: tot ce stă înaintea primei verigi «›», fără săgeată și fără «✕»."""
    return re.sub(r"\s*✕\s*$", "", re.sub(r"^←\s*", "", ((s or {}).get("antet") or "").split("›")[0])).strip()


def _poarta(s, f):
    """Starea `s` a ferestrei poartă firma `f` (nume și CUI în entitatea antetului, numele în bara «În lucru»)."""
    e = _entitate(s)
    if not isinstance(f,dict) or type(f.get("id")) is not int or f["id"]<=0:
        return False
    nume, cui=f.get("nume"), f.get("cui")
    identitate=re.fullmatch(r"(.+?)\s*·\s*CUI\s+([0-9]+)",e)
    return bool(identitate and identitate.groups()==(nume,cui) and s.get("entitate_vizibila") is True
                and s.get("bara_in_lucru")==nume and type(s.get("in_lucru_id")) is int and s["in_lucru_id"]==f["id"])


def pregatit(pregatire, firma, aspect):
    r=pregatire.get(str(firma["id"])) or {}
    return isinstance(r.get("valori"),dict) and aspect in r["valori"] and isinstance(r.get("erori"),dict) and aspect not in r["erori"]


def amprenta_dovezi(d):
    h=hashlib.sha256()
    for n in ("masuri.json","capturi.json","pregatire.json"):
        h.update(hashlib.sha256((d/n).read_bytes()).digest())
    return h.hexdigest()


def nume_png(i,z):
    return f"{i.replace('.','')}_{z}.png"


# ───────────────────────── analizele (pure; le reia cititorul) ─────────────────────────
def a_g1(m):
    r = []
    f = m.get("firma")
    a = m.get("dupa_asociati") or {}
    if _titlu(a) != "Operațiuni speciale" or not _poarta(a, f):
        r.append("martor: «←» din Decontări asociați duce în «%s» / «%s»" % (_titlu(a), _entitate(a)))
    c = m.get("dupa_consultanta_firma") or {}
    if c.get("fereastra_firmei") is not True or not _poarta(c, f) or "›" in (c.get("antet") or ""):
        r.append("martor: «←» din Consultanță fiscală a firmei nu readuce fereastra firmei: «%s»" % (c.get("antet") or ""))
    return r


def _a_cabinet(m, titlu_lista, titlu_deschis):
    r = []
    f, lista, d, i = m.get("firma"), m.get("lista") or {}, m.get("deschis") or {}, m.get("dupa_inapoi") or {}
    ident=re.fullmatch(r"(.+?)\s*·\s*CUI\s+([0-9]+)",_entitate(lista))
    if not ident or ident.groups()!=(lista.get("cabinet_nume"),lista.get("cabinet_cui")):
        return ["NEEXECUTAT: cabinetul de plecare diferă de cel din sesiune"]
    if m.get("pregatit") is not True or not lista.get("randuri") or not _entitate(lista) or lista.get("entitate_vizibila") is not True:
        return ["NEEXECUTAT: pregătirea, antetul sau conținutul listei de plecare lipsește"]
    if _titlu(lista) != titlu_lista or lista.get("rand") is not True or type(lista.get("derulare")) is not int or abs(lista["derulare"]-160)>2:
        return ["NEEXECUTAT: lista de plecare fără rândul firmei sau nederulată: %s" % lista]
    if not re.search(titlu_deschis, _titlu(d)):
        r.append("«Deschide» ajunge în «%s»" % _titlu(d))
    if not _poarta(d, f):
        r.append("fereastra deschisă nu poartă firma aleasă %s: antet «%s», în lucru «%s»" % ((f or {}).get("nume"), _entitate(d), d.get("bara_in_lucru")))
    if _titlu(i) != titlu_lista or _entitate(i) != _entitate(lista):
        r.append("«←» duce în «%s» / «%s», nu în lista «%s»" % (_titlu(i), _entitate(i), titlu_lista))
    else:
        if i.get("rand") is not True or i.get("randuri")!=lista["randuri"] or i.get("entitate_vizibila") is not True:
            r.append("lista readusă nu are rândul firmei alese")
        if not isinstance(i.get("derulare"), int) or abs(i["derulare"] - lista["derulare"]) > 2:
            r.append("derularea listei: %s înainte, %s după «←»" % (lista.get("derulare"), i.get("derulare")))
    return r


def a_g2(m):
    r = _a_cabinet(m, "Hotărâri AGA", r"^Decontări asociați")
    if not r or not r[0].startswith("NEEXECUTAT"):
        if m.get("operatie") != "dividend":
            r.append("operația aleasă: %s" % m.get("operatie"))
    return r


def a_g3(m):
    return _a_cabinet(m, "Consultanță fiscală", r"^Consultanță fiscală$")


def a_g4(m):
    r = []
    f = m.get("firma") or {}
    for caz, aceeasi in (("alta_firma_in_lucru", False), ("aceeasi_firma_in_lucru", True)):
        c = m.get(caz) or {}
        ini = c.get("in_lucru_initial")
        expect=(f if aceeasi else m.get("alta",{})).get("id")
        if type(ini) is not int or ini<=0 or ini!=expect or (ini == f.get("id")) is not aceeasi:
            return ["NEEXECUTAT: %s: firma în lucru la plecare %s, firma aleasă %s" % (caz, ini, f.get("id"))]
        s = c.get("deschis") or {}
        if not re.search(r"›\s*Detaliu firmă\s*✕?\s*$",s.get("antet") or "") or not _poarta(s,f):
            r.append("%s: antetul «%s», în lucru «%s»" % (caz, (s.get("antet") or "")[:90], s.get("bara_in_lucru")))
    return r


def a_g5(m):
    p, a = m.get("principale"), m.get("ajustare")
    if not isinstance(p, list) or not isinstance(a, dict):
        return ["NEEXECUTAT: Registrul de evidență fiscală nemăsurat"]
    r = []
    if [(x.get("text"), x.get("in_bara")) for x in p] != [("Descarcă PDF", True)]:
        r.append("butoane cu aspect de principal: %s" % [(x.get("text"), x.get("in_bara")) for x in p])
    if not (a.get("vizibil") is True and a.get("secundar") is True and a.get("primar") is False and a.get("in_bara") is False
            and a.get("handler") is True and a.get("in_corp") is True and a.get("activ") is True and a.get("actiune") == ACTIUNE_AJUSTARE and a.get("text") == "Adaugă ajustarea"):
        r.append("«Adaugă ajustarea»: %s" % a)
    return r


def a_g6(m):
    s = m.get("semne")
    if not isinstance(s, list) or not isinstance(m.get("titlu_text"), dict):
        return ["NEEXECUTAT: titlul ferestrei «Control fiscal» a cabinetului nemăsurat: %s" % m.get("titlu_text")]
    t=m["titlu_text"]
    if not _interval(t):
        return ["NEEXECUTAT: fragment de titlu fără înălțime măsurabilă"]
    if len(s) != 1 or s[0].get("ajutor") != AJUTOR_CONTROL:
        return ["semne «?» vizibile în titlu: %s (se cere exact unul, %s)" % ([x.get("ajutor") for x in s], AJUTOR_CONTROL)]
    r = []
    t = m["titlu_text"]
    if not (_interval(s[0]) and s[0]["sus"] < t["jos"] and s[0]["jos"] > t["sus"]):
        r.append("semnul «?» nu e pe rândul titlului: semn %s–%s, text %s–%s" % (s[0]["sus"], s[0]["jos"], t["sus"], t["jos"]))
    d = m.get("deschidere") or {}
    if d.get("url")!="/ajutor/F022" or d.get("stare_http") != 200 or "Ajutor" not in (d.get("antet") or "") or not d.get("catalog") or not isinstance(d["catalog"],list) or not all(type(v) is str and v.strip() for v in d["catalog"]) or d.get("afisat")!=d["catalog"]:
        r.append("clicul pe semn nu deschide ajutorul %s: %s" % (AJUTOR_CONTROL, d))
    return r


def _interval(x):
    return isinstance(x,dict) and all(type(x.get(k)) in (int,float) and math.isfinite(x[k]) for k in ("sus","jos")) and x["jos"]>x["sus"]


def _in_caseta(x):
    return isinstance(x, dict) and all(isinstance(x.get(k), bool) for k in ("iese_vertical", "iese_lateral", "taiat")) and all(type(x.get(k)) is int and x[k]>0 for k in ("randuri","buton_w","buton_h","text_w","text_h"))


def a_g7(m):
    n, s = m.get("normal"), m.get("strans")
    if not _in_caseta(n) or not _in_caseta(s) or not isinstance(m.get("activ"), bool):
        return ["NEEXECUTAT: «Schimbă seria / numerotarea» nemăsurat: %s / %s" % (n, s)]
    if type(s.get("latime")) is not int or s["latime"]<=0 or s["randuri"] < 2:
        return ["NEEXECUTAT: caseta strânsă la %s px nu rupe textul" % s.get("latime")]
    r = []
    for nume, x in (("normal", n), ("strâns", s)):
        if x["iese_vertical"] or x["iese_lateral"] or x["taiat"] or x["text_w"]>x["buton_w"]+1 or x["text_h"]>x["buton_h"]+1:
            r.append("%s: textul iese din buton (text %s×%s, buton %s×%s)" % (nume, x.get("text_w"), x.get("text_h"), x.get("buton_w"), x.get("buton_h")))
    if not m["activ"]:
        r.append("butonul e inactiv")
    if m.get("serie_editabila") is not True or not re.search(r"›\s*Numerotare facturi\s*✕?\s*$",((m.get("dupa_clic") or {}).get("antet") or "")):
        r.append("clicul nu deschide «Numerotare facturi»: «%s»" % ((m.get("dupa_clic") or {}).get("antet") or ""))
    return r


def a_g8(m):
    p = m.get("produs")
    if not isinstance(p,dict) or type(p.get("id")) is not int or p["id"]<=0 or not isinstance(p.get("denumire"),str) or not p["denumire"].strip():
        return ["NEEXECUTAT: niciun produs existent în nomenclator"]
    if not isinstance(m.get("randuri_inainte"), int) or not isinstance(m.get("randuri_dupa"), int) \
            or not isinstance(m.get("produse_inainte"), list) or not isinstance(m.get("produse_dupa"), list) or not isinstance(m.get("raspuns"), dict):
        return ["NEEXECUTAT: numărătorile sau răspunsul salvării lipsesc"]
    avant,apres=m["produse_inainte"],m["produse_dupa"]
    for rows in (avant,apres):
        if not all(type(r) is list and len(r)==2 and type(r[0]) is int and r[0]>0 and isinstance(r[1],str) and r[1].strip() for r in rows) or len({r[0] for r in rows})!=len(rows):
            return ["NEEXECUTAT: nomenclator ambiguu"]
    if [p["id"],p["denumire"]] not in avant or type(m["randuri_inainte"]) is not int or m["randuri_inainte"]<len(avant):
        return ["NEEXECUTAT: produsul lipsește din nomenclator ori numărul inițial este invalid"]
    if type(m["randuri_dupa"]) is not int or m["randuri_dupa"]<0:
        return ["NEEXECUTAT: numărătoarea finală invalidă"]
    r = []
    pr = m.get("principale") or []
    if [(x.get("text"), x.get("in_bara")) for x in pr] != [("Salvează", True)]:
        r.append("principalul cu formularul deschis: %s" % [(x.get("text"), x.get("in_bara")) for x in pr])
    rs = m["raspuns"]
    if rs.get("stare_http") not in (200, 201) or rs.get("cerere")!=p["denumire"] or (rs.get("date") or {}).get("existent") is not True or type((rs.get("date") or {}).get("id")) is not int or rs["date"]["id"]!=p["id"] or (rs.get("date") or {}).get("denumire") != p["denumire"]:
        r.append("salvarea nu răspunde «existent» pentru «%s»: %s" % (p["denumire"], rs))
    ms = m.get("mesaj") or {}
    if "există deja" not in (ms.get("text") or "") or ("„"+p["denumire"]+"”") not in (ms.get("text") or ""):
        r.append("refuzul duplicatului nu numește produsul: «%s»" % (ms.get("text") or "")[:90])
    elif ms.get("vizibil") is not True:
        r.append("refuzul duplicatului nu se vede întreg în fereastră: %s" % ms)
    if m["randuri_dupa"] != m["randuri_inainte"] or m["produse_dupa"] != m["produse_inainte"]:
        r.append("produsele s-au schimbat: %s → %s rânduri" % (m["randuri_inainte"], m["randuri_dupa"]))
    return r


def masura_completa(i, m):
    """Un câmp omis nu dovedește un defect al interfeței. Absența observată se scrie explicit."""
    def are(obj,*chei):
        return isinstance(obj,dict) and all(k in obj for k in chei)
    def fereastra(obj):
        return are(obj,"antet","titlu","in_lucru_id","bara_in_lucru","entitate_vizibila")
    if i=="g.1":
        return fereastra(m.get("dupa_asociati")) and fereastra(m.get("dupa_consultanta_firma")) and are(m,"firma")
    if i in ("g.2","g.3"):
        return (are(m,"firma","lista","deschis","dupa_inapoi","pregatit") and (i!="g.2" or "operatie" in m)
                and all(fereastra(m[k]) for k in ("lista","deschis","dupa_inapoi"))
                and all(are(m[k],"derulare","rand","randuri") for k in ("lista","dupa_inapoi")))
    if i=="g.4":
        return are(m,"firma","alta") and all(are(m.get(k),"in_lucru_initial","deschis") and fereastra(m[k]["deschis"])
                                            for k in ("alta_firma_in_lucru","aceeasi_firma_in_lucru"))
    if i=="g.5":
        a=m.get("ajustare")
        return are(m,"principale") and (are(a,"vizibil","exista") and (a["exista"] is False or
                    are(a,"text","primar","secundar","in_bara","in_corp","actiune","activ","handler")))
    if i=="g.6":
        if m.get("semne") and len(m["semne"])==1 and m["semne"][0].get("ajutor")==AJUTOR_CONTROL:
            return are(m.get("deschidere"),"url","stare_http","antet","afisat","catalog")
    if i=="g.7":
        return are(m,"normal","strans","activ","serie_editabila") and (m.get("activ") is False or fereastra(m.get("dupa_clic")))
    if i=="g.8":
        return are(m,"principale","mesaj","raspuns") and are(m["mesaj"],"text","vizibil") and are(m["raspuns"],"cerere","date","stare_http")
    return True


def _cu_stare(i,fn):
    def f(m):
        if not isinstance(m, dict) or m.get("neexecutat"):
            return ["NEEXECUTAT: %s" % (m.get("neexecutat") if isinstance(m, dict) else "măsură lipsă")]
        try:
            if not masura_completa(i,m):
                return ["NEEXECUTAT: măsură incompletă pentru "+i]
            return fn(m)
        except (KeyError,TypeError,AttributeError,IndexError,ValueError) as e:
            return ["NEEXECUTAT: măsură incompletă: "+str(e)]
    return f


ANALIZE = {i: _cu_stare(i,fn) for i, fn in zip(IDS, (a_g1, a_g2, a_g3, a_g4, a_g5, a_g6, a_g7, a_g8))}


def verdict(motive):
    """«neexecutat» dacă vreo rezoluție are un motiv NEEXECUTAT; altfel «pica» dacă există motive; altfel «trece»."""
    toate = [x for v in motive.values() for x in v]
    if any(x.startswith("NEEXECUTAT") for x in toate):
        return "neexecutat"
    return "pica" if toate else "trece"


def analiza(masuri):
    dims = {"%dx%d" % d for d in DIM}
    out = {}
    for i in IDS:
        if set(masuri.get(i) or {}) != dims:
            raise ValueError("Rezoluții incomplete pentru " + i)
        out[i] = {z: ANALIZE[i](masuri[i][z]) for z in sorted(dims)}
    return out


class Neexecutat(Exception):
    pass


# ───────────────────────── măsurarea (pe 8019) ─────────────────────────
def test_fundatie_17_5_F11(browser, capsys, record_property):
    from conftest import BAZA, CAPTURI, sesiune, sql
    from core.ceas_proba import MOMENT_REF
    from e2e_ferestre_17_5_Q5 import acasa, firma, origine_proba

    origine = origine_proba(BAZA)
    if sql("SELECT current_database()")[0][0]!="iconta_test":
        raise Neexecutat("bază de test neconfirmată")
    d = Path(CAPTURI) / LOT
    d.mkdir(parents=True, exist_ok=True)
    capturi = {}
    pregatire = {}
    from core import firma_rezumat as _fr   # pregătirea: rezumatele de consultanță ale firmelor, o dată, pe copie; rezultatul se păstrează
    for tid, schema in sql("SELECT id, schema_name FROM public.tenants ORDER BY id"):
        try:
            pregatire[str(tid)] = json.loads(json.dumps(_fr.recalculeaza_firma(tid, schema, ["hotarari_aga", "consultanta"]), default=str))
        except Exception as e:   # noqa: BLE001 — consemnat; firma care nu se poate calcula nu intră în listă, iar g.2 / g.3 cer firma aleasă în listă
            pregatire[str(tid)] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:200])}

    def stabil(pg):
        pg.evaluate(STABIL)

    def stare(pg, nume=None):
        stabil(pg)
        return pg.evaluate(JS_STARE, nume)

    def poza(pg, i, z):
        f = d / nume_png(i,z)
        if f.exists():
            raise ValueError("captură repetată: " + f.name)
        pg.screenshot(path=str(f))
        capturi[f.name] = {"id": i, "rezolutie": z, "sha256": sha(f.read_bytes())}
        return f.name

    def api(pg, cale):
        return pg.evaluate("""async (cale) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(cale, {headers: {Authorization: 'Bearer ' + t}, cache: 'no-store'}); let dt = null; try { dt = await r.json(); } catch (e) {}
          return {status: r.status, date: dt}; }""", cale)

    def tenantii(pg):
        r = api(pg, "/tenants")
        return [{"id": t["id"], "nume": t.get("nume"), "cui": str(t.get("cui") or "")} for t in ((r["date"] or {}).get("tenants") or []) if t.get("nume")]

    def inapoi(pg, nume=None):
        pg.locator(TOP + ".fereastra-antet .nav-inapoi").first.click()
        pg.wait_for_timeout(1500)
        return stare(pg, nume)

    def card_cabinet(pg, titlu):
        """Cardul de pe pagina principală cu titlul exact; secțiunile pliate se deschid întâi."""
        acasa(pg)
        pg.wait_for_timeout(1500)
        c = pg.locator("button.cab-card").filter(has=pg.locator(".cab-card-titlu", has_text=re.compile("^%s$" % re.escape(titlu))))
        c.first.wait_for(state="attached", timeout=20000)
        for _ in range(4):
            if c.first.is_visible():
                break
            pg.wait_for_timeout(1000)
            for b in pg.locator("button[aria-expanded='false'][aria-controls]").all():
                if b.is_visible():
                    b.click()
                    pg.wait_for_timeout(300)
        c.first.scroll_into_view_if_needed()
        c.first.click()
        pg.wait_for_timeout(2500)
        stabil(pg)

    def g1(pg, z):
        f = next((t for t in tenantii(pg) if t["nume"] == F1), None)
        if not f:
            raise Neexecutat("firma martor %s lipsește din portofoliul contului" % F1)
        firma(pg, F1, "#fa-operatiuni")
        pg.locator(TOP + "[data-op='asociati']").first.click()
        pg.locator(TOP + "#op-operatie").wait_for(state="attached", timeout=20000)
        m = {"firma": f, "dupa_asociati": inapoi(pg)}
        firma(pg, F1, "#fa-consultanta")
        pg.wait_for_timeout(2000)
        s = inapoi(pg)
        s["fereastra_firmei"] = pg.locator(TOP + "#fa-facturi").count() > 0
        m["dupa_consultanta_firma"] = s
        m["captura"] = poza(pg, "g.1", z)
        return m

    def din_cabinet(pg, z, i, card, cheie):
        """Lista cabinetului `card`: firma aleasă din răspunsul API (F1 dacă e în listă), lista derulată, rândul ei deschis, apoi «←»."""
        card_cabinet(pg, card)
        r = api(pg, "/cabinet/consultanta")
        firme = (((r["date"] or {}).get("carduri") or {}).get(cheie) or {}).get("firme") or []
        if not firme:
            raise Neexecutat("lista «%s» fără firme pe copie (pregătire: %s)" % (card, json.dumps(pregatire, ensure_ascii=False)[:300]))
        identitati={(x["id"],x["nume"],x["cui"]) for x in tenantii(pg)}
        eligibile=[x for x in firme if (x.get("tenant_id"),x.get("nume"),str(x.get("cui") or "")) in identitati and pregatit(pregatire,{"id":x["tenant_id"]},cheie)]
        if not eligibile:
            raise Neexecutat("nicio firmă identificată cu aspectul calculat "+cheie)
        ales=next((x for x in eligibile if x.get("nume")==F1),eligibile[0])
        f={"id":ales["tenant_id"],"nume":ales["nume"],"cui":str(ales["cui"])}
        rand=pg.locator(TOP+"#cc-lista tbody tr").filter(has=pg.get_by_role("cell",name=f["nume"]+" · CUI "+f["cui"],exact=True))
        if rand.count()!=1:
            raise Neexecutat("rând de firmă absent sau ambiguu")
        # lista derulabilă, cu martor de poziție: spațiu la capătul zonei pe care o derulează navigatorul (regulă CSS numai în lista cabinetului, rămâne și după redesenare)
        # lista derulabilă, cu martor de poziție (regulă CSS numai în lista cabinetului, rămâne și după redesenare). [arhitect, r4] Fără «:has()»: pe copie
        # zona nativă e «#cc-lista .zona-derulare» (în listă, nu în jurul ei), iar regula r3 nu prindea nimic (derulare 0, NEEXECUTAT). Spațiul de deasupra
        # tabelului se calculează ca, la derularea de 160 px, butonul rândului ales să stea în mijlocul zonei: clicul real nu mai derulează singur zona.
        pg.evaluate("""(f) => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop();
            const c = top.querySelector('.fereastra-corp'); if (!c.querySelector('.zona-derulare')) c.classList.add('proba-f11-corp');
            const z = c.querySelector('.zona-derulare') || c; z.scrollTop = 0;
            const txt = e => e.textContent.replace(/\\s+/g, ' ').trim();
            const r = [...top.querySelectorAll('#cc-lista tbody tr')].find(x => txt(x.querySelector('td')) === f.nume + ' · CUI ' + f.cui);
            const b = [...r.querySelectorAll('button')].find(x => txt(x) === 'Deschide');
            const br = b.getBoundingClientRect(), zr = z.getBoundingClientRect();
            const sus = Math.max(0, Math.round(160 + z.clientHeight / 2 - (br.top + br.height / 2 - zr.top)));
            document.documentElement.style.setProperty('--proba-f11-sus', sus + 'px');
            const s = document.createElement('style'); s.id = 'proba-f11';
            s.textContent = '#cc-lista .zona-derulare::before, #cc-lista.zona-derulare::before, .fereastra-corp.proba-f11-corp::before { content: " "; display: block; height: var(--proba-f11-sus); min-height: var(--proba-f11-sus); flex: none; } '
              + '#cc-lista .zona-derulare::after, #cc-lista.zona-derulare::after, .fereastra-corp.proba-f11-corp::after { content: " "; display: block; height: 1400px; min-height: 1400px; flex: none; }';
            document.head.appendChild(s); z.scrollTop = 160; }""", f)
        pg.wait_for_timeout(300)
        buton=rand.get_by_role("button",name="Deschide",exact=True)
        # Înregistrarea în faza de captură citește derularea efectivă după auto-scroll-ul browserului.
        buton.evaluate("(b,f)=>b.addEventListener('click',()=>{window.f11_start=("+JS_STARE+")(f)},{capture:true,once:true})",f)
        buton.click()
        m={"firma":f,"pregatit":True,"lista":pg.evaluate("()=>window.f11_start")}
        pg.wait_for_timeout(3000)
        m["deschis"] = stare(pg)
        m["operatie"] = pg.evaluate("() => { const s = document.querySelector('" + TOP + "#op-operatie'); return s ? s.value : null; }")
        m["captura"] = poza(pg, i, z)
        m["dupa_inapoi"] = inapoi(pg, f)
        pg.evaluate("() => { const s = document.getElementById('proba-f11'); if (s) s.remove(); }")
        return m

    def g2(pg, z):
        return din_cabinet(pg, z, "g.2", "Hotărâri AGA", "hotarari_aga")

    def g3(pg, z):
        return din_cabinet(pg, z, "g.3", "Consultanță fiscală", "consultanta")

    def g4(pg, z):
        toti = tenantii(pg)
        card_cabinet(pg, "Control fiscal")
        randuri = pg.evaluate("() => {" + SUS + TXT + " return [...top.querySelectorAll('#cf-lista tbody tr')].filter(r => [...r.querySelectorAll('button')].some(b => txt(b) === 'Deschide')).map(r=>txt(r.cells[0])); }")
        f = next((t for t in toti if t["nume"] == F1 and F1 in randuri), None) or next((t for t in toti if t["nume"] in randuri), None)
        alta = next((t for t in toti if f and t["id"] != f["id"]), None)
        if not f or not alta:
            raise Neexecutat("Control fiscal al cabinetului fără o firmă a contului pe rând, sau contul are o singură firmă")
        m = {"firma": f, "alta": alta}
        for caz, de_pus in (("alta_firma_in_lucru", alta), ("aceeasi_firma_in_lucru", f)):
            firma(pg, de_pus["nume"], "#fa-facturi")   # pune firma în lucru, pe drumul aplicației
            card_cabinet(pg, "Control fiscal")
            c = {"in_lucru_initial": stare(pg)["in_lucru_id"]}
            rand=pg.locator(TOP+"#cf-lista tbody tr").filter(has=pg.get_by_role("cell",name=f["nume"],exact=True))
            if rand.count()!=1:
                raise Neexecutat("identitate fiscală absentă sau ambiguă")
            rand.first.locator("button").filter(has_text=re.compile(r"^\s*Deschide\s*$")).first.click()
            pg.wait_for_timeout(3000)
            c["deschis"] = stare(pg)
            m[caz] = c
            if caz == "aceeasi_firma_in_lucru":
                m["captura"] = poza(pg, "g.4", z)
        return m

    def g5(pg, z):
        firma(pg, F1, "#fa-regfiscal")
        pg.wait_for_timeout(3500)
        stabil(pg)
        m = {"principale": pg.evaluate("() => {" + SUS + VIZ + TXT + """ const j = top.querySelector('.fereastra-jos');
                return [...top.querySelectorAll('button.buton-primar,button.fj-principal')].filter(viz).map(b => ({text: txt(b), in_bara: !!(j && j.contains(b))})); }"""),
             "ajustare": pg.evaluate("() => {" + SUS + VIZ + TXT + """ const b = top.querySelector('#aj-adauga'), j = top.querySelector('.fereastra-jos');
                if (!b) return {vizibil:false,exista:false}; b.scrollIntoView({block: 'center'});
                return {exista:true,vizibil: viz(b), text: txt(b), secundar: b.classList.contains('buton-secundar'), primar: b.classList.contains('buton-primar'),
                        in_corp: !!b.closest('.fereastra-corp'), in_bara: !!(j && j.contains(b)), activ: !b.disabled && b.getAttribute('aria-disabled') !== 'true', actiune: b.getAttribute('data-actiune')}; }""")}
        a=m["ajustare"]
        a["handler"]=False
        if a.get("activ") and a.get("vizibil"):
            top=pg.locator(TOP+".fereastra").last
            sel=top.locator("#aj-rand")
            if not sel.evaluate("e=>e.value===''&&e.selectedOptions[0]?.hasAttribute('data-alege')"):
                raise Neexecutat("opțiunea D101 nu este cea goală")
            top.locator("#aj-adauga").click()
            eroare=top.locator('.msg-eroare[data-camp="aj-rand"]')
            a["handler"]=eroare.count()==1 and eroare.is_visible() and bool(eroare.inner_text().strip())
        m["captura"] = poza(pg, "g.5", z)
        return m

    def g6(pg, z):
        card_cabinet(pg, "Control fiscal")
        m = pg.evaluate("() => {" + SUS + VIZ + """ const h = top.querySelector('h2.pf-titlu, h2'); if (!h) return {semne: null, titlu_text: null};
            const semne = [...h.querySelectorAll('.ajutor-btn, [data-ajutor]')].filter(viz).map(s => { const r = s.getBoundingClientRect();
              return {ajutor: s.getAttribute('data-ajutor'), sus: Math.round(r.top), jos: Math.round(r.bottom)}; });
            const w = document.createTreeWalker(h, NodeFilter.SHOW_TEXT); let n, l = null;
            while ((n = w.nextNode())) { if (!n.textContent.trim() || n.parentElement.closest('.ajutor-btn, [data-ajutor]')) continue;
              const g = document.createRange(); g.selectNodeContents(n); l = [...g.getClientRects()].filter(r => r.width > 1).pop() || l; }
            return {semne, titlu_text: l ? {sus: Math.round(l.top), jos: Math.round(l.bottom)} : null}; }""")
        m["captura"] = poza(pg, "g.6", z)
        if [b.get("ajutor") for b in (m["semne"] or [])]==[AJUTOR_CONTROL]:
            with pg.expect_response(lambda r:r.url==origine+"/ajutor/F022" and r.request.method=="GET",timeout=15000) as rr:
                pg.locator(TOP+"h2 [data-ajutor='F022']:visible").click()
            res=rr.value
            if res.status!=200:
                raise Neexecutat("catalog F022 indisponibil: "+str(res.status))
            texte=[v.removeprefix("## ").strip() for v in res.json()["ajutor"].splitlines() if v.strip()]
            cible=pg.locator(TOP+".aj-continut")
            if not texte:
                raise Neexecutat("textul de referință F022 lipsește")
            cible.first.wait_for(state="visible",timeout=5000)
            m["deschidere"]={"url":urlsplit(res.url).path,"stare_http":res.status,"antet":stare(pg)["antet"],"catalog":texte,
                             "afisat":[v.strip() for v in cible.locator(".aj-sec,.aj-p").all_inner_texts()]}
        return m

    JS_CASETA = """(b) => { const g = document.createRange(); g.selectNodeContents(b); const r = b.getBoundingClientRect(), t = g.getBoundingClientRect();
        return {buton_w: Math.round(r.width), buton_h: Math.round(r.height), text_w: Math.round(t.width), text_h: Math.round(t.height),
                randuri: new Set([...g.getClientRects()].map(x => Math.round(x.top))).size,
                iese_vertical: t.bottom > r.bottom + 1 || t.top < r.top - 1, iese_lateral: t.right > r.right + 1 || t.left < r.left - 1,
                taiat: b.scrollHeight > b.clientHeight + 1 || b.scrollWidth > b.clientWidth + 1}; }"""

    def g7(pg, z):
        firma(pg, F1, "#fa-facturi")
        pg.locator(TOP + "#fac-emite").click()
        b = pg.locator(TOP + "#em-schimba-serie")
        b.wait_for(state="attached", timeout=30000)
        b.scroll_into_view_if_needed()
        stabil(pg)
        m = {"normal": b.evaluate(JS_CASETA),
             "activ": b.evaluate("b => !b.disabled && b.getAttribute('aria-disabled') !== 'true' && getComputedStyle(b).pointerEvents !== 'none'")}
        # caseta strânsă: cât cel mai lung cuvânt plus marginile interioare — textul se rupe la orice font, fără să fie împins lateral de un cuvânt
        lat = b.evaluate("""b => { const cs = getComputedStyle(b), c = document.createElement('canvas').getContext('2d'); c.font = cs.font;
            const cuv = Math.max(...b.textContent.trim().split(/\\s+/).map(x => c.measureText(x).width));
            const lat = Math.ceil(cuv + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth) + 6);
            b.style.boxSizing = 'border-box'; b.style.width = lat + 'px'; b.style.maxWidth = lat + 'px'; b.style.minWidth = '0'; return lat; }""")
        stabil(pg)
        m["strans"] = dict(b.evaluate(JS_CASETA), latime=lat)
        m["captura"] = poza(pg, "g.7", z)
        b.evaluate("b => { b.style.width = ''; b.style.maxWidth = ''; b.style.minWidth = ''; b.style.boxSizing = ''; }")
        m["serie_editabila"]=False
        if m["activ"]:
            # [17.5-T] actualizat la AC245, F12 pct. 5 b. Identitatea seriei vine din factura F1, înainte de gest.
            numere = pg.locator(TOP + "#em-numar b").all_inner_texts()
            if len(numere) != 2 or numere[0] != "F1A" or not numere[1].isdigit():
                raise Neexecutat("F1: seria F1A și următorul număr nu au fost identificate înainte de clic")
            b.click()
            pg.locator(TOP + ".fereastra-corp input:visible, " + TOP + "#em-nu:visible").first.wait_for()
            m["dupa_clic"] = stare(pg)
            camp = pg.locator(TOP + "#em-serie-noua")
            numar = pg.locator(TOP + "#em-numar-nou")
            prima = pg.locator(TOP + "#em-nu:visible, " + TOP + "#em-da:visible")
            if (camp.count() == numar.count() == 1 and prima.count() == 0
                    and camp.is_visible() and camp.is_editable() and camp.input_value() == numere[0]
                    and numar.is_visible() and numar.is_editable() and numar.input_value() == numere[1]):
                camp.fill("F11-PROBA")
                m["serie_editabila"] = camp.input_value() == "F11-PROBA"

            # Martor separat, fără scriere. Redăm în navigator răspunsul de primă configurare
            # pentru același tenant. Un GET eșuat nu poate selecta implicit această ramură.
            firma(pg, F1, "#fa-facturi")
            firme = [t for t in tenantii(pg) if t["nume"] == F1]
            if len(firme) != 1:
                raise Neexecutat("tenantul pentru proba primei configurări nu este unic")
            ruta = re.compile(re.escape(origine + "/tenants/%d/facturi/numerotare" % firme[0]["id"]) + r"(?:\?[^#]*)?$")
            servite = []

            def fara_serie(route):
                if route.request.method != "GET":
                    route.abort()
                    return
                route.fulfill(status=200, json={"configurata": False, "serie": None, "urmator_numar": 1})
                servite.append(True)

            pg.route(ruta, fara_serie)
            try:
                pg.locator(TOP + "#fac-emite").click()
                opt = pg.locator(TOP + "#em-nu")
                opt.wait_for(state="visible")
                prima_serie = pg.locator(TOP + "#em-serie2")
                inainte = prima_serie.count() == 1 and not prima_serie.is_visible()
                opt.click()
                prima_serie.wait_for(state="visible")
                prima_ok = (bool(servite) and inainte and prima_serie.is_editable()
                            and pg.locator(TOP + "#em-serie-noua:visible").count() == 0)
                if prima_ok:
                    prima_serie.fill("F11-PRIMA")
                    prima_ok = prima_serie.input_value() == "F11-PRIMA"
                m["prima_configurare_simulata"] = prima_ok
                m["serie_editabila"] = m["serie_editabila"] and prima_ok
            finally:
                pg.unroute(ruta, fara_serie)
        return m

    def g8(pg, z):
        f = next((t for t in tenantii(pg) if t["nume"] == F1), None)
        if not f:
            raise Neexecutat("firma martor %s lipsește" % F1)

        def nomenclator():
            r = api(pg, "/tenants/%d/produse" % f["id"])
            if r["status"]!=200:
                raise Neexecutat("nomenclator indisponibil")
            lista = r["date"] if isinstance(r["date"], list) else ((r["date"] or {}).get("produse") or [])
            return sorted([[p["id"], p.get("denumire")] for p in lista if p.get("id") and not p.get("din_stoc")])

        firma(pg, F1, "#fa-produse")
        pg.locator(TOP + "#pr-add").wait_for(state="visible")
        pg.wait_for_timeout(1000)
        inainte = nomenclator()
        ales = next(([i, n] for i, n in inainte if n and pg.locator(TOP + ".pr-rand[data-id='%s'] .pr-rand-nume" % i).filter(has_text=re.compile('^'+re.escape(n)+'$')).count()==1), None)
        if not ales:
            raise Neexecutat("niciun produs din nomenclator cu rând .pr-rand pe ecran")
        m = {"produs": {"id": ales[0], "denumire": ales[1]}, "produse_inainte": inainte, "randuri_inainte": pg.locator(TOP + ".pr-rand").count()}
        pg.locator(TOP + "#pr-add").click()
        pg.locator(TOP + "#pr-den").wait_for(state="visible")
        pg.locator(TOP + "#pr-den").fill(ales[1])
        with pg.expect_response(lambda r: r.url==origine+"/tenants/%d/produse" % f["id"] and r.request.method == "POST", timeout=20000) as rr:
            pg.locator(TOP + "#pr-salveaza").click()
        try:
            corp = rr.value.json()
        except Exception:   # noqa: BLE001
            corp = None
        m["raspuns"] = {"cerere":rr.value.request.post_data_json.get("denumire"), "stare_http": rr.value.status, "date": corp if isinstance(corp, dict) else {"brut": str(corp)[:200]}}
        for _ in range(16):   # butonul își reia eticheta după răspuns («Se lucrează...» cât durează cererea); cel mult 8 s
            pg.wait_for_timeout(500)
            if not pg.evaluate("() => {" + SUS + " return [...top.querySelectorAll('button')].some(b => /Se lucreaz/.test(b.textContent)); }"):
                break
        stabil(pg)
        m["principale"] = pg.evaluate("() => {" + SUS + VIZ + TXT + """ const j = top.querySelector('.fereastra-jos');
            return [...top.querySelectorAll('button.buton-primar,button.fj-principal')].filter(viz).map(b => ({text: txt(b), in_bara: !!(j && j.contains(b))})); }""")
        m["mesaj"] = pg.evaluate("() => {" + SUS + VIZ + TXT + """ const e = [...top.querySelectorAll('#pr-mesaj, .refuz-salvare, .msg-eroare, [role=alert], [role=status]')].find(x => viz(x) && /există deja/.test(x.textContent));
            if (!e) return {text: null, vizibil: false}; const r = e.getBoundingClientRect();
            const j = top.querySelector('.fereastra-jos'), jt = j ? j.getBoundingClientRect().top : innerHeight;
            const rs=[], w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);
            while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim())continue;
              const range=document.createRange(); range.selectNodeContents(n); rs.push(...[...range.getClientRects()].filter(x=>x.width&&x.height));}
            return {text:txt(e),sus:r.top,jos:r.bottom,bara:jt,vizibil:rs.length>0&&rs.every(x=>
              x.left>=Math.max(0,r.left)-1&&x.right<=Math.min(innerWidth,r.right)+1&&x.top>=Math.max(0,r.top)-1&&
              x.bottom<=Math.min(innerHeight,jt,r.bottom)+1&&[x.left+1,x.right-1].every(px=>e.contains(document.elementFromPoint(px,(x.top+x.bottom)/2))))}; }""")
        m["captura"] = poza(pg, "g.8", z)
        firma(pg, F1, "#fa-produse")
        pg.locator(TOP + "#pr-add").wait_for(state="visible")
        pg.wait_for_timeout(1000)
        m["randuri_dupa"] = pg.locator(TOP + ".pr-rand").count()
        m["produse_dupa"] = nomenclator()
        return m

    masuri = {i: {} for i in IDS}
    for w, h in DIM:
        z = "%dx%d" % (w, h)
        ctx = browser.new_context(viewport={"width": w, "height": h})
        try:
            ctx.clock.set_fixed_time(MOMENT_REF)
            ctx.add_init_script(sesiune(CONT_PROBA))
            pg = ctx.new_page()
            pg.goto(BAZA + "/", wait_until="domcontentloaded")
            for i, fn in zip(IDS, (g1, g2, g3, g4, g5, g6, g7, g8)):
                try:
                    masuri[i][z] = fn(pg, z)
                except Exception as e:   # noqa: BLE001 — un gest care nu se poate face nu e nici roșu, nici verde: NEEXECUTAT
                    masuri[i][z] = {"neexecutat": "%s: %s" % (type(e).__name__, str(e)[:300])}
                    try:
                        if not (d / ("%s_%s.png" % (i.replace(".", ""), z))).exists():
                            masuri[i][z]["captura"] = poza(pg, i, z)
                        acasa(pg)
                    except Exception:   # noqa: BLE001
                        pg.goto(BAZA + "/", wait_until="domcontentloaded")
        finally:
            ctx.close()
    (d / "masuri.json").write_text(json.dumps(masuri, ensure_ascii=False, default=str), encoding="utf-8")
    (d / "capturi.json").write_text(json.dumps(capturi, ensure_ascii=False), encoding="utf-8")
    (d / "pregatire.json").write_text(json.dumps(pregatire, ensure_ascii=False), encoding="utf-8")
    record_property("f11_dovezi",amprenta_dovezi(d))
    record_property("f11_test",sha(Path(__file__).read_bytes()))
    rez = analiza(json.loads((d / "masuri.json").read_text(encoding="utf-8")))
    with capsys.disabled():
        for i in IDS:
            print("VERDICT", i, verdict(rez[i]), flush=True)
            print("MOTIVE", i, json.dumps(rez[i], ensure_ascii=False)[:900], flush=True)
    if any(verdict(rez[i])=="neexecutat" for i in IDS):
        raise Neexecutat("F11_NEEXECUTAT")
    if any(verdict(rez[i])!="trece" for i in IDS):
        raise AssertionError("F11_FUNDATIE")
