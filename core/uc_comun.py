# -*- coding: utf-8 -*-
"""USE_CASE — helperii comuni ai rutelor: acces, perioada, context, raspuns.

[P7 · valul use-case, 13.09.2026] Statele in `main.py`, deci in stratul HTTP, desi fac munca de
use-case: rezolva accesul la o firma (si isi deschid propria tranzactie pentru asta), refuza o
perioada care nu exista, traduc un refuz de intrare. **252 din cele 385 de rute** care isi detin
tranzactia foloseau cel putin unul — pana nu plecau ei, corpurile rutelor n-aveau unde sa se mute.

CE S-A PASTRAT, literă cu literă: corpul fiecarui helper, cu tot cu tranzactiile pe care le
deschide si cu ordinea efectelor. Ce s-a tradus: `HTTPException(cod, mesaj)` a devenit
`_erori.<Clasa>(mesaj)` — acelasi mesaj, iar codul se pune la loc in stratul HTTP, dintr-o harta.
Se poate face fiindca **`HTTPException` nu e prinsa nicaieri** in aplicatie.

IN `main.py` a ramas, pentru fiecare, un INVELIS cu acelasi nume, care cheama versiunea de aici si
traduce refuzul inapoi. Asa rutele nemutate inca n-au vazut nicio diferenta — valul se face pe
loturi, si fiecare lot trebuie sa fie verde singur.
"""

import os
from core import cache_declarat as _cache_declarat
from core import cronometru as _crono
from core import db, auth_api, anaf_api, firma_profil_api as _fp
from core import repo_main as _repo
from core import stare_partajata as _stare_part
from core.mesaje import PERIOADA_INCHISA, MESAJ_CLIENT_ALT_CABINET, DOAR_ADMIN_CABINET, FARA_ACCES_TENANT
from fastapi.encoders import jsonable_encoder as _jsonable_encoder

_OBLIGATORIU = object()


def bifa(corp, cheie, implicit=_OBLIGATORIU):
    """Un DA/NU din corpul cererii. SINGURA cale de a citi o bifa (gardat de core/test_formulare_operatiuni_campuri.py).

    [Lot 19 defect 13, clasa (b), 03.10.2026] Ecranul trimite selecturile ca TEXT — „true”/„false”, „1”/„0” — iar
    `bool("false")` e True. Masurat: un minus la inventar marcat „Imputabil: Nu” se inregistra ca imputabil;
    „Furnizor plătitor TVA: Nu” aplica totusi taxarea inversa; „Agricultor în registru: Nu” trecea de refuzul
    compensatiei nedeductibile. Aici: bool, 0/1, „true”/„false”, „da”/„nu”; orice altceva e REFUZ, nu ghicit.
    Fara `implicit`, campul e obligatoriu (KeyError -> „Lipsește câmpul”, ca un `corp[cheie]`)."""
    if cheie not in corp or corp.get(cheie) in (None, ""):
        if implicit is _OBLIGATORIU:
            raise KeyError(cheie)
        return implicit
    v = corp.get(cheie)
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    s = str(v).strip().lower()
    if s in ("true", "1", "da"):
        return True
    if s in ("false", "0", "nu"):
        return False
    raise ValueError("Câmpul %s acceptă doar da sau nu; s-a primit %r." % (cheie, v))
from fastapi.responses import JSONResponse as _JSONResponse
import core.notificari_api as _notif
from core import erori as _erori
from core import afirmatii as _af
from core.mesaje import (EMAIL_NICIUNUL_VALID, EMAIL_INVALID_LISTA, EMAIL_ESEC_FARA_MOTIV, MESAJ_Z_DUPLICAT)
from core import db, auth_api, anaf_api, firma_profil_api as _fp, observare as _obs
import json as _json_audit
import logging as _logging
from core import raport_z as _raport_z
from core import common as _common
from core.common import stare_din_nivel, BLOCANT, AVERTISMENT
from decimal import Decimal
from core import perioada as _perioada   # [lotul 12] textul pentru om al mesajului unei excepții (`text_exceptie`)


def _cere_perioada(an=None, luna=None, exercitiu=None, camp_an="an"):
    """Refuza o perioada care nu exista, INAINTE de a cauta date pentru ea.

    [lotul 3, 04.09.2026] Masurat pe sase rute: `luna=13` pe `GET /jurnal` dadea `500`; pe
    `GET /balanta`, pe calea de API si pe `registru-inventar/propunere` dadea `200` cu rezultat
    gol; iar `GET /documente/balanta?luna=0` **genera un PDF** — un document oficial pentru o luna
    care nu exista. Cel mai rau era `balanta`, care adauga si o afirmatie: `"stare":
    "nimic_de_verificat"`. *„Nu exista date pentru luna asta" si „luna asta nu exista" nu sunt
    acelasi lucru, iar a doua nu se repara cautand mai bine.*"""
    if luna is not None and not (1 <= luna <= 12):
        raise _erori.DateInvalide("luna invalidă: %r (se așteaptă 1-12)" % (luna,))
    if an is not None and not (1990 <= an <= 2100):
        raise _erori.DateInvalide("%s invalid: %r (se așteaptă 1990-2100)" % (camp_an, an))
    if exercitiu is not None and not (1990 <= exercitiu <= 2100):
        raise _erori.DateInvalide("exercițiu invalid: %r (se așteaptă 1990-2100)" % (exercitiu,))


def _mesaj_intrare(e):
    """Mesajul unui refuz de intrare, cand exceptia poate fi si `KeyError`.

    [lotul 3, 04.09.2026] `except (ValueError, KeyError) as e: HTTPException(422, str(e))` apare in
    37 de locuri, iar pe ramura `KeyError` `str(e)` e **numele campului intre ghilimele simple**:
    contabilul primea `{"detail": "'brut'"}`. Cod intern ca mesaj — aceeasi clasa scoasa din coada
    in lotul 1, gasita aici pe alta cale. Se traduce o data, in locul comun."""
    if isinstance(e, KeyError):
        return ("Lipsește câmpul `%s` din cererea trimisă. Operațiunea nu se poate consemna fără "
                "el." % (e.args[0] if e.args else "?"))
    # [lotul 07.10 pct.2] un refuz care trimite în ALT ecran (metoda de stoc -> Date firmă) își păstrează ținta: ecranul pune
    # butonul spre ea (`static/js/ecrane/ecran_destinatie.js`). Fără asta, `str(e)` turtea refuzul la o frază.
    if getattr(e, "ecran", None):
        return refuz_spre_ecran(str(e), getattr(e, "cod", None), e.ecran, getattr(e, "regula", None))
    return str(e)


def _campuri_lipsa(corp, obligatorii, prefix="op-", er=None):
    """[lotul 11, deficiența 440 — A4, comanda Costin 11.1 pct.16: „toate erorile apar deodată, fiecare cu textul ei, în casetă și lângă
    câmp”] TOATE câmpurile obligatorii lipsă din `corp`, înainte de calcul.

    Instanța: 42 de use-case-uri citeau `corp["x"]` în calcul și prindeau `KeyError` (`_mesaj_intrare`) — refuzul numea numai PRIMUL
    câmp lipsă și fără `erori_campuri`; omul completa unul, apăsa, afla de al doilea. Aici se verifică toate deodată: lipsă = cheia
    absentă, `None` sau text gol (formularul nu trimite un câmp gol). `obligatorii` = cheile (câmpul de pe ecran = `prefix` + cheie;
    `op-` e formularul Operațiuni) sau {cheie: id-ul câmpului de pe ecran}. Fără `er`, refuză (`DateInvalide` cu toate); cu `er`
    (`core.erori.ErorileFormularului` al apelantului), le adaugă acolo. Întoarce cheile lipsă (lista goală = nimic lipsă)."""
    harta = dict(obligatorii) if isinstance(obligatorii, dict) else {k: prefix + k for k in obligatorii}
    corp = corp or {}
    lipsa = [k for k in harta if corp.get(k) is None or (isinstance(corp.get(k), str) and not corp.get(k).strip())]
    colector = er if er is not None else _erori.ErorileFormularului("Lipsesc câmpuri din cerere")
    for k in lipsa:
        colector.camp(harta[k], "Completează câmpul: operațiunea nu se poate consemna fără el.")
    if er is None:
        colector.refuza()
    return lipsa


def refuz_spre_ecran(mesaj, cod, ecran, regula=None, tip="operatiune"):
    """[lotul 07.10 pct.2] Corpul refuzului care trimite în alt ecran, ca AFIRMAȚIE TIPATĂ (`neconformitate`, decizia 21.08):
    `cod`, `mesaj` și `ecran` (ținta butonului „Deschide …”). O singură formă pentru toate drumurile; numele ecranului-țintă vine din
    `erori.UNDE_ECRAN` (cheile = `ECRANE` din `ecran_destinatie.js`), aceeași tabelă ca `erori.RefuzGenerare.detaliu`."""
    from core import afirmatii as _af
    from core import mesaje as _mesaje   # [retest 08.10, completarea pct.2] câmpul cerut, în ecranul-țintă
    return _af.afirmatie("neconformitate", tip, mesaj, unde=_erori.UNDE_ECRAN.get(ecran, ecran),
                         regula=regula or "refuz cu țintă de ecran", cod=cod, mesaj=mesaj, ecran=ecran,
                         camp_ecran=_mesaje.camp_ecran(cod))


def _login_blocat(email):
    with db.get_conn() as conn:
        return _stare_part.login_blocat(conn, email)


def _login_esec(email):
    with db.get_conn() as conn:
        _stare_part.login_esec(conn, email)


def _login_reset(email):
    with db.get_conn() as conn:
        _stare_part.login_reset(conn, email)


def _hash_tok(t):
    import hashlib
    return hashlib.sha256((t or "").encode("utf-8")).hexdigest()


def _pune_token(cur, tok, user_id, interval_sql):
    """Curata expiratele/folositele, apoi stocheaza DOAR hash-ul tokenului (nu clarul)."""
    _repo.delete_public(cur)
    _repo.insert_public_3(cur, user_id, interval_sql, _hash_tok, tok)


def _termeni_versiune(txt):
    """Versiunea = linia 3 din fisier (fara markdown bold). Stocata la acceptare ca dovada."""
    linii = txt.split("\n")
    return (linii[2].strip().strip("*").strip() if len(linii) > 2 else "necunoscuta")


def _raspuns(continut):
    """Răspunsul JSON, serializat AICI — adică pe firul handler-ului, nu pe buclă.

    **De ce nu `return {...}`.** FastAPI nu serializează în handler: trece rezultatul prin
    `jsonable_encoder` și `json.dumps` în învelișul `async` de după, deci **pe buclă**, oricât de
    sincron ar fi handler-ul. Pentru un răspuns mare asta e muncă de zeci de milisecunde pe care o
    așteaptă toate celelalte cereri. Măsurat la P5: 67,6 ms de `jsonable_encoder` + 7,2 ms de
    `json.dumps` pentru 5000 de tranzacții (998 KB), din care ieșeau 93,7 ms de coadă la o cerere
    fără nicio legătură. *Valul 1 mutase handler-ul; răspunsul rămăsese unde era.*

    **Octeții sunt aceiași.** Fără `response_model` — și `main.py` n-are niciunul —
    `serialize_response` face exact `jsonable_encoder` (`fastapi/routing.py:317`), iar
    `JSONResponse.render` exact `json.dumps` cu aceiași parametri (`starlette/responses.py:194`).
    Se schimbă firul pe care se produc, nu conținutul.

    **Se folosește numai unde răspunsul crește cu intrarea.** Pe un răspuns mic, hopul în plus
    n-ar cumpăra nimic, iar `return {...}` se citește mai bine.
    """
    _crono.marca("inainte_serializare")
    r = _JSONResponse(_jsonable_encoder(continut))
    # [P5, 10.09.2026] Antetele de cronometrare, DOAR când instrumentarea e pornită. În producție
    # `_crono.antete()` întoarce `{}`, deci răspunsul e octet cu octet cel dinainte — inclusiv
    # antetele. *O măsurătoare care schimbă lucrul măsurat nu măsoară nimic.*
    for _k, _v in _crono.antete().items():
        r.headers[_k] = _v
    return r


def _octetii(fisier):
    """Conținutul unui fișier încărcat, citit SINCRON — pentru rutele `def`.

    **De ce nu `await fisier.read()`.** `UploadFile.read()` e `async`, dar pe un fișier ținut în
    memorie face chiar `self.file.read()`, iar pe unul ajuns pe disc îl trece prin
    `run_in_threadpool` (`starlette/datastructures.py:462`). Într-un handler **sincron** suntem
    deja pe un fir din threadpool, deci hopul n-ar avea ce să elibereze — și `await` n-ar avea
    cine să-l aștepte. Parserul de multipart lasă fișierul poziționat la 0
    (`starlette/formparsers.py:266`), deci octeții sunt acaeiași.

    **Nu se «repară» înapoi în `await fisier.read()`.** Asta ar cere ca ruta să redevină
    `async def`, adică exact defectul măsurat la P5: 17 rute care țineau bucla de evenimente
    ocupată cât dura importul cuiva. Măsurat: la N=5000 de tranzacții, o cerere fără nicio
    legătură aștepta 158,7 ms, față de 3,4 ms linia de bază.
    """
    return fisier.file.read()


def _schema_sau_404(ctx, tenant_id):
    """Verifică accesul userului la tenant; întoarce schema sau ridică 404."""
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return schema


def _anaf_tva_check(cui, valoare_manuala):
    """[F180] Live ANAF v9 pe CUI. Întoarce (anaf_val|None, avertisment|None, tva_data_inceput|None). NU atinge
    DB și NU ridică niciodată (ANAF jos/notFound -> (None,None,None), salvarea trece — signal-not-block).
    anaf_val None = ANAF necunoscut -> snapshot NU se reîmprospătează. [B1] data inceperii inregistrarii TVA."""
    try:
        from core import cui_forma as _forma_cui   # [lotul 11, decizia Costin 10.3 pct.4] forma unică (înainte `.replace("RO", "")`)
        c = _forma_cui.stocare(cui)
        if not c:
            return None, None, None
        rez = anaf_api.valideaza_cui([c])
        if not (rez and rez[0].get("gasit")):
            return None, None, None
        anaf_val = bool(rez[0].get("platitor_tva"))
        return anaf_val, _fp.avertisment_tva_anaf(valoare_manuala, anaf_val), rez[0].get("tva_data_inceput")
    except Exception:
        return None, None, None


def _platitor_tva_firma(conn):
    """Citeste daca firma emitenta e platitoare TVA (din firma_profil)."""
    with conn.cursor() as cur:
        row = _repo.select_firma_profil_2(cur)
    return bool(row[0]) if row and row[0] is not None else True


def _moneda_facturii(schema, factura_id):
    """Moneda unei facturi, citita intr-o tranzactie SCURTA — ca pre-incalzirea cursului sa se
    poata face inainte de cea de emitere. [P5 val 3, 11.09.2026]"""
    with db.get_conn(schema) as _c:
        with _c.cursor() as _cur:
            _r = _repo.select_facturi(_cur, factura_id)
    return (_r[0] if _r else None)


def _nume_firmei(conn, tenant_id):
    """Numele firmei, pentru textele care pleacă din ecranul ei (notificări): cine le citește are mai multe firme."""
    if tenant_id is None:
        return None
    with conn.cursor() as cur:
        r = _repo.select_public_7(cur, tenant_id)
    return (r[0] if r else None) or None


def _cu_firma(conn, tenant_id, txt):
    nume = _nume_firmei(conn, tenant_id)
    return ("%s: %s" % (nume, txt)) if nume else txt


def controale_inchidere(conn, schema, an, luna):
    """[08.10.2026, deciziile Costin W2 + W3] Controalele închiderii lunii, o singură definiție pentru poarta de blocare și pentru
    ecranul „Închidere lună”: {blocaje: [{cod, mesaj}], semnale: [{cod, mesaj}]}.
      blocaje — ciornele din perioadă, facturile neîncheiate, e-Facturile neînregistrate (existente) și AMORTIZAREA LUNII
                neînregistrată („Închiderea lunii e blocată dacă amortizarea lunii nu e înregistrată”);
      semnale — 581 (viramente interne) cu sold nenul la sfârșitul lunii („Controalele de la închiderea lunii semnalează 581 cu sold
                nenul”): un virament intern se închide în aceeași perioadă, deci un sold rămas e o operațiune înregistrată pe o
                singură parte."""
    import calendar as _cal
    from core import inchidere_luna as _il, mf_registru as _mfr, repo_mijloace_fixe as _rmf
    blocaje, semnale = [], []
    _unde, _regula = "perioada %02d/%04d" % (luna, an), "o perioadă se închide doar după ce tot ce s-a întâmplat în ea e înregistrat și validat"

    def _ctl(cod, mesaj, **x):   # afirmație tipată (P8): fel + unde + regula; `cod` / `mesaj` pentru ecran
        return dict(_af.afirmatie("neconformitate", "inchidere_perioada", mesaj, unde=_unde, regula=_regula), cod=cod, mesaj=mesaj, **x)
    with conn.cursor() as cur:
        ciorne = _ciorne_in_perioada(cur, schema, an, luna)
        facturi_desch = _facturi_neincheiate_in_perioada(cur, schema, an, luna)
    from core import salarii_contare, salarii_rectificare
    with conn.cursor() as cur:
        cur.execute(f"SELECT id FROM {schema}.inregistrari WHERE sursa='salarii' AND numar=%s AND status='validata'",
                    (salarii_contare.document_ref(an, luna),))
        nota_stat = cur.fetchone()
    if nota_stat:
        with db.get_conn(schema) as conn_stat, conn_stat.cursor() as cur:
            try:
                stat = salarii_contare.propunere(conn_stat, schema, an, luna)
                diferenta = salarii_rectificare.comparatie(cur, schema, nota_stat[0], stat)
                mesaj = "Statul de plată diferă de nota validată sau are o rectificare în așteptare."
            except ValueError as exc:
                diferenta, mesaj = True, str(exc)
            if diferenta:
                blocaje.append(_ctl("STAT_DIFERIT", mesaj + " Verifică Salarii › Contabilizează statul."))
    in_curs = _il.luna_in_curs(an, luna)   # [retest 08.10 pct.11] o lună se închide după ce s-a încheiat
    if in_curs:
        blocaje.append(_ctl("LUNA_IN_CURS", in_curs))
    from core.common import cate as _cate
    if ciorne:
        # [17.5-K59, AC792] acordul la singular / plural și notele numite: fiecare se validează chiar din Închidere lună (`note`)
        from core import repo_contabilitate as _rc_c
        with conn.cursor() as cur:
            _note_c = [{"nota_id": r[0], "data": r[1].isoformat(), "eticheta": "nr. %s din %s" % (r[2] or r[0], _data_ro_c(r[1])),
                        "descriere": r[3] or ""} for r in _rc_c.ciorne_in_perioada(cur, schema, an, luna)]
        blocaje.append(_ctl("CIORNE", "%s în ciornă în perioadă; %s din Jurnal, altfel %s înăuntru și nu mai %s nicăieri" % (
            _cate(ciorne, "notă rămâne", "note rămân"), "valideaz-o sau șterge-o" if ciorne == 1 else "validează-le sau șterge-le",
            "rămâne închisă" if ciorne == 1 else "rămân închise", "apare" if ciorne == 1 else "apar"), note=_note_c))
    if facturi_desch:
        blocaje.append(_ctl("FACTURI_NEINCHEIATE", "%s din perioadă încă neîncheiate (ciornă sau ciornă de "
                        "recunoaștere); contabilizează-le sau recunoaște-le, altfel după închidere nu se mai poate — amândouă actele "
                        "cer o lună deschisă" % _cate(facturi_desch, "factură e", "facturi sunt")))
    bl = None if in_curs else _il.blocaj(conn, schema, an, luna)   # `blocaj` începe tot cu luna în curs — un singur rând, nu două
    if bl:
        blocaje.append(_ctl("EFACTURI", str(bl) + " Înregistrează-le (sau respinge-le) în e-Factura."))
    from core import repo_contabilitate
    with conn.cursor() as cur:
        repo_contabilitate.search_path_firma(cur, schema)
        _mf_toate = _rmf.toate(cur)
        # [deficiența 333, 18.10.2026] amortizarea LUNII ÎN CURS nu se cere aici: generarea ei e refuzată până la sfârșitul lunii
        # (`_cere_luna_incheiata`), iar blocajul „LUNA_IN_CURS” spune deja de ce luna nu se închide (ca la e-Facturi, mai sus)
        lipsa = [] if in_curs else _mfr.amortizare_lunii_neinregistrata(cur, _mf_toate, an, luna)
        anterioare = _mfr.luni_anterioare_neinregistrate(cur, _mf_toate, an, luna)   # [deficiența 215]
        # [deficiența 312] lunile a căror amortizare e deja generată (ciornă), pe cont: „generată, de validat”, nu „neînregistrată”
        in_ciorna = {c: _mfr.luni_in_ciorna(cur, c) for c in {x["cont"] for x in lipsa + anterioare if x.get("cont")}}
        sold_581 = -_mfr.sold_creditor_cont(cur, "581", "%04d-%02d-%02d" % (an, luna, _cal.monthrange(an, luna)[1]))
        sold_401 = -_mfr.sold_creditor_cont(cur, "401", "%04d-%02d-%02d" % (an, luna, _cal.monthrange(an, luna)[1]))
    from core.pdf_util import bani as _bani   # [Retest 2 pct.2] sumele semnalelor și blocajelor în forma românească
    for x in lipsa:
        # [deficiența 311] butonul e chiar aici, în Închidere lună („Generează amortizarea restantă”), nu în Registrul jurnal;
        # [312] generată și nevalidată -> „de validat”, iar butonul nu se mai oferă pentru ea
        generata = x.get("rata") is not None and (an, luna) in in_ciorna.get(x["cont"], set())
        blocaje.append(_ctl("AMORTIZARE_NEINREGISTRATA", ("amortizarea lunii e generată pe contul %s (%s lei), de validat în Registrul "
                            "jurnal" % (x["cont"], _bani(x["rata"]))) if generata
                            else ("amortizarea lunii nu e înregistrată pe contul %s (%s lei după calcul); generează-o cu „Generează "
                            "amortizarea restantă” din Închidere lună și valideaz-o" % (x["cont"], _bani(x["rata"])))
                            if x.get("rata") is not None else ("amortizarea lunii nu se poate calcula pe contul %s: %s — corectează "
                            "mijlocul fix în registru" % (x["cont"], x["eroare"])), cont=x["cont"], de_validat=generata))
    for x in anterioare:
        # [312] lunile cu amortizarea generată (ciornă) se spun separat: „generată, de validat”
        _gen = [l for l in x["luni"] if l in in_ciorna.get(x["cont"], set())]
        if _gen:
            blocaje.append(_ctl("AMORTIZARE_ANTERIOARA_NEINREGISTRATA", "amortizarea lunilor anterioare e generată pe contul %s: %s (%s), "
                                "de validat în Registrul jurnal — sau închide luna confirmând explicit: amortizarea lipsă schimbă profitul "
                                "(D100/D101)" % (x["cont"], _cate(len(_gen), "lună", "luni"), _mfr.luni_ca_interval(_gen)),
                                cont=x["cont"], confirmabil=True, de_validat=True, luni=["%04d-%02d" % l for l in _gen]))
        x = dict(x, luni=[l for l in x["luni"] if l not in _gen], total=x["total"] - sum(
            (x.get("rate") or {}).get(l, 0) for l in _gen))
        if not x["luni"]:
            continue
        # [deficiența 215] semnal. [PIVOT 16.10.2026, deficiența 281, comanda Costin, verbatim în DECIZII: „La închiderea lunii,
        # amortizarea lunilor anterioare neînregistrată oprește închiderea sau cere confirmare explicită, pentru că schimbă profitul
        # (D100/D101).”] Blocaj CONFIRMABIL: oprește închiderea, iar închiderea trece numai cu confirmarea explicită (`confirmabil`,
        # `perioada_blocheaza(confirma_amortizare=True)`), consemnată în urma închiderii.
        blocaje.append(_ctl("AMORTIZARE_ANTERIOARA_NEINREGISTRATA", "amortizarea lunilor anterioare nu e înregistrată pe contul %s: %s "
                            "(%s), %s lei după calcul — generează-o cu „Generează amortizarea restantă” din Închidere lună (o notă pe lună) și valideaz-o, "
                            "sau închide luna din Închidere lună, confirmând explicit: amortizarea lipsă schimbă profitul (D100/D101)" % (
                                x["cont"], _cate(len(x["luni"]), "lună", "luni"), _mfr.luni_ca_interval(x["luni"]), _bani(x["total"])),
                            cont=x["cont"], confirmabil=True, luni=["%04d-%02d" % l for l in x["luni"]]))
    # [lotul 14, deficiența 688, comanda Costin 14.1] închiderea lunii care încheie perioada fiscală TVA a unei firme plătitoare de TVA
    # cere regularizarea 4426 / 4427 (OMFP 1802/2014): cât 4426 / 4427 au sold, luna nu se blochează. Propunerea notei: `inchidere_an`.
    if not in_curs:
        import psycopg2.extras as _E
        from core import inchidere_an as _ia
        # [17.5-K57, AC804] înaintea regularizării: mișcările fiscale 4426 / 4427 din carte față de decont (la leu, sumele brute), apoi
        # soldul 419 față de avansurile neconsumate documentate, pe client — diferența, documentele și ce e de făcut
        _dt = _ia.diferenta_tva_decont(conn, schema, an, luna)
        if _dt and _dt["diferente"]:
            blocaje.append(_ctl("TVA_DECONT_DIFERIT", "TVA-ul din carte nu se potrivește cu decontul (D300) perioadei: %s. Verifică notele "
                                "TVA ale perioadei (de exemplu nota de taxare inversă 4426 = 4427 a unei achiziții intracomunitare) în "
                                "Registrul jurnal, apoi reverifică închiderea." % "; ".join(
                                    "contul %s are %s lei în carte, decontul %s lei (diferența %s lei)" % (
                                        c, _bani(cr), _bani(dc), _bani(cr - dc)) for c, cr, dc in _dt["diferente"]),
                                diferente=[{"cont": c, "carte": str(cr), "decont": str(dc)} for c, cr, dc in _dt["diferente"]]))
        with conn.cursor() as cur:
            repo_contabilitate.search_path_firma(cur, schema)
            _av = _ia.avansuri_nereconciliate(cur, schema, an, luna)
        if _av:
            blocaje.append(_ctl("AVANS_NERECONCILIAT", "soldul contului 419 (clienți – creditori) nu e acoperit de avansurile documentate: %s. "
                                "Leagă încasarea de factura ei de avans (Bancă › încasare) sau corectează nota din Registrul jurnal." % "; ".join(
                                    "clientul %s: 419 %s lei, din care acoperit de documente de avans %s lei, fără document %s lei (%s)" % (
                                        x["cui"] or "fără cod fiscal", _bani(x["sold_419"]), _bani(x["documentat"]),
                                        _bani(x["diferenta"]), x["documente"]) for x in _av),
                                cont="419", clienti=[{k: str(v) for k, v in x.items()} for x in _av]))
        with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
            _tva = _ia.tva_de_regularizat(cur, schema, an, luna)
        if _tva:
            _are4423 = any(n["credit"] == "4423" for n in _tva["note"])
            blocaje.append(_ctl("TVA_NEREGULARIZAT",
                                ("TVA-ul perioadei nu e regularizat: la sfârșitul lunii contul 4426 (TVA deductibilă) are sold debitor %s lei, iar "
                                 "4427 (TVA colectată) sold creditor %s lei. %s"
                                 % (_bani(_tva["sold_4426"]), _bani(_tva["sold_4427"]),
                                    ("Nota de regularizare e propusă (ciornă): validează-o în Registrul jurnal." if _tva["ciorna"]
                                     else "Propune nota de regularizare (4427 = 4426, iar diferența în %s) și validează-o."
                                     % ("4423, TVA de plată" if _are4423 else "4424, TVA de recuperat")))),
                                de_validat=bool(_tva["ciorna"]), an_incheiere=(luna == 12)))
    if sold_581:
        semnale.append(_ctl("SOLD_581", "contul 581 (viramente interne) are sold %s lei la sfârșitul lunii: un virament intern se "
                            "închide în aceeași perioadă — lipsește a doua parte (ridicarea sau depunerea)" % _bani(sold_581),
                            cont="581", sold=str(sold_581)))
    if sold_401 > 0:
        # [08.10.2026, retest pct.12] „Semnal nou la închidere: furnizor cu sold debitor (F2: 401 D 500, fără factură).” 401 e cont de
        # pasiv: un sold debitor înseamnă plăți fără factura furnizorului înregistrată (sau un avans care stă pe 401 în loc de 4091 / 4092).
        # [deficiența 312, comanda Costin 17.10.2026 7.2 pct.4] „contul propus pentru 401 debitor e 4091 sau 4092, nu 409”: 409 e contul
        # sintetic (OMFP 1802/2014, planul de conturi: „409. Furnizori - debitori” cu analiticele 4091 bunuri de natura stocurilor, 4092
        # prestări de servicii, 4093 / 4094 imobilizări), nu se înregistrează pe el.
        semnale.append(_ctl("FURNIZORI_SOLD_DEBITOR", "contul 401 (furnizori) are sold debitor de %s lei la sfârșitul lunii: s-a plătit "
                            "fără factura furnizorului înregistrată — înregistrează factura, sau trece plata ca avans: 4091 pentru "
                            "bunuri de natura stocurilor, 4092 pentru servicii"
                            % _bani(sold_401),
                            cont="401", sold=str(sold_401)))
    if not in_curs:
        # [lotul 10, deficiența 429, comanda Costin 10.1 pct.8] „Reevaluarea apare în «Ce oprește închiderea» când există solduri în
        # valută.” Temei: OMFP 1802/2014 pct.325 alin.(1) „La finele fiecărei luni, creanțele și datoriile în valută se evaluează la
        # cursul [...] din ultima zi bancară a lunii în cauză” — reevaluarea e LUNARĂ și obligatorie, deci blocaj, nu semnal. Oprește
        # elementul cu diferență neînregistrată sau fără ce trebuie ca s-o calculeze (soldul în valută al unui cont 5124, cursul BNR);
        # o reevaluare a lunii aflată în ciornă îl acoperă (CIORNE o spune separat). Propunerea, sursa unică: `reevaluare_valuta`.
        # [lotul 11, 429] textul și numărătoarea (parteneri, conturi) vin din sursa unică, `reevaluare_valuta.blocaj_inchidere`
        from core import reevaluare_valuta as _rv
        with conn.cursor() as cur:
            _bl = _rv.blocaj_inchidere(cur, schema, an, luna)
        if _bl:
            blocaje.append(_ctl("REEVALUARE_VALUTA", _bl[0], elemente=_bl[1]))
        semnale += [_ctl("DECLARATIE_NEDEPUSA", m, tip=t) for t, m in declaratii_nedepuse_cu_termen_in_luna(conn, schema, an, luna)]
    # [17.5-K60, AC842] ultima lună a trimestrului: impozitul din D100 (profit 691 = 4411, micro 698 = 4418) trebuie să fie în notele validate ale
    # trimestrului, altfel luna nu se blochează — diferența și remediul se spun înainte de blocare
    # [17.5-K62, AC842] și la micro (698 = 4418, CF art. 56 alin. (1): impozitul se declară și se plătește trimestrial): blocaj, ca la profit;
    # scenariul pilot (e2e_pilot_luna, F1 micro, 09/2026) scrie și validează nota impozitului înaintea blocării. O ciornă nu stinge blocajul.
    _imp = control_impozit_trimestru(conn, schema, an, luna)
    if _imp and _imp.get("blocaj"):
        blocaje.append(_ctl("IMPOZIT_NECONTABILIZAT", _imp["mesaj"], nota_propusa=_imp["nota"]))
    elif _imp and _imp.get("semnal"):
        semnale.append(_ctl("IMPOZIT_NEVERIFICAT", _imp["mesaj"]))
    return {"blocaje": blocaje, "semnale": semnale}


def control_impozit_trimestru(conn, schema, an, luna):
    """[17.5-K60, AC842] Impozitul trimestrului din D100 față de notele validate ale trimestrului, la închiderea ultimei lui luni.
    Profit (trimestrele I–III; al IV-lea se definitivează în D101): 691 = 4411 la suma D100 (`d100.obligatii_perioada`, aceeași sursă ca
    generatorul). Micro (toate trimestrele): 698 = 4418 la suma D100. -> None (nimic de verificat / se potrivește), {blocaj, mesaj, nota} sau
    {semnal, mesaj} când D100 nu se poate calcula (motivul generatorului)."""
    import calendar as _cal
    import datetime as _dt
    from core import d100 as _d100, repo_firma_profil as _rfp, tranzactie as _tx
    from core.common import Perioada
    from core.pdf_util import bani as _bani, data_ro as _dro
    if luna % 3:
        return None
    with conn.cursor() as cur:
        regim = _rfp.regim_fiscal(cur, schema)
    trim = luna // 3
    if regim == "profit" and trim < 4:
        conturi, cod, ce = ("691", "4411"), ("103",), "impozitul pe profit"
    elif regim == "micro":
        conturi, cod, ce = ("698", "4418"), ("121",), "impozitul pe veniturile microîntreprinderii"
    else:
        return None
    try:
        with conn.cursor() as cur:
            _tx.savepoint_semafor(cur)
        try:
            obl, _det = _d100.obligatii_perioada(conn, schema, Perioada(an, trim=trim))
        except Exception:
            with conn.cursor() as cur:
                _tx.intoarce_la_semafor(cur)
            raise
        with conn.cursor() as cur:
            _tx.elibereaza_semafor(cur)
    except Exception as e:  # noqa: BLE001 — se spune ca semnal, nu se tace
        return {"semnal": True, "mesaj": "Impozitul din D100 pe T%d/%d nu se poate calcula acum, deci nu s-a confruntat cu notele: %s"
                % (trim, an, _perioada.text_exceptie(e).split("\n")[0][:200])}
    datorat = sum((Decimal(str(o.get("suma_dat") or 0)) for o in obl if str(o.get("cod_oblig")) in cod), Decimal(0))
    inceput, sfarsit = _dt.date(an, luna - 2, 1), _dt.date(an, luna, _cal.monthrange(an, luna)[1])
    with conn.cursor() as cur:
        cur.execute(f"""SELECT COALESCE(SUM(l.suma), 0) FROM {schema}.inregistrari_linii l JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id
                        WHERE i.status = 'validata' AND i.data BETWEEN %s AND %s AND l.cont_debit LIKE %s AND l.cont_credit LIKE %s""",
                    (inceput, sfarsit, conturi[0] + "%", conturi[1] + "%"))
        r = cur.fetchone()
        inreg = Decimal(str((list(r.values())[0] if isinstance(r, dict) else r[0]) or 0))
    if abs(datorat - inreg) < Decimal("0.5"):
        return None
    dif = datorat - inreg
    return {"blocaj": True, "regim": regim, "nota": {"debit": conturi[0], "credit": conturi[1], "suma": str(dif), "data": sfarsit.isoformat()},
            "mesaj": "%s din D100 pe T%d/%d este %s lei, iar notele validate %s = %s din trimestru însumează %s lei (diferență %s lei). "
                     "Înainte de blocare scrie în Registrul jurnal nota %s = %s de %s lei, datată %s, valideaz-o și reia închiderea."
                     % (ce[:1].upper() + ce[1:], trim, an, _bani(datorat), conturi[0], conturi[1], _bani(inreg), _bani(dif),
                        conturi[0], conturi[1], _bani(dif), _dro(sfarsit))}


def declaratii_nedepuse_cu_termen_in_luna(conn, schema, an, luna, azi=None):
    """[(tip, mesaj)] — [Retest 2 pct.11, comanda Costin 09.10.2026] „O declarație care are termenul în luna respectivă și nu e
    depusă apare ca avertisment.” Avertisment, nu blocaj: depunerea e un act față de ANAF, nu o înregistrare a lunii. Sursa e
    semaforul Control fiscal (`control_fiscal_api.evalueaza_firma`), aceeași listă de restanțe, filtrată pe lună; un eșec de calcul
    se spune ca semnal, nu se înghite.
    [retestul Costin 09.10, deficiența 181: „pe F2 09/2026 nu apare avertismentul pentru declarațiile nedepuse”] Pe lângă termenul din
    lună, intră și declarațiile PERIOADEI care se încheie cu luna (D300 / D394 / D406 pe T3/2026 la închiderea lui 09/2026): termenul
    lor e în luna următoare, deci filtrul pe termen singur nu le vedea niciodată la închidere.
    [C201, lotul 13] Pe conexiunea închiderii (`conn`, cu căutarea pe schema firmei), nu pe două conexiuni noi deschise cât închiderea
    o ține pe a ei: o cerere care ține două conexiuni face, cu o operație de structură pe aceeași firmă, un blocaj pe care PostgreSQL nu-l
    vede. Semaforul rulează în savepoint-ul lui: o eroare se întoarce la savepoint (și se spune ca semnal), tranzacția apelantului rămâne
    întreagă."""
    import calendar as _cal
    import datetime as _dt
    from core import control_fiscal_api as _cf
    from core.common import azi_ro
    from core.pdf_util import data_ro as _data_ro
    inceput, sfarsit = _dt.date(an, luna, 1), _dt.date(an, luna, _cal.monthrange(an, luna)[1])
    from core import repo_tenants as _rt, tranzactie as _tx
    try:
        with conn.cursor() as cur:
            _tx.savepoint_semafor(cur)
        try:
            with conn.cursor() as cur:
                r = _rt.dupa_numele_schemei(cur, schema)
            ev = _cf.evalueaza_firma(conn, conn, r[0], schema, azi or azi_ro(), cu_reconciliere=False) if r else None
        except Exception:
            with conn.cursor() as cur:
                _tx.intoarce_la_semafor(cur)
            raise
        with conn.cursor() as cur:
            _tx.elibereaza_semafor(cur)
        if ev is None:
            return []
    except Exception as e:  # noqa: BLE001 — se spune, nu se tace (CLAUDE.md: try/except tăcut e mai grav decât o cădere)
        return [("?", "nu se pot verifica declarațiile cu termen în %02d/%04d: %s" % (luna, an, _perioada.text_exceptie(e).split("\n")[0][:160]))]
    out = []
    if ev.get("tva_inceput_mesaj"):   # [17.5-K60, AC866] aceeași ipoteză (sau lipsă) a începutului TVA ca lista «Datorate», spusă și aici
        out.append(("vector_tva", ev["tva_inceput_mesaj"]))
    for d in sorted(list(ev.get("lipsa") or []) + list(ev.get("urmarit") or []), key=lambda x: (x.get("termen") or "", x.get("tip") or "")):
        t = _dt.date.fromisoformat(str(d.get("termen"))[:10]) if d.get("termen") else None
        if (t and inceput <= t <= sfarsit) or (d.get("an"), d.get("luna")) == (an, luna):
            out.append((d["tip"], "%s pentru %s, cu termen pe %s, nu e depusă — depune-o sau marchează-o depusă în Control fiscal"
                        % (d["tip"].upper(), d.get("perioada") or _cf.perioada_canonica(d.get("an"), d.get("luna"), "luna"),
                           _data_ro(t))))
    return out


def _notif_note_de_validat(conn, cabinet_id, etichete, creat_de_id, tenant_id=None, coada_id=None):
    """[validare_note] Validatorii (mai puțin cine a pregătit) află că au note de validat — o notificare pe cerere.
    [lotul 07.10 pct.8 + 12] Textul numește FIRMA, iar legătura duce la elementul de validat (`validat:<coada_id>`)."""
    if not etichete:
        return
    ids = _notif.validatorii_cabinetului(conn, cabinet_id, exclude_id=creat_de_id)
    txt = (("Notă pregătită, de validat: %s." % etichete[0]) if len(etichete) == 1
           else "%s, de validat (prima: %s)." % (_common.cate(len(etichete), "notă pregătită", "note pregătite"), etichete[0]))
    _notif.adauga_multi(conn, ids, "de_validat", _cu_firma(conn, tenant_id, txt), link=_link_element(coada_id))


def _link_element(coada_id):
    """[08.10.2026, decizia Costin pct.4] Legătura unei notificări de acțiune numește ELEMENTUL din coadă. Rezerva veche
    (`"validat"`, fără id) a produs notificări care nu se mai puteau rezolva (44, 45, 46, 48 pe producție); baza o refuză acum
    (`notificari_element_ck`, `core/migrare_decizii_0810.py`), iar aici lipsa elementului e o eroare, nu o legătură mai vagă."""
    if not coada_id:
        raise ValueError("notificarea de acțiune cere elementul din coadă (coada_id lipsește)")  # invariant-intern-ok: argumentul apelantului
    return "validat:%d" % int(coada_id)


def _notif_de_validat(conn, cabinet_id, tip, perioada, creat_de_id, tenant_id=None, coada_id=None):
    # notifica validatorii (mai putin pregatitorul); [lotul 07.10 pct.12] cu numele firmei și legătura spre element
    ids = _notif.validatorii_cabinetului(conn, cabinet_id, exclude_id=creat_de_id)
    txt = "Declarația %s (%s) trimisă spre validare." % ((tip or "").upper(), perioada or "")
    _notif.adauga_multi(conn, ids, "de_validat", _cu_firma(conn, tenant_id, txt), link=_link_element(coada_id))


def _pachet_schema(ctx, tenant_id):
    with db.get_conn() as c:
        schema = auth_api.schema_tenant(c, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent(FARA_ACCES_TENANT)
    return schema


def _email_client_tenant(conn, tenant_id):
    with conn.cursor() as cur:
        r = _repo.select_public_6(cur, tenant_id)
    return r[0] if r else None


def _nume_tenant(conn, tenant_id):
    with conn.cursor() as cur:
        r = _repo.select_public_7(cur, tenant_id)
    return r[0] if r else ""


def _tenant_client(ctx, tenant_id=None):
    """Rezolvă tenantul clientului din user_tenants. Un singur tenant -> implicit."""
    with db.get_conn() as conn:
        tenants = auth_api.tenantii_userului(conn, ctx["uid"])
    if not tenants:
        raise _erori.Inexistent("nu aveți nicio firmă asociată")
    if tenant_id is not None:
        t = next((x for x in tenants if x["id"] == tenant_id), None)
        if not t:
            raise _erori.Inexistent("firmă inexistentă sau fără acces")
        return t
    if len(tenants) == 1:
        return tenants[0]
    raise _erori.CerereGresita("Aveți mai multe firme; alegeți firma.")


def _titular_client(cur, tenant_id):
    """[R62 (b), 26.08.2026] Cine e titularul contului de portal: PRIMUL cont de client al firmei.

    Regula era scrisa in DOUA locuri si era DIFERITA. Citirea (`GET /portal/acces-cont`) cadea pe
    primul cont cand `tenants.principal_client_id` era NULL; cele trei scrieri comparau direct cu
    coloana. Cum coloana n-avea NICIO cale de scriere — zero INSERT, zero UPDATE, niciun ecran,
    iar `tenant_provisioning` insereaza fara ea — ecranul ii spunea omului *„esti titularul"* si ii
    arata butoanele, iar rutele ii raspundeau 403. **O afirmatie falsa pe ecran, la un om real**
    (utilizatorul #8284, firma #8396). Costin a ridicat-o la PRAG 1: *„ecranul spune una, serverul
    face alta"* — P13, in forma cea mai directa.

    Decizia lui, varianta (b): intrebarea se pune ALTFEL — primul cont de client — fiindca aia e
    regula pe care citirea o folosea deja. *„Alinierea lor nu adauga nimic — scoate o
    inconsistenta."* Iar *titular = primul venit* e o decizie de produs, asumata: la o firma mica,
    primul care primeste acces la portal e patronul sau administratorul. Daca se dovedeste gresita,
    se repara printr-o CALE de schimbare a titularului — alta functionalitate, nu o coloana.

    De aceea `principal_client_id` s-a si SCOS: o coloana cu drum de citire si fara drum de scriere
    e a treia cale prin care intrebarea s-ar putea pune altfel maine."""
    r = _repo.select_public_8(cur, tenant_id)
    if not r:
        return None
    return r["id"] if isinstance(r, dict) else r[0]


def _refuz_email_ocupat(ex, rol_dorit, email, pentru):
    """[drepturi_rol 04.10.2026, comanda Costin pct.3] UN singur răspuns la „adresa invitată are deja cont”.

    `ex` = rândul contului existent (sau None); `rol_dorit` = rolul contului care s-ar crea; `pentru` = cui îi
    trebuie adresa, în cuvintele ecranului („clientul firmei”, „asistent”). Întoarce mesajul refuzului sau None.
    Un client DEZACTIVAT nu e refuzat aici: ruta lui de reactivare există, iar izolarea între cabinete o păzește
    `_cere_acelasi_cabinet` (R62)."""
    from core.mesaje import EMAIL_ALT_ROL, EMAIL_CLIENT_ACTIV, EMAIL_ASISTENT_EXISTA
    if not ex:
        return None
    rol = ex["rol"] if isinstance(ex, dict) else ex[1]
    activ = ex["activ"] if isinstance(ex, dict) else ex[2]
    if rol != rol_dorit:
        return EMAIL_ALT_ROL % (email, pentru)
    if rol_dorit == "client":
        return EMAIL_CLIENT_ACTIV % (email, pentru) if activ else None
    return EMAIL_ASISTENT_EXISTA % email


def _refuza_email_ocupat(ex, rol_dorit, email, pentru, camp, clasa=None):
    """Ca `_refuz_email_ocupat`, dar ridică refuzul — pe CÂMP (`erori_campuri`), ca ecranul să-l pună acolo."""
    m = _refuz_email_ocupat(ex, rol_dorit, email, pentru)
    if m:
        raise _refuz_pe_camp(m, camp, clasa)


def _refuz_pe_camp(m, camp, clasa=None):
    """Refuzul cu mesajul și lângă câmp (forma G10 a lui `erori_campuri`)."""
    return (clasa or _erori.CerereGresita)({"mesaj": m, "erori_campuri": [{"camp": camp, "mesaj": m}]})


def _adresa_e_libera(cur, email, exclude_user_id):
    """[R62] Adresa nu e a altcuiva. UN singur loc, chemat si la cerere, si la confirmare.

    Intre cele doua momente pot trece 48 de ore: daca intrebarea ar fi pusa doar la cerere, o
    adresa luata intre timp ar fi aplicata peste, iar unicitatea s-ar sparge. Un loc, ca gardul
    sa poata asertea STRUCTURAL ca amandoua rutele il cheama."""
    if _repo.select_public_9(cur, email, exclude_user_id):
        from core.mesaje import EMAIL_OCUPAT
        # [drepturi_rol 04.10.2026] „autentifică-te” nu i se spune celui care își schimbă adresa: e deja autentificat
        raise _erori.CerereGresita({"mesaj": EMAIL_OCUPAT % email, "erori_campuri": [{"camp": "email", "mesaj": EMAIL_OCUPAT % email}]})


#: [lotul 10, C73 / U3] cheia unică a adresei de autentificare (`public.users`), una pe toate cabinetele
CHEIE_EMAIL = ("users_email_key",)


def _refuz_email_la_cursa(rol_dorit, email, pentru, camp, clasa=None):
    """[lotul 10, C73 / U3] `refuz` pentru `chei_unice.refuza_dublura(cur, CHEIE_EMAIL, …)` la scrierea adresei unui cont: o cerere
    simultană a luat adresa între verificarea prealabilă și scriere, iar baza a refuzat-o pe `users_email_key` (înainte: 500). Refuzul
    e ACELAȘI text ca al verificării (`_refuz_email_ocupat`), citit din contul scris între timp — după `ROLLBACK TO SAVEPOINT`
    tranzacția îl vede; când verificarea l-ar fi lăsat să treacă (clientul inactiv al reactivării, `rol_dorit=None` la schimbarea
    adresei), textul general „adresa e folosită de alt cont”. Schema `public` e a tuturor cabinetelor: refuzul nu spune AL CUI e
    contul (nici cabinetul, nici numele), numai că adresa e luată — exact cât spunea și verificarea prealabilă."""
    def refuz(cur, _e):
        from core import repo_utilizatori as _ru
        from core.mesaje import EMAIL_OCUPAT
        m = _refuz_email_ocupat(_ru.contul_dupa_email(cur, email), rol_dorit, email, pentru) if rol_dorit else None
        return _refuz_pe_camp(m or EMAIL_OCUPAT % email, camp, clasa)
    return refuz


def _urma_portal(cur, tenant_id, actiune, detaliu, autor_id):
    """[R62 (3), 26.08.2026] Urma pe care o vede CABINETUL.

    Pana azi, un client putea sa-si schimbe adresa de autentificare si sa creeze un utilizator
    SUB cabinet, fara ca acesta sa afle: niciun rand de audit, nicio notificare. Singurul email
    pleca la cel invitat. Append-only, `actiune` dintr-o lista inchisa in BAZA, `detaliu` care nu
    poate fi gol — o urma care nu spune nimic nu e o urma."""
    _repo.insert_public_4(cur, tenant_id, actiune, detaliu, autor_id)


def cu_eticheta(schema, rez):
    """[deficiența 258] Răspunsul unei operațiuni care a scris note, cu notele numite cum le arată Registrul jurnal („nr. crt. 5 din
    12.03.2026”, `eticheta_nota.in_raspuns`), ca ecranul să nu le mai numească prin id-ul intern („ciornă #24”). Se cheamă DUPĂ
    commit (conexiune nouă): numărul curent e al notei scrise. Întoarce `rez`."""
    from core import eticheta_nota as _et
    with db.get_conn() as conn, conn.cursor() as cur:
        return _et.in_raspuns(cur, schema, rez)


def _cine(cur, user_id):
    """[deficiența 258] Utilizatorul din urma portalului numit prin adresa lui, nu prin id-ul intern („utilizatorului #57”)."""
    from core import repo_utilizatori as _ru
    r = _ru.emailul_contului(cur, user_id)
    return ((r["email"] if isinstance(r, dict) else r[0]) if r else None) or "un cont șters"


def _cere_acelasi_cabinet(ex, firm_id):
    """[R62 (2), 26.08.2026] Un cont de client DEZACTIVAT al altui cabinet nu se reactiveaza aici.

    Ruta refuza deja o adresa care apartine unui cont ACTIV, sau unuia care nu e `client`. Dar un
    cont de client dezactivat intra pe ramura de reactivare si se lega de firma pastrandu-si
    `accounting_firm_id`-ul vechi — care poate fi al altui cabinet. Rezultatul: un utilizator care
    apartine, dupa coloana, cabinetului A, avand acces la o firma a cabinetului B.

    Costin a cerut punctul asta PRIMUL din cele trei: *„e singura cale prin care date ale unui
    cabinet ajung la altul, iar aia nu e o chestiune de urma, e izolarea din P12."*"""
    if not ex:
        return
    al_lui = ex.get("accounting_firm_id") if isinstance(ex, dict) else None
    if al_lui is not None and firm_id is not None and al_lui != firm_id:
        raise _erori.CerereGresita(MESAJ_CLIENT_ALT_CABINET)


def _perioada_blocata(conn, schema, data_nota):
    """True daca luna notei e blocata. data_nota: date sau str ISO.

    [29.08.2026] Interogarea s-a mutat in `core/contare_facturi.luna_blocata`, fiindca de azi o
    cere si contarea automata. Doua definitii ale lui „luna e blocata" ar fi dat doua raspunsuri la
    prima divergenta (P1); aici a ramas doar apelul."""
    from core import contare_facturi as _cf
    with conn.cursor() as cur:
        return _cf.luna_blocata(cur, schema, data_nota)


def ultima_zi_a_lunii(an, luna):
    """Data notelor lunare scrise de aplicație (salarii, amortizare): ULTIMA zi a lunii.
    [lotul 07.10 pct.7, comanda Costin 06.10.2026] „Spune de unde vine data și ce temei are; dacă nu are, data e ultima zi a
    lunii.” Ziua 28 (salarii, amortizare) n-avea temei; nicio normă nu cere altă zi a lunii pentru aceste note."""
    import calendar as _cal
    from datetime import date as _d
    return _d(int(an), int(luna), _cal.monthrange(int(an), int(luna))[1])


def _cere_luna_incheiata(an, luna, ce):
    """[deficiența 216, retestul Costin 09.10.2026: „Note de salarii contate pe luni neîncheiate (F5 10/2026 ciornă, 11/2026 validată)”]
    O notă care închide o lună — salariile ei, amortizarea ei — se scrie după ce luna s-a încheiat: aceeași regulă ca închiderea
    lunii (decizia Costin 08.10.2026 pct.11, `inchidere_luna.luna_in_curs`, sursa unică). Refuzul spune ce și de când se poate."""
    from core import inchidere_luna as _il
    motiv = _il.luna_in_curs(an, luna)
    if motiv:
        raise _erori.CerereGresita("%s %02d/%d se contează după ce luna se încheie: %s" % (ce, luna, an, motiv))


def _cere_luna_deschisa(conn, schema, data):
    """[R42 (a), 25.08.2026] P15 pe o notă NOUĂ, nu doar pe una existentă.

    Decizia lui Costin: *„o notă contabilă nu e ceva emis — e o înregistrare în evidență, nu un
    artefact predat. Dar nu e nici liberă: o notă care a intrat în evidență nu se șterge, se
    stornează."* Deci nu `admin_firma`, ci verificarea de perioadă.

    `_cere_perioada_deschisa` de mai jos păzea editarea, ștergerea și validarea unei note care
    EXISTĂ. Crearea intra pe altă ușă și nu era păzită: o notă nouă datată într-o lună închisă e
    tot o modificare a perioadei închise.

    [R146, 05.09.2026] O DATĂ LIPSĂ NU MAI TRECE TĂCUT. Până azi linia era `if not data: return` —
    adică „nu știu în ce perioadă suntem" se rotunjea la „e în regulă". Consecința nu era teoretică:
    **19 rute** ajungeau apoi la `INSERT ... VALUES (corp["data"], …)` și cădeau cu `KeyError` →
    **`500`**. Contabilul citea „eroare 500" în loc să afle că lipsește data.

    Dar motivul adevărat e mai adânc decât cele 19 căderi, și e o decizie de arhitectură a lui
    Costin (05.09.2026): *„cota de TVA se validează față de perioada în care cota a fost în vigoare,
    nu față de o listă de cote acceptate. Data operațiunii decide ce cote sunt legale. Aceeași
    regulă pentru praguri și plafoane."* Dacă data decide ce e legal, **o operațiune fără dată nu
    poate fi verificată de nimic** — nici cota, nici plafonul, nici perioada închisă. Absența ei nu e
    o lipsă de informație secundară: e imposibilitatea de a ști dacă înregistrarea e legală.

    Din cele 41 de locuri care cheamă poarta asta, **35** îi dau `corp.get("data")` — un câmp pe care
    ruta îl cere oricum mai jos; celelalte 6 îi dau o dată deja stabilită."""
    if not data:
        raise _erori.DateInvalide("Data operațiunii e obligatorie: de ea depind cota de TVA "
                                 "aplicabilă, plafoanele în vigoare și perioada contabilă. "
                                 "Fără ea, înregistrarea nu se poate verifica.")
    # [31.08.2026] Data se VALIDEAZĂ înainte de a fi întrebată despre perioadă. Fără asta,
    # `_perioada_blocata` primea „10.03.2025" brut, driverul de bază ridica, iar cererea ieșea 500 —
    # o defecțiune în locul unui refuz, exact înainte ca producătorul (care are refuzul scris, cu
    # temei) să apuce să fie chemat. Poarta de perioadă era corectă; ordinea nu era.
    from core import jurnal_api as _ja
    _d, _refuz = _ja._data_valida(data)
    if _refuz:
        raise _erori.CerereGresita({"mesaj": _refuz["eroare"], "temei": _refuz.get("temei"),
                                  "erori_campuri": [{"camp": "data", "mesaj": _refuz["eroare"]}]})
    if _perioada_blocata(conn, schema, _d):
        raise _erori.Blocat(PERIOADA_INCHISA)


def _cere_admin_firma(ctx, mesaj):
    """Verificarea pe care o face `cere_rol("admin_firma")`, dar în corp — pentru cazurile în care
    rolul cerut depinde de STAREA datelor, nu de rută. Aceeași comparație, ca să nu existe două
    definiții ale lui «e administrator» (P1)."""
    if ctx["rol"] not in ("admin_firma", "superadmin"):
        raise _erori.FaraDrept(mesaj)


def _declaratie_generata(conn, tenant_id, tip, an, luna):
    """[R42 (b)] Există deja o declarație generată pentru perioada asta — în coadă sau depusă?

    Decizia lui Costin: *„o completare manuală e parte din declarație DA, după generare; NU,
    înainte. Înainte de generare e pregătire — se poate schimba fără consecință. După, declarația
    existentă nu mai corespunde datelor din care a ieșit."* Asta e P4 citit invers: documentul
    emis e fapt, deci ce l-a produs nu mai poate dispărea în tăcere."""
    from core import scadente as _sc
    try:
        perioada = _sc.scadenta(tip, an, luna=luna)
    except Exception:
        perioada = None
    with conn.cursor() as cur:
        if perioada:
            if _repo.select_public_10(cur, tenant_id, tip, perioada):
                return True
        return _repo.select_public_11(cur, tenant_id, tip, an, luna) is not None


def _cere_perioada_deschisa(conn, schema, nota_id):
    with conn.cursor() as cur:
        r = _repo.select_inregistrari(cur, schema, nota_id)
    if r and _perioada_blocata(conn, schema, r[0]):
        raise _erori.Blocat(PERIOADA_INCHISA)


def _facturi_neincheiate_in_perioada(cur, schema, an, luna):
    """[PPP1, 29.08.2026] Câte FACTURI ale perioadei sunt încă într-o stare neîncheiată.

    Poarta vedea, din 26.08, doar notele. O factură lăsată în `ciorna` sau în `de_recunoscut` e
    aceeași pierdere, pe alt obiect: documentul e acolo, dar actul care-l duce în evidență n-a fost
    făcut, iar după închidere nu se mai poate face — `contabilizeaza` și `recunoaste` cer amândouă o
    lună deschisă. **`de_recunoscut` e chiar starea introdusă azi la R91**, deci clasa n-avea cum să
    fie acoperită de verificarea scrisă acum trei zile.

    Se numără pe `data_emitere`, ca și restul porții: luna documentului, nu ziua în care cineva se
    uită la el."""
    from datetime import date as _d
    sfarsit = _d(an + (luna == 12), (luna % 12) + 1, 1)
    return _repo.select_facturi_2(cur, schema, sfarsit, _d, an, luna)[0]


def _data_ro_c(d):
    from core.pdf_util import data_ro
    return data_ro(d)


def _ciorne_in_perioada(cur, schema, an, luna):
    """Câte note NEVALIDATE are perioada. [R58] O ciornă închisă înăuntru nu se mai poate valida,
    nu se mai poate șterge, și nu apare nicăieri — Costin: *„e o cheltuială sau un venit care
    dispare fără urmă."*"""
    from datetime import date as _d
    sfarsit = _d(an + (luna == 12), (luna % 12) + 1, 1)
    return _repo.select_inregistrari_2(cur, schema, sfarsit, _d, an, luna)[0]


def _schema_cabinet_sau_404(ctx, tenant_id):
    """Rezolva schema tenantului (conexiune separata); d390.pull foloseste nume necalificate,
    deci apelantul deschide apoi db.get_conn(schema) pozitionat pe schema."""
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return schema


def _mesaj_scurt_inventar(e):
    """Pe camp incape o propozitie, nu o norma. Cauza e singura care are nevoie de mai mult de
    „cerut de norma": omul trebuie sa stie CA exista o diferenta, nu doar ca lipseste un camp."""
    # [lotul 10, deficiența 402, clasa 410] o frază întreagă (ce lipsește și ce se cere), nu un fragment
    if e.camp == "cauza":
        return "Există o diferență între valoarea contabilă și cea de inventar: scrie cauza ei."
    if e.camp == "valoare_inventar":
        return "Scrie valoarea numărată: nu se completează singură din valoarea contabilă."
    return "Completează câmpul cu o valoare validă: registrul îl cere."


def _api_schema(actx, tenant_id):
    with db.get_conn() as conn, conn.cursor() as cur:
        r = _repo.select_public_12(cur, tenant_id, actx)
    if not r:
        # [probare invalid lot 2, 03.09.2026] Spunea „firmă inexistentă" și pentru o firmă care
        # EXISTĂ, dar e a altui cabinet — aceeași afirmație falsă scoasă din `FARA_ACCES_TENANT`
        # în lotul 1. Forma de acum nu deosebește cele două stări, deci nici nu divulgă care e.
        raise _erori.Inexistent("Firma nu există sau nu e în portofoliul cabinetului căruia îi "
                                 "aparține cheia de API folosită.")
    return r[0]


def _cer_admin_cabinet(ctx):
    """Doar admin_firma (și superadmin) gestionează actorii. Întoarce id cabinet."""
    if ctx["rol"] not in ("admin_firma", "superadmin"):
        raise _erori.FaraDrept(DOAR_ADMIN_CABINET)
    return ctx["firm"]


def _permisiune_fara_baza(ctx, flag):
    """True / False când răspunsul nu cere baza (superadmin trece mereu; un flag necunoscut nu se are), altfel None."""
    if ctx.get("rol") == "superadmin":
        return True
    if flag not in ("poate_pregati", "poate_valida", "poate_depune"):
        return False
    return None


def _are_permisiune(ctx, flag):
    """True dacă userul curent are flagul (poate_valida / poate_depune).
    superadmin trece mereu. Citește direct din public.users, pe o conexiune proprie — din interiorul unei tranzacții se cheamă
    `_are_permisiune_pe` (C201)."""
    r = _permisiune_fara_baza(ctx, flag)
    if r is not None:
        return r
    with db.get_conn() as conn:
        return _are_permisiune_pe(conn, ctx, flag)


def _are_permisiune_pe(conn, ctx, flag):
    """`_are_permisiune` pe conexiunea pe care cererea o ține deja (`public.users`, calificat). [C201, lotul 13] O cerere care întreba
    permisiunea din interiorul propriei tranzacții ținea două conexiuni deodată."""
    r = _permisiune_fara_baza(ctx, flag)
    if r is not None:
        return r
    with conn.cursor() as cur:
        r = _repo.select_public_13(cur, flag, ctx)
        return bool(r and r[0])


def _perioada_an(de, pana):
    """Fallback: daca lipsesc, perioada = anul curent (01.01 - 31.12)."""
    import datetime
    an = datetime.date.today().year
    return (de or f"{an}-01-01", pana or f"{an}-12-31")


def _firme_vizibile(conn, ctx):
    """[C26, 15.10.2026] Firmele pe care le vede utilizatorul într-o listă a CABINETULUI (consolidarea, coada de validare): None = toate
    ale cabinetului (administratorul); pentru un asistent (`angajat`) mulțimea id-urilor ALOCATE lui (`user_tenants`, aceeași sursă ca
    portofoliul — `auth_api.tenantii_userului`). Deficiența C26: consolidarea îi arăta asistentului toate firmele cabinetului."""
    if ctx.get("rol") != "angajat":
        return None
    return {t["id"] for t in auth_api.tenantii_userului(conn, ctx["uid"], doar_active=False)}


def _firma_vizibila(conn, ctx, tenant_id):
    """[C26] Aceeași regulă, pe o singură firmă (un element din coadă): administratorul — orice firmă a cabinetului; asistentul — numai
    una alocată lui."""
    vizibile = _firme_vizibile(conn, ctx)
    return vizibile is None or tenant_id in vizibile


def _rip_ctx(conn, ctx, tenant_id):
    schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return schema


# ============================================================================================
# [P7 · valul use-case, lotul 2, 13.09.2026] Ultimii helperi si constantele de modul pe care 46
# de rute le cereau din `main.py`. Mutate VERBATIM; `HTTPException` tradus in `_erori`, cu acelasi
# mesaj. In `main.py` a ramas un invelis cu aceeasi semnatura pentru fiecare functie, iar
# constantele se importa inapoi de aici — o singura definitie, si acelasi OBIECT pentru cele
# mutabile (`_TENANT_TEMPLATE` se rescrie prin `pune_sablon_tenant`; `_magic_rate` a plecat la
# E1, in `public.cereri_ritm`, fiindca numararea trebuia sa fie una singura pe doua procese).
# ============================================================================================



STARE_CIORNA = "ciorna"


_APP_PORNIT_LA = __import__("time").time()


_APP_URL = "https://iconta.eu"


_EVENIMENTE_PUBLICE = frozenset((
    "vizita_landing", "modal_functionalitati", "deschide_preturi", "intra_in_cont", "vizita_ghid"))


_LOG_VERDICT = _logging.getLogger("iconta.verdict")


_SURSE_Z = _raport_z.SURSE


_email_valid = _common.email_valid



def _acces_pentru_activare(conn, rol, firm, tenant_id):
    """[R83/JJ1, 28.08.2026] Poarta rutei de ACTIVARE — scrisă **local**, nu în funcția comună.

    DE CE EXISTĂ. `auth_api.schema_tenant` cere `activ = true` pe **toate trei** ramurile de rol.
    E corect pentru orice rută care lucrează *în* firmă — o firmă scoasă din portofoliul de lucru
    n-are de ce să răspundă la cereri de conținut. Dar ruta de activare e **singura** al cărei act
    are sens tocmai pe o firmă **inactivă**: reactivarea. Cu poarta comună, ea răspundea 404
    întotdeauna, deci **reactivarea nu se putea face niciodată** (R83, probat pe 28.08.2026).

    DE CE AICI ȘI NU ÎN `schema_tenant`. Decizia lui Costin — varianta **(a)**: *„restul rutelor
    rămân neatinse — nicio semnătură comună nu se schimbă, izolarea rămâne exact cum era."*
    Un parametru `si_inactive=` pe funcția comună ar fi reparat clasa, dar ar fi atins o semnătură
    folosită în **154** de rute, fiecare cu propriul risc *(numărate pe AST înainte de reparație;
    după ea sunt 153 — ruta asta a ieșit din mulțime)*. Excepția e locală, deci și riscul e.

    CE PĂSTREAZĂ NEATINS: **regula de rol**, identică cu a funcției comune —
      * `superadmin` ajunge doar la firme **fără cabinet** (GDPR: nu vede conținutul clienților);
      * oricine altcineva ajunge doar la firmele **cabinetului lui**.
    Singura diferență față de `schema_tenant` e `activ`, și e diferența cerută.

    CE NU FACE: nu întoarce schema și nu dă acces la **conținut**. Întoarce un `bool` — dreptul de a
    comuta un rând din `public.tenants`. Cine vrea conținutul firmei trece tot prin poarta comună.

    Refuzul e **același mesaj** ca al porții comune, deliberat: „inexistent" și „fără acces" nu se
    despart, ca să nu se poată afla din afară ce firme există.
    """
    with conn.cursor() as cur:
        r = _repo.select_public_3(cur, tenant_id)
    if not r:
        return False
    cabinet = r[0]
    if rol == "superadmin":
        return cabinet is None
    return cabinet is not None and cabinet == firm


def _flag_constatare(stare, eticheta, mesaj, temei, an, luna, remediu=None):
    # [verdict_colapsat] constatare STRUCTURATA (dot + mesaj + temei + remediu), randata identic cu D390/TVA
    # in control.js. `eticheta` = label scurt (sumar de lista + dedup fata de «Declaratie vs contabilitate»).
    # [P8, 21.08.2026] Constatarea E o afirmatie, imbracata pentru ecran - ca in control_incrucisat.
    # Felul se alege dupa STARE, fiindca asta E ce afirma: verde = am verificat si tine (fapt);
    # rosu = doua surse nu pot fi amandoua adevarate (contradictie); gri = nu pot spune (necunoastere).

    _txt = mesaj or eticheta
    if stare == "gri":
        _dom = ("%04d-%02d" % (an, luna)) if (an and luna) else (str(an) if an else None)
        _a = _af.afirmatie("necunoastere", eticheta, _txt, domeniu_de=_dom, domeniu_pana=_dom)
    elif stare == "rosu":
        _a = _af.afirmatie("contradictie", eticheta, _txt,
                           sursele="evidența contabilă a firmei; verificarea „%s”" % eticheta)
    else:
        _a = _af.afirmatie("fapt", eticheta, _txt, an=an, luna=luna,
                           temei_completitudine=temei or "verificarea „%s” a rulat pe datele lunii"
                                                         % eticheta)
    # Campurile se pun UNUL CATE UNUL: un `{... "mesaj": ...}` aici ar fi numarat de
    # `core/scan_afirmatii` drept inca o afirmatie netipata, iar CONSTRUCTORUL afirmatiilor ar aparea
    # pe vecie in clichet ca datorie. Nu e cosmetica - chiar exista un singur dictionar, imbogatit.
    _a["stare"] = stare
    _a["eticheta"] = eticheta
    _a["mesaj"] = _txt
    _a["temei"] = temei or ""
    _a["remediu"] = remediu
    return _a


def _constatare_esuata(eticheta, nume, e, an, luna):
    """Constatare GRI pentru un verificator care CRAPA (nu 'nimic de raportat' - e 'nu am putut verifica').
    Excepția înghițită face firma să pară mai curată decât e (minciună prin omisiune). GRI nu escaladeaza
    pastila_firma (rezistenta se pastreaza - un esec izolat nu doboara semaforul), dar il anunta pe CONTABIL,
    care decide. Doua straturi: GRI = principal (il vede contabilul); log = secundar (sa se vada daca pica
    SISTEMATIC). Vezi DECIZII 23.07. Intoarce constatarea (apelantul o pune unde e vizibila)."""
    _LOG_VERDICT.warning("verificator esuat pe cale de verdict: %s -> gri (%r)", nume, e)
    return _flag_constatare("gri", eticheta, "Nu s-a putut verifica %s." % nume,
        "Verificarea a eșuat (%s). Semnul gri înseamnă „nu s-a putut verifica”, nu „totul e în regulă”: o constatare reală "
        "poate lipsi. Reîncarcă pagina; dacă se repetă, semnalează." % _perioada.text_exceptie(e).rstrip("."), an, luna)


def _platitor_tva_tert(cui, tara="RO", adresa=None):
    """[comanda Costin 05.10.2026 pct.5] Beneficiarul român e plătitor de TVA? Din ANAF (PlatitorTvaRest v9), ÎNAINTE de orice
    tranzacție (apel extern, termen 20 s). True/False dacă ANAF îl găsește; None dacă nu se poate ști (ANAF jos, CUI negăsit,
    beneficiar străin) — atunci factura poartă codul așa cum a fost scris, fără prefix ghicit (CF art.318 alin.(1)).

    [C61, 19.10.2026] Faptele clientului român dintr-un SINGUR apel ANAF: dacă `adresa` e un dict, primește din același răspuns
    `localitate` și `judet` (domiciliul fiscal, `anaf_api.valideaza_cui`) — numai când ANAF le dă; altfel rămâne neatins. Întoarcerea
    rămâne cea de mai sus, pentru apelanții de azi; iar neutralizarea din teste (core/conftest.py, `_fara_anaf_la_emitere`) acoperă
    astfel și adresa — niciun test nu ajunge la ANAF real pe drumul ei. Temei: CF art.319 alin.(20) lit.f („denumirea/numele și adresa
    beneficiarului”); în e-Factura, eFactura regula BR-RO-110 (BT-54 codificat ISO 3166-2:RO când BT-55 = RO)."""
    if (tara or "RO").upper() != "RO" or not cui:
        return None
    try:
        r = anaf_api.valideaza_cui([cui])
    except Exception as e:   # noqa: BLE001 — ANAF indisponibil nu oprește emiterea
        _obs.esec_secundar("platitor TVA beneficiar la emitere", e)
        return None
    if not (r and r[0].get("gasit")):
        return None
    if adresa is not None:
        adresa.update({k: r[0][k] for k in ("localitate", "judet") if (r[0].get(k) or "").strip()})
    return bool(r[0]["platitor_tva"])


def _intreaba_modelul(schema, linii, *, document_ai=None):
    """[R193, comanda Costin 10.10.2026 pct.2, verbatim: „R193: da, cele 10 căi care cer un răspuns AI ținând o conexiune la bază se
    mută înaintea conexiunii.”] Întrebarea către model pentru liniile unei facturi, ÎNAINTEA tranzacției de emitere — ca
    `_preincalzeste_cursul` pentru BNR. Faza 1, tranzacție scurtă: statutul de plătitor și ce linii cer răspunsul
    (`facturi_api.intrebari_model`). Apoi întrebarea, cu pool-ul liber (`cote_tva.intreaba`, termen `ai_client.TERMEN_SECUNDE`).
    Tranzacția de emitere recitește plătitorul; răspunsurile sunt cheiate pe el, deci unul dat pe altă premisă nu se folosește."""
    from core import cote_tva, facturi_api
    with db.get_conn(schema) as conn:
        platitor = _platitor_tva_firma(conn)
        de_intrebat = facturi_api.intrebari_model(conn, linii, platitor)
    from core import consum_ai
    with consum_ai.lucrare(schema, "factura", document=document_ai):
        return cote_tva.intreaba(de_intrebat, platitor)


def _preincalzeste_cursul(moneda, data_emitere):
    """[P5 val 3, 11.09.2026] Aduce cursul BNR ÎNAINTE de orice tranzacție.

    `curs_bnr.curs_pentru` nu mai descarcă: decide pe cache. Descărcarea (până la 3×10 s) trebuie
    deci să se fi făcut înainte, cu pool-ul liber. Un singur loc, ca să nu ajungă șapte rute să
    repete aceeași secvență — și ca garda să aibă ce număra.

    Tăcută la intrări invalide: refuzul lor vine de la validarea rutei, ca și până acum.
    """
    from datetime import date as _d
    from core import uc_curs_bnr as _uc_cb
    if not moneda or str(moneda).upper() == "RON" or not data_emitere:
        return
    try:
        zi = data_emitere if isinstance(data_emitere, _d) else _d.fromisoformat(str(data_emitere))
        _uc_cb.asigura_cursul(str(moneda), zi)
    except Exception:      # noqa: BLE001 — pre-încălzirea nu poate strica o cerere
        pass


def _coada_info(conn, coada_id):
    with conn.cursor() as cur:
        r = _repo.select_public_5(cur, coada_id)
    if not r:
        return None
    return {"tip": r[0], "perioada": r[1], "creat_de_id": r[2], "cabinet_id": r[3], "fel": r[4], "payload": r[5],
            "tenant_id": r[6]}


def _notifica_clientii(conn, tenant_id, tip, text, email_direct=None):
    """[deficiența 320] Clienții din portal ai firmei primesc notificarea `tip` (clopoțelul + canalul ales, după bifele lor). Întoarce
    True dacă emailul direct de până acum către `email_direct` (adresa firmei) NU mai trebuie trimis: adresa e a unui client care și-a
    salvat alegerile din Notificări — atunci decid bifele lui (altfel ar primi de două ori, sau ar primi ce a debifat). Un client care
    încă nu și-a ales notificările primește emailul ca până acum."""
    from core import repo_inceput as _ri
    with conn.cursor() as cur:
        clienti = _ri.clientii_firmei(cur, tenant_id)
    for uid, _email, _salvate in clienti:
        _notif.adauga(conn, uid, tip, text)
    return bool(email_direct) and any(e == email_direct.strip().lower() and salvate for _u, e, salvate in clienti)


def _notif_pregatitor(conn, coada_id, tip_eveniment, motiv=None):
    info = _coada_info(conn, coada_id)
    if not info or not info["creat_de_id"]:
        return
    tip = (info["tip"] or "").upper()
    per = info["perioada"] or ""
    if info.get("fel") == "nota":
        # [validare_note] nota se numește prin eticheta ei, nu prin „declarația NOTA (nota-123)”
        from core import coada_api as _coada
        et = _coada.eticheta_element("nota", info["tip"], per, info.get("payload"))
        txt = {"respinsa": "%s a fost respinsă.%s" % (et, (" Motiv: " + motiv) if motiv else ""),
               "aprobata": "%s a fost validată." % et}.get(tip_eveniment, "Actualizare: %s." % et)
        # [lotul 07.10 pct.8 + 12] cine a pregătit nota n-are „De validat”: legătura duce la Registrul jurnal al firmei, la notă
        _pl = info.get("payload") or {}
        _nid = int(_pl.get("inregistrare_id") or 0)
        _link = _link_element(coada_id)
        if info.get("tenant_id") and _nid:
            _link = "jurnal:%d:%d" % (int(info["tenant_id"]), _nid)
            if _pl.get("_an") and _pl.get("_luna"):
                _link += ":%d:%d" % (int(_pl["_an"]), int(_pl["_luna"]))   # luna notei: Registrul jurnal se deschide acolo
        _notif.adauga(conn, info["creat_de_id"], tip_eveniment, _cu_firma(conn, info.get("tenant_id"), txt), link=_link)
        return
    # [17.10.2026, 7.2: 299 + 317, clasa] perioada DECLARATĂ (10/2026), nu termenul; și cu diacritice
    _pl = info.get("payload") or {}
    if _pl.get("_an"):
        from core.uc_coada import perioada_text as _pt
        per = _pt(_pl.get("_an"), _pl.get("_luna"), _pl.get("_trim"))
    if tip_eveniment == "respinsa":
        txt = "Declarația %s (%s) a fost respinsă." % (tip, per)
        if motiv:
            txt += " Motiv: " + motiv
    elif tip_eveniment == "aprobata":
        txt = "Declarația %s (%s) a fost aprobată." % (tip, per)
    elif tip_eveniment == "depusa":
        txt = "Declarația %s (%s) a fost depusă la ANAF." % (tip, per)
    else:
        txt = "Actualizare: declarația %s (%s)." % (tip, per)
    _notif.adauga(conn, info["creat_de_id"], tip_eveniment, _cu_firma(conn, info.get("tenant_id"), txt),
                  link=_link_element(coada_id))   # [08.10 pct.4] cu elementul


def _interval_cerut(valoare, nume, minim, maxim, unitate):
    """[R150, 05.09.2026] O valoare in afara intervalului se REFUZA, cu numele campului si limitele.

    Pana azi cele trei rute de mai jos faceau `min(max(v, jos), sus)` — adica inlocuiau tacut o
    valoare imposibila cu una convenabila. Masurat, apasand: `?ore=-5` intorcea `200` cu istoricul
    ultimei ore, iar `?ore=99999` intorcea 168 de ore. Omul care a cerut 99999 crede ca se uita la
    99999. *O coercitie tacita nu e o protectie, e o afirmatie falsa despre ce s-a cerut.*

    `admin_analytics` era cazul cel mai bland — el ISI ECHIVALA valoarea folosita in raspuns
    (`{"zile": 1}`), deci se putea vedea. Celelalte doua, nu. Se trateaza la fel toate trei: o
    intrare imposibila primeste un refuz care spune intervalul.
    """
    try:
        v = int(valoare)
    except (TypeError, ValueError):
        raise _erori.DateInvalide("%s trebuie să fie un număr întreg de %s. S-a primit %r."
                            % (nume, unitate, valoare))
    if v < minim or v > maxim:
        raise _erori.DateInvalide("%s se cere între %d și %s. S-a primit %d."
                            % (nume, minim, _common.cate(maxim, unitate, unitate), v))
    return v


def _cere_z_unic(cur, schema, numar):
    """[R61, 26.08.2026] Un raport Z e unic pe casa de marcat si pe zi — deci pe NUI + numar.

    Decizia lui Costin: *„raportul Z e un document al casei de marcat, unic pe zi si pe aparat.
    Doua rapoarte Z pe aceeasi data nu exista in realitate, deci nici in evidenta."* Varianta (a)
    din R61: a doua nota se REFUZA, nu se accepta cu stornare — un duplicat nu e o corectie, e o
    greseala de operare.

    Cauta in AMANDOUA sursele. Cheia e aceeasi la ruta tastata si la import, deci un raport deja
    importat nu mai poate fi tastat a doua oara, si invers — altfel poarta ar fi tinut doar
    jumatate din drum."""
    r = _repo.select_2(cur, schema, numar, _SURSE_Z)
    if not r:
        return
    iid, data_ex, sursa = (r["id"], r["data"], r["sursa"]) if isinstance(r, dict) else r
    from core import eticheta_nota as _et
    from core import pdf_util as _pu
    raise _erori.Conflict(MESAJ_Z_DUPLICAT % {
        "numar": numar, "data": _pu.data_ro(data_ex), "nota": _et.nota(cur, schema, iid),
        "cum": "importată din fișier AMEF" if sursa == "amef" else "tastată"})


def _cere_an_luna(corp):
    """(an, luna) din corp, sau 422. Nu KeyError -> 500: o cerere incompleta e o cerere gresita, nu
    o defectiune a serverului, iar 500 spune mai mult decat trebuie despre ruta."""
    try:
        an, luna = int((corp or {})["an"]), int((corp or {})["luna"])
    except (KeyError, TypeError, ValueError):
        raise _erori.DateInvalide("lipsesc an și luna")
    if not (1 <= luna <= 12):
        raise _erori.DateInvalide("luna trebuie să fie între 1 și 12")
    return an, luna


def _verifica_documente_pozate(schema):  # verif_doc_pozate_v1
    """Documente pozate de clienti blocate in flux: necontate >3 zile sau note ciorna casa >3 zile."""
    with db.get_conn() as conn, conn.cursor() as cur:
        bonuri_vechi = _repo.select_bonuri(cur, schema)[0]
        ciorne = _repo.select_casa_operatiuni(cur, schema)[0]
    return {"ok": bonuri_vechi == 0 and ciorne == 0,
            "bonuri_neverificate": bonuri_vechi, "ciorne_casa": ciorne}


def _tva_balanta_sau_nu_se_aplica(schema, bal):
    """[deficiența 211, retestul Costin 09.10: „Control fiscal, firmă neplătitoare de TVA: «TVA vs sold balanță» cu bulină verde; trebuie
    «nu se aplică»”] Coerența brută 4427/4426 are subiect numai la plătitorul de TVA — ca D300 față de contabilitate (Retest 2 pct.9,
    `control_incrucisat.verifica_tva`). Neplătitorul primește „nu se aplică”, spus, nu un verde fără subiect."""
    from core import repo_contabilitate, verificatoare as _vf
    with db.get_conn(schema) as conn:
        with conn.cursor() as cur:
            r = repo_contabilitate.profil_tva(cur)
        conn.rollback()
    if r is not None and r[0] is False:
        return {"nu_se_aplica": "TVA față de soldul balanței: nu se aplică — firma nu e plătitoare de TVA."}
    return _vf.coerenta_tva(bal.get("4427", {}).get("credit", 0), bal.get("4426", {}).get("debit", 0))


def _tva_cu_perioada(tva, tva_incr, an, luna):
    """[694.1 c, comanda 14.3] „«Coerență TVA (balanță): TVA vs sold balanță de plată 945,00 lei» verde, în timp ce D300 T3/2026 dă 1.050,00 de plată —
    fiecare cifră își spune perioada, iar o neconcordanță nu e verde.” Soldul din balanță poartă data lui (`la_data`, sfârșitul lunii verificate), iar
    dacă decontul D300 al perioadei confruntate declară alt rezultat (de plată / de recuperat), verdictul nu mai e verde: `nepotrivire` numește perioada
    decontului și cifra lui. Fără decont comparabil (nedepus, gri), nimic de adăugat. Modifică `tva` pe loc."""
    import calendar as _cal
    if not isinstance(tva, dict) or tva.get("nu_se_aplica"):
        return
    tva["la_data"] = "%04d-%02d-%02d" % (an, luna, _cal.monthrange(an, luna)[1])
    if not isinstance(tva_incr, dict):
        return
    from decimal import Decimal as _D
    for c in tva_incr.get("constatari") or []:
        et = str(c.get("eticheta") or "")
        decl = c.get("declarat")
        if decl is None or not et.startswith(("TVA de plată", "TVA de recuperat")):
            continue
        rez = "de_plata" if et.startswith("TVA de plată") else "de_recuperat"
        if _D(str(decl or 0)) == 0 and rez != tva.get("rezultat"):
            continue
        if rez == tva.get("rezultat") and abs(_D(str(decl)) - _D(str(tva.get("suma") or 0))) <= _D("0.01"):
            continue
        if _D(str(decl or 0)) != 0:
            tva["nepotrivire"] = {"perioada": tva_incr.get("perioada"), "rezultat": rez, "declarat": str(decl)}
            return


def _balanta_lunii(schema, an, luna):
    """(balanța, notele) la sfârșitul lunii (an, luna): conturile cu rulaje și solduri din notele validate până la prima zi a lunii următoare + soldurile inițiale."""
    from core import verificatoare as _vf
    from datetime import date as _date
    sfarsit = _date(an + (luna == 12), (luna % 12) + 1, 1)
    with db.get_conn() as conn, conn.cursor() as cur:
        note = [{"debit": r[0], "credit": r[1], "suma": r[2]} for r in _repo.select_inregistrari_linii(cur, schema, sfarsit)]
        si = {r[0]: r[1] for r in _repo.select_solduri_initiale(cur, schema)}
    return _vf.balanta(note, si), note


#: [17.5-K59, AC450] conturile reconcilierii TVA: de plată, de recuperat, deductibilă, colectată, neexigibilă
CONTURI_RECONCILIERE_TVA = ("4423", "4424", "4426", "4427", "4428")


def reconciliere_tva(schema, an, luna):
    """[17.5-K59, AC450] Reconcilierea TVA a lunii, din documente: pe fiecare cont din `CONTURI_RECONCILIERE_TVA`, soldul la începutul lunii
    (solduri inițiale + note validate), rulajul lunii din notele validate, soldul la sfârșitul lunii și notele-sursă; ciornele lunii separat,
    numărate, fără să schimbe soldul. Fiecare cifră spune ce măsoară (sold cumulat la o dată sau rulajul lunii; note validate sau ciorne).
    Rest neexplicat = sold final − (sold inițial + debit − credit), calculat, nu presupus: 0,00 când toate notele se regăsesc."""
    from datetime import date as _date
    from decimal import Decimal as _D
    from core import repo_contabilitate as _rc
    inceput = _date(an, luna, 1)
    sfarsit = _date(an + (luna == 12), (luna % 12) + 1, 1)
    with db.get_conn() as conn, conn.cursor() as cur:
        si = _rc.solduri_conturi_inainte(cur, schema, CONTURI_RECONCILIERE_TVA, inceput)
        linii = _rc.miscari_conturi_luna(cur, schema, CONTURI_RECONCILIERE_TVA, inceput, sfarsit)
        si_urm = _rc.solduri_conturi_inainte(cur, schema, CONTURI_RECONCILIERE_TVA, sfarsit)
    conturi = []
    for cont in CONTURI_RECONCILIERE_TVA:
        d = c = cd = cc = _D("0")
        note, ciorne = [], set()
        for nid, data, numar, descr, status, deb, cred, suma in linii:
            pe_debit, pe_credit = deb.split(".")[0] == cont, cred.split(".")[0] == cont
            if not (pe_debit or pe_credit):
                continue
            if status != "validata":
                ciorne.add(nid)
                cd += suma if pe_debit else 0
                cc += suma if pe_credit else 0
                continue
            d += suma if pe_debit else 0
            c += suma if pe_credit else 0
            note.append({"nota_id": nid, "data": data.isoformat(), "numar": numar, "descriere": descr,
                         "sens": "debit" if pe_debit else "credit", "contrapartida": cred if pe_debit else deb, "suma": str(suma)})
        initial = _D(str(si.get(cont) or 0))
        final = _D(str(si_urm.get(cont) or 0))
        if not (initial or final or d or c or ciorne):
            continue
        conturi.append({"cont": cont, "sold_initial": str(initial), "debit": str(d), "credit": str(c), "sold_final": str(final),
                        "rest_neexplicat": str(final - (initial + d - c)), "note": note,
                        "ciorne": {"note": len(ciorne), "debit": str(cd), "credit": str(cc)}})
    return {"an": an, "luna": luna, "inceput": inceput.isoformat(), "sfarsit": _date.fromordinal(sfarsit.toordinal() - 1).isoformat(), "conturi": conturi}


def _numar_note_luna(schema, an, luna):
    """[17.5-X, 602.1 / 781] Numărul notelor lunii (an, luna), în toate stările: ACEEAȘI citire ca Registrul jurnal (`repo_contabilitate.jurnal_pe_an`, o notă o dată,
    oricâte linii ar avea), deci antetul Verificărilor și al Registrului spun același număr («Luna LL/AAAA · N de note»). Înainte: `len(note)` = liniile de notă
    cumulate până la sfârșitul lunii (134 pe snapshot, față de 84 note)."""
    from core import repo_contabilitate
    with db.get_conn() as conn, conn.cursor() as cur:
        return len({r[0] for r in repo_contabilitate.jurnal_pe_an(cur, schema, "%04d-01-01" % an, "%04d-%02d-01" % (an, luna))})


def _verificari_contabile(schema, an, luna, confruntare=None):
    """Verificările contabile ale lunii (an, luna). `confruntare` = (an, luna) pe care rulează punțile declarație–contabilitate
    (D300 / D112 / D390 / cota TVA); implicit aceeași lună. [deficiența 484] Control fiscal o dă pe cea din
    `control_fiscal_api.luna_confruntata` — luna încheiată, a cărei declarație e datorată —, nu luna în curs."""
    from core import verificatoare as _vf
    bal, note = _balanta_lunii(schema, an, luna)
    # [R33 varianta b'', 26.08.2026] ECHILIBRUL E UN VERDICT COMPUS DIN DOUA VERIFICARI.
    # Pana azi aici rula doar `verifica_balanta`, iar `core/echilibru_perioada` -- scris, testat,
    # cu garda proprie -- nu era chemat de nimeni. Se credea ca e "a doua implementare a aceleiasi
    # verificari"; masurat pe aceleasi date (25.08.2026), modurile de esec sunt DISJUNCTE:
    #   echilibru_perioada -> linia cu o parte lipsa (NULL, gol sau numai spatii) si orfanul;
    #   verifica_balanta   -> soldurile initiale care nu se inchid.
    # Fiecare o rateaza pe cealalta, deci a alege una ar fi STERS o verificare (CONFORMITATE R33).
    # Cele doua se compun intr-un SINGUR verdict `echilibru` -- contabilul nu trebuie sa stie ca
    # sunt doua module -- iar compunerea se face LA CONSTRUCTIE, in verdict_echilibru (pur).
    # LIMITA DECLARATA: felia de ledger e LUNA curenta si doar notele `validata` (domeniul
    # modulului); o ciorna cu contul rupt se vede abia dupa validare, cand devine evidenta.
    from core import echilibru_perioada as _ep
    try:
        with db.get_conn() as _cl:
            _ledger = _ep.echilibru_perioada_db(_cl, schema, an, luna)
    except Exception as _e:
        # verificare RUPTA, nu date curate: verdict_echilibru o trece la `neverificat`, deci
        # verdele nu se poate afirma peste ea (P6).
        _ledger = {"eroare": "%s: %s" % (type(_e).__name__, _e)}
    # [control_incrucisat_v1 + F163_ui] punti declaratie <-> contabilitate/evidenta (D-vs-contabilitate):
    #   D300 vs 4427/4426 · D112 (salarii) vs 444/4315/4316/436 · D390 (bunuri IC) vs evidenta validata.
    # Motoare SEPARATE (core/control_incrucisat), doar EXPUSE aici - aceeasi anatomie (trei stari + temei +
    # remediu). NU se atinge engine-ul. Fiecare pe conexiune proprie pe schema; esec izolat -> gri cu cauza
    # (gri e informatie, nu absenta - filozofia control_incrucisat), nu doboara ceilalti verificatori.
    from core import control_incrucisat as _ci
    an_c, luna_c = confruntare or (an, luna)

    def _incrucisat(fn, eticheta):
        try:
            with db.get_conn(schema) as _c:
                _r = fn(_c, schema, an_c, luna_c)
            # [lotul 14, 694] fiecare comparație își arată perioada: TVA și D390 pe perioada fiscală completă (T3/2026), celelalte pe lună
            if isinstance(_r, dict):
                _r.setdefault("perioada", "%02d/%d" % (_r.get("luna") or luna_c, _r.get("an") or an_c))
            return _r
        except Exception as _e:
            # [P8] VERIFICARE RUPTA: motorul a crapat, nu datele lipsesc. Pe ecran ramane gri, in
            # date se DEOSEBESTE - cine numara „cate nu pot fi verificate" nu mai inghite si rupturile.
            # Starea intra la CONSTRUCTIE, nu prin atribuire dupa: `_c["stare"] = "gri"` e prins de
            # verificator (VERDICT_COLAPSAT, stare-literal), si pe drept - un verdict carpit dupa
            # constructie are doua surse. A doua oara azi cand fac asta.
            _c = dict(_af.afirmatie("verificare_rupta", eticheta,
                                    "Nu se poate verifica %s: %s" % (eticheta, _perioada.text_exceptie(_e)),
                                    eroare="%s: %s" % (type(_e).__name__, _e)),
                      stare="gri", eticheta=eticheta, temei="Verificarea nu a rulat.",
                      remediu={"fel": "investigatie", "cauza": "Eroare la verificare.",
                               "actiune": "Reîncearcă; dacă persistă, verifică datele firmei.",
                               "facturi": []})
            _c["mesaj"] = _c["motiv"]
            return {"an": an_c, "luna": luna_c, "perioada": "%02d/%d" % (luna_c, an_c), "stare": "gri", "constatari": [_c],
                    "limita": "Verificarea %s nu a rulat: %s" % (eticheta, _perioada.text_exceptie(_e))}
    tva_incr = _incrucisat(_ci.verifica_tva, "TVA")
    # [15.1-E3, 734] REGULA: nicio verificare nu se raportează la o dată din viitor. Coerența TVA din balanță se judecă la sfârșitul ULTIMEI LUNI ÎNCHEIATE (cea a
    # confruntării, `control_fiscal_api.luna_confruntata`), nu la sfârșitul lunii în curs („TVA vs sold balanță la 30.11.2026” când azi e 02.11.2026): soldul e cel al lunii
    # încheiate, iar data din text e ultima ei zi.
    _bal_tva = bal if (an_c, luna_c) == (an, luna) else _balanta_lunii(schema, an_c, luna_c)[0]
    _tva_bal = _tva_balanta_sau_nu_se_aplica(schema, _bal_tva)
    _tva_cu_perioada(_tva_bal, tva_incr, an_c, luna_c)   # [694.1 c, comanda 14.3]
    if isinstance(_tva_bal, dict) and not _tva_bal.get("nu_se_aplica"):
        # [17.5-K59, AC450] rândul TVA își arată reconcilierea lunii ferestrei: soldurile, rulajele și notele-sursă ale conturilor TVA
        _tva_bal["reconciliere"] = reconciliere_tva(schema, an, luna)
    d112_incr = _incrucisat(_ci.verifica_d112, "salarii (D112)")
    d390_incr = _incrucisat(_ci.verifica_d390, "operatiuni intracomunitare (D390)")
    # [F184] conformitate cota TVA facturi emise vs cota standard pe perioada (value-aware, NU decl-vs-contab)
    cota_tva_incr = _incrucisat(_ci.verifica_cota_tva, "cotă TVA facturi emise")
    # [17.5-N, AC058] contorul antetului Verificărilor: NOTELE validate ale lunii (fără ciorne), nu toate notele (`note`, rămasă în răspuns)
    with db.get_conn() as _cn, _cn.cursor() as _cu:
        _note_luna = _repo.numara_note_validate_luna(_cu, schema, an, luna)
    rezultat = {
        "tva_incrucisat": tva_incr,
        "d112_incrucisat": d112_incr,
        "d390_incrucisat": d390_incr,
        "cota_tva_conformitate": cota_tva_incr,
        "echilibru": _ep.verdict_echilibru(_ledger, _vf.verifica_balanta(bal),
                                           "%04d-%02d" % (an, luna)),
        "trezorerie": _vf.verifica_trezorerie(bal),
        "tva": _tva_bal,
        "note": _numar_note_luna(schema, an, luna),
        "note_luna": _note_luna,
    }
    try:  # verif_doc_pozate_v1
        rezultat["documente_pozate"] = _verifica_documente_pozate(schema)
    except Exception as e:
        # gri, nu tacere: chiar daca azi nu e surfacat in pastila, devine corect cand cineva il surfaceaza.
        rezultat["documente_pozate"] = _constatare_esuata("Documente pozate — verificare eșuată", "documentele pozate", e, an, luna)
    # [d205_legacy_eliminat 23.07] Verificarea d205_vs_457 a fost ELIMINATA: citea suma D205 din tabela
    # d205_beneficiari care NU are niciun writer in cod -> suma_d205 era mereu 0 -> orice firma cu dividende
    # (1171->457) primea rosu fals. D205 real foloseste cont 457 din d205.py; coerenta D205-vs-457 pe FAPT
    # traieste deja in semafor (control_incrucisat.dividende_distribuite via declaratii_fapt). Vezi DECIZII 23.07.
    return rezultat


def _tenant_pentru_documente(ctx, tenant_id):  # bon_cabinet_v1
    """Client -> firma lui (ca pana acum); rolurile de cabinet -> tenant_id obligatoriu,
    cu verificarea accesului. Intoarce dict cu schema_name + id."""
    if (ctx.get("rol") or "") == "client":
        return _tenant_client(ctx, tenant_id)
    if not tenant_id:
        raise _erori.CerereGresita("Alegeți firma (necesar pentru rolurile de cabinet).")
    return {"schema_name": _schema_sau_404(ctx, tenant_id), "id": tenant_id}


def _bon_imagine_cale(schema, bon_id, n):
    import os as _os, glob as _glob
    cai = sorted(_glob.glob(_os.path.join(_common.dir_bonuri(), schema, str(int(bon_id)), "img_%d.*" % int(n))))
    return cai[0] if cai else None


def _dezabonata(email):
    """Adresa e sigur în registrul dezabonărilor? Registrul necitibil -> nu știm -> „eșuat”, nu „dezabonat”."""
    try:
        return _obs.adresa_dezabonata(email)
    except Exception:  # noqa: BLE001 — necunoscut nu e „dezabonat”; rezultatul rămâne „eșuat”
        return False


def _trimite_recomandari(emails, html, subiect):
    if not emails:
        raise _erori.CerereGresita(EMAIL_NICIUNUL_VALID)
    if len(emails) > 20:
        raise _erori.CerereGresita("Maxim 20 de emailuri odata.")
    # [R154, 05.09.2026] Masurat apasand: `{"emails": ["«»@#$%"]}` intorcea
    # `200 {"stare": "esuat"}` — adica aplicatia SPUNEA ca n-a putut trimite, dupa ce chemase
    # furnizorul de email cu un sir care nu poate fi adresa nimanui. Constanta de deasupra se
    # cheama chiar `EMAIL_NICIUNUL_VALID`, deci verificarea era promisa in registrul de mesaje
    # si nu exista in cod. Criteriul e cel din R138 (`core.common.email_valid`), imprumutat, nu
    # rescris — a doua definitie a aceluiasi lucru e inceputul unei divergente tacute.
    #
    # REFUZUL E PE TOATA LISTA, nu pe adresele rele: o trimitere partiala ar fi lasat omul cu
    # „3 trimise” si fara sa stie ca a patra n-a plecat niciodata — aceeasi coercitie tacuta ca
    # la R150. Se refuza tot, si se spune CARE adresa nu e adresa.
    rele = [e for e in emails if not _email_valid(e)]
    if rele:
        raise _erori.DateInvalide(EMAIL_INVALID_LISTA % ", ".join(rele[:5]))
    rezultate = []
    for em in emails:
        _obs.uita_motivul_esecului()
        ok = _obs.trimite_email_html(em, subiect, html, informativ=True)   # [268] recomandarea e promovare: cu dezabonare
        # [268] adresa care s-a dezabonat de la recomandări nu e un eșec: e refuzul ei, și ecranul îl spune ca atare
        if ok:
            rezultate.append({"email": em, "stare": "trimis"})
        elif _dezabonata(em):
            rezultate.append({"email": em, "stare": "dezabonat"})
        else:
            # [AC730] eșecul își poartă motivul, al acestei adrese: cel spus de transport, sau — când transportul n-a spus nimic —
            # exact atât (EMAIL_ESEC_FARA_MOTIV), fără o cauză presupusă.
            rezultate.append({"email": em, "stare": "esuat", "motiv": _obs.motiv_ultimului_esec() or EMAIL_ESEC_FARA_MOTIV})
    return rezultate


def _mesaj_recomanda_client_html(nume_firma):
    return (
        "<div style='font-family:sans-serif;font-size:15px;color:#111;max-width:540px;line-height:1.55'>"
        "<p>Bună,</p>"
        "<p>Sunt client iConta.eu și mă ține departe de bătăi de cap cu ANAF — "
        "îmi arată din timp dacă am ceva de depus sau de plătit, înainte să fie o problemă.</p>"
        "<p>M-am gândit că ți-ar prinde bine și ție.</p>"
        "<p style='margin:24px 0'><a href='https://iconta.eu' style='background:#2563eb;color:#fff;"
        "padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600'>Vezi iConta.eu</a></p>"
        "</div>"
    )


def _mesaj_promo_html(nume_cabinet):
    # [p32_mesaj] text cu diacritice, 4 atribute principale ale aplicatiei
    cine_html = _common.esc(nume_cabinet or "Un cabinet de contabilitate")   # [C39] numele cabinetului e scris de om
    _li = "margin:0 0 10px 0;padding-left:2px"
    return (
        "<!-- [p32_mesaj] -->"
        "<div style='font-family:sans-serif;font-size:15px;color:#111;max-width:540px;line-height:1.55'>"
        "<p>Bună,</p>"
        "<p>" + cine_html + " folosește <b>iConta.eu</b> și s-a gândit că ți-ar prinde bine și ție.</p>"
        "<p>iConta.eu e contabilitatea în cloud care lucrează pentru tine și echipa ta:</p>"
        "<ul style='margin:14px 0;padding-left:20px'>"
        "<li style='" + _li + "'><b>Te apără</b> &mdash; semaforul fiscal te avertizează înainte "
        "să depui ceva ce-ți aduce control.</li>"
        "<li style='" + _li + "'><b>Face munca grea</b> &mdash; citește documentele și propune "
        "contările; tu doar verifici și aprobi.</li>"
        "<li style='" + _li + "'><b>Îți conduce echipa</b> &mdash; împarți firmele pe asistenți, "
        "urmărești cine ce lucrează, cu validare în patru ochi înainte de depunere.</li>"
        "<li style='" + _li + "'><b>Adună tot</b> &mdash; contabilitate, salarizare, declarații, "
        "e-Factura și SAF-T, pe același client.</li>"
        "</ul>"
        "<p>Mai puțin timp pierdut, mai puține greșeli costisitoare.</p>"
        "<p style='margin:24px 0'><a href='" + _APP_URL + "' style='background:#2563eb;color:#fff;"
        "padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600'>Încearcă iConta.eu</a></p>"
        "</div>"
    )


def _jurnal_rez(rez):
    if rez is None:
        raise _erori.Inexistent("notă inexistentă")
    if rez.get("eroare"):
        # [31.08.2026] Refuzul poartă temeiul mai departe, pe contractul comun
        # `detail.erori_campuri`. Până azi îl turtea într-un șir: producătorul putea spune sub ce
        # normă refuză, iar ruta arunca partea aia. Interdicția 77 pe cea mai folosită cale de
        # scriere — măsurată în exercițiul de intrare din 31.08, 12 refuzuri fără niciun temei.
        if rez.get("temei"):
            # Producătorul întoarce o AFIRMAȚIE tipată (`neconformitate`); ruta o trece mai departe
            # întreagă, nu construiește un al doilea obiect din bucăți. Prima formă o reconstruia,
            # și era ea însăși o afirmație netipată — prinsă de gardul din 21.08.
            det = dict(rez)
            det["mesaj"] = rez["eroare"]
            if rez.get("camp"):
                det["erori_campuri"] = [{"camp": rez["camp"], "mesaj": rez["eroare"]}]
            raise _erori.CerereGresita(det)
        raise _erori.CerereGresita(rez["eroare"])
    return rez


def _urma_dezlegare(conn, uid, tenant_id, nota_id, factura_id, motiv):
    """URMA actului, ca FAPTĂ, nu doar ca linie de acces.

    Middleware-ul de audit scrie deja `POST <cale>` cu statusul, pentru orice mutație — dar atât:
    *că* s-a cerut ceva, nu *ce* s-a dezlegat. Aici se scrie fapta: care notă, de pe care factură,
    cu ce motiv. Se folosește ACELAȘI tabel (`public.audit_log`), cu aceeași sub-interogare pe
    `tenant_id` ca middleware-ul — R79: un rând de audit scris după o ștergere ar trimite la o firmă
    care nu mai există."""
    from core import afirmatii as _af
    # Urma e o AFIRMAȚIE TIPATĂ, nu proză într-un dicționar (P3, decizia din 21.08): `fel='fapt'`,
    # fiindcă exact asta e — un fapt petrecut, cu domeniul lui (nota și factura) și cu temeiul care
    # spune de ce e completă. Prima formă scria `{"motiv": ...}` și a fost prinsă de
    # `test_afirmatii_tipate`: o cheie de revendicare fără `fel` e chiar clasa vânată acolo.
    fapt = _af.afirmatie(
        "fapt", "DEZLEGARE_NOTA_FACTURA", motiv[:500],
        unde="nota #%s, factura #%s" % (nota_id, factura_id),
        temei_completitudine="urma se scrie în aceeași tranzacție cu dezlegarea, deci nu poate "
                             "exista dezlegare fără ea",
        nota_id=nota_id, factura_id=factura_id)
    with conn.cursor() as cur:
        _repo.insert_public_5(cur, uid, tenant_id, fapt, _json_audit)


def _refuz_import_numar(cur, schema, f):
    """[lotul 10, C73 / U2] Refuzul facturii emise din fișier al cărei număr îl poartă deja altă factură emisă (citită după savepoint)."""
    from core import chei_unice as _chei
    from core import pdf_util as _pu
    r = _repo.factura_emisa_cu_numarul(cur, schema, f["numar"])
    if not r:
        return None
    return _chei.CheieDublata(
        "Factura emisă %s din %s (către %s) nu s-a importat: numărul %s e deja pe factura emisă din %s, către %s. Două facturi emise "
        "nu pot purta același număr (%s): verifică fișierul." % (f["numar"], _pu.data_ro(f["data_emitere"]), f["tert_nume"] or "—",
                                                                f["numar"], _pu.data_ro(r[0]), r[1] or "—", _common.NUMEROTARE_SECVENTIALA),
        valoare=f["numar"])


#: [lotul 12, C161] categoria de TVA a liniei din XML (BT-151) care spune singură operațiunea, la factura EMISĂ: inversul hărții de la
#: emitere (`categorii_tva.CATEGORII[...]["ubl"]`, `efactura_send`): K = livrare intracomunitară scutită, G = export. „AE” depinde de
#: țara clientului (`_categoria_emisei_din_xml`); „E” acoperă mai multe categorii, deci nu se deduce.
_UBL_EMISA = {"K": "livrare_ic", "G": "export"}


def _categoria_emisei_din_xml(ubl, cota, tara):
    """PURĂ. [lotul 12, C161] (categoria iConta, motivul pentru care nu se poate deduce | None) pentru o linie a facturii EMISE din XML:
    categoria liniei (BT-151), cota ei și țara clientului (cod de TVA, `_tara_cumparatorului`). Aceeași regulă ca factura emisă din ecran
    (`categorii_tva.verifica_linii`): livrarea intracomunitară cere un client dintr-un alt stat membru, exportul unul din afara UE, taxarea
    inversă art.331 un client din România; „AE” către clientul din UE e prestarea cu locul în afara României (art.278 alin.(2)), cum o
    scrie emiterea (`categorii_tva.CATEGORII["serviciu_extern"]`). Ce nu se poate ști sigur -> (None, motivul), nimic ghicit."""
    from decimal import Decimal, InvalidOperation
    from core import categorii_tva as _ct
    from core.d390 import TARI_UE
    try:
        zero = Decimal(str(cota or 0)) == 0
    except (InvalidOperation, ValueError):
        zero = False
    if ubl == _ct.NEPLATITOR["ubl"]:
        return _ct.NEPLATITOR["cod"], None
    if not zero:
        return None, None   # linia taxabilă (S): fără categorie, ca la emitere
    ue = tara != "RO" and tara in TARI_UE
    cat = _UBL_EMISA.get(ubl)
    if cat == "livrare_ic" and not ue:
        return None, "categoria din fișier e livrare intracomunitară, dar clientul nu e dintr-un alt stat membru (țara %s)" % tara
    if cat == "export" and (tara == "RO" or ue):
        return None, "categoria din fișier e export, dar clientul nu e din afara Uniunii Europene (țara %s)" % tara
    if cat:
        return cat, None
    if ubl == "AE" and tara == "RO":
        return "taxare_inversa", None
    if ubl == "AE" and ue:
        return "serviciu_extern", None
    return None, ("din fișier nu se poate ști categoria de TVA a liniei cu cota 0%% (codul %s acoperă scutirea cu sau fără drept de "
                  "deducere, operațiunile în afara sferei TVA sau prestările cu locul în afara României)" % (ubl or "lipsă"))


def _tara_cumparatorului(f):
    """PURĂ. [lotul 12, C161] Țara clientului facturii emise, din adresa lui din XML (BT-55, ISO 3166-1), în codul de TVA pe care îl ține
    `facturi.tert_tara` (Grecia: ISO „GR” -> „EL”, ca `d406._ISO_TO_VAT`); None dacă XML-ul n-o are."""
    from core.d406 import _ISO_TO_VAT
    iso = (f.get("cumparator_tara") or "").strip().upper()
    return _ISO_TO_VAT.get(iso, iso) or None


def _clasificarea_emisei_din_xml(f):
    """PURĂ. [lotul 12, C161] Ce pune emiterea din ecran pe factură și nu stă în XML-ul importat ca atare: țara clientului, categoria de
    TVA a fiecărei linii, axa (bunuri / servicii) și taxarea inversă — {tert_tara, categorii, axa_ic, taxare_inversa, avertismente}.
    Axa și taxarea inversă vin din categorii, ca în `facturi_api.creeaza_factura` (`categorii_tva.axa_facturii`). Ce nu se poate deduce
    sigur rămâne gol și se NUMEȘTE în `avertismente` (text pentru contabil), nu se pune tăcut."""
    from core import categorii_tva as _ct
    numar = f.get("numar") or ""
    av = []
    tara = _tara_cumparatorului(f)
    if not tara:
        av.append("Factura emisă %s: fișierul nu spune țara clientului, deci rămâne România. Dacă clientul e din alt stat, factura nu "
                  "intră în D390 până nu se corectează." % numar)
        tara = "RO"
    categorii = []
    for i, ln in enumerate(f.get("linii") or []):
        cat, motiv = _categoria_emisei_din_xml((ln.get("categorie_tva") or "").strip().upper() or None, ln.get("cota_tva"), tara)
        if motiv:
            av.append("Factura emisă %s, linia %d („%s”): %s; linia rămâne fără categorie, iar rândul ei din D300 nu se stabilește "
                      "automat." % (numar, i + 1, ln.get("descriere") or "", motiv))
        categorii.append(cat)
    linii_cat = [{"categorie_tva": c} for c in categorii]
    try:
        axa = _ct.axa_facturii(linii_cat)
    except ValueError:
        axa = None
        av.append("Factura emisă %s are și bunuri, și servicii către clientul din altă țară: D390 ia natura operațiunii de pe document, "
                  "deci clasifică factura în D390, la „Clasificare intracomunitară”." % numar)
    else:
        if axa is None and tara != "RO":
            av.append("Factura emisă %s: din fișier nu se poate ști dacă e livrare de bunuri sau prestare de servicii; în D390 intră ca "
                      "livrare de bunuri (L). Verific-o în D390, la „Clasificare intracomunitară”." % numar)
    taxare_inversa = "taxare_inversa" in categorii
    if taxare_inversa:
        av.append("Factura emisă %s are linii cu taxare inversă (art.331): categoria produsului (codul din D394) nu se poate deduce din "
                  "fișier." % numar)
    return {"tert_tara": tara, "categorii": categorii, "axa_ic": axa, "taxare_inversa": taxare_inversa, "avertismente": av}


def _factura_din_parsat(cur, schema, f):
    """Insereaza o factura parsata (dict de la efactura_import.parseaza_xml) in facturi + linii.
    Idempotent pe (numar, tert_cui, data_emitere). Intoarce (factura_id, creat_nou): daca exista
    deja, intoarce id-ul EXISTENT + False (nu insereaza). Sursa UNICA a inserarii - folosit de
    /import-efactura (upload manual) SI de validarea four-eyes a facturilor primite (nu doua conducte).

    [lotul 12, C161] Factura EMISĂ primește și ce îi pune emiterea din ecran: țara clientului, categoria de TVA a liniilor, axa și
    taxarea inversă (`_clasificarea_emisei_din_xml`). Înainte intra cu țara „RO”, fără axă și fără categorie: o livrare / prestare
    intracomunitară importată intra în D390 ca livrare de bunuri (L). Ce nu se poate deduce sigur din XML se numește în
    `f["avertismente"]` (apelantul îl arată). TEMEI: CF art.325 alin.(1) lit.a („livrările intracomunitare scutite de taxă în condițiile
    prevăzute la art. 294 alin. (2) lit. a) și d)”) și lit.c („prestările de servicii prevăzute la art. 278 alin. (2) efectuate în
    beneficiul unor persoane impozabile nestabilite în România, dar stabilite în Uniunea Europeană”); CF art.278 alin.(2) (locul prestării
    către o persoană impozabilă e locul unde ea își are sediul); CF art.307 alin.(1) (taxa o datorează furnizorul, „cu excepția cazurilor
    pentru care beneficiarul este obligat la plata taxei conform alin. (2)-(6) și art. 331” — de unde „AE”, taxarea inversă).

    [lotul 12, C73.1, comanda Costin 12.2 pct.6] Factura PRIMITĂ: aceeași factură de furnizor (furnizor + număr, oricare ar fi data,
    `factura_primita_dublura`) deja în evidență -> refuz numit (`CheieDublata`, nimic scris), pe orice cale ar fi intrat cea dinainte (de
    mână, Operațiuni, XML, preluarea soldurilor). Singura excepție: chiar ACELAȘI document e-Factura (același XML) — se leagă de factura
    existentă (importul repetat, mesajul SPV descărcat de două ori), fără a scrie nimic a doua oară."""
    if f["directie"] == "primita":
        from decimal import Decimal as _Dz
        from core import factura_primita_dublura as _fpd, repo_facturi as _rf_d
        ex = _rf_d.primite_cu_aceeasi_cheie(cur, schema, f.get("tert_cui"), f.get("tert_nume"), f.get("serie"), f.get("numar"),
                                            negativ=_Dz(str(f.get("total") or 0)) < 0, xml=f.get("xml"))
        acelasi = [x for x in ex if x["acelasi_xml"]]
        if acelasi:
            return acelasi[0]["id"], False
        if ex:
            raise _fpd.refuz(ex, sfat=("Dacă ai primit-o din SPV, respinge-o din lista facturilor de validat, cu motivul „dublură”."
                                       if f.get("xml") else None))
    else:
        ex = _repo.select_facturi_3(cur, schema, f)
        if ex:
            return ex[0], False
    # [R91/KKK1] Starea depinde de DIRECȚIE, și nu e o subtilitate:
    #   * **primită** -> `importata`, ca până acum. Recunoașterea ei există deja și e alt act:
    #     `/facturi-primite/{id}/valideaza`, unde omul alege contul și clasifică regimul (R88).
    #   * **emisă** -> `de_recunoscut`. Documentul a fost emis în altă parte, deci sosirea lui nu e
    #     faptul economic al firmei. Nota vine din `/facturi/{id}/recunoaste`.
    # **NICIUNA nu primește notă aici** — la fel ca înainte. Ce se schimbă e că absența nu mai e o
    # scăpare declarată, ci o etapă cu act propriu.
    _stare = "de_recunoscut" if f["directie"] == "emisa" else "importata"
    # [lotul 10, C73 / U2] o factură EMISĂ din fișier cu numărul altei facturi emise (alt client sau altă dată — deci nu dublura de mai
    # sus) cădea cu 500 pe `facturi_numar_emisa_uniq` și oprea tot importul. Acum refuz numit, pe factura aceea (`CheieDublata`).
    from core import chei_unice as _chei
    with _chei.refuza_dublura(cur, ("facturi_numar_emisa_uniq",), lambda cur, e: _refuz_import_numar(cur, schema, f)):
        fid = _repo.insert_facturi(cur, schema, _stare, f)[0]
    for ln in f["linii"]:
        _repo.insert_factura_linii(cur, schema, fid, ln)
    if f["directie"] == "emisa":
        from core import repo_factura_importata as _rfi, repo_facturi as _rf
        cl = _clasificarea_emisei_din_xml(f)
        _rf.actualizeaza_clasificarea(cur, schema, ["tert_tara=%s", "axa_ic=%s", "taxare_inversa=%s"],
                                      [cl["tert_tara"], cl["axa_ic"], cl["taxare_inversa"], fid])
        _rfi.actualizeaza_categorii_linii(cur, schema, fid, cl["categorii"])
        f["avertismente"] = cl["avertismente"]
    if f.get("creditare") and f.get("factura_referita"):
        cur.execute(f"""SELECT id FROM {schema}.facturi WHERE directie=%s AND id<>%s
                        AND numar=%s AND upper(regexp_replace(coalesce(tert_cui,''),'^RO','','i'))=
                        upper(regexp_replace(%s,'^RO','','i')) AND coalesce(tert_cui,'')<>'' AND moneda=%s
                        AND data_emitere<=%s AND storno_din_id IS NULL ORDER BY id""",
                    (f["directie"],fid,f["factura_referita"],f.get("tert_cui") or "",f["moneda"],f["data_emitere"]))
        potriviri = cur.fetchall()
        if len(potriviri) == 1:
            cur.execute(f"UPDATE {schema}.facturi SET storno_din_id=%s WHERE id=%s", (potriviri[0][0],fid))
        else:
            f.setdefault("avertismente",[]).append("Referința %s din XML nu identifică o factură locală unică." % f["factura_referita"])
    return fid, True


# ============================================================================================
# [P7 · valul use-case, lotul 2] STAREA DE PORNIRE, pusa de stratul HTTP, consumata aici.
# Nu sunt constante: se afla la pornire, in `main.py` (una citita din fisier in `lifespan`, alta
# aleasa de `_alege_static()`, care tot acolo monteaza `/static`). Daca ar fi mutate ca valori,
# use-case-ul ar ramane cu `None`, iar scriitorul cu copia lui. Deci valoarea sta AICI si stratul
# HTTP o pune, la momentul in care o stie.
# ============================================================================================

#: sablonul de creare a unei firme; `None` pana e citit, iar crearea da atunci un refuz clar.
_TENANT_TEMPLATE = None
_TENANT_TEMPLATE_DECLARATIE = _cache_declarat.Declaratie(
    rol="sablonul SQL al schemei unui tenant nou, citit o data la pornire",
    sursa="fisierul de la `TENANT_TEMPLATE_PATH` (implicit `tenant_template.sql`, versionat)",
    motiv="citirea unui fisier SQL mare pe calea crearii unei firme",
    invalidare="la repornirea procesului. Identic pe orice numar de instante, fiindca toate "
               "pornesc din acelasi commit — deci nu poate diverge intre procese",
    dovada="core/test_cache_declarat.py::test_sablonul_de_tenant_se_reconstruieste_identic",
)

#: directorul din care se servesc fisierele statice. [C36, 15.10.2026] Nu se mai scrie nimic aici la rulare: capturile si
#: exporturile cabinetelor stau in depozitul privat (`core.fisiere_private`), care refuza un director din interiorul acestuia.
_STATIC_DIR = None
_STATIC_DIR_DECLARATIE = _cache_declarat.Declaratie(
    rol="directorul din care se servesc fisierele statice, ales o data la pornire",
    sursa="`main._alege_static()` — arborele publicat daca exista, altfel cel de lucru",
    motiv="alegerea se face cu apeluri de sistem de fisiere; refacuta la fiecare cerere, ar pune "
          "un `stat` pe calea fiecarei imagini servite",
    invalidare="la repornirea procesului. Identic pe orice numar de instante: alegerea depinde de "
               "commitul publicat si de disc, nu de cerere — deci nu poate diverge intre procese",
    dovada="core/test_cache_declarat.py::test_static_dir_e_pus_de_stratul_HTTP",
)

#: calea fisierului de termeni. Constanta, dar derivata din locul MODULULUI: radacina e cu un
#: nivel mai sus decat `core/`, si se scrie explicit ca sa nu depinda de cine importa.
_TERMENI_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "TERMENI_SI_CONDITII.md")


def pune_sablon_tenant(text):
    """Stratul HTTP a citit sablonul (sau n-a gasit fisierul, si atunci e `None`)."""
    global _TENANT_TEMPLATE
    _TENANT_TEMPLATE = text


def pune_static_dir(cale):
    """Stratul HTTP a ales directorul static; depozitul privat (`core.fisiere_private`) refuza sa stea in el."""
    global _STATIC_DIR
    _STATIC_DIR = cale


# ============================================================================================
# [P7 · valul use-case, lotul 2, 13.09.2026] Ultimii helperi si constantele de modul pe care 46
# de rute le cereau din `main.py`. Mutate VERBATIM; `HTTPException` tradus in `_erori`, cu acelasi
# mesaj. In `main.py` a ramas un invelis cu aceeasi semnatura pentru fiecare functie, iar
# constantele se importa inapoi de aici — o singura definitie, si acelasi OBIECT pentru cele
# mutabile (`_TENANT_TEMPLATE` se rescrie prin `pune_sablon_tenant`; `_magic_rate` a plecat la
# E1, in `public.cereri_ritm`, fiindca numararea trebuia sa fie una singura pe doua procese).
# ============================================================================================




def _verificator_esuat(contabil, eticheta, nume, e, an, luna):
    """Varianta pt lista de constatari (contabil): adauga constatarea gri. Vezi _constatare_esuata."""
    contabil.append(_constatare_esuata(eticheta, nume, e, an, luna))


#: Sumarul constatărilor încrucișate în «Verificări contabile»: (depus, nedepus). [08.10.2026, decizia Costin U2] „Fără nicio
#: declarație, mesajul e «nedeclarat», nu «diferă de contabilitate».” Etichetele = EXACT cele filtrate în
#: `control_verdict.js` (DEJA_IN_INCRUCISAT); `core/test_control_nedeclarat.py` le confruntă.
ETICHETE_INCRUCISAT = {
    "tva_incrucisat": ("TVA declarat diferă de contabilitate", "TVA nedeclarat"),
    "d112_incrucisat": ("Salarii declarate diferă de contabilitate", "Salarii nedeclarate"),
    "d390_incrucisat": ("Operațiuni intracomunitare declarate diferă de evidență", "Operațiuni intracomunitare nedeclarate"),
    "cota_tva_conformitate": ("Facturi emise cu cotă TVA greșită pentru perioadă",) * 2,
}


#: [deficiența 463] Constatările e-Factura din «Verificări contabile» (rândul firmei din listă le arată); în detaliu au secțiunea lor,
#: «e-Factura — transmiterea în SPV», deci `control_verdict.js` (DEJA_IN_EFACTURA) le scoate din «Verificări contabile». Gard:
#: `core/test_lot12_ctrl_463.py`.
ETICHETA_SPV_DEPASIT = "Facturi netransmise în SPV după termen"
ETICHETA_SPV_FARA_DREPT = "SPV fără drept pe firmă"


def efactura_spv_firma(schema, azi=None):
    """[deficiența 463] (facturile emise netransmise în SPV de la luna preluării, luna preluării) — `control_fiscal_api.facturi_spv_
    netransmise` pe firma `schema`, cu luna preluării efectivă (`luna_preluare.efectiva`, aceeași ca restanțele). Pentru
    `_construieste_contabil` (lista și detaliul) și pentru secțiunea e-Factura a detaliului: o singură definiție."""
    from core import control_fiscal_api as _cf, luna_preluare as _lp, repo_firma_profil as _rfp
    from core.common import azi_ro as _azi_ro
    with db.get_conn(schema) as cs:
        with cs.cursor() as cur:
            fp = _rfp.fapte_preluare(cur)
        preluare = _lp.din_fapte(fp)
        return _cf.facturi_spv_netransmise(cs, preluare, azi or _azi_ro()), preluare


def constatari_efactura(facturi, stare_spv, an, luna):
    """[deficiența 463] Constatările e-Factura ale firmei, din lista `efactura_spv_firma` și starea SPV a firmei
    (`uc_tenants.spv_stare_firma`, ce arată și fereastra firmei). Galben: o constatare urcă firma cel mult la galben (deficiența 220,
    „Roșu înseamnă termen depășit” e al restanțelor de declarații — vezi decizia cerută în raport). (an, luna) = luna zilei, domeniul
    constatării despre drept; cea despre termen e datată cu luna celei mai vechi facturi. Pur."""
    from core.control_fiscal_api import TEMEI_TERMEN_SPV
    from core.pdf_util import data_ro
    out = []
    dep = [f for f in facturi if f.get("depasit")]
    if dep:
        v = dep[0]
        cap = ("%s n-a fost transmisă" % _common.cate(1, "factură emisă", "facturi emise")) if len(dep) == 1 else \
              ("%s n-au fost transmise" % _common.cate(len(dep), "factură emisă", "facturi emise"))
        out.append(_flag_constatare(
            "galben", ETICHETA_SPV_DEPASIT,
            "%s în SPV în 5 zile lucrătoare (cea mai veche: %s din %s, către %s, termen %s)."
            % (cap, v["numar"], data_ro(v["data_emitere"]), v["client"] or "—", data_ro(v["termen"])),
            TEMEI_TERMEN_SPV, int(v["data_emitere"][:4]), int(v["data_emitere"][5:7]),
            {"fel": "investigatie", "cauza": "Factura nu e în SPV: clientul n-o primește, iar termenul legal a trecut.",
             "actiune": "Transmite-le din Facturi → Istoric facturi → factura → «Trimite în SPV».", "facturi": []}))
    st = stare_spv or {}
    if facturi and (not st.get("conectat") or st.get("are_drept") is False):
        motiv = (st.get("mesaj") or "ANAF a răspuns că acest cont SPV n-are drept pe CUI-ul firmei.") if st.get("conectat") else \
            "cabinetul nu e conectat la SPV."
        out.append(_flag_constatare(
            "galben", ETICHETA_SPV_FARA_DREPT,
            "%s de transmis în SPV, dar facturile nu pot pleca din aplicație: %s"
            % (_common.cate(len(facturi), "factură", "facturi"), motiv),
            TEMEI_TERMEN_SPV, an, luna,
            {"fel": "investigatie", "cauza": "Fără drept SPV pe firmă, transmiterea se oprește la fiecare factură.",
             "actiune": "Setări cont → Conectare SPV: conectează cabinetul cu un certificat care are drept pe CUI-ul firmei.",
             "facturi": []}))
    return out


def eticheta_incrucisat(cheie, constatare):
    """Eticheta după ce s-a comparat: „declarat … diferă” numai când există o declarație DEPUSĂ (`sursa_declarat == 'depus'`).
    Constatările care nu compară o declarație (cota TVA) n-au `sursa_declarat` și își păstrează eticheta."""
    depus, nedepus = ETICHETE_INCRUCISAT[cheie]
    return nedepus if (constatare or {}).get("sursa_declarat") not in (None, "depus") else depus


def _construieste_contabil(schema, tid, ctx, an, luna, regim_tva_anaf):
    """Constatarile contabile STRUCTURATE ale unei firme + verificari_contabile brute (vc). UN SINGUR loc,
    folosit de LISTA (portofoliu) SI de DETALIU -> severitatea (pastila_firma) e aceeasi indiferent cine
    intreaba (headerul de detaliu nu mai poate fi mai bun decat ce e sub el). Cost pe calea de detaliu:
    _verificari_contabile rula deja acolo (partea grea - regenereaza D300/D112/D390); se adauga doar
    verificare_stocuri (O(articole) query-uri usoare) + intrastat_praguri (1 query). Vezi DECIZII 23.07.
    Intoarce (contabil, vc)."""
    contabil = []
    vc = None
    # [deficiența 484] punțile declarație–contabilitate confruntă luna ÎNCHEIATĂ (a cărei declarație e datorată), nu luna în curs;
    # echilibrul, trezoreria, stocurile și pragurile Intrastat rămân pe luna zilei (an, luna)
    from core.control_fiscal_api import luna_confruntata as _luna_confruntata
    an_c, luna_c = _luna_confruntata(an, luna)
    try:
        vc = _verificari_contabile(schema, an, luna, confruntare=(an_c, luna_c))
        ech = vc.get("echilibru") or {}
        if not ech.get("ok", True):
            contabil.append(_flag_constatare(stare_din_nivel(ech.get("nivel")), "Balanță dezechilibrată", ech.get("mesaj"), ech.get("temei"), an, luna))
        tz = vc.get("trezorerie") or []
        tz_probleme = tz if isinstance(tz, list) else ([tz] if isinstance(tz, dict) and not tz.get("ok", True) else [])
        if tz_probleme:   # [15.1-D, 3c] o singură constatare „Solduri creditoare trezorerie”, cu toate conturile ei, nu una pe cont (apărea de două ori la F5)
            nivel = max((p.get("nivel") for p in tz_probleme), key=lambda n: {BLOCANT: 2, AVERTISMENT: 1}.get(n, 0))
            # [17.5-F8, AC221] constatările se despart cu „; ” fără punctul fiecăreia (nu „.;”), iar fraza întreagă se încheie cu un punct
            mesaj = tz_probleme[0].get("mesaj") if len(tz_probleme) == 1 else "; ".join(str(p.get("mesaj") or "").rstrip(". ") for p in tz_probleme) + "."
            constatare = _flag_constatare(stare_din_nivel(nivel), "Solduri creditoare trezorerie", mesaj, tz_probleme[0].get("temei"), an, luna)
            conturi = [str(p["cont"]) for p in tz_probleme if p.get("cont")]
            if conturi:
                constatare["rezumat"] = "Cont de trezorerie %s: sold creditor." % ", ".join(conturi)
            contabil.append(constatare)
        # [control_incrucisat_v1 + F163_ui] declaratie vs evidenta. Constatarea INTREAGA e in «Declaratie vs
        # contabilitate»; aici doar sumarul (eticheta + temei). Etichete = EXACT cele filtrate in control.js.
        for cheie in ("tva_incrucisat", "d112_incrucisat", "d390_incrucisat", "cota_tva_conformitate",):   # = ETICHETE_INCRUCISAT (VERDICT_PARITATE citește cheile literale)
            vd = vc.get(cheie) or {}
            if vd.get("stare") == "rosu":
                prima = next((c for c in (vd.get("constatari") or []) if c.get("stare") == "rosu"), {})
                contabil.append(_flag_constatare(prima.get("stare"), eticheta_incrucisat(cheie, prima), prima.get("mesaj"),
                                                 prima.get("temei"), an_c, luna_c, prima.get("remediu")))
    except Exception as e:
        _verificator_esuat(contabil, "Verificări contabile — eșuate",
                           "verificările contabile (echilibru, trezorerie, declarație vs contabilitate)",
                           e, an, luna)
    # [P7 · lotul 2] Cele doua verificari sunt ele insele use-case-uri — fostele rute
    # `verificare_stocuri` si `intrastat_praguri` —, iar acum se cheama DIRECT, nu prin invelisul
    # lor HTTP. Importul e local fiindca `uc_tenants` importa la randul lui modulul asta, iar la
    # nivel de fisier cele doua s-ar bloca una pe alta. Refuzul lor iese acum ca `_erori.<Clasa>`
    # in loc de `HTTPException`; amandoua sunt `Exception`, iar cele doua `except Exception` de mai
    # jos le prind la fel — constatarea produsa e neschimbata.
    from core import uc_tenants as _uc_tenants
    try:  # stocuri contabil vs fise CV
        vs = _uc_tenants.verificare_stocuri(tid, ctx)
        if not vs.get("ok", True):
            difs = [c for c in vs.get("conturi", []) if not c.get("ok")]
            mesaj = ("Sold contabil diferit de fișele CV pe conturile: " + ", ".join(c["cont"] for c in difs) + "."
                     if difs else "Soldul contabil diferă de fișele de magazie CV.")
            # verificare_stocuri NU declara `nivel` (cauze legitime) -> stare_din_nivel(None)=gri. Vezi DECIZII 23.07.
            contabil.append(_flag_constatare(stare_din_nivel(vs.get("nivel")), "Diferențe stocuri", mesaj, vs.get("nota"), an, luna))
    except Exception as e:
        _verificator_esuat(contabil, "Verificare stocuri — eșuată", "stocurile (sold contabil vs fișe CV)", e, an, luna)
    try:  # praguri Intrastat
        ip = _uc_tenants.intrastat_praguri(tid, an, ctx)
        fluxuri = [nume for nume in ("introduceri", "expedieri") if ip[nume]["status"] != "sub_prag"]
        if fluxuri:
            # Intrastat declara nivel=AVERTISMENT (intrastat.NIVEL_STATUS) -> galben prin stare_din_nivel.
            contabil.append(_flag_constatare(stare_din_nivel(ip.get("nivel")), "Prag Intrastat depășit",
                                             "Prag Intrastat depășit pe: " + ", ".join(fluxuri) + ".",
                                             ip.get("nota"), an, luna))
    except Exception as e:
        _verificator_esuat(contabil, "Verificare Intrastat — eșuată", "pragurile Intrastat", e, an, luna)
    try:  # [deficiența 463] e-Factura: facturile netransmise în SPV după termen + dreptul SPV al firmei, aflat ÎNAINTE de trimitere
        _fspv, _pre = efactura_spv_firma(schema)
        contabil += constatari_efactura(_fspv, _uc_tenants.spv_stare_firma(tid, ctx) if _fspv else None, an, luna)
    except Exception as e:
        _verificator_esuat(contabil, "Verificare e-Factura — eșuată", "transmiterea facturilor în SPV", e, an, luna)
    # [F180] regim TVA local vs snapshot ANAF (constatare structurata deja produsa de evalueaza_firma)
    rta = regim_tva_anaf or {}
    if rta.get("stare") == "rosu":
        contabil.append(_flag_constatare(rta.get("stare"), "Regim TVA diferă de ANAF", rta.get("mesaj"), rta.get("temei"), an, luna, rta.get("remediu")))
    return contabil, vc
