# -*- coding: utf-8 -*-
"""USE_CASE — rutele `/declaratii`.

[P7 · valul use-case, 13.09.2026] Corpurile astea stateau in `main.py`, adica in stratul HTTP, si
isi deschideau singure tranzactia. Textul canonic (`PLAN_HARDENING.md:840`) spune ca use-case-ul e
cel care **detine tranzactia si orchestreaza**; aici e mutarea, nu o rescriere.

CE S-A PASTRAT, literă cu literă: corpul, cu tot cu blocurile `with db.get_conn()`, in aceeasi
ordine, cu aceleasi efecte. CE S-A TRADUS: `HTTPException(cod, mesaj)` a devenit
`_erori.<Clasa>(mesaj)` — acelasi mesaj, iar codul se pune la loc in stratul HTTP, dintr-o singura
harta. Se poate face fiindca `HTTPException` **nu e prinsa nicaieri** in aplicatie.

CE A RAMAS IN `main.py`: semnatura rutei (FastAPI valideaza pe ea), docstringul ei, si o linie care
cheama functia de aici prin adaptorul `_http`.
"""

from core import db, auth_api, declaratii_api, control_fiscal_api, declaratii_componente, repo_declaratii, d207
from core import repo_firma_profil
from core import declaratii_speciale
from core.common import azi_ro
from core.mesaje import FARA_ACCES_TENANT
from core import erori as _erori
from core import uc_comun as _uc_comun


def declaratii_tipuri(tenant_id, ctx, *, doar_disponibilitate=False):
    """[P7 · use-case] Corpul rutei `/declaratii/tipuri`; docstringul ei a ramas in stratul HTTP."""
    if tenant_id is None:
        raise _erori.CerereGresita("Alege firma întâi.")
    schema = _uc_comun._schema_sau_404(ctx, tenant_id)
    with db.get_conn(schema) as conn:
        with conn.cursor() as cur:
            row = repo_firma_profil.profil_fiscal(cur)
            antet = repo_declaratii.antet_firma(cur)   # [lotul 13, 636 / 594] precompletarea formularelor manuale din Date firmă
            monede = None if doar_disponibilitate else repo_declaratii.monede_bnr(cur)   # [lotul 13, 636] moneda D318 din lista BNR
            oss = repo_declaratii.inregistrat_oss(cur)   # [595.1, 14.2] „Înregistrată în regimul special OSS” din Date firmă
            from core import vector_fiscal_perioade as _vfp
            tva_incheiata = _vfp.tva_incheiata_la(cur, schema)   # [17.5-K59, AC444] D311: data anulării cunoscută din vector
        _vec = ({"tip_firma": row[0], "tip_decont": row[1], "platitor_tva": row[2],
                 "operatiuni_ic": row[3], "regim_fiscal": row[4],   # [R94] regimul intra in vector
                 "inreg_art317": antet["inreg_art317"],            # [lotul 13, 595] D398 cere codul art.316 / art.317
                 "inregistrat_oss": oss}                           # [595.1] ... și înregistrarea în regimul special
                if row else {})
        # [21.08.2026] FAPTUL BATE VECTORUL: selectorul nu mai blocheaza D390/D301 pe bifa cand exista
        # operatiuni IC reale (sau cand evidenta e incompleta). Tiparul tenant_006. Sonda se cheama
        # INAINTE de inchiderea conexiunii - inainte era calculata dupa `with`, ceea ce n-ar fi mers.
        _neap = control_fiscal_api.neaplicabile_selector(
            _vec, ic_fapt=(lambda: control_fiscal_api.ic_fapt_din_db(conn, schema, azi_ro().year)))
        # [lotul 13, 650 / 595 / 635] regimul de TVA: D311 (plătitor), D398 (fără cod 316 / 317), D318 (neînregistrat) — aceeași poartă ca la
        # generare (`declaratii_api.genereaza`)
        _neap = {**declaratii_api.neaplicabile_regim(_vec), **_neap}
    # [deficiența 301] declarațiile pe care forma firmei nu le poate datora nici nu apar (persoanele fizice, la o persoană juridică)
    _forma = control_fiscal_api.neaplicabile_forma(row[0] if row else None)
    _tipuri = [t for t in declaratii_api.tipuri() if t not in control_fiscal_api._NEAP_PERSOANA_JURIDICA or t not in _forma]
    # [D2, comanda 14.3] răspunsul OSS: „Nu” -> D398 dispare din selector; nedeclarat -> rămâne, marcat „de lămurit” (nu gri, nu tăcut)
    _oss = declaratii_api.starea_oss(_vec)
    _de_lamurit = {}
    if _oss == "ascunsa":
        _tipuri = [t for t in _tipuri if t != "d398"]
    elif _oss == "de_lamurit" and "d398" in _tipuri and "d398" not in _neap:
        _de_lamurit["d398"] = declaratii_api.DE_LAMURIT_OSS
    # [17.5-K59, AC446] profilul fiscal neclar nu oferă deodată declarații care se exclud: regimul de impunere necompletat face D100 / D101 / D177
    # «de lămurit», plătitorul de TVA nedeclarat face D300 / D301 / D311 / D394 / D318 «de lămurit», fiecare cu pasul din Date firmă; o firmă pe
    # profit care datorează D100 trimestrial și D101 anual nu e atinsă (regimul ei e completat)
    if row and str(row[0] or "").lower() != "pfa":
        if not str(_vec.get("regim_fiscal") or "").strip():
            for _t in ("d100", "d101", "d177"):
                if _t in _tipuri and _t not in _neap:
                    _de_lamurit[_t] = "de lămurit — alege în Date firmă regimul de impunere (microîntreprindere sau impozit pe profit)"
        if _vec.get("platitor_tva") is None:
            for _t in ("d300", "d301", "d311", "d394", "d318"):
                if _t in _tipuri and _t not in _neap:
                    _de_lamurit[_t] = "de lămurit — răspunde în Date firmă la „Plătitoare de TVA” (înregistrarea în scopuri de TVA)"
    # [17.5-K59, AC446] D710 corectează D100: unde D100 nu se datorează, nici D710 (motivul D100, spus)
    if "d100" in _neap and "d710" in _tipuri:
        _neap["d710"] = "D710 nu se datorează — corectează D100, pe care firma nu o depune: " + _neap["d100"]
    if doar_disponibilitate:
        return {"tipuri": _tipuri, "neaplicabile": _neap}
    return {"tipuri": _tipuri,
            "periodicitate": {t: declaratii_api.periodicitate_firma(t, _vec if row else None) for t in _tipuri},
            "periodicitate_eticheta": {t: e for t, e in declaratii_api.ETICHETA_PERIODICITATE.items() if t in _tipuri},
            "neaplicabile": _neap,
            "de_lamurit": _de_lamurit,
            # [17.5-K60, AC866] plătitorul fără dată de început TVA: ipoteza (luna preluării) sau lipsa ei, spusă lângă listă
            **dict(zip(("datorate", "avertisment_tva"), _datorate_firmei(tenant_id, ctx, cu_mesaj=True))),
            # [comanda Costin 9.1, A.3] obligațiile pe care le corectează formularul D710, cu denumirea oficială din nomenclator
            "obligatii_d710": _obligatii_d710(),
            "obligatii_d110": _obligatii_d110(),   # [17.5-Q, AC133] codurile D110 cu denumirea din documentul ANAF D110
            # [lotul 13, 636 / 594] Date firmă pentru formularele manuale (D318, D398 …): ecranul le pune în câmpuri, vizibile și modificabile
            "firma": {**{k: v for k, v in antet.items() if k not in ("platitor_tva", "inreg_art317")}, "cod_tva": _cod_tva_firma(antet),
                      "tva_incheiata_la": tva_incheiata,
                      "titular_cnp": _titular_cnp(tenant_id, ctx, _vec.get("tip_firma")),   # [17.5-Z4, AC876] D212: CNP-ul titularului PFA
                      "d216_cladiri": declaratii_api.d216.permite_cladiri(_vec.get("tip_firma")),
                      "d216_plafoane": declaratii_api.d216.PLAFOANE},
            # [17.5-K5, AC436] grupul «Declarații speciale»: fișele cu întrebarea, motivul «Nu», câmpurile și valorile din Date firmă ale firmei alese
            "speciale": declaratii_speciale.pentru_ecran(row[0] if row else None, antet),
            # [lotul 13, 653] statele de rezidență acceptate de validatorul D207 (lista cu căutare a formularului)
            "nomenclatoare": {"d207_stat_r": sorted(d207.STAT_R), "monede_bnr": ["RON"] + [m for m in monede if m != "RON"],
                              "d603_categorii": {str(k): v for k, v in declaratii_api.d603.CATEGORII.items()}}}


def _cod_tva_firma(antet):
    """[595.1, 14.2] Codul de TVA al firmei pentru formularele manuale: „RO” + CUI numai la firma care are cod de TVA românesc (plătitoare,
    sau înregistrată conform art.317); altfel None — formularul nu pune din oficiu un cod pe care firma nu-l are (504)."""
    cui = "".join(ch for ch in str(antet.get("cui") or "") if ch.isdigit())
    return "RO" + cui if cui and (antet.get("platitor_tva") is True or antet.get("inreg_art317")) else None


def aduce_localitati_parteneri(schema, tip):
    """[lotul 10, deficiența C69, decizia Costin 20.10.2026 „Completez din ANAF”, verbatim în DECIZII] „pentru partenerii cu CUI
    românesc, localitatea se aduce automat din ANAF la generare; se blochează numai ce rămâne necompletat.” Înaintea tranzacției de
    generare (ca `uc_reevaluare._aduce_cursurile`): o citire scurtă a partenerilor fără localitate scrisă (`d406.cuiuri_de_cerut_anaf`),
    apoi ANAF cu pool-ul liber (`anaf_api.aduce_localitati`, cache în proces). D406 (localitatea, S.AD.5 City) și D394 (județul
    partenerului neînregistrat, judP) citesc apoi numai cache-ul. ANAF jos nu oprește aici: generatorul numește partenerii rămași."""
    if tip not in ("d406", "d394"):
        return
    import psycopg2.extras as _E
    from core import anaf_api as _anaf, d406 as _d406, repo_d406 as _repo_d406
    with db.get_conn(schema) as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cuiuri = _d406.cuiuri_de_cerut_anaf(_repo_d406.parteneri_si_localitati(cur))
    try:
        _anaf.aduce_localitati(cuiuri)
    except Exception as e:   # noqa: BLE001 — ANAF indisponibil: refuzul generatorului numește partenerii fără localitate
        from core import observare as _obs
        _obs.esec_secundar("localitatea partenerilor din ANAF (%s)" % tip, e)


def _obligatii_d710():
    """[{cod, denumire}] — codurile pe care D710 le acceptă (`d710` le ia din `d100.COD_BUGETAR`), cu denumirea din
    `core.nomenclator_obligatii` (OPANAF 587/2016, anexa nr. 3). Ecranul nu mai ține o listă scrisă de mână."""
    from core import d100 as _d100, nomenclator_obligatii as _nom
    return [{"cod": c, "denumire": _nom.denumire("d710", c)} for c in sorted(_d100.COD_BUGETAR, key=int)]


def _obligatii_d110():
    """[17.5-Q, AC133] [{cod, denumire}] — codurile pe care D110 le acceptă (`d110._COD_OBLIG_VALIDE`), în ordinea numerică a listei din ecran,
    cu denumirea din documentul ANAF D110 (`d110.COD_OBLIG_DENUMIRI`). Ecranul arată «<cod> — <denumire>»; valoarea trimisă rămâne codul."""
    from core import d110 as _d110
    return [{"cod": c, "denumire": _d110.COD_OBLIG_DENUMIRI[c]} for c in sorted(_d110._COD_OBLIG_VALIDE, key=int)]


def _titular_cnp(tenant_id, ctx, tip_firma):
    """[17.5-Z4, AC876] CNP-ul titularului PFA al firmei autorizate (Date firmă), pentru D212; "" fără titular salvat ori la altă formă."""
    if tip_firma != "pfa":
        return ""
    from core import firma_profil_api as _fp
    schema = _uc_comun._schema_sau_404(ctx, tenant_id)
    with db.get_conn(schema) as conn:
        return _fp.titular_pfa(conn, tenant_id) or ""


def _datorate_firmei(tenant_id, ctx, cu_mesaj=False):
    """[deficiența 283] Ce datorează firma, din vectorul fiscal, cu termenul — din MOTORUL UNIC al termenelor (același calcul ca ecranul
    „Termene” și semaforul: `firma_rezumat._termene_una_firma` -> `termene_api.termene_firma` -> `control_fiscal_api.obligatii_datorate`;
    nedepusele cu termenul în următoarele 60 de zile). Firma neevaluabilă (vector necompletat) -> listă goală; ecranul arată toate
    declarațiile, ca înainte. [{tip, an, luna, perioada, termen}]."""
    from core import firma_rezumat as _fr
    try:
        ev, _ne = _fr._termene_una_firma({"id": tenant_id}, ctx, azi_ro())
    except Exception as _e:  # noqa: BLE001 — lista ajutătoare nu oprește selectorul; nu e tăcut
        from core import observare as _obs
        _obs.esec_secundar("datoratele firmei in selectorul de declaratii", _e)
        return ([], None) if cu_mesaj else []
    out = [_marcheaza_neincheiata(d, azi_ro()) for d in sorted((ev or {}).get("termene") or [], key=lambda d: (d["termen"], d["tip"]))]
    return (out, (ev or {}).get("tva_inceput_mesaj")) if cu_mesaj else out


def _marcheaza_neincheiata(d, azi):
    """[17.5-K59, AC443] Perioada care nu s-a încheiat încă (ultima ei zi e azi sau mai târziu) nu se poate genera: rândul o spune
    (`neincheiata`, cu data de la care se poate genera), ca lista și generatorul să arate aceeași stare. Restul rândului rămâne neschimbat."""
    import calendar as _cal
    from datetime import date as _date, timedelta as _td
    try:
        sfarsit = _date(int(d["an"]), int(d["luna"]), _cal.monthrange(int(d["an"]), int(d["luna"]))[1])
    except (KeyError, TypeError, ValueError):
        return d
    if sfarsit < azi:
        return d
    return dict(d, neincheiata=True, restanta=False, se_genereaza_din=(sfarsit + _td(days=1)).isoformat())


#: [17.5-K59, AC446 / AC451] declarațiile care se depun numai într-o calitate pe care profilul firmei nu o dovedește: calitatea se confirmă
#: la pasul 1 («Da» pe ciorna declarației) și ajunge în cerere (`date_extra.calitate_confirmata`); fără ea, nicio declarație nu iese
CALITATE_CERUTA = {
    "d104": ("D104 nu se generează: o depune numai asociatul desemnat al unei asocieri fără personalitate juridică, în numele asocierii "
             "(OPANAF 1950/2012). Confirmă la pasul 1 că firma este asociatul desemnat; dacă nu este, firma nu depune D104."),
    "d208": ("D208 nu se generează: o depun numai notarii publici, lunar, până la 25 a lunii următoare autentificării transferurilor de "
             "proprietăți imobiliare (CF art. 113). Confirmă la pasul 1 că firma este birou notarial; completarea unei tranzacții nu "
             "dovedește calitatea de notar."),
}


def alegeri_d112(schema, tenant_id, tip, body, ctx):
    """[17.5-K61, AC856] Alegerea contabilului pentru CIM-ul fără zile lucrătoare rămase (`manual.alegeri_cim_fara_zile`, pe rutele existente
    ale D112): se consemnează în jurnalul firmei înaintea generării, într-o tranzacție proprie (efectul cererii e alegerea; generarea e o citire), ca
    generarea și validatorul să citească aceeași alegere (`d112.confirma_alegeri`). Alegerile date rămân consemnate și când generarea se
    refuză în continuare pentru o altă persoană fără alegere. Celelalte declarații și cererile fără alegere: nimic."""
    alegeri = (body.get("manual") or {}).get("alegeri_cim_fara_zile") if tip == "d112" and isinstance(body.get("manual"), dict) else None
    if alegeri is None:
        return
    from core import d112 as _d112
    try:
        with db.get_conn(schema) as conn:
            _d112.confirma_alegeri(conn, schema, tenant_id, body.get("an"), body.get("luna"), alegeri, ctx)
    except ValueError as e:   # pull-ul lunii refuzat (perioadă neconfirmată, date lipsă): același drum ca refuzul generării
        raise _erori.DateInvalide(str(e))


def poarta_cererii(conn, schema, tip, body, xml, res):
    """Porțile care țin de CERERE, nu de calcul, chemate după dispecer (`declaratii_api.genereaza`) pe fiecare drum al generării cerute de om:
    pasul 2 al Declarațiilor (`declaratie_valideaza`), generarea (`declaratie_genereaza`) și intrarea în coadă (`uc_coada.coada_adauga`, care
    servește și „Generează din nou” și reluarea declarației care aștepta validarea notelor). Scripturile de citire (cifrele de referință,
    amprentele) cheamă dispecerul fără ea: nu produc ceva de depus.
    [lotul 12, C19, comanda Costin 12.3 pct.6, verbatim în DECIZII] „rectificativa D394 pentru o perioadă deja depusă se generează doar la
    cererea contabilului, cu diferențele față de cea depusă arătate înainte; niciodată automat.” [lotul 13, C19: și D112] ->
    `rectificativa.poarta_diferente` (declarațiile din `rectificativa.CU_DIFERENTE`): peste o
    depunere, declarația iese numai cu confirmarea contabilului pentru exact conținutul văzut ca diferențe; fără diferențe, nu iese deloc.
    Garda: `core/test_lot12_decl3_c19.py` (orice funcție a use-case-urilor care cheamă dispecerul cheamă și poarta)."""
    # [lotul 13, 656 + comanda 13.1 pct.5] verificarea proprie a cifrelor (impozit ≤ bază, cota legii), înaintea validatorului ANAF
    from core import verificare_bun_simt as _vbs
    _vbs.poarta(tip, body, res, conn)
    if tip == "d112":   # [17.5-K61, AC856] fără alegerea confirmată pentru un CIM fără zile lucrătoare: nici XML, nici validare, nici «De depus»
        from core import d112 as _d112
        _refuz = _d112.refuz_alegere_lipsa(res)
        if _refuz is not None:
            raise _refuz
    if tip in CALITATE_CERUTA and (body.get("date_extra") or {}).get("calitate_confirmata") != "da":   # [17.5-K59, AC446 / AC451]
        raise ValueError(CALITATE_CERUTA[tip])
    if tip == "d710":   # [17.5-K59, AC447] D710 numai peste D100 depusă, pe codurile și cu sumele ei inițiale
        from core import d710 as _d710
        from core.common import Perioada as _Per
        _d710.poarta_initiala(conn, schema, _Per(int(body["an"]), trim=body.get("trim")), {"obligatii": body.get("obligatii")})
    from core import rectificativa as _rect
    if tip in _rect.CU_DIFERENTE:   # [lotul 12 / 13, C19] D394, D112: rectificativa numai la cerere, după diferențe
        _rect.poarta_diferente(conn, schema, tip, body, xml, res)


def previzualizare_d216(date, ctx):
    """O previzualizare nu salvează formularul și nu lansează validatorul."""
    _uc_comun._schema_sau_404(ctx, date.tenant_id)
    manual = date.manual or {}
    for cheie in ("imobile", "mobile"):
        bunuri = manual.get(cheie, [])
        if not isinstance(bunuri, list) or not all(isinstance(b, dict) for b in bunuri):
            raise _erori.CerereGresita("Lista bunurilor D216 este incorectă.")
    try:
        return declaratii_api.d216.previzualizare(manual, date.an)
    except ValueError as exc:
        raise _erori.CerereGresita(str(exc)) from exc
    except (ArithmeticError, KeyError) as exc:
        raise _erori.CerereGresita("Verifică anul fiscal și valorile bunurilor D216.") from exc


def declaratie_valideaza(tip, date, ctx):
    """[P7 · use-case] Corpul rutei `/declaratii/{tip}/valideaza`; docstringul ei a ramas in stratul HTTP."""
    import base64 as _b64
    from core import duk as _duk
    body = date.model_dump(exclude_none=True)
    tenant_id = body.pop("tenant_id")
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent(FARA_ACCES_TENANT)
    aduce_localitati_parteneri(schema, tip)   # [lotul 10, C69] ANAF înaintea tranzacției de generare
    import time as _time
    _t0 = _time.monotonic()   # [17.5-K5, AC448] generarea și validarea DUK măsurate separat
    alegeri_d112(schema, tenant_id, tip, body, ctx)   # [17.5-K61, AC856] alegerea confirmată, înaintea generării
    try:
        with db.get_conn(schema) as conn:
            xml, res = declaratii_api.genereaza(conn, schema, tip, body)
            poarta_cererii(conn, schema, tip, body, xml, res)   # [lotul 12, C19] rectificativa D394 numai confirmată
            blocaj = blocaj_depunere(conn, schema, tip, body, res)
            fata = fata_de_balanta(conn, schema, tip, res)   # [17.5-Q12, F031] la același moment, în aceeași tranzacție
    except ValueError as e:   # [lotul 10, 431] refuzul cu trimitere (`RefuzGenerare`) ajunge la ecran ca obiect, celelalte ca text
        raise _erori.DateInvalide(e.detaliu() if isinstance(e, _erori.RefuzGenerare) else str(e))
    # an/luna OBLIGATORII pentru D406 (27.07.2026): SAF-T se valideaza cu
    # DUKIntegrator_AnLunaUI.jar, care le primeste ca parametri; fara ele
    # _valideaza_saft intoarce GRI intotdeauna - deci validarea D406 din aplicatie
    # nu s-a facut NICIODATA, desi calea merge (dovedit manual pe tenant_002/iunie
    # 2026: "Validare fara erori"). Celelalte declaratii le ignora (optionale).
    #
    # [R166, 05.09.2026] ...si tot nu se facea: perioada se citea din CORPUL cererii, dar
    # D406 se cere pe `trim` (cu `luna` generatorul da 422), iar conversia trim->luna-ancora
    # se petrece INAUNTRUL lui `declaratii_api` si nu ajunge inapoi in `body`. Rezultat: nu
    # exista niciun corp care sa treaca amandoua portile - forma care genereaza nu valideaza,
    # forma care ar valida nu genereaza. Se ia perioada de pe REZULTATUL generatorului, adica
    # cea folosita efectiv, cu corpul ca rezerva; o a doua conversie trim->luna aici ar fi
    # inceputul aceleiasi divergente tacute pe care a reparat-o R165.
    _an = getattr(res, "an", None) or body.get("an")
    _luna = getattr(res, "luna", None) or body.get("luna")
    _t1 = _time.monotonic()
    rez = _duk.valideaza(xml, tip, an=_an, luna=_luna)  # java blocant
    _t2 = _time.monotonic()
    from core import coada_api as _coada
    campuri = campuri_rezultat(tip, res)
    sinteza_speciala = _sinteza_speciala(tip, body)
    if sinteza_speciala:
        campuri["sinteza"] = sinteza_speciala + list(campuri.get("sinteza") or [])
    return {"tip": tip, "stare": rez["stare"], "erori": rez["erori"],
            "severitate": rez.get("severitate"),  # [A2] E:(eroare) vs A:(atentionare) - frontendul il citeste
            "temei": rez["temei"], "limita": rez["limita"],
            **campuri, "blocaj_depunere": blocaj, "fata_de_balanta": fata,
            # [17.5-K5, AC438] amprenta XML-ului validat: „Pune în De depus” o trimite înapoi, iar coada refuză un XML schimbat după validare
            "amprenta_xml": _coada.amprenta_xml(xml),
            "durate_ms": {"generare": int((_t1 - _t0) * 1000), "validare": int((_t2 - _t1) * 1000)},
            "xml_b64": _b64.b64encode(xml.encode()).decode()}


def _sinteza_speciala(tip, body):
    """[17.5-K5, AC436 pasul 2] Declarațiile speciale: pentru cine este, calculul aplicației cu proveniența lui și termenul legal (separat de
    valorile tehnice din XML). Celelalte declarații: []."""
    from core import declaratii_speciale as _sp
    if tip in ("d301", "d390") and body.get("luna"):
        # [17.5-K5, AC418] termenul legal, natura lui și scadența tehnică din XML, fiecare cu sensul ei: D301 e declarație cu plată (creanță) —
        # scadența de 25 decembrie se mută pe 21 decembrie (CPF art. 155 alin. (2)); D390 e informativă — 25 decembrie nelucrător se mută pe
        # prima zi lucrătoare; nr_evid din XML-ul D301 poartă scadența nominală (structura ANAF D301, poz. 12–17), verificată de DUK
        from core import scadente as _sc
        from core.pdf_util import data_ro as _data_ro
        an, luna = int(body["an"]), int(body["luna"])
        nom = _sc._data_nominala(tip, an, luna=luna)
        leg = _sc.scadenta_data(tip, an, luna=luna)
        natura = ("declarație cu plată (creanță fiscală)" if _sc.declara_creanta(tip) else "declarație informativă")
        out = ["Termenul legal de depunere: %s — %s; %s." % (_data_ro(leg), natura, _sc.TEMEI_TERMEN[tip][0])]
        if leg != nom:
            out.append("Termenul nominal e %s; %s." % (_data_ro(nom), "scadența de 25 decembrie a creanțelor fiscale se mută pe 21 decembrie "
                       "(Codul de procedură fiscală, art. 155 alin. (2))" if _sc.declara_creanta(tip) and (nom.month, nom.day) == (12, 25)
                       else "termenul care cade într-o zi nelucrătoare se mută pe prima zi lucrătoare"))
        if tip == "d301":
            out.append("În XML, numărul de evidență a plății poartă scadența nominală %s (structura ANAF D301, poziția 12–17)." % _data_ro(nom))
        return out
    if tip == "d603":   # [17.5-K5, AC451 b)] la «Verifică», denumirea categoriei alese, nu numai codul din XML
        c = str((body.get("manual") or {}).get("exceptare") or "")
        den = declaratii_api.d603.CATEGORII.get(int(c)) if c.isdigit() else None
        return ["Categoria de exceptare %s: %s." % (c, den)] if den else []
    if tip not in _sp.SPECIALE:
        return []
    f = _sp.SPECIALE[tip]
    luna = body.get("luna") or (int(body["trim"]) * 3 if body.get("trim") else None)
    out = ["Pentru cine este: " + f["pentru_cine"], "Temei: " + f["temei"] + "."]
    out += _sp.pregateste_manual(tip, body.get("manual"), body.get("an"), luna)[1]
    t = _sp.termen(tip, body.get("an"), luna, body.get("manual"))
    if t:
        out.append("Termenul legal: " + t[1] + ".")
    return out


def fata_de_balanta(conn, schema, tip, res):
    """[17.5-Q12, F031] D300: cifrele decontului de pe pasul 2 față de notele validate ale aceleiași perioade, citite la același moment, cu
    notele în ciornă care explică fiecare diferență (`control_incrucisat.fata_de_balanta`). Celelalte declarații: None. O eroare a comparației
    nu oprește pasul 2 (comparația e o explicație, nu o condiție a generării): None."""
    if tip == "d101":
        return _fata_de_balanta_d101(conn, schema, res)
    if tip != "d300":
        return None
    from core import control_incrucisat as _ci
    try:
        return _ci.fata_de_balanta(conn, schema, res)
    except Exception:
        return None


def _fata_de_balanta_d101(conn, schema, res):
    """[17.5-K59, AC439] D101 față de contabilitate, aceeași formă ca la D300 ({perioada, constatari: [{cont, stare, mesaj}]}): veniturile și
    cheltuielile declarate (rd.1, rd.2, rd.4, rd.5) față de recalculul separat din balanță (`d101_reconciliere`, note validate), și impozitul
    datorat (rd.48) față de cheltuiala cu impozitul înregistrată în 691; fiecare diferență cuantificată, cu ce o explică."""
    from core import d101_reconciliere as _r
    from core.pdf_util import bani as _b
    try:
        exp = _r._baza_contabila_independenta(conn, res.an, schema)
    except Exception:   # noqa: BLE001 — comparația e o explicație, nu o condiție a generării
        return None
    constatari = []
    for p, nume, cont in (("P1", "Venituri din exploatare (rd.1)", "7"), ("P2", "Cheltuieli de exploatare (rd.2)", "6"),
                          ("P4", "Venituri financiare (rd.4)", "76"), ("P5", "Cheltuieli financiare (rd.5)", "66")):
        gen, bal = int(res.P.get(p, 0) or 0), int(exp.get(p, 0) or 0)
        constatari.append({"cont": cont, "stare": "verde" if gen == bal else "galben",
                           "mesaj": "%s: %s în declarație, %s în balanță%s." % (nume, _b(gen, "lei"), _b(bal, "lei"),
                                                                              "" if gen == bal else ", diferență %s (rând completat de mână)" % _b(gen - bal, "lei"))})
    datorat = int(res.P.get("P48", 0) or 0)
    inregistrat = int(getattr(res, "chelt_impozit_691", 0) or 0)
    diferenta = datorat - inregistrat
    mesaj = ("Impozit pe profit datorat (rd.48): %s. Înregistrat în 691 pe %d: %s."
             % (_b(datorat, "lei"), res.an, _b(inregistrat, "lei")))
    if diferenta:
        conturi = "691 = 4411" if diferenta > 0 else "4411 = 691"
        mesaj += " Nota propusă la închiderea anului: %s, %s." % (conturi, _b(abs(diferenta), "lei"))
    constatari.append({"cont": "691", "stare": "verde" if not diferenta else "galben", "mesaj": mesaj})
    return {"perioada": "anul %d" % res.an, "constatari": constatari}


def blocaj_documente(conn, schema, tip, res):
    """Cauze de omisiune identificate chiar în datele din care s-a construit declarația."""
    motive, note, documente = [], [], []
    if tip == "d300" and getattr(res, "motiv_cota_331_lipsa", None):
        motive.append(res.motiv_cota_331_lipsa)
    elif tip == "d394":
        for grup in getattr(res, "documente_excluse", ()):
            motive.append(grup["cauza"] + ". Completează documentele și generează din nou.")
            documente.extend(grup["facturi"])
        for grup in getattr(res, "identitati_ambigue", ()):   # [17.5-K59, AC440] R218.4: nicio denumire aleasă de aplicație
            motive.append(grup["cauza"] + ", apoi generează din nou (ANAF respinge declarația cu două denumiri pe același CUI, DUK regula R218.4).")
            documente.extend(grup["facturi"])
    elif tip == "d406":
        from datetime import timedelta
        from core import coada_api
        from core.common import cate
        for grup in documente_avertismente(res):
            if grup.get("fel") == "fara_nota":
                documente.extend(grup["facturi"])
                motive.append(cate(len(grup["facturi"]), "factură", "facturi") + " fără notă de contare validată în perioadă. Verifică documentele și validează notele.")
            elif grup.get("linii"):
                note.extend(grup["note"])
                motive.append(cate(grup["linii"], "linie", "linii") + " pe 401 / 4111 fără partener. Completează partenerul pe nota indicată.")
        if res.data_inceput and res.data_sfarsit:
            with conn.cursor() as cur:
                z = coada_api.rapoarte_z_in_ciorna(cur, schema, res.data_inceput, res.data_sfarsit + timedelta(days=1))
            if z:
                motive.append("Rapoarte Z nevalidate: " + ", ".join(r["numar"] for r in z) + ". Verifică descărcarea în Raport Z și validează.")
                note.extend({k: r[k] for k in ("nota_id", "data", "eticheta")} for r in z)
    if motive:
        mesaj = " ".join(motive)
        return {"ok": False, "cod": "DOCUMENTE_INCOMPLETE", "mesaj": mesaj, "mesaj_langa_note": mesaj, "note": note, "documente": documente}
    return None


def blocaj_depunere(conn, schema, tip, body, res=None, *, cere_documente_incomplete=False):
    """[lotul 10, deficiența 436, comanda Costin 10.2 pct.6, verbatim în DECIZII] „când declarația știe că are cifra greșită din note
    nevalidate, depunerea se blochează până la validare, cu motivul lângă buton, la toate declarațiile.” Refuzul pe care pasul 2 îl arată
    lângă „Trimite în coadă” (butonul inactiv) — același ca la intrarea în coadă (`uc_coada.coada_adauga`) și la depunere
    (`coada_api.refuz_note_nevalidate`): `coada_api.blocaj_declaratie` pe perioada CERERII. {cod, mesaj, note} | None."""
    from core import coada_api as _coada
    nou = blocaj_documente(conn, schema, tip, res) if res is not None else None
    if cere_documente_incomplete and not nou:
        return None  # coada continuă porțile existente, inclusiv așteptarea notelor
    with conn.cursor() as cur:
        anterior = _coada.blocaj_declaratie(cur, schema, tip, body.get("an"), body.get("luna"), body.get("trim"))
    if not anterior or not nou:
        return anterior or nou
    return dict(anterior, mesaj=anterior["mesaj"] + " " + nou["mesaj"],
                mesaj_langa_note=anterior.get("mesaj_langa_note", anterior["mesaj"]) + " " + nou["mesaj_langa_note"],
                note=anterior.get("note", []) + nou["note"], documente=anterior.get("documente", []) + nou["documente"])


_LUNA_O_CIFRA = __import__("re").compile(r"\bluna (\d)/(\d{4})\b")


def luna_doua_cifre(text):
    """[17.5-Q12, F028] Luna din rezumatul declarației are forma listei și a titlului pasului 2: „luna 09/2026”, nu „luna 9/2026”
    (o singură formă a lunii în același flux). Motorul D112 (`core/d112.py`, în afara perimetrului lotului) scrie luna fără zero;
    rezumatul se aduce aici la forma comună, o dată, pentru toate declarațiile care trec prin această asamblare."""
    return _LUNA_O_CIFRA.sub(lambda m: "luna 0%s/%s" % (m.group(1), m.group(2)), str(text))


def campuri_rezultat(tip, res):
    """Ce spune rezultatul motorului despre declarație — O SINGURĂ asamblare pentru validare și pentru generare.
    [retest 08.10 pct.16] „D406: caseta «Rezumat» nu se vede”: `sinteza` (V5) intrase numai în răspunsul generării, iar
    ecranul cheamă validarea. Două asamblări ale aceluiași răspuns se despart la primul câmp nou; una nu are cu cine."""
    return {
        "avertismente": getattr(res, "avertismente", None),
        "note_rezultat": getattr(res, "note_rezultat", None) or [],   # canal neutru (fapte despre rezultat); [] pt declaratiile fara canal
        "sinteza": [luna_doua_cifre(x) for x in (getattr(res, "sinteza", None) or [])],   # [08.10, V5] rezumatul, pe canalul lui (nu avertisment); [17.5-Q12, F028] luna „09/2026”
        "rectificativa": getattr(res, "rectificativa", None),   # [lotul 11, C77] „Rectificativă la declarația depusă …”
        "d177": getattr(res, "d177", None) or None,   # [17.5-K59, AC444] D101: suma maximă redirecționabilă prin D177, cu sursa și scăderile
        "cim_fara_zile": getattr(res, "cim_fara_zile", None) or [],   # [17.5-K61, AC856] D112: alegerea confirmată și istoricul ei, la redeschidere
        # [poarta_gol_v1 27.07.2026] cate operatiuni are declaratia; None = nu se poate
        # numara (d101/d112). Ecranul pune o poarta la 0, ca declaratia goala legitima
        # sa nu mai arate identic cu cea golita de un query rupt.
        "operatiuni": declaratii_api.numar_operatiuni(tip, res),
        # [lista 5, 30.08.2026] DIN CE e facuta cifra, nu doar CATE. Pana azi ruta intorcea un
        # contor - „valid, 18 operatiuni" - iar contabilul nu putea vedea CARE 18: 0 din 92 de
        # iesiri isi aratau componentele (1c). Componentele existau pe obiectul de rezultat al
        # motorului; lipsea transportul. Ce nu se poate desface spune de ce, nu tace.
        "componente": declaratii_componente.componente(tip, res),
        # [17.5-Q10, F035] documentele din spatele avertismentelor, grupate după cauză, fiecare cu legătura spre sursă (factura / nota)
        "documente_avertismente": documente_avertismente(res)}


def documente_avertismente(res):
    """[17.5-Q10, F034 / F035] Grupurile de documente ale avertismentelor D394 / D406 (folosite și de controlul documentelor incomplete):
    [{cauza, facturi: [{factura_id, eticheta}], note: [{nota_id, eticheta, data}]}]. PURĂ: citește numai rezultatul motorului."""
    grupuri = [{"cauza": g["cauza"], "facturi": g["facturi"], "note": []}
               for g in (getattr(res, "documente_excluse", None) or []) + (getattr(res, "identitati_ambigue", None) or [])]   # D394, F034, AC440
    nj = [x for x in (getattr(res, "nepotriviri_jurnal", None) or []) if len(x) == 4]
    fara = [{"factura_id": i, "eticheta": "factura %s" % nr} for nr, _fl, fn, i in nj if fn is None]
    alte = [{"factura_id": i, "eticheta": "factura %s" % nr} for nr, _fl, fn, i in nj if fn is not None]
    if fara:
        grupuri.append({"fel": "fara_nota", "cauza": "Facturi fără notă de contare validată în perioadă", "facturi": fara, "note": []})
    if alte:
        grupuri.append({"cauza": "Facturi cu alte conturi în notă decât în factură", "facturi": alte, "note": []})
    note = getattr(res, "note_terti_fara_partener", None) or []
    if note:
        # [17.5-F154, AC328] două numere, pe aceleași linii: câte linii fără partener și în câte note (o notă poate avea mai multe linii);
        # legătura e una pe notă (id-ul ei real)
        grupuri.append({"cauza": "Linii pe 401 / 4111 fără partener", "facturi": [], "note": note,
                        "linii": len(getattr(res, "terti_fara_partener", None) or [])})
    return grupuri


def declaratie_genereaza(tip, date, ctx):
    """[P7 · use-case] Corpul rutei `/declaratii/{tip}`; docstringul ei a ramas in stratul HTTP."""
    body = date.model_dump(exclude_none=True)
    tenant_id = body.pop("tenant_id")
    # 1) pe public: aflu schema tenantului + verific accesul userului
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent(FARA_ACCES_TENANT)
    # 2) pe schema tenantului (SET LOCAL search_path în get_conn, PgBouncer-safe):
    #    modulul rulează pe conexiunea deja poziționată, NU mai setează el search_path
    aduce_localitati_parteneri(schema, tip)   # [lotul 10, C69] ANAF înaintea tranzacției de generare
    import time as _time
    _t0 = _time.monotonic()   # [17.5-K5, AC448] generarea și validarea DUK măsurate separat
    alegeri_d112(schema, tenant_id, tip, body, ctx)   # [17.5-K61, AC856] alegerea confirmată, înaintea generării
    try:
        with db.get_conn(schema) as conn:
            xml, res = declaratii_api.genereaza(conn, schema, tip, body)
            poarta_cererii(conn, schema, tip, body, xml, res)   # [lotul 12, C19] rectificativa D394 numai confirmată
            blocaj = blocaj_depunere(conn, schema, tip, body, res)
            fata = fata_de_balanta(conn, schema, tip, res)   # [17.5-Q12, F031]
    except ValueError as e:   # [lotul 10, 431] refuzul cu trimitere (`RefuzGenerare`) ajunge la ecran ca obiect, celelalte ca text
        raise _erori.DateInvalide(e.detaliu() if isinstance(e, _erori.RefuzGenerare) else str(e))
    return {"tip": tip, "xml": xml, **campuri_rezultat(tip, res), "blocaj_depunere": blocaj, "fata_de_balanta": fata}


# ── [AC613 / AC614] D406 Active (anual) și D406 Stocuri (la cererea ANAF), fișiere complete din selectorul firmei ─────────────────────────
def _profil_d406(conn):
    import psycopg2.extras as _E
    from core import repo_d406 as _rd
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        return dict(_rd.select_firma_profil(cur) or {})


def _cui_cifre(prof):
    return "".join(ch for ch in str(prof.get("cui") or "") if ch.isdigit())


#: [17.5-Z21, AC614.1] câte fișiere D406 se validează într-o cerere (validatorul SAF-T pornește o dată pe fișier); restul se spun neverificate
LIMITE_VALIDARI_D406 = 4


def _validari_d406(fisiere):
    """[17.5-Z21, AC614.1] Verdictul DUKIntegrator pe fiecare fișier generat: [(nume, xml, an, luna)] -> [{nume, stare, erori}]. Validatorul
    care nu rulează dă „gri”, spus ca atare pe ecran; nu oprește descărcarea."""
    from core import duk as _duk
    out = []
    for i, (nume, xml, an, luna) in enumerate(fisiere):
        r = _duk.valideaza(xml, "d406", an=an, luna=luna) if i < LIMITE_VALIDARI_D406 else {"stare": "gri"}
        out.append({"nume": nume, "stare": r.get("stare") or "gri", "erori": (r.get("erori") or "").strip()[:4000]})
    return out


def d406_active_anual(tenant_id, corp, ctx):
    """[AC613] D406 Active, anual (OPANAF 1783/2021, anexa 4 pct. 7–8): exercițiul ales, identitatea firmei autorizate (`schema_tenant`),
    activele din registrul ei (`repo_mijloace_fixe.active_pentru_d406`), fișierul complet (antet „A”) — independent de declarația
    periodică. Antetul incomplet se refuză numit, fără niciun fișier. -> {nume, xml_b64, active}."""
    import base64
    from core import d406_active as _da, repo_mijloace_fixe as _rmf
    try:
        an = int(str(corp.get("an") or "").strip())
    except ValueError:
        raise _erori.DateInvalide("Scrie exercițiul (anul) declarației D406 Active.")
    if not 2016 <= an <= 2100:
        raise _erori.DateInvalide("Exercițiul %s nu e un an al declarației D406 Active." % an)
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
        if not schema:
            raise _erori.Inexistent(FARA_ACCES_TENANT)
    with db.get_conn(schema) as conn:
        prof = _profil_d406(conn)
        with conn.cursor() as cur:
            randuri = _rmf.active_pentru_d406(cur, schema, an)
            cols = [d[0] for d in cur.description]
            lista = [dict(zip(cols, r)) for r in randuri]
    if not lista:   # [17.5-Z24, AC1028] fără active nu se face un fișier pe care validatorul ANAF îl respinge
        raise _erori.DateInvalide("Firma nu are niciun mijloc fix în registru pentru %d, deci nu e nimic de raportat în D406 Active. Dacă are, "
                                  "înregistrează-le întâi în registrul mijloacelor fixe." % an)
    try:
        xml = _da.xml_d406_anual_active(prof, lista, an)
    except ValueError as e:
        raise _erori.DateInvalide("D406 Active nu se generează: %s" % e)
    nume = "D406_Active_%s_%d.xml" % (_cui_cifre(prof), an)
    return {"nume": nume, "xml_b64": base64.b64encode(xml.encode("utf-8")).decode("ascii"), "active": len(lista), "an": an,
            "validari": _validari_d406([(nume, xml, an, 12)])}


def perioade_cerere_d406(de_la, pana_la, lunar):
    """[AC614] PURĂ. Intervalul cerut de ANAF, împărțit după calendarul firmei (OPANAF 1783/2021, anexa 4 pct. 2–3, 9–10): câte o perioadă pe
    fiecare lună atinsă la TVA lunar, pe fiecare trimestru atins altfel; capetele = intersecția perioadei cu intervalul. -> [(de_la, pana_la)]."""
    import calendar
    from datetime import date, timedelta
    out, zi = [], de_la
    while zi <= pana_la:
        if lunar:
            sf = date(zi.year, zi.month, calendar.monthrange(zi.year, zi.month)[1])
        else:
            luna_sf = ((zi.month - 1) // 3 + 1) * 3
            sf = date(zi.year, luna_sf, calendar.monthrange(zi.year, luna_sf)[1])
        out.append((zi, min(sf, pana_la)))
        zi = min(sf, pana_la) + timedelta(days=1)
    return out


def _calendar_lunar(cur, schema, prof, la_data):
    """TVA lunar la data cererii: perioadele «tva» ale vectorului (`vector_fiscal_perioade.periodicitate_la`), altfel profilul curent."""
    from core import vector_fiscal_perioade as _vp
    if prof.get("platitor_tva") is False:
        return False
    per = _vp.periodicitate_la(cur, schema, "tva", la_data.year, la_data.month)
    if per and per[0] in ("lunar", "trimestrial"):
        return per[0] == "lunar"
    if prof.get("platitor_tva") is None:
        return False
    return str(prof.get("tip_decont") or "").strip().lower() in ("lunar", "l")


def d406_stocuri_cerere(tenant_id, corp, ctx):
    """[AC614] D406 Stocuri la cererea ANAF (OPANAF 1783/2021, anexa 4 pct. 9–10): intervalul cerut (obligatoriu), împărțit după
    calendarul firmei; un fișier XML complet (antet „C”, perioada exactă a fișierului) pe fiecare perioadă, cu stocul de deschidere
    dinaintea primei zile și cel de închidere de la sfârșitul ultimei zile, din fișele de magazie. Data solicitării și termenul înscris de
    ANAF sunt opționale (se păstrează în răspuns). Interval invers sau fără stoc / mișcări: refuz, fără fișier.
    -> {fisiere: [{nume, de_la, pana_la}], xml_b64 (o perioadă) | zip_b64 + nume_zip (mai multe), termen?, data_cerere?}."""
    import base64
    import io
    import zipfile
    from datetime import date
    from core import d406_stocuri as _ds, repo_stocuri as _rs
    from core.pdf_util import data_ro

    def _zi(cheie, eticheta, obligatoriu):
        v = str(corp.get(cheie) or "").strip()
        if not v:
            if obligatoriu:
                raise _erori.DateInvalide("Completează %s." % eticheta)
            return None
        try:
            return date.fromisoformat(v[:10])
        except ValueError:
            raise _erori.DateInvalide("%s nu e o dată (AAAA-LL-ZZ): %r." % (eticheta[:1].upper() + eticheta[1:], v))
    de_la, pana_la = _zi("de_la", "începutul intervalului cerut", True), _zi("pana_la", "sfârșitul intervalului cerut", True)
    data_cerere, termen = _zi("data_cerere", "data solicitării ANAF", False), _zi("termen", "termenul înscris de ANAF", False)
    if pana_la < de_la:
        raise _erori.DateInvalide("Sfârșitul intervalului (%s) e înaintea începutului (%s): intervalul cerut are o ordine."
                                  % (data_ro(pana_la), data_ro(de_la)))
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
        if not schema:
            raise _erori.Inexistent(FARA_ACCES_TENANT)
    with db.get_conn(schema) as conn:
        prof = _profil_d406(conn)
        with conn.cursor() as cur:
            lunar = _calendar_lunar(cur, schema, prof, de_la)
            rows = _rs.miscari_pentru_d406(cur, schema, pana_la)
    grupat = {}
    for aid, den, um, cont, data_m, tip, cant, val in rows:
        art, mis = grupat.setdefault(aid, ({"id": aid, "denumire": den, "um": um, "cont_stoc": cont}, []))
        mis.append({"data": data_m, "tip": tip, "cantitate": cant, "valoare": val})
    cui = _cui_cifre(prof)
    fisiere = []
    for a, b in perioade_cerere_d406(de_la, pana_la, lunar):
        articole = [(art, [m for m in mis if m["data"] <= b]) for art, mis in grupat.values()]
        try:
            xml = _ds.xml_d406_stocuri_cerere(prof, articole, a, b, cui)
        except ValueError as e:
            if "niciun articol" in str(e):
                raise _erori.DateInvalide("Niciun articol cu mișcări sau cu stoc în perioada %s – %s: D406 Stocuri nu are ce declara pentru "
                                          "intervalul cerut. Verifică intervalul din solicitarea ANAF." % (data_ro(a), data_ro(b)))
            raise _erori.DateInvalide("D406 Stocuri nu se generează: %s" % e)
        fisiere.append(("D406_Stocuri_%s_%s_%s.xml" % (cui, a.isoformat(), b.isoformat()), xml, a, b))
    rez = {"fisiere": [{"nume": n, "de_la": a.isoformat(), "pana_la": b.isoformat()} for n, _x, a, b in fisiere],
           "calendar": "lunar" if lunar else "trimestrial",
           "validari": _validari_d406([(n, x, b.year, b.month) for n, x, _a, b in fisiere]),
           **({"data_cerere": data_cerere.isoformat()} if data_cerere else {}), **({"termen": termen.isoformat()} if termen else {})}
    if len(fisiere) == 1:
        rez["xml_b64"] = base64.b64encode(fisiere[0][1].encode("utf-8")).decode("ascii")
        rez["nume"] = fisiere[0][0]
    else:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for n, x, _a, _b in fisiere:
                z.writestr(n, x.encode("utf-8"))
        rez["zip_b64"] = base64.b64encode(buf.getvalue()).decode("ascii")
        rez["nume_zip"] = "D406_Stocuri_%s_%s_%s.zip" % (cui, de_la.isoformat(), pana_la.isoformat())
    return rez
