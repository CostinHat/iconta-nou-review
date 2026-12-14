"""17.5-F8 · proba REAL a arhitectului (Claude; fixată la fișă pe E_F10 = f7b6b519, 29.11.2026), pe copia oficială 8019 cu iconta_test restaurată.
Model: e2e_fundatie_17_5_F6.py (măsuri pe ID și rezoluție în masuri.json, capturi cu SHA-256, analiza aici, reluată de citeste_rezultat_17_5_F8.py).
Specificația și cifrele snapshotului: specificatie_REAL_F8.md. Fiecare e.ID se măsoară la 1366×768 și 603×590; o subprobă lipsă = NEEXECUTAT.

  e.1  F1 · Stocuri: firma, CUI-ul în antet, rolul contului de probă.
  e.2  AC228/AC229 · fișa «Marfa A»: starea fiecărui rând; totalul validat 122 / 6.244,88 = Stocuri; validarea notei ieșirii 23
       (F1A nr. 12, 20.10) refuzată cât NIR 3 și factura 58 (19.10) sunt în ciornă; numărul de note validate neschimbat.
  e.3  AC231 · avertismentul ResizeObserver nu ridică bara globală; o eroare reală o ridică; principalul ferestrei rămâne clicabil.
  e.4  AC232 · remediul «Contabilizează statul de plată» al constatării 10/2026 (F5) deschide statul F5 pe 10/2026, antetul F5 cu CUI.
  e.5  AC220 · emiterea fără CUI și fără adresă: un singur refuz cu ambele câmpuri; numerotarea seriei neschimbată.
  e.6  AC224 · Produse cu formularul deschis: un singur principal («Salvează»), în bara de jos; mesajul formularului vizibil.
  e.7  AC225/AC226 · Salariat nou cu ciornă de server: anunț + «Renunță»; CNP ≤ 13 cifre; mesaje diferite pentru lungime și control.
  e.8  AC227/AC230 · Mișcări: refuzul ieșirii peste stoc o singură dată; «Intrare» vizibil la deschidere.
  e.9  AC214/AC215/AC216/AC234/AC219 · grila Raport Z, zebra Bancă, Bancă 603 după import, NIR 603, «Schimbă seria» 603.
  e.10 AC217/AC218 · Alege facturile: «Contează selectate» inactiv până la bifă; clic pe rând bifează; țintă ≥ 24×24 cu nume.
  e.11 AC222 · fișa facturii storno F1A9: 1366 → nota → 603 → ← → 1366, principalul rămâne; martorul fără notă.
  e.12 AC221/AC223/AC233/AC235/AC236 · minus U+2212; refuzul contului inexistent; «scade azi»; Ctrl+K SPV; Esc pe «Primii pași».

STARE: calificat pe baza E_F10 (f7b6b519) la fișă, 29.11.2026. Selectorii sunt citiți în codul bazei; contractul API măsurat la e.2 e scris în comanda F8
(pct. 2 e). Scrierile (validarea notei 160, importul extrasului, scadența unei facturi din scadențar) se fac numai pe copia 8019, restaurată la fiecare rulare.
Ce nu se poate măsura întoarce None sau {"eroare": …}, iar analiza îl dă PICĂ, niciodată TRECE.
"""

import datetime
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

LOT = "17_5_F8"
IDS = tuple("e.%d" % n for n in range(1, 13))
DIM = ((1366, 768), (603, 590))
CONT_PROBA = "dovada.71507@sesiuneab.test"
F1, F5 = "F1 Comert Stoc SRL", "F5 SRL Salariati SRL"
CUI_F1, CUI_F5 = "401002001", "40510009"
TOP = ".fereastra-overlay:not(.fundal) "
MINUS = "−"

# e.2 — cifrele snapshotului (specificatie_REAL_F8.md), articolul 1 «Marfa A» pe F1
ARTICOL = "Marfa A"
VALIDAT = (Decimal("122"), Decimal("6244.88"))
CU_CIORNE = (Decimal("145"), Decimal("7534.28"))
NOTA_IESIRE_23 = 160          # ieșirea 23, F1A nr. 12 din 20.10.2026, nota în ciornă pe snapshot
DOC_CIORNA_ANTERIOARE = ("NIR", "DNT-TEST-1019")   # NIR 3 și factura 58 (DNT-TEST-1019), din 19.10, în ciornă — refuzul le numește
STARI_RAND = ("validată", "ciornă", "fără notă")
STORNO = "F1A9"               # factura storno de pe snapshot (id 56, storno la 55)

SUS = "const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop();"
TXT = "const txt = e => (e ? e.textContent.replace(/\\s+/g, ' ').trim() : null);"
VIZ = ("const viz = e => !!e && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) && e.getClientRects().length > 0 "
       "&& (() => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight; })();")
STABIL = """() => new Promise((ok, rau) => { const t = setTimeout(() => rau(Error('pagina nedesenata')), 3000);
  requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); ok(true); })); })"""
JS_STIVA = "() => {" + TXT + """ const o = [...document.querySelectorAll('.fereastra-overlay:not(.fundal)')]; const t = o.length ? o[o.length - 1] : null;
  return {nivel: o.length, antet: t ? txt(t.querySelector('.fereastra-antet, header')) : null, titlu: t ? txt(t.querySelector('h1, h2.pf-titlu')) : null}; }"""
JS_ANTET = "() => {" + SUS + TXT + "return top ? txt(top.querySelector('.fereastra-antet, header')) : null; }"
JS_PRINCIPALE = "() => {" + SUS + VIZ + """ if (!top) return null;
  const bara = top.querySelector('.fereastra-jos');
  return [...top.querySelectorAll('button.buton-primar')].filter(viz).map(b => { const r = b.getBoundingClientRect(),
    h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return {text: b.textContent.trim(), in_bara: !!(bara && bara.contains(b)), sus: r.top, jos: r.bottom, atins: !!h && (h === b || b.contains(h))}; }); }"""
JS_ZONE = "() => {" + SUS + """ if (!top) return null; return [...top.querySelectorAll('*')].filter(e => { const s = getComputedStyle(e);
  return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 1; }).map(e => ({clasa: String(e.className).slice(0, 40), h: e.clientHeight, sh: e.scrollHeight})); }"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ───────────────────────── analizele (pure; le reia cititorul) ─────────────────────────
def _pereche(v):
    """{"cantitate", "valoare"} (contractul din comanda F8, pct. 2 e) → [Decimal, Decimal]; altceva → None."""
    try:
        return [Decimal(str(v["cantitate"])), Decimal(str(v["valoare"]))]
    except (TypeError, KeyError, ArithmeticError, ValueError):
        return None


def a_e1(m):
    r = []
    if F1 not in (m.get("antet") or ""):
        r.append("antetul nu poartă firma F1")
    if not re.search(r"\b%s\b" % CUI_F1, m.get("antet") or ""):
        r.append("antetul nu poartă CUI-ul F1")
    return r


def a_e2(m):
    r = []
    randuri = m.get("fisa") or []
    if not randuri:
        return ["fișa Marfa A nedesenată"]
    fara = [x for x in randuri if x.get("stare") not in STARI_RAND]
    if fara:
        r.append("%d rânduri fără stare vizibilă" % len(fara))
    tv = (_pereche(m.get("total_validat_fisa")), _pereche(m.get("total_validat_stocuri")))
    if tv[0] != tv[1] or tv[1] != list(VALIDAT):
        r.append("totalul validat al fișei %s ≠ Stocuri %s ≠ %s" % (tv[0], tv[1], [str(x) for x in VALIDAT]))
    v = m.get("validare_23") or {}
    if v.get("stare_http") in (200, 201) or not v.get("refuz"):
        r.append("validarea notei ieșirii 23 a trecut, deși intrările din 19.10 sunt în ciornă")
    elif not all(s in v["refuz"] for s in DOC_CIORNA_ANTERIOARE):
        r.append("refuzul nu numește documentele în ciornă: %s" % v["refuz"][:160])
    if m.get("validate_inainte") != m.get("validate_dupa"):
        r.append("numărul notelor validate s-a schimbat la refuz")
    return r


def a_e3(m):
    r = []
    if (m.get("dupa_resize") or {}).get("vizibila"):
        r.append("bara globală ridicată de avertismentul ResizeObserver")
    reala = m.get("dupa_eroare") or {}
    if not reala.get("vizibila"):
        r.append("eroarea reală nu ridică bara")
    if reala.get("text") and not re.search(r"Reîncarc", reala["text"]):
        r.append("textul barei fără diacritice / în alt registru: " + reala["text"][:80])
    if not m.get("principal_atins"):
        r.append("principalul ferestrei acoperit de bara globală")
    return r


def a_e4(m):
    r = []
    if m.get("luna_stat") != "2026-10":
        r.append("remediul deschide luna %s, nu 10/2026" % m.get("luna_stat"))
    if F5 not in (m.get("antet") or "") or not re.search(r"\b%s\b" % CUI_F5, m.get("antet") or ""):
        r.append("antetul nu poartă F5 și CUI-ul ei: %s" % m.get("antet"))
    return r


def a_e5(m):
    r = []
    campuri = set((m.get("refuz") or {}).get("campuri") or [])
    if m.get("stare_http") in (200, 201):
        r.append("emiterea a trecut fără CUI și fără adresă")
    brut = (m.get("refuz") or {}).get("brut") or ""
    numeste = lambda tipar: any(re.search(tipar, str(x), re.I) for x in campuri) or re.search(tipar, brut, re.I)  # noqa: E731 — câmp structurat sau numit în text
    if not (numeste(r"cui|cod(ul)? fiscal") and numeste(r"adres")):
        r.append("refuzul nu cuprinde ambele câmpuri: %s %s" % (sorted(str(x) for x in campuri if x), brut[:90]))
    if m.get("numar_inainte") != m.get("numar_dupa"):
        r.append("numerotarea s-a schimbat la refuz")
    return r


def a_e6(m):
    r = []
    if "eroare" in m:   # [17.5-F12, h.25] lipsa datelor sau a gestului nu e verde
        return ["NEEXECUTAT: %s" % m["eroare"]]
    p = m.get("principale") or []
    if len(p) != 1 or p[0]["text"] != "Salvează" or not p[0]["in_bara"] or not p[0]["atins"]:
        r.append("principalul cu formularul deschis: %s" % [(x["text"], x["in_bara"], x["atins"]) for x in p])
    if m.get("adauga_in_bara"):
        r.append("«+ Adaugă produs» rămâne în bară cât formularul e deschis")
    if not m.get("mesaj_vizibil"):
        r.append("mesajul formularului sub bara de jos")
    pr, rs = m.get("produs") or {}, m.get("raspuns") or {}
    d = rs.get("date") or {}
    if rs.get("metoda") != "POST" or rs.get("stare_http") not in (200, 201) or rs.get("cerere") != pr.get("denumire") or d.get("existent") is not True \
            or type(d.get("id")) is not int or d.get("id") != pr.get("id") or d.get("denumire") != pr.get("denumire"):
        r.append("duplicatul «%s» nu e corelat cu răspunsul «existent» al aceluiași produs: %s" % (pr.get("denumire"), rs))
    if "există deja" not in (m.get("mesaj") or ""):
        r.append("refuzul «există deja» nu e afișat: «%s»" % m.get("mesaj"))
    if m.get("produse_dupa") != m.get("produse_inainte") or m.get("randuri_dupa") != m.get("randuri_inainte"):
        r.append("produsele sau rândurile s-au schimbat după duplicat: %s → %s rânduri" % (m.get("randuri_inainte"), m.get("randuri_dupa")))
    return r


def a_e7(m):
    r = []
    if not m.get("anunt_ciorna") or not m.get("renunta"):
        r.append("ciorna de server redeschisă fără anunț sau fără «Renunță»")
    if m.get("ciorna_dupa_renunta") is not None:
        r.append("«Renunță» nu șterge ciorna de server")
    if (m.get("cnp_lungime_maxima") or 99) > 13:
        r.append("CNP-ul primește mai mult de 13 caractere")
    if not m.get("mesaj_lungime") or not m.get("mesaj_control"):
        r.append("refuzul CNP nemăsurat lângă câmp: %s / %s" % (m.get("mesaj_lungime"), m.get("mesaj_control")))
    elif m.get("mesaj_lungime") == m.get("mesaj_control"):
        r.append("același mesaj pentru lungime greșită și pentru cifra de control")
    return r


def a_e8(m):
    r = []
    if (m.get("refuz_aparitii") or 0) != 1:
        r.append("refuzul ieșirii apare de %s ori" % m.get("refuz_aparitii"))
    if not (m.get("intrare") or {}).get("vizibil_la_deschidere"):
        r.append("«Intrare» sub marginea ferestrei la deschidere (%s)" % m.get("intrare"))
    return r


def a_e9(m):
    r = []
    if m.get("z_inactiv_pe_gol") is not True or not re.search(r"Completează:\s*\S", m.get("z_motiv", "")):
        r.append("Raport Z: formularul gol cere un buton inactiv și motivul vizibil")
    if not isinstance(m.get("grila_dezaliniata"), list):
        r.append("Grila raportului Z nu a fost măsurată")
    if m.get("grila_dezaliniata"):
        r.append("Raport Z: câmpuri pe același rând la înălțimi diferite: %s" % m["grila_dezaliniata"])
    if not m.get("zebra_ok"):
        r.append("Bancă: rândurile vizibile nu alternează fundalul")
    if m.get("banca_primul_rand_vizibil") is False:
        r.append("Bancă după import: primul rând sub zona de derulare")
    if (m.get("nir_zone") or 0) > 1:
        r.append("detaliul NIR are %d zone de derulare" % m["nir_zone"])
    if m.get("serie_depaseste"):
        r.append("«Schimbă seria / numerotarea» depășește caseta")
    r += ["%s nemăsurat" % k for k in ("zebra_ok", "banca_primul_rand_vizibil", "nir_zone", "serie_depaseste") if m.get(k) is None]
    return r


def a_e10(m):
    r = []
    if m.get("conteaza_activ_fara_bifa") is not False:
        r.append("«Contează selectate» activ fără bifă")
    if m.get("bife_dupa_clic_rand") != 1:
        r.append("clicul pe rând dă %s bife" % m.get("bife_dupa_clic_rand"))
    t = m.get("tinta_caseta") or {}
    if (t.get("w") or 0) < 24 or (t.get("h") or 0) < 24 or not t.get("nume"):
        r.append("caseta: %s" % t)
    return r


def a_e11(m):
    r = [] if len(m.get("pasi") or []) == 4 else ["secvența incompletă: %d pași" % len(m.get("pasi") or [])]
    for pas in m.get("pasi") or []:
        if pas.get("principal") != "Trimite pe email":
            r.append("după «%s» principalul e %s" % (pas.get("pas"), pas.get("principal")))
    return r


def a_e12(m):
    r = []
    for loc, t in (m.get("sume_negative") or {}).items():
        if t and re.search(r"-\s?\d", re.sub(r"\d{4}-\d{2}-\d{2}", "", t)):
            r.append("%s: minus cu cratimă «%s»" % (loc, t[:60]))
    rc = m.get("refuz_cont") or ""
    if "Iar o nota" in rc or re.search(r"\b(nota|evidenta|rand|arata)\b", rc):
        r.append("refuzul contului inexistent păstrează fraza fără diacritice")
    if m.get("scadenta_azi") and "scade azi" not in m["scadenta_azi"]:
        r.append("scadența de azi nu spune «scade azi»: %s" % m["scadenta_azi"][:80])
    for q, rez in (m.get("cautare") or {}).items():
        if not rez or not any("SPV" in x for x in rez):
            r.append("Ctrl+K «%s» nu găsește conectarea SPV" % q)
    esc = m.get("esc_primii_pasi") or []
    if [e.get("titlu") for e in esc[:2]] != ["Prezentarea aplicației", None]:
        r.append("Esc pe «Primii pași»: %s" % [e.get("titlu") for e in esc])
    if (m.get("titluri_primii_pasi") or 0) > 1:
        r.append("titlul «Primii pași» de %d ori" % m["titluri_primii_pasi"])
    r += ["%s nemăsurat" % k for k in ("sume_negative", "scadenta_azi", "refuz_cont", "cautare") if not m.get(k)]
    return r


ANALIZE = dict(zip(IDS, (a_e1, a_e2, a_e3, a_e4, a_e5, a_e6, a_e7, a_e8, a_e9, a_e10, a_e11, a_e12)))


def _cu_eroare(fn):
    def f(m):
        return ["gestul n-a putut fi făcut: " + m["eroare"]] if m.get("eroare") else fn(m)
    return f


ANALIZE = {i: _cu_eroare(fn) for i, fn in ANALIZE.items()}


def analiza(masuri):
    """{id: {rezoluție: [motive]}}; o rezoluție lipsă = ValueError (NEEXECUTAT la cititor), nu roșu."""
    dims = {"%dx%d" % d for d in DIM}
    out = {}
    for i in IDS:
        if set(masuri.get(i) or {}) != dims:
            raise ValueError("Rezoluții incomplete pentru " + i)
        out[i] = {z: ANALIZE[i](masuri[i][z]) for z in sorted(dims)}
    return out


# ───────────────────────── măsurarea (pe 8019) ─────────────────────────
def test_fundatie_17_5_F8(browser, capsys):
    from conftest import BAZA, CAPTURI, sesiune, sql
    from core.ceas_proba import MOMENT_REF
    from e2e_ferestre_17_5_Q5 import acasa, firma, origine_proba

    origine_proba(BAZA)
    d = Path(CAPTURI) / LOT
    d.mkdir(parents=True, exist_ok=True)
    (id1, s1), = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F1,))
    (id5, s5), = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F5,))
    validate = lambda: sql('SELECT count(*) FROM "%s".inregistrari WHERE status = %%s' % s1, ("validata",))[0][0]  # noqa: E731
    capturi = {}

    def stabil(pg):
        pg.evaluate(STABIL)

    def poza(pg, nume, z):
        f = d / ("%s_%s.png" % (nume, z))
        if f.exists():
            raise ValueError("captură repetată: " + f.name)
        pg.screenshot(path=str(f))
        capturi[f.name] = {"rezolutie": z, "sha256": sha(f.read_bytes()), "stiva": pg.evaluate(JS_STIVA)}
        return f.name

    def api(pg, metoda, cale, corp=None):
        return pg.evaluate("""async ([m, cale, corp]) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(cale, {method: m, headers: {Authorization: 'Bearer ' + t, 'Content-Type': 'application/json'}, cache: 'no-store',
            body: corp === null ? undefined : JSON.stringify(corp)}); let dt = null; try { dt = await r.json(); } catch (e) {}
          return {status: r.status, date: dt}; }""", [metoda, cale, corp])

    validare_unica = {}   # validarea notei 160 se încearcă o singură dată pe copie (prima rezoluție); a doua rezoluție poartă aceeași măsură

    def e1_e2(pg, z):
        firma(pg, F1, "#fa-stocuri")
        stabil(pg)
        cap = poza(pg, "stocuri", z)
        m1 = {"antet": pg.evaluate(JS_ANTET), "captura": cap}
        art = api(pg, "GET", "/tenants/%d/stocuri/articole" % id1)
        lista = art["date"] if isinstance(art["date"], list) else (art["date"] or {}).get("articole", [])
        a = next((x for x in lista if x.get("denumire") == ARTICOL), {})
        fisa = api(pg, "GET", "/tenants/%d/stocuri/articole/%s/fisa" % (id1, a.get("id")))
        linii = (fisa["date"] or {}).get("linii") or []
        m2 = {"fisa": [{"data": x.get("data"), "document": x.get("document"), "stare": x.get("stare")} for x in linii],   # contractul F8 pct. 2 e
              "total_validat_fisa": (fisa["date"] or {}).get("total_validat"),
              "total_validat_stocuri": a.get("validat"),
              "captura": cap}
        if not validare_unica:
            validare_unica["validate_inainte"] = validate()
            v = api(pg, "POST", "/tenants/%d/jurnal/%d/valideaza" % (id1, NOTA_IESIRE_23), {})
            validare_unica["validare_23"] = {"stare_http": v["status"], "refuz": json.dumps(v["date"], ensure_ascii=False) if v["status"] >= 400 else None,
                                             "rezolutie": z}
            validare_unica["validate_dupa"] = validate()
        m2.update(validare_unica)
        return m1, m2

    def e5(pg, z):
        num = lambda: sql('SELECT count(*), max(creat_la) FROM "%s".facturi' % s1)[0]  # noqa: E731
        inainte = [str(x) for x in num()]
        corp = {"tip": "factura", "linii": [{"descriere": "proba F8", "cantitate": 1, "pret_unitar": 10, "cota_tva": 21}],
                "tert_nume": "Client proba F8", "cere_adresa_beneficiar": True}
        r = api(pg, "POST", "/tenants/%d/facturi/emite" % id1, corp)
        campuri = []

        def strange(x):   # orice «camp» din refuzul structurat, oricât de adânc
            if isinstance(x, dict):
                for k, v in x.items():
                    if k == "camp" and isinstance(v, str):
                        campuri.append(v)
                    else:
                        strange(v)
            elif isinstance(x, list):
                for v in x:
                    strange(v)
        strange(r["date"])
        return {"stare_http": r["status"], "refuz": {"campuri": campuri, "brut": json.dumps(r["date"], ensure_ascii=False)[:600]},
                "numar_inainte": inainte, "numar_dupa": [str(x) for x in num()], "captura": poza(pg, "emitere_refuz", z)}

    def text_top(pg):
        return pg.evaluate("() => {" + SUS + TXT + "return top ? txt(top) : null; }")

    def e3(pg, z):
        firma(pg, F1, "#fa-jurnal")
        pg.locator(TOP + "#j-nota-noua").wait_for(state="visible")
        stabil(pg)
        bara = "() => { const b = document.getElementById('eroare-globala'); " + VIZ + " return b ? {vizibila: viz(b), text: b.textContent.trim()} : {vizibila: false, text: null}; }"
        pg.evaluate("() => window.dispatchEvent(new ErrorEvent('error', {message: 'ResizeObserver loop completed with undelivered notifications.'}))")
        pg.wait_for_timeout(300)
        m = {"dupa_resize": pg.evaluate(bara)}
        pg.evaluate("() => { const b = document.getElementById('eroare-globala'); if (b) b.remove(); }")   # martorul următor pornește fără bară
        pg.evaluate("() => window.dispatchEvent(new ErrorEvent('error', {error: new Error('proba F8'), message: 'proba F8'}))")
        pg.wait_for_timeout(300)
        m["dupa_eroare"] = pg.evaluate(bara)
        p = pg.evaluate(JS_PRINCIPALE) or []
        nota = pg.evaluate("() => { const b = document.querySelector('" + TOP + "#j-nota-noua'); if (!b) return false; const r = b.getBoundingClientRect(), h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!h && (h === b || b.contains(h)); }")
        m["principal_atins"] = bool(nota) and all(x["atins"] for x in p)
        m["captura"] = poza(pg, "jurnal_bara", z)
        pg.evaluate("() => { const b = document.getElementById('eroare-globala'); if (b) b.remove(); }")
        return m

    texte = {}   # textele ecranelor în care e.12 caută minusul (AC221)

    def e4(pg, z):
        # Luna de lucru a ecranelor lunare e luna dinaintea zilei aplicației (static/js/luna_lucru.js). Pe 03.11 ar coincide cu 10/2026 și
        # proba n-ar deosebi «luna constatării» de «luna de lucru»; ceasul paginii trece pe 15.12.2026 numai pentru acest gest.
        pg.clock.set_fixed_time(datetime.datetime(2026, 12, 15, 10, 0, 0))
        try:
            firma(pg, F5, "#fa-control")
            pg.wait_for_selector(TOP + "#cf-luna-comparata", state="attached", timeout=60000)
            sel = pg.locator(TOP + "#cf-luna-comparata")
            val = pg.evaluate("() => { const s = document.querySelector('" + TOP + "#cf-luna-comparata'); const o = [...s.options].find(x => /^2026-0?10$/.test(x.value)); return o ? o.value : null; }")
            if val and sel.input_value() != val:
                sel.select_option(val)
                pg.wait_for_timeout(1500)
            stabil(pg)
            texte["control_fiscal"] = text_top(pg)
            b = pg.locator(TOP + "[data-ecran-destinatie]").filter(has_text="Contabilizează statul")
            if not b.count():
                return {"luna_stat": None, "antet": None, "lipsa_remediu": True, "captura": poza(pg, "control_f5", z)}
            b.first.click()
            pg.locator(TOP + "#sp-prev").wait_for(state="visible", timeout=30000)
            stabil(pg)
            t = pg.evaluate("() => { const e = document.querySelector('" + TOP + "#sp-prev'); const p = e && e.closest('.rezumat-fix, .card-rezumat, div'); return p ? p.textContent : ''; }") or ""
            mm = re.search(r"Luna (\d{1,2})/(\d{4})", t)
            luna = "%s-%02d" % (mm.group(2), int(mm.group(1))) if mm else None
            return {"luna_stat": luna, "antet": pg.evaluate(JS_ANTET), "captura": poza(pg, "remediu_stat", z)}
        finally:
            pg.clock.set_fixed_time(MOMENT_REF)

    def e6(pg, z):
        # [17.5-T] actualizat la 17.5-F12 pct. 11 d) (h.25): selectorul vechi al listei (tabel cu celule) nu există în ecranul Produse (static/js/ecrane/firme.js, rândurile
        # .pr-rand[data-id]); selecția e cea a probei g.8 din F11: un produs din API-ul nomenclatorului, rândul lui vizibil cu numele exact, duplicatul
        # trimis și corelat cu răspunsul (POST, ID, nume, existent = true) și cu refuzul afișat; aceleași produse și rânduri înainte și după
        def nomenclator():
            r = api(pg, "GET", "/tenants/%d/produse" % id1)
            if r["status"] != 200:
                raise RuntimeError("NEEXECUTAT: nomenclatorul firmei F1 nu răspunde (%s)" % r["status"])
            lista = r["date"] if isinstance(r["date"], list) else ((r["date"] or {}).get("produse") or [])
            return sorted([[p["id"], p.get("denumire")] for p in lista if p.get("id") and not p.get("din_stoc")])

        firma(pg, F1, "#fa-produse")
        pg.locator(TOP + "#pr-add").wait_for(state="visible")
        pg.wait_for_timeout(1000)
        inainte = nomenclator()
        ales = next(([i, n] for i, n in inainte if n and pg.locator(TOP + ".pr-rand[data-id='%s'] .pr-rand-nume" % i)
                     .filter(has_text=re.compile("^" + re.escape(n) + "$")).count() == 1), None)
        if not ales:
            raise RuntimeError("NEEXECUTAT: niciun produs din nomenclator cu rând .pr-rand[data-id] pe ecran")
        m = {"produs": {"id": ales[0], "denumire": ales[1]}, "produse_inainte": inainte, "randuri_inainte": pg.locator(TOP + ".pr-rand").count()}
        pg.locator(TOP + "#pr-add").click()
        pg.locator(TOP + "#pr-salveaza").wait_for(state="attached")
        stabil(pg)
        m["principale"] = pg.evaluate(JS_PRINCIPALE)
        m["adauga_in_bara"] = pg.evaluate("() => { const b = document.querySelector('" + TOP + "#pr-add'), j = document.querySelector('" + TOP + ".fereastra-jos'); " + VIZ + " return !!b && !!j && j.contains(b) && viz(b); }")
        pg.locator(TOP + "#pr-den").fill(ales[1])   # numele unui produs existent: răspunsul «existent» nu scrie nimic
        with pg.expect_response(lambda r: r.url.split("?")[0].endswith("/tenants/%d/produse" % id1) and r.request.method == "POST", timeout=20000) as rr:
            pg.locator(TOP + "#pr-salveaza").click()
        try:
            corp = rr.value.json()
        except Exception:   # noqa: BLE001
            corp = None
        m["raspuns"] = {"metoda": rr.value.request.method, "cerere": (rr.value.request.post_data_json or {}).get("denumire"), "stare_http": rr.value.status,
                        "date": corp if isinstance(corp, dict) else {"brut": str(corp)[:200]}}
        pg.wait_for_timeout(800)
        m["mesaj_vizibil"] = pg.evaluate("() => { const e = document.querySelector('" + TOP + "#pr-mesaj'); if (!e || !e.textContent.trim()) return false; const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.x + 5, r.y + Math.min(r.height - 2, 10)); return r.bottom <= innerHeight && !!h && (h === e || e.contains(h)); }")
        m["mesaj"] = pg.evaluate("() => { const e = document.querySelector('" + TOP + "#pr-mesaj'); return e ? e.textContent.trim() : null; }")
        m["captura"] = poza(pg, "produse_formular", z)
        firma(pg, F1, "#fa-produse")
        pg.locator(TOP + "#pr-add").wait_for(state="visible")
        pg.wait_for_timeout(1000)
        m["randuri_dupa"] = pg.locator(TOP + ".pr-rand").count()
        m["produse_dupa"] = nomenclator()
        return m

    def e7(pg, z):
        salvat = int(MOMENT_REF.timestamp() * 1000) - 3600 * 1000   # forma ciornei din static/js/ciorna_formular.js, proaspătă față de ceasul paginii
        put = api(pg, "PUT", "/tenants/%d/ciorne-formular/salariat_nou" % id5,
                  {"continut": {"v": 1, "salvat_la": salvat, "campuri": {"sn-nume": "Proba", "sn-prenume": "F8", "sn-cnp": "1234567890123123456789"}}})
        firma(pg, F5, "#fa-salariati")
        pg.locator(TOP + "#sp-salariat-nou").click()
        pg.locator(TOP + "#sn-cnp").wait_for(state="visible")
        pg.wait_for_timeout(1500)   # ciorna de pe server se reface după deschidere
        stabil(pg)
        ren = pg.locator(TOP + "button:visible").filter(has_text=re.compile(r"^\s*Renunță"))
        m = {"ciorna_pusa": put["status"], "renunta": ren.count() > 0,
             "anunt_ciorna": pg.evaluate("() => {" + SUS + VIZ + TXT + """ const b = [...top.querySelectorAll('button')].find(x => viz(x) && /^\\s*Renunță/.test(x.textContent));
                if (!b) return false; const c = b.closest('.card-rezumat, .rezumat, p, li, div'); const t = txt(c).replace(txt(b), '');
                return /(ciorn|început|păstrat|salvat)/i.test(t); }"""),
             "cnp_restaurat": pg.locator(TOP + "#sn-cnp").input_value()}
        m["captura"] = poza(pg, "salariat_nou", z)
        if m["renunta"]:
            ren.first.click()
            pg.wait_for_timeout(800)
            conf = pg.locator(TOP + "button:visible").filter(has_text=re.compile(r"^\s*(Da|Renunță|Șterge)"))
            if conf.count() and pg.evaluate(JS_STIVA)["nivel"] > 2:
                conf.first.click()
            pg.wait_for_timeout(2500)   # salvările în zbor se încheie
            g = api(pg, "GET", "/tenants/%d/ciorne-formular/salariat_nou" % id5)
            m["ciorna_dupa_renunta"] = None if g["status"] == 404 or not (g["date"] or {}).get("ciorna") else g["status"]
        cnp = pg.locator(TOP + "#sn-cnp")
        if cnp.count():
            cnp.fill("1" * 20)
            m["cnp_lungime_maxima"] = len(cnp.input_value())
            mesaje = []
            for val in ("123456789012", "1234567890123"):   # 12 cifre; 13 cifre cu cifra de control greșită
                cnp.fill(val)
                cnp.press("Tab")
                buton = pg.locator(TOP + "#sn-salveaza")
                assert not buton.is_enabled(), "AC322: CNP invalid, salvarea este activă"
                assert "Completează:" in pg.locator(TOP.rstrip()).inner_text()
                pg.wait_for_timeout(700)
                mesaje.append(pg.evaluate("() => { const e = document.querySelector('" + TOP + ".msg-eroare[data-camp=\"sn-cnp\"]'); return e ? e.textContent.trim() : null; }"))
            m["mesaj_lungime"], m["mesaj_control"] = mesaje
        return m

    def e8(pg, z):
        firma(pg, F1, "#fa-stocuri")
        pg.locator(TOP + "#cv-toggle").click()
        pg.locator(TOP + '[data-selectie="cv"]').click()
        pg.locator(TOP + "#cv-intrare").wait_for(state="attached")
        stabil(pg)
        m = {"intrare": pg.evaluate("() => { const b = document.querySelector('" + TOP + "#cv-intrare'); const r = b.getBoundingClientRect(), h = document.elementFromPoint(r.x + r.width / 2, Math.min(r.y + r.height / 2, innerHeight - 1)); return {sus: r.top, jos: r.bottom, vizibil_la_deschidere: r.bottom <= innerHeight && !!h && (h === b || b.contains(h))}; }")}
        pg.evaluate("(a) => { const s = document.querySelector('" + TOP + "#cv-art'); const o = [...s.options].find(x => x.textContent.trim().startsWith(a)); if (!o) throw Error('articolul lipsește: ' + a); s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); }", ARTICOL)   # #cv-art e sursa ascunsă a listei DS
        pg.locator(TOP + "#cv-cant").fill("100000")
        pg.locator(TOP + "#cv-iesire").click()
        pg.wait_for_timeout(1000)
        m["refuz_aparitii"] = pg.evaluate("() => {" + SUS + VIZ + " return [...top.querySelectorAll('#s-mesaj, .refuz-salvare')].filter(e => viz(e) && /peste stoc/i.test(e.textContent)).length; }")
        m["captura"] = poza(pg, "miscari_refuz", z)
        return m

    def e9(pg, z):
        m = {}
        firma(pg, F1, "#fa-raportz")
        pg.wait_for_timeout(800)
        b = pg.locator(TOP + "#z-salveaza")
        b.wait_for(state="visible")
        assert pg.locator(TOP + "#z-nr").input_value() == "", "Martorul Z are număr"
        m["z_inactiv_pe_gol"] = b.is_disabled()
        m["z_motiv"] = pg.locator(TOP.rstrip()).inner_text()
        m["grila_dezaliniata"] = pg.evaluate("() => {" + SUS + """ const out = []; for (const g of top.querySelectorAll('.grila-campuri')) {
            const rand = {}; for (const c of g.children) { const i = c.querySelector('input, select'); if (!i) continue; const k = Math.round(c.getBoundingClientRect().top);
              (rand[k] = rand[k] || []).push(Math.round(i.getBoundingClientRect().top)); }
            for (const [k, v] of Object.entries(rand)) if (new Set(v).size > 1) out.push([k, v]); } return out; }""")
        m["captura"] = poza(pg, "raportz_refuz", z)
        # Bancă: zebra pe rândurile vizibile, apoi după deschiderea și închiderea detaliului primului rând
        firma(pg, F1, "#fa-banca")
        pg.locator(TOP + "#bk-alege").wait_for(state="attached", timeout=30000)
        pg.wait_for_timeout(800)
        stabil(pg)
        zebra = "() => {" + SUS + """ const r = [...top.querySelectorAll('tr.tn-rand')].filter(x => x.getClientRects().length).slice(0, 8).map(x => getComputedStyle(x.querySelector('td') || x).backgroundColor);
            return r.length < 3 ? null : r.every((c, i) => i === 0 || c !== r[i - 1]); }"""
        z1 = pg.evaluate(zebra)
        det = pg.locator(TOP + "tr.tn-rand td:not(:last-child)").first
        z2 = None
        if det.count():
            det.click()
            pg.wait_for_timeout(400)
            det.click()
            pg.wait_for_timeout(400)
            z2 = pg.evaluate(zebra)
        m["zebra_ok"] = None if z1 is None or z2 is None else (z1 and z2)
        # Bancă după import (AC216): o linie nouă, fără CUI, în luna 10/2026 — rămâne «de contat» și servește și la e.10
        with pg.expect_response(lambda r: "/banca/reconciliere/import" in r.url and r.request.method == "POST", timeout=60000):
            pg.set_input_files(TOP + "#bk-fisier", {"name": "extras_F8_%s.csv" % z, "mimeType": "text/csv",
                                                    "buffer": ("Data;Detalii;Suma\n25.10.2026;Incasare proba F8 %s;50,00\n" % z).encode("utf-8")})
        pg.wait_for_timeout(2000)
        stabil(pg)
        m["banca_primul_rand_vizibil"] = pg.evaluate("() => {" + SUS + """ const r = top.querySelector('tr.tn-rand'); if (!r) return false;
            const b = r.getBoundingClientRect(), h = document.elementFromPoint(b.x + Math.min(b.width / 2, 60), b.y + b.height / 2);
            return b.top >= 0 && b.bottom <= innerHeight && !!h && r.contains(h); }""")
        m["captura_import"] = poza(pg, "banca_import", z)
        # detaliul NIR (AC234): o singură zonă de derulare în fereastră
        firma(pg, F1, "#fa-stocuri")
        pg.locator(TOP + "[data-card='nir']").click()
        pg.locator(TOP + ".nir-deschide").first.wait_for(state="visible", timeout=30000)
        pg.locator(TOP + ".nir-deschide").first.click()
        pg.wait_for_timeout(1200)
        stabil(pg)
        m["nir_zone"] = len(pg.evaluate(JS_ZONE) or [])
        m["captura_nir"] = poza(pg, "nir_detaliu", z)
        # Emite factură (AC219): textul «Schimbă seria / numerotarea» întreg în butonul lui
        firma(pg, F1, "#fa-facturi")
        pg.locator(TOP + "#fac-emite").click()
        pg.locator(TOP + "#em-schimba-serie").wait_for(state="attached", timeout=30000)
        stabil(pg)
        m["serie_depaseste"] = pg.evaluate("() => { const b = document.querySelector('" + TOP + "#em-schimba-serie'); const r = b.getBoundingClientRect();"
                                           " const g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect();"
                                           " return b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1 || t.right > r.right + 1 || t.bottom > r.bottom + 1 || t.left < r.left - 1; }")
        m["captura_serie"] = poza(pg, "emite_serie", z)
        return m

    def e10(pg, z):
        firma(pg, F1, "#fa-banca")
        pg.locator(TOP + "#bk-alege").wait_for(state="attached", timeout=30000)
        # Martor propriu fiecărei rulări și rezoluții, independent de reușita pasului e.9.
        from uuid import uuid4
        descriere = "Incasare F155 " + uuid4().hex[:12]
        with pg.expect_response(lambda r: "/banca/reconciliere/import" in r.url and r.request.method == "POST", timeout=60000) as imp:
            pg.set_input_files(TOP + "#bk-fisier", {
                "name": descriere.replace(" ", "_") + ".csv", "mimeType": "text/csv",
                "buffer": ("Data;Detalii;Suma\n25.10.2026;%s;50,00\n" % descriere).encode("utf-8")})
        assert imp.value.ok, imp.value.status
        b = pg.locator(TOP + "tr.tn-rand", has_text=descriere).locator("[data-alege]:not([aria-disabled='true']):not([disabled])")
        b.wait_for(state="visible", timeout=30000)
        b.click()
        pg.locator(TOP + "#bk-pk-ok").wait_for(state="attached", timeout=30000)
        stabil(pg)
        m = {"conteaza_activ_fara_bifa": pg.evaluate("() => { const b = document.querySelector('" + TOP + "#bk-pk-ok'); return !!b && !b.disabled && b.getAttribute('aria-disabled') !== 'true'; }")}
        rand = pg.locator(TOP + "#bk-pk-tabel tbody tr").first
        if rand.count():
            rand.locator("td").nth(1).click()
            pg.wait_for_timeout(300)
        m["bife_dupa_clic_rand"] = pg.evaluate("() => document.querySelectorAll('" + TOP + "#bk-pk-tabel input[type=checkbox]:checked').length")
        m["tinta_caseta"] = pg.evaluate("() => { const c = document.querySelector('" + TOP + "#bk-pk-tabel input[type=checkbox]'); if (!c) return null; const t = c.closest('label') || c; const r = t.getBoundingClientRect(); return {w: r.width, h: r.height, nume: c.getAttribute('aria-label') || (c.labels && c.labels[0] ? c.labels[0].textContent.trim() : '')}; }")
        m["captura"] = poza(pg, "alege_facturile", z)
        return m

    JS_PRINCIPAL_BARA = "() => {" + SUS + VIZ + """ if (!top) return null; const j = top.querySelector('.fereastra-jos');
        const b = j ? [...j.querySelectorAll('button.buton-primar')].filter(viz) : []; return b.length ? b[0].textContent.trim() : null; }"""

    def e11(pg, z):
        w, h = (int(x) for x in z.split("x"))
        alt = next(d for d in DIM if d != (w, h))
        m11 = {"pasi": []}

        def pas11(nume):
            stabil(pg)
            m11["pasi"].append({"pas": nume, "principal": pg.evaluate(JS_PRINCIPAL_BARA), "stiva": pg.evaluate(JS_STIVA)})

        # e.11 — fișa storno F1A9 → nota → cealaltă rezoluție → ← → rezoluția de start; martorul fără notă
        firma(pg, F1, "#fa-facturi")
        pg.locator(TOP + "#fac-istoric").click()
        fisa = pg.locator(TOP + ".fac-frand-btn[data-doc='%s']" % STORNO)
        for _ in range(6):   # luna 10/2026 și lista ei întreagă («Arată încă …»)
            pg.wait_for_timeout(1500)
            if fisa.count():
                break
            mai = pg.locator(TOP + "#fac-mai-multe")
            (mai if mai.count() else pg.locator(TOP + "#fac-prev")).click()
        fisa.first.click()
        pg.locator(TOP + "#fd-vezi-nota").wait_for(state="attached", timeout=30000)
        pas11("fișa la %s" % z)
        texte["fisa_storno"] = text_top(pg)
        pg.locator(TOP + "#fd-vezi-nota").click()
        pg.locator(TOP + "#fd-nota-linii").wait_for(state="visible", timeout=30000)
        stabil(pg)
        texte["nota"] = text_top(pg)
        pg.set_viewport_size({"width": alt[0], "height": alt[1]})
        pg.wait_for_timeout(500)
        pg.locator(TOP + ".nav-inapoi").first.click()
        pg.wait_for_timeout(800)
        pas11("← din notă la %dx%d" % alt)
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(500)
        pas11("înapoi la %s" % z)
        pg.set_viewport_size({"width": alt[0], "height": alt[1]})   # martorul: aceeași fișă, fără notă
        pg.wait_for_timeout(500)
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(500)
        pas11("martor fără notă la %s" % z)
        m11["captura"] = poza(pg, "fisa_storno", z)
        return m11

    def e12(pg, z):
        m12 = {}
        # e.12 — minusul (textele adunate la e.4 și e.11), refuzul contului, scadența azi, Ctrl+K, Primii pași
        m12["sume_negative"] = {k: texte.get(k) for k in ("fisa_storno", "nota", "control_fiscal")}
        r = api(pg, "POST", "/tenants/%d/jurnal" % id1, {"data": "2026-10-15", "linii": [{"debit": "9999", "credit": "5121", "suma": 1}], "descriere": "proba F8"})
        m12["refuz_cont"] = json.dumps(r["date"], ensure_ascii=False) if r["status"] >= 400 else ("ACCEPTAT %s" % r["status"])
        # «scade azi» (AC233): o factură din scadențar primește scadența = ziua serverului (core/scadentar.py folosește date.today())
        sc = api(pg, "GET", "/tenants/%d/scadentar" % id1)
        cand = [l for l in ((sc["date"] or {}).get("linii") or []) if l.get("stare") != "restanta" and l.get("id")] or \
               [l for l in ((sc["date"] or {}).get("linii") or []) if l.get("id")]
        if cand:
            fid = cand[0]["id"]
            sql('UPDATE "%s".facturi SET data_scadenta = current_date WHERE id = %%s' % s1, (fid,))
            firma(pg, F1, "#fa-facturi")
            pg.locator(TOP + "#fac-scadentar").click()
            rand = pg.locator(TOP + ".sc-fact-btn[data-id='%s']" % fid)
            rand.first.wait_for(state="attached", timeout=30000)
            m12["scadenta_azi"] = rand.first.text_content().strip()
            m12["scadenta_factura"] = fid
        acasa(pg)
        caut = {}
        for q in ("Conectare SPV", "SPV"):
            pg.keyboard.press("Control+k")
            pg.locator("#cautare-globala").fill(q)
            # C361 / R038: fiecare căutare desenează lista după răspuns și importul operațiunilor.
            pg.locator("#cautare-rez:visible").locator(".cautare-item, .cautare-mesaj").first.wait_for(
                state="visible", timeout=15000
            )
            caut[q] = pg.evaluate("() => [...document.querySelectorAll('#cautare-rez .cautare-item')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()).slice(0, 10)")
            pg.locator("#cautare-globala").fill("")
            pg.keyboard.press("Escape")
        m12["cautare"] = caut
        acasa(pg)
        pg.locator("#nav-ghid").click()
        pg.locator(TOP + "[data-card='ans-card-inceput']").wait_for(state="visible")
        pg.locator(TOP + "[data-card='ans-card-inceput']").click()
        pg.wait_for_timeout(1500)
        m12["titluri_primii_pasi"] = pg.evaluate("() => {" + SUS + VIZ + " return [...top.querySelectorAll('h1, h2, h3, .fereastra-titlu, .fereastra-antet *')].filter(e => viz(e) && !e.children.length && e.textContent.trim() === 'Primii pași').length; }")
        esc = []
        for _ in range(2):
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(500)
            s_ = pg.evaluate(JS_STIVA)
            esc.append({"nivel": s_["nivel"], "titlu": "Prezentarea aplicației" if "Prezentarea aplicației" in (s_.get("antet") or "") + (s_.get("titlu") or "") else (None if not s_["nivel"] else s_.get("titlu"))})
        m12["esc_primii_pasi"] = esc
        m12["captura"] = poza(pg, "primii_pasi_esc", z)
        return m12

    masuri = {i: {} for i in IDS}
    erori = []
    for w, h in DIM:
        z = "%dx%d" % (w, h)
        ctx = browser.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        try:
            ctx.clock.set_fixed_time(MOMENT_REF)
            ctx.add_init_script(sesiune(CONT_PROBA))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: erori.append(str(e)[:300]))
            pg.goto(BAZA + "/", wait_until="domcontentloaded")
            def pas(ids, fn):
                try:
                    r = fn(pg, z)
                    for i, v in zip(ids, r if len(ids) > 1 else (r,)):
                        masuri[i][z] = v
                except Exception as e:   # noqa: BLE001 — un gest care nu se poate face e o măsură (PICĂ cu motivul), nu o oprire a probei
                    for i in ids:
                        masuri[i][z] = {"eroare": "%s: %s" % (type(e).__name__, str(e)[:300])}
                    try:
                        acasa(pg)
                    except Exception:   # noqa: BLE001
                        pg.goto(BAZA + "/", wait_until="domcontentloaded")
            pas(("e.1", "e.2"), e1_e2)
            pas(("e.5",), e5)
            for i, fn in (("e.3", e3), ("e.4", e4), ("e.6", e6), ("e.7", e7), ("e.8", e8), ("e.9", e9), ("e.10", e10)):
                pas((i,), fn)
            pas(("e.11",), e11)
            pas(("e.12",), e12)
        finally:
            ctx.close()
    (d / "masuri.json").write_text(json.dumps(masuri, ensure_ascii=False, default=str), encoding="utf-8")
    (d / "capturi.json").write_text(json.dumps(capturi, ensure_ascii=False), encoding="utf-8")
    (d / "erori_pagina.json").write_text(json.dumps(erori, ensure_ascii=False), encoding="utf-8")
    rez = analiza(json.loads((d / "masuri.json").read_text(encoding="utf-8")))
    with capsys.disabled():
        for i in IDS:
            print("VERDICT", i, "trece" if all(not x for x in rez[i].values()) else "pica", flush=True)
            print("MOTIVE", i, json.dumps(rez[i], ensure_ascii=False)[:700], flush=True)
    assert all(not x for i in IDS for x in rez[i].values()), "F8_FUNDATIE"
