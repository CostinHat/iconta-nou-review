# [patch_coada_user_id] rute paseaza int(uid)
"""
main.py — API iConta (reconstruit). Rute SUBȚIRI peste core/ (pur + DB).
Fără logică de business aici: ruta validează intrarea, cheamă modulul, întoarce.

Pornire:  uvicorn main:app
Mediu:    DB_* + JWT_SECRET + BREVO_API_KEY din /home/costin/.iconta/*.env
"""
from __future__ import annotations
import os
from contextlib import asynccontextmanager
from datetime import date as _DataCorectie
from typing import Annotated, List, Optional
from uuid import UUID

from fastapi import FastAPI, HTTPException, Depends, Header, Body, UploadFile, File, Form, Request
import re as _re_audit
import json as _json_audit
from starlette.concurrency import run_in_threadpool as _run_in_threadpool_audit
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, model_validator

#: [P6 val 1, 12.09.2026] Casa comuna a starii business care nu mai are voie sa traiasca
#: in memoria unui proces. V. docstringul modulului pentru masuratorile de dinainte.
from core import stare_partajata as _stare_part
#: [P6 val 3, 12.09.2026] Ce trebuie sa stie un proces care nu mai e singur: cine instaleaza
#: infrastructura, cine face munca de fundal, si cine poarta ce commit.
from core import instante as _instante
from core import rulari_teste as _rulari_teste, alerta_load as _alerta_load   # [6b] alerta de load: media pe 15 min, ținută, fără teste
# [R23] RE-EXPORT, nu import nefolosit: `core/firma_rezumat.py` cheama `main.pastila_firma` si
# `main.stare_din_nivel` prin `import main as _main` — lucratorul modelului de citire ii cere
# de acolo. Scoase de o curatenie automata, sase firme au ajuns cu `control_fiscal` in stare de
# EROARE. „Nefolosit aici" nu inseamna „nefolosit" intr-un modul care e citit din afara.
from core.common import pastila_firma, stare_din_nivel  # noqa: F401
from core import db, auth_api, anaf_api, migrare_api, istoric_declaratii_import_api, observare as _obs
# [P7 · V1] Repository-urile de citire: SQL-ul rutelor a plecat acolo.
from core import raport_z as _raport_z  # [R61] unicitatea raportului Z, impusa in BAZA
from core import drepturi as _drepturi  # [drepturi_rol 04.10.2026] cine poate face ce (decizia Costin, varianta 2)
from core import cronometru as _crono   # [P5] segmentele unei cereri; INERT fara ICONTA_CRONOMETRU
from core import autor_cerere as _autor_cerere   # [validare_note] cine face cererea, pana in `db.get_conn`
from core.mesaje import (ROL_INSUFICIENT, DOAR_ADMIN_ICONTA)
from core.common import nomenclator_cerut
from core.common import cate as _cate
from core.common import esc as _esc_html   # [C39] text în HTML-ul emailurilor
from core import aplicatii_migrare, fisiere_private   # [270 / C36, 15.10.2026] registrul aplicațiilor; depozitul privat


# ============================================================
#  [P7 · valul use-case, 13.09.2026] HOTARUL HTTP <-> USE_CASE
# ============================================================
# Stratul use-case refuza in limbajul domeniului (`core/erori.py`); AICI, si numai aici, refuzul
# devine cod de protocol. Harta e completa peste `erori.TOATE` — o clasa noua fara traducere ar iesi
# din aplicatie ca `500`, si de-aia `core/test_p7_uc.py` cere acoperirea ei.
#
# De ce se poate face traducerea fara sa schimbe nimic: `HTTPException` **nu e prinsa nicaieri** in
# aplicatie (masurat: zero `except HTTPException`), deci rolul ei e exclusiv de iesire. Codul si
# mesajul ies literă cu literă cum ieseau.
from core import erori as _erori
from core import cautare as _cautare   # [lotul 13, 681] căutarea globală din antet (`GET /eu/cautare`)
from core import ciorne_formular as _ciorne_formular   # [lotul 12, 495] ciornele formularelor, pe server
from core import uc_factura_primita as _uc_factura_primita   # [lotul 12, 477] factura primită introdusă de mână
from core import uc_raport_z as _uc_raport_z   # [lotul 12, C139] ștergerea raportului Z nevalidat
from core import uc_comun as _uc_comun
from core import uc_auth as _uc_auth
from core import uc_recomanda as _uc_recomanda
from core import uc_firme as _uc_firme
from core import uc_tipare as _uc_tipare
from core import uc_termene as _uc_termene
from core import uc_tenants as _uc_tenants
from core import uc_supervizor as _uc_supervizor
from core import uc_raportari as _uc_raportari
from core import uc_jurnal_actiuni as _uc_jurnal_actiuni   # [17.5-L2, J1]
from core import uc_public as _uc_public
from core import uc_portal as _uc_portal
from core import uc_pachete as _uc_pachete
from core import uc_notificari as _uc_notificari
from core import uc_migrare as _uc_migrare
from core import uc_gdpr as _uc_gdpr
from core import uc_firme_scoase as _uc_firme_scoase
from core import uc_eu as _uc_eu
from core import uc_cont_notificari as _uc_cont_notif   # [17.10.2026, lotul 7] Setări cont -> Notificări
from core import uc_inceput as _uc_inceput   # [17.10.2026, comanda 7.2] cardurile de început (319, 320)
from core import uc_regim_tva_incasare as _uc_tvai   # [20.10.2026, lotul 10, deficiența 428] regimul TVA la încasare pe firmă
from core import uc_asociati as _uc_asociati   # [20.10.2026, lotul 10, deficiența 431] asociații și cotele în Date firmă
from core import uc_reevaluare as _uc_reevaluare   # [20.10.2026, lotul 10, deficiența 429] reevaluarea în valută propusă
from core import uc_compensari as _uc_compensari   # [20.10.2026, lotul 10, deficiența 428] compensarea creanțelor și datoriilor
from core import notificari as _notificari               # [17.10.2026, lotul 7] livrarea notificărilor pe canal
from core import whatsapp as _whatsapp                   # [17.10.2026, lotul 7] WhatsApp Cloud API
from core import uc_declaratii as _uc_declaratii
from core import uc_cor as _uc_cor
from core import uc_control_fiscal as _uc_control_fiscal
from core import uc_cont as _uc_cont
from core import uc_coada as _uc_coada
from core import uc_capacitate as _uc_capacitate
from core import uc_cabinet as _uc_cabinet
from core import uc_asistenti as _uc_asistenti
from core import uc_api as _uc_api
from core import uc_admin as _uc_admin

_COD_EROARE = (
    (_erori.CerereGresita, 400),
    (_erori.Neautentificat, 401),
    (_erori.FaraDrept, 403),
    (_erori.Inexistent, 404),
    (_erori.Conflict, 409),
    (_erori.DateInvalide, 422),
    (_erori.Blocat, 423),
    (_erori.IntrarePreaMare, 413),
    (_erori.FormatNeacceptat, 415),
    (_erori.PreaDes, 429),
    (_erori.EsecIntern, 500),
    (_erori.ServiciuStrainCazut, 502),
    (_erori.ServiciuIndisponibil, 503),
)


def _http_din(e):
    """Traduce un refuz de domeniu in `HTTPException`. INTOARCE exceptia; ridicarea o face apelantul.

    De ce nu un inveli care cheama functia: pasand-o ca valoare, muchia ruta -> use-case dispare din
    orice analiza statica de graf. Masurat: candidatii P5 au scazut 54 -> 48, nu fiindca s-ar fi
    reparat ceva, ci fiindca patru rute nu mai erau vizibile de la punctul de intrare.

    Ce nu e in vocabular nu se traduce: se re-ridica neatins, ca sa nu inventam niciun cod.

    [lotul 12, C159] Un refuz de PERIOADĂ împachetat ca text (52 de use-case-uri fac `DateInvalide(str(e))` pe orice `ValueError`) își
    păstrează sensul: 423, cu textul pentru contabil (`perioada.text_exceptie`), ca prin handlerul global — nu 422 cu eticheta
    „PERIOADA_BLOCATA:” pe ecran."""
    from core import perioada as _per
    if isinstance(e, _erori.EroareDeDomeniu) and isinstance(e.detaliu, str) and _per.ETICHETA in e.detaliu:
        return HTTPException(423, _per.text_exceptie(e.detaliu))
    for _clasa, _cod in _COD_EROARE:
        if isinstance(e, _clasa):
            return HTTPException(_cod, e.detaliu)
    return e



def _cere_perioada(an=None, luna=None, exercitiu=None, camp_an="an"):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cere_perioada` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_perioada(an, luna, exercitiu, camp_an)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _mesaj_intrare(e):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._mesaj_intrare` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._mesaj_intrare(e)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# template SQL pentru schema unui tenant nou (generat din tenant_001)
TENANT_TEMPLATE_PATH = os.environ.get(
    "ICONTA_TENANT_TEMPLATE",
    os.path.join(os.path.dirname(__file__), "tenant_template.sql"))
# [P7 · lotul 2] Sablonul traieste in `core/uc_comun.py`; aici se PUNE, in `lifespan`.
# [P7 · valul use-case] Declaratia a plecat cu VALOAREA, in `core/uc_comun.py`: registrul P6 cere ca
# fiecare stare declarata sa-si poarte cele cinci lucruri in modulul in care traieste.


# ============================================================
#  FAIL-FAST secrete obligatorii la pornire (testabil separat)
# ============================================================
def verifica_secrete_obligatorii(env=None):
    """App-ul REFUZĂ să pornească fără secretele critice. JWT_SECRET absent = tokenuri forjabile
    (default gol pe cheie HMAC = bypass complet de auth). JWT_SECRET acoperă și auth_api.SECRET și
    spv_conector.STATE_SECRET (același env). Vezi DECIZII 22.07. Ridică RuntimeError la absență."""
    env = os.environ if env is None else env
    lipsa = [k for k in ("JWT_SECRET",) if not (env.get(k) or "").strip()]
    if lipsa:
        raise RuntimeError(
            "secrete obligatorii absente din env: %s — app-ul refuză să pornească "
            "(fără ele autentificarea ar fi forjabilă cu cheie goală)" % ", ".join(lipsa))


def verifica_fus_orar(offset_local=None, pg_tz=None):
    """App-ul REFUZĂ să pornească dacă OS TZ SAU PG timezone != Europe/Bucharest. Un fus greșit sare
    ziua pe verdictele de zi (la termen/întârziat, fereastra UIT, cron alerte) SAU creează nepotrivire
    OS<->PG între cele două laturi ale aceluiași verdict. Invariantă de provisionare (ca JWT_SECRET),
    nu presupunere. Vezi DECIZII 22.07. offset_local/pg_tz injectabile pt test."""
    import datetime, zoneinfo
    buc = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Bucharest")).utcoffset()
    if offset_local is None:
        offset_local = datetime.datetime.now().astimezone().utcoffset()   # fusul PROCESULUI
    if offset_local != buc:
        raise RuntimeError(
            "OS TZ nu e Europe/Bucharest (offset proces %s != %s) — app-ul refuză să pornească "
            "(verdictele de zi ar sări ziua)" % (offset_local, buc))
    if pg_tz is None:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                pg_tz = _repo.sql(cur)[0]
    if pg_tz != "Europe/Bucharest":
        raise RuntimeError(
            "PG timezone nu e Europe/Bucharest (%s) — app-ul refuză să pornească "
            "(nepotrivire OS<->PG pe verdictele de zi)" % pg_tz)


# ============================================================
#  LIFECYCLE — pool deschis la pornire, închis la oprire
# ============================================================
#: Câte taskuri de fundal a pornit `lifespan()`. Există ca să se poată PROBA că ele nu pornesc
#: când infrastructura critică pică — o afirmație despre ordine nu se poate verifica altfel decât
#: numărând, iar `asyncio` nu ține o evidență la care să ajungă un test.
_TASKURI_FUNDAL_PORNITE = 0


@asynccontextmanager
async def lifespan(app):
    verifica_secrete_obligatorii()   # fail-fast INAINTE de orice: fara JWT_SECRET nu pornim
    from core import versiune as _versiune_boot; _versiune_boot.stampileaza()  # running==HEAD: commitul de pornire (in memorie)
    db.init_pool()
    verifica_fus_orar()   # fail-fast: OS TZ + PG timezone = Europe/Bucharest (invarianta de provisionare)
    # ════════════════════════════════════════════════════════════════════════
    #  INFRASTRUCTURA CRITICĂ — FAIL-CLOSED (09.09.2026, la auditul remedierii P2)
    # ════════════════════════════════════════════════════════════════════════
    # Aici era `except Exception: pass`, cu motivul scris „nu blocam pornirea daca DB e temporar
    # indisponibil". Motivul era FALS de la naștere: `verifica_fus_orar()`, două linii mai sus,
    # deschide deja o conexiune și ridică — deci o bază căzută oprea pornirea și înainte. Ce
    # apuca `except`-ul nu era indisponibilitatea bazei, ci **eșecul instalării infrastructurii**.
    #
    # Iar asta e incompatibil cu chiar garanția pe care o poartă P2: *nicio valoare veche nu se
    # arată drept curentă*. Fără registrul aspect->sursă, versiunea oricărui aspect e 0, deci
    # ORICE rezumat pare curent, pe veci. Fără triggere, nimic nu mai invalidează. Fără coloana
    # `epoca`, dependența de timp dispare. **Niciuna nu produce o eroare la citire** — produc
    # exact defectul pe care P2 îl repară. O aplicație care nu poate garanta prospețimea nu are
    # voie să pretindă că o garantează; are voie doar să nu pornească.
    #
    # ┌────────────────────────────────────────────────────────────────────────────┐
    # │ INVARIANTĂ — NU RELAXA BLOCUL ĂSTA.                                        │
    # │ Infrastructura P2 decide dacă un rezumat poate fi considerat CURENT.        │
    # │ Eșecul DDL-ului, al migrării triggerelor sau al verificării e FATAL pentru  │
    # │ pornire. Nu reveni la `except Exception: pass` sub pretextul „baza poate fi │
    # │ temporar indisponibilă": dacă baza e jos și P2 nu se poate verifica,        │
    # │ serviciul NU e `ready`. Asta e purtarea corectă, nu o strictețe inutilă.    │
    # │ Gardat de `core/test_p2_infrastructura.py` — a se păstra permanent.         │
    # └────────────────────────────────────────────────────────────────────────────┘
    _log_boot = logging.getLogger("iconta")
    try:
        with db.get_conn() as conn:
            # [P6 val 3, 12.09.2026 · REPARAT 12.09.2026] PRIMUL lucru din tranzactie — si de
            # data asta chiar primul. `migreaza_triggerele` face `DROP TRIGGER` + `CREATE TRIGGER`
            # pentru FIECARE firma; doi workeri porniti in aceeasi secunda ar face-o simultan, pe
            # aceleasi obiecte. Blocajul e legat de TRANZACTIE, deci se elibereaza singur la commit
            # sau la rollback — un worker care moare la mijloc nu lasa poarta incuiata. Nimeni nu
            # SARE peste instalare: se asteapta.
            #
            # CE ERA STRICAT, masurat pe productie la prima pornire reala cu doi workeri: blocajul
            # se lua aici, dar linia URMATOARE (`migrare_api.asigura_tabel`) se termina cu
            # `conn.commit()`, iar un blocaj legat de tranzactie moare odata cu ea. Deci tot ce
            # trebuia aparat — DDL-ul supervizorului, tabelele valului 1, triggerele celor 37 de
            # firme, verificarea P2 — rula NESERIALIZAT, si la fiecare repornire un worker murea cu
            # `tuple concurrently updated`. Patru reporniri din patru. In `pg_locks`, pe toata
            # durata pornirii, blocajul nu se vedea NICIODATA — asa s-a si gasit.
            #
            # Reparatia are trei parti, si a treia conteaza cel mai mult: blocajul se ia INAINTE de
            # orice · `asigura_tabel` nu mai comite pe calea asta · iar la CAPATUL sectiunii se cere
            # dovada ca blocajul mai e tinut. Fara a treia, orice apel viitor care comite ar putea
            # desface serializarea la fel de tacut.
            _instante.blocaj_pornire(conn)
            _instante.aplica_ddl(conn)
            migrare_api.asigura_tabel(conn, comite=False)
            # [P1] tabelele rezultatului persistat al supervizorului. Idempotent (CREATE IF NOT
            # EXISTS), langa migrarea existenta, cu aceeasi purtare la esec.
            from core import supervizor_cache as _sc_boot
            _sc_boot.aplica_ddl(conn)
            # [P6 val 1, 12.09.2026] Tabelele starii business scoase din memoria procesului.
            # In blocul FAIL-CLOSED deliberat: fara ele, blocarea la autentificare n-ar mai
            # exista, iar o poarta de securitate care lipseste in TACERE e mai rea decat un
            # serviciu care refuza sa porneasca.
            from core import stare_partajata as _sp_boot
            _sp_boot.aplica_ddl(conn)
            # [P2-remediere 08.09.2026] Modelul de citire al portofoliului: tabelele, functiile de
            # trigger si registrul aspect->sursa.
            from core import firma_rezumat as _fr_boot
            _fr_boot.aplica_ddl(conn)
            # Triggerele, pentru TOTI tenantii existenti — nu doar pentru cei noi. Idempotent
            # (DROP IF EXISTS + CREATE), deci o pornire care le gaseste puse nu schimba nimic.
            _mig = _fr_boot.migreaza_triggerele(conn)
            if _mig["esecuri"]:
                for _e in _mig["esecuri"]:
                    _log_boot.error(
                        "[P2] triggere nelegate — tenant_id=%s schema=%s: %s%s%s",
                        _e.get("tenant_id"), _e.get("schema"), _e.get("exceptie"),
                        chr(10), _e.get("traceback", ""))
                raise RuntimeError(
                    "[P2] infrastructura de invalidare INCOMPLETĂ pentru %d firme din %d — "
                    "aplicația nu pornește. Fără triggere, rezumatele acelor firme n-ar mai fi "
                    "invalidate niciodată, iar ecranele le-ar arăta drept curente."
                    % (len(_mig["esecuri"]), _mig["firme"] + len(_mig["esecuri"])))
            # VERIFICAREA de după migrare: că `CREATE TRIGGER` n-a ridicat excepție NU e destul.
            _ver = _fr_boot.verifica_infrastructura(conn)
            if not _ver["ok"]:
                for _p in _ver["probleme"]:
                    _log_boot.error("[P2] infrastructură incompletă [%s]: %s | %s",
                                    _p["cod"], _p["diagnostic"], _p["ce"])
                raise RuntimeError(
                    "[P2] verificarea infrastructurii a picat (%d probleme): %s | detaliu: %s"
                    % (len(_ver["probleme"]),
                       " · ".join("%s: %s" % (p["cod"], p["diagnostic"]) for p in _ver["probleme"]),
                       _ver["detaliu"]))
            _log_boot.info("[P2] infrastructură verificată: %s", _ver["detaliu"])
            _fr_boot.inregistreaza_cod_viu(conn)   # [723] codul acestui proces, pentru cronul care citește alt cod de pe disc
            # [R61 / P5 val 1b] Unicitatea raportului Z, impusă în BAZĂ pe toate firmele
            # existente — nu doar pe cele create de acum înainte din template. Aceeași
            # purtare ca migrarea de mai sus: fiecare firmă în savepointul ei, iar un eșec
            # oprește pornirea. NIMIC nu se șterge: dacă o firmă are deja duplicate,
            # `CREATE UNIQUE INDEX` pică pe ea, iar mesajul le NUMEȘTE.
            _mz = _raport_z.migreaza(conn)
            if _mz["esecuri"]:
                for _e in _mz["esecuri"]:
                    _log_boot.error("[R61] index Z nelegat — tenant_id=%s schema=%s: %s%s%s",
                                    _e.get("tenant_id"), _e.get("schema"),
                                    _e.get("exceptie"), chr(10), _e.get("traceback", ""))
                raise RuntimeError(_raport_z.mesaj_esec(_mz))
            _vz = _raport_z.verifica(conn)
            if not _vz["ok"]:
                raise RuntimeError("[R61] verificarea indexului Z a picat: %s | lipsă pe: %s"
                                   % (_vz["detaliu"], _vz["lipsa"]))
            _log_boot.info("[R61] unicitate raport Z: %s", _vz["detaliu"])

            # [P6 val 3, 12.09.2026] Procesul intra in registru ABIA ACUM, in aceeasi tranzactie
            # cu verificarile de mai sus: daca vreuna pica, inregistrarea se intoarce odata cu ele.
            # *Un proces care n-a terminat verificarea nu are voie sa apara ca viu* — altfel bratul
            # four-way ar numara un proces care tocmai refuza sa porneasca.
            from core import versiune as _versiune_reg
            # [P6 val 3 reparatie, 12.09.2026] DOVADA, nu presupunerea: sectiunea critica s-a
            # terminat cu blocajul inca in mana. Daca ceva l-a eliberat pe drum, pornirea pica aici
            # — in acelasi bloc fail-closed cu celelalte verificari, nu cu un avertisment in log.
            _instante.confirma_blocaj(conn)
            _instante.inregistreaza(conn, _versiune_reg.RUNNING_COMMIT)
            _log_boot.info("[P6] instanta inregistrata: %s pid=%s commit=%s",
                           _instante.eu()[0], _instante.eu()[1],
                           (_versiune_reg.RUNNING_COMMIT or "?")[:8])
    except Exception:
        _log_boot.exception(
            "[P2] INFRASTRUCTURA CRITICĂ nu s-a putut instala sau verifica — aplicația REFUZĂ să "
            "pornească. O aplicație care nu poate garanta prospețimea read-modelului nu are voie "
            "să servească trafic: ar arăta valori vechi ca fiind curente, tăcut.")
        raise

    # ── TASKURILE DE FUNDAL, ABIA ACUM ──────────────────────────────────────
    # [POST-P2 HARDENING, 09.09.2026] Bucla de sănătate pornea ÎNAINTE de blocul critic de mai
    # sus. Nu era un defect de corectitudine — startup-ul e fail-closed, deci un eșec tot oprea
    # pornirea —, dar era o ordine care nu se poate apăra: un task de fundal se lega de o bază
    # despre care încă nu se știa dacă poartă infrastructura P2, iar la eșec rămânea pornit câteva
    # sute de milisecunde peste un proces care murea. *Ordinea corectă e: deschizi resursele,
    # instalezi, VERIFICI, și abia dacă totul a trecut pornești ce rulează singur.*
    import asyncio as _asyncio_lifespan  # ICRD_LIFESPAN_ALERTE_V1
    _asyncio_lifespan.create_task(_bucla_alerte_sanatate())
    _asyncio_lifespan.create_task(_bucla_livrare_notificari())   # [17.10.2026, lotul 7] cutia de ieșire a clopoțelului
    global _TASKURI_FUNDAL_PORNITE
    _TASKURI_FUNDAL_PORNITE += 2
    try:
        with open(TENANT_TEMPLATE_PATH, encoding="utf-8") as f:
            _uc_comun.pune_sablon_tenant(f.read())
    except FileNotFoundError:
        _uc_comun.pune_sablon_tenant(None)   # creare tenant va da eroare clară până e pus
    from core import firma_rezumat as _fr_lucrator
    _fr_lucrator.porneste_lucratorul_aplicatiei()   # [723] rezumatele se recalculează și din aplicație, imediat după pornire
    yield
    db.inchide_pool()


app = FastAPI(title="iConta.eu API", version="2026.1", lifespan=lifespan)

# [log_500_v1] configurare logging o singura data (nu exista basicConfig anterior)
import logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

@app.exception_handler(Exception)
async def _handler_perioada_blocata(request: Request, exc: Exception):
    from fastapi.responses import JSONResponse as _JR
    # [17.5-K1] perioada blocată, regulile de fond, ciorna altuia, termenul bazei: textul pentru contabil, dintr-un singur loc
    # (`erori.refuz_din_baza`, folosit și de validarea în masă); termenul bazei rămâne în jurnal ca avertisment
    _refuz = _erori.refuz_din_baza(exc)
    if _refuz:
        if _refuz[0] == 503:
            logging.getLogger("iconta").warning("termen al bazei la %s %s: %s", request.method, request.url.path, str(exc).strip()[:300])
        return _JR(status_code=_refuz[0], content={"detail": _refuz[1]})
    # [log_500_v1] traceback vizibil pt erori necunoscute inainte de re-raise
    logging.getLogger("iconta").exception("Eroare 500 la %s %s", request.method, request.url.path)
    raise exc

# [probare invalid, 03.09.2026] REFUZUL DE VALIDARE, PE ÎNȚELESUL UNUI CONTABIL.
#
# Ce vedea omul până azi, pe un câmp lipsă sau greșit, era răspunsul brut al bibliotecii:
#   {"detail":[{"type":"missing","loc":["body","tenant_id"],"msg":"Field required","input":{}}]}
# Numește câmpul — dar în engleză, în formă de structură, și fără să spună CE să facă. Măsurat pe
# lotul T01: patru din douăzeci și una de probe invalide răspundeau așa.
#
# CE NU SE SCHIMBĂ, deliberat: forma răspunsului rămâne cea pe care ecranul o știe deja citi —
# `detail = {mesaj, erori_campuri:[{camp, mesaj}]}`, contractul din `static/js/api.js`. Deci nu e o
# formă nouă inventată aici, e cea existentă, aplicată și refuzurilor de validare.
from fastapi.exceptions import RequestValidationError as _RVE


def _camp_omenesc(loc):
    """`["body","randuri",0,"an"]` -> `randuri[0].an`. Prefixele tehnice (body/query/path) cad."""
    parti = []
    for x in loc:
        if x in ("body", "query", "path", "header", "cookie"):
            continue
        parti.append("[%d]" % x if isinstance(x, int) else ("." + str(x) if parti else str(x)))
    return "".join(parti) or "corpul cererii"


def _motiv_omenesc(e):
    t = str(e.get("type", ""))
    intrare = e.get("input", None)
    if t == "missing":
        return "lipsește"
    if t.startswith("int_"):
        return "se așteaptă un număr întreg, s-a primit %r" % (intrare,)
    if t.startswith("float_") or t.startswith("decimal_"):
        return "se așteaptă un număr, s-a primit %r" % (intrare,)
    if t.startswith("bool_"):
        return "se așteaptă da/nu, s-a primit %r" % (intrare,)
    if t.startswith("date_") or t.startswith("datetime_"):
        return "se așteaptă o dată (AAAA-LL-ZZ), s-a primit %r" % (intrare,)
    if t in ("list_type", "dict_type", "model_attributes_type"):
        return "forma trimisă nu e cea așteptată (s-a primit %r)" % (intrare,)
    if t == "string_type":
        return "se așteaptă text, s-a primit %r" % (intrare,)
    if t == "extra_forbidden":   # [17.5-A4, AC611] cheia necunoscută a unui rând de import: numită, rândul nu se salvează
        return "coloană necunoscută a importului; nimic nu s-a salvat (s-a primit %r)" % (intrare,)
    return "%s (s-a primit %r)" % (e.get("msg", "valoare invalidă"), intrare)


@app.exception_handler(_RVE)
async def _handler_validare_camp(request: Request, exc: _RVE):
    from fastapi.responses import JSONResponse as _JR
    campuri = []
    for e in exc.errors():
        campuri.append({"camp": _camp_omenesc(e.get("loc", [])), "mesaj": _motiv_omenesc(e)})
    if len(campuri) == 1:
        rezumat = "Cererea nu poate fi acceptată: %s — %s." % (campuri[0]["camp"], campuri[0]["mesaj"])
    else:
        rezumat = ("Cererea nu poate fi acceptată, %s: %s."
                   % (_cate(len(campuri), "câmp", "câmpuri"), "; ".join("%s — %s" % (c["camp"], c["mesaj"]) for c in campuri)))
    return _JR(status_code=422, content={"detail": {"mesaj": rezumat, "erori_campuri": campuri}})



# frontend: servit static de pe același origin cu API-ul (fără build step)
#
# [R118, 02.09.2026] CE SE SERVEȘTE NU MAI E CE E ÎN LUCRU.
#
# Până azi, `_STATIC_DIR` era chiar arborele de lucru: serviciul rulează cu `WorkingDirectory` acolo,
# deci un `.js` scris pe server era **live în aceeași secundă** — fără commit, fără poartă, fără
# restart. *Poarta verde apără Python-ul, fiindcă procesul îl încarcă la pornire; JS-ul nu trecea
# prin ea deloc.* Instanța, măsurată 01.09: o ghilimea românească închisă cu `"` ASCII în
# `supervizor.js` a oprit **tot desktopul cabinetului** — 15 ecrane —, fiindcă `cabinet.js` importă
# modulul. Pe producție, pe fișierul viu, fără ca nimic să semnaleze.
#
# Acum se servește `../iconta_publicat/static`, scris de `scripts/publica_static.py` (din HEAD, în
# `post-commit`). Publicarea trece prin `node --check` pe fiecare `.js`, deci nici măcar publicarea
# deliberată din arbore nu poate duce la un browser un modul care nu se parsează.
#
# **DE CE RIDICĂ, în loc să cadă înapoi pe arbore.** Un director publicat fără amprentă citibilă e o
# publicare oprită la jumătate. Alternativa la refuz ar fi să servim arborele de lucru — adică exact
# defectul pe care îl reparăm, reapărut tăcut, tocmai când publicarea s-a rupt. *Un implicit minte;
# ăsta ar minți în direcția în care doare.* Remediul e o comandă, și e scris în mesaj.
def _alege_static():
    """`(cale, motiv)` — CE se servește și DE CE. Fără alegere tăcută."""
    import io as _io
    import json as _json
    publicat = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "iconta_publicat", "static")
    if os.path.isdir(publicat):
        amprenta = os.path.join(publicat, ".publicat.json")
        try:
            _a = _json.loads(_io.open(amprenta, encoding="utf-8").read())
        except Exception as _e:
            raise RuntimeError(
                "R118: directorul publicat %s nu are amprentă citibilă (%s). NU se cade înapoi pe "
                "arborele de lucru — aia e chiar clasa reparată. Republică: "
                "./venv/bin/python scripts/publica_static.py" % (publicat, _e))
        return publicat, "publicat (%s%s)" % (
            _a.get("sursa"), " " + str(_a.get("commit"))[:8] if _a.get("commit") else "")
    return os.path.join(os.path.dirname(__file__), "static"), "arbore de lucru (nepublicat)"


_STATIC_DIR, _STATIC_MOTIV = _alege_static()
logging.getLogger("iconta").info("[R118] /static servit din %s — %s", _STATIC_DIR, _STATIC_MOTIV)
_uc_comun.pune_static_dir(_STATIC_DIR)   # [P7 · lotul 2] HTTP alege, use-case consuma
if os.path.isdir(_STATIC_DIR):
    # [nocache_static_v1]: browserul revalideaza automat (304), fara ?v= manual
    class _StaticNoCache(StaticFiles):
        def file_response(self, *a, **k):
            r = super().file_response(*a, **k)
            r.headers["Cache-Control"] = "no-cache"
            # [17.5-A5, AC733] service worker-ul aplicației instalabile controlează rădăcina („/”), nu numai /static/
            if a and str(a[0]).replace("\\", "/").endswith("/sw.js"):
                r.headers["Service-Worker-Allowed"] = "/"
            return r
    app.mount("/static", _StaticNoCache(directory=_STATIC_DIR), name="static")

@app.get("/")
def index():
    cale = os.path.join(_STATIC_DIR, "index.html")
    if os.path.isfile(cale):
        # [15.10.2026, deficiența 256] pagina principală se REVALIDEAZĂ la fiecare încărcare, ca modulele (`_StaticNoCache`). Fără
        # antet, browserul o socotea proaspătă euristic (10% din vârsta ei, după `Last-Modified`) și o lua din cache după o publicare.
        # [17.5-Z6, AC1054] blocul static (ce este iConta, ce face, prețul, «Ghiduri contabile»), în HTML-ul servit fără JavaScript
        from core import ghid_teme as _gt, pagina_principala as _pp
        _ps, pe_tema = _ghid_teme_index()
        teme = [(t[1], t[2]) for t in _gt.TEME if pe_tema.get(t[0])]
        with open(cale, encoding="utf-8") as f:
            return Response(content=_pp.pagina(f.read(), teme), media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})
    raise HTTPException(404, "frontend neinstalat")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    # favicon_v1: browserul cere /favicon.ico implicit -> servim SVG-ul (fara 404 in loguri)
    cale = os.path.join(_STATIC_DIR, "favicon.svg")
    if os.path.isfile(cale):
        return FileResponse(cale, media_type="image/svg+xml")
    raise HTTPException(404, "favicon absent")


# ============================================================
#  DEPENDENȚE AUTH — Bearer token -> context
# ============================================================
def cere_context(authorization: Optional[str] = Header(None)):
    """Extrage 'Bearer <token>', verifică, întoarce contextul. 401 dacă lipsă/invalid."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Nu ești autentificat: intră în cont.")   # [lotul 13, 608] propoziție, nu numele antetului
    token = authorization[7:]
    ctx = auth_api.context_din_token(token)
    if not ctx["ok"]:
        raise HTTPException(401, ctx.get("mesaj", "Sesiunea nu e validă: autentifică-te din nou."))
    return ctx


def cere_rol(*roluri):
    """Factory: dependență care cere ca rolul din context să fie printre 'roluri'."""
    def _verifica(ctx=Depends(cere_context)):
        if ctx["rol"] not in roluri and ctx["rol"] != "superadmin":
            raise HTTPException(403, ROL_INSUFICIENT)
        return ctx
    _verifica.roluri = roluri   # citit de `/eu/drepturi` — garda se descrie singură, nu printr-o listă paralelă
    return _verifica


def cere_client(ctx=Depends(cere_context)):
    """Dependență pentru portal: doar rol 'client' (plus superadmin pt debug)."""
    if ctx["rol"] not in ("client", "superadmin"):
        raise HTTPException(403, "Portalul e numai pentru clienții firmelor.")   # [lotul 13, 608]
    return ctx


def cere_cabinet(ctx=Depends(cere_context)):
    """Rute de cabinet: orice rol mai puțin 'client' (clienții au portalul)."""
    if ctx["rol"] == "client":
        raise HTTPException(403, "Contul de client intră în portal, nu în aplicația cabinetului.")   # [lotul 13, 608]
    # [suspendare-live] cabinet suspendat => 403 imediat, nu doar la login
    if ctx["rol"] != "superadmin":
        with db.get_conn() as conn, conn.cursor() as cur:
            r = _repo.select_u(cur, ctx)
            if r and r[0] is False:   # [lotul 13, 645] motivul ales la suspendare, fără linie de contact (`uc_admin.text_suspendare`)
                raise HTTPException(403, _uc_admin.text_suspendare_cabinet(cur, ctx.get("firm")))
            # [reset_parola_v1] sesiune emisa INAINTE de o schimbare de parola (iat < sesiuni_valide_de) -> invalidata
            if r and r[1] is not None and ctx.get("iat") is not None and ctx["iat"] < r[1]:
                raise HTTPException(401, "Sesiune încheiată (parola a fost schimbată). Autentifică-te din nou.")
    return ctx

def cere_utilizator(ctx=Depends(cere_context)):
    """[deficiența 320, 17.10.2026] Rutele CONTULUI PROPRIU (clopoțelul, Setări cont → Notificări, telefonul, cardurile de început): și
    clientul din portal („clientul din portal telefonul, canalul și ce vrea să primească”), și oamenii cabinetului — pentru ei, aceleași
    verificări ca `cere_cabinet` (cabinetul suspendat, sesiunea veche). Fiecare rută lucrează numai pe `ctx["uid"]`."""
    return ctx if ctx["rol"] == "client" else cere_cabinet(ctx)


def cere_drept(nivel):
    """Factory: dependență care cere un DREPT de cabinet (`core/drepturi.py`, decizia Costin 04.10.2026).

    Peste `cere_cabinet` (clientul refuzat, cabinetul suspendat, sesiunea veche invalidată): administratorul
    trece; asistentul trece numai cu bifa nivelului — citită LIVE — și numai pe o firmă ALOCATĂ lui, când
    ruta poartă `{tenant_id}`. Refuzul spune ce drept lipsește și cine îl dă.

    Nivelul stă pe funcție (`nivel_drept`): `GET /eu/drepturi` îl citește de aici, deci interfața ascunde
    exact ce refuză garda, fără o a doua listă."""
    if nivel not in _drepturi.NIVELURI:
        raise ValueError("nivel de drept necunoscut: %r" % (nivel,))

    def _verifica(request: Request, ctx=Depends(cere_cabinet)):
        try:
            with db.get_conn() as conn:
                _drepturi.verifica(conn, ctx, nivel, request.path_params.get("tenant_id"))
        except _erori.EroareDeDomeniu as e:
            raise _http_din(e)
        return ctx
    _verifica.nivel_drept = nivel
    return _verifica


# ICRD_AUDIT_LOG_V1 - activitate cabinete (portat din legacy /opt/iconta)
_AUDIT_SKIP_PATHS = ("/static", "/notificari/contor", "/favicon.ico",
                     "/.well-known")

def _inregistreaza_activitate(method, path, status, auth_header):
    if not auth_header or not auth_header.startswith("Bearer "):
        return
    if method == "OPTIONS":
        return
    if any(path.startswith(p) for p in _AUDIT_SKIP_PATHS):
        return
    token = auth_header[7:]
    try:
        ctx = auth_api.context_din_token(token)
    except Exception:
        return
    if not ctx.get("ok"):
        return
    uid = ctx.get("suport_de") or ctx.get("uid")   # [17.5-Z25, AC1034] vederea de suport e activitatea administratorului, nu a șefului de cabinet
    if not uid:
        return
    tenant_id = None
    m = _re_audit.match(r"^/tenants/(\d+)", path)
    if m:
        tenant_id = int(m.group(1))
    actiune = f"{method} {path}"
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                # [R79, 27.08.2026] `tenant_id` trece printr-o SUB-INTEROGARE, nu direct.
                # Instanta: la stergerea unei firme, randul asta se scrie la ~78 ms DUPA ce
                # tranzactia a comis - deci trimitea la o firma care nu mai exista. Fiecare firma
                # scoasa lasa exact un orfan; masurat pe primele doua, 67 -> 69.
                # Sub-interogarea intoarce NULL cand firma nu mai e, in ACELASI statement: nu se
                # adauga niciun drum dus-intors, iar fapta se pastreaza intreaga (cine, cand, ce a
                # cerut) - se pierde doar filtrarea pe o firma care nu mai exista.
                # De ce nu cheie straina cu ON DELETE SET NULL: masurat 27.08 - pe cele 10 tabele cu
                # `tenant_id NOT NULL` ar face stergerea IMPOSIBILA (NotNullViolation), iar pe cele
                # nullable ar RESPINGE randul de dupa stergere, nu l-ar trece pe NULL. Adica linia
                # de audit ar disparea in loc sa ramana orfana. Vezi R79.
                _repo.insert_public(cur, uid, tenant_id, actiune, _json_audit, status)
    except Exception as _e:
        _obs.esec_secundar("audit_log activitate", _e)  # inghitit, dar nu tacut (27.07.2026)

_METODE_MUTATIE = ("POST", "PUT", "DELETE", "PATCH")
from core import jurnal_actiuni as _jurnal_actiuni   # [17.5-L2, J1]


async def _jurnal_dupa_raspuns(request, status, ctx=None):
    """[17.5-L2, J1 A(c) / A(d)] Exportul reușit sau refuzul (403) unui utilizator autentificat: un eveniment de acces, într-o tranzacție proprie.
    O scriere eșuată nu strică răspunsul deja dat, dar nu e tăcută."""
    if ctx is None:
        auth = request.headers.get("authorization")
        if not (auth and auth.startswith("Bearer ")):
            return
        try:
            ctx = auth_api.context_din_token(auth[7:])
        except Exception:
            return
    if not (ctx and ctx.get("ok") and ctx.get("uid")):
        return
    if ctx.get("suport_de"):
        ctx = dict(ctx, uid=ctx["suport_de"], rol="superadmin")
    try:
        await _run_in_threadpool_audit(_jurnal_actiuni.dupa_raspuns, ctx, request.scope, status)
    except Exception as _e:
        _obs.esec_secundar("jurnalul acțiunilor (acces)", _e)


@app.middleware("http")
async def _autor_si_note_in_coada(request: Request, call_next):
    """[validare_note, comanda Costin 06.10.2026 pct.1] CEL MAI DIN INTERIOR middleware: pune AUTORUL cererii de modificare
    în `core/autor_cerere` (de acolo `db.get_conn` îl scrie pe conexiune, iar notele îl primesc ca `creat_de_id`), apoi —
    după un răspuns reușit pe `/tenants/{id}/…` — trimite în coada de validare notele ciornă pe care le-a scris un utilizator
    fără drept de validare. Un singur punct, pentru toate drumurile pe care se naște o notă. Eșecul intrării în coadă nu
    strică răspunsul cererii (nota există), dar nu e tăcut (`observare.esec_secundar`)."""
    if request.method not in _METODE_MUTATIE:
        response = await call_next(request)
        # [17.5-L2, J1 A(c) / A(d)] citirile nu se jurnalizează; numai exportul reușit și refuzul unei acțiuni protejate, pentru un utilizator
        # autentificat (tokenul se citește numai atunci)
        if response.status_code == 403 or (response.status_code < 400 and _jurnal_actiuni.sablon(request.scope) in _jurnal_actiuni.EXPORTURI_A):
            await _jurnal_dupa_raspuns(request, response.status_code)
        return response
    auth = request.headers.get("authorization")
    ctx = None
    if auth and auth.startswith("Bearer "):
        try:
            ctx = auth_api.context_din_token(auth[7:])
        except Exception:
            ctx = None
    if not (ctx and ctx.get("ok") and ctx.get("uid")):
        return await call_next(request)
    # [368] începutul cererii: notele născute în cerere au `creat_la` după el
    _de_la_cerere = _uc_coada.inceputul_scrierii()
    _tok = _autor_cerere.seteaza(ctx["uid"])
    _tok_ri = _autor_cerere.porneste_reincercarea()   # [368] notele vechi pe care cererea le-a deblocat
    _tok_j = _jurnal_actiuni.porneste(request.scope, ctx)   # [17.5-L2, J1/AC457] evenimentul cererii, în tranzacția ei (`db.get_conn`)
    try:
        response = await call_next(request)
        _reincercate = _autor_cerere.de_reincercat()
    finally:
        _jurnal_actiuni.opreste(_tok_j)
        _autor_cerere.opreste_reincercarea(_tok_ri)
        _autor_cerere.reseteaza(_tok)
    if response.status_code == 403 or (response.status_code < 400 and _jurnal_actiuni.sablon(request.scope) in _jurnal_actiuni.EXPORTURI_A):
        await _jurnal_dupa_raspuns(request, response.status_code, ctx)
    _m = _re_audit.match(r"^/tenants/(\d+)/", request.url.path)
    if _m and response.status_code < 400 and ctx.get("firm"):
        # [deficiența 368, decizia Costin 19.10.2026 „Se validează automat”] la o firmă în partidă simplă notele cererii se validează
        # automat, ca note interne (`uc_coada.note_interne`), ÎNAINTEA cozii; ecranul află din antete ce s-a validat și ce s-a refuzat
        # (`api.js` -> `r.interne` / `r.interneRefuzate`, spuse de `stareNota` / `pasNota`)
        try:
            _ni = await _run_in_threadpool_audit(_uc_coada.note_interne, int(_m.group(1)), int(ctx["uid"]), ctx["firm"], _de_la_cerere,
                                             _reincercate)
            import json as _json_ni
            from urllib.parse import quote as _quote_ni
            if _ni["interne"]:
                response.headers["X-Iconta-Note-Interne"] = _quote_ni(_json_ni.dumps(_ni["interne"], ensure_ascii=False))
            if _ni["refuzate"]:
                # în antet numai ce spune ecranul (eticheta, motivul): un antet de răspuns are loc puțin
                response.headers["X-Iconta-Note-Interne-Refuzate"] = _quote_ni(_json_ni.dumps(
                    [{k: x[k] for k in ("eticheta", "motiv")} for x in _ni["refuzate"]], ensure_ascii=False))
        except Exception as _e:
            _obs.esec_secundar("validarea notelor interne (partidă simplă)", _e)
    if response.status_code < 400:   # [08.10, decizia Costin U2] cardul nu așteaptă tura de 5 minute
        from core import firma_rezumat as _fr_fundal
        _fr_fundal.recalculeaza_in_fundal()
    if _m and response.status_code < 400 and ctx.get("firm"):
        try:
            _adaugate = await _run_in_threadpool_audit(_uc_coada.note_in_coada, int(_m.group(1)), int(ctx["uid"]), ctx["firm"])
            if _adaugate:
                # [deficiența 279, clasa] ecranul spunea „creată ca ciornă” despre o notă plecată singură la validare: răspunsul s-a
                # scris înainte ca nota să intre în coadă. Antetul îi spune ecranului ce a plecat (`api.js` -> `r.laValidare`).
                import json as _json_lv
                from urllib.parse import quote as _quote_lv
                response.headers["X-Iconta-La-Validare"] = _quote_lv(_json_lv.dumps([a["eticheta"] for a in _adaugate], ensure_ascii=False))
        except Exception as _e:
            _obs.esec_secundar("note pregatite in coada de validare", _e)
    if response.status_code < 400 and ctx.get("firm"):
        # [deficiența 284] o notă se validează din Registrul jurnal (`/tenants/…`) sau din coadă (`/coada/…`): după orice modificare
        # reușită a cabinetului, declarațiile de TVA care așteptau notele validate se generează din nou și intră în coadă. În fundal:
        # generarea + validatorul ANAF durează secunde, iar validarea notei nu le așteaptă (rezultatul vine prin notificare).
        _uc_coada.reia_in_fundal(int(ctx["firm"]))
    return response


@app.middleware("http")
async def _garda_dpa(request: Request, call_next):
    """[17.5-Z28, P8, AC1057, decizia E.3] Cererile spre datele firmelor așteaptă acordul de prelucrare: la un cabinet existent numai șeful
    e oprit (exportul, Termenii, suportul și contul propriu rămân deschise, `dpa.CAI_LIBERE`); la un cabinet nou, toată echipa. Serverul
    decide, nu ecranul: o sesiune deschisă dinainte sau un utilizator secundar trece prin aceeași gardă."""
    auth = request.headers.get("authorization")
    if auth and auth.startswith("Bearer "):
        from core import dpa as _dpa
        if not _dpa.cale_libera(request.url.path):
            # numai semnătura (fără citiri în bază): validarea întreagă a sesiunii o face dependența rutei; aici contează rolul și contul
            try:
                from core import nucleu as _nucleu
                _v = _nucleu.verifica_token(auth[7:], auth_api.cfg_secret("JWT_SECRET"))
                _p = _v.get("payload") or {}
                ctx = {"ok": bool(_v.get("ok")), "uid": _p.get("uid"), "rol": _p.get("rol"), "firm": _p.get("firm"), "preview": bool(_p.get("preview")),
                       "iat": _p.get("iat")}
            except Exception:
                ctx = None
            if ctx and ctx.get("ok") and ctx.get("rol") not in ("superadmin", "client") and not ctx.get("preview"):
                from starlette.concurrency import run_in_threadpool
                from core import uc_dpa as _udpa
                motiv = await run_in_threadpool(_udpa.refuz, ctx)
                if motiv:
                    from fastapi.responses import JSONResponse
                    return JSONResponse(status_code=403, content={"detail": motiv, "cod": "DPA_NEACCEPTAT"})
    return await call_next(request)


@app.middleware("http")
async def _preview_readonly_guard(request: Request, call_next):
    """[F-preview] Read-only enforcement pe BACKEND: un token de PREVIZUALIZARE portal blocheaza
    orice mutatie (POST/PUT/DELETE/PATCH -> 403); GET permis. La nivel de request (nu ascuns butoane
    in UI - UI-ul se ocoleste). Tokenul preview e emis de /tenants/{id}/acces-portal, marcat preview=True."""
    _crono.marca("mw_audit_intrare")
    if request.method in _METODE_MUTATIE and not (request.method == "POST" and request.url.path == "/auth/iesire"):
        auth = request.headers.get("authorization")
        if auth and auth.startswith("Bearer "):
            try:
                ctx = auth_api.context_din_token(auth[7:])
            except Exception:
                ctx = None
            if ctx and ctx.get("ok") and ctx.get("preview"):
                from fastapi.responses import JSONResponse
                return JSONResponse(status_code=403, content={
                    "detail": "Previzualizare: doar vizualizare. Acțiunile sunt dezactivate în modul de previzualizare."})
    return await call_next(request)


@app.middleware("http")
async def _audit_middleware(request: Request, call_next):
    _crono.marca("mw_edge")
    try:
        response = await call_next(request)
    except Exception:
        # [deficiența 317, comanda Costin 17.10.2026 7.2] o cădere a aplicației (excepție neprinsă -> 500) ieșea din `call_next` înaintea
        # jurnalului, deci alerta de sănătate n-o număra niciodată, iar un ANAF căzut (502, refuz scris de noi) da „eroare server”. Acum
        # căderea se scrie cu statusul 500 înainte să urce mai departe.
        try:
            path = request.url.path
            if not any(path.startswith(p) for p in _AUDIT_SKIP_PATHS):
                await _run_in_threadpool_audit(_inregistreaza_activitate, request.method, path, 500,
                                               request.headers.get("authorization"))
        except Exception:
            pass
        raise
    _crono.marca("intors_din_ruta")
    try:
        path = request.url.path
        if not any(path.startswith(p) for p in _AUDIT_SKIP_PATHS):
            auth = request.headers.get("authorization")
            await _run_in_threadpool_audit(
                _inregistreaza_activitate, request.method, path, response.status_code, auth)
    except Exception:
        pass
    return response

@app.middleware("http")
async def _edge_canonic_head(request: Request, call_next):
    # [P5, 10.09.2026] CEL MAI DIN AFARĂ middleware, deci aici pornește cronometrul. Inert fără
    # `ICONTA_CRONOMETRU=1`. Ordinea lanțului e citită din urma unei excepții, nu presupusă:
    # `_edge_canonic_head` -> `_audit_middleware` -> `_preview_readonly_guard` -> rută.
    _crono.porneste()
    # [www_canonic 15.08.2026] www.iconta.eu servea acelasi continut ca iconta.eu (200 pe ambele) -> duplicat SEO,
    # semnalul se imparte. Forma canonica = fara www (_GHID_BAZA, pe care se genereaza sitemap+canonical).
    # Redirect 301 PERMANENT, PASTREAZA calea+query (www.../ghid/x -> iconta.eu/ghid/x, nu radacina). In app,
    # nu in nginx (nginx trece Host $host la upstream, deci hostul ajunge aici; nginx-ul e sub sudo, prod).
    _canonic = _GHID_BAZA.split("://")[-1]              # "iconta.eu"
    host = (request.headers.get("host") or "").split(":")[0].lower()
    if host == "www." + _canonic:
        from fastapi.responses import RedirectResponse
        q = ("?" + request.url.query) if request.url.query else ""
        return RedirectResponse(_GHID_BAZA + request.url.path + q, status_code=301)
    # [head_ca_get 15.08.2026] FastAPI NU adauga HEAD la rutele GET -> 405. Googlebot foloseste HEAD ca sa verifice
    # daca pagina s-a schimbat inainte de a o descarca; 405 iroseste buget de crawl. Tratam HEAD ca GET la rutare;
    # uvicorn suprima corpul pe fir pentru cererea HEAD (raspunde doar cu headerele, inclusiv Content-Length).
    if request.method == "HEAD":
        request.scope["method"] = "GET"
    response = await call_next(request)
    # [comanda Costin 13.10.2026 pct.2d: „Exclude rutele aplicației din indexare (robots.txt + antetul X-Robots-Tag: noindex). Paginile
    # publice rămân indexabile.”] tot ce nu e suprafața publică (landing, ghiduri, termeni, sitemap, robots, resursele statice afară de
    # JS) poartă „noindex” — și când robots.txt e ignorat, iar un URL al aplicației ajunge totuși la un motor de căutare
    if not _pagina_publica_indexabila(request.url.path):
        response.headers["X-Robots-Tag"] = "noindex"
    return response


def _pagina_publica_indexabila(cale):
    """Suprafața publică indexabilă — aceeași ca allow-list-ul din `robots.txt` (`public_robots`)."""
    return (cale == "/" or cale == "/ghid" or cale.startswith("/ghid/") or cale == "/public/termeni" or cale == "/robots.txt"
            or bool(_ghid_re.fullmatch(r"/sitemap[\w-]*\.xml", cale)) or (cale.startswith("/static/") and not cale.startswith("/static/js/")))


# ICRD_CABINETE_CONSOLIDAT_V1
# ICRD_SANATATE_SERVER_V1
# ICRD_ALERTE_SANATATE_V1
# [lotul 13, 643] pragurile stau într-un singur loc (`core/alerta_load.py`): bucla de alertă și ecranul Sănătate server le citesc de acolo
_PRAG_RAM_PROCENT = _alerta_load.PRAG_RAM_PROCENT
_PRAG_DISC_PROCENT = _alerta_load.PRAG_DISC_PROCENT
#: [P6 val 3, 12.09.2026] Cate conexiuni sunt NORMALE nu mai e un numar ales, e o consecinta:
#: fiecare worker isi tine pool-ul lui. Era `20`, scris cand exista un singur proces cu pool maxim
#: 10 — iar la doi workeri ar fi devenit o ALARMA FALSA PERMANENTA, fiindca 2 x 10 atinge pragul
#: din prima clipa, cu aplicatia complet inactiva. Nu e o ipoteza: zborul de proba de pe portul
#: 8011 a pornit chiar o alerta (inerta, fiindca rulase fara cheia Brevo, dinadins).
#:
#: LA UN SINGUR WORKER FORMULA DA TOT 20. Adica schimbarea nu misca purtarea de azi — o face doar
#: sa se tina singura cand numarul de procese creste. `WEB_CONCURRENCY` e aceeasi variabila pe care
#: o citeste uvicorn pentru `--workers` (verificat empiric, nu presupus), deci numarul de instante
#: are UN singur loc unde e scris.
_WORKERI = max(1, int(os.environ.get("WEB_CONCURRENCY") or 1))
_PRAG_CONEXIUNI_DB = _alerta_load.prag_conexiuni_db(_WORKERI, db.config_din_env()["maxconn"])   # [lotul 13, 643] aceeași formulă, în alerta_load
_ALERTE_COOLDOWN_SEC = 3600

def _citeste_metrici_pentru_alerte():
    import os as _os
    import shutil as _shutil
    rezultat = {"ram_procent": None, "disc_procent": None, "load1": None, "load15": None, "teste": False,
                "cpu_count": _os.cpu_count() or 1, "conexiuni_db": None, "erori_noi": 0}
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for linie in f:
                k, v = linie.split(":", 1)
                info[k.strip()] = int(v.strip().split()[0])
        total_kb = info.get("MemTotal", 0)
        disp_kb = info.get("MemAvailable", 0)
        if total_kb:
            rezultat["ram_procent"] = round(100 * (1 - disp_kb / total_kb), 1)  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
    except Exception:
        pass
    try:
        total, folosit, liber = _shutil.disk_usage("/")
        rezultat["disc_procent"] = round(100 * folosit / total, 1)  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
    except Exception:
        pass
    try:
        _l = _os.getloadavg()
        rezultat["load1"], rezultat["load15"] = _l[0], _l[2]
    except Exception:
        pass
    # [6b] o rulare de teste pe server (pytest, plasa, uneltele vizuale) nu e o încărcare de alertat (core/alerta_load.py)
    rezultat["teste"] = bool(_rulari_teste.in_curs())
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                rezultat["conexiuni_db"] = _repo.select_pg_stat_activity(cur)[0]
                rezultat["erori_noi"] = _repo.select_public(cur)[0]
    except Exception as _e:
        _obs.esec_secundar("metrici sanatate: citire", _e)  # inghitit, dar nu tacut (27.07.2026)
    return rezultat

def _email_superadmin():
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                r = _repo.select_public_2(cur)
        return r[0] if r else None
    except Exception as _e:
        _obs.esec_secundar("email superadmin", _e)  # inghitit, dar nu tacut (27.07.2026)
        return None

def _poate_alerta(categorie):
    """REZERVA dreptul de a trimite alerta din categoria asta. `True` = trimite TU.

    [P6 val 1, 12.09.2026] Era un dictionar de modul, deci pragul de o ora se aplica de N ori cu
    N procese: aceeasi alerta pleca de N ori. E o rezervare si acum — ca inainte, apelul care
    raspunde `True` scrie si marca de timp —, dar intrebarea si scrierea sunt o SINGURA
    instructiune atomica in baza, deci din doua procese care incearca simultan castiga exact unul.

    La baza cazuta raspunde `False` si CONSEMNEAZA. Fara rezervare nu putem sti ca alt proces nu
    trimite chiar acum, iar a trimite «ca sa fim siguri» e chiar defectul pe care valul il inchide.
    Consecinta, declarata: cat timp baza e jos, alertele nu pleaca — semnalul pentru asta e
    deadman-ul de cron, care nu trece pe aici.
    """
    try:
        with db.get_conn() as conn:
            return _stare_part.rezerva_alerta(conn, categorie, _ALERTE_COOLDOWN_SEC)
    except Exception as _e:
        _obs.esec_secundar("rezervare alerta %s" % categorie, _e)  # inghitit, dar nu tacut
        return False

def _verifica_drift_p2():
    """[POST-P2 HARDENING] Driftul infrastructurii P2, verificat periodic și **read-only**.

    `verifica_infrastructura` apără momentul pornirii. Dacă după aceea cineva rulează
    `DROP TRIGGER` — o migrare externă, o mână pe `psql` —, aplicația ar afla abia la următoarea
    repornire, iar între timp rezumatele acelei firme ar rămâne `curent` fără ca nimic să le mai
    invalideze.

    **Detectează și alertează; NU repară.** O buclă care ar recrea singură triggerele ar șterge
    chiar semnalul: driftul ar dispărea din log, iar cauza n-ar mai fi căutată de nimeni.

    Rulează în bucla de sănătate care există deja (la 5 minute), **niciodată în calea de cerere**:
    o verificare per cerere ar întreba catalogul de zeci de ori pe secundă — exact felul de muncă
    pe care P2 a scos-o din cererea interactivă."""
    from core import firma_rezumat as _fr_h
    try:
        with db.get_conn() as conn:
            st = _fr_h.verifica_drift(conn)
    except Exception as _e:
        _obs.esec_secundar("verificare drift P2", _e)   # înghițit, dar nu tăcut
        return NEMASURAT
    if st["ok"] is False:   # [17.5-Q12, AC191] episodul (apariția / rezolvarea) îl hotărăște `_verifica_si_alerta`, nu o fereastră de o oră
        return ("Infrastructura P2 a derivat: %s"
                % " · ".join("%s %s" % (p["cod"], p["ce"]) for p in st["probleme"]))
    return None if st["ok"] is True else NEMASURAT


def _verifica_curs_bnr():
    """[460, comanda Costin 11.3 pct.1] Preluarea cursului BNR NU mai asteapta o factura: la fiecare ciclu al buclei de sanatate (lider,
    la 5 minute) golurile anului se umplu din arhiva BNR (`uc_curs_bnr.completeaza`, idempotent, cel mult o descarcare la 10 minute),
    apoi se spune daca tot lipseste cursul de care au nevoie operatiunile de azi (comunicat in ultima zi bancara dinaintea zilei, HG
    1/2016 pct.35 alin.(1)). -> constatarea alertei sau None."""
    from core import curs_bnr as _cb_s, uc_curs_bnr as _uc_cb_s
    try:
        _uc_cb_s.completeaza()
        with db.get_conn() as conn:
            st = _cb_s.stare_curs_zilei(conn)
    except Exception as _e:
        _obs.esec_secundar("curs BNR: completare / stare", _e)   # înghițit, dar nu tăcut
        return NEMASURAT
    if not st["lipsa"]:
        return None
    return ("Cursul BNR comunicat pe %s (de care au nevoie facturile în valută de azi) lipsește din aplicație; ultimul curs din "
            "aplicație e din %s" % (st["asteptat"], st["ultima_zi"] or "—"))


#: [17.5-Q12, AC191] o verificare care n-a putut măsura (eroare): nici anomalie, nici normal — episodul ei rămâne cum era
NEMASURAT = object()


def _verifica_si_alerta():
    """[17.5-Q12, AC191, decizia lui Costin] Alerta de sănătate pe EPISOADE: o notificare când o anomalie apare și una când se rezolvă; cât
    anomalia rămâne (oricâte verificări, după o repornire, din două procese deodată) nu mai pleacă nimic. Starea episodului e în bază
    (`repo_notificari_livrare.episod_*`, tranziții atomice), deci un singur câștigător pe cauză. Pragurile și regula „ținut, fără rulări de
    teste” rămân cele de dinainte (`core/alerta_load.py`); se schimbă numai când se trimite."""
    m = _citeste_metrici_pentru_alerte()
    constatari = {}   # categorie -> textul constatării (anomalie) sau None (măsurat, normal); lipsă = nemăsurat în ciclu
    for _cat, _fn in (("p2_infrastructura", _verifica_drift_p2), ("curs_bnr", _verifica_curs_bnr)):   # [460] cursul zilei lipsă
        _v = _fn()
        if _v is not NEMASURAT:
            constatari[_cat] = _v or None
    if m["disc_procent"] is not None:
        constatari["disc"] = (f"Disc folosit: {m['disc_procent']}% (prag {_PRAG_DISC_PROCENT}%)"
                              if m["disc_procent"] >= _PRAG_DISC_PROCENT else None)
    if m["erori_noi"] is not None:
        constatari["erori"] = (f"{_cate(m['erori_noi'], 'eroare', 'erori')} ale aplicației (500) în ultimele 10 minute"
                               if m["erori_noi"] > 0 else None)
    # ICRD_ISTORIC_SANATATE_V1 - salveaza instantaneu pentru grafice
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                _repo.insert_public_2(cur, m)
    except Exception as _e:
        _obs.esec_secundar("metrici sanatate: scriere", _e)  # inghitit, dar nu tacut (27.07.2026)
    # [6b, 15.10.2026] load: media pe 15 minute peste numărul de procesoare, ținută, fără rulări de teste — din istoric, nu dintr-o
    # singură măsurătoare (core/alerta_load.py). [296, 16.10.2026] La fel RAM-ul și conexiunile DB: un vârf care trece singur nu cere
    # nicio acțiune, deci nu pleacă.
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                istoric = _repo.metrici_recente(cur, _alerta_load.FARA_TESTE_MIN)
        if istoric:
            acum = istoric[-1][0]
            alerta, motiv = _alerta_load.de_alertat([(r[0], r[1], r[2]) for r in istoric], m["cpu_count"], acum)
            constatari["load"] = ("Load: " + motiv) if alerta else None
            alerta, motiv = _alerta_load.tinut([(r[0], r[3], r[2]) for r in istoric], _PRAG_RAM_PROCENT, acum, "RAM folosită", "%.0f%%")
            constatari["ram"] = motiv if alerta else None
            alerta, motiv = _alerta_load.tinut([(r[0], r[4], r[2]) for r in istoric], _PRAG_CONEXIUNI_DB, acum, "Conexiunile DB active")
            constatari["conexiuni_db"] = motiv if alerta else None
    except Exception as _e:
        _obs.esec_secundar("metrici sanatate: alerte tinute", _e)  # inghitit, dar nu tacut
    try:
        from core import repo_notificari_livrare as _rnl
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                alerte, rezolvate = _alerta_load.episoade(constatari, lambda c: _rnl.episod_incepe(cur, c), lambda c: _rnl.episod_se_incheie(cur, c))
            conn.commit()
    except Exception as _e:
        # fără starea episoadelor nu se poate ști dacă alt proces anunță chiar acum: nu se trimite „ca să fim siguri” (consemnat)
        _obs.esec_secundar("alerta sanatate: episoade", _e)
        return
    if not alerte and not rezolvate:
        return
    email = _email_superadmin()
    if not email:
        return
    html = ("<div style='font-family:sans-serif;font-size:15px;color:#111'>"
            + ("<p>Alertă sănătate server iConta.eu:</p><ul>" + "".join("<li>" + _esc_html(p) + "</li>" for p in alerte) + "</ul>" if alerte else "")
            + ("<p>Rezolvate:</p><ul>" + "".join("<li>" + _esc_html(p) + "</li>" for p in rezolvate) + "</ul>" if rezolvate else "")
            + "<p>Fiecare rând spune ce faci. O anomalie se anunță o dată, când apare, și o dată, când se rezolvă; vârfurile trecătoare "
              "(RAM, conexiuni, încărcare care scad singure) nu se trimit: le vezi în panoul „Sănătate server” din Panou Admin.</p></div>")
    # fara alerta: chiar asta e alerta (acelasi canal, Brevo) — esecul ramane in jurnal
    _obs.trimite_email_html_sau_semnaleaza("email alerta sanatate", email,
                                           "Alertă iConta.eu — sănătate server" if alerte else "iConta.eu — sănătate server: rezolvat", html, intern=True)

def _ciclu_sanatate():
    """Un ciclu al buclei de sanatate, cu mai multe procese in minte.

    [P6 val 3, 12.09.2026] Se despart doua lucruri care pana azi erau unul singur:
      · BATAIA si curatenia registrului se fac din FIECARE worker. Un registru care ar bate numai
        pentru lider ar declara moarte toate celelalte instante, iar bratul four-way ar raporta
        ca poarta HEAD un singur proces din patru.
      · MUNCA — metricile, verificarea de drift, alertele — o face DOAR liderul. Cu N workeri,
        `_verifica_si_alerta` ar scrie N randuri in `metrici_sanatate` la fiecare 5 minute si ar
        intreba catalogul de N ori. Alertele n-ar pleca de N ori (cooldownul e global din valul 1),
        dar munca s-ar face degeaba.

    Liderul se alege prin LEASE, nu prin `pg_try_advisory_lock`: acela s-ar lega de o CONEXIUNE,
    iar conexiunile vin dintr-un pool si se rotesc. Un lease expira singur, deci daca liderul moare
    urmatorul il preia fara ca nimeni sa curete nimic.
    """
    with db.get_conn() as conn:
        _instante.bate(conn)
        _instante.curata(conn)
        # [12.09.2026] Perechea lui `curata` pentru LEASE. Fara ea, dupa o repornire lease-ul
        # ramanea pe procesul mort pana la expirare (900 s), iar in tot acel timp munca de fundal
        # nu se facea deloc — masurat pe productie de doua ori. Bucla ruleaza un ciclu CHIAR LA
        # pornire, deci fereastra fara lider devine durata unei reporniri, nu un sfert de ora.
        _instante.retrage_liderul_mort(conn, "sanatate")
        sunt_lider = _instante.cere_lider(conn, "sanatate")
    if sunt_lider:
        try:
            from core import livrare_email
            livrare_email.ciclu()
        except Exception as exc:
            _obs.esec_secundar("Control livrări", exc, alerta=True)
        _verifica_si_alerta()
        # [deficiența 320, 17.10.2026] termenele de peste trei zile, o dată pe zi, pe instanța lider (`core/notificari_termene.py`)
        try:
            from core import notificari_termene as _nt
            _nt.ruleaza()
        except Exception as _e:  # noqa: BLE001 — bucla de sănătate nu se oprește; eșecul se semnalează
            _obs.esec_secundar("notificarea termenelor", _e)


async def _bucla_livrare_notificari():
    """[17.10.2026, lotul 7 pct.2.1] Notificările clopoțelului, după commit, pe canalul fiecărui om (`core/notificari.py`)."""
    import asyncio as _asyncio
    while True:
        try:
            await _run_in_threadpool_audit(_notificari.livreaza_in_asteptare)
        except Exception as e:  # noqa: BLE001 — bucla nu se oprește; eșecul se semnalează (o dată la `ICONTA_ALERTA_THROTTLE_MIN`)
            _obs.esec_secundar("bucla livrare notificari", e)
        await _asyncio.sleep(_notificari.INTERVAL_SEC)


async def _bucla_alerte_sanatate():
    import asyncio as _asyncio
    while True:
        try:
            await _run_in_threadpool_audit(_ciclu_sanatate)
        except Exception:
            pass
        await _asyncio.sleep(300)

@app.post("/admin/sanatate/test-alerta")
def admin_sanatate_test_alerta(ctx=Depends(cere_cabinet)):
    if ctx["rol"] != "superadmin":
        raise HTTPException(403, DOAR_ADMIN_ICONTA)
    email = _email_superadmin()
    if not email:
        raise HTTPException(500, "email superadmin negăsit")
    r = _obs.trimite_email_html(email, "TEST Alertă iConta.eu — sănătate server",   # [317] diacritice, ca alerta reală
        "<p>Test manual al alertei de sănătate. Dacă ai primit acest email, livrarea funcționează.</p>", intern=True)
    return {"trimis_catre": email, "rezultat": str(r)}

@app.get("/admin/sanatate/istoric")
def admin_sanatate_istoric(ore: int = 24, ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_sanatate_istoric(ore, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/admin/sanatate")
def admin_sanatate(ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_sanatate(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# === ANUNTURI CABINET === # anunturi_v1
class AnuntIn(BaseModel):
    mesaj: str
    cabinet_id: Optional[int] = None  # None = toate cabinetele
    data_afisare: Optional[str] = None  # [F103] None = imediat
    segment: Optional[str] = None
    cabinet_ids: Optional[list] = None
    tenant_ids: Optional[list] = None

@app.post("/admin/anunturi")
def admin_anunt_creeaza(date: AnuntIn, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_admin.admin_anunt_creeaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/anunturi")   # [lotul 13, 646 c] trimiterile: către cine, citit sau nu, retrase
def admin_anunturi_lista(ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_admin.admin_anunturi_lista(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/anunturi/{lot}/retrage")   # [lotul 13, 646 c] anunțul nu se mai arată cabinetelor care nu l-au citit
def admin_anunt_retrage(lot: int, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_admin.admin_anunt_retrage(lot, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/admin/alerte-fiscale")  # [F103 partea 2] propunerile monitorului pentru anunturi
def admin_alerte_fiscale(ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_admin.admin_alerte_fiscale(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/admin/alerte-fiscale/{aid}/tratat")  # [F103 partea 2]
def admin_alerta_tratata(aid: int, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_admin.admin_alerta_tratata(aid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/eu/anunturi")
def eu_anunturi(ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_anunturi(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/eu/anunturi/{aid}/confirma")
def eu_anunt_confirma(aid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_anunt_confirma(aid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/admin/activitate/cabinete")
def admin_activitate_cabinete(ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_activitate_cabinete(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class SuspendareIn(BaseModel):   # [lotul 13, 645] motivul din lista fixă (`uc_admin.MOTIVE_SUSPENDARE`) + nota internă opțională
    motiv: Optional[str] = None
    nota_interna: Optional[str] = None


@app.post("/admin/cabinete/{firm_id}/suspenda")
def admin_cabinet_suspenda(firm_id: int, date: SuspendareIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_cabinet_suspenda(firm_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/admin/cabinete/{firm_id}/reactiveaza")
def admin_cabinet_reactiveaza(firm_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_cabinet_reactiveaza(firm_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class CabinetDeTestIn(BaseModel):   # [715.1, 14.3] marcajul „cabinet de test”
    de_test: bool


@app.post("/admin/cabinete/{firm_id}/de-test")
def admin_cabinet_de_test(firm_id: int, date: CabinetDeTestIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_cabinet_de_test(firm_id, date.de_test, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/activitate/cabinet/{firm_id}")
def admin_activitate_cabinet(firm_id: int, limita: int = 200, ctx=Depends(cere_cabinet)):
    try:
        return _uc_admin.admin_activitate_cabinet(firm_id, limita, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class StergereCabinetIn(BaseModel):
    confirmare: str


class CerereStergereIn(BaseModel):  # [F200b] cabinetul DEPUNE o cerere; NU executa
    confirmare_nume: str
    motiv: Optional[str] = None


@app.post("/gdpr/sterge-cabinet/{cabinet_id}/previzualizare")  # [F200] GDPR art.17 pas 1 (superadmin)
def gdpr_sterge_previzualizare(cabinet_id: int, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_gdpr.gdpr_sterge_previzualizare(cabinet_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/gdpr/sterge-cabinet/{cabinet_id}/executa")  # [F200] GDPR art.17 pas 2 (superadmin, confirmare typed-back)
def gdpr_sterge_executa(cabinet_id: int, date: StergereCabinetIn, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_gdpr.gdpr_sterge_executa(cabinet_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/gdpr/export-cabinet")  # [F199] GDPR art.20 portabilitate — export complet cabinet
def gdpr_export_cabinet(cabinet_id: Optional[int] = None, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        _zip, cab = _uc_gdpr.gdpr_export_cabinet(cabinet_id, ctx)
        return Response(content=_zip, media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="gdpr-export-cabinet-%s.zip"' % cab})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/gdpr/cerere-stergere")  # [F200b] GDPR art.17 — cabinetul DEPUNE o cerere; superadmin executa. NU sterge nimic.
def gdpr_cerere_stergere(date: CerereStergereIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_gdpr.gdpr_cerere_stergere(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/capacitate")  # [p70_capacitate] panou capacitate (doar patron)
def capacitate_panou(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_capacitate.capacitate_panou(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tipare")  # [p72_tipare] educatie pe tipare (doar patron)
def tipare_panou(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tipare.tipare_panou(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tipare/ai")  # [F120] analiza generativa AI peste tiparele de respingere (doar patron)
def tipare_ai_panou(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tipare.tipare_ai_panou(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  MODELE intrare
# ============================================================
class SetareFactorIn(BaseModel):
    actiune: str
    parola: str = ""
    cod: str = ""
    activare: str = ""


class LoginIn(BaseModel):
    cod_factor: Optional[str] = None
    email: str
    parola: str
    cod_acces: Optional[str] = None  # [beta_gate_v1] poarta beta

class RegisterIn(BaseModel):
    email: str
    parola: str
    nume_cabinet: str
    nume: Optional[str] = None
    prenume: Optional[str] = None
    cui: Optional[str] = None  # register_primul_tenant_v1
    accept_termeni: bool = False  # [termeni_v1] bifa obligatorie, validata pe BACKEND
    invitatie: Optional[str] = None  # [14.10.2026, comanda Costin pct.3] conturile noi de cabinet NUMAI prin invitație
    turnstile: Optional[str] = None   # [257] tokenul widgetului Cloudflare Turnstile (anti-roboți), validat pe server
    telefon: Optional[str] = None     # [17.10.2026, lotul 7 pct.2.2] opțional; se confirmă abia din Setări cont -> Notificări

class ConfirmareIn(BaseModel):
    token: str

class ModInregistrareIn(BaseModel):
    mod: str

class InvitatieIn(BaseModel):
    email: str

class DeclaratieIn(BaseModel):
    tenant_id: int
    an: int
    luna: Optional[int] = None
    trim: Optional[int] = None
    cota: Optional[float] = None
    manual: Optional[dict] = None
    date_extra: Optional[dict] = None
    ca_an_precedent_eur: Optional[float] = None
    obligatii: Optional[list] = None   # [formular_manual_d710] corectiile D710 (direct in body, nu DB)

class TenantNou(BaseModel):
    nume: str
    cui: Optional[str] = None
    tip_firma: str = "srl"  # [tip_firma_v1] srl (partida dubla) / pfa (partida simpla); [AC859] ong = asociație / fundație (OMFP 3103/2017, partidă dublă)
    # [comanda Costin 04.10.2026 pct.3] emailul clientului, VERIFICAT ÎNAINTE de crearea firmei: o adresă care
    # aparține unui cont cu alt rol se refuză pe câmp, iar firma nu se creează pe jumătate
    email_client: Optional[str] = None

class TenantEdit(BaseModel):
    nume: Optional[str] = None
    cui: Optional[str] = None

class LinieIn(BaseModel):
    descriere: str
    cantitate: float
    pret_unitar: float
    cota_tva: Optional[float] = None   # None -> potrivire automata / eroare la lipsa (fara valoare implicita)
    um: str = "buc"
    categorie_tva: Optional[str] = None   # [274b] categoria liniei cu 0% a unei facturi emise

class FacturaIn(BaseModel):
    numar: str
    data_emitere: str
    directie: str               # "emisa" | "primita"
    linii: list[LinieIn]
    client_id: Optional[int] = None
    tert_nume: Optional[str] = None
    tert_cui: Optional[str] = None
    data_scadenta: Optional[str] = None
    moneda: str = "RON"
    status: str = "emisa"
    tert_tara: str = "RO"                       # [B1 D300] cod ISO 2 litere partener (IC/export)
    tip_operatiune: str = "normal"             # [B1 D300] normal|avans|regularizare_avans
    furnizor_tva_incasare: bool = False        # [B1 D300] doar pe primite (deducere amanata)
    categorie_331: Optional[str] = None        # [274b] emise: categoria produsului când o linie e „taxare_inversa” (codul D394)

class ClientIn(BaseModel):
    nume: str
    cui: Optional[str] = None
    adresa: Optional[str] = None
    email: Optional[str] = None
    telefon: Optional[str] = None
    oras: Optional[str] = None
    judet: Optional[str] = None
    cod_postal: Optional[str] = None
    status: str = "activ"
    afiliat: bool = False   # [lotul 10, 428] persoană afiliată (CF art.7 pct.26) -> regulile generale de exigibilitate (art.282 alin.(6) lit.d)
    tara: Optional[str] = None   # [17.5-F155, AC326] țara declarată a partenerului (None = urmează codul fiscal)

class ClientEdit(BaseModel):
    nume: Optional[str] = None
    cui: Optional[str] = None
    adresa: Optional[str] = None
    email: Optional[str] = None
    telefon: Optional[str] = None
    oras: Optional[str] = None
    judet: Optional[str] = None
    cod_postal: Optional[str] = None
    status: Optional[str] = None
    afiliat: Optional[bool] = None   # [lotul 10, 428] bifa „persoană afiliată (Cod fiscal art.7 pct.26)”
    tara: Optional[str] = None   # [17.5-F155, AC326] țara declarată a partenerului; refuzată când contrazice codul fiscal sau județul

class FurnizorIn(BaseModel):   # [lotul 11, decizia 10.3] fișa furnizorului (localitatea și județul citite de D406 / D394)
    nume: str
    cui: Optional[str] = None
    adresa: Optional[str] = None
    email: Optional[str] = None
    telefon: Optional[str] = None
    oras: Optional[str] = None
    judet: Optional[str] = None
    cod_postal: Optional[str] = None
    status: str = "activ"

class FurnizorEdit(BaseModel):
    nume: Optional[str] = None
    cui: Optional[str] = None
    adresa: Optional[str] = None
    email: Optional[str] = None
    telefon: Optional[str] = None
    oras: Optional[str] = None
    judet: Optional[str] = None
    cod_postal: Optional[str] = None
    status: Optional[str] = None

class SalariatIn(BaseModel):
    nume: str
    prenume: Optional[str] = None
    cnp: Optional[str] = None
    data_angajare: Optional[str] = None
    # [decizia Costin 07.10, pct.4] „aceeași regulă ca pe ecran”: tip_norma, scutit_contrib_minim și functie_baza fără implicit —
    # lipsa se refuză cu câmpul numit (`salariati_api.valideaza`), nu devine „intreaga” / „Nu” / „Da” în locul omului
    tip_norma: Optional[str] = None
    ore_zi: Optional[float] = None
    salariu_brut: float = 0
    persoane_intretinere: int = 0
    judet_casa: Optional[str] = None
    scutit_contrib_minim: Optional[bool] = None
    motiv_exceptare: Optional[int] = None
    cor: Optional[str] = None
    tichet_masa_valoare: Optional[float] = None  # [F133]
    iban: Optional[str] = None  # [F134] cont beneficiar pt plata pe card
    functie_baza: Optional[bool] = None  # [3c · CF art.77(1)] deducerea personala doar la functia de baza; cerută explicit
    # [19.10.2026, găsit la 412] ecranul „Salariat nou” le trimitea, modelul nu le avea: pydantic le ignora TACIT (clasa R51) —
    # data încetării, data nașterii și copiii școlarizați (deducerile suplimentare, CF art.77) se pierdeau la creare
    data_incetare: Optional[str] = None
    data_nastere: Optional[str] = None
    copii_scolarizati: Optional[int] = None
    declaratie_copii: Optional[bool] = None
    # [412] contractul individual de muncă pe fișă — Legea 53/2003 art.12 (durata), art.16 alin.(1) (formă scrisă: nr. și dată)
    tip_contract: Optional[str] = None
    nr_cim: Optional[str] = None
    data_cim: Optional[str] = None

class SalariatEdit(BaseModel):
    nume: Optional[str] = None
    prenume: Optional[str] = None
    cnp: Optional[str] = None
    data_angajare: Optional[str] = None
    # [R51] Lipsea, iar ecranul o trimitea: pydantic o ignora TACIT si ruta raspundea 200.
    # Backendul o sustine pe tot restul drumului (_CAMPURI_API, validare, „in serviciu").
    data_incetare: Optional[str] = None
    tip_norma: Optional[str] = None
    ore_zi: Optional[float] = None
    salariu_brut: Optional[float] = None
    valabil_din: Optional[str] = None  # [salariu_edit] data efectiva a schimbarii de salariu (implicit azi)
    inlocuieste: Optional[bool] = None  # [salariul în timp] înlocuirea EXPLICITĂ a salariului de la o dată deja în istoric
    persoane_intretinere: Optional[int] = None
    judet_casa: Optional[str] = None
    activ: Optional[bool] = None
    scutit_contrib_minim: Optional[bool] = None
    motiv_exceptare: Optional[int] = None
    cor: Optional[str] = None
    tichet_masa_valoare: Optional[float] = None  # [F133]
    iban: Optional[str] = None  # [F134] cont beneficiar pt plata pe card
    functie_baza: Optional[bool] = None  # [3c · CF art.77(1)]
    # [lotul 10, observația „SalariatEdit” din lotul 9] „Salariat nou” le are (C67), dar corectarea le arunca TACIT (clasa R51): data
    # nașterii, copiii școlarizați și declarația părintelui — deducerile suplimentare CF art.77 alin.(10) lit.a / lit.b și alin.(12)
    data_nastere: Optional[str] = None
    copii_scolarizati: Optional[int] = None
    declaratie_copii: Optional[bool] = None
    tip_contract: Optional[str] = None  # [412] CIM pe fișă (Legea 53/2003 art.12, art.16 alin.(1))
    nr_cim: Optional[str] = None
    data_cim: Optional[str] = None
    # [lot 19 pct.4c] lista COMPLETĂ a suspendărilor fără drepturi salariale (CFP / suspendare) — înlocuiește setul
    # existent; [{data_inceput, data_sfarsit, tip: "cfp"|"suspendare", temei?}]. Absentă = neatinsă.
    suspendari: Optional[list] = None

class MigrareValideazaIn(BaseModel):
    cui_uri: list[str]

class MigrareFirma(BaseModel):
    cui: str
    denumire: str

class MigrareImportaIn(BaseModel):
    firme: list[MigrareFirma]

class MigrareStatusIn(BaseModel):
    strat: str
    stare: str
    nota: str = ""

class VectorIn(BaseModel):  # [p82_vector]
    regim_fiscal: Optional[str] = None  # [regim] partida simpla -> NULL valid; Optional doar ca sa nu pice la boundary
    platitor_tva: Optional[bool] = None  # obligatoriu (ca operatiuni_ic) -> None respins in salveaza cu TVA_LIPSA, fara default tacit False. Vezi DECIZII 23.07.
    tip_decont: Optional[str] = None
    operatiuni_ic: Optional[bool] = None   # obligatoriu la migrare (ca tip_decont) -> None respins in salveaza, fara default tacit
    inreg_art317: Optional[bool] = None   # [art.317] CF art.317; [lotul 07.10 B] None = neales, cerut la D301 (nu „Nu” tacit)
    tva_data_inceput: Optional[str] = None   # [tva_inceput] data inreg. in scopuri de TVA (ISO 'YYYY-MM-DD'); ceruta contabilului cand ANAF n-o are
    art317_de_la: Optional[str] = None   # [AC851] data înregistrării art. 317 (perioada «317» din vectorul fiscal); None = nedeclarată
    d112_periodicitate: Optional[str] = None   # [AC863] opțiunea D112 (lunar / trimestrial), cu data de început
    d112_de_la: Optional[str] = None

class ProdusPotrivesteIn(BaseModel):  # [p97_produse_rute]
    document_ai: Optional[UUID] = None
    denumire: str
    articol: bool = False   # [deficiența 274a] linia are articol de stoc: cota vine numai din nomenclator
    # [lot 19 pct.4d] `platitor_tva` NU mai vine din corp (implicit True -> 21% propus unui neplatitor): ruta il citeste
    # din profilul firmei. Un camp trimis de un client vechi e ignorat de pydantic.

class ProdusCreeazaIn(BaseModel):
    denumire: str
    um: str = "buc"
    pret_unitar: Optional[float] = None  # [06.10.2026 pct.1b] lipsa = „fără preț” (nomenclatorul îl ține 0, iar propunerea îl sare)
    cota_tva: Optional[float] = None  # daca lipseste -> AI potriveste
    categorie: Optional[str] = None
    confirmat: bool = False
    # [lotul 11, 449] categoria cotei 0% (produse_api.CATEGORII_PRODUS) și bunul cu taxare inversă (codul D394)
    categorie_tva: Optional[str] = None
    categorie_331: Optional[str] = None

class ProdusUpdateIn(BaseModel):
    denumire: Optional[str] = None
    um: Optional[str] = None
    pret_unitar: Optional[float] = None
    cota_tva: Optional[float] = None
    categorie: Optional[str] = None
    confirmat: Optional[bool] = None
    categorie_tva: Optional[str] = None   # [lotul 11, 449] None = neschimbat, "" = golit
    categorie_331: Optional[str] = None

class LinieEmitereIn(BaseModel):  # [p104_emitere_rute]
    descriere: str
    um: str = "buc"
    cantitate: float = 1
    pret_unitar: Optional[float] = None  # [comanda Costin 06.10.2026 pct.1b] fără preț implicit: lipsa se refuză lângă câmp (linii_campuri_lipsa)
    cota_tva: Optional[float] = None  # None -> potrivire automata (nomenclator/AI)
    cota_propusa: Optional[float] = None  # [05.10.2026 pct.3] cota propusă automat; diferită de cota_tva -> jurnal „propus → ales”
    articol_id: Optional[int] = None  # [punte_stoc_v1] F172: leaga linia de stoc (CV); None = serviciu
    cont_venit: Optional[str] = None  # [DECIZII 64] cont de venit explicit pe linie: escape cand clasificarea nu poate decide si emiterea s-ar bloca
    categorie_tva: Optional[str] = None  # [274b] categoria liniei cu 0% (core/categorii_tva.CATEGORII), obligatorie la plătitor
    centru_cost_id: Optional[int] = None  # [lotul 13, 536] centrul de cost al liniei (gol = fără centru); contarea îl duce pe rândul de venit

class EmitereIn(BaseModel):
    document_ai: Optional[UUID] = None
    tip: str = "factura"  # factura|proforma|aviz
    linii: List[LinieEmitereIn]
    tert_nume: Optional[str] = None
    tert_cui: Optional[str] = None
    tert_adresa: Optional[str] = None
    client_id: Optional[int] = None
    data_emitere: Optional[str] = None
    data_scadenta: Optional[str] = None
    moneda: str = "RON"
    curs_manual: Optional[float] = None
    data_curs_manual: Optional[str] = None  # [R130] data la care cursul manual a fost comunicat
    pleaca_marfa: Optional[bool] = None  # [punte_stoc_v1] F172 poarta: DA descarca gestiunea, NU doar fiscal
    tert_tara: str = "RO"               # [B1 D300] cod ISO 2 litere partener (emise IC/export)
    tip_operatiune: str = "normal"      # [B1 D300] normal|avans|regularizare_avans (avans exigibil la emitere)
    # [decizia A 02.10.2026] factura emisă pe baza bonului fiscal (HG 1/2016 pct.97 alin.(1): „conform bon fiscal nr./data”)
    bon_fiscal_nr: Optional[str] = None
    bon_fiscal_data: Optional[str] = None
    categorie_331: Optional[str] = None  # [274b] categoria produsului cu taxare inversă (codul D394), cerută când o linie e „AE”
    tert_oras: Optional[str] = None      # [274b] localitatea clientului din afara României (BT-77 la livrarea intracomunitară)
    # [17.5-Q12, F045] ecranul „Emite factură” cere adresa beneficiarului (Cod fiscal art.319 alin.(20) lit.f): refuzul ei vine cu celelalte
    # refuzuri ale facturii, de pe server, înainte de emitere. Căile fără ecran (recurente, WooCommerce, API) nu-l trimit și rămân neschimbate.
    cere_adresa_beneficiar: bool = False
    tert_judet: Optional[str] = None     # [274b] regiunea clientului din afara României (BT-79)
    dovada_transport: Optional[bool] = None  # [lotul 12, C84] răspunsul la „Ai dovada transportului?” (livrarea intracomunitară de bunuri)
    # [17.5-F7, AC204] bifa „Partener persoană fizică fără cod fiscal” din Emite factură: excepția explicită a lui
    # `facturi_api.cere_cod_partener` (fără ea, factura fără codul fiscal al partenerului se refuză, ca înainte)
    tert_pf: bool = False
    # [17.5-K56, AC793] «Regularizare avans»: avansul încasat prin bancă (linia de extras) și partea lui consumată de această factură
    avans_extras_id: Optional[int] = None
    avans_casa_id: Optional[int] = None
    # [17.5-K62, AC844] alegerea contului de venit implicit la prima factură cu linie liberă (701 / 704 / 707), scrisă odată cu factura
    cont_venit_implicit_ales: Optional[str] = None
    # [17.5-K63, AC844] cererea vine din ecranul «Emite factură» (alegerea interactivă se cere numai acolo); căile automate și API-ul fără
    # acest marcaj folosesc rezerva canalului (707) la implicitul gol, fără să schimbe opțiunea firmei
    din_ecran: bool = False
    avans_baza: Optional[float] = None
    avans_tva: Optional[float] = None

class NumerotareIn(BaseModel):
    serie: Optional[str] = None
    numar_start: Optional[int] = None

# ── MODELELE DE SALVARE ALE IMPORTURILOR (14.10.2026, comanda Costin „Importul din SAGA”, verbatim în DECIZII) ──────────────
# Ecranul trimite înapoi rândurile primite la previzualizare. Un model care nu se potrivește cu ce produce `extrage` e un defect
# de CLASĂ, nu de câmp: C23 (`iban` lipsă -> IBAN-ul pierdut tăcut, FastAPI aruncă un câmp necunoscut), C24 (`amortizat: float`
# pe un `None` -> 422 pe tot importul), C25 (`avertisment: list[str]` pe afirmații -> 422). Regula de acum:
# - modelul poartă NUMAI datele de scris; ce calculează previzualizarea (validități, avertismente, amortizarea la zi) NU se mai
#   citește din cerere — serverul îl RECALCULEAZĂ la scriere (câmpurile în plus se ignoră);
# - `rand_fisier` = rândul din fișier, ca refuzul de la salvare să numească același rând ca previzualizarea.
# Gard: `core/test_import_modele_salvare.py` — ieșirea fiecărui `extrage` trece prin modelul rutei ei, fără pierderi.
CHEI_PREVIZUALIZARE_IMPORT = frozenset({"stare", "motive", "semnale",   # [17.5-A4, AC611] puse de ecranul previzualizării, nu date
    # [AC949] ce calculează previzualizarea și ecranul trimite înapoi pe rând; serverul recalculează la scriere. Fără ele, salvarea
    # salariaților, asociaților, mijloacelor fixe și a istoricului de declarații era refuzată la orice fișier
    "cnp_valid", "cnp_motiv", "cor_denumire", "functie",     # salariați (funcția se păstrează prin codul COR), asociați
    "amortizat_calculat", "semnale_extra",                   # mijloace fixe
    "tip_cunoscut", "anuala", "perioada"})                   # istoric declarații


class RandImport(BaseModel):
    """[17.5-A4, AC611] Rândul unui import: o cheie necunoscută se refuză numită (422 cu rândul și cheia), înaintea oricărei scrieri,
    fiindcă validarea întregului corp precede salvarea. Cheile de prezentare pe care ecranul de previzualizare le pune pe rând
    (starea, motivele, semnalele) nu sunt date și se lasă deoparte."""
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _fara_chei_de_previzualizare(cls, date):
        if isinstance(date, dict):
            return {k: v for k, v in date.items() if k not in CHEI_PREVIZUALIZARE_IMPORT}
        return date


class SoldRand(RandImport):
    cont: str
    denumire: str = ""
    debit: float = 0
    credit: float = 0
    rand_fisier: Optional[int] = None   # [8.2 pct.4] rândul din fișier, de la previzualizare
    # [425] soldul la 1 ianuarie și rulajele anului (fără soldul inițial), când balanța le are; None = numai solduri finale
    si_debit: Optional[float] = None
    si_credit: Optional[float] = None
    rulaj_debit: Optional[float] = None
    rulaj_credit: Optional[float] = None

class SolduriIn(BaseModel):
    randuri: list[SoldRand]
    data_referinta: Optional[str] = None     # [C22] cerută la scriere (`solduri_api.data_balantei`); lipsa -> 422 numit
    inlocuieste: bool = False                # [426] confirmarea înlocuirii balanței existente; fără ea -> 409 cu totalurile
    metoda_stoc: Optional[str] = None        # [425] cerută când balanța are sold pe 371 și firma n-are metoda declarată
    analitic_117: Optional[str] = None       # [527.1] cerut când balanța are sold pe sinteticul 117, fără analitic: 1171 / 1172 / 1174
class DocumentPreluatRand(RandImport):          # [lotul 12, 252] factura deschisă a partenerului, din forma pe facturi
    numar: str
    data: str
    scadenta: Optional[str] = None
    suma: float
    rand_fisier: Optional[int] = None
    tva_la_incasare: Optional[bool] = None   # [252, 12.3 pct.5] coloana „TVA la încasare”; None = nespus -> regimul firmei la data facturii
    tva_fisier: Optional[float] = None       # [lotul 13, 252, decizia Costin 13.1] suma TVA din fișier; None = se calculează, „de verificat”
class PartenerRand(RandImport):
    cont: str
    cui: str = ""
    denumire: str = ""
    debit: float = 0
    credit: float = 0
    rand_fisier: Optional[int] = None
    documente: Optional[list[DocumentPreluatRand]] = None   # [252] None = forma pe solduri (soldul întreg devine documentul)
    tva_la_incasare: Optional[bool] = None   # [252, 12.3 pct.5] forma pe solduri: pe documentul „Sold la <data>”
    tva_fisier: Optional[float] = None       # [lotul 13, 252, decizia Costin 13.1] forma pe solduri: suma TVA a soldului întreg
class ParteneriIn(BaseModel):
    randuri: list[PartenerRand]
    data_referinta: Optional[str] = None
    inlocuieste: bool = False                # [426, clasa] confirmarea înlocuirii soldurilor existente; fără ea -> 409 cu totalurile
class SalariatRand(RandImport):
    nume: str = ""
    prenume: str = ""
    cnp: str = ""
    data_angajare: Optional[str] = None
    tip_norma: str = ""     # [Q11] fara default tacit; [420] lipsa din fișier -> propunere editabilă pe ecran, marcată de verificat
    norma_ore_luna: bool = False                 # [14.10] SAGA „Norma pe zi” = 0 (ore pe lună): rândul se refuză numit
    functie_baza: Optional[bool] = None          # [decizii 07.10 pct.4] cerut explicit; [420] lipsa din fișier -> propunere „Da” editabilă
    scutit_contrib_minim: Optional[bool] = None  # idem
    ore_zi: float = 0
    salariu_brut: float = 0
    persoane_intretinere: int = 0
    judet_casa: str = ""
    cor: str = ""
    iban: str = ""                               # [C23] contul de salariu (SEPA); lipsea -> IBAN-ul importat se pierdea
    de_verificat: list[str] = []                 # [14.10, decizia Costin pct.3–4] câmpurile venite fără valoare din fișier
    rand_fisier: Optional[int] = None
class SalariatiImportIn(BaseModel):
    randuri: list[SalariatRand]
    inlocuieste: bool = False                # [426, clasa] confirmarea actualizării fișelor existente (același CNP); fără ea -> 409
class AsociatRand(RandImport):
    nume: str = ""
    cnp: str = ""
    cota: float = 0
    cota_beneficii: Optional[float] = None   # [17.5-K1, AC502] cota de beneficii / pierderi; lipsă = aceeași cu cota de capital
    tip: str = "fizica"
    rand_fisier: Optional[int] = None
class AsociatiImportIn(BaseModel):
    randuri: list[AsociatRand]
    # [lot 19 pct.4e] data de la care noua structura e valabila (cesiune): cea veche se arhiveaza pentru D205
    # (Legea 31/1990 art.67 alin.(6)). Absenta = corectura a structurii curente.
    data_cesiune: Optional[str] = None
    inlocuieste: bool = False                # [426, clasa] confirmarea corecturii peste asociații existenți; fără ea -> 409
class MijlocFixRand(RandImport):
    cod: str = ""
    denumire: str = ""
    valoare: float = 0
    rezidual: float = 0
    dnf_luni: int = 0
    data_pif: Optional[str] = None
    metoda: Optional[str] = "liniara"   # [361] None = metodă necunoscută (rândul se respinge numit, nu devine tăcut liniar)
    metoda_brut: Optional[str] = None
    data_pif_brut: Optional[str] = None
    cont_imobilizare: str = ""   # [Q13] fara default tacit 2131 (extrage lasa gol intentionat, DS cap.17); gol = neclasificat -> lit.c
    cont_amortizare: str = ""    # [362] gol -> contul corespunzător contului de imobilizare (`cont_amortizare_asteptat`)
    destinatie_cd: bool = False  # [C24] CF art.20 alin.(1) lit.b); lipsea din model -> bifa C&D se pierdea la salvare
    amortizat_preluat: Optional[float] = None   # [359] amortizarea cumulată din registrul vechi, la data preluării
    data_preluare: Optional[str] = None
    rand_fisier: Optional[int] = None
class MijloaceFixeImportIn(BaseModel):
    randuri: list[MijlocFixRand]
    inlocuieste: bool = False                # [426, clasa] confirmarea înlocuirii registrului existent; fără ea -> 409 cu valorile
class IstoricDeclRand(RandImport):
    tip: str = ""
    an: int = 0
    luna: Optional[int] = None   # [C25] anuala fara luna -> 12 la scriere; lunara fara luna -> refuz numit
    data_depunere: Optional[str] = None
    rand_fisier: Optional[int] = None
    suma: Optional[int] = None        # [377] suma declarată (D100), în lei
    suma_brut: Optional[str] = None   # celula din fișier, ca o sumă necitită să se respingă numită, nu să dispară
    data_brut: Optional[str] = None
class IstoricDeclImportIn(BaseModel):
    randuri: list[IstoricDeclRand]
    inlocuieste: bool = False                # [426, clasa] confirmarea înlocuirii istoricului preluat; fără ea -> 409 cu perioadele

class CoadaIn(BaseModel):
    tenant_id: int
    tip: str
    an: int
    luna: Optional[int] = None
    trim: Optional[int] = None
    manual: Optional[dict] = None
    obligatii: Optional[list] = None   # [C2, 07.10.2026] corecțiile D710 — ca la generare (DeclaratieIn), altfel coada primea D710 gol
    cota: Optional[float] = None
    date_extra: Optional[dict] = None
    ca_an_precedent_eur: Optional[float] = None
    inceput_la: Optional[str] = None  # [p15] ISO, momentul deschiderii formularului
    motiv_trecere: Optional[str] = None  # trecerea EXPLICITA peste un verdict care nu e `valid`
    inlocuieste: Optional[int] = None  # [297 + 299, 17.10.2026] elementul activ pe care declarația generată acum îl înlocuiește
    amprenta_validata: Optional[str] = None  # [17.5-K5, AC438] amprenta XML-ului validat la pasul 2; coada refuză un XML schimbat după validare

class RespingeIn(BaseModel):
    motiv: str = ""   # [313, 17.10.2026] gol numai la renunțarea la propria declarație (fără validarea în doi); altfel obligatoriu

class AprobaMaiMulteIn(BaseModel):
    """[08.10.2026, decizia Costin pct.3 la §6 S6] „Coada de validare permite validarea mai multor note deodată (Z-urile vin zilnic).”"""
    ids: List[int]


class DepuneIn(BaseModel):
    motiv_trecere: Optional[str] = None  # [R41] trecere explicită peste verdict lipsă/stătut/cu erori
    spv_index: Optional[str] = None
    # [supervizor, 02.09.2026] Confirmările constatărilor CERTE de pe firma și perioada care se
    # depune: `[{amprenta, motiv}]`. Amprenta leagă confirmarea de o nepotrivire ANUME — o cifră
    # schimbată o invalidează, o reformulare nu.
    confirmari: Optional[list] = None


# ============================================================
#  AUTH
# ============================================================
# [R138] Faptul „ce e o adresa de email" traieste in `core/common`, nu aici. Numele vechi
# ramane, ca sa nu se schimbe apelantul, dar nu mai poarta el definitia.
# [login_lockout_v1] esecuri per CONT (email); per-IP ramane la nginx (iconta_auth 5r/m).
# [P6 val 1, 12.09.2026] Era `_login_fail = {}`, un dictionar la nivel de modul. Purta o DECIZIE
# DE SECURITATE — blocarea unui cont — care se pierdea la fiecare repornire si pe care al doilea
# proces n-o vedea (masurat: cinci esecuri pe A, `blocat=False` pe B). Iar `_login_blocat` facea
# CITESTE-FILTREAZA-SCRIE peste acelasi dictionar, deci esecurile concurente se pierdeau unul pe
# altul: 4326 din 5000 la k=10 fire x 500 runde. Acum: un RAND per esec, un COUNT cu fereastra in
# `WHERE`. Contractul e acelasi — cinci esecuri in cincisprezece minute.
# Fiecare functie isi deschide tranzactia EI, scurta. Loginul deschide oricum conexiuni separate
# pentru autentificare si pentru audit; una tinuta peste toti pasii ar fi exact clasa C5.
def _login_blocat(email):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._login_blocat` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._login_blocat(email)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
def _login_esec(email):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._login_esec` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._login_esec(email)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
def _login_reset(email):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._login_reset` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._login_reset(email)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/auth/iesire")
def auth_iesire(authorization: str = Header(...), ctx=Depends(cere_context)):
    if not auth_api.revoca_token(authorization[7:]):
        raise HTTPException(503, "Ieșirea nu a fost confirmată. Încearcă din nou după actualizare.")
    return {"ok": True}


@app.post("/auth/reinnoieste")
# [comanda Costin 05.10.2026 pct.1a] sesiunea vie se reînnoiește cât se lucrează (tokenul expira la 24 h, în mijlocul facturii).
def auth_reinnoieste(ctx=Depends(cere_context)):
    try:
        return _uc_auth.reinnoieste(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/auth/login")
def login(date: LoginIn, request: Request):
    try:
        return _uc_auth.login(date, ip=_ip_autentificare(request))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/securitate/factor")
def factor_cont(date: SetareFactorIn, request: Request, ctx=Depends(cere_cabinet)):
    from core import factor_cabinet
    from fastapi.responses import JSONResponse
    try:
        return JSONResponse(factor_cabinet.setare(ctx,date,_ip_autentificare(request)), headers={"Cache-Control":"no-store"})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/auth/register")
def register(date: RegisterIn, request: Request):
    try:
        return _uc_auth.register(date, ip=_ip_client(request))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [15.10.2026, „Lotul 4”, verbatim în DECIZII] înregistrarea liberă cu confirmarea emailului + comutatorul ei
@app.get("/public/inregistrare")
def inregistrare_stare():
    """Ce vede vizitatorul la „Client nou”: înregistrarea liberă e deschisă? (+ jetonul formularului, dacă da)."""
    try:
        return _uc_auth.inregistrare_stare()
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/public/confirma-inregistrare")
def confirma_inregistrarea(date: ConfirmareIn, request: Request):
    """Clicul pe linkul din emailul de confirmare: abia acum se creează contul, acordul termenilor și firma."""
    try:
        return _uc_auth.confirma_inregistrarea(date.token, ip=_ip_client(request))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/setari/inregistrare")
def setare_inregistrare_citeste(ctx=Depends(cere_rol("superadmin"))):
    """Comutatorul „Înregistrare: liberă, cu confirmarea emailului / numai prin invitație” (cine și când l-a schimbat)."""
    try:
        return _uc_auth.setare_inregistrare_citeste(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/inregistrari-neconfirmate")
def inregistrari_neconfirmate(ctx=Depends(cere_rol("superadmin"))):
    """[deficiența 282] Cererile de înregistrare neconfirmate: data, cabinetul, emailul, trimiterea confirmării, expirarea linkului."""
    try:
        return _uc_auth.inregistrari_neconfirmate(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/inregistrari-neconfirmate/{cerere_id}/retrimite")
def inregistrare_retrimite(cerere_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[deficiența 282] „Retrimite confirmarea”: link nou, valabil din nou."""
    try:
        return _uc_auth.retrimite_confirmarea(cerere_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/admin/setari/inregistrare")
def setare_inregistrare_scrie(date: ModInregistrareIn, ctx=Depends(cere_rol("superadmin"))):
    """Schimbă modul înregistrării, fără publicare."""
    try:
        return _uc_auth.setare_inregistrare_scrie(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [14.10.2026, comanda Costin pct.3, verbatim în DECIZII „Lotul 2”] conturile noi de cabinet numai prin invitație
@app.post("/admin/invitatii")
def invitatie_creeaza(date: InvitatieIn, ctx=Depends(cere_rol("superadmin"))):
    """Invită un email să-și creeze contul de cabinet (link valabil 14 zile, o singură folosire)."""
    try:
        return _uc_auth.invitatie_creeaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/invitatii/{invitatie_id}/retrage")   # [lotul 13, 646 e] linkul invitației retrase nu mai creează cont
def invitatie_retrage(invitatie_id: int, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_auth.invitatie_retrage(invitatie_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/invitatii")
def invitatii_lista(ctx=Depends(cere_rol("superadmin"))):
    """Invitațiile trimise, fără tokenuri."""
    try:
        return _uc_auth.invitatii_lista(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/public/invitatie/{token}")
def invitatie_stare(token: str):
    """Starea unei invitații (emailul invitat, valabilitatea) — ecranul de înregistrare o citește înainte de formular."""
    try:
        return _uc_auth.invitatie_stare(token)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  TENANȚI — firmele la care userul are acces
# ============================================================
@app.get("/tenants")
def tenants(inactive: bool = False, ctx=Depends(cere_cabinet)):
    """`inactive=true` cuprinde ȘI firmele dezactivate — altfel o firmă dezactivată ar ieși din
    listă fără nicio cale de întoarcere. [R72]"""
    try:
        return _uc_tenants.tenants(inactive, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/firme-scoase")
def firme_scoase(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[R72] Urma firmelor scoase din portofoliu — CITITĂ, nu doar scrisă.

    Fără ruta asta, `public.firme_scoase` ar fi a doua instanță, în aceeași zi, a clasei
    declarate dimineață la `urme-portal`: *scrisă, necitită de om*. După o ștergere, ea e
    singura dovadă că firma a existat.
    """
    try:
        return _uc_firme_scoase.firme_scoase(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/scoatere")
def tenant_scoatere_previzualizare(tenant_id: int, ctx=Depends(cere_cabinet), ecran: bool = False):
    """[R72] Ce se întâmplă dacă firma se scoate: are evidență sau nu, și ce anume s-a găsit.
    Se citește ÎNAINTE de apăsare — un refuz care apare abia după apăsare e o surpriză."""
    try:
        from core import tenant_stergere
        previzualizare = _uc_tenants.tenant_scoatere_previzualizare(tenant_id, ctx)
        return tenant_stergere.pentru_ecran(previzualizare) if ecran else previzualizare
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class FirmaActivareIn(BaseModel):
    activ: bool


def _acces_pentru_activare(conn, rol, firm, tenant_id):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._acces_pentru_activare` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._acces_pentru_activare(conn, rol, firm, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/activare")
def tenant_activare(tenant_id: int, date: FirmaActivareIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[R72] Dezactivează / reactivează firma. O firmă CU evidență nu se șterge — iese din listă
    pe calea asta, iar documentele ei rămân.

    [R83] Poarta e `_acces_pentru_activare`, nu `auth_api.schema_tenant`: aia cere `activ = true`,
    ceea ce făcea reactivarea imposibilă. Vezi funcția pentru de ce excepția stă aici și nu acolo.

    IDEMPOTENT, decis explicit (JJ1): a cere activarea unei firme deja active **nu e o eroare**.
    `comuta_activ` întoarce `{"schimbat": false}` și nu scrie nimic — nici rând, nici audit. Motivul
    e al ecranului: butonul se poate apăsa de două ori, iar o a doua apăsare care ar da eroare ar
    arăta ca un defect acolo unde nu e niciunul. Un refuz se păstrează pentru ce **nu se poate
    face**, nu pentru ce **e deja făcut**."""
    try:
        return _uc_tenants.tenant_activare(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class NumeAlesIn(BaseModel):
    alege: str


@app.post("/tenants/{tenant_id}/nume-ales")
def tenant_nume_ales(tenant_id: int, date: NumeAlesIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[R77] Alegerea între denumirea din aplicație și cea de la ANAF. **Amândouă** ramurile scriu:
    a păstra pe a ta e un act, nu absența unuia."""
    try:
        return _uc_tenants.tenant_nume_ales(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}")
def tenant_scoate(tenant_id: int, confirmare: str = "", ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[R72] Scoate din portofoliu o firmă FĂRĂ evidență. Confirmarea e CUI-ul, nu numele:
    instanța care a produs restanța sunt două firme cu ACELAȘI nume."""
    try:
        return _uc_tenants.tenant_scoate(tenant_id, confirmare, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}")
def tenant_detalii(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.tenant_detalii(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants")
def tenant_creeaza(date: TenantNou, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.tenant_creeaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [client_acces_v1] acces client la portal: creare cont + email cu parola temporara
class ClientAccesIn(BaseModel):
    email: str
    nume: str = ""
    mesaj: str = ""  # client_mesaj_v1

@app.get("/tenants/{tenant_id}/avansuri-disponibile")
def avansuri_disponibile(tenant_id: int, moneda: str, data: str, cui: str = "", nume: str = "", ctx=Depends(cere_cabinet)):
    from datetime import date
    from core import uc_comun, avans_bancar
    try:
        zi = date.fromisoformat(data)
        schema = uc_comun._schema_sau_404(ctx, tenant_id)
        with db.get_conn(schema) as conn:
            return {"avansuri": avans_bancar.lista(conn, cui, moneda, zi, nume)}
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/tenants/{tenant_id}/client-acces")
def client_acces_lista(tenant_id: int, ctx=Depends(cere_rol("admin_firma", "angajat"))):
    try:
        return _uc_tenants.client_acces_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/client-acces")
def client_acces_creeaza(tenant_id: int, date: ClientAccesIn,
                         ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.client_acces_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class ActivareIn(BaseModel):
    token: str
    parola: str

# === MAGIC LINK === # magic_link_v1
# [token_hash_v1] Tokenurile de acces (magic-link + activare) se stocheaza DOAR ca hash sha256:
# un dump/backup nu mai permite impersonarea. Clarul traieste doar in link (email). Mecanica = ca la reset.
def _hash_tok(t):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._hash_tok` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._hash_tok(t)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _pune_token(cur, tok, user_id, interval_sql):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._pune_token` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._pune_token(cur, tok, user_id, interval_sql)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class MagicCereIn(BaseModel):
    email: str

from core.uc_comun import _TERMENI_PATH  # noqa: E402  [P7 lot 2] definitia a plecat in use-case

def _termeni_versiune(txt):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._termeni_versiune` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._termeni_versiune(txt)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _termeni_public_md(txt):
    """Randeaza fisierul PUBLIC, dar ELIMINA ce fisierul insusi marcheaza intern: nota 'de eliminat
    inainte de publicare', pasajele [AVOCAT: ...] si Anexa interna (pentru avocat). Cand textul se
    finalizeaza (notele scoase manual) filtrarea devine no-op -> fisierul ramane inlocuibil fara cod."""
    out, in_anexa = [], False
    for ln in txt.split("\n"):
        s = ln.strip()
        if s.startswith("## Anex") and "intern" in s.lower():
            in_anexa = True
        if in_anexa:
            continue
        if s.startswith("> **Not") and "intern" in s.lower():
            continue
        if s.startswith(">") and "[AVOCAT:" in s:
            continue
        out.append(ln)
    return "\n".join(out)

_TERMENI_PAGINA = """<!doctype html><html lang="ro" class="pagina-publica"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Termeni și condiții - iConta.eu</title>
<link rel="stylesheet" href="/static/stil.css">
<style>
body{background:#f4f6f9;margin:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#1d3a5f;line-height:1.6}
.tc-bara{display:flex;align-items:center;gap:10px;padding:14px 22px;background:#1d3a5f;color:#fff;font-weight:600}
.tc-bara a{color:#fff;text-decoration:none}
.tc-wrap{max-width:820px;margin:0 auto;padding:30px 22px 90px}
.tc-wrap h1{font-size:1.7rem;margin:.2em 0 .3em}
.tc-wrap h2{font-size:1.2rem;margin:1.6em 0 .4em}
.tc-wrap p,.tc-wrap li{color:#33445a}
.tc-wrap a{color:#1d4ed8}
.tc-wrap blockquote{border-left:3px solid #b9c2cf;margin:1em 0;padding:.2em 0 .2em 14px;color:#5b6b7c;background:#eef4fd}
.tc-wrap hr{border:none;border-top:1px solid #dbe1ea;margin:1.6em 0}
.tc-inapoi{margin-top:44px}
</style></head><body class="pagina-publica">
<div class="tc-bara"><a href="/">iConta.eu</a><span>&middot; Termeni și condiții</span></div>
<main class="tc-wrap">%(corp)s<p class="tc-inapoi"><a href="/">&larr; Inapoi la iConta.eu</a></p></main>
</body></html>"""

@app.get("/public/termeni")  # [termeni_v1] markdown->HTML DIN FISIER (inlocuibil fara cod); exclude notele interne marcate in fisier
def public_termeni():
    import markdown as _md
    try:
        txt = open(_TERMENI_PATH, encoding="utf-8").read()
    except Exception:
        raise HTTPException(404, "Termenii nu sunt disponibili momentan.")
    corp = _md.markdown(_termeni_public_md(txt), extensions=["extra", "sane_lists"])
    return Response(content=_TERMENI_PAGINA % {"corp": corp}, media_type="text/html; charset=utf-8")

#: [17.5-A4, AC656] politica de confidențialitate publică: același randament ca termenii (Markdown din fișier, înlocuibil fără cod)
_CONFIDENTIALITATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "lansare", "CONFIDENTIALITATE.md")
_CONFIDENTIALITATE_PAGINA = _TERMENI_PAGINA.replace("Termeni și condiții", "Politica de confidențialitate")


@app.get("/public/confidentialitate")  # [17.5-A4, AC656] GDPR art. 12–14: informarea, publică, legată din înregistrare lângă termeni
def public_confidentialitate():
    import markdown as _md
    try:
        txt = open(_CONFIDENTIALITATE_PATH, encoding="utf-8").read()
    except Exception:
        raise HTTPException(404, "Politica de confidențialitate nu e disponibilă momentan.")
    corp = _md.markdown(txt, extensions=["extra", "sane_lists"])
    return Response(content=_CONFIDENTIALITATE_PAGINA % {"corp": corp}, media_type="text/html; charset=utf-8")

# [268, Lotul 5] linkul „Dezabonează-te” din subsolul fiecărui email: GET arată confirmarea, POST dezabonează (și ținta antetului
# List-Unsubscribe-Post). Semnătura din link (`s`) e autentificarea: dezabonează numai adresa pentru care a fost făcută.
@app.get("/public/dezabonare")
def public_dezabonare(e: str = "", s: str = ""):
    cod, pagina = _uc_public.dezabonare_pagina(e, s)
    return Response(content=pagina, status_code=cod, media_type="text/html; charset=utf-8")


@app.post("/public/dezabonare")
def public_dezabonare_confirma(e: str = "", s: str = ""):
    cod, pagina = _uc_public.dezabonare_confirma(e, s)
    return Response(content=pagina, status_code=cod, media_type="text/html; charset=utf-8")


@app.get("/public/config")  # [beta_gate_v1] doar STAREA portii (bool), NU valoarea codului
def public_config():
    return {"beta": False}   # [beta_gate SCOS 14.08] acces liber - campul de cod nu mai apare


class ResetCereIn(BaseModel):
    email: str

class ResetSeteazaIn(BaseModel):
    token: str
    parola: str

def _ip_autentificare(request):
    # Uvicorn interpretează XFF numai de la proxy-urile autorizate. În rest contează peer-ul.
    peer = request.client.host if request.client else "?"
    if peer in ("127.0.0.1", "::1"):
        return request.headers.get("x-real-ip") or peer
    return peer


def _ip_client(request):
    # [xff_realip_v1] nginx suprascrie X-Real-IP cu $remote_addr (nefalsificabil); primul hop XFF e
    # controlat de client -> citim X-Real-IP, altfel ULTIMUL hop XFF (adaugat de nginx), altfel peer TCP.
    xr = request.headers.get("x-real-ip")
    if xr:
        return xr.strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "?"
def _rate_limit_email(cheie, request, maxreq=_stare_part.PRAG_RITM,
                      fereastra=_stare_part.FEREASTRA_RITM_SEC):
    """Anti-spam per IP, NUMARAT IN BAZA. Implicit 5 cereri / 15 min.

    [E1, 14.09.2026] Forma dinainte tinea cate un dictionar in memoria procesului — `_reset_rate`,
    `_cui_rate`, `_magic_rate` — iar docstringul ei scria premisa: «in-memory, single worker».
    Premisa a murit la **P6 valul 3**, cand unitatea a primit `WEB_CONCURRENCY=2`: cu doua procese,
    fiecare cu dictionarul lui, pragul efectiv era DUBLU, iar la fiecare publicare contoarele se
    goleau. Numararea trece unde e si blocarea la autentificare, din 12.09 si din acelasi motiv.

    Ce NU s-a schimbat, si e probat: pragurile (5, respectiv 10 la `/public/verifica-cui`),
    fereastra de 900 s, si raspunsul — acelasi `429`, acelasi text.

    `cheie` numeste limitatorul (`"reset_parola"`, `"magic_link"`, `"verifica_cui"`), nu mai e un
    dictionar. Conexiunea e a ei si se inchide imediat: garda sta INAINTEA tranzactiei rutei, deci
    nu tine nimic peste munca ei.
    """
    ip = _ip_client(request)
    with db.get_conn() as conn:
        incape = _stare_part.ritm_incape(conn, cheie, ip, maxreq=maxreq, fereastra_sec=fereastra)
    if not incape:
        raise HTTPException(429, "Prea multe cereri. Încearcă din nou peste câteva minute.")
def _rate_limit_reset(request):
    _rate_limit_email("reset_parola", request)

@app.post("/public/reset-parola/cere")  # [reset_parola_v1] "Am uitat parola" cabinet — raspuns IDENTIC (anti-enumerare), rate-limited
def reset_parola_cere(date: ResetCereIn, request: Request):
    _rate_limit_reset(request)
    try:
        return _uc_public.reset_parola_cere(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/public/reset-parola/seteaza")  # [reset_parola_v1] valideaza tokenul (single-use), seteaza parola, invalideaza sesiunile
def reset_parola_seteaza(date: ResetSeteazaIn):
    try:
        return _uc_public.reset_parola_seteaza(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/public/magic-link")
def magic_link_cere(date: MagicCereIn, request: Request):
    """Trimite link de logare fara parola. Raspuns identic indiferent daca emailul exista (fara enumerare)."""
    _rate_limit_email("magic_link", request)
    try:
        return _uc_public.magic_link_cere(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class MagicLoginIn(BaseModel):
    cod_factor: Optional[str] = None
    token: str

@app.post("/public/magic-login")
def magic_login(date: MagicLoginIn, request: Request):
    try:
        return _uc_public.magic_login(date, ip=_ip_autentificare(request))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/public/activare")
def activare_cont(date: ActivareIn):
    try:
        return _uc_public.activare_cont(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/client-acces/{user_id}")
def client_acces_revoca(tenant_id: int, user_id: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.client_acces_revoca(tenant_id, user_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/acces-portal")  # [F-preview] previzualizare portal client din cabinet
def acces_portal_preview(tenant_id: int, ctx=Depends(cere_drept(_drepturi.CITIRE))):
    """Emite un token de PREVIZUALIZARE (read-only, tab-local) pentru portalul clientului firmei.
    Cabinetul vede exact ce vede clientul, fara sa poata scrie (guard pe backend, nu doar UI).
    Necesita un cont de client al firmei (rol=client in user_tenants); daca nu exista -> 400 cu indrumare."""
    try:
        return _uc_tenants.acces_portal_preview(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}")
def tenant_actualizeaza(tenant_id: int, date: TenantEdit,                         ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.tenant_actualizeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  MIGRARE CABINET — validare CUI la ANAF + import în masă
# ============================================================
@app.post("/migrare/valideaza")
def migrare_valideaza(date: MigrareValideazaIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """Verifică o listă de CUI-uri la ANAF; întoarce denumirea + status (+ cifra de control, + deja în portofoliu — 341 / 342)."""
    try:
        return _uc_migrare.migrare_valideaza(date.cui_uri, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/migrare/fisier")
def migrare_fisier(fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """Primește un CSV/XLSX, extrage CUI-urile și le validează la ANAF."""
    continut = _octetii(fisier)
    try:
        cui_uri = anaf_api.extrage_cui_din_fisier(continut, fisier.filename or "")
    except Exception as e:
        raise HTTPException(400, f"fișier ilizibil: {e}")
    if not cui_uri:
        # [lotul 6] „0 rezultate" arata identic cu „fisierul n-a fost citit".
        raise HTTPException(422, "Din fișierul %s nu s-a putut citi niciun cod fiscal. "
                                 "Se așteaptă un CSV sau un XLSX cu o coloană de CUI-uri "
                                 "— un fișier necitit nu e un fișier gol."
                                 % (fisier.filename or "trimis",))
    # [393, lotul 9] același drum ca CUI-urile lipite: cifra de control înainte de ANAF și portofoliul (`_uc_migrare.cui_de_trimis` /
    # `rezultate_validare`)
    curatate, ignorate = anaf_api.separa_cui(cui_uri)
    invalide, de_intrebat = _uc_migrare.cui_de_trimis(curatate, din_fisier=True)
    try:
        rez = anaf_api.valideaza_cui(de_intrebat) if de_intrebat else []
    except Exception as e:
        raise HTTPException(502, anaf_api.mesaj_indisponibil(e))   # [303 + 317]
    return _uc_migrare.rezultate_validare(rez, curatate, ignorate, invalide, ctx)


@app.post("/migrare/incarca")
def migrare_incarca(fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """Primește un fișier (.csv/.xlsx), extrage CUI-urile și le validează la ANAF."""
    continut = _octetii(fisier)
    try:
        cui_uri = anaf_api.extrage_cui_din_fisier(continut, fisier.filename or "")
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not cui_uri:
        # [lotul 6] idem — aceeasi clasa, a doua cale.
        raise HTTPException(422, "Din fișierul %s nu s-a putut citi niciun cod fiscal. "
                                 "Se așteaptă un CSV sau un XLSX cu o coloană de CUI-uri "
                                 "— un fișier necitit nu e un fișier gol."
                                 % (fisier.filename or "trimis",))
    # [393, lotul 9] același drum ca CUI-urile lipite: cifra de control înainte de ANAF și portofoliul (`_uc_migrare.cui_de_trimis` /
    # `rezultate_validare`)
    curatate, ignorate = anaf_api.separa_cui(cui_uri)
    invalide, de_intrebat = _uc_migrare.cui_de_trimis(curatate, din_fisier=True)
    try:
        rez = anaf_api.valideaza_cui(de_intrebat) if de_intrebat else []
    except Exception as e:
        raise HTTPException(502, anaf_api.mesaj_indisponibil(e))   # [303 + 317]
    return dict(_uc_migrare.rezultate_validare(rez, curatate, ignorate, invalide, ctx), extrase=len(cui_uri))


@app.post("/migrare/importa")
def migrare_importa(date: MigrareImportaIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """Creează câte un tenant pentru fiecare firmă selectată. Sare peste CUI-uri deja în portofoliu."""
    try:
        return _uc_migrare.migrare_importa(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/migrare/status")
def migrare_status_citeste(ctx=Depends(cere_cabinet)):
    """Starea fiecărui strat de migrare + reminderul (straturi în lucru)."""
    try:
        return _uc_migrare.migrare_status_citeste(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/migrare/straturi")
def migrare_straturi_aplicabile(tip_firma: str = "srl", tenant_id: int | None = None, ctx=Depends(cere_cabinet)):
    # [lotul 6] `tip_firma=ceva-ce-nu-exista` intorcea lista INTREAGA de straturi, ca si cum ar fi
    # raspunsul pentru tipul ala. Un nomenclator nerecunoscut nu se rotunjeste la „toate".
    _TIPURI_FIRMA = ("srl", "pfa", "ii", "ong", "sa")
    if tip_firma not in _TIPURI_FIRMA:
        raise HTTPException(422, nomenclator_cerut("tip_firma", _TIPURI_FIRMA))
    """[p_pfa_rip 20.07] Straturile de migrare aplicabile unui regim (srl/pfa).
    Sursa unica de adevar = migrare_api.straturi_pentru (filtreaza pe STRATURI_META),
    ca meniul per-firma sa nu reinventeze in JS ce strat apartine carui regim.
    [371, lotul 9] Cu `tenant_id`: straturile FIRMEI (regimul ei și, la Rețete, HoReCa), aceeași regulă ca `/migrare/firme`."""
    if tenant_id is not None:
        try:
            return _uc_migrare.straturi_firmei(tenant_id, ctx)
        except _erori.EroareDeDomeniu as e:
            raise _http_din(e)
    return {"straturi": migrare_api.straturi_pentru(tip_firma)}


@app.get("/migrare/firme")
def migrare_firme_strat(strat: str, ctx=Depends(cere_cabinet)):
    """[deficiența 371, comanda Costin 8.2] Firmele portofoliului cărora li se aplică stratul (`migrare_api.straturi_pentru`, după regimul
    fiecărei firme) — lista din Migrare cabinet pentru pașii care se fac pe o firmă (Import RIP, Articole și stoc inițial, Rețete)."""
    if strat not in migrare_api.STRATURI:
        raise HTTPException(422, nomenclator_cerut("strat", migrare_api.STRATURI))
    return _uc_migrare.migrare_firme_strat(strat, ctx)


@app.get("/migrare/firma/{tenant_id}")
def migrare_stare_firma(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[lotul 13, comanda Costin 13.1 — 662, 663, 664, 580, 584] Starea pașilor de preluare ai FIRMEI (nu ai cabinetului), derivată din
    datele ei: `{pasi: {strat: {stare, eticheta, detaliu, exista, comportament}}, urmatori, incepe_preluarea}` (`uc_migrare.stare_preluare_firma`).
    Aceleași drepturi ca ecranul migrării (`/migrare/status`); firma trebuie să fie în portofoliul utilizatorului."""
    try:
        return _uc_migrare.stare_preluare_firma(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/migrare/aplicatii")
def migrare_aplicatii(ctx=Depends(cere_cabinet)):
    """[270, 15.10.2026] Aplicațiile din care se migrează (SAGA, WinMentor, Ciel, SmartBill), fiecare cu `activa` DERIVAT (are
    cel puțin un pas al cărui export îl citește iConta.eu) și exportul de scos pe fiecare pas citit — sursa unică
    `core/aplicatii_migrare.py`. Aceleași drepturi ca ecranul migrării (`/migrare/status`)."""
    return {"aplicatii": aplicatii_migrare.registru()}


@app.post("/migrare/status")
def migrare_status_seteaza(date: MigrareStatusIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """Marchează un strat 'gata' sau 'in_lucru' (cu notă obligatorie la in_lucru)."""
    try:
        return _uc_migrare.migrare_status_seteaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  MIGRARE STRAT 2 — SOLDURI INIȚIALE (per firmă)
# ============================================================

# [P2, 08.09.2026] CITIREA PORTOFOLIULUI — o singură interogare, indiferent câte firme.
# Măsurat înainte: cele trei rute de mai jos făceau 2 conexiuni și 3–4 interogări PER FIRMĂ
# (la 1000 de firme: ~2.000 de conexiuni, 3.000–4.000 de interogări, ~1 s fiecare).
#: [deficiența 368, comanda Costin 8.2] aspectul rezumatului -> stratul de migrare (`migrare_api.STRATURI_META`): lista unui strat arată
#: numai firmele cărora li se aplică (un PFA nu apare la Solduri, Solduri parteneri, Asociați, Plan de conturi — „184 de conturi, populat”)
_STRAT_ASPECT = {"solduri": "solduri", "plan_conturi": "plan_conturi", "vector": "vector_fiscal", "parteneri": "solduri_parteneri",
                 "salariati": "salariati", "asociati": "asociati", "mijloace_fixe": "mijloace_fixe"}


def _portofoliu_din_model(ctx, aspect, implicit):
    """`[(firma, date, prospetime)]` pentru firmele utilizatorului cărora li se aplică stratul, dintr-un singur `SELECT`.

    `implicit` e valoarea arătată când rezumatul lipsește — și **nu tace**: prospețimea spune
    `lipseste`, deci ecranul poate arăta că firma așteaptă recalcularea, nu o valoare inventată."""
    from core import firma_rezumat as _fr
    with db.get_conn() as conn:
        firme = auth_api.tenantii_userului(conn, ctx["uid"])
        strat = _STRAT_ASPECT[aspect]
        firme = [f for f in firme if strat in migrare_api.straturi_pentru(f.get("tip_firma"))]
        ids = [f.get("id") for f in firme]
        model = _fr.citeste(conn, ids, [aspect])
    out = []
    for f in firme:
        st = (model.get(f.get("id")) or {}).get(aspect) or {
            "date": None, "stare": _fr.LIPSESTE, "calculat_la": None,
            "versiune_sursa": None, "versiune_curenta": 0}
        out.append((f, dict(st.get("date") or implicit),
                    {"stare": st["stare"], "calculat_la": st["calculat_la"]}))
    return out

@app.get("/migrare/solduri")
def migrare_solduri_status(ctx=Depends(cere_cabinet)):
    """Lista firmelor cabinetului cu status solduri (are/n-are, câte conturi)."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "solduri",
                                             {"are_solduri": False, "randuri": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_solduri": bool(d.get("are_solduri")), "randuri": d.get("randuri") or 0,
                    "prospetime": prosp})
    return {"firme": out}

@app.get("/migrare/plan-conturi")  # [p95_plan_conturi] lista firmelor cu numar de conturi in plan
def migrare_plan_conturi_status(ctx=Depends(cere_cabinet)):
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "plan_conturi", {"conturi": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "nr_conturi": d.get("conturi") or 0, "prospetime": prosp})
    return {"firme": out}
@app.get("/tenants/{tenant_id}/plan-conturi")  # [p95_plan_conturi] cauta/listeaza conturile firmei
def tenant_plan_conturi_lista(tenant_id: int, q: Optional[str] = None, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.tenant_plan_conturi_lista(tenant_id, q, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# [p95_plan_conturi] Modelul TREBUIE definit INAINTE de handler: cu `from __future__ import annotations`
# (PEP 563) adnotarea `date: PlanContIn` e string, iar @app.post o rezolva la IMPORT, in ordinea sursei.
# Definit DUPA handler => FastAPI nu-l recunoaste ca model de body => trateaza `date` ca query param =>
# orice adaugare de cont pica cu 422 "date required". (Bug gasit la auditul vizual tenant_005, 17.08.)
class PlanContIn(BaseModel):  # [p95_plan_conturi]
    simbol: str
    denumire: str
    tip: Optional[str] = None   # [369] ignorat: funcțiunea se moștenește din planul OMFP (`plan_functiune`), nu se alege


@app.delete("/tenants/{tenant_id}/plan-conturi/{simbol}")
def tenant_plan_conturi_sterge(tenant_id: int, simbol: str, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[Retest 2 pct.13] Șterge un cont din plan; refuză contul folosit în note (decizia Costin O12) și sinteticul cu analitice."""
    try:
        return _uc_tenants.tenant_plan_conturi_sterge(tenant_id, simbol, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/plan-conturi")  # [p95_plan_conturi] adauga cont nou (analitic/nestandard)
# [R55, 26.08.2026] Rolul e AICI, nu doar la validarea notei. Motivul, al lui Costin: refuzul pe
# cont inexistent (R54) „nu apara nimic daca oricine poate adauga contul". Planul de conturi e
# nomenclator de registru (PLAN_ARHITECTURA Partea III), iar a-l extinde e o decizie despre ce
# poate inregistra firma — nu o completare de formular.
def tenant_plan_conturi_adauga(tenant_id: int, date: PlanContIn,                                ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.tenant_plan_conturi_adauga(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/migrare/vector")  # [p84_vector_front] lista firmelor cu status vector fiscal
def migrare_vector_status(ctx=Depends(cere_cabinet)):
    """Lista firmelor cabinetului cu status vector (completat sau nu)."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "vector", {"completat": False}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_vector": bool(d.get("completat")),
                    "regim_fiscal": d.get("regim_fiscal"),
                    "regim_contabil": f.get("regim_contabil"),   # [regim] partida simpla/dubla -> ascunde regim la PFA
                    "platitor_tva": d.get("platitor_tva"),
                    "tip_decont": d.get("tip_decont"),
                    "operatiuni_ic": d.get("operatiuni_ic"),
                    "prospetime": prosp})
    return {"firme": out}


@app.post("/tenants/{tenant_id}/solduri/incarca")
def solduri_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Parsează o balanță și întoarce preview (nu salvează)."""
    continut = _octetii(fisier)
    try:
        return _uc_tenants.solduri_incarca(tenant_id, continut, fisier.filename or "", ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/solduri")
def solduri_rezumat(tenant_id: int, ctx=Depends(cere_cabinet)):
    """Rezumatul soldurilor salvate pentru o firmă."""
    try:
        return _uc_tenants.solduri_rezumat(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/solduri")
def solduri_salveaza(tenant_id: int, date: SolduriIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Salvează soldurile inițiale ale unei firme (înlocuiește ce era)."""
    try:
        return _uc_tenants.solduri_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  MIGRARE STRAT 3 — SOLDURI PARTENERI (4111/401 per partener)
# ============================================================
@app.get("/migrare/parteneri")
def migrare_parteneri_status(ctx=Depends(cere_cabinet)):
    """[P3 val B, 09.09.2026] CITEȘTE MODELUL, nu portofoliul firmă cu firmă.

    Măsurat înainte: `q = 4 + 4N`, `c = 3 + 2N` — la 1000 de firme, 4.004 interogări și
    2.003 conexiuni. Bucla cerea schema per firmă (o conexiune) și o deschidea (încă una).

    **Nu e un cache.** Valoarea se calculează cu `firma_rezumat._parteneri`, care cheamă exact
    `solduri_parteneri_api.rezumat` — funcția pe care o chema ruta —, iar invalidarea vine din triggerul de pe
    `solduri_parteneri`. Prospețimea NU se stochează: se derivă comparând versiunea cu care s-a calculat
    cu versiunea de acum. O firmă fără rezumat primește `stare='lipseste'` și ecranul o arată ca
    **necunoscută**, nu ca „nu are" — un necunoscut nu se rotunjește la «știu că nu»."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "parteneri", {"are_parteneri": False, "randuri": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_parteneri": bool(d.get("are_parteneri")), "randuri": d.get("randuri") or 0,
                    "prospetime": prosp, "_schema": f.get("schema_name")})
    return {"firme": _uc_migrare.terti_in_balanta_firme(out)}


@app.post("/tenants/{tenant_id}/parteneri/incarca")
def parteneri_incarca(tenant_id: int, fisier: UploadFile = File(...), cont: Optional[str] = Form(None),
                      ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Parseaza fisierul de parteneri si intoarce preview + verificare coerenta vs balanta.
    `cont` = contul ales pe ecran (4111 / 401) cand fisierul n-are coloana Cont (situatia clientilor / furnizorilor din SAGA)."""
    try:
        return _uc_tenants.parteneri_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx, cont_implicit=cont)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/parteneri")
def parteneri_rezumat(tenant_id: int, ctx=Depends(cere_cabinet)):
    """Rezumatul partenerilor salvati pentru o firma."""
    try:
        return _uc_tenants.parteneri_rezumat(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/parteneri")
def parteneri_salveaza(tenant_id: int, date: ParteneriIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Salveaza soldurile partenerilor unei firme (inlocuieste ce era)."""
    try:
        return _uc_tenants.parteneri_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  MIGRARE STRAT 4 — SALARIATI (import din vechea aplicatie)
# ============================================================
@app.get("/migrare/salariati")
def migrare_salariati_status(ctx=Depends(cere_cabinet)):
    """[P3 val B, 09.09.2026] CITEȘTE MODELUL, nu portofoliul firmă cu firmă.

    Măsurat înainte: `q = 4 + 3N`, `c = 3 + 2N` — la 1000 de firme, 3.004 interogări și
    2.003 conexiuni. Bucla cerea schema per firmă (o conexiune) și o deschidea (încă una).

    **Nu e un cache.** Valoarea se calculează cu `firma_rezumat._salariati`, care cheamă exact
    `salariati_import_api.rezumat` — funcția pe care o chema ruta —, iar invalidarea vine din triggerul de pe
    `salariati`. Prospețimea NU se stochează: se derivă comparând versiunea cu care s-a calculat
    cu versiunea de acum. O firmă fără rezumat primește `stare='lipseste'` și ecranul o arată ca
    **necunoscută**, nu ca „nu are" — un necunoscut nu se rotunjește la «știu că nu»."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "salariati", {"are_salariati": False, "randuri": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_salariati": bool(d.get("are_salariati")), "randuri": d.get("randuri") or 0,
                    # [lotul 10, 423 b] câți salariați au date de verificat (None = rezumat calculat înainte de câmp: nu se știe)
                    "de_verificat": d.get("de_verificat"),
                    "prospetime": prosp})
    return {"firme": out}


@app.post("/tenants/{tenant_id}/salariati-import/incarca")
def salariati_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Parseaza exportul de salariati si intoarce preview cu validare CNP (nu salveaza)."""
    try:
        return _uc_tenants.salariati_import_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salariati-import")
def salariati_import_salveaza(tenant_id: int, date: SalariatiImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Importa salariatii cu CNP valid (upsert pe CNP). Sare peste cei invalizi."""
    try:
        return _uc_tenants.salariati_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  MIGRARE STRAT 5 — ASOCIATI (pentru D205 / dividende)
# ============================================================
@app.get("/migrare/asociati")
def migrare_asociati_status(ctx=Depends(cere_cabinet)):
    """[P3 val B, 09.09.2026] CITEȘTE MODELUL, nu portofoliul firmă cu firmă.

    Măsurat înainte: `q = 4 + 3N`, `c = 3 + 2N` — la 1000 de firme, 3.004 interogări și
    2.003 conexiuni. Bucla cerea schema per firmă (o conexiune) și o deschidea (încă una).

    **Nu e un cache.** Valoarea se calculează cu `firma_rezumat._asociati`, care cheamă exact
    `asociati_import_api.rezumat` — funcția pe care o chema ruta —, iar invalidarea vine din triggerul de pe
    `asociati`. Prospețimea NU se stochează: se derivă comparând versiunea cu care s-a calculat
    cu versiunea de acum. O firmă fără rezumat primește `stare='lipseste'` și ecranul o arată ca
    **necunoscută**, nu ca „nu are" — un necunoscut nu se rotunjește la «știu că nu»."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "asociati", {"are_asociati": False, "randuri": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_asociati": bool(d.get("are_asociati")), "randuri": d.get("randuri") or 0,
                    "prospetime": prosp})
    return {"firme": out}


@app.post("/tenants/{tenant_id}/asociati-import/incarca")
def asociati_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.asociati_import_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/asociati-import")
def asociati_import_salveaza(tenant_id: int, date: AsociatiImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.asociati_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# === IMPORT RETETE HORECA (F150) ===
class ReteteImportIn(BaseModel):
    # [375] rândurile previzualizate; potrivirea pe articole și verificarea se refac la salvare
    randuri: list[dict]
@app.post("/tenants/{tenant_id}/retete-import/incarca")
def retete_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.retete_import_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/retete-import")
def retete_import_salveaza(tenant_id: int, date: ReteteImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.retete_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# === IMPORT ARTICOLE + STOC INITIAL CV (F151) ===
class ArticolImportIn(BaseModel):
    # [373, comanda Costin 8.2] fără valori din oficiu („buc”, 302, 601): ce lipsește se respinge numit (`verifica_randuri`)
    rand_fisier: Optional[int] = None
    denumire: str = ""
    um: str = ""
    cantitate: Optional[float] = 0
    cantitate_brut: str = ""
    pret: Optional[float] = 0
    pret_brut: str = ""
    cont_stoc: str = ""
    cont_cheltuiala: str = ""
    cont_cheltuiala_dedus: bool = False
    cota_tva: Optional[float] = None   # [17.5-Z2, AC802] cota TVA din fișier (opțională), pentru nomenclatorul Produse
    cota_tva_brut: str = ""
    # [14.10.2026] `valid` / `motiv` nu se mai citesc din cerere: `articole_import_api.importa` revalidează fiecare rând
class ArticoleImportIn(BaseModel):
    randuri: list[ArticolImportIn]
    data_sold: Optional[str] = None
@app.post("/tenants/{tenant_id}/articole-import/incarca")
def articole_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.articole_import_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/articole-import")
def articole_import_salveaza(tenant_id: int, date: ArticoleImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.articole_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# ============================================================
#  MIGRARE STRAT 6 — MIJLOACE FIXE (registru amortizare)
# ============================================================
@app.get("/migrare/mijloace-fixe")
def migrare_mijloace_status(ctx=Depends(cere_cabinet)):
    """[P3 val B, 09.09.2026] CITEȘTE MODELUL, nu portofoliul firmă cu firmă.

    Măsurat înainte: `q = 4 + 3N`, `c = 3 + 2N` — la 1000 de firme, 3.004 interogări și
    2.003 conexiuni. Bucla cerea schema per firmă (o conexiune) și o deschidea (încă una).

    **Nu e un cache.** Valoarea se calculează cu `firma_rezumat._mijloace_fixe`, care cheamă exact
    `mijloace_fixe_import_api.rezumat` — funcția pe care o chema ruta —, iar invalidarea vine din triggerul de pe
    `mijloace_fixe`. Prospețimea NU se stochează: se derivă comparând versiunea cu care s-a calculat
    cu versiunea de acum. O firmă fără rezumat primește `stare='lipseste'` și ecranul o arată ca
    **necunoscută**, nu ca „nu are" — un necunoscut nu se rotunjește la «știu că nu»."""
    out = []
    for f, d, prosp in _portofoliu_din_model(ctx, "mijloace_fixe", {"are_mijloace": False, "randuri": 0}):
        out.append({"tenant_id": f.get("id"), "nume": f.get("nume"), "cui": f.get("cui"),
                    "are_mijloace": bool(d.get("are_mijloace")), "randuri": d.get("randuri") or 0,
                    "prospetime": prosp})
    return {"firme": out}


@app.post("/tenants/{tenant_id}/mijloace-fixe-import/incarca")
def mijloace_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    continut = _octetii(fisier)
    try:
        return _uc_tenants.mijloace_import_incarca(tenant_id, continut, fisier.filename or "", ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/mijloace-fixe-import")
def mijloace_import_salveaza(tenant_id: int, date: MijloaceFixeImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.mijloace_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  MIGRARE STRAT 7 — ISTORIC DECLARATII (ce s-a depus deja)
# ============================================================
@app.get("/migrare/istoric-declaratii")
def migrare_istoric_status(ctx=Depends(cere_cabinet)):
    """[P3, 09.09.2026] O SINGURĂ interogare pentru tot portofoliul, pe ACEEAȘI conexiune.

    Măsurat înainte: `q = 4 + 1*N`, `c = 3 + 1*N` — la 1000 de firme, 1.004 interogări și 1.003
    conexiuni, pentru o listă de stări. Bucla chema `rezumat()` per firmă, fiecare cu conexiunea
    ei din pool.

    **Nu e un cache și nu schimbă prospețimea:** se citește exact aceeași sursă
    (`public.declaratii_depuse`, `sursa = 'migrare'`), la fel de proaspăt, doar o dată.

    **Purtarea la eroare, păstrată.** Bucla veche prindea excepția *per firmă* și punea
    `{False, 0}`. O interogare unică nu poate eșua pentru o singură firmă — dacă eșuează,
    eșuează pentru toate —, iar atunci fiecare firmă primește exact valoarea pe care i-ar fi
    dat-o bucla veche în aceeași situație. *Se scrie aici fiindcă e singurul loc în care forma
    nouă nu e identică cu cea veche, ci echivalentă.*"""
    try:
        return _uc_migrare.migrare_istoric_status(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/istoric-declaratii-import/incarca")
def istoric_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    _schema_sau_404(ctx, tenant_id)
    continut = _octetii(fisier)
    necitite = []
    try:
        randuri = istoric_declaratii_import_api.extrage(continut, fisier.filename or "", necitite=necitite)
    except ValueError as e:
        raise HTTPException(400, str(e))
    _uc_tenants.istoric_cu_perioada(tenant_id, randuri, ctx)   # [389] „T1/2026” la declarațiile trimestriale ale firmei
    erori = migrare_api.erori_verifica(istoric_declaratii_import_api.verifica_randuri(randuri))  # [Q5] poarta unica
    # [357, comanda Costin 8.2] contorul spune ce se întâmplă: respinse (nu intră) / semnalate (intră, cu observație)
    return _raspuns({"randuri": randuri, "total": len(randuri), "erori": erori, "coloane_necitite": necitite,
                     "respinse": sum(1 for r in randuri if r["stare"] == "respins"),
                     "semnalate": sum(1 for r in randuri if r["stare"] == "semnalat"),
                     **_uc_tenants.istoric_inlocuire(tenant_id, randuri, erori, ctx),   # [426, clasa] istoricul preluat existent
                     **_uc_migrare.firma_fisier(tenant_id, continut, fisier.filename or "")})   # [599] firma din fișier vs firma aleasă


@app.post("/tenants/{tenant_id}/istoric-declaratii-import")
def istoric_import_salveaza(tenant_id: int, date: IstoricDeclImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.istoric_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  MIGRARE STRAT PFA — REGISTRU INCASARI/PLATI (RIP, partida simpla)
#  [p_pfa_rip 20.07] Preluarea unui PFA: istoric cronologic al anului curent,
#  NU balanta de deschidere (partida simpla nu are sold-rand separat).
# ============================================================
class RipRand(BaseModel):
    """[372] rândul previzualizat, trimis înapoi la salvare (aceeași verificare: `rip_migrare_api.verifica_randuri`)."""
    rand_fisier: Optional[int] = None
    data: Optional[str] = None
    data_brut: str = ""
    tip: Optional[str] = None
    tip_brut: str = ""
    explicatie: str = ""
    suma: Optional[str] = None
    suma_brut: str = ""
    metoda: Optional[str] = None
    metoda_brut: str = ""
    categorie: str = ""
    document_numar: str = ""


class RipImportIn(BaseModel):
    randuri: list[RipRand]


@app.post("/tenants/{tenant_id}/rip-import")
def rip_import_salveaza(tenant_id: int, date: RipImportIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rip_import_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/rip-import/incarca")
def rip_import_incarca(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """
    Import registru incasari-plati la preluarea unui PFA — PREVIZUALIZAREA: fiecare rand citit, cu starea lui (ok / semnalat /
    respins) si motivul; nu scrie nimic [372, comanda Costin 8.2]. Salvarea e `POST /tenants/{tenant_id}/rip-import`.
    """
    try:
        return _uc_tenants.rip_import_incarca(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  CONTROL FISCAL — semafor conformare per portofoliu
# ============================================================
def _flag_constatare(stare, eticheta, mesaj, temei, an, luna, remediu=None):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._flag_constatare` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._flag_constatare(stare, eticheta, mesaj, temei, an, luna, remediu)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)




def _constatare_esuata(eticheta, nume, e, an, luna):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._constatare_esuata` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._constatare_esuata(eticheta, nume, e, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _verificator_esuat(contabil, eticheta, nume, e, an, luna):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._verificator_esuat` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._verificator_esuat(contabil, eticheta, nume, e, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [paritate_severitate 24.07] Chei din verificari_contabile (vc) care NU se pliaza in `contabil` -> nu urca
# pastila_firma (severitatea firmei). Declarate EXPLICIT, cu motiv — nu judecate: garda le SCOATE la iveala
# (VERDICT_PARITATE sub-regula severitate, in verificator), decizia de a le urca in pastila ramane a lui Costin.
# Contractul: fiecare cheie vc e ori pliata in `contabil` (mai jos), ori aici. O cheie noua fara niciuna =
# eroare in verificator. Vezi DESIGN_SYSTEM cap.20.
VC_FARA_SEVERITATE = {
    "documente_pozate": "verificare de flux operational (bonuri/note de casa confirmate de client, necontate); informativa, nu ridica inca severitatea firmei — vezi comentariul din _verificari_contabile",
    "tva": "coerenta bruta 4427/4426 pe balanta; severitatea TVA vine din tva_incrucisat (D300 vs contabilitate), nu din soldurile brute",
    "note": "contor de note contabile pe perioada, nu o constatare",
    "note_luna": "contor de note validate ale lunii, nu o constatare",
}


def _construieste_contabil(schema, tid, ctx, an, luna, regim_tva_anaf):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._construieste_contabil` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._construieste_contabil(schema, tid, ctx, an, luna, regim_tva_anaf)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/control-fiscal")
def control_fiscal_portofoliu(ctx=Depends(cere_cabinet)):
    """Semafor pentru toate firmele cabinetului + sumar (verde/galben/rosu).

    [P2, 08.09.2026] CITEȘTE din modelul de citire — o singură interogare, indiferent câte firme.
    Măsurat înainte, la 1000 de firme, într-o singură cerere: **278.882 de interogări, 12.001 de
    conexiuni, 70,8 s**, fiindcă `_construieste_contabil` regenera D300/D112/D390 **per firmă**.
    Calculul n-a dispărut și n-a fost rescris — se face în `firma_rezumat.recalculeaza_greu`, o
    dată per firmă per schimbare.

    O firmă al cărei rezumat lipsește sau e învechit **nu tace și nu minte**: iese `gri`, cu
    `prospetime` care spune de ce. *O stare „în recalculare" declarată e acceptabilă; una veche și
    tăcută nu e.*
    """
    try:
        return _uc_control_fiscal.control_fiscal_portofoliu(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/control-fiscal/{tenant_id}")
def control_fiscal_detaliu(tenant_id: int, an: int | None = None, luna: int | None = None, ctx=Depends(cere_cabinet)):
    """Detaliu conformare pentru o firma: lista lipsa + de urmarit + constatari contabile. [17.5-X, 484] `an` + `luna` (ambele sau niciuna) aleg luna
    comparată declarații–contabilitate; implicit, ultima lună încheiată."""
    try:
        return _uc_control_fiscal.control_fiscal_detaliu(tenant_id, ctx, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/control-fiscal/{tenant_id}/reclasificari/{nota_id}")
def reclasifica_factura(tenant_id: int, nota_id: int, data: _DataCorectie, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    from core import corectii_z19
    try:
        return corectii_z19.scrie(tenant_id, nota_id, data, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/repartizare-an/{fel}")
def repartizare_an(tenant_id: int, fel: str, an: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    from core import repartizare_an
    try:
        return repartizare_an.propune(tenant_id, an, fel, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d300-report")
def confirma_report_d300(tenant_id: int, an: int, luna: int, corp: dict=Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    from core import d300_report
    try:
        return d300_report.confirma(tenant_id,an,luna,corp,ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/supervizor")
def supervizor_la_cerere(ctx=Depends(cere_cabinet)):
    """SUPERVIZORUL, rulat LA CERERE pe firmele utilizatorului curent.

    **Al doilea declanșator**, lângă cel de la 08:00 *(Costin, 01.09.2026: „extinde cronul de 08:00
    care există. Plus rulare la cerere. Nu construi al doilea mecanism")*. Amândouă cheamă ACEEAȘI
    funcție — `supervizor.ruleaza_portofoliu` —, deci nu există două definiții ale aceleiași
    propoziții. Ce diferă e **domeniul**, și el se declară.

    **Recalculează la fiecare cerere; nu persistă nimic**, exact ca `/control-fiscal`. *„Constatări
    deschise" = ce produce rularea curentă* (Costin). Un ciclu de viață — apărut la · încă deschisă —
    își va avea contractul lui când va avea consumator (stratul asistentului, urmărirea performanței);
    nu înainte.

    **DOMENIUL DE AICI NU E CEL AL SUPERVIZORULUI, ȘI DE-AIA SE SCRIE.** Motorul rulează pe tot
    portofoliul; un om vede **firmele lui**. Fără numele domeniului în răspuns, cifra „N firme" s-ar
    citi ca portofoliul întreg — de-aia `ruleaza_portofoliu` RIDICĂ dacă i se dau firme fără să i se
    spună ce sunt.
    """
    try:
        return _uc_supervizor.supervizor_la_cerere(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class DepusaExternIn(BaseModel):
    tip: str
    an: int
    luna: int
    data_depunere: str
    recipisa: Optional[str] = None


@app.post("/control-fiscal/{tenant_id}/depusa-extern")
def control_fiscal_depusa_extern(tenant_id: int, date: DepusaExternIn, ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    """[08.10.2026, decizia Costin U2] „O declarație anterioară se poate marca «depusă în afara iConta», cu recipisă opțională.”
    E un fapt despre DEPUNERE, deci cere «Poate depune»."""
    try:
        return _uc_control_fiscal.control_fiscal_depusa_extern(tenant_id, date.model_dump(), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class DepuseAnteriorIn(BaseModel):
    perioade: List[dict]


@app.post("/control-fiscal/{tenant_id}/depuse-anterior")
def control_fiscal_depuse_anterior(tenant_id: int, date: DepuseAnteriorIn, ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    """[08.10.2026, retest pct.9] „Marchează toate ca depuse de contabilul anterior” — fapt despre DEPUNERE: «Poate depune»."""
    try:
        return _uc_control_fiscal.control_fiscal_depuse_anterior(tenant_id, date.model_dump(), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class AnuleazaMarcareIn(BaseModel):
    tip: str
    an: int
    luna: int


@app.post("/control-fiscal/{tenant_id}/depusa-extern/anuleaza")
def control_fiscal_anuleaza_marcare(tenant_id: int, date: AnuleazaMarcareIn, ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    """[08.10.2026, retest pct.10] Anularea unei marcări „depusă în afara iConta.eu” / „de contabilul anterior”."""
    try:
        return _uc_control_fiscal.control_fiscal_anuleaza_marcare(tenant_id, date.model_dump(), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/control-fiscal/{tenant_id}/audit-preluare/istoric")
def control_fiscal_audit_preluare_istoric(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[deficiența 370, comanda Costin 8.2] Primul audit de preluare (păstrat: dovada a ce s-a primit de la contabilul anterior) și
    ultimul. Fiecare rulare se păstrează (`artefacte`, R45); aici se citesc."""
    try:
        return _uc_control_fiscal.control_fiscal_audit_preluare_istoric(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/control-fiscal/{tenant_id}/audit-preluare")
# [R45] POST: auditul e declansat de un buton, deci e un ACT — iar verdictul lui se pastreaza.
# Un GET n-are voie sa scrie (interdictia 6).
def control_fiscal_audit_preluare(tenant_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """F183: audit de PRELUARE firma — coerenta INTERNA a pachetului preluat de la contabilul anterior
    (balanta echilibrata, defalcare parteneri vs sintetic, solduri fiscale vs istoric declaratii, RIP la
    PFA). Motor separat (core/audit_preluare), NU control_incrucisat: la preluare ambele surse sunt EXTERNE.
    Repetabil, datat cu momentul rularii — gri-urile trec in verde/rosu pe masura ce apar documentele."""
    try:
        return _uc_control_fiscal.control_fiscal_audit_preluare(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  TERMENE — scadente viitoare pe portofoliu (orizont 60 zile)
# ============================================================


@app.get("/termene")
def termene_portofoliu(ctx=Depends(cere_cabinet)):
    """Scadente viitoare grupate pe data + tip, cu numarul de firme.

    [P2] CITEȘTE din modelul de citire — o singură interogare, indiferent câte firme. Firmele
    al căror rezumat lipsește sau e învechit NU tac: intră în `neevaluate` cu o afirmație
    tipată care spune **de ce** — aceeași interdicție ca la P1, o valoare veche nu se arată
    drept curentă."""
    try:
        return _uc_termene.termene_portofoliu(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# ============================================================
#  FACTURI (în schema tenantului)
# ============================================================
def _raspuns(continut):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._raspuns` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._raspuns(continut)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _octetii(fisier):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._octetii` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._octetii(fisier)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _schema_sau_404(ctx, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._schema_sau_404` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._schema_sau_404(ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _anaf_tva_check(cui, valoare_manuala):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._anaf_tva_check` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._anaf_tva_check(cui, valoare_manuala)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p97_produse_rute] NOMENCLATOR PRODUSE — rute generice pe tenant (cabinet + client + gratuit)
# guard unificat: _schema_sau_404 accepta orice user cu acces la tenant (schema_tenant)
@app.get("/tenants/{tenant_id}/produse")
def produse_lista(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.produse_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/produse/potriveste")
def produse_potriveste(tenant_id: int, date: ProdusPotrivesteIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    # preview cota (AI), fara salvare - pentru UI la scrierea denumirii; statutul TVA din profilul firmei
    try:
        return _uc_tenants.produse_potriveste(tenant_id, date.denumire, ctx, din_articol=date.articol, document_ai=date.document_ai)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/produse")
def produse_creeaza(tenant_id: int, date: ProdusCreeazaIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.produse_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/produse/{produs_id}")
def produse_actualizeaza(tenant_id: int, produs_id: int, date: ProdusUpdateIn,                          ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.produse_actualizeaza(tenant_id, produs_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/produse/{produs_id}")
def produse_sterge(tenant_id: int, produs_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.produse_sterge(tenant_id, produs_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p104_emitere_rute] EMITERE FACTURI — rute generice pe tenant (client + gratuit + cabinet)
def _platitor_tva_firma(conn):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._platitor_tva_firma` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._platitor_tva_firma(conn)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/facturi/numerotare")
def facturi_numerotare_get(tenant_id: int, data: Optional[str] = None, ctx=Depends(cere_context)):
    # `data` = data emiterii din formular: cotele permise se citesc la ea (emitere_ecran.js)
    try:
        return _uc_tenants.facturi_numerotare_get(tenant_id, ctx, data)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/facturi/numerotare")
# [R42] Seria documentelor emise: o schimbare aici lasa goluri intr-o numerotare (interdictia 35).
def facturi_numerotare_set(tenant_id: int, date: NumerotareIn,                            ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.facturi_numerotare_set(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/scadentar")
def scadentar_get(tenant_id: int, ctx=Depends(cere_context)):
    """F131: scadentarul facturilor emise neincasate (restante/scade curand/in termen)
    + fisa client agregata. Read-only, fara schema noua."""
    try:
        return _uc_tenants.scadentar_get(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class OptInScadentarIn(BaseModel):
    activ: bool

@app.put("/tenants/{tenant_id}/scadentar/opt-in")
def scadentar_optin(tenant_id: int, date: OptInScadentarIn,                     ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """F131: activeaza/dezactiveaza notificarile email de scadenta pt firma (default OFF)."""
    try:
        return _uc_tenants.scadentar_optin(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class SupapaScadentarIn(BaseModel):
    stop: bool = False
    amanata_pana: Optional[str] = None

@app.put("/tenants/{tenant_id}/facturi/{factura_id}/notificare")
def scadentar_supapa(tenant_id: int, factura_id: int, date: SupapaScadentarIn,                      ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """F131: supapa per factura - nu notifica (stop) / amana pana la data X."""
    try:
        return _uc_tenants.scadentar_supapa(tenant_id, factura_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/util/zile-lucratoare")
def util_zile_lucratoare(start: str, end: str, ctx=Depends(cere_context)):
    """Zile lucratoare (L-V, fara sarbatori legale) intre doua date - auto-calcul CM
    (OUG 158/2005 art.10). Un an neacoperit de calendar da 422 vizibil, nu tacut."""
    from core import scadente as _scad
    from datetime import date as _d
    try:
        _s, _e = _d.fromisoformat(start), _d.fromisoformat(end)
    except ValueError:
        raise HTTPException(422, "Datele de început și de sfârșit se scriu ca AAAA-LL-ZZ, cu zile "
                                 "care există în calendar — s-a primit %r și %r." % (start, end))
    # [lotul 7] Un interval INVERSAT intorcea `{"zile": 0}` — o cifra, adica un raspuns. Iar cifra
    # asta intra in calculul indemnizatiei de concediu medical (auto-calcul CM, OUG 158/2005
    # art.10): „0 zile lucratoare" si „intervalul e scris invers" nu sunt acelasi lucru.
    if _e < _s:
        raise HTTPException(422, "Sfârșitul intervalului (%s) e înaintea începutului (%s). "
                                 "Zilele lucrătoare se numără pe un interval, iar intervalul are "
                                 "o ordine." % (end, start))
    try:
        return {"zile": _scad.zile_lucratoare_interval(_s, _e)}
    except ValueError as ex:
        raise HTTPException(422, str(ex))

class ModelFacturaIn(BaseModel):
    font: Optional[str] = None
    #: [lotul 6] `culoare="ceva-ce-nu-e-culoare"` intra in profil si ajungea in PDF-ul facturii,
    #: unde generatorul o citeste ca hex. Se cere forma, aici, unde se poate spune.
    culoare: Optional[str] = None
    logo: Optional[str] = None      # data URI base64; "" sterge; None = nu schimba

@app.get("/tenants/{tenant_id}/firma-profil")
def firma_profil_get(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.firma_profil_get(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class RegimTvaIn(BaseModel):
    platitor_tva: bool

@app.post("/tenants/{tenant_id}/firma-profil/regim-tva")  # [tva_config_v1] setat la Configurare emitere
# [R42 (c)] Criteriul adăugat de Costin: *ce schimbă CE DATOREAZĂ firma cere `admin_firma`*.
# Nu e o ieșire — nu pleacă nimic — dar `platitor_tva` decide dacă firma datorează D300/D394 și
# pe ce perioade. O schimbare greșită nu produce o eroare vizibilă: produce declarații care nu se
# mai depun, sau se depun greșit.
def firma_profil_regim_tva(tenant_id: int, date: RegimTvaIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    # [PIVOT 04.10.2026] Criteriul R42 (c) de deasupra („admin_firma”) e înlocuit — acum „Poate pregăti”: regimul se
    # scrie și prin vectorul fiscal (pasul 2 din Import date, la „Poate pregăti” prin
    # decizia Costin „varianta 2”); două uși către același fapt cu gărzi diferite ar fi o gaură (DECIZII 04.10.2026).
    try:
        return _uc_tenants.firma_profil_regim_tva(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/firma-profil/date")  # [date_firma_v1]
def firma_profil_date(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.firma_profil_date(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/firma-profil/date")  # [date_firma_v1]
def firma_profil_date_salveaza(tenant_id: int, date: dict = Body(...),                                ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.firma_profil_date_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class CorecturaCuiIn(BaseModel):
    cui: str
    confirmat: bool = False


@app.post("/tenants/{tenant_id}/cui/corectura")
def firma_cui_corectura(tenant_id: int, date: CorecturaCuiIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[deficiența 272] Corectura CUI-ului firmei: operațiunea separată a administratorului cabinetului, cu avertisment (Date firmă nu-l
    mai modifică, de niciun rol). Fără `confirmat` întoarce avertismentul; cu el, scrie CUI-ul în ambele locuri și în jurnal."""
    try:
        return _uc_tenants.firma_cui_corectura(tenant_id, date.cui, date.confirmat, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/firma-profil/model")
def firma_profil_model(tenant_id: int, date: ModelFacturaIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.firma_profil_model(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/facturi/{factura_id}/pdf")
def factura_pdf_ruta(tenant_id: int, factura_id: int, ctx=Depends(cere_context)):
    try:
        pdf, nume = _uc_tenants.factura_pdf_ruta(tenant_id, factura_id, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{nume}"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class EmailFacturaIn(BaseModel):
    email: str
    mesaj: Optional[str] = None

@app.post("/tenants/{tenant_id}/facturi/{factura_id}/email")
# [R42] Trimiterea către client: „iese către un om". Un email plecat nu se poate reface.
def factura_email(tenant_id: int, factura_id: int, date: EmailFacturaIn,
                  ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.factura_email(tenant_id, factura_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/facturi-recurente")
def fr_lista(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.fr_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/facturi-recurente")
def fr_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.fr_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/facturi-recurente/{sid}")
def fr_comuta(tenant_id: int, sid: int, activ: bool, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.fr_comuta(tenant_id, sid, activ, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/facturi-recurente/{sid}")
def fr_sterge(tenant_id: int, sid: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.fr_sterge(tenant_id, sid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/facturi-recurente/{sid}/emite")
def fr_emite(tenant_id: int, sid: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 13, deficiența 680] „Emite factura lunii” pe șablonul cu emitere ca ciornă: aceeași emitere ca a cronului
    (`facturi_recurente.emite_unul`)."""
    from core import facturi_recurente as _fr
    try:
        return _fr.emite_unul_uc(tenant_id, sid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _preincalzeste_cursul(moneda, data_emitere):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._preincalzeste_cursul` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._preincalzeste_cursul(moneda, data_emitere)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/previzualizare-lei")
def facturi_previzualizare_lei(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 10, comanda 10.2 pct.7g] Cursul BNR cu care se va emite factura în valută și TVA-ul / totalul ei în lei — nimic scris."""
    try:
        return _uc_tenants.facturi_previzualizare_lei(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/portal/{tenant_id}/facturi/cota-linie")
def portal_cota_linie(tenant_id: int, date: ProdusPotrivesteIn, ctx=Depends(cere_client)):
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        return _uc_tenants.produse_potriveste(tenant_id, date.denumire, ctx, din_articol=False)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/portal/{tenant_id}/facturi/previzualizare-lei")
def portal_previzualizare_lei(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_client)):
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        return _uc_tenants.facturi_previzualizare_lei(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [17.5-Z24, AC1002.1] factura începută de client în portal: aceeași ciornă pe utilizator și firmă, numai pentru formularul «factura»
@app.get("/portal/{tenant_id}/ciorne-formular/factura")
def portal_ciorna_get(tenant_id: int, ctx=Depends(cere_client)):
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        return _ciorne_formular.ciorna_citeste(tenant_id, "factura", ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/portal/{tenant_id}/ciorne-formular/factura")
def portal_ciorna_put(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_client)):
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        return _ciorne_formular.ciorna_scrie(tenant_id, "factura", corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/portal/{tenant_id}/ciorne-formular/factura")
def portal_ciorna_del(tenant_id: int, ctx=Depends(cere_client)):
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        return _ciorne_formular.ciorna_sterge(tenant_id, "factura", ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/portal/{tenant_id}/facturi/emite")
def portal_emite_factura(tenant_id: int, date: EmitereIn, ctx=Depends(cere_client)):
    """Emitere în firma asociată contului de portal, cu gestiunea și opțiunile contabile la cabinet."""
    try:
        _uc_comun._tenant_client(ctx, tenant_id)
        if (date.avans_extras_id is not None or date.avans_casa_id is not None
                or date.tip_operatiune == "regularizare_avans" or date.cont_venit_implicit_ales
                or any(l.articol_id is not None or l.centru_cost_id is not None for l in date.linii)):
            raise _erori.DateInvalide("Stocul, centrele de cost și regularizarea avansurilor se înregistrează la cabinet.")
        return _uc_tenants.facturi_emite(tenant_id, date, ctx, din_portal=True)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/emite")
# [R42] „emiterea unui document" — factura primește număr din serie și ajunge la un om.
def facturi_emite(tenant_id: int, date: EmitereIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.facturi_emite(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/facturi/{factura_id}/storno")
# [R42] Stornarea nu corectează documentul emis — emite AL DOILEA document (P4).
def facturi_storno(tenant_id: int, factura_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.facturi_storno(tenant_id, factura_id, ctx, corp)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/facturi/{factura_id}/operatiune-n")
# [17.5-Q12, F034] corectarea trasabilă a borderoului de achiziție (operațiune N în D394): subcodul NC al cerealelor, județul vânzătorului
def facturi_operatiune_n(tenant_id: int, factura_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.facturi_operatiune_n(tenant_id, factura_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# ICRD_PUBLIC_VERIFICA_CUI_V1
@app.get("/public/verifica-cui/{cui}")
def public_verifica_cui(cui: str, request: Request):
    _invalid = _uc_tenants.cui_firma_invalid(cui)   # [459] CUI-ul greșit se spune înainte de ANAF (și nu consumă din prag: nu atinge ANAF)
    if _invalid:
        return _invalid
    _rate_limit_email("verifica_cui", request, maxreq=10)  # [verifica_cui_v1] protejeaza cheia ANAF (10/15min per IP)
    try:
        rez = anaf_api.valideaza_cui([cui])
    except Exception as e:
        raise HTTPException(502, anaf_api.mesaj_indisponibil(e))   # [303 + 317]
    if not rez:
        return {"gasit": False}
    return rez[0]

@app.get("/tenants/{tenant_id}/verifica-cui/{cui}")
def verifica_cui(tenant_id: int, cui: str, nume: Optional[str] = None, ctx=Depends(cere_context)):
    # [lotul 11, 444] `nume` = numele scris pe ecran (fișă / factură): răspunsul spune și dacă diferă de ANAF (`nume_dat_diferit`)
    # [lotul 11, K] înveliș: verificarea ANAF și fișele stau împreună în use-case (`uc_tenants.verifica_cui`) — o citire, urmărită funcție
    # cu funcție de `core/test_atribuire_scrieri.py`
    try:
        return _uc_tenants.verifica_cui(tenant_id, cui, nume, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/vector")  # [p82_vector] citeste vectorul fiscal
def vector_citeste(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.vector_citeste(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/vector")  # [p82_vector] scrie vectorul (doar admin_firma)
def vector_salveaza(tenant_id: int, date: VectorIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.vector_salveaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/{factura_id}/corectie-tva")
def factura_corectie_tva(tenant_id: int, factura_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC523] Limitarea la 50% (art. 298) pe o factură primită deja validată: corecția legată de factură și de o singură notă."""
    try:
        return _uc_tenants.factura_corectie_tva(tenant_id, factura_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/vector/perioade")
def vector_perioade(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[17.5-K1, AC511] Perioadele vectorului fiscal (TVA, obligațiile salariale) și periodicitatea D112."""
    try:
        return _uc_tenants.vector_perioade(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vector/perioade/citeste")
def vector_perioade_citeste(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC511] Previzualizarea perioadelor din PDF-ul «Vector fiscal» (nimic scris)."""
    try:
        return _uc_tenants.vector_perioade_citeste(tenant_id, _octetii(fisier), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vector/perioade/anaf")
def vector_perioade_anaf(tenant_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC511] Previzualizarea perioadelor de TVA din ANAF (nimic scris)."""
    try:
        return _uc_tenants.vector_perioade_anaf(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vector/perioade")
def vector_perioade_salveaza(tenant_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC511] Confirmarea perioadelor vectorului (fără suprapuneri, fără dubluri la reimport)."""
    try:
        return _uc_tenants.vector_perioade_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/vector/perioade/{perioada_id}")
def vector_perioada_sterge(tenant_id: int, perioada_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC511] Scoate o perioadă a vectorului scrisă greșit."""
    try:
        return _uc_tenants.vector_perioada_sterge(tenant_id, perioada_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [20.10.2026, lotul 10, deficiența 428] Regimul TVA la încasare pe firmă (CF art.282 alin.(3), (3^1), (5)): perioada curentă, ștergerea
# unei perioade scrise greșit, verificarea în registrul ANAF (RTVAI). Dreptul: „Poate pregăti”, ca regimul de TVA (PIVOT DECIZII 04.10).
@app.post("/tenants/{tenant_id}/tva-incasare")
def tva_incasare_salveaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Perioada curentă a sistemului TVA la încasare (aplică / nu, de la, până la), apoi verificarea în registrul ANAF consemnată pe ea.
    corp: {aplica, de_la, pana_la}."""
    try:
        return _uc_tvai.tva_incasare_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/tva-incasare/{perioada_id}")
def tva_incasare_sterge(tenant_id: int, perioada_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Ștergerea unei perioade a sistemului TVA la încasare scrise din greșeală (nu pe o lună închisă), cu jurnalul regimului."""
    try:
        return _uc_tvai.tva_incasare_sterge(tenant_id, perioada_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/tva-incasare/verifica-anaf")   # citire: propune datele ANAF, nu scrie nimic
def tva_incasare_verifica_anaf(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tvai.tva_incasare_verifica_anaf(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [20.10.2026, lotul 10, deficiența 431] Asociații și cotele în Date firmă: citirea, corectura structurii curente, cesiunea de părți
# sociale (Legea 31/1990 art.202 alin.(1), art.67 alin.(6)). Dreptul: „Poate pregăti”, ca datele firmei și importul asociaților.
@app.get("/tenants/{tenant_id}/asociati")
def asociati_citeste(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asociati.asociati_citeste(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/asociati")
def asociati_salveaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Corectura structurii curente a asociaților (scrisă greșit), fără istoric. corp: {randuri: [{nume, cnp, cota}]}."""
    try:
        return _uc_asociati.asociati_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/asociati/cesiune")
def asociati_cesiune(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Cesiunea părților sociale de la o dată: structura de până atunci intră în istoric (Legea 31/1990 art.202 alin.(1)).
    corp: {data_cesiune, randuri: [{nume, cnp, cota}]}."""
    try:
        return _uc_asociati.asociati_cesiune(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/ciorne-formular/{formular}")
def ciorna_formular_get(tenant_id: int, formular: str, ctx=Depends(cere_context)):
    """[lotul 12, 495] Ciorna formularului început (factura, salariatul nou, concediul medical) a utilizatorului, la firma asta —
    core/ciorne_formular.py (pe server, ca să se regăsească pe alt calculator)."""
    try:
        return _ciorne_formular.ciorna_citeste(tenant_id, formular, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/ciorne-formular/{formular}")
def ciorna_formular_put(tenant_id: int, formular: str, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 12, 495] Scrie ciorna formularului (utilizator + firmă + formular) — core/ciorne_formular.py. «Poate pregăti», ca salvarea
    formularelor care își păstrează ciorna (emiterea facturii, salariatul nou, concediul medical)."""
    try:
        return _ciorne_formular.ciorna_scrie(tenant_id, formular, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/ciorne-formular/{formular}")
def ciorna_formular_del(tenant_id: int, formular: str, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 12, 495] Șterge ciorna formularului (după emitere / renunțare) — core/ciorne_formular.py. «Poate pregăti», ca scrierea."""
    try:
        return _ciorne_formular.ciorna_sterge(tenant_id, formular, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/facturi")  # [p117_facturi_lista_acces] acces client+gratuit+cabinet
def facturi_lista(tenant_id: int, an: Optional[int] = None,                   luna: Optional[int] = None, directie: Optional[str] = None,                   limit: Optional[int] = None, offset: int = 0,
                  bon_nr: Optional[str] = None, bon_data: Optional[str] = None,   # [17.5-L23, AC769] factura deja emisă pe bon
                  ctx=Depends(cere_context)):
    try:
        return _uc_tenants.facturi_lista(tenant_id, an, luna, directie, limit, offset, ctx, bon_nr=bon_nr, bon_data=bon_data)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi")
# [R42] A doua cale de creare a facturii (vezi R14: două funcții, stări implicite diferite).
# Amândouă produc un document numerotat, deci amândouă intră la „emiterea unui document".
def factura_creeaza(tenant_id: int, date: FacturaIn,                     ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.factura_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _moneda_facturii(schema, factura_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._moneda_facturii` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._moneda_facturii(schema, factura_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class TransformaIn(BaseModel):
    """[C63] Răspunsul la „Pleacă marfa acum?” la factura născută din proformă / aviz cu articol de stoc (ca `EmitereIn.pleaca_marfa`):
    lipsă -> refuzul `INTREABA_PLEACA_MARFA`, nimic scris; Da -> se descarcă gestiunea; Nu -> numai evidența fiscală."""
    pleaca_marfa: Optional[bool] = None
    dovada_transport: Optional[bool] = None  # [lotul 12, C84] ca `EmitereIn.dovada_transport`, la factura născută din proformă / aviz

@app.post("/tenants/{tenant_id}/facturi/{factura_id}/transforma")
def proforma_transforma(tenant_id: int, factura_id: int, date: Optional[TransformaIn] = None,
                        ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Transforma proforma/aviz in factura fiscala (numerotare noua, nota se genereaza normal)."""
    try:
        return _uc_tenants.proforma_transforma(tenant_id, factura_id, ctx, pleaca_marfa=(date.pleaca_marfa if date else None),
                                               dovada_transport=(date.dovada_transport if date else None))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/facturi/{factura_id:int}")  # [p115_detalii_acces] acces client+gratuit+cabinet
# {factura_id:int} (F187): fara tipare int, ruta asta captura literalele /facturi/export-saga si
# /facturi/export-winmentor (factura_id="export-..."->422 int_parsing), umbrindu-le. Bug latent la SAGA
# month (F171) - export-zip pe luna era nereachable. :int face literalele sa treaca la rutele lor.
def factura_detalii(tenant_id: int, factura_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.factura_detalii(tenant_id, factura_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/facturi/{factura_id}")
# [R42] „ștergerea a ceva emis" — o factură ștearsă lasă un gol în serie (interdicția 35).
def factura_sterge(tenant_id: int, factura_id: int,                    ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[EEE2] Refuzul e EXPLICAT, nu o eroare de bază: `409`, cu numărul notei și cu ieșirea numită
    (storno). Fără el, cu note automate, ștergerea ar fi început să pice pe cheia străină
    `inregistrari_factura_id_fkey`, care n-are `ON DELETE`."""
    try:
        return _uc_tenants.factura_sterge(tenant_id, factura_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  CLIENȚI (în schema tenantului)
# ============================================================
class DateFacturareIn(BaseModel):
    denumire: str = ""
    cui: str = ""
    adresa: str = ""
    oras: str = ""
    judet: str = ""
    email_facturi: str = ""


class RetrimiteFacturaIn(BaseModel):
    unde: str


class AmanaScadentaIn(BaseModel):
    scadenta: Optional[str] = None


class LamurestePlataIn(BaseModel):
    cabinet_id: int
    repartizare: dict


class GratuitateIn(BaseModel):
    fara_termen: bool = False
    pana_la: Optional[str] = None
    documente_gratuite: Optional[bool] = None
    motiv: str = ""


class NotaCabinetIn(BaseModel):
    nota: str = ""


class SuportIn(BaseModel):
    motiv: str = ""


class SuportRaspunsIn(BaseModel):
    acord: Optional[bool] = None


class TarifCabinetIn(BaseModel):
    trepte: Optional[list] = None
    de_la: Optional[str] = None


@app.get("/cabinet/contor-ai")
def cabinet_contor_ai(an: int | None = None, luna: int | None = None, ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1031] Contorul «Documente citite de AI» al cabinetului din cont: aceleași numere ca factura."""
    from core import uc_abonament as _u
    try:
        return _u.contor_ai(ctx, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/abonament")
def cabinet_abonament(ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1031] Setări cont › Abonament."""
    from core import uc_abonament as _u
    try:
        return _u.abonament(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/cabinet/abonament/date")
def cabinet_abonament_date(date: DateFacturareIn, ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1031] Confirmarea datelor de facturare."""
    from core import uc_abonament as _u
    try:
        return _u.salveaza_date(ctx, date.model_dump())
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/abonament/anaf")
def cabinet_abonament_anaf(cui: str, ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1031] Datele cabinetului din ANAF, după CUI; nu scrie nimic."""
    from core import uc_abonament as _u
    try:
        return _u.din_anaf(ctx, cui)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/abonament/facturi/{fid}/pdf")
def cabinet_abonament_pdf(fid: int, ctx=Depends(cere_rol("admin_firma", "superadmin"))):
    """[17.5-Z25, AC1031] PDF-ul facturii de abonament: cabinetul numai pe ale lui."""
    from core import uc_abonament as _u
    try:
        pdf, nume = _u.pdf(ctx, fid)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="%s"' % nume})


class AcceptareDpaIn(BaseModel):   # [17.5-Z28, P8, AC1057] acceptarea acordului de prelucrare, pe textul afișat
    versiune: str
    model_sha256: str
    functie: str = ""
    declar: bool = False


@app.get("/cabinet/dpa")
def cabinet_dpa(ctx=Depends(cere_context)):
    """[17.5-Z28, P8, AC1057] Starea acordului de prelucrare (DPA) și, pentru șeful care trebuie să-l accepte, textul completat."""
    from core import uc_dpa as _u
    if ctx.get("rol") == "client":
        raise HTTPException(403, "Acordul de prelucrare privește oamenii cabinetului.")
    try:
        return _u.stare(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/cabinet/dpa/accepta")
def cabinet_dpa_accepta(date: AcceptareDpaIn, ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z28, P8, AC1057] Acceptarea electronică a acordului de prelucrare de către șeful cabinetului."""
    from core import uc_dpa as _u
    try:
        return _u.accepta(ctx, date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/dpa/pdf")
def cabinet_dpa_pdf(ctx=Depends(cere_context)):
    """[17.5-Z28, P8, AC1057] Exemplarul acceptat (PDF), pentru oamenii cabinetului."""
    from core import uc_dpa as _u
    try:
        nume, pdf = _u.pdf_cabinet(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="%s"' % nume})


@app.get("/admin/dpa/{cabinet_id}/pdf")
def admin_dpa_pdf(cabinet_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z28, P8, AC1057] Exemplarul acceptat al unui cabinet, pentru administratorul platformei."""
    from core import uc_dpa as _u
    try:
        nume, pdf = _u.pdf_admin(cabinet_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="%s"' % nume})


@app.get("/admin/facturare")
def admin_facturare(ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: lista facturilor și a plăților de lămurit."""
    from core import uc_facturare_admin as _u
    try:
        return _u.lista(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/facturare/{fid}/emite")
def admin_facturare_emite(fid: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: emiterea, e-Factura și emailul."""
    from core import uc_facturare_admin as _u
    try:
        return _u.emite(ctx, fid)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/facturare/{fid}/refa")
def admin_facturare_refa(fid: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: recalcularea unei facturi neemise."""
    from core import uc_facturare_admin as _u
    try:
        return _u.refa(ctx, fid)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/facturare/{fid}/retrimite")
def admin_facturare_retrimite(fid: int, date: RetrimiteFacturaIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: retrimiterea emailului sau a e-Facturii."""
    from core import uc_facturare_admin as _u
    try:
        return _u.retrimite(ctx, fid, date.unde)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/facturare/{fid}/amana")
def admin_facturare_amana(fid: int, date: AmanaScadentaIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: amânarea scadenței."""
    from core import uc_facturare_admin as _u
    try:
        return _u.amana(ctx, fid, date.scadenta)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/facturare/plati/{pid}")
def admin_facturare_plata(pid: int, date: LamurestePlataIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031] Admin › Facturare: repartizarea unei plăți de lămurit."""
    from core import uc_facturare_admin as _u
    try:
        return _u.lamureste(ctx, pid, date.cabinet_id, date.repartizare)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/cabinete/{firm_id}/gratuitate")
def admin_gratuitate(firm_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1048] Admin › Facturare: gratuitățile și tariful unui cabinet."""
    from core import uc_facturare_admin as _u
    try:
        return _u.gratuitate_citeste(ctx, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/gratuitate")
def admin_gratuitate_acorda(firm_id: int, date: GratuitateIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1048] Admin › Facturare: acordarea gratuității."""
    from core import uc_facturare_admin as _u
    try:
        return _u.gratuitate_acorda(ctx, firm_id, date.model_dump())
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/gratuitate/{gid}/retrage")
def admin_gratuitate_retrage(firm_id: int, gid: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1048] Admin › Facturare: retragerea gratuității."""
    from core import uc_facturare_admin as _u
    try:
        return _u.gratuitate_retrage(ctx, firm_id, gid)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/cere-date-facturare")
def admin_cere_date_facturare(firm_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1031 B.7] Admin › Facturare: mesajul «Verifică datele de facturare», către cabinet."""
    from core import uc_facturare_admin as _u
    try:
        return _u.cere_date(ctx, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/tarif")
def admin_tarif(firm_id: int, date: TarifCabinetIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1048] Admin › Facturare: tariful propriu al unui cabinet."""
    from core import uc_facturare_admin as _u
    try:
        return _u.tarif(ctx, firm_id, date.model_dump())
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/anaf")
def admin_starea_anaf(ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Conectarea la ANAF și e-Factura, pe toate cabinetele."""
    from core import uc_fisa_cabinet as _u
    try:
        return _u.starea_anaf(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/cabinete/{firm_id}/fisa")
def admin_fisa_cabinet(firm_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Fișa cabinetului."""
    from core import uc_fisa_cabinet as _u
    try:
        return _u.fisa(ctx, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/note")
def admin_nota_cabinet(firm_id: int, date: NotaCabinetIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Notă internă, văzută numai de administratorul platformei."""
    from core import uc_fisa_cabinet as _u
    try:
        return _u.nota_adauga(ctx, firm_id, date.nota)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/utilizatori/{uid}/resetare")
def admin_resetare_acces(firm_id: int, uid: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Linkul de resetare, trimis utilizatorului."""
    from core import uc_fisa_cabinet as _u
    try:
        return _u.resetare_acces(ctx, firm_id, uid)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/suport")
def admin_suport_cere(firm_id: int, date: SuportIn, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Cere cabinetului acordul pentru vederea de suport."""
    from core import acces_suport as _u
    try:
        return _u.cere(ctx, firm_id, date.motiv)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/suport/deschide")
def admin_suport_deschide(firm_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Deschide vederea, numai în citire, cât ține acordul."""
    from core import acces_suport as _u
    try:
        return _u.deschide(ctx, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/admin/cabinete/{firm_id}/suport/inchide")
def admin_suport_inchide(firm_id: int, ctx=Depends(cere_rol("superadmin"))):
    """[17.5-Z25, AC1034] Închide vederea sau retrage cererea."""
    from core import acces_suport as _u
    try:
        return _u.renunta(ctx, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/suport")
def cabinet_suport(ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1034] Cererea în curs și istoricul vederilor de suport."""
    from core import acces_suport as _u
    try:
        return _u.citeste(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/cabinet/suport/{aid}")
def cabinet_suport_raspunde(aid: int, date: SuportRaspunsIn, ctx=Depends(cere_rol("admin_firma"))):
    """[17.5-Z25, AC1034] Acordul, refuzul sau oprirea."""
    from core import acces_suport as _u
    try:
        return _u.raspunde(ctx, aid, date.acord)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/consum-ai")
def raport_consum_ai(an: int, luna: int, ctx=Depends(cere_rol("superadmin"))):
    from core import consum_ai
    try:
        with db.get_conn() as conn:
            firme = auth_api.tenantii_userului(conn, ctx["uid"], doar_active=False)
            return {"randuri": consum_ai.raport(conn, [f["id"] for f in firme], an, luna, ctx["rol"] == "superadmin")}
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/tenants/{tenant_id}/partener-din-evidenta")
def partener_din_evidenta(tenant_id: int, rol: str, cui: str, ctx=Depends(cere_cabinet)):
    from core import clienti_api, uc_comun
    try:
        schema = uc_comun._schema_sau_404(ctx, tenant_id)
        with db.get_conn(schema) as conn:
            return clienti_api.din_evidenta(conn, rol, cui)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/tenants/{tenant_id}/clienti")
def clienti_lista(tenant_id: int, status: Optional[str] = None,                   ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.clienti_lista(tenant_id, status, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/clienti")
def client_creeaza(tenant_id: int, date: ClientIn,                    ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.client_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/clienti/{client_id}")
def client_detalii(tenant_id: int, client_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.client_detalii(tenant_id, client_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/clienti/{client_id}")
def client_actualizeaza(tenant_id: int, client_id: int, date: ClientEdit,                         ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.client_actualizeaza(tenant_id, client_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/clienti/{client_id}")
def client_sterge(tenant_id: int, client_id: int,                   ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.client_sterge(tenant_id, client_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [lotul 11, decizia Costin 10.3 pct.4] FURNIZORI — fișele lor (localitatea și județul, citite de D406 / D394 când factura nu le are)
# [lotul 12, deficiența 461, comanda Costin 12.1 pct.8] PARTENERII FIRMEI — lista (clienți și furnizori, din toate documentele) și fișa
# `/parteneri` (GET / POST) e al soldurilor de preluare (migrarea); lista partenerilor firmei stă pe `/parteneri-firma`
@app.get("/tenants/{tenant_id}/parteneri-firma")
def parteneri_lista(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[461] Partenerii firmei din toate documentele (`clienti_api.parteneri_firmei`), cu căutare pe ecran."""
    try:
        return _uc_tenants.parteneri_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/parteneri-firma/fisa")
def parteneri_fisa(tenant_id: int, cheie: str, ctx=Depends(cere_cabinet)):
    """[461] Fișa partenerului: datele, documentele, soldul din contabilitate (`clienti_api.fisa_partenerului`)."""
    try:
        return _uc_tenants.parteneri_fisa(tenant_id, cheie, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/furnizori")
def furnizori_lista(tenant_id: int, status: Optional[str] = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.furnizori_lista(tenant_id, status, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/furnizori")
def furnizor_creeaza(tenant_id: int, date: FurnizorIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.furnizor_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/furnizori/{furnizor_id}")
def furnizor_actualizeaza(tenant_id: int, furnizor_id: int, date: FurnizorEdit, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.furnizor_actualizeaza(tenant_id, furnizor_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/furnizori/{furnizor_id}")
def furnizor_sterge(tenant_id: int, furnizor_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 13, deficiența 640] Fișa furnizorului fără facturi primite se șterge (`clienti_api.sterge_furnizor`), ca a clientului."""
    try:
        return _uc_tenants.furnizor_sterge(tenant_id, furnizor_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  SALARIAȚI (în schema tenantului)
# ============================================================
@app.get("/tenants/{tenant_id}/salariati")
def salariati_lista(tenant_id: int, activ: Optional[bool] = None,                     ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.salariati_lista(tenant_id, activ, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/salariati-ultimul-contract")
# [17.5-K60, AC838] tipul normei, orele pe zi și salariul de bază ale ultimului CIM introdus, pentru precompletarea la cerere (numai citire)
def salariati_ultimul_contract(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.salariati_ultimul_contract(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salariati")
def salariat_creeaza(tenant_id: int, date: SalariatIn,                      ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.salariat_creeaza(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/salariati/{salariat_id}")
def salariat_detalii(tenant_id: int, salariat_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.salariat_detalii(tenant_id, salariat_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/salariati/{salariat_id}")
def salariat_actualizeaza(tenant_id: int, salariat_id: int, date: SalariatEdit,                           ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.salariat_actualizeaza(tenant_id, salariat_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cor")
def cor_cauta(q: str = "", ctx=Depends(cere_context)):
    """[F137] Cauta in nomenclatorul COR national dupa cod (prefix) sau denumire (substring,
    diacritic-insensitiv). Pt lookup-ul de ocupatie pe contract/salariat. Orice user logat."""
    try:
        return _uc_cor.cor_cauta(q, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/salariati/{salariat_id}/beneficiu-lunar")
def salariat_beneficiu_lunar(tenant_id: int, salariat_id: int, corp: dict = Body(...),                              ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[F133 Faza 2a] beneficiu one-off pe luna (vacanta/cadou/cultural) - upsert; 0 = sterge."""
    try:
        return _uc_tenants.salariat_beneficiu_lunar(tenant_id, salariat_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/salariati/{salariat_id}/elemente")
# [retest 07.10 seara, S1] elementele variabile ale salariului (prime, sporuri, ore suplimentare) pe lună
def salariat_elemente(tenant_id: int, salariat_id: int, an: int, luna: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.salariat_elemente(tenant_id, salariat_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salariati/{salariat_id}/elemente")
def salariat_element_adauga(tenant_id: int, salariat_id: int, corp: dict = Body(...),
                            ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[S1] {an, luna, tip (prima / spor / ore_suplimentare), denumire, suma, ore (numai la ore suplimentare)}."""
    try:
        return _uc_tenants.salariat_element_adauga(tenant_id, salariat_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/salariati/{salariat_id}/elemente/{element_id}")
def salariat_element_sterge(tenant_id: int, salariat_id: int, element_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.salariat_element_sterge(tenant_id, salariat_id, element_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/salariati/{salariat_id}")
def salariat_sterge(tenant_id: int, salariat_id: int,                     ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.salariat_sterge(tenant_id, salariat_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/salariati/{salariat_id}/concedii")  # cm_lista_v1
def cm_lista(tenant_id: int, salariat_id: int, an: int = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cm_lista(tenant_id, salariat_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/salariati/{salariat_id}/baza-cm")  # [17.5-J, AC109] baza de calcul propusă din statele de plată
def cm_baza_propusa(tenant_id: int, salariat_id: int, data_inceput: str = "", ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cm_baza_propusa(tenant_id, salariat_id, data_inceput, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salariati/{salariat_id}/concedii")  # cm_salveaza_v1
def cm_salveaza(tenant_id: int, salariat_id: int, corp: dict = Body(...),                 ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cm_salveaza(tenant_id, salariat_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}/aviz")  # [17.5-Z4, AC891] avizul accidentului sosit după salvare
def cm_aviz(tenant_id: int, salariat_id: int, cm_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cm_aviz(tenant_id, salariat_id, cm_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}")  # cm_sterge_v1
def cm_sterge(tenant_id: int, salariat_id: int, cm_id: int,               ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cm_sterge(tenant_id, salariat_id, cm_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  COADĂ DECLARAȚII (flux validare: asistent -> senior -> depusă)
# ============================================================
# [p57_notif] helpere notificari pe fluxul cozii
def _coada_info(conn, coada_id):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._coada_info` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._coada_info(conn, coada_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _notif_pregatitor(conn, coada_id, tip_eveniment, motiv=None):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._notif_pregatitor` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._notif_pregatitor(conn, coada_id, tip_eveniment, motiv)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/coada")
def coada_adauga(date: CoadaIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_coada.coada_adauga(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/coada/{coada_id}/regenereaza")
def coada_regenereaza(coada_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[deficiența 297] Declarația din coadă se generează din nou din cererea ei (aceleași porți); elementul vechi iese din coadă."""
    try:
        return _uc_coada.coada_regenereaza(coada_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/coada")
def coada_lista(stare: Optional[str] = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_coada.coada_lista(stare, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/coada/{coada_id}/continut")
def coada_continut(coada_id: int, ctx=Depends(cere_cabinet)):
    """[patru-ochi] Continutul unui element din coada pentru VIZUALIZARE inainte de aprobare:
    declaratia (avertismente/note), XML-ul generat si verdictul DUK. Read-only. Fara asta,
    validarea in doi era oarba - cine aproba nu vedea ce aproba (declaratie/XML/verdict)."""
    try:
        return _uc_coada.coada_continut(coada_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/coada/aproba-mai-multe")
def coada_aproba_mai_multe(date: AprobaMaiMulteIn, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """[08.10.2026, decizia Costin pct.3 la §6 S6] Validarea mai multor note deodată: fiecare element pe drumul unei aprobări (aceleași
    porți, aceeași tranzacție pe element); răspunsul spune ce s-a validat și ce s-a refuzat, cu motivul."""
    try:
        return _uc_coada.coada_aproba_mai_multe(date.ids, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/coada/{coada_id}/aproba")
def coada_aproba(coada_id: int, date: dict = Body(default={}),
                 ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_coada.coada_aproba(coada_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/coada/{coada_id}/respinge")
def coada_respinge(coada_id: int, date: RespingeIn,
                   ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_coada.coada_respinge(coada_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/coada/{coada_id}/depune")
# [R42] „confirmarea depunerii" — declarația pleacă la autoritate și nu se mai poate reface.
# Validarea (`aproba`/`respinge`) rămâne la asistent: aia se poate reface.
def coada_depune(coada_id: int, date: DepuneIn = DepuneIn(),
                 ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    try:
        return _uc_coada.coada_depune(coada_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p57_notif] RUTE NOTIFICARI
@app.get("/notificari")
def notificari_lista(doar_necitite: bool = False, ctx=Depends(cere_utilizator)):
    try:
        return _uc_notificari.notificari_lista(doar_necitite, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/notificari/contor")
def notificari_contor(ctx=Depends(cere_utilizator)):
    try:
        return _uc_notificari.notificari_contor(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/notificari/sumar")  # [p63_notif_sumar]
def notificari_sumar(ctx=Depends(cere_utilizator)):
    try:
        return _uc_notificari.notificari_sumar(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/notificari/citit")
def notificari_citit_toate(ctx=Depends(cere_utilizator)):
    try:
        return _uc_notificari.notificari_citit_toate(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p62_pachete] RUTE PACHETE LUNARE
class PachetTextIn(BaseModel):
    text: str
    status: Optional[str] = "ciorna"

def _pachet_schema(ctx, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._pachet_schema` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._pachet_schema(ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/pachete/{tenant_id}/rezumat")
def pachet_rezumat(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_pachete.pachet_rezumat(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/pachete/{tenant_id}/genereaza")
def pachet_genereaza(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_pachete.pachet_genereaza(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/pachete/{tenant_id}/poveste")
def pachet_poveste_get(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_pachete.pachet_poveste_get(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# ICRD_NOTIF_EMAIL_CLIENT_V1
def _email_client_tenant(conn, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._email_client_tenant` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._email_client_tenant(conn, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _nume_tenant(conn, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._nume_tenant` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._nume_tenant(conn, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/pachete/{tenant_id}/poveste")
# [R42] „iese către un om" — pe `status=aprobat` pleacă raportul lunar la client.
def pachet_poveste_set(tenant_id: int, an: int, luna: int, date: PachetTextIn,                        ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_pachete.pachet_poveste_set(tenant_id, an, luna, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class PachetAprobaIn(BaseModel):
    text: str
    cu_restante: bool = False   # [deficiența 288c] decizia expresă a contabilului: povestea pomenește restanțele


@app.post("/pachete/{tenant_id}/poveste/aproba")
# [comanda Costin 05.10.2026 pct.2] „«Aprobă» și «Trimite» cer «Poate valida» (textul pleacă la client în numele cabinetului)”.
def pachet_poveste_aproba(tenant_id: int, an: int, luna: int, date: PachetAprobaIn, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_pachete.pachet_poveste_aproba(tenant_id, an, luna, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/pachete/{tenant_id}/preview")
def pachet_preview(tenant_id: int, an: int, luna: int, text: str = "", ctx=Depends(cere_cabinet)):
    try:
        return _uc_pachete.pachet_preview(tenant_id, an, luna, text, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/pachete/{tenant_id}/trimite")
# [R42] „iese către un om" — pachetul lunar pleacă la clientul cabinetului.
def pachet_trimite(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    # [comanda Costin 05.10.2026 pct.2] Trimiterea la client cere «Poate valida» (era „Poate pregăti”).
    try:
        return _uc_pachete.pachet_trimite(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/notificari/{nid}/citit")
def notificari_citit_una(nid: int, ctx=Depends(cere_utilizator)):
    try:
        return _uc_notificari.notificari_citit_una(nid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  DECLARAȚII
# ============================================================
@app.get("/declaratii/tipuri")
def declaratii_tipuri(tenant_id: Optional[int] = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_declaratii.declaratii_tipuri(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/declaratii/d216/previzualizare")
def previzualizare_d216(date: DeclaratieIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_declaratii.previzualizare_d216(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/declaratii/{tip}/valideaza")  # duk_valideaza_v1
def declaratie_valideaza(tip: str, date: DeclaratieIn,                          ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Genereaza declaratia si o trece prin validatorul OFICIAL ANAF (DUKIntegrator).
    Intoarce TREI stari: valid / erori / gri (gri = nu am putut valida; un XML
    nevalidat NU se declara valid). Vezi core/duk.py."""
    try:
        return _uc_declaratii.declaratie_valideaza(tip, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/declaratii/{tip}")
def declaratie_genereaza(tip: str, date: DeclaratieIn,                          ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_declaratii.declaratie_genereaza(tip, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)  # [lista 5]


# ============================================================
#  PORTAL CLIENT (read-only, izolat)
# ============================================================
def _tenant_client(ctx, tenant_id=None):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._tenant_client` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._tenant_client(ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/firme")
def portal_firme(ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_firme(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [portal_acces_cont_v1] patronul isi gestioneaza propriul email + acces suplimentar (fara parola, magic-link)
class SchimbaEmailIn(BaseModel):
    tenant_id: Optional[int] = None
    email: str
class AdaugaAccesIn(BaseModel):
    tenant_id: Optional[int] = None
    email: str
    nume: str = ""
def _titular_client(cur, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._titular_client` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._titular_client(cur, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/acces-cont")
def portal_acces_cont(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_acces_cont(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
def _adresa_e_libera(cur, email, exclude_user_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._adresa_e_libera` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._adresa_e_libera(cur, email, exclude_user_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _urma_portal(cur, tenant_id, actiune, detaliu, autor_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._urma_portal` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._urma_portal(cur, tenant_id, actiune, detaliu, autor_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _cere_acelasi_cabinet(ex, firm_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cere_acelasi_cabinet` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_acelasi_cabinet(ex, firm_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class ConfirmaEmailIn(BaseModel):
    token: str


# Sub `/public/`, nu sub `/portal/`, si asta e o alegere: toate rutele care se dovedesc cu un
# TOKEN si nu cu o sesiune stau acolo — `/public/activare`, `/public/magic-login`,
# `/public/reset-parola/seteaza`. O ruta fara garda ascunsa intre cele `/portal/*`, care sunt
# toate pe `cere_client`, ar fi fost aceeasi clasa cu tratament diferit.
@app.post("/public/confirma-email")
def portal_confirma_email(date: ConfirmaEmailIn):
    """[R62 (1)] Confirmarea schimbarii de adresa. FARA garda de sesiune, deliberat.

    Dovada nu e sesiunea — sesiunea o are si cel care a cerut schimbarea, iar chiar aia era
    problema. Dovada e tokenul trimis pe adresa NOUA: il are doar cine o citeste. Tokenul se
    stocheaza doar ca hash, ca la magic-link.

    Adresa se reconfrunta cu `users` la confirmare: intre cerere si confirmare, altcineva poate
    lua adresa, iar o scriere facuta pe nevazute ar sparge unicitatea."""
    try:
        return _uc_public.portal_confirma_email(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/urme-portal")  # [api_intern_v1] scrisa, NECITITA de om: niciun ecran n-o cheama, deci punctul (3) din R62 ramane NESATISFACUT. Iese din lista cand se construieste ecranul. (27.08.2026)
def cabinet_urme_portal(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[R62 (3)] Urma se poate CITI. Lectia din R58: o urma care nu se poate citi e scrisa degeaba."""
    try:
        return _uc_tenants.cabinet_urme_portal(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/portal/acces-cont/email")
def portal_schimba_email(date: SchimbaEmailIn, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_schimba_email(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/portal/acces-cont/acces")
def portal_adauga_acces(date: AdaugaAccesIn, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_adauga_acces(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.delete("/portal/acces-cont/acces/{user_id}")
def portal_revoca_acces(user_id: int, tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_revoca_acces(user_id, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/firma")
def portal_firma(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_firma(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class RaportZ(BaseModel):
    data: str
    # [R61] NUI-ul casei de marcat + numarul raportului Z. Sunt CHEIA de unicitate, nu
    # data: o firma cu doua case de marcat are doua rapoarte Z legitime in aceeasi zi.
    # Aceeasi cheie ca la `import-amef`, ca notele tastate si cele importate sa se vada.
    nui: str = ""
    nr_raport: str = ""
    # [D394 op2 Î1, decizia B 02.10.2026] numărul de bonuri fiscale de pe Z (D394 lit.G, OPANAF 2194/2025 pct.14)
    nr_bonuri: int = 0
    total_11: float = 0
    total_21: float = 0
    total_fara_tva: float = 0
    total_redus_secundar: float = 0
    numerar: float = 0
    card: float = 0
    # [AC865] bacșișul încasat odată cu vânzările (în numerar / cu cardul): nu e venit și nu poartă TVA — 462 (datorie față de personal)
    bacsis_numerar: float = 0
    bacsis_card: float = 0
    # [C479] ce s-a vândut (marfuri / servicii / produse / mixt) și, la mixt, sumele pe fel și cotă — contul de venit al notei
    natura: str = ""
    defalcare: list = []
    cote_explicite: bool = False  # clienții anteriori foloseau 11/21 și pentru cotele istorice
@app.post("/tenants/{tenant_id}/bonuri/pagini")
def bonuri_pagini(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC518 / AC520] Paginile unui document de bonuri (PDF scanat sau poză) și bonurile separate de pe fiecare: previzualizarea, fără
    scriere; bonurile alese se trimit apoi la citire pe drumul obișnuit (`/portal/bon`)."""
    try:
        return _uc_tenants.bonuri_pagini(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/bonuri/de-verificat")
def bonuri_de_verificat(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.bonuri_de_verificat(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
class BonLinie(BaseModel):
    cont: str
    valoare: float
class BonAproba(BaseModel):
    comerciant: str = ""
    data: str
    total: float
    tva: float = 0
    linii: list[BonLinie]
    verificat_dublura: bool = False   # [17.5-K1, AC521] contabilul a verificat coincidența ambiguă: bonul nu e o dublură
    extras_linie_id: int | None = None   # [17.5-K63, AC886] «Plata din extras»: bonul plătit din avansul de trezorerie (542) al liniei alese
class BonScoate(BaseModel):
    motiv: str   # [17.5-K54, AC542] «dublura» sau «decupaj»
@app.post("/tenants/{tenant_id}/bonuri/{bon_id}/scoate")
def bon_scoate(tenant_id: int, bon_id: int, b: BonScoate, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """[17.5-K54, AC542] Scoate din lista de lucru un bon necontat (dublură refuzată, decupaj greșit), fără notă contabilă."""
    try:
        return _uc_tenants.bon_scoate(tenant_id, bon_id, b.motiv, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/bonuri/{bon_id}/aproba")
# [R55, 26.08.2026] Rolul e aici fiindca ruta scrie nota `validata` DIRECT — deci produce
# EVIDENTA, nu o propunere, si sare peste poarta de validare. Din cele 40 de rute care scriu
# in `inregistrari_linii`, 36 scriu `ciorna`; astea trei nu. E aceeasi clasa pe care R33 a
# reparat-o la nota de salarii (vezi antetul `core/salarii_contare.py`: „status='validata'
# direct -- ocolea patru-ochi"), ramasa nereparata in trei locuri.
def bon_aproba(tenant_id: int, bon_id: int, b: BonAproba,                ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_tenants.bon_aproba(tenant_id, bon_id, b, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# [R33] Nota propusa mecanic intra CIORNA. Validarea o face al doilea om - patru-ochi.


@app.post("/tenants/{tenant_id}/salarii-contare/propunere")
# [R33, decizia Costin 25.08.2026] Semnalul de coerenta nota-vs-D112 apare LA PROPUNERE:
# *„singurul moment in care omul poate face ceva cu informatia; la inchiderea lunii e prea tarziu,
# iar pe suprafata de control fiscal e o constatare despre trecut."*
#
# POST desi nu scrie nimic - acelasi precedent ca `calcul-cm` si `prapastie-salariu`. Regula pe
# care o respecta e cealalta: un GET n-are voie sa scrie (interdictia 6). Aici nu scrie nimeni.
def salarii_contare_propunere(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Nota pe care ar scrie-o statul de plata + divergentele fata de D112, cu ambele cifre."""
    try:
        return _uc_tenants.salarii_contare_propunere(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/salarii-contare")
# [R33] Actul: scrie nota CIORNA a statului de plata. Semnaleaza, NU blocheaza - divergenta se
# intoarce si dupa contare, ca sa nu se stinga prin ignorare (regula de la contradictiile pe
# statul de plata). Ciorna, nu validata: patru-ochi ramane.
def salarii_contare_scrie(tenant_id: int, an: int, luna: int, confirma: bool = False, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Scrie nota ciorna a statului de plata. Idempotent pe `document_ref` (interdictia 8:
    schema nu lasa un al doilea exemplar). [S3] `confirma`: recontabilizarea identică cu nota respinsă se face numai confirmată."""
    try:
        return _uc_tenants.salarii_contare_scrie(tenant_id, an, luna, ctx, confirma=confirma)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/amortizare")
# [R55, 26.08.2026] ruta scria nota `validata` direct; de atunci scrie CIORNA (`uc_tenants.tenant_amortizare` ->
# `nota_amortizare_ciorna`), iar evidența o face validarea notei. [deficiența 311, comanda Costin 17.10.2026 7.2 pct.4, verbatim în
# DECIZII] „generarea amortizării (lunară și restantă) la «Poate pregăti», validarea rămâne la «Poate valida»”.
def tenant_amortizare(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Genereaza nota de amortizare lunara: 6811 = cont_amortizare, per MF activ."""
    try:
        return _uc_tenants.tenant_amortizare(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/inchidere/regularizare-tva")
def tenant_regularizare_tva_luna(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 14, deficiența 688] Propune (ciornă) nota de regularizare a TVA — 4427 = 4426, diferența în 4423 / 4424 — la sfârșitul perioadei fiscale."""
    try:
        return _uc_tenants.tenant_regularizare_tva_luna(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/amortizare/restanta")
def tenant_amortizare_restanta(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[deficiența 281] Amortizarea tuturor lunilor restante până la (an, luna) inclusiv, o notă pe lună, dintr-o singură acțiune."""
    try:
        return _uc_tenants.tenant_amortizare_restanta(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
def _perioada_blocata(conn, schema, data_nota):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._perioada_blocata` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._perioada_blocata(conn, schema, data_nota)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _interval_cerut(valoare, nume, minim, maxim, unitate):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._interval_cerut` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._interval_cerut(valoare, nume, minim, maxim, unitate)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _cere_luna_deschisa(conn, schema, data):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cere_luna_deschisa` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_luna_deschisa(conn, schema, data)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _cere_admin_firma(ctx, mesaj):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cere_admin_firma` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_admin_firma(ctx, mesaj)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _declaratie_generata(conn, tenant_id, tip, an, luna):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._declaratie_generata` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._declaratie_generata(conn, tenant_id, tip, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _cere_perioada_deschisa(conn, schema, nota_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cere_perioada_deschisa` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_perioada_deschisa(conn, schema, nota_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/perioade-blocate")
def perioade_blocate_lista(tenant_id: int, an: Optional[int] = None, luna: Optional[int] = None, ctx=Depends(cere_cabinet)):
    """[08.10.2026, W2 + W3] `an` + `luna` opționale: și controalele închiderii lunii (blocaje + semnale)."""
    try:
        return _uc_tenants.perioade_blocate_lista(tenant_id, ctx, an=an, luna=luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _facturi_neincheiate_in_perioada(cur, schema, an, luna):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._facturi_neincheiate_in_perioada` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._facturi_neincheiate_in_perioada(cur, schema, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _ciorne_in_perioada(cur, schema, an, luna):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._ciorne_in_perioada` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._ciorne_in_perioada(cur, schema, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/perioade-blocate")
# [R58, decizia lui Costin 26.08.2026] Poarta VERIFICĂ înainte de a închide. Până azi făcea un
# singur INSERT — măsurat: închiderea lunii curente pe o firmă reală ar fi lăsat 5 ciorne
# închise înăuntru. Două condiții, amândouă cerute de el:
#   (1) ciorne nevalidate în perioadă — *„o ciornă închisă înăuntru nu se mai poate valida, nu se
#       mai poate șterge, și nu apare nicăieri"*;
#   (2) blocajul care EXISTĂ DEJA în `inchidere_luna` (e-Facturi primite și neînregistrate) —
#       *„o verificare care refuză motivat, dar nu oprește scrierile, e o afirmație despre
#       perioadă, nu o poartă."* Verificarea era scrisă și testată din 21.08; lipsea doar de pe
#       poartă. NU se duplică: se cheamă exact `inchidere_luna.blocaj`.
# Ce NU s-a adăugat, cu motivul lui: echilibrul și orfanii — cer o măsurătoare pe ce s-ar bloca
# azi pe firme reale, iar aia se discută separat.
def perioada_blocheaza(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.VALIDA)),
                       confirma_amortizare: bool = False, confirmare: bool = False):
    try:
        return _uc_tenants.perioada_blocheaza(tenant_id, an, luna, ctx, confirma_amortizare=confirma_amortizare, confirmare=confirmare)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/perioade-blocate")
# [R58] Redeschiderea e ACT CONSEMNAT, CU MOTIV — P15 și interdicția 36, care o cereau explicit.
# Până azi `DELETE` ștergea rândul, iar odată cu el dispăreau `blocat_de`, `blocat_la` și însuși
# faptul că perioada fusese închisă. Urma trăiește acum în `perioade_inchideri` (append-only,
# cu constrângerea de motiv în BAZĂ, nu doar aici — o urmă care se poate scrie fără motiv de pe
# altă cale n-ar fi o urmă). Poarta rămâne neatinsă: `_cere_luna_deschisa` citește ca înainte.
def perioada_deblocheaza(tenant_id: int, an: int, luna: int, motiv: str = "",                          ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.perioada_deblocheaza(tenant_id, an, luna, motiv, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/perioade-blocate/istoric")
# [R58] Urma se poate CITI — altfel ar fi scrisă degeaba. Cine a închis, cine a redeschis, când
# și de ce.
def perioade_istoric(tenant_id: int, an: Optional[int] = None, luna: Optional[int] = None,                      ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.perioade_istoric(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/jurnal")
def tenant_jurnal(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """Registrul-jurnal (OMFP 2634/2015, cod 14-1-1), pe luna ceruta.

    Confruntat cu norma pe 24.08.2026: coloana 1 (nr. curent de la 1 ianuarie), coloana 3
    (felul/numarul/data documentului justificativ) si totalizarea lunara lipseau. Toate trei
    se DERIVA aici, la citire - nicio cale de scriere nu se atinge. Ce nu se poate deriva
    ramane null: `note_fara_document` spune cate sunt, ca absenta sa fie numarata, nu ascunsa.
    """
    try:
        return _uc_tenants.tenant_jurnal(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# Sursele in care traieste un raport Z. Constanta, nu literal in SQL: gardul o citeste din AST
# si compara MULTIMEA, in loc sa caute un sir intr-un text (METODA §23).
# [P5 val 1b] Se IMPORTA din `core/raport_z.py`, unde sta si indexul care o impune in baza:
# doua liste scrise separat ar fi putut descrie doua multimi diferite, iar poarta din cod si
# indexul din baza ar fi aparat lucruri diferite fara ca nimic sa spuna.


def _cere_z_unic(cur, schema, numar):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._cere_z_unic` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_z_unic(cur, schema, numar)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/horeca/import-amef")
# [P5 val 1b, 10.09.2026] MUTATĂ PE FIR, după ce garanția pe care se sprijinea a devenit una
# a DATELOR. Până azi rămăsese `async def` deliberat: bucla îi serializa verificarea de
# unicitate a raportului Z, iar baza n-avea index care s-o înlocuiască. Acum îl are
# (`core/raport_z.py`), pus pe firmele noi din template și pe cele existente la pornire, deci
# serializarea buclei nu mai e nimănui necesară.
def horeca_import_amef(tenant_id: int, fisier: UploadFile = File(...), natura: Annotated[str, Form()] = "", defalcare: Annotated[str, Form()] = "",
                       ctx=Depends(cere_drept(_drepturi.PREGATI)),
                       bacsis_numerar: Annotated[str, Form()] = "0", bacsis_card: Annotated[str, Form()] = "0"):
    """Upload p7b/XML AMEF (OPANAF 146/2018 II.7) -> nota Raport Z CIORNA.
    Nota se genereaza pe cote reale din XML: 5311/5125 pe conturile de venit ale raportului, cu TVA colectată în 4427."""
    try:
        return _uc_tenants.horeca_import_amef(tenant_id, _octetii(fisier), ctx, natura=natura, defalcare=defalcare,
                                               bacsis_numerar=bacsis_numerar, bacsis_card=bacsis_card)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/horeca/raport-z")
# [R55, 26.08.2026] Rolul e aici fiindca ruta scrie nota `validata` DIRECT — deci produce
# EVIDENTA, nu o propunere, si sare peste poarta de validare. Din cele 40 de rute care scriu
# in `inregistrari_linii`, 36 scriu `ciorna`; astea trei nu. E aceeasi clasa pe care R33 a
# reparat-o la nota de salarii (vezi antetul `core/salarii_contare.py`: „status='validata'
# direct -- ocolea patru-ochi"), ramasa nereparata in trei locuri.
def horeca_raport_z(tenant_id: int, rz: RaportZ,
                    ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_tenants.horeca_raport_z(tenant_id, rz, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/horeca/rapoarte-z")
# [decizii 07.10 pct.3] rapoartele Z ale lunii, cu starea descărcării pe articol (ecranul Raport Z, la cantitativ-valoric)
def horeca_rapoarte_z(tenant_id: int, an: int, luna: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.horeca_rapoarte_z(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/horeca/raport-z/{nota_id}/fara-marfa")
# [decizii 07.10 pct.3] declarația EXPLICITĂ că în raportul Z nu s-a vândut marfă din stoc (altfel Z-ul nu se validează)
def horeca_z_fara_marfa(tenant_id: int, nota_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.horeca_z_fara_marfa(tenant_id, nota_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/horeca/raport-z/{nota_id}")
# [lotul 12, C139] „Șterge raportul Z”: numai Z-ul nevalidat (nota ciornă, luna deschisă), cu descărcările lui din stoc necontate, într-o
# tranzacție, cu urma în audit — Registrul jurnal trimite nota Z-ului aici (`note_derivate.UNDE["raport_z"]`). Același drept ca importul.
def horeca_z_sterge(tenant_id: int, nota_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_raport_z.horeca_z_sterge(tenant_id, nota_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.post("/tenants/{tenant_id}/banca/parse-extras")  # [api_intern_v1] parsare extras la upload - fara UI inca, pastrat deliberat
def banca_parse_extras(tenant_id: int, fisier: UploadFile = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.banca_parse_extras(tenant_id, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/tenants/{tenant_id}/stat-plata")
def tenant_stat_plata(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.tenant_stat_plata(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/tenants/{tenant_id}/fluturas/{salariat_id}")
# [R52] Poartă salariul unei PERSOANE — date despre cineva care nu e firma.
def tenant_fluturas(tenant_id: int, salariat_id: int, an: int, luna: int,
                    ctx=Depends(cere_drept(_drepturi.PREGATI)), exemplar_id: int | None = None):
    # [PIVOT 04.10.2026, DECIZII] R52 răsturnat de Costin: „Asistentul cu «Poate pregăti» vede, pe firmele alocate,
    # PDF-ul chitanței, fotografia bonului și fluturașul (salariile le vede oricum în statul de plată; nu poate
    # emite/certifica ce nu vede).” Nota [R52] de deasupra rămâne ca istoric (decoratorul e înghețat).
    try:
        pdf = _uc_tenants.tenant_fluturas(tenant_id, salariat_id, an, luna, ctx, exemplar_id=exemplar_id) if exemplar_id is not None else _uc_tenants.tenant_fluturas(tenant_id, salariat_id, an, luna, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="fluturas_{salariat_id}_{an}_{luna:02d}.pdf"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ---------------------------------------------------------------------------------------------
# [stat_emis 21.08.2026] Statul de plata ca DOCUMENT EMIS. Pana aici, statul si fluturasul se
# recalculau la fiecare afisare: un fluturas dat unui om in ianuarie putea iesi altfel in iulie.
# Emiterea ingheata cifrele cu amprenta; divergenta fata de recalcul se SEMNALEAZA; corectia e al
# doilea exemplar, care il refera pe primul. Aplicatia nu corecteaza singura - contabilul decide.
def _cere_an_luna(corp):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._cere_an_luna` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cere_an_luna(corp)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stat-plata/emite")
# [R42] „iese către un om" — statul se îngheață cu amprentă, exemplar numerotat (P4).
# Dreptul fin `poate_valida` rămâne, verificat în corp: rolul e condiția, dreptul e a doua.
def tenant_stat_emite(tenant_id: int, corp: dict = Body(...),
                      ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {an, luna}. Idempotent: cine are deja exemplar nu primeste al doilea (ala e o corectie)."""
    try:
        return _uc_tenants.tenant_stat_emite(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/stat-plata/emis")
def tenant_stat_emis(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """Exemplarele emise + contradictiile DERIVATE (emis vs recalcul de acum). Nu scrie nimic."""
    try:
        return _uc_tenants.tenant_stat_emis(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stat-plata/corectie")
def tenant_stat_corectie(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {salariat_id, an, luna}. Al doilea exemplar. Primul ramane - el a ajuns la om."""
    try:
        return _uc_tenants.tenant_stat_corectie(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stat-plata/motiv")
def tenant_stat_motiv(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {exemplar_id, motiv}. ASUMA divergenta, nu o sterge: ramane in lista, cu cine si cand."""
    try:
        return _uc_tenants.tenant_stat_motiv(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/plata-salarii-preview")
def tenant_plata_salarii_preview(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """[F134] Sumar inainte de generarea fisierului SEPA: cate plati, total, cine e exclus (fara IBAN)."""
    try:
        return _uc_tenants.tenant_plata_salarii_preview(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/plata-salarii-fisier")
# [R45] POST, nu GET: producerea fișierului care pleacă la bancă e un ACT, iar un GET n-are
# voie să scrie (interdicția 6, `core/test_get_fara_scriere.py`). Metoda contrazicea fapta.
def tenant_plata_salarii_fisier(tenant_id: int, an: int, luna: int,
                                ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[F134] Fisierul SEPA/ISO 20022 pain.001.001.03 de plata a salariilor NET pe card (download).
    [R45] Se pastreaza: continut, moment, autor, amprenta, numar de exemplar."""
    try:
        xml, meta = _uc_tenants.tenant_plata_salarii_fisier(tenant_id, an, luna, ctx)
        return Response(content=xml, media_type="application/xml",
                        headers={"Content-Disposition": f'attachment; filename="{meta["fisier"]}"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ---- [F125] clasificare manuala D390 (reclasificare + adaugare) ----
def _schema_cabinet_sau_404(ctx, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._schema_cabinet_sau_404` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._schema_cabinet_sau_404(ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/d390-clasificare")
def d390_clasificare_stare(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """Operatiunile auto-derivate (cu tipul curent) + liniile manuale, pt ecranul de clasificare."""
    try:
        return _uc_tenants.d390_clasificare_stare(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/d390-clasificare/reclasificare")
def d390_reclasificare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Override tip pe o operatiune auto: {an, luna, directie, tara, cod, tip}."""
    try:
        return _uc_tenants.d390_reclasificare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d390-clasificare/manual")
def d390_manual_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Adauga linie pur manuala: {an, luna, tip, tara, cod, den, baza}."""
    try:
        return _uc_tenants.d390_manual_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/d390-clasificare/manual/{mid}")
def d390_manual_sterge(tenant_id: int, mid: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.d390_manual_sterge(tenant_id, mid, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [D301 27.07.2026] Introducerea operatiunilor D301 (decont special TVA). Geaman cu
# d390-clasificare: grila lunara + adaugare + stergere, cere_cabinet (operatiuni de contabil).
@app.get("/tenants/{tenant_id}/d301-operatiuni")
def d301_operatiuni_lista(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """Operatiunile lunii + nomenclatoare (tipuri, valute, cote period-aware) pt ecranul D301."""
    try:
        return _uc_tenants.d301_operatiuni_lista(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d301-operatiuni")
def d301_operatiuni_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Adauga o operatiune: {an, luna, tip, nr_doc, data_doc, val_valuta, tip_valuta, curs, cota}."""
    try:
        return _uc_tenants.d301_operatiuni_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/d301-operatiuni/{op_id}")
def d301_operatiuni_sterge(tenant_id: int, op_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.d301_operatiuni_sterge(tenant_id, op_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)




# [B2/B3 D300] Randuri manuale D300 (Decont TVA). Geaman cu d301-operatiuni: grila lunara +
# adaugare + stergere, cere_cabinet (operatiuni de contabil). Persistate in d300_manual;
# d300.genereaza le re-citeste pe calea de depunere (paritate preview<->depunere).
@app.get("/tenants/{tenant_id}/d300-manual")
def d300_manual_lista(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """Randurile manuale ale perioadei + randurile inca disponibile de adaugat (allow-list minus
    auto-derivate minus deja introduse), cu etichete oficiale din backend."""
    try:
        return _uc_tenants.d300_manual_lista(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d300-manual")
def d300_manual_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Adauga/actualizeaza un rand manual D300: {an, luna, rand, baza, tva, descriere}."""
    try:
        return _uc_tenants.d300_manual_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/d300-manual/{rid}")
def d300_manual_sterge(tenant_id: int, rid: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.d300_manual_sterge(tenant_id, rid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class AdeverintaIn(BaseModel):  # F136
    scop: Optional[str] = None
    mentiuni: Optional[str] = None
    serie_ci: Optional[str] = None
    nr_ci: Optional[str] = None
    functie: Optional[str] = None
    tip_contract: Optional[str] = None
    nr_cim: Optional[str] = None
    data_cim: Optional[str] = None
    departament: Optional[str] = None
    vechime_munca: Optional[str] = None
    vechime_specialitate: Optional[str] = None
    venit_an_precedent: Optional[float] = None
    sporuri: Optional[str] = None
    retineri: Optional[str] = None
    nr_iesire: Optional[str] = None
    data_iesire: Optional[str] = None
    an: Optional[int] = None
    luna: Optional[int] = None

@app.post("/tenants/{tenant_id}/salariati/{salariat_id}/adeverinta")
# [R42] „iese către un om" — adeverința pleacă la salariat (art. 34(5) Codul muncii).
def tenant_adeverinta(tenant_id: int, salariat_id: int, date: AdeverintaIn,
                      ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """F136: adeverinta de salariat (art. 34(5) Codul muncii) -> PDF."""
    try:
        pdf = _uc_tenants.tenant_adeverinta(tenant_id, salariat_id, date, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="adeverinta_{salariat_id}.pdf"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/salariati/{salariat_id}/pontaj")
def tenant_pontaj_get(tenant_id: int, salariat_id: int, an: int, luna: int, ctx=Depends(cere_context)):
    """F135: grila lunara de pontaj (informativ) - zile lucratoare, exceptii, rezumat."""
    try:
        return _uc_tenants.tenant_pontaj_get(tenant_id, salariat_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class PontajIn(BaseModel):
    zi: str
    stare: Optional[str] = None

@app.put("/tenants/{tenant_id}/salariati/{salariat_id}/pontaj")
def tenant_pontaj_set(tenant_id: int, salariat_id: int, date: PontajIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """F135: seteaza starea unei zile (stare goala/prezent = sterge exceptia)."""
    try:
        return _uc_tenants.tenant_pontaj_set(tenant_id, salariat_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class ConfirmaPontajIn(BaseModel):
    an: int
    luna: int


@app.get("/tenants/{tenant_id}/facturi/perioada")
def tenant_facturi_perioada(tenant_id: int, an: int, luna: int, ctx=Depends(cere_context)):
    """[cap.23, 21.08.2026] Starea INCHIDERII lunii pe domeniul `facturi`: confirmat / cine / cand,
    daca se poate confirma acum si — daca nu — DE CE (documente primite de la ANAF, neinregistrate)."""
    try:
        return _uc_tenants.tenant_facturi_perioada(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/perioada/confirma")
def tenant_facturi_perioada_confirma(tenant_id: int, date: ConfirmaPontajIn,                                      ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """[cap.23] Declara luna INCHISA pe facturi: evidenta ei devine autoritativa, iar semaforul se poate
    sprijini pe ea cand spune ca o declaratie nu se datoreaza. „Poate valida”: închiderea lunii (decizia Costin
    04.10.2026); redeschiderea manuală e a administratorului (deblocarea unei perioade închise).
    REFUZA motivat daca stim de e-Facturi primite si neinregistrate — nu lasam pe cineva sa declare
    complet ceva ce noi vedem deja ca nu e."""
    try:
        return _uc_tenants.tenant_facturi_perioada_confirma(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/perioada/redeschide")
def tenant_facturi_perioada_redeschide(tenant_id: int, date: ConfirmaPontajIn,                                        ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[cap.23] Redeschide luna (o corectie de facturi cere redeschiderea). Simetric cu confirmarea;
    o modificare de facturi o face oricum AUTOMAT (facturi_api._redeschide_luna)."""
    try:
        return _uc_tenants.tenant_facturi_perioada_redeschide(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/pontaj/confirma")
def tenant_pontaj_confirma(tenant_id: int, date: ConfirmaPontajIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[cap.23] Confirma pontajul lunii -> devine AUTORITATIV pentru salarizare (tichete pe zile efectiv
    lucrate). „Poate pregăti” — pontajul e munca curentă (decizia Costin 04.10.2026). Idempotent."""
    try:
        return _uc_tenants.tenant_pontaj_confirma(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# cf_verificari_v1: verificari contabile reutilizabile (echilibru + trezorerie)
def _verifica_documente_pozate(schema):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._verifica_documente_pozate` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._verifica_documente_pozate(schema)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _verificari_contabile(schema, an, luna):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._verificari_contabile` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._verificari_contabile(schema, an, luna)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/firme/{tenant_id}/verificari")
def firma_verificari(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_firme.firma_verificari(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _tenant_pentru_documente(ctx, tenant_id):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._tenant_pentru_documente` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._tenant_pentru_documente(ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/portal/bon")
def portal_bon(fisiere: list[UploadFile] = File(...), tenant_id: Optional[int] = None, ctx=Depends(cere_context)):
    """Extrage datele bonului cu AI si salveaza ca DRAFT (status='extras') + pozele pe disc.
    Intra la contabil doar dupa confirmarea clientului (POST /portal/bon/{id}/confirma)."""
    try:
        return _uc_portal.portal_bon([(_octetii(_f), _f.filename) for _f in fisiere], tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _bon_imagine_cale(schema, bon_id, n):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._bon_imagine_cale` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._bon_imagine_cale(schema, bon_id, n)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/portal/bon/{bon_id}/confirma")
def portal_bon_confirma(bon_id: int, tenant_id: Optional[int] = None, ctx=Depends(cere_context)):
    """Clientul confirma ca poza e intreaga si lizibila -> bonul intra la contabil."""
    try:
        return _uc_portal.portal_bon_confirma(bon_id, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/portal/bon/{bon_id}")
def portal_bon_sterge(bon_id: int, tenant_id: Optional[int] = None, ctx=Depends(cere_context)):
    """Clientul reface poza -> draftul (status='extras') si pozele lui se sterg."""
    try:
        return _uc_portal.portal_bon_sterge(bon_id, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/portal/bon/{bon_id}/imagine/{n}")
def portal_bon_imagine(bon_id: int, n: int, tenant_id: Optional[int] = None, ctx=Depends(cere_context)):
    from fastapi.responses import FileResponse
    t = _tenant_pentru_documente(ctx, tenant_id)
    cale = _bon_imagine_cale(t["schema_name"], bon_id, n)
    if not cale:
        raise HTTPException(404, "imagine inexistentă")
    return FileResponse(cale)

@app.get("/tenants/{tenant_id}/bonuri/{bon_id}/imagine/{n}")
# [R52] Fotografia unui bon: orice apare pe hârtia aia, inclusiv ce nu ține de firmă.
def cabinet_bon_imagine(tenant_id: int, bon_id: int, n: int,
                        ctx=Depends(cere_drept(_drepturi.PREGATI))):
    # [PIVOT 04.10.2026, DECIZII] R52 răsturnat de Costin: „Asistentul cu «Poate pregăti» vede, pe firmele alocate,
    # PDF-ul chitanței, fotografia bonului și fluturașul (salariile le vede oricum în statul de plată; nu poate
    # emite/certifica ce nu vede).” Nota [R52] de deasupra rămâne ca istoric (decoratorul e înghețat).
    try:
        cale = _uc_tenants.cabinet_bon_imagine(tenant_id, bon_id, n, ctx)
        return FileResponse(cale)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/tenants/{tenant_id}/bonuri/{bon_id}/facturi-candidate")
def bon_facturi_candidate(tenant_id: int, bon_id: int, ctx=Depends(cere_cabinet)):
    """Pentru o chitanta: facturile PRIMITE, neplatite, care ar putea fi stinse de ea.
    Ordonare: potrivire CUI intai, apoi apropiere de suma."""
    try:
        return _uc_tenants.bon_facturi_candidate(tenant_id, bon_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class ChitantaStinge(BaseModel):
    data: str
    suma: float
    partener: str = ""
    cui: str = ""
    document: str = ""
    factura_id: Optional[int] = None

@app.post("/tenants/{tenant_id}/bonuri/{bon_id}/stinge")
def chitanta_stinge(tenant_id: int, bon_id: int, c: ChitantaStinge,                     ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Chitanta certificata de contabil: plata furnizor prin Registrul de casa
    (casa_api.adauga -> 401=5311 ciorna + operatiune casa + verificare plafon).
    Optional leaga si marcheaza platita factura primita."""
    try:
        return _uc_tenants.chitanta_stinge(tenant_id, bon_id, c, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# chitante_emise_v1
class ChitantaEmite(BaseModel):
    data: str
    suma: float
    factura_id: Optional[int] = None
    # [D394 Î2] chitanța de VÂNZARE fără factură (firmă exceptată de la AMEF): cota + clientul + ce reprezintă
    cota_tva: Optional[float] = None
    client_nume: Optional[str] = None
    reprezentand: Optional[str] = None

@app.post("/tenants/{tenant_id}/chitante")
# [R42] „iese către un om" — chitanța (14-4-1) e document cu regim de numerotare.
def chitanta_emite(tenant_id: int, c: ChitantaEmite, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Emite chitanta (cod 14-4-1, Ordin 2634/2015) pentru incasare in numerar:
    numerotare pe serie per firma + operatiune in Registrul de casa prin casa_api
    (5311=4111, nota ciorna, verificare plafon Legea 70/2015). Fara factura, cu `cota_tva`, la firma exceptata de la
    AMEF (OUG 28/1999 art.2): vanzare -> 5311 = cont venit + 5311 = 4427 (D394 Î2)."""
    try:
        return _uc_tenants.chitanta_emite(tenant_id, c, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class ChitantaCota(BaseModel):
    cota_tva: Optional[float] = None

@app.put("/tenants/{tenant_id}/chitante/{chitanta_id}/cota")
# [D394 Î2] scrie pe nota ciornă a chitanței (venit + 4427) — rol de firmă, ca emiterea.
def chitanta_cota(tenant_id: int, chitanta_id: int, c: ChitantaCota, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Stabileste cota de TVA a unei chitante fara factura emise inainte ca firma sa fie marcata exceptata de la AMEF
    (OUG 28/1999 art.2): nota ciorna 5311=4111 devine 5311 = cont venit + 5311 = 4427, iar chitanta intra in D394 Î2."""
    try:
        return _uc_tenants.chitanta_cota(tenant_id, chitanta_id, c, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/chitante")
def chitante_lista(tenant_id: int, factura_id: Optional[int] = None, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.chitante_lista(tenant_id, factura_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/chitante/{chitanta_id}/pdf")
# [R52] Poartă numele și suma plătită de un terț.
def chitanta_pdf(tenant_id: int, chitanta_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    # [PIVOT 04.10.2026, DECIZII] R52 răsturnat de Costin: „Asistentul cu «Poate pregăti» vede, pe firmele alocate,
    # PDF-ul chitanței, fotografia bonului și fluturașul (salariile le vede oricum în statul de plată; nu poate
    # emite/certifica ce nu vede).” Nota [R52] de deasupra rămâne ca istoric (decoratorul e înghețat).
    try:
        pdf, r = _uc_tenants.chitanta_pdf(tenant_id, chitanta_id, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="chitanta_%s_%s.pdf"' % (r[0], r[1])})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/portal/documente/luni")
def portal_documente_luni(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_documente_luni(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.get("/tenants/{tenant_id}/balanta")
def cabinet_balanta_date(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    """[lista 5, 30.08.2026] Balanta ca DATE, nu ca PDF.

    Pana azi singura cale spre cifrele balantei era `documente/balanta`, care intoarce un fisier:
    ecranul avea titlu, navigare pe luna si un buton de descarcare, atat. O cifra pe care n-o poti
    citi decat descarcand-o nu se poate verifica pe ecran - chiar asta e criteriul listei 5.

    Inchiderea vine ODATA cu randurile, si ca obiect, nu ca propozitie: pe o balanta goala starea e
    `nimic_de_verificat`, nu `se_inchide`.
    """
    try:
        return _uc_tenants.cabinet_balanta_date(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/balanta-parteneri")
def cabinet_balanta_parteneri(tenant_id: int, an: int, luna: int, cont: str, ctx=Depends(cere_cabinet)):
    """[17.5-K60, AC834] Rândul unui cont de terți din balanța lunii, deschis pe parteneri (Legea 82/1991 art. 16; OMFP 1802/2014 pct. 329
    alin. (1), pct. 349), cu rândul «Partener neidentificat» și confruntarea cu rândul sintetic. Numai citire."""
    try:
        return _uc_tenants.cabinet_balanta_parteneri(tenant_id, an, luna, cont, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/registru-evidenta-fiscala")
def registru_fiscal_citeste(tenant_id: int, an: int, varianta: str = "profit",                             totalizare: str = "an", trim: int = None, ctx=Depends(cere_cabinet)):
    """[lista 3, 30.08.2026] Registrul de evidență fiscală. Sunt DOUĂ, nu unul.

    `profit` — CF art. 19 alin. (7) + HG 1/2016 pct. 8, derivat din aceleași câmpuri din care iese
    D101. `venituri_pf` — CF art. 68 alin. (8)-(9) + OMFP 3254/2017, ținut pe fiecare sursă din
    fiecare categorie de venit.
    """
    try:
        return _uc_tenants.registru_fiscal_citeste(tenant_id, an, varianta, totalizare, ctx, trim=trim)   # [17.5-K62, AC886] trimestrul
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/registru-evidenta-fiscala")
def registru_fiscal_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Înscrie un rând în varianta PERSOANE FIZICE — singura care se completează.

    Varianta pe profit se derivă din D101 și n-are ce primi: un `POST` pe ea ar însemna o a doua
    sursă de adevăr despre același an.
    """
    try:
        return _uc_tenants.registru_fiscal_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/ajustari-fiscale")
def ajustari_fiscale_lista(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    """[deficiența 378, comanda Costin 8.2] Ajustările fiscale ale anului (Registrul de evidență fiscală, varianta pe profit) și rândurile
    D101 pe care se pot scrie. Sursa unică pentru D100 trimestrial și D101 (`core/ajustari_fiscale.py`)."""
    try:
        return _uc_tenants.ajustari_fiscale_lista(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/ajustari-fiscale")
def ajustari_fiscale_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Scrie o ajustare fiscală pe trimestrul ei (rândul D101, suma, descrierea, documentul)."""
    try:
        return _uc_tenants.ajustari_fiscale_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/ajustari-fiscale/{ajustare_id}")
def ajustari_fiscale_sterge(tenant_id: int, ajustare_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Șterge o ajustare fiscală greșită (se scrie din nou corect)."""
    try:
        return _uc_tenants.ajustari_fiscale_sterge(tenant_id, ajustare_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/registru-inventar")
def registru_inventar_citeste(tenant_id: int, exercitiu: int,                               momentul: str = "sfarsit_exercitiu",                               ctx=Depends(cere_cabinet)):
    """[lista 3, 30.08.2026] Registrul-inventar (cod 14-1-2), al doilea registru obligatoriu.

    Legea 82/1991 art. 20 il cere; OMFP 2634/2015 Anexa 2 ii spune continutul. Poarta COMUNA, ca la
    registrele art. 321 si din acelasi motiv.
    """
    try:
        return _uc_tenants.registru_inventar_citeste(tenant_id, exercitiu, momentul, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/registru-inventar/propunere")
def registru_inventar_propunere(tenant_id: int, an: int, luna: int = 12,                                 ctx=Depends(cere_cabinet)):
    """Coloana 3 PROPUSA din balanta — soldurile pe cont, ca sa nu fie retastate.

    Nu creeaza niciun rand si NU atinge coloana 4: valoarea de inventar vine din numararea faptica.
    Un ajutor care ar completa si coloana 4 ar produce un registru fara nicio diferenta, adica o
    inventariere perfecta care nu s-a facut.
    """
    try:
        return _uc_tenants.registru_inventar_propunere(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/registru-inventar")
def registru_inventar_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Inscrie un rand. Refuzul iese pe contractul comun `detail.erori_campuri`."""
    try:
        return _uc_tenants.registru_inventar_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _mesaj_scurt_inventar(e):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._mesaj_scurt_inventar` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._mesaj_scurt_inventar(e)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/registre-art321/{fel}")
def registre_art321_citeste(tenant_id: int, fel: str, an: Optional[int] = None,                             ctx=Depends(cere_cabinet)):
    """[lista 3, 30.08.2026] Cele doua registre cerute de art. 321 alin. (4) CF, prin normele lui.

    POARTA COMUNA, nu cea de citire-istorica. Registrul e o clasa NOUA de acces, nu a doua iesire a
    unui artefact vechi — iar zavorul din `test_poarta_citire_istorica` cere exact ca o intrare care
    nu e nici din cele 13 de la deschidere, nici pereche declarata a uneia, sa nu treaca. Daca
    vreodata se va cere citirea registrului pe o firma scoasa din portofoliu, se declara acolo, cu
    propozitie scrisa.
    """
    try:
        return _uc_tenants.registre_art321_citeste(tenant_id, fel, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/registre-art321/{fel}")
def registre_art321_adauga(tenant_id: int, fel: str, corp: dict = Body(...),                            ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Inscrie un rand. Refuzul de completitudine iese ca 400 CU campul si temeiul, nu ca proza.

    Pe contractul care EXISTA deja — `detail.erori_campuri = [{camp, mesaj}]`, normalizat de
    `static/js/api.js` si randat de trei ecrane. Un contract paralel, oricat de bine gandit, ar fi
    insemnat ca acelasi fel de refuz se citeste in doua feluri; `temei` se adauga ALATURI de el,
    fiindca niciun refuz de-al nostru nu se rosteste fara norma pe care se sprijina.
    """
    try:
        return _uc_tenants.registre_art321_adauga(tenant_id, fel, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/documente/balanta")
def cabinet_documente_balanta(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        pdf = _uc_tenants.cabinet_documente_balanta(tenant_id, an, luna, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="balanta_{an}_{luna:02d}.pdf"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/portal/documente/balanta")
def portal_documente_balanta(an: int, luna: int, tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        pdf = _uc_portal.portal_documente_balanta(an, luna, tenant_id, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="balanta_{an}_{luna:02d}.pdf"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# === API PUBLIC === # api_public_v1
def cere_api_key(x_api_key: Optional[str] = Header(None)):
    from core import api_public as _ap
    if not x_api_key:
        raise HTTPException(401, "Lipsește cheia API (antetul X-Api-Key).")   # [lotul 13, 608]
    with db.get_conn() as conn:
        firm_id = _ap.verifica(conn, x_api_key)
    if not firm_id:
        raise HTTPException(401, "Cheia API nu e validă sau a fost revocată.")   # [lotul 13, 608]
    return {"firm": firm_id}


def _api_schema(actx, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._api_schema` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._api_schema(actx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/cabinet/api-chei")  # api_public_v1
def api_cheie_creeaza(corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_cabinet.api_cheie_creeaza(corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/api-chei")  # api_public_v1
def api_chei_lista(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_cabinet.api_chei_lista(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/cabinet/api-chei/{kid}")  # api_public_v1
def api_cheie_revoca(kid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_cabinet.api_cheie_revoca(kid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/api/v1/firme")  # api_public_v1
def apiv1_firme(actx=Depends(cere_api_key)):
    try:
        return _uc_api.apiv1_firme(actx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/api/v1/firme/{tenant_id}/facturi")  # api_public_v1
def apiv1_facturi(tenant_id: int, an: Optional[int] = None, luna: Optional[int] = None,                   actx=Depends(cere_api_key)):
    try:
        return _uc_api.apiv1_facturi(tenant_id, an, luna, actx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/api/v1/firme/{tenant_id}/kpi")  # api_public_v1
def apiv1_kpi(tenant_id: int, an: Optional[int] = None, luna: Optional[int] = None,               actx=Depends(cere_api_key)):
    try:
        return _uc_api.apiv1_kpi(tenant_id, an, luna, actx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/api/v1/firme/{tenant_id}/balanta")  # api_public_v1
def apiv1_balanta(tenant_id: int, an: int, luna: int, actx=Depends(cere_api_key)):
    try:
        return _uc_api.apiv1_balanta(tenant_id, an, luna, actx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# === LINK PLATA === scos 06.09.2026, odata cu retragerea caii de plata online (decizia 75).
# Ruta `POST /tenants/{tenant_id}/facturi/{factura_id}/link-plata` a fost STEARSA, nu lasata
# sa refuze: butonul care o chema nu mai exista, deci ea ramasese fara apelant — clasa R70.
# *O ruta care doar refuza nu e o poarta, e o ramasita.*

# === PLATA ONLINE === retrasa complet 06.09.2026 (decizia 75).
#
# Au fost trei rute: generarea linkului (din ecran) si cele doua publice (pagina + confirmarea).
# TOATE sunt scoase. Ordinea in care au cazut e a portii, si fiecare pas a fost intemeiat:
#   1. butonul scos din ecran  -> ruta de generare a ramas fara apelant (R70) -> scoasa;
#   2. confirmarea, care doar refuza -> «pas fara efect derivabil»: nu se mai poate scrie
#      nicio verificare pe ea -> scoasa;
#   3. pagina publica era piatra de mormant pentru un link vechi — dar linkuri vechi NU
#      EXISTA: masurat, ZERO generate vreodata pe toate cele 20 de firme. *O piatra de
#      mormant la care nu poate ajunge nimeni nu e o curtoazie, e cod mort.*
#
# Decizia, refuzul si motivul traiesc in `core/plati.py` (comutatorul `CALEA_ONLINE_ACTIVA`),
# pazite de `core/test_plata_izolare.py`. Reactivarea cere o decizie noua, nu un `if` sters.

@app.post("/api/v1/firme/{tenant_id}/facturi")  # api_public_v1
def apiv1_factura_emite(tenant_id: int, corp: dict = Body(...), actx=Depends(cere_api_key)):
    """[lotul 12, C84] Câmp opțional al corpului: `dovada_transport: true` = „am dovada transportului” (livrarea intracomunitară de bunuri).
    Fără el, factura se emite cu `avertismente: [AVERTISMENT_LIC_FARA_DOVADA]` (avertisment, nu refuz — decizia Costin 12.3 pct.7)."""
    try:
        return _uc_api.apiv1_factura_emite(tenant_id, corp, actx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/woocommerce/sincronizeaza")  # wc_sinc_v1
def wc_sinc(tenant_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    from core import woocommerce as _wc
    schema = _schema_sau_404(ctx, tenant_id)
    # [P5 val 3] `sincronizeaza` isi deschide singura conexiunile: una pentru config, alta pentru
    # scriere — iar intre ele nu tine niciuna peste apelul de 30 s catre magazin.
    r = _wc.sincronizeaza(schema)
    if r.get("eroare"):
        _ec = r.get("erori_campuri")  # [G10] contract {mesaj, erori_campuri}
        raise HTTPException(422, detail={"mesaj": r["eroare"], "erori_campuri": _ec} if _ec else r["eroare"])
    return r


@app.get("/tenants/{tenant_id}/woocommerce/config")  # wc_config_get_v1
def wc_config_get(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.wc_config_get(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.put("/tenants/{tenant_id}/woocommerce/config")  # wc_sinc_v1
# [R42 (d)] Pornirea și oprirea unui canal cer `admin_firma`. Costin: *„nu e organizare internă —
# e o decizie despre cum comunică firma cu autoritatea și cu clienții."* Ruta asta scrie chiar
# cheile canalului: cu ele pline canalul e pornit, golite îl oprește.
def wc_config(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_tenants.wc_config(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/consolidare")  # consolidare_v1
def cabinet_consolidare(an: Optional[int] = None, luna: Optional[int] = None,                         ctx=Depends(cere_cabinet)):
    try:
        return _uc_cabinet.cabinet_consolidare(an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/kpi")  # portal_kpi_v1
def portal_kpi(an: Optional[int] = None, luna: Optional[int] = None,                tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_kpi(an, luna, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/cashflow")  # portal_cashflow_v1
def portal_cashflow(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_cashflow(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/facturi")
def portal_facturi(tenant_id: Optional[int] = None, an: Optional[int] = None,                    luna: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_facturi(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/declaratii")
def portal_declaratii(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_declaratii(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# ICRD_RECOMANDA_UNIFICAT_V1
def _trimite_recomandari(emails, html, subiect):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._trimite_recomandari` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._trimite_recomandari(emails, html, subiect)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

def _mesaj_recomanda_client_html(nume_firma):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._mesaj_recomanda_client_html` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._mesaj_recomanda_client_html(nume_firma)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

class RecomandareClientIn(BaseModel):
    emails: list[str]

@app.get("/portal/recomanda/preview")
def portal_recomanda_preview(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_recomanda_preview(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/portal/recomanda")
def portal_recomanda(date: RecomandareClientIn, tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_recomanda(date, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/povesti")
def portal_povesti(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_povesti(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# ICRD_SOLICITARI_V1 - bucla solicitari client <-> cabinet
class SolicitareIn(BaseModel):
    mesaj: str

@app.get("/portal/solicitari/contor")  # [icrd_sol_badge_v1] necitite de la cabinet, pt clientul curent
def portal_solicitari_contor(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_solicitari_contor(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/portal/solicitari")
def portal_solicitari_lista(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_solicitari_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/portal/solicitari")
def portal_solicitari_trimite(date: SolicitareIn, tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_solicitari_trimite(date, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/solicitari")
def cabinet_solicitari_lista(tenant_id: int, ctx=Depends(cere_context)):
    try:
        return _uc_tenants.cabinet_solicitari_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/solicitari")
# [R42] „iese către un om" — răspunsul pleacă pe email la clientul firmei.
def cabinet_solicitari_raspunde(tenant_id: int, date: SolicitareIn,                                 ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cabinet_solicitari_raspunde(tenant_id, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/portal/acasa")  # [p91_portal_acasa] status ANAF + scadente pentru firma clientului
def portal_acasa(tenant_id: Optional[int] = None, ctx=Depends(cere_client)):
    try:
        return _uc_portal.portal_acasa(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# === ASISTENTI_API ROUTES ===


def _cer_admin_cabinet(ctx):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._cer_admin_cabinet` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._cer_admin_cabinet(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [17.5-Z6, AC927] asistentul AI al cabinetului: gestionarea lui (numai șeful), acordul, plafonul, cererea, coada omului și comutatorul platformei
from core import uc_asistent_ai as _uc_ai


def _ai(fn, *a):
    try:
        return fn(*a)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/asistent-ai")
def asistent_ai_stare(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.stare, ctx)


@app.post("/cabinet/asistent-ai")
def asistent_ai_creeaza(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.creeaza, ctx)


@app.post("/cabinet/asistent-ai/opreste")
def asistent_ai_opreste(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.opreste, ctx)


@app.post("/cabinet/asistent-ai/reactiveaza")
def asistent_ai_reactiveaza(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.reactiveaza, ctx)


@app.post("/cabinet/asistent-ai/firme/{tenant_id}")
def asistent_ai_aloca(tenant_id: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.aloca, tenant_id, ctx)


@app.delete("/cabinet/asistent-ai/firme/{tenant_id}")
def asistent_ai_dezaloca(tenant_id: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.dezaloca, tenant_id, ctx)


@app.post("/cabinet/asistent-ai/firme/{tenant_id}/acord")
def asistent_ai_accepta_acord(tenant_id: int, date: dict = Body(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.accepta_acord, tenant_id, date, ctx)


@app.delete("/cabinet/asistent-ai/firme/{tenant_id}/acord")
def asistent_ai_retrage_acord(tenant_id: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.retrage_acord, tenant_id, ctx)


@app.put("/cabinet/asistent-ai/firme/{tenant_id}/plafon")
def asistent_ai_plafon(tenant_id: int, date: dict = Body(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.plafon, tenant_id, date, ctx)


@app.post("/cabinet/asistent-ai/firme/{tenant_id}/cere")
def asistent_ai_cere(tenant_id: int, date: dict = Body(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    return _ai(_uc_ai.cere, tenant_id, date, ctx)


@app.get("/tenants/{tenant_id}/asistent-ai/la-om")  # [api_intern_v1] [17.5-Z6, AC927 C5] coada omului: documentele lăsate de asistentul AI, pentru integrarea în De validat (lotul ecranului)
def asistent_ai_la_om(tenant_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    return _ai(_uc_ai.la_om, tenant_id, ctx)


@app.post("/tenants/{tenant_id}/asistent-ai/la-om/{lucrare_id}/rezolva")  # [api_intern_v1] [17.5-Z6, AC927 C5] închiderea de către om; jobul o face singur când omul a preluat documentul
def asistent_ai_rezolva(tenant_id: int, lucrare_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    return _ai(_uc_ai.rezolva, tenant_id, lucrare_id, ctx)


@app.post("/admin/asistent-ai/comutator")  # [api_intern_v1] [17.5-Z6, AC927 C9] comutatorul comercial: pornit numai în probe, de administratorul platformei
def asistent_ai_comutator(date: dict = Body(...), ctx=Depends(cere_rol("superadmin"))):
    return _ai(_uc_ai.comutator, date, ctx)


@app.get("/asistenti")
def asistenti_lista(ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_lista(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/asistenti/{uid}")
def asistenti_detalii(uid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_detalii(uid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# === ASISTENT NOU === # asistent_nou_v1
class AsistentNouIn(BaseModel):
    email: str
    nume: str = ""
    poate_pregati: bool = True    # [drepturi_rol 04.10.2026] „Poate pregăti” = munca curentă a oricărui asistent
    poate_valida: bool = False
    poate_depune: bool = False    # [319, 17.10.2026] ce poate face și firmele, din aceeași invitație (cardul „Adaugă echipa”)
    firme: List[int] = []

@app.post("/asistenti")
def asistent_creeaza(date: AsistentNouIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistent_creeaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/asistenti/{uid}/permisiuni")
def asistenti_permisiuni(uid: int, date: dict = Body(...), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_permisiuni(uid, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/asistenti/{uid}/firme/{tid}")
def asistenti_atribuie(uid: int, tid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_atribuie(uid, tid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/asistenti/{uid}/firme/{tid}")
def asistenti_elimina(uid: int, tid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_elimina(uid, tid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/asistenti/{uid}/dezactiveaza")
def asistenti_dezactiveaza(uid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_dezactiveaza(uid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/asistenti/{uid}/reactiveaza")
def asistenti_reactiveaza(uid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_reactiveaza(uid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# [patch7_finalizeaza_firme]
@app.post("/asistenti/{uid}/finalizeaza-firme")
def asistenti_finalizeaza_firme(uid: int, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_asistenti.asistenti_finalizeaza_firme(uid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



# [patch9_semafor_rute]
@app.get("/asistenti/echipa/semafor")
def asistenti_semafor(zile: int = 30, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_semafor(zile, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/asistenti/echipa/erori")
def asistenti_erori(zile: int = 30, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_erori(zile, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p16_activitate_cabinet_routes]
@app.get("/asistenti/echipa/centralizator")
def asistenti_centralizator(de: Optional[str] = None, pana: Optional[str] = None,                             ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_centralizator(de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/asistenti/echipa/jurnal")
def asistenti_jurnal(de: Optional[str] = None, pana: Optional[str] = None,                      limit: int = 200, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_jurnal(de, pana, limit, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [patch_asistenti_calitate]
@app.get("/asistenti/{uid}/calitate")
def asistenti_calitate(uid: int, de: Optional[str] = None,                        pana: Optional[str] = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_calitate(uid, de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/asistenti/{uid}/activitate")
def asistenti_activitate(uid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_asistenti.asistenti_activitate(uid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [p18_selfview]
@app.get("/eu/calitate")
def eu_calitate(de: Optional[str] = None, pana: Optional[str] = None,                 ctx=Depends(cere_cabinet)):
    """Self-view: propria calitate (nivel, semafor, rata, tipare). uid din token."""
    try:
        return _uc_eu.eu_calitate(de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)




# [p27_setari_routes]
class SchimbaParolaIn(BaseModel):
    parola_veche: str
    parola_noua: str


class ProfilIn(BaseModel):
    nume: Optional[str] = None
    prenume: Optional[str] = None


# [p47_compet]
class CompetenteIn(BaseModel):
    # [lotul 9, 04.09.2026] Cele trei aveau implicit `False`, deci un corp GOL insemna „scoate-mi
    # toate drepturile" — si chiar asta s-a intamplat la proba: patronul 1968, care depusese o
    # declaratie prin interfata cu o zi inainte, a ramas fara `poate_depune`. *Absenta unui camp nu
    # e un raspuns; un drept nu se pierde din tacere.* Fara implicit: cine seteaza competentele le
    # declara pe toate trei, iar cine nu trimite nimic primeste un refuz, nu o golire.
    poate_pregati: bool
    poate_valida: bool
    poate_depune: bool

# [p50_edu]
@app.get("/eu/educatie")
def eu_educatie(ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_educatie(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [p54_4ochi]
class PatruOchiIn(BaseModel):
    activ: bool

@app.get("/eu/ciorne")
def eu_ciorne(ctx=Depends(cere_cabinet)):
    """[Retest 2 pct.12] Notele ciornă ale utilizatorului, pe firmele la care are acces (citire)."""
    try:
        return _uc_eu.eu_ciorne(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/eu/patru-ochi")  # po_stare_v1
def eu_patru_ochi_stare(ctx=Depends(cere_cabinet)):
    """[po_efectiv_v1] {activ, posibil, efectiv} din SURSA UNICA folosita si de enforcement
    (core.coada_api.patru_ochi_stare). Inainte intorcea DOAR flagul brut `activ`, iar UI-ul
    afisa "validarea in doi ✓" pe un cabinet cu un singur validator - divergenta front<->back."""
    try:
        return _uc_eu.eu_patru_ochi_stare(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/eu/patru-ochi")
def eu_patru_ochi(date: PatruOchiIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_eu.eu_patru_ochi(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/eu/educatie/patru-ochi/vazut")
def eu_educatie_vazut(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_eu.eu_educatie_vazut(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/eu/cautare")
def eu_cautare(q: str = "", tenant_id: Optional[int] = None, ctx=Depends(cere_cabinet)):
    """[lotul 13, deficiența 681 — decizia Costin 25.10.2026] Căutarea globală din antet: cardurile ferestrei firmei, operațiunile speciale,
    declarațiile și salariații firmei în lucru (`core/cautare.py`); firma se citește numai cu dreptul utilizatorului asupra ei."""
    try:
        return _cautare.cauta_pentru(q, tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/eu/drepturi")
def eu_drepturi(ctx=Depends(cere_cabinet)):
    """[drepturi_rol 04.10.2026] Acțiunile („METODĂ /cale”) pe care gărzile le refuză utilizatorului curent.

    DERIVAT din gărzile rutelor (`core/drepturi.garzi_rute`), cu bifele citite acum — interfața scoate din
    pagină elementele marcate cu aceste acțiuni. Nicio listă paralelă: o rută nouă cu `cere_drept` apare
    aici singură."""
    try:
        return _uc_eu.eu_drepturi(ctx, _drepturi.garzi_rute(app))
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/eu/competente")
def eu_competente_get(ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_competente_get(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/eu/competente")
def eu_competente_set(date: CompetenteIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_eu.eu_competente_set(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/eu/schimba-parola")
def eu_schimba_parola(date: SchimbaParolaIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_schimba_parola(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/eu/profil")
def eu_profil(date: ProfilIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_profil(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [17.10.2026, lotul 7 pct.2.2] Setări cont -> Notificări: telefonul, codul pe WhatsApp, acordul, canalul (`core/uc_cont_notificari.py`)
class TelefonIn(BaseModel):
    telefon: Optional[str] = None


class CerereCodIn(BaseModel):
    acord: bool = False


class CanalIn(BaseModel):
    canal: str
    acord: Optional[bool] = None
    tipuri: Optional[dict] = None   # [320, 17.10.2026] bifele pe tipuri de notificări: {tip: true/false}


@app.get("/eu/inceput")
def eu_inceput(ctx=Depends(cere_utilizator)):
    """[319 + 320, 17.10.2026] Cardurile de început ale actorului, fiecare cu `facut` citit din ecranele reale."""
    return _uc_inceput.carduri(ctx)


@app.post("/eu/inceput/lucrez-singur")
def eu_inceput_lucrez_singur(ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """[319] „Dacă lucrezi singur, sari peste acest pas cu butonul Lucrez singur.”"""
    return _uc_inceput.lucrez_singur(ctx)


@app.post("/eu/inceput/firme-vazute")
def eu_inceput_firme_vazute(ctx=Depends(cere_cabinet)):
    """[320] Asistentul a deschis o firmă din lista firmelor lui: cardul „Firmele tale și ce ai voie să faci” e făcut."""
    return _uc_inceput.firme_vazute(ctx)


@app.get("/eu/notificari")
def eu_notificari(ctx=Depends(cere_utilizator)):
    """Telefonul, confirmarea, acordul și canalul notificărilor utilizatorului."""
    return _uc_cont_notif.stare(ctx)


@app.put("/eu/telefon")
def eu_telefon(date: TelefonIn, ctx=Depends(cere_utilizator)):
    """Numărul de telefon (gol = fără). Un număr nou se confirmă din nou; canalul revine pe email."""
    try:
        return _uc_cont_notif.telefon_seteaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/eu/telefon/cod")
def eu_telefon_cod(date: CerereCodIn, ctx=Depends(cere_utilizator)):
    """Acordul pentru mesaje pe WhatsApp + linkul cu care omul își confirmă numărul din WhatsApp."""
    try:
        return _uc_cont_notif.cere_cod(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/eu/notificari")
def eu_notificari_canal(date: CanalIn, ctx=Depends(cere_utilizator)):
    """Canalul notificărilor (email / WhatsApp) și acordul (retras: canalul revine pe email)."""
    try:
        return _uc_cont_notif.canal_seteaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/deschide/{cheie}")  # [api_intern_v1] îl deschid linkurile din notificările trimise pe email și WhatsApp, nu un ecran (lotul 7, 2.1)
def deschide_din_notificare(cheie: str):
    """Linkul dintr-o notificare (email / WhatsApp): aplicația, cu locul de deschis după autentificare (`#deschide=<cheie>`)."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/#deschide=" + cheie if cheie in _notificari.DESCHIDERI else "/", status_code=302)


@app.get("/whatsapp/webhook")  # [api_intern_v1] îl cheamă Meta, nu un ecran: verificarea adresei webhook-ului (lotul 7, 2.4)
def whatsapp_webhook_verificare(request: Request):
    """Verificarea webhook-ului de către Meta (`hub.mode`, `hub.verify_token`, `hub.challenge`)."""
    q = request.query_params
    r = _whatsapp.verificare_webhook(q.get("hub.mode"), q.get("hub.verify_token"), q.get("hub.challenge"))
    if r is None:
        raise HTTPException(403, "Token de verificare greșit.")
    return Response(content=r, media_type="text/plain")


@app.post("/whatsapp/webhook")  # [api_intern_v1] îl cheamă Meta, nu un ecran: stările mesajelor WhatsApp (lotul 7, 2.1)
async def whatsapp_webhook(request: Request):
    """Stările mesajelor (trimis / livrat / citit / eșuat; „eșuat” trimite notificarea pe email) și mesajele de confirmare a numărului, semnate de Meta."""
    corp = await request.body()
    if not _whatsapp.semnatura_valida(corp, request.headers.get("x-hub-signature-256")):
        raise HTTPException(403, "Semnătură absentă sau greșită.")
    try:
        payload = _json_audit.loads(corp or b"{}")
    except ValueError:
        raise HTTPException(400, "Corpul nu e JSON.")
    for mid, stare, detaliu in _whatsapp.stari_din_webhook(payload):
        await _run_in_threadpool_audit(_notificari.stare_livrare, mid, stare, detaliu)
    for tel, cod in _whatsapp.confirmari_din_webhook(payload):   # [17.5-Z25, AC1061]
        await _run_in_threadpool_audit(_uc_cont_notif.confirma_din_mesaj, tel, cod)
    return {"ok": True}


# [p29_cabinet_routes]
class CabinetIn(BaseModel):
    nume: Optional[str] = None
    cui: Optional[str] = None


@app.get("/eu/cabinet")
def eu_cabinet_get(ctx=Depends(cere_cabinet)):
    try:
        return _uc_eu.eu_cabinet_get(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/eu/cabinet")
def eu_cabinet_set(date: CabinetIn, ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_eu.eu_cabinet_set(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [lotul 11, decizia Costin 10.3 pct.4] întocmitorul bilanțului, în profilul cabinetului (Setări cont → Date cabinet)
@app.get("/cabinet/intocmitor")
def cabinet_intocmitor_citeste(ctx=Depends(cere_cabinet)):
    try:
        return _uc_cabinet.intocmitor_citeste(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/cabinet/intocmitor")
def cabinet_intocmitor_salveaza(date: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.ADMIN))):
    try:
        return _uc_cabinet.intocmitor_salveaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [p30_recomanda]


def _mesaj_promo_html(nume_cabinet):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._mesaj_promo_html` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._mesaj_promo_html(nume_cabinet)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


class RecomandareIn(BaseModel):
    emails: list[str]


# [p67_recprev]
@app.get("/recomanda/preview")
def recomanda_preview(ctx=Depends(cere_cabinet)):
    try:
        return _uc_recomanda.recomanda_preview(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/recomanda")
def trimite_recomandari(date: RecomandareIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_recomanda.trimite_recomandari(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [p33_raportari]
class RaportareNouaIn(BaseModel):
    subiect: Optional[str] = None
    text: str = ""
    tip: str = "sesizare"               # [270d] „sesizare” | „cerere_import” (cererea de import din altă aplicație)
    aplicatie: Optional[str] = None     # [270d] aplicația din care migrează cabinetul — numai la cererea de import


class MesajIn(BaseModel):
    text: str


@app.post("/raportari")
def raportari_creeaza(date: RaportareNouaIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_creeaza(date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/raportari/eu")
def raportari_mele(ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_mele(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/raportari/contor")
def raportari_contor(ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_contor(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/raportari/admin")
def raportari_admin(ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_admin(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/raportari/{rid}")
def raportari_fir(rid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_fir(rid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/raportari/{rid}/mesaj")
def raportari_mesaj(rid: int, date: MesajIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_mesaj(rid, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/raportari/{rid}/citit")
def raportari_citit(rid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_citit(rid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [p38_pentru_admin]
class StareIn(BaseModel):
    stare: str

class PentruAdminIn(BaseModel):
    valoare: bool = True

@app.post("/raportari/{rid}/stare")  # [inchidere_v1]
def raportari_stare(rid: int, date: StareIn, ctx=Depends(cere_rol("superadmin"))):
    try:
        return _uc_raportari.raportari_stare(rid, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/raportari/{rid}/pentru-admin")
def raportari_pentru_admin(rid: int, date: PentruAdminIn, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_pentru_admin(rid, date, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [p35_raportari_imagine] [C36, 15.10.2026] capturile intră în depozitul privat (`core.fisiere_private`), nu în directorul servit
@app.post("/raportari/{rid}/acopera")
def raportari_acopera(rid: int, corp: dict = Body(default={}), ctx=Depends(cere_cabinet)):
    """[17.5-K1, AC529] Răspunsul dat în firul `fir_raspuns` acoperă firul `rid` (același cabinet): firul iese din «Nerăspunse»."""
    try:
        return _uc_raportari.raportari_acopera(rid, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/raportari/mesaj/{mid}/imagine")
def raportari_imagine(mid: int, fisier: UploadFile = File(...), ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_imagine(mid, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [270d, 15.10.2026] cererea de import din altă aplicație: capturi și exporturi (CSV, XLS, XLSX, ZIP), după conținut
@app.post("/raportari/mesaj/{mid}/fisier")
def raportari_fisier(mid: int, fisier: UploadFile = File(...), ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_fisier(mid, _octetii(fisier), fisier.filename, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [C36, 15.10.2026] descărcarea unui fișier al sesizării: echipa iConta și autorul sesizării; oricui altcuiva 404
@app.get("/raportari/fisiere/{fid}")
def raportari_fisier_descarca(fid: int, ctx=Depends(cere_cabinet)):
    try:
        cale, nume, tip = _uc_raportari.raportari_fisier_descarca(fid, ctx)
        return FileResponse(cale, media_type=fisiere_private.MIME[tip], filename=nume,
                            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [270d, 15.10.2026] autorul sesizării își șterge fișierul (rândul și fișierul de pe disc)
@app.delete("/raportari/fisiere/{fid}")
def raportari_fisier_sterge(fid: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_raportari.raportari_fisier_sterge(fid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# === /ASISTENTI_API ROUTES ===


# === PERMISIUNI FLUX (coada) ===
def _are_permisiune(ctx, flag):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._are_permisiune` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._are_permisiune(ctx, flag)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/eu/permisiuni")
def eu_permisiuni(ctx=Depends(cere_cabinet)):
    """Permisiunile actorului curent — pentru ca frontendul să rescrie butoanele
    fără relogare (permisiunile se schimbă din cardul Asistenți)."""
    try:
        return _uc_eu.eu_permisiuni(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
# === /PERMISIUNI FLUX ===


# --- reconciliere bancara ---
@app.post("/tenants/{tenant_id}/banca/reconciliere/import")
def banca_rec_import(tenant_id: int, fisier: UploadFile = File(...), confirma_cont: bool = Form(False),
                     cont_bancar_id: str = Form(""), previzualizare: bool = Form(False),
                     ctx=Depends(cere_drept(_drepturi.PREGATI))):
    # [lotul 12, C121] `confirma_cont`: contabilul a confirmat că extrasul altui cont decât al firmei e totuși al ei
    # [17.5-K1, AC506] `cont_bancar_id`: contul bancar (analiticul) ales la previzualizare; `previzualizare`: numai citirea, fără scriere
    try:
        return _uc_tenants.banca_rec_import(tenant_id, _octetii(fisier), fisier.filename, ctx, confirma_cont=confirma_cont,
                                            cont_bancar_id=(cont_bancar_id or None), doar_previzualizare=previzualizare)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/banca/conturi")
def banca_conturi(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[17.5-K1, AC506 / AC527] Conturile bancare ale firmei: IBAN, banca, analiticul 512x."""
    try:
        return _uc_tenants.banca_conturi(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/banca/conturi")
def banca_cont_salveaza(tenant_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC506 / AC527] Adaugă un cont bancar (IBAN + analitic) sau îi schimbă analiticul."""
    try:
        return _uc_tenants.banca_cont_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/banca/conturi/{cont_id}/reatribuire")
def banca_reatribuire_vezi(tenant_id: int, cont_id: int, fara_iban: int = 0, fisier: str = None, ctx=Depends(cere_cabinet)):
    """[17.5-K60, AC831] Previzualizarea mutării notelor validate ale IBAN-ului pe analiticul lui: ce e eligibil, deja mutat, fără notă,
    blocat. Numai citire."""
    try:
        # [17.5-K62, AC905] `fara_iban=1` (cu `fisier`): extrasele și liniile fără IBAN, de atribuit contului
        return _uc_tenants.banca_reatribuire(tenant_id, cont_id, {"fara_iban": True, "fisier": fisier} if fara_iban else {}, ctx, confirma=False)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/banca/conturi/{cont_id}/reatribuie")
def banca_reatribuire_confirma(tenant_id: int, cont_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K60, AC831] Confirmarea: pe fiecare linie aleasă, stornarea notei validate de pe sintetic și nota pe analitic, ciorne, atomic."""
    try:
        return _uc_tenants.banca_reatribuire(tenant_id, cont_id, corp, ctx, confirma=True)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/banca/reconciliere/{linie_id}/corecteaza")
def banca_rec_corecteaza(tenant_id: int, linie_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-K1, AC525 / AC526] Corectează din Bancă nota unei linii contate (contul corespondent, partenerul), cu urmă de audit.
    [17.5-K62, AC886] `{"fara_document": true, "motiv": …}`: plata cu cardul (542) rămasă fără document justificativ -> 6588 = 542.
    [17.5-K63, AC886] `{"corectie_documentata": true, "factura_id": …, "motiv": …}`: documentul adus ulterior -> stornarea și 401 = 542."""
    try:
        return _uc_tenants.banca_rec_corecteaza(tenant_id, linie_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/banca/reconciliere")
def banca_rec_lista(tenant_id: int, status: str = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.banca_rec_lista(tenant_id, status, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/banca/reconciliere/{linie_id}/conteaza")
def banca_rec_conteaza(tenant_id: int, linie_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.banca_rec_conteaza(tenant_id, linie_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/banca/reconciliere/facturi-deschise")
def banca_rec_facturi(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.banca_rec_facturi(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- rapoarte comerciale (F144 v1, read-only) ---
def _perioada_an(de, pana):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._perioada_an` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._perioada_an(de, pana)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/rapoarte-comerciale")
def rapoarte_comerciale(tenant_id: int, de: str = None, pana: str = None, raport: str = None, filtru: str = None, grupare: str = None,
                        coloane: str = None, format: str = "json", grup: str = None, coloana: str = None, ctx=Depends(cere_cabinet)):
    """Rapoartele comerciale ale firmei; [17.5-K62, AC609] cu `raport`, unul din cele 11 rapoarte din «Rapoarte» (perioada, filtrul,
    gruparea, coloanele), ca tabel, Excel sau PDF (`format`), ori documentele sursă ale celulei (`grup`, `coloana`)."""
    try:
        if raport:
            r = _uc_tenants.rapoarte_firma(tenant_id, raport, de, pana, filtru, grupare, coloane, format, grup, coloana, ctx)
            if format in ("xlsx", "pdf"):
                continut, nume = r
                tip = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                return Response(content=continut, media_type=tip, headers={"Content-Disposition": f'attachment; filename="{nume}"'})
            return r
        return _uc_tenants.rapoarte_comerciale(tenant_id, de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/rapoarte-comerciale/fisa")
def rapoarte_comerciale_fisa(tenant_id: int, cui: str, de: str = None, pana: str = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.rapoarte_comerciale_fisa(tenant_id, cui, de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- rapoarte salvate (F145: variante ale firmei, partajate) ---
@app.get("/tenants/{tenant_id}/rapoarte-salvate")
def rapoarte_salvate_lista(tenant_id: int, tip_raport: str = "comercial", raport: str = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.rapoarte_salvate_lista(tenant_id, tip_raport, ctx, raport=raport)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/rapoarte-salvate")
def rapoarte_salvate_creeaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rapoarte_salvate_creeaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/rapoarte-salvate/{vid}")
def rapoarte_salvate_sterge(tenant_id: int, vid: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rapoarte_salvate_sterge(tenant_id, vid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- registratura documente (F146: registru unic intrare-iesire) ---
@app.get("/tenants/{tenant_id}/registratura")
def registratura_lista(tenant_id: int, an: int = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.registratura_lista(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/registratura")
def registratura_creeaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.registratura_creeaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- generare contracte din sabloane (F147: mail-merge) ---
@app.get("/contracte/marcaje")
def contracte_marcaje(ctx=Depends(cere_cabinet)):
    # nomenclator GLOBAL de marcaje de contract (nu per-tenant) - mutat din
    # /tenants/{tenant_id}/ (C-5 P1, decizie Costin): tenant_id era decorativ, ruta
    # nu atinge schema tenantului; sub /tenants/ pretindea izolare pe care n-o avea.
    from core import contracte_api as _ct
    return {"marcaje": _ct.MARCAJE}

@app.get("/tenants/{tenant_id}/contracte/sabloane")
def contracte_sabloane_lista(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.contracte_sabloane_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/contracte/sabloane")
def contracte_sabloane_salveaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.contracte_sabloane_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/contracte/sabloane/{sid}")
def contracte_sabloane_sterge(tenant_id: int, sid: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.contracte_sabloane_sterge(tenant_id, sid, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/contracte/genereaza")
# [R42] „iese către un om" — contractul individual de muncă.
def contracte_genereaza(tenant_id: int, corp: dict = Body(...),
                        ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        pdf = _uc_tenants.contracte_genereaza(tenant_id, corp, ctx)
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="contract.pdf"'})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- export facturi emise catre SAGA (F171, read-only) ---
@app.get("/tenants/{tenant_id}/facturi/{factura_id}/export-saga")
def export_saga_factura(tenant_id: int, factura_id: int, ctx=Depends(cere_context)):
    try:
        xml, nume = _uc_tenants.export_saga_factura(tenant_id, factura_id, ctx)
        return Response(content=xml, media_type="application/xml",
                        headers={"Content-Disposition": 'attachment; filename="%s"' % nume})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/facturi/export-saga")
# [R45] POST: exportul e un act (ce s-a exportat și când e chiar întrebarea la o preluare
# inversă), iar un GET n-are voie să scrie.
def export_saga_luna(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        buf, nume_zip = _uc_tenants.export_saga_luna(tenant_id, an, luna, ctx)
        return Response(content=buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="%s"' % nume_zip})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/export-winmentor")  # [F187]
# [R45] POST: acelasi motiv ca la SAGA — exportul e un act, iar un GET n-are voie sa scrie.
def export_winmentor_luna(tenant_id: int, an: int, luna: int,
                          ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Export WinMENTOR: Facturi.txt + Articole.txt (Windows-1250) co-locate intr-un zip.
    Facturile emise ale lunii (paritate cu SAGA, fara filtru status). Dependenta de config nomenclator WinMentor (vezi export_winmentor)."""
    try:
        buf, nume_zip = _uc_tenants.export_winmentor_luna(tenant_id, an, luna, ctx)
        return Response(content=buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="%s"' % nume_zip})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- jurnal: editare/stergere/validare ciorne ---
def _jurnal_rez(rez):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._jurnal_rez` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._jurnal_rez(rez)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/jurnal")
def jurnal_creeaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_creeaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
@app.put("/tenants/{tenant_id}/jurnal/{nota_id}")
def jurnal_editeaza(tenant_id: int, nota_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_editeaza(tenant_id, nota_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/jurnal/{nota_id}")
def jurnal_sterge(tenant_id: int, nota_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_sterge(tenant_id, nota_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/storneaza")
# [17.5-K60, AC833] stornarea notei manuale validate scrie o ciornă (ca orice notă pregătită): „Poate pregăti”; validarea ei rămâne actul separat
def jurnal_storneaza(tenant_id: int, nota_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_storneaza(tenant_id, nota_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/jurnal/{nota_id}/storno")
# [17.5-K60, AC833 / AC832] relația de stornare a notei și notele inverse care pot fi confirmate (numai citire)
def jurnal_storno_info(tenant_id: int, nota_id: int, inversa_id: int = None, originale: str = "", ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.jurnal_storno_info(tenant_id, nota_id, ctx, inversa_id, originale)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/confirma-storno")
# [17.5-K60, AC832] perechea istorică validată consemnată ca stornare: atestă neutralizarea unei evidențe validate — „Poate valida”
def jurnal_confirma_storno(tenant_id: int, nota_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_tenants.jurnal_confirma_storno(tenant_id, nota_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/dezleaga")  # [api_intern_v1] fara buton in UI, pastrat deliberat: MASURAT 29.08.2026 — nicio cale din `static/` nu sterge o factura (`api.del` pe facturi nu exista; cel de la 1015 e pe `facturi-recurente`), deci si `DELETE /facturi/{id}` e act de API. Dezlegarea e perechea lui: ar fi singurul buton dintr-un drum care n-are ecran. Clasa e R70 (rute fara apelant), iar orbirea detectorului pe cai compuse e R80 — amandoua deja deschise. R92 NU exista: comentariul asta a numit-o dintr-o forma intermediara a deciziei, iar o trimitere la ceva inexistent se semnaleaza, nu se lasa.
# [R90, 29.08.2026 — varianta (a), decizia lui Costin] Rolul e `admin_firma`, nu `cere_cabinet`, și
# criteriul e cel din **R55**, nu din R42 — corectat: prima formă a comentariului scria „R42", iar
# registrul și excepția din `core/test_r42_criteriu.py` spun R55. R42 e despre *ce se predă*; nota nu
# se predă. R55 e despre *ce schimbă ce datorează firma*, iar actul ăsta schimbă: dezlegarea unei
# plăți face factura să reapară ca neîncasată în `reconciliere_api.facturi_deschise`, care calculează
# soldul chiar din notele legate prin `factura_id`. Deci nu e o corecție de fișă, e o schimbare de
# sold. *Ruta de reactivare a unei linii de extras a rămas pe `cere_cabinet` fiindcă ea nu atinge
# nicio notă legată; asta atinge.*
def jurnal_dezleaga(tenant_id: int, nota_id: int, corp: dict = Body(default={}),
                    ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """RUPE legătura notă↔factură, cu URMĂ. Cerut de R90: până azi cheia străină
    `inregistrari_factura_id_fkey` (fără `ON DELETE`) bloca ștergerea facturii pentru ORICE notă
    legată, inclusiv o plată — iar dezlegarea nu exista ca act.

    **De ce un act explicit și nu o dezlegare automată la ștergere** (cele două forme ale variantei
    (a), vezi `DECIZII.md`): urma. O dezlegare făcută pe furiș, ca efect secundar al unei ștergeri,
    n-ar avea nici autor, nici motiv, nici moment propriu — iar după ștergere nici n-ai mai putea
    spune ce s-a dezlegat. Aici fiecare dezlegare e o faptă cu numele ei.

    **Motivul e OBLIGATORIU.** Actul repară o eroare de reconciliere; fără motiv, peste șase luni
    nimeni nu mai poate spune dacă potrivirea a fost greșită sau dacă cineva a vrut doar să scape de
    o factură."""
    try:
        return _uc_tenants.jurnal_dezleaga(tenant_id, nota_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _urma_dezlegare(conn, uid, tenant_id, nota_id, factura_id, motiv):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._urma_dezlegare` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._urma_dezlegare(conn, uid, tenant_id, nota_id, factura_id, motiv)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/audit")
# [AC378] cardul «Audit» al firmei: încadrarea exercițiului (pct. 563–564), termenul situațiilor financiare cu raportul de audit, fișa și cererile
def audit_citeste(tenant_id: int, exercitiu: int, categorie: str = "", ctx=Depends(cere_cabinet)):
    try:
        return _uc_firme.audit_citeste(tenant_id, exercitiu, categorie, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/audit/fise/{exercitiu}")
# [AC378] fișa auditorului pe exercițiu: nume, nr. ASPAAS, contract
def audit_salveaza_fisa(tenant_id: int, exercitiu: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_firme.audit_salveaza_fisa(tenant_id, exercitiu, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/audit/cereri")
# [AC378] cererea auditorului, cu termen, în starea «de trimis»
def audit_adauga_cerere(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_firme.audit_adauga_cerere(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/audit/cereri/{cerere_id}/stare")
# [AC378] starea cererii auditorului: «de trimis», «trimis», «închis»
def audit_stare_cerere(tenant_id: int, cerere_id: str, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_firme.audit_stare_cerere(tenant_id, cerere_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/audit/dosar")
# [AC378] dosarul de audit al exercițiului, un clic: balanța, registrul jurnal, cartea mare, registrul-inventar, extrasele, jurnalul modificărilor
def audit_dosar(tenant_id: int, exercitiu: int, ctx=Depends(cere_cabinet)):
    try:
        nume, octeti = _uc_firme.audit_dosar(tenant_id, exercitiu, ctx)
        return Response(content=octeti, media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="%s"' % nume})
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d406/active-anual")
# [AC613] D406 Active anual, din selectorul de declarații al firmei: fișierul complet al exercițiului (numai generare, fără scriere în evidență)
def d406_active_anual(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_declaratii.d406_active_anual(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/d406/stocuri-cerere")
# [AC614] D406 Stocuri la cererea ANAF: un XML pe fiecare perioadă a calendarului firmei atinsă de interval (ZIP la mai multe perioade)
def d406_stocuri_cerere(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_declaratii.d406_stocuri_cerere(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/linii/{linie_id}/activitate")
# [AC857] entitatea fără scop patrimonial: activitatea liniei de cheltuieli (AFSP / economic / comun cu cheia documentată), citită la închiderea
# lunii în 1211 / 1213. Scrie numai repartizarea (nu nota), deci stă pe „Poate pregăti”, ca editarea ciornei.
def jurnal_linie_activitate(tenant_id: int, linie_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_linie_activitate(tenant_id, linie_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/valideaza")
# [R55, 26.08.2026] Validarea e pasul care transforma o CIORNA in EVIDENTA — deci intra sub
# criteriul „ce schimba ce datoreaza firma" (R42, extins). Crearea, editarea si stergerea raman
# pe `cere_cabinet`: citite la sursa, `jurnal_api.editeaza` si `.sterge` refuza orice nota care
# nu e `ciorna`, deci nu ating evidenta. E munca zilnica a asistentului.
def jurnal_valideaza(tenant_id: int, nota_id: int, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    # [drepturi_rol 04.10.2026] Validarea intra sub criteriul „ce schimba ce datoreaza firma" (R42, extins) — acum
    # dreptul „Poate valida” (decizia Costin
    # 04.10.2026). Crearea, editarea si stergerea stau pe „Poate pregăti”: `jurnal_api.editeaza` si `.sterge` refuza
    # orice nota care nu e `ciorna`, deci nu ating evidenta. E munca zilnica a asistentului.
    try:
        return _uc_tenants.jurnal_valideaza(tenant_id, nota_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/valideaza-ciorne")
# [17.5-K1, AC528] «Validează toate ciornele filtrate»: numărătoarea fără confirmare, apoi validarea notă cu notă pe drumul validării individuale
def jurnal_valideaza_ciorne(tenant_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_tenants.jurnal_valideaza_ciorne(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/jurnal/{nota_id}/depasita")
# [lotul 11, deficiența 451] Ciorna derivată e depășită față de sursa ei (aceeași verificare ca la validare)? Numai citire.
def jurnal_depasita(tenant_id: int, nota_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.jurnal_depasita(tenant_id, nota_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/reface")
# [lotul 11, deficiența 451] Ciorna depășită se reface din sursa ei (statul, amortizarea, mișcarea de stoc): scrie o ciornă nouă în locul
# celei vechi — „Poate pregăti”, ca „Contabilizează statul” / „Generează amortizarea”; validarea rămâne actul separat.
def jurnal_reface(tenant_id: int, nota_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.jurnal_reface(tenant_id, nota_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/jurnal/{nota_id}/retrimite")
# [validare_note, comanda Costin 06.10.2026 pct.1] Nota RESPINSĂ din coada de validare, corectată, se trimite din nou —
# act explicit al celui care a pregătit-o („Poate pregăti”), ca o respingere să nu se anuleze singură.
def jurnal_retrimite(tenant_id: int, nota_id: int, confirma: bool = False, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:   # [S3] `confirma`: nota neschimbată față de cea respinsă se retrimite numai confirmată
        return _uc_coada.jurnal_retrimite(tenant_id, nota_id, ctx, confirma=confirma)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [F143 Faza 1] centre de cost — nomenclator per firma (dimensiune pe linia de nota)
@app.get("/tenants/{tenant_id}/centre-cost")
def centre_cost_lista(tenant_id: int, doar_active: bool = False, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.centre_cost_lista(tenant_id, doar_active, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/centre-cost")
def centre_cost_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.centre_cost_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [lotul 13, 536] centrul de cost al salariaților și al mijloacelor fixe (nota salariilor și a activului îl duc pe rândurile de cheltuială).
# Declarată ÎNAINTEA rutei `/centre-cost/{centru_id}`: altfel „alocari” s-ar citi drept id de centru (422)
@app.put("/tenants/{tenant_id}/centre-cost/alocari")
def centre_cost_alocari(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.centre_cost_alocari(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/centre-cost/{centru_id}")
def centre_cost_activ(tenant_id: int, centru_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.centre_cost_activ(tenant_id, centru_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/centre-cost/raport")
def centre_cost_raport(tenant_id: int, de: str, pana: str, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.centre_cost_raport(tenant_id, de, pana, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# [F143 Faza 2] bugete anuale pe centru + varianta buget vs realizat
@app.get("/tenants/{tenant_id}/centre-cost/varianta")
def centre_cost_varianta(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    """Buget vs realizat pe an, per centru (note validate, clasele 6/7)."""
    try:
        return _uc_tenants.centre_cost_varianta(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/centre-cost/{centru_id}/buget")
def centre_cost_buget(tenant_id: int, centru_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Seteaza bugetul anual (cheltuieli + venituri) al unui centru pe un an."""
    try:
        return _uc_tenants.centre_cost_buget(tenant_id, centru_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/banca/reconciliere/{linie_id}/ignora")
def banca_rec_ignora(tenant_id: int, linie_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.banca_rec_ignora(tenant_id, linie_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- registru incasari/plati (RIP) ---
def _rip_ctx(conn, ctx, tenant_id):
    """[P7 · use-case] Invelisul HTTP al lui `core/uc_comun._rip_ctx` — traduce refuzul de
    domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._rip_ctx(conn, ctx, tenant_id)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/rip/registru")
def rip_lista(tenant_id: int, an: int, luna: int = None, status: str = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.rip_lista(tenant_id, an, luna, status, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/rip/operatiuni")
def rip_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rip_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/rip/operatiuni/{op_id}/valideaza")
def rip_valideaza(tenant_id: int, op_id: int, ctx=Depends(cere_drept(_drepturi.VALIDA))):
    try:
        return _uc_tenants.rip_valideaza(tenant_id, op_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.put("/tenants/{tenant_id}/rip/operatiuni/{op_id}")
def rip_modifica(tenant_id: int, op_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-Z4, AC871] Corectarea în loc a unei ciorne a registrului de încasări și plăți (același rând, aceeași legătură cu sursa)."""
    try:
        return _uc_tenants.rip_modifica(tenant_id, op_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/rip/inchideri")
def rip_inchideri(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[17.5-Z4, AC875] Lunile închise ale registrului de încasări și plăți și istoricul închiderilor și redeschiderilor."""
    try:
        return _uc_tenants.rip_inchideri(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/rip/inchide")
def rip_inchide(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """[17.5-Z4, AC875] Închide registrul de încasări și plăți pe luna aleasă (consemnat în public.rip_inchideri)."""
    try:
        return _uc_tenants.rip_inchide(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/rip/redeschide")
def rip_redeschide(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """[17.5-Z4, AC875] Redeschide explicit registrul lunii alese; redeschiderea e consemnată ca eveniment distinct."""
    try:
        return _uc_tenants.rip_inchide(tenant_id, corp, ctx, redeschide=True)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.delete("/tenants/{tenant_id}/rip/operatiuni/{op_id}")
def rip_sterge(tenant_id: int, op_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rip_sterge(tenant_id, op_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/rip/import-banca")
def rip_import_banca(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rip_import_banca(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/rip/import-casa")
def rip_import_casa(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.rip_import_casa(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/rip/inventar/{an}")
def rip_inventar(tenant_id: int, an: int, data: Optional[str] = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.rip_inventar(tenant_id, an, ctx, data)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/rip/d212/{an}")
def rip_d212(tenant_id: int, an: int, optiune_cas: bool = False, optiune_cass: bool = False, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.rip_d212(tenant_id, an, optiune_cas, optiune_cass, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# --- registru de casa ---
@app.get("/tenants/{tenant_id}/concedii/coduri")  # [cm_coduri_v1] denumirea din nomenclator + procentul din registru
def concedii_coduri(tenant_id: int, la_data: Optional[str] = None, ctx=Depends(cere_cabinet)):
    """Codurile de indemnizatie pentru ecran, cu procentul VALABIL LA DATA certificatului.

    Inainte de 22.08.2026 lista traia scrisa de mana in `flux_concediu.js` (18 coduri, cu procentele
    lipite in eticheta): ecranul NU oferea 11/91/92 - coduri legale pe care aplicatia le accepta -
    deci bloca un contabil sa introduca un cod valid. Vezi `core/coduri_cm_api.py`."""
    try:
        return _uc_tenants.concedii_coduri(tenant_id, la_data, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/casa/registru")
def casa_registru(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.casa_registru(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/casa/operatiuni")
def casa_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.casa_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/casa/operatiuni/{op_id}")
def casa_sterge(tenant_id: int, op_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.casa_sterge(tenant_id, op_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/casa/previzualizare")
def casa_previzualizare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 6 pct.3, 278] Ce ar spune salvarea dispoziției, fără să scrie: facturile deschise ale partenerului, avansul, plafoanele."""
    try:
        return _uc_tenants.casa_previzualizare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/casa/operatiuni/{op_id}/leaga")
def casa_leaga(tenant_id: int, op_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 6 pct.3a, 278] Leagă o încasare / plată în numerar (nota ei, ciornă) de factura pe care o stinge — și avansul, de factura
    de avans emisă după încasare."""
    try:
        return _uc_tenants.casa_leaga(tenant_id, op_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/casa/operatiuni/{op_id}/storneaza")
def casa_storneaza(tenant_id: int, op_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Stornarea unei operațiuni de casă cu notă validată (Retest 2, pct.4): operațiunea inversă în registru + nota ciornă în roșu."""
    try:
        return _uc_tenants.casa_storneaza(tenant_id, op_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- stocuri global-valorica ---
@app.get("/tenants/{tenant_id}/stocuri/nir")
def stocuri_lista(tenant_id: int, an: int, luna: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.stocuri_lista(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/stocuri/nir")
def stocuri_adauga(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.stocuri_adauga(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/stocuri/nir/{nir_id}")
def stocuri_nir_detaliu(tenant_id: int, nir_id: int, ctx=Depends(cere_cabinet)):
    """[lotul 07.10 B, C11d] NIR-ul salvat, cu articolele și notele lui (și starea lor la validare)."""
    try:
        return _uc_tenants.stocuri_nir_detaliu(tenant_id, nir_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/stocuri/descarcare")
def stocuri_descarcare(tenant_id: int, an: int, luna: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.stocuri_descarcare(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- stocuri cantitativ-valorice ---
@app.get("/tenants/{tenant_id}/stocuri/articole")
def cv_articole(tenant_id: int, data: str = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cv_articole(tenant_id, ctx, data)   # [17.5-F12, pct. 8] `?data=`: scripticul la data inventarului
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.get("/tenants/{tenant_id}/stocuri/articole/{articol_id}/fisa")
def cv_fisa(tenant_id: int, articol_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cv_fisa(tenant_id, articol_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/stocuri/intrare")
def cv_intrare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_intrare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/stocuri/iesire")
def cv_iesire(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_iesire(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/inventar")
def cv_inventar(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_inventar(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/stocuri/locatii")
def cv_locatii(tenant_id: int, articol_id: int = None, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cv_locatii(tenant_id, articol_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/transfer")
def cv_transfer(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_transfer(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/reclasificare")
def cv_reclasificare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_reclasificare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/stocuri/analitica")
def cv_analitica(tenant_id: int, zile_inert: int = 90, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cv_analitica(tenant_id, zile_inert, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/articole/{articol_id}/nivel-minim")
def cv_nivel_minim(tenant_id: int, articol_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_nivel_minim(tenant_id, articol_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/articole/{articol_id}/cont-cheltuiala")
def cv_cont_cheltuiala(tenant_id: int, articol_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[17.5-Z21, AC864.1] corp: {cont_cheltuiala} — contul de consum al unui articol existent, ales de contabil."""
    try:
        return _uc_tenants.cv_cont_cheltuiala(tenant_id, articol_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/stocuri/barcode/{cod}")
def cv_barcode_gaseste(tenant_id: int, cod: str, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.cv_barcode_gaseste(tenant_id, cod, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/stocuri/articole/{articol_id}/barcode")
def cv_barcode_set(tenant_id: int, articol_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.cv_barcode_set(tenant_id, articol_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- D112 ---

@app.get("/tenants/{tenant_id}/categorie-marime")
def cabinet_categorie_marime(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    """[R3, lista 3, 30.08.2026] CATEGORIA DE MARIME — precondiția situațiilor financiare.

    Cerința lui Costin, 26.08.2026: *„situațiile financiare cerute depind de categoria de mărime.
    Dacă aceasta nu există ca dimensiune, ruta nu poate ști ce datorează firma — se declară, nu se
    presupune."* Până azi nu exista: nici câmp, nici derivare, nici măcar numele.

    NU ALEGE FORMULARUL. Întoarce o **afirmație** — categoria, indicatorii din care iese, pragurile
    cu temeiul lor, și motivul. Ce face contabilul cu ea rămâne decizia lui: `s1005-valideaza` și
    `s1003-valideaza` nu se ating. *Aplicația spune ce știe; nu decide în locul omului pe baza unei
    derivări care poate să nu aibă datele.*
    """
    try:
        return _uc_tenants.cabinet_categorie_marime(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/s1005-xml")
def s1005_xml(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.s1005_xml(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/s1005-valideaza")
# [R45] Artefactul care încheie exercițiul financiar se PĂSTREAZĂ: conținutul, momentul,
# autorul, amprenta, numărul exemplarului — plus verdictul cu amprenta fișierului validat.
# Se scrie aici, nu pe `-xml`: aia e o citire (GET), asta e actul.
def s1005_valideaza(tenant_id: int, an: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.s1005_valideaza(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/bilant-an-precedent")
def bilant_an_precedent(tenant_id: int, an: int, tip: str, ctx=Depends(cere_cabinet)):
    """[deficiența 221, decizia Costin 11.10.2026] De unde vine coloana „An precedent” a bilanțului și ce rânduri are."""
    try:
        return _uc_tenants.bilant_an_precedent(tenant_id, an, tip, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/bilant-an-precedent-manual")
def bilant_an_precedent_scrie(tenant_id: int, an: int, tip: str, corp: dict = Body(default={}),
                              ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[deficiența 221] Coloana „An precedent” completată manual, numai unde aplicația n-are bilanțul anului precedent."""
    try:
        return _uc_tenants.bilant_an_precedent_scrie(tenant_id, an, tip, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/bilant-inchidere-propunere")
def bilant_inchidere_propunere(tenant_id: int, an: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[varianta (a), decizia Costin 13.10.2026] Propunerea notei de închidere la 31.12 (6/7 -> 121, regularizarea TVA), ca ciornă."""
    try:
        return _uc_tenants.bilant_inchidere_propunere(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- S1003 (bilant mici) ---
@app.get("/tenants/{tenant_id}/s1003-xml")
def s1003_xml(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.s1003_xml(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/s1003-valideaza")
# [R45] Artefactul care încheie exercițiul financiar se PĂSTREAZĂ: conținutul, momentul,
# autorul, amprenta, numărul exemplarului — plus verdictul cu amprenta fișierului validat.
# Se scrie aici, nu pe `-xml`: aia e o citire (GET), asta e actul.
def s1003_valideaza(tenant_id: int, an: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.s1003_valideaza(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- Retetar HoReCa ---
@app.get("/tenants/{tenant_id}/retete")
def retete_lista(tenant_id: int, ctx=Depends(cere_cabinet)):
    try:
        return _uc_tenants.retete_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/retete")
def retete_salveaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.retete_salveaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.delete("/tenants/{tenant_id}/retete/{reteta_id}")
def retete_sterge(tenant_id: int, reteta_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.retete_sterge(tenant_id, reteta_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/retete/descarca")
def retete_descarca(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.retete_descarca(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/verificare-stocuri")
def verificare_stocuri(tenant_id: int, ctx=Depends(cere_cabinet)):
    """Compara soldul contabil (solduri_initiale + note validate) pe fiecare cont de stoc
    folosit in articole cu valoarea insumata a fiselor CV (cantitate x CMP)."""
    try:
        return _uc_tenants.verificare_stocuri(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# --- e-Transport (v1: XML pt upload manual in SPV; API OAuth = etapa 2) ---
@app.post("/tenants/{tenant_id}/etransport-xml")
def etransport_xml(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.etransport_xml(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/etransport/trimite")
# [R42] „iese către o autoritate" — declarația UIT ajunge la ANAF.
def etransport_trimite(tenant_id: int, corp: dict = Body(...),                        ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Trimite notificarea UIT in SPV (F121): genereaza XML + trimite() cu PORTI in ordine (garda de timp
    -> idempotency -> validare pe TEST -> upload). Poll-ul stare NU e sincron. Live pending drept e-Transport."""
    try:
        return _uc_tenants.etransport_trimite(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/etransport/din-document")
def etransport_din_document(tenant_id: int, fel: Optional[str] = None, id: Optional[int] = None,
                            ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 13, deficiența 534] Notificarea e-Transport completată din factură (`fel=factura`) sau din NIR (`fel=nir`): bunurile, partenerul,
    locurile și tipul operațiunii (`etransport.din_document`); fără `fel`, documentele din ultimele 60 de zile din care se poate completa."""
    from core import etransport as _etr
    try:
        return _etr.din_document_uc(tenant_id, fel, id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/etransport/trimiteri")
def etransport_trimiteri_lista(tenant_id: int, ctx=Depends(cere_context)):
    """UIT-uri trimise + semafor de TIMP (valabilitate UIT) SEPARAT de semaforul de trimitere. Fara apel ANAF."""
    try:
        return _uc_tenants.etransport_trimiteri_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/banca/reconciliere/{linie_id}/reactiveaza")
def banca_rec_reactiveaza(tenant_id: int, linie_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.banca_rec_reactiveaza(tenant_id, linie_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/{factura_id}/recunoaste")  # [api_intern_v1] fara buton in UI, pastrat deliberat: perechea lui `POST /import-efactura`, care n-are nici el ecran (R70). Un act de recunoastere fara calea care aduce documentul n-ar avea ce recunoaste.
# [R91, 29.08.2026 — decizia lui Costin, varianta (iii)] Rolul e `admin_firma`, ca la validarea unei
# facturi primite: actul recunoaste un fapt economic si ii scrie evidenta. Simetria nu e estetica —
# e chiar argumentul deciziei: la primita, faptul nu e sosirea documentului, ci recunoasterea
# cheltuielii; la emisa venita din import, faptul nu e sosirea, ci recunoasterea emiterii facute in
# alta parte.
def factura_recunoaste(tenant_id: int, factura_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """RECUNOAȘTEREA unei facturi EMISE venite prin import — actul care îi scrie nota.

    STRUCTURAL SIMETRIC cu `POST /facturi-primite/{id}/valideaza`, punct cu punct: patru-ochi (rolul
    e același) · o singură tranzacție · nota se scrie **în același act** cu recunoașterea · nota intră
    **ciornă**, deci automat nu înseamnă validat (R47) · idempotent, a doua chemare e **no-op**, nu
    eroare.

    CE CONFIRMĂ OMUL, și de ce actul are sens: documentul a fost emis în **altă parte** — aplicația
    nu l-a produs, l-a **primit înapoi**. Cine apasă spune „da, factura asta e a firmei și e completă
    așa cum a venit". Abia atunci devine fapt al firmei, cu evidență.

    CE NU FACE, declarat: nu editează factura. Dacă documentul importat e greșit, corecția fiscală e
    prin al doilea document (storno, P4), nu prin retușarea celui adus.
    """
    # [drepturi_rol 04.10.2026] Dreptul: „Poate pregăti” (importurile e-Factura, decizia Costin) — același ca la
    # validarea facturii primite, deci simetria R91 de deasupra rămâne; doar „admin_firma” de acolo nu mai e garda.
    try:
        return _uc_tenants.factura_recunoaste(tenant_id, factura_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/{factura_id}/contabilizeaza")
def factura_contabilizeaza(tenant_id: int, factura_id: int, confirma: bool = False, nir_id: Optional[int] = None,
                           alta_livrare: bool = False, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """RUTA MANUALĂ de contare — **a doua cale, declarată** (R87, decizia lui Costin 29.08.2026,
    varianta (ii)+(iii) din AAA4).

    De ce există, deși contarea e automată de azi: e singura cale de a contabiliza o factură pe care
    automatul a **refuzat-o** — lună închisă la emitere, cotă lipsă pe linii, sau clasa
    furnizor-la-încasare. Ștergând-o, refuzul automatului ar deveni un blocaj fără ieșire.

    [EEE3 / FFF3] **IDEMPOTENTĂ**: a doua chemare pe o factură deja contată e **no-op** — răspuns
    `200` cu `stare='deja_contata'`, nu `422`. Refuzul de dinainte era corect, prezentarea lui nu:
    un comportament corect care arată ca o eroare învață pe cineva să se ferească de el.

    Diferența față de calea automată e una singură, și e declarată: aici `automat=False`, deci clasa
    ambiguă de TVA la încasare **trece** (omul are contextul pe care automatul nu-l are), iar plasa
    anti-dublare **avertizează** în loc să oprească.

    [decizia 08.10 pct.2] `nir_id` / `alta_livrare`: alegerea omului când factura primită (371, global-valoric) are NIR-uri
    „fără factură” nelegate de la furnizorul ei; fără alegere, 422 cu `cod: NIR_DE_LEGAT`, candidații și propunerea."""
    try:
        return _uc_tenants.factura_contabilizeaza(tenant_id, factura_id, ctx, confirma=confirma,   # [S3]
                                                  nir_id=nir_id, alta_livrare=alta_livrare)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



@app.post("/tenants/{tenant_id}/vanzare-marja")
def vanzare_marja(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, pret_vanzare, pret_cumparare, cota?, descriere?}. Nota ciorna
    regim marja (art. 312): 4111=707 cost + 4111=707 marja neta + 4111=4427 TVA marja."""
    try:
        return _uc_tenants.vanzare_marja(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vanzare-marja-turism")
def vanzare_marja_turism(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, calitate_client PF|PJ, locuri [RO|UE|NONUE], optiune_normal?,
    intermediar?, cota?, descriere?} + per regim:
    special: incasat, cost_ue, cost_non_ue? | normal: componente [{descriere,baza,cota}]
    | intermediar: comision, tva_inclus?. Nota intra mereu ciorna (art. 311 CF)."""
    try:
        return _uc_tenants.vanzare_marja_turism(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vanzare-aur-investitii")
def vanzare_aur_investitii(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, tip lingou|plancheta|moneda, puritate, an_emisie?, pret_unitar?,
    valoare_aur?, suma, optiune_taxare?, calitate_client PF|PJ, client_identificare,
    descriere?}. Scutit (art. 313 al. 3) sau taxare inversa (art. 331 al. 2 lit. h).
    Nota ciorna: 4111=707 fara TVA."""
    try:
        return _uc_tenants.vanzare_aur_investitii(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/achizitie-agricultor")
def achizitie_agricultor(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, valoare (fara taxa), cont_cheltuiala, agricultor_in_registru,
    agricultor?, descriere?}. Nota ciorna: % cont_chelt + 4426(compensatie 8%) = 401."""
    try:
        return _uc_tenants.achizitie_agricultor(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vanzare-agricultor")
def vanzare_agricultor(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, pret (fara taxa), descriere?}. FIRMA E AGRICULTORUL in regim special si
    VINDE: factura fara TVA, mentiune regim + compensatie 8%. Nota: 4111 = 704 pret + 704
    compensatie — compensatia e VENITUL firmei, nu TVA (art. 315^1 alin. 1 lit. h si alin. 2).

    [R16, corectat 26.08.2026] Textul de aici spunea „Client agricultor regim special", adica
    EXACT PE DOS — ca si cum firma ar vinde CATRE un agricultor. Codul spune altceva, si o spune
    de trei ori: corpul cere doar {data, pret}, FARA identificarea agricultorului si FARA
    `in_registru` (pe care sora ei, /achizitie-agricultor, le cere); descrierea generata e
    „Livrare produse agricole"; iar compensatia se contabilizeaza ca VENIT al firmei, ceea ce
    are sens doar daca firma e cea care o incaseaza. Proza a produs o intrebare reala cand
    Costin a scris verificarea pasului: nu se putea sti in ce sens merge operatiunea.

    CE NU S-A VERIFICAT, declarat: daca `4111 = 704` pentru compensatie e tratamentul contabil
    corect. S-a citit ce FACE codul si ce cita modulul; nu s-a confruntat cu actul."""
    try:
        return _uc_tenants.vanzare_agricultor(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/fisa-cont")
def cabinet_fisa_cont(tenant_id: int, an: int, cont: Optional[str] = None,                       luna: Optional[int] = None, ctx=Depends(cere_cabinet)):
    """[lista 3, 30.08.2026] CARTEA MARE (14-1-3), prin inlocuitorul ei legal.

    Norma: *„Registrul Cartea mare poate fi inlocuit cu Fisa de cont pentru operatiuni diverse"*
    (OMFP 2634/2015, Anexa 2, cod 14-1-3 si 14-1-3/a; fisa insasi e cod 14-6-22).

    Producatorul (`core/fisa_cont.py`) exista din iulie si producea pe date reale — 6 firme cu
    miscare, 43 de conturi in 2026 — dar n-avea NICI ruta, NICI ecran. Deci artefactul se calcula si
    nu ajungea la nimeni: lista 3, cauza „nu ajunge la om", nu „nu exista producator".

    Fara `cont`: intoarce doar conturile cu miscare — domeniul pe care fisa se poate cere. Asa
    ecranul nu ofera un cont pe care fisa ar iesi goala, ceea ce norma nu cere si controlul nu
    accepta.

    POARTA COMUNA, deliberat (`schema_tenant`, nu `schema_tenant_citire`): decizia (b) din 28.08 a
    numit EXPLICIT 13 rute de citire-istorica, iar a 14-a a intrat azi doar fiindca e a doua iesire
    a uneia dintre ele. Asta e o ruta NOUA, deci ar fi o largire a deciziei — se cere, nu se face.
    LIMITA DECLARATA: Cartea mare a unei firme DEZACTIVATE nu se poate citi pe ruta asta.
    """
    try:
        return _uc_tenants.cabinet_fisa_cont(tenant_id, an, cont, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/jurnal-marja")  # [api_intern_v1] raport regim marja - fara UI inca, pastrat deliberat
def jurnal_marja(tenant_id: int, tip: str, luna: str, ctx=Depends(cere_cabinet)):
    """tip: secondhand|turism; luna: YYYY-MM. Jurnal special vanzari regim marja:
    per nota cost/marja neta/TVA + totaluri perioada (norme pct. 86)."""
    try:
        return _uc_tenants.jurnal_marja(tenant_id, tip, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/d406-active")  # [api_intern_v1] SAF-T sub-sectiune - fara UI inca, pastrat deliberat
def d406_active_xml(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    """Sectiunea Assets SAF-T pentru anul dat (D406 anual - active)."""
    try:
        xml = _uc_tenants.d406_active_xml(tenant_id, an, ctx)
        return Response(content=xml, media_type="application/xml")
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/d406-stocuri")  # [api_intern_v1] SAF-T sub-sectiune - fara UI inca, pastrat deliberat
def d406_stocuri_xml(tenant_id: int, data_start: str, data_end: str, cui: str,
                     ctx=Depends(cere_cabinet)):
    """Sectiunea PhysicalStock SAF-T pe perioada (D406 la cerere ANAF).
    data_start/data_end: YYYY-MM-DD; cui: OwnerID (CUI firma)."""
    try:
        xml = _uc_tenants.d406_stocuri_xml(tenant_id, data_start, data_end, cui, ctx)
        return Response(content=xml, media_type="application/xml")
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)




class PrapastieIn(BaseModel):
    salariu_brut: float
    persoane_intretinere: int = 0
    data_nastere: Optional[str] = None
    copii_scolarizati: int = 0
    declaratie_copii: bool = False
    tip_norma: str = "intreaga"
    ore_zi: Optional[float] = None
    data_angajare: Optional[str] = None
    scutit_contrib_minim: bool = False
    functie_baza: bool = True  # [3c · CF art.77(1)] preview-ul de net onoreaza functia de baza


@app.post("/tenants/{tenant_id}/prapastie-salariu")
# [R49, varianta (c)] Cat pierde salariatul daca brutul trece peste salariul minim — cu cifre,
# calculate cu TOATE elementele formularului, nu cu valori implicite (aia a invalidat R28).
# NU scrie nimic: e un calcul peste ce s-a completat pe ecran.
def tenant_prapastie_salariu(tenant_id: int, date: PrapastieIn, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    from core import prapastie_salariu as _pr
    _schema_sau_404(ctx, tenant_id)
    return _pr.prapastie(date.salariu_brut, date.model_dump())


@app.post("/tenants/{tenant_id}/calcul-cm")  # [api_intern_v1] calculator CM - fara UI inca, pastrat deliberat
def calcul_cm_endpoint(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {salariat_id, an, luna (luna certificatului), zile_lucratoare_cm,
    cod?, zile_episod?, prima_zi_din_episod?, spitalizare?, data_certificat?}.
    Media pe 6 luni anterioare lunii certificatului (sau cate exista, art. 10 al. 4 OUG 158/2005),
    din statele EMISE - vezi core/baza_cm.py. Raspunsul poarta `baza_temei`, care spune pe ce s-a
    facut media (cate luni emise, cate recalculate) - o cifra fara sursa nu se poate contesta."""
    try:
        return _uc_tenants.calcul_cm_endpoint(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi/{factura_id}/trimite-spv")
# [R42] „iese către o autoritate" — e-Factura ajunge la ANAF.
def factura_trimite_spv(tenant_id: int, factura_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Trimite o factura emisa in SPV (F126/F160). Porti in ordine fixa (efactura_trimitere.trimite):
    token viu -> validare/FACT1 -> idempotency -> upload pe tokenul PRINCIPALULUI (cabinet/gratuit).
    Poll-ul stareMesaj/descarcare ramane pe cron. Recipisa live = pending drept (ca F176)."""
    try:
        return _uc_tenants.factura_trimite_spv(tenant_id, factura_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/trimiteri-spv")
def facturi_trimiteri_spv(tenant_id: int, ctx=Depends(cere_context)):
    """Starea SPV cea mai recenta per factura (pentru semaforul butonului). Fara apel ANAF."""
    try:
        return _uc_tenants.facturi_trimiteri_spv(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


def _factura_din_parsat(cur, schema, f):
    """[P7 · use-case, lotul 2] Invelisul HTTP al lui `core/uc_comun._factura_din_parsat` — traduce
    refuzul de domeniu inapoi in `HTTPException`. Corpul a plecat in stratul use-case."""
    try:
        return _uc_comun._factura_din_parsat(cur, schema, f)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/import-efactura")  # [api_intern_v1] upload manual XML/ZIP - fara buton in UI, pastrat deliberat. Verificat 27.08.2026 - niciun apelant in static/, in crontab sau in timerele systemd. (R70). CORECTAT 29.08.2026: forma veche scria ca `core/spv_receive` cheama direct `_factura_din_parsat` - E FALS. `spv_receive.importa_mesaj` scrie DOAR in `efactura_primite`, si numai mesaje al caror `cif_beneficiar` e chiar tenantul (gard anti-scurgere), deci numai PRIMITE. Consecinta, si e chiar perimetrul lui R91: singura cale prin care o factura EMISA intra prin import e ruta asta, incarcarea manuala de XML.
def import_efactura(tenant_id: int, fisiere: list[UploadFile] = File(...),
                          ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Upload XML/ZIP e-Factura. Parseaza UBL, directie auto (CUI firma vs furnizor),
    idempotent pe (numar, tert_cui, data_emitere)."""
    try:
        return _uc_tenants.import_efactura(tenant_id, [(_octetii(_f), _f.filename) for _f in fisiere], ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/spv/stare")
def spv_stare_firma(tenant_id: int, ctx=Depends(cere_context)):
    """[lotul 6: 273a, 275c, 289b] Starea SPV a firmei: conexiunea cabinetului + ultima citire a CUI-ului ei (fără apel la ANAF)."""
    try:
        return _uc_tenants.spv_stare_firma(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/spv/verifica-acum")
def spv_verifica_acum(tenant_id: int, ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 6 pct.7b, 273] „Verifică acum în SPV”: citirea facturilor primite ale firmei, acum (aceeași ca a timerului)."""
    try:
        return _uc_tenants.spv_verifica_acum(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi-primite/import-xml")
def facturi_primite_import_xml(tenant_id: int, fisiere: list[UploadFile] = File(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 6 pct.7b, 273] Import manual XML UBL (sau ZIP) al facturilor primite: intră în lista de validat, ca cele din SPV."""
    try:
        return _uc_tenants.facturi_primite_import_xml(tenant_id, [(_octetii(_f), _f.filename) for _f in fisiere], ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi-primite/manual")
def factura_primita_manuala(tenant_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """[lotul 12, 477] Factura primită de pe hârtie / PDF, introdusă de mână: validată pe același drum ca factura din XML
    (`uc_factura_primita.valideaza`)."""
    try:
        return _uc_factura_primita.factura_primita_manuala(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [17.5-L2, J1 pct.4] JURNALUL ACȚIUNILOR — vederile pe firmă (și pe document, cu `document_tip` + `document_ref`) și pe cabinet, cu PDF-ul
# aceleiași selecții (`core/uc_jurnal_actiuni.py`; drepturile vin din cont, nu din cerere)
@app.get("/tenants/{tenant_id}/jurnal-actiuni")
def jurnal_actiuni_firma(tenant_id: int, request: Request, ctx=Depends(cere_cabinet)):
    try:
        return _uc_jurnal_actiuni.lista_firma(tenant_id, dict(request.query_params), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/jurnal-actiuni/pdf")
def jurnal_actiuni_firma_pdf(tenant_id: int, request: Request, ctx=Depends(cere_cabinet)):
    try:
        pdf = _uc_jurnal_actiuni.pdf_firma(tenant_id, dict(request.query_params), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="jurnal_actiuni_firma_%d.pdf"' % tenant_id})


@app.get("/cod-operator")
def eu_cod_operator(ctx=Depends(cere_context)):
    """[17.5-L2, AC456] Codul permanent al contului (OP-000001…), afișat în Setări cont; nu se poate edita (nicio rută de scriere)."""
    from core import db as _db_cod
    with _db_cod.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT cod FROM public.operatori WHERE cont_id = %s", (ctx["uid"],))
        r = cur.fetchone()
    return {"cod": _jurnal_actiuni.cod_afisat(r[0]) if r else None}


@app.get("/jurnal-actiuni")
def jurnal_actiuni_cabinet(request: Request, ctx=Depends(cere_cabinet)):
    try:
        return _uc_jurnal_actiuni.lista_cabinet(dict(request.query_params), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/jurnal-actiuni/pdf")
def jurnal_actiuni_cabinet_pdf(request: Request, ctx=Depends(cere_cabinet)):
    try:
        pdf = _uc_jurnal_actiuni.pdf_cabinet(dict(request.query_params), ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="jurnal_actiuni_cabinet.pdf"'})


@app.get("/tenants/{tenant_id}/facturi-primite/cont-propus")
def facturi_primite_cont_propus(tenant_id: int, descriere: str = "", cui: str = "", ctx=Depends(cere_cabinet)):
    """[17.5-L2, AC503] Contul propus pentru linia facturii primite introduse de mână: contul învățat al furnizorului, altfel cel după denumirea
    liniei (`contare_facturi.cont_dupa_linii`, aceeași regulă ca la factura electronică); fără potrivire și fără istoric: niciun cont."""
    try:
        return _uc_tenants.cont_propus_factura_primita(tenant_id, cui, descriere, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/facturi-primite")
def facturi_primite_lista(tenant_id: int, ctx=Depends(cere_context)):
    """Facturi primite din SPV de VALIDAT (four-eyes): ciorne parsate + cont sugerat. Acces = are
    acces la tenant (rol cu drept SAU proprietar gratuit); NU compara identitati (importatorul e cronul)."""
    try:
        return _uc_tenants.facturi_primite_lista(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/facturi-primite/{primita_id}/xml")
def factura_primita_xml(tenant_id: int, primita_id: int, ctx=Depends(cere_context)):
    """XML-ul brut arhivat (la click, nu in fata)."""
    try:
        return _uc_tenants.factura_primita_xml(tenant_id, primita_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi-primite/{primita_id}/valideaza")
def factura_primita_valideaza(tenant_id: int, primita_id: int, corp: dict = Body(default={}),
                              ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """FOUR-EYES: omul valideaza ciorna importata de cron -> creeaza cheltuiala (factura primita) +
    leaga factura_id + status=validata. Idempotent (FOR UPDATE + verifica status). cont sugerat,
    confirmat de om. Gard = acces la tenant + actiune umana explicita; NU identitate != importator."""
    try:
        return _uc_tenants.factura_primita_valideaza(tenant_id, primita_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/facturi-primite/{primita_id}/respinge")
def factura_primita_respinge(tenant_id: int, primita_id: int, corp: dict = Body(default={}),                              ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Respinge o factura primita: status=respinsa + motiv. NU sterge randul (ramane cu istoric)."""
    try:
        return _uc_tenants.factura_primita_respinge(tenant_id, primita_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/reges-config")
# [R56, 26.08.2026] Cheile de acces la un sistem extern nu sunt date ale firmei — sunt
# CREDENTIALE. Costin: *„admin_firma, nu drept fin. Un drept nou e un al doilea sistem de
# autorizare de intretinut, iar cele trei rute nu justifica unul."* Acelasi criteriu ca la
# R42 (d), pornirea/oprirea unui canal — deja aplicat pe `PUT /woocommerce/config`.
def reges_config(tenant_id: int, corp: dict = Body(...),                  ctx=Depends(cere_drept(_drepturi.ADMIN))):
    """corp: {username, parola, mediu test|prod}. Chei API din aplicatia REGES Angajator."""
    try:
        return _uc_tenants.reges_config(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/reges-trimite-salariat")
# [R42] „iese către o autoritate" — salariatul ajunge în registrul de evidență a muncii.
def reges_trimite_salariat(tenant_id: int, corp: dict = Body(...),
                           ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    """corp: {salariat_id, adresa, contract {numar, data_contract, data_inceput, salariu, cor, ...}?}.
    Trimite InregistrareSalariat (+ AdaugareContract daca vine si contract dupa referinta)."""
    # [PIVOT 04.10.2026, DECIZII] Costin: „REGES: configurarea credențialelor doar la administrator; trimiterea și
    # răspunsurile trec la «Poate depune» (depunere la o autoritate, ca la ANAF), pe firmele alocate.” Doar
    # `reges-config` rămâne ADMIN; nota [R56] de deasupra rămâne ca istoric (decoratorul e înghețat).
    try:
        return _uc_tenants.reges_trimite_salariat(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/reges-poll")
# [R56, 26.08.2026] Cheile de acces la un sistem extern nu sunt date ale firmei — sunt
# CREDENTIALE. Costin: *„admin_firma, nu drept fin. Un drept nou e un al doilea sistem de
# autorizare de intretinut, iar cele trei rute nu justifica unul."* Acelasi criteriu ca la
# R42 (d), pornirea/oprirea unui canal — deja aplicat pe `PUT /woocommerce/config`.
def reges_poll(tenant_id: int, ctx=Depends(cere_drept(_drepturi.DEPUNE))):
    """Citeste+consuma un mesaj din coada REGES; salveaza referintele in reges_mesaje."""
    # [PIVOT 04.10.2026, DECIZII] Costin: „REGES: configurarea credențialelor doar la administrator; trimiterea și
    # răspunsurile trec la «Poate depune» (depunere la o autoritate, ca la ANAF), pe firmele alocate.” Doar
    # `reges-config` rămâne ADMIN; nota [R56] de deasupra rămâne ca istoric (decoratorul e înghețat).
    try:
        return _uc_tenants.reges_poll(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/achizitie-taxare-inversa")
def achizitie_taxare_inversa(tenant_id: int, corp: dict = Body(...),                              ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, categorie, valoare (fara TVA), cont_destinatie, cota, furnizor_cui, furnizor_nume?, numar,
    descriere?}. Beneficiarul (firma) trebuie platitor TVA; furnizorul se verifica la ANAF din CUI (lotul 13, 544:
    CF art.331 alin.(1) — taxarea inversa numai intre platitori; ANAF cazut sau CUI negasit -> refuz, nu presupunere).
    Nota ciorna: cont_dest=401 valoare + 4426=4427 TVA (norme pct. 109)."""
    try:
        return _uc_tenants.achizitie_taxare_inversa(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/verifica-vies")  # [vies_emitere_v1] validare VIES - folosit din emitere
def verifica_vies_ep(tenant_id: int, cod_tva: str, ctx=Depends(cere_context)):
    """Verifica un cod TVA UE in VIES (API oficial CE)."""
    try:
        return _uc_tenants.verifica_vies_ep(tenant_id, cod_tva, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/achizitie-ic")
def achizitie_ic(tenant_id: int, corp: dict = Body(...),                  ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """AIC bunuri/servicii primite (art. 268 / 278(2), plata = beneficiar art. 308).
    corp: {data, valoare (in moneda facturii), moneda? (implicit RON), cont_destinatie, cota, tip bunuri|servicii,
    cod_tva_furnizor, furnizor_nume, numar, data_faptului_generator?, descriere?}. In valuta: cursul BNR de la
    exigibilitate (CF art.290 alin.(2)), factura pastreaza moneda si cursul (lotul 13, 537).
    Nota ciorna: cont_dest=401 + 4426=4427 (norme 109)."""
    try:
        return _uc_tenants.achizitie_ic(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/achizitie-neinregistrat")
def achizitie_neinregistrat(tenant_id: int, corp: dict = Body(...),                             ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Achizitie de la persoana fizica NEINREGISTRATA in scop TVA -> op N in D394 (pct.216 tip_partener=2).
    corp: {data, furnizor_nume (obligatoriu), valoare, cont_cheltuiala, numar?, categorie? (CODPR_N lit.D),
    descriere?}. Fara CUI furnizor -> tip N. categorie OPTIONALA: FARA ea N ramane EXCLUS din D394 cu avertisment
    (nu se ghiceste - continut declarat). PF nu factureaza TVA -> linie cota 0. Nota: cont_cheltuiala = 401."""
    try:
        return _uc_tenants.achizitie_neinregistrat(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/borderouri")
def borderouri_lista(tenant_id: int, an: int, luna: int, ctx=Depends(cere_context)):
    """[lotul 11, 450 / decizia 10.3 „Borderoul se corectează prin stornare”] Borderourile de achiziție ale lunii, cu nota și starea
    stornării (stornat de / stornarea lui): lista de pe ecranul „Borderou de achiziție” (Stocuri)."""
    try:
        return _uc_tenants.borderouri_lista(tenant_id, an, luna, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/borderouri/{factura_id}/storneaza")
# [lotul 11, decizia Costin 10.3 pct.4] „Borderoul se corectează prin stornare, ca factura.” — al doilea document, nu o corectare a primului
def borderou_storneaza(tenant_id: int, factura_id: int, corp: dict = Body(default={}), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    try:
        return _uc_tenants.borderou_storneaza(tenant_id, factura_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/vanzare-ic")
def vanzare_ic(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """LIC bunuri (art. 294(2)a) sau prestare servicii IC (art. 278(2)).
    corp: {data, valoare, cod_tva_client, tip bunuri|servicii,
    cont_venit?, descriere?}. Verifica VIES LIVE. Nota: 4111=70x fara TVA."""
    try:
        return _uc_tenants.vanzare_ic(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)



@app.post("/tenants/{tenant_id}/import-extracomunitar")
def import_extracomunitar(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, valoare_vamala (RON), procent_taxa_vamala?, accize?, accesorii?,
    cota?, certificat_amanare?, cont_destinatie, descriere?}.
    Nota ciorna: marfa cont=401; taxe vamale cont=446; TVA dupa mod:
    decont 4426=4427 | vama 4426=446 | cost cont=446."""
    try:
        return _uc_tenants.import_extracomunitar(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/export-extracomunitar")
def export_extracomunitar(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, valoare, tara_client, dovada_export, cont_venit?, descriere?}.
    Scutit art. 294(1)a cu DVE. Nota: 4111=70x fara TVA."""
    try:
        return _uc_tenants.export_extracomunitar(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/intrastat-praguri")
def intrastat_praguri(tenant_id: int, an: int, ctx=Depends(cere_cabinet)):
    """Monitor praguri Intrastat (Ordin INS 1604/2025, 1.000.000 lei/flux):
    introduceri = facturi primite de la parteneri UE; expedieri = facturi emise
    catre parteneri UE. Cumulat pe an, status + luna depasirii per flux."""
    try:
        return _uc_tenants.intrastat_praguri(tenant_id, an, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-tva-incasare")
def nota_tva_incasare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, sens incasare|plata, suma_incasata, cota?, descriere?}.
    incasare: 4428=4427 devine exigibil TVA colectat (suta marita);
    plata: 4426=4428 devine deductibil TVA achitat furnizorului. Nota ciorna."""
    try:
        return _uc_tenants.nota_tva_incasare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/tva-incasare/neexigibile")
def tva_incasare_neexigibile(tenant_id: int, la: str, ctx=Depends(cere_drept(_drepturi.CITIRE))):
    """[lotul 10, deficiența 428] Facturile cu TVA rămas pe 4428 la data `la` (AAAA-LL-ZZ) — emisele în sistem neîncasate integral și
    primitele cu deducerea amânată neplătite integral —, cu ce se întâmplă cu fiecare la ieșirea din sistem (CF art.282 alin.(7)).
    Numai citire: ieșirea nu mută nimic din 4428."""
    try:
        return _uc_tenants.tva_incasare_neexigibile(tenant_id, la, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

@app.post("/tenants/{tenant_id}/decontare-valuta")
def decontare_valuta(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Incasare creanta / plata datorie in valuta cu diferenta de curs 665/765.
    corp: {data, tip creanta|datorie, factura_id, valoare_valuta, cont_banca, descriere?}. Moneda, contul de tert,
    partenerul si cursul de evidenta vin de la factura aleasa (lotul 13, 524); suma nu poate depasi restul ei in valuta.
    Cursul decontarii = BNR la data (auto). Lista facturilor: GET operatiuni-date?ce=facturi_valuta."""
    try:
        return _uc_tenants.decontare_valuta(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [lotul 10, deficiența 429, comanda Costin 10.1 pct.8] reevaluarea PROPUSĂ de aplicație (`core/uc_reevaluare.py`): „aplicația propune
# singură creanțele și datoriile în valută neîncasate (pe factură), disponibilitățile în valută, cursul din evidență, cursul BNR din
# ultima zi bancară și diferența pe 665/765; contabilul verifică și generează nota.”
# [lotul 11, 429] UN SINGUR FORMULAR: ruta formularului manual (`POST /tenants/{id}/reevaluare-valuta`, Operațiuni) a fost scoasă — pe
# producție, Costin a ajuns la ea în loc de propunere. Ajustarea manuală e în același formular (`manuale`), marcată.
@app.get("/tenants/{tenant_id}/reevaluare-valuta")
def reevaluare_valuta_propunere(tenant_id: int, an: int, luna: int, completari: Optional[str] = None, manuale: Optional[str] = None,
                                ctx=Depends(cere_cabinet)):
    """Propunerea reevaluării lunii (OMFP 1802/2014 pct.325): elementele în valută (pe partener), cursurile și diferența pe 665 / 765.
    `completari` (JSON {cheie: {sold_valuta?, moneda?, clauza?}}) și `manuale` (JSON [{cont, moneda, sold_valuta, clauza?}]):
    recalcularea cu ce a scris contabilul pe ecran, fără scriere."""
    try:
        return _uc_reevaluare.reevaluare_valuta_propunere(tenant_id, an, luna, ctx, completari=completari, manuale=manuale)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/reevaluare-valuta/nota")
def reevaluare_valuta_genereaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Nota reevaluării lunii, din propunere (ciornă; a doua generare înlocuiește ciorna nevalidată a lunii).
    corp: {an, luna, completari: {cheie: {sold_valuta?, moneda?, clauza?}}, manuale: [{cont, moneda, sold_valuta, clauza?}]}."""
    try:
        return _uc_reevaluare.reevaluare_valuta_genereaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# [lotul 10, deficiența 428, decizia Costin 20.10.2026 „Construiesc acum”] compensarea creanțelor și datoriilor reciproce cu același partener
# (`core/uc_compensari.py`): „fiecare compensare stinge cele două facturi și mută TVA-ul prin același punct ca banca și casa”.
@app.get("/tenants/{tenant_id}/compensari/propunere")
def compensari_propunere(tenant_id: int, ctx=Depends(cere_cabinet)):
    """Partenerii cu facturi emise neîncasate și primite neplătite, cu restul fiecărei facturi și perechile propuse."""
    try:
        return _uc_compensari.compensari_propunere(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/compensari")
def compensari_genereaza(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Ordinul de compensare: o notă ciornă pe pereche (401 = 4111 + TVA la încasare). corp: {data, numar, perechi: [{factura_emisa_id,
    factura_primita_id, suma}]}."""
    try:
        return _uc_compensari.compensari_genereaza(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-leasing")
def nota_leasing(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, tip primire|rata|reziduala|operational, descriere?, cota?,
    locator_cui, locator_nume (pe toate tipurile; lotul 13, 523),
    + campuri pe tip: primire{valoare_capital, dobanda_totala, denumire, cont_imobilizare, cod_catalog, dnf_luni,
    data_pif, metoda, numar_inventar?} (activul intra in registru la validarea notei; 8051 in afara bilantului);
    rata{capital, dobanda?, comision?}; reziduala{valoare_reziduala};
    operational{chirie, cont_cheltuiala?}}. Nota ciorna."""
    try:
        return _uc_tenants.nota_leasing(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-credit")
def nota_credit(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie primire|dobanda|plata|restanta|garantie, tip lung|scurt,
    descriere?, + pe operatie: primire{suma}; dobanda{dobanda}; plata{rata?, dobanda?,
    comision?}; restanta{suma}; garantie{suma, fel primita|acordata,
    actiune inregistrare|eliberare}}. Nota ciorna. Plata si restanta cer soldul creditului (1621/5191); dobanda platita
    stinge intai dobanda angajata pe 1682/5198, din sold (lotul 13, 524). Garantia = numai evidenta in afara bilantului."""
    try:
        return _uc_tenants.nota_credit(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-avans")
def nota_avans(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie avans_platit|regularizare_platit|avans_incasat|
    regularizare_incasat, suma (fara TVA), cota?, destinatie? (platit:
    stocuri|servicii|imobilizari|imobilizari_necorporale), descriere?}."""
    try:
        return _uc_tenants.nota_avans(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/achizitie-necorporala")
def achizitie_necorporala(tenant_id: int, corp: dict = Body(...),                           ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, denumire, valoare (fara TVA), tip software|licenta|brevet|
    dezvoltare|constituire, dnf_luni?, cota?, cod?}.
    Art. 28(9): software = 36 luni (fix); licenta/brevet = durata contract (dnf_luni
    obligatoriu); constituire = max 60 luni. Nota ciorna 20x+4426=404 + inscriere
    in mijloace_fixe (amortizare lunara preluata de mecanismul existent)."""
    try:
        return _uc_tenants.achizitie_necorporala(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/reevaluare-imobilizare")
def reevaluare_imobilizare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie reevaluare|surplus, + reevaluare{mijloc_fix_id,
    valoare_justa, sold_105_activ?, pierdere_655_anterioara?} | surplus{suma}}.
    Reevaluarea citeste valoarea+amortizarea cumulata din mijloace_fixe si
    actualizeaza valoarea/dnf ramane manual (raport evaluator)."""
    try:
        return _uc_tenants.reevaluare_imobilizare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-provizion")
def nota_provizion_ep(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, fel creanta|creanta_reluare|provizion|stoc, descriere?, +
    creanta{factura_id, garantata?, afiliata?, faliment?} (suma si zilele de la scadenta vin de la factura) |
    creanta_reluare{suma} | provizion{actiune constituire|reluare, suma, tip} | stoc{actiune, suma, cont_ajustare}}.
    Reluarea cere soldul contului. Raspunsul include deductibilitatea fiscala; partea nedeductibila intra in D101 rd.29
    dupa validarea notei (lotul 13, 511/512)."""
    try:
        return _uc_tenants.nota_provizion_ep(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-productie")
def nota_productie(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie obtinere|pic|vanzare, descriere?, +
    obtinere{cost_standard, cost_efectiv?}; pic{suma, moment constatare|reluare};
    vanzare{pret_vanzare, cost_standard_iesit, cota?, coef_348?}}."""
    try:
        return _uc_tenants.nota_productie(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-obiect-inventar")
def nota_obiect_inventar(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie achizitie|dare_folosinta|scoatere, descriere?, + achizitie{denumire, valoare (fara TVA),
    cota, furnizor_cui, furnizor_nume?, numar} | dare_folosinta{obiect_id} | scoatere{obiect_id}} (lotul 13, 505-508:
    obiectul din registrul obiectelor de inventar; clasa 8 intr-o singura parte, in afara bilantului). Achizitia verifica pragul MF (5000 din anul fiscal 2026, OUG 8/2026 art.10 alin.2)
    si refuza daca valoarea e peste prag (foloseste fluxul de mijloace fixe)."""
    try:
        return _uc_tenants.nota_obiect_inventar(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-asociati")
def nota_asociati(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie dividend|regularizare|restituire_dividend|imprumut, descriere?, +
    dividend{brut, numar_hotarare, data_hotarare, interimar?, cu_plata?}; regularizare{total_interimar,
    dividend_anual, impozit_interimar (cerut cand interimar > anual)}; restituire_dividend{suma_restituita};
    imprumut{suma, fel primire|restituire, dobanda?}}. [lotul 10, 430] Dividendul se împarte pe asociații de la data
    hotărârii (Date firmă → Asociați), din contul care are profitul nerepartizat, cu hotărârea ca document."""
    try:
        return _uc_tenants.nota_asociati(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/dividende-impartire")
def dividende_impartire(tenant_id: int, brut: str = "", data_hotarare: str = "", numar_hotarare: str = "",
                        interimar: str = "0", data: str = "", dosar: str = "", ctx=Depends(cere_cabinet)):
    """[lotul 10, deficiența 430b] Propunerea notei de dividende, înainte de generare: asociații la data hotărârii, cota, brutul,
    impozitul și netul fiecăruia, contul sursă, documentul. Nu scrie nimic."""
    try:
        return _uc_tenants.dividende_impartire(tenant_id, {"brut": brut, "data_hotarare": data_hotarare, "data": data,
                                                           "numar_hotarare": numar_hotarare, "interimar": interimar, "dosar": dosar}, ctx)   # [17.5-F12] dosarul 501.1–501.3
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/hotarare-dividende/{fel}")
def hotarare_dividende(tenant_id: int, fel: str, corp: dict = Body(...), ctx=Depends(cere_cabinet)):
    """[17.5-F5, funcția 501] Hotărârea adunării generale a asociaților / decizia asociatului unic pentru dividendul din formular, în
    Word editabil (`fel` = docx) sau PDF, din aceeași propunere ca tabelul și nota. Nu scrie nimic (nu creează note, nu consumă numere)."""
    try:
        continut, nume, tip = _uc_tenants.hotarare_dividende(tenant_id, corp, ctx, fel)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)
    return Response(content=continut, media_type=tip, headers={"Content-Disposition": 'attachment; filename="%s"' % nume})


@app.get("/tenants/{tenant_id}/consultanta-fiscala")
def consultanta_fiscala(tenant_id: int, data: str = "", dosar: str = "", ctx=Depends(cere_cabinet)):
    """[17.5-F5, funcția 502] Consultanța fiscală a firmei: cinci măsuri (salariu sau dividende, beneficii pentru salariați, sponsorizări,
    plafonul micro, profit reinvestit), fiecare cu starea, suma cu sensul ei, perioada, pașii, condițiile și temeiul. Nu scrie nimic."""
    try:
        return _uc_tenants.consultanta_fiscala(tenant_id, ctx, data, dosar)   # [17.5-F12] `dosar`: simulările 502.1–502.4 (JSON)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/cabinet/consultanta")
def cabinet_consultanta(ctx=Depends(cere_cabinet)):
    """[17.5-F6, Cabinet 1–5] Secțiunea «Consultanță» a paginii cabinetului: cardurile «Hotărâri AGA» (501) și «Consultanță fiscală» (502),
    cu lista firmelor fiecăruia, numai pe firmele utilizatorului. Citește rezumatele pe firmă (nu recalculează nimic). Nu scrie nimic."""
    try:
        return _uc_tenants.cabinet_consultanta(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/operatiuni-date")
def operatiuni_date(tenant_id: int, ce: str = "", tip: str = "", data: str = "", relatie: str = "", dobanda: str = "", scadenta: str = "",
                    op: str = "", ctx=Depends(cere_cabinet)):
    """[lotul 13, 511 / 524] Listele din care formularele Operațiunilor aleg ce aplicația are deja (facturile în valută deschise, cu soldul
    rămas și cursul de evidență). Nu scrie nimic. [17.5-F12, 501.4] `relatie`, `dobanda`, `scadenta`: conturile creanței la acordarea unui împrumut.
    [17.5-L22, C354] `op` (cu `ce=aplicabilitate`): operațiunea al cărei motiv de excludere se arată la deschidere (AC425 / AC455)."""
    try:
        return _uc_tenants.operatiuni_date(tenant_id, ce, {"tip": tip, "data": data, "relatie": relatie, "dobanda": dobanda, "scadenta": scadenta,
                                                           "op": op}, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-sponsorizare")
def nota_sponsorizare_ep(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, suma, mod contract|plata, descriere?, + optional pentru calcul
    credit: cifra_afaceri, impozit_profit, tip_impozit profit|micro,
    beneficiar_in_registru}. Nota 6582 + info credit fiscal/D177."""
    try:
        return _uc_tenants.nota_sponsorizare_ep(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-subventie")
def nota_subventie(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, fel exploatare|investitii, descriere?, suma, moment drept|incasare, cont_venit?, +
    investitii{mijloc_fix_id}}. Reluarea subventiei pentru investitii (4751=7584) se genereaza odata cu
    amortizarea lunii, din activ (lotul 13, 532)."""
    try:
        return _uc_tenants.nota_subventie(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-chirie")
def nota_chirie(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, fel comodat|chirie_platita|chirie_incasata|refacturare,
    descriere?, cota?, + comodat{valoare, moment primire|restituire, bun_primit | referinta_comodat (cheia aleasă) | bun_restituit (text vechi)}
    (numai evidenta 8038, fara nota; bunul restituit se alege din GET operatiuni-date?ce=bunuri_comodat&data=aaaa-ll-zz);
    chirie_platita{chirie, proprietar pj|pf, furnizor_cui, furnizor_nume}; chirie_incasata{chirie, client_cui,
    client_nume, tip_bun imobil|alt_bun, optiune_taxare?} (factura emisa; imobil fara optiune = scutit, CF art.292
    alin.(2) lit.e); refacturare{numar, total_factura, parte_refacturata, furnizor_*, client_*}}.
    Refacturarea: factura furnizorului ca achizitie proprie + factura emisa catre chirias (lotul 13, 530/531)."""
    try:
        return _uc_tenants.nota_chirie(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-decont-deplasare")
def nota_decont_deplasare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, fel avans|decont, salariat_id, descriere?, sursa casa|banca, +
    avans{suma}; decont{avans, diurna, zile, deplasare interna|externa, diurna_bugetara?, moneda?, transport?,
    cota_transport?, cazare?, cota_cazare?}}. Plafonul neimpozabil (CF art.76 alin.(2) lit.k) se calculeaza in decont;
    excedentul intra in salariul lunii (lotul 13, 670)."""
    try:
        return _uc_tenants.nota_decont_deplasare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-bacsis")
def nota_bacsis(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, fel incasare|distribuire, suma, sursa card|numerar (incasare) /
    banca|casa (distribuire), descriere?}. Legea 376/2022: fara TVA, fara
    CAS/CASS, impozit 10% retinut la distribuire (D100, informativ D205)."""
    try:
        return _uc_tenants.nota_bacsis(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-sgr")
def nota_sgr(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie achizitie|vanzare|restituire|autofactura|virare,
    descriere?, + nr_ambalaje|suma, sursa casa|banca, +
    autofactura{garantii_returnate, tarif_gestionare?, cota?}; virare{suma,
    catre furnizor|plata}}. Garantia 0,50 lei/ambalaj, in afara sferei TVA."""
    try:
        return _uc_tenants.nota_sgr(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-perisabilitati")
def nota_perisabilitati(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, valoare_intrari, procent_limita (coef. grupa HG 831/2004),
    pierdere_constatata, cota?, cont_stoc?, degradare_dovedita_distrusa?,
    descriere?}. Nota 607 (split deductibil/nedeductibil) + ajustare TVA 635=4426
    pe depasire."""
    try:
        return _uc_tenants.nota_perisabilitati(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-contract-special")
def nota_contract_special(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """Înregistrează persoana și nota în ciornă sau identifică o notă istorică prin nota_veche_id."""
    try:
        return _uc_tenants.nota_contract_special(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/tenants/{tenant_id}/mijloace-fixe")
def tenant_mijloace_fixe(tenant_id: int, ctx=Depends(cere_cabinet)):
    """[ecran_mf_v1 14.08.2026; amortizare pe metoda 16.08.2026] Registrul mijloacelor fixe ale
    firmei: valoare, amortizat la zi PE METODA activului (liniar/degresiv/accelerat/superaccelerat,
    CF art.28 - motor unic core.d406_active.amortizat_la_data), ramas (net book value), stare
    activ/casat. Randul al carui activ are metoda nepermisa pe categorie (alin.5/8^1) NU se
    calculeaza liniar tacit: intoarce amortizat=None, ramas=None, eroare=<motiv> (DS cap.17).
    Casat: amortizat/ramas None (instantaneul de la casare nu se pastreaza in mijloace_fixe).
    Sursa unica pentru ID-ul cerut de casare/reevaluare (pana acum netastabil - niciun ecran)."""
    try:
        return _uc_tenants.tenant_mijloace_fixe(tenant_id, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/mijloace-fixe/{mijloc_id}/destinatie-cd")
def mijloc_fix_destinatie_cd(tenant_id: int, mijloc_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.VALIDA))):
    """corp: {destinatie_cd: da/nu}. [lot 19 d11] Bifa «Destinat C&D» (CF art.20 alin.(1) lit.b)): permite
    amortizarea accelerata a aparaturii si echipamentelor de cercetare-dezvoltare din orice cont.
    [08.10.2026, decizia Costin W4] „Butonul «C&D: da/nu» schimbă regimul fiscal al activului și cere «Poate valida»” — PIVOT peste
    „Bifa C&D: fără rol separat” (DECIZII 04.10)."""
    try:
        return _uc_tenants.mijloc_fix_destinatie_cd(tenant_id, mijloc_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.put("/tenants/{tenant_id}/mijloace-fixe/{mijloc_id}/cod-catalog")
def mijloc_fix_cod_catalog(tenant_id: int, mijloc_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {cod_catalog}. [08.10.2026, decizia Costin W2] Codul de clasificare din Catalogul HG 2139/2004, verificat pe catalog."""
    try:
        return _uc_tenants.mijloc_fix_cod_catalog(tenant_id, mijloc_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-inventariere")
def nota_inventariere(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie plus|plus_mf|minus|casare, descriere?, +
    plus{valoare, cont_stoc}; plus_mf{valoare, denumire, cont_imobilizare, cod_catalog, dnf_luni, data_pif, metoda,
    numar_inventar?} (activul intra in registru la validarea notei);
    minus{valoare, cont_stoc, cota, lipsa_dovedita?, document_lipsa (daca da), imputabil?, valoare_imputare?, vinovat
    salariat|tert, salariat_id?} (CF art.304 alin.(2) lit.a);
    casare{mijloc_fix_id} (proces-verbal de casare; amortizarea lunilor anterioare trebuie inregistrata pe activ, luna
    casarii intra in nota; activul iese din registru la validarea notei — lotul 13, 517-522)."""
    try:
        return _uc_tenants.nota_inventariere(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-lichidare")
def nota_lichidare(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie vanzare_activ|partaj, descriere?, +
    vanzare_activ{pret, valoare_bruta, amortizare_cumulata, conturi?, cota?};
    partaj{} — capitalul, rezervele, profitul si asociatii vin din solduri si din structura asociatilor la data
    (lotul 13, 533)}. OMFP 897/2015."""
    try:
        return _uc_tenants.nota_lichidare(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.post("/tenants/{tenant_id}/nota-ong")
def nota_ong(tenant_id: int, corp: dict = Body(...), ctx=Depends(cere_drept(_drepturi.PREGATI))):
    """corp: {data, operatie venit|scutire, descriere?, +
    venit{suma, fel cotizatie|contributie|donatie|sponsorizare|financiar|
    fonduri|ocazional|alte, sursa casa|banca};
    scutire{venituri_economice, venituri_neimpozabile, curs_eur} - doar calcul,
    fara nota}. OMFP 3103/2017 + art. 15(2)-(3) CF."""
    try:
        return _uc_tenants.nota_ong(tenant_id, corp, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)

# bon_flux_e6_v1


# --- Conector SPV/ANAF (rute in core/spv_rute.py; montate aici ca sa refoloseasca
#     cere_cabinet fara import circular). Ecranul de conectare = Regula 0, separat. ---
from core import spv_rute as _spv_rute
_spv_rute.monteaza(app, cere_context)  # proprietatea principalului o impune spv_principal (cabinet XOR gratuit)


@app.get("/ajutor/{fid}")
def ajutor_contextual(fid: str):
    """Ajutor contextual pentru contabil (semnul "?" din UI). Public: text de FOLOSIRE a
    functionalitatii (ce face, cand, pasi, reguli fiscale) - NU date de firma. Sursa: coloana
    ajutor din FUNCTIONALITATI.csv (core/ajutor.py). 404 daca nu are ajutor scris."""
    from core import ajutor as _aj
    a = _aj.pentru(fid)
    if not a:
        raise HTTPException(404, "fără ajutor pentru această funcționalitate")
    return a


@app.get("/ansamblu")
def ansamblu_aplicatie(ctx=Depends(cere_context)):
    """Prezentarea de ansamblu a aplicatiei (semnul "?" GENERAL din bara de stare +
    pagina de bun-venit). Continut DERIVAT, nu scris separat: grupele din registru
    (genereaza_grupe_functii.repartizeaza, SURSA UNICA a repartizarii) + flagul de ajutor
    per functionalitate (core/ajutor.py). Firul de intrare (pasii de migrare) e in front
    (STRATURI, migrare.js). Autentificat: orice rol logat."""
    from genereaza_grupe_functii import repartizeaza
    from core import ajutor as _aj, ansamblu as _ans
    import csv as _csv
    grupe = repartizeaza()  # [{titlu, icon, functii:[nume sortate]}]
    rows = list(_csv.reader(open("FUNCTIONALITATI.csv", encoding="utf-8-sig")))[1:]
    randuri = {r[0].strip(): (r[2].strip(), r[3].strip()) for r in rows if len(r) > 3}
    # [deficiența 5] catalogul după rol: platforma numai administratorului ei; cabinetul își poartă ruta (drepturi.js o ascunde)
    return {"grupe": _ans.functii(grupe, randuri, ctx.get("rol"), _aj.cu_ajutor())}


@app.post("/cont/bun-venit-vazut")
def cont_bun_venit_vazut(ctx=Depends(cere_context)):
    """Marcheaza prezentarea de bun-venit ca vazuta (o data, la prima logare)."""
    try:
        return _uc_cont.cont_bun_venit_vazut(ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


# ============================================================
#  PAGINI PUBLICE DE GHID (DS cap.22) — /ghid/{slug} + index + sitemap + robots
# ============================================================
import re as _ghid_re
import html as _ghid_html
import json as _ghid_json
from core import repo_main as _repo

_GHID_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ghid")
#: [comanda Costin 13.10.2026 pct.2e: „De acum, nu publici ghiduri noi până la decizia mea.”] lista ÎNGHEȚATĂ a ghidurilor publicate:
#: pagina, cuprinsul, temele, ghidurile înrudite și sitemap-ul arată NUMAI slugurile de aici; un ghid/*.md nou nu se publică
_GHID_PUBLICATE_CALE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ghid_publicate.txt")


def _ghid_publicate():
    """Mulțimea slugurilor publicate (`ghid_publicate.txt`, fără comentarii), citită la fiecare apel — fără stare în proces; un fișier
    lipsă = niciun ghid publicat (fail-closed)."""
    try:
        linii = open(_GHID_PUBLICATE_CALE, encoding="utf-8").read().splitlines()
    except OSError:
        return frozenset()
    return frozenset(x.strip() for x in linii if x.strip() and not x.startswith("#"))
_GHID_SLUG_RE = _ghid_re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_GHID_BAZA = "https://iconta.eu"          # domeniu canonic public (canonical, og:url, sitemap)
# [ghid_redirect] slug-uri retrase -> 301 permanent catre succesor (consolidare continut, pastreaza SEO).
_GHID_REDIRECT = {
    "cote-tva-2025": "cote-tva-2026",
    "corelare-d406-d300-d301-contabil": "corelare-d406-d300-d301",
    "credit-fiscal-cercetare-dezvoltare-contabil": "credit-fiscal-cercetare-dezvoltare",
    "d406-active-microintreprinderi-contabil": "d406-active-microintreprinderi",
    "formular-800-facturi-netransmise-contabil": "formular-800-facturi-netransmise",
    "rectificativa-dupa-bonificatie-contabil": "rectificativa-dupa-bonificatie",
    "risc-fiscal-ridicat-contabil": "risc-fiscal-ridicat",
    # [29.09.2026] deduplicare ghiduri live omonime (83)
    "achizitia-intracomunitara-bunuri-second-hand": "achizitia-intracomunitara-bunuri-second-hand-regim-special",
    "achizitie-intracomunitara-bunuri-inregistreaza-2026-2": "achizitie-intracomunitara-bunuri-inregistreaza-2026",
    "achizitie-intracomunitara-marfa-traverseaza-frontiera": "achizitie-intracomunitara-marfa-traverseaza-frontiera-ue",
    "amortizarea-cladirilor-constructiilor-deducere-profit": "amortizarea-cladirilor-constructiilor-deducere-profit-2",
    "amortizeaza-cladire-cumparata-firma": "amortizeaza-cladire-cumparata-firma-2",
    "amortizeaza-investitiile-spatiu-inchiriat-2": "amortizeaza-investitiile-spatiu-inchiriat",
    "amortizeaza-laptop-cumparat-pfa": "amortizeaza-laptop-cumparat-pfa-3",
    "aplica-taxarea-inversa-mijloc-fix": "aplica-taxarea-inversa-mijloc-fix-cumparat-ue",
    "aplica-tva-hoteluri-pensiuni-2": "aplica-tva-hoteluri-pensiuni",
    "balanta-echilibrata": "balanta-echilibrata-2",
    "balanta-si-impozitul-micro-cum-il-calculez": "balanta-impozitul-micro-calculez",
    "calculeaza-costul-marfi-importate-2": "calculeaza-costul-marfi-importate",
    "calculeaza-impozitul-profit-16-2026-2": "calculeaza-impozitul-profit-16-2026",
    "calculez-impozitul-profit-16-srl": "srl-profit-2026-calculez-impozitul",
    "calendar-fiscal-2026-termenele-impozitul-profit": "calendar-fiscal-2026-termenele-impozitul",
    "casarea-activelor-neamortizate-tratament-fiscal": "casarea-activelor-neamortizate-tratament-fiscal-2",
    "cati-ani-urma-controla-anaf-firma": "cati-ani-urma-controla-anaf",
    "completeaza-codul-p-d390": "completeaza-codul-p-d390-2",
    "contabilitatea-magazin-second-hand-tva": "contabilitatea-magazin-second-hand-tva-marja",
    "contabilizeaza-garantia-incasata-rezervarea-eveniment": "contabilizeaza-garantia-incasata-rezervarea-eveniment-restaurant",
    "contabilizeaza-materialele-cumparate-constructor-refacturate": "contabilizeaza-materialele-cumparate-constructor-refacturate-beneficiarului",
    "contabilizeaza-materialele-returnate-santier-depozitul": "contabilizeaza-materialele-returnate-santier-depozitul-central",
    "corecteaza-eroare-materiala-d300": "corecteaza-eroare-materiala-d300-2",
    "corectez-cursul-valutar-folosit-factura": "corectez-cursul-valutar-folosit-factura-euro",
    "cum-reconciliezi-extrasul-bancar-cu-balanta": "reconciliezi-extrasul-bancar-balanta",
    "cum-se-aplica-taxarea-inversa-in-constructii": "aplica-taxarea-inversa-constructii",
    "cum-verific-daca-toate-tranzactiile-din-extras-au-fost-contabilizate": "verific-tranzactiile-extras-fost-contabilizate",
    "d205-dividende-holding-particularitati": "d205-dividende-holding-particularitati-2",
    "d205-si-d100-legatura-dividende": "d205-d100-leaga-dividende",
    "data-descarcarea-gestiune-factura-livrare": "data-descarcarea-gestiune-factura-livrare-2",
    "declara-vanzarea-mijloc-fix-d394": "declara-vanzarea-mijloc-fix-d394-2",
    "declaratii-depun-pana-25-lunii-2026": "declaratii-depun-pana-25-lunii",
    "deductibilitatea-cheltuielilor-tichetele-masa": "deductibilitatea-cheltuielilor-tichetele-masa-2",
    "depune-d101-rectificativa-2": "depune-d101-rectificativa",
    "descarc-facturile-masa-spv": "descarc-facturile-masa-spv-2",
    "descarca-gestiunea-vanzarile-factura": "descarca-gestiunea-vanzarile-factura-2",
    "desfasoara-control-fiscal-srl-mic": "desfasoara-control-fiscal-srl-mic-2",
    "devine-exigibil-impozitul-profit-2026": "devine-exigibil-impozitul-profit-2026-2",
    "difera-tva-d300-jurnalul-vanzari": "difera-tva-d300-jurnalul-vanzari-2",
    "diferenta-dintre-gestiunea-cantitativ-valorica": "diferenta-dintre-gestiunea-cantitativ-valorica-global-valorica",
    "emite-factura-cererea-clientului-factura": "emite-factura-cererea-clientului-factura-2",
    "evidentiez-sponsorizarea-calculul-impozitului-profit": "evidentiez-sponsorizarea-calculul-impozitului-profit-2",
    "factura-decontul-tva-leaga": "efactura-si-decontul-de-tva-cum-se-leaga",
    "fost-respinsa-factura-factura": "fost-respinsa-factura-factura-2",
    "fraude-notificari-false-anaf-ma": "fraude-notificari-false-anaf-ma-feresc",
    "gasesti-durata-normala-functionare-mijloc": "gasesti-durata-normala-functionare-mijloc-fix",
    "greseala-declara-iesirea-micro-timp": "greseala-declara-iesirea-micro-timp-2",
    "inchid-conturile-venituri-cheltuieli-lichidare": "inchid-conturile-venituri-cheltuieli-lichidare-2",
    "includerea-cheltuielilor-achizitie-costul-marfurilor": "includerea-cheltuielilor-achizitie-costul-marfurilor-2",
    "indemnizatia-boala-calculeaza-baza-calcul": "indemnizatia-de-boala-cum-se-calculeaza-baza-de-calcul",
    "infiintare-firma-activitate-import-export": "infiintare-firma-activitate-import-export-obligatii",
    "inregistreaza-factura-servicii-primita-olanda": "inregistreaza-factura-servicii-primita-olanda-2",
    "inregistreaza-transportul-facturat-clientului": "inregistreaza-transportul-facturat-clientului-2",
    "instrumente-alerte-termene-fiscale": "instrumente-alerte-termene-fiscale-2",
    "intampla-firma-bani-restituie-imprumutul-asociatului": "intampla-firma-bani-restituie-imprumutul",
    "inventariaza-materialele-ramase-santier": "inventariaza-materialele-ramase-santier-2",
    "justifica-contabilitate-pierderile-prepararea-alimentelor": "justifica-contabilitate-pierderile-prepararea-alimentelor-2",
    "marcheaza-taxarea-inversa-fisierul-factura": "marcheaza-taxarea-inversa-fisierul-factura-2",
    "monetarul-inventarierea-casieriei": "monetarul-inventarierea-casieriei-2",
    "monografia-contabila-tva-recuperat": "monografia-contabila-tva-recuperat-2",
    "nir-bunuri-achizitionate-furnizori-import": "nir-bunuri-achizitionate-furnizori-import-2",
    "obligatii-fiscale-pfa-perioada-suspendare-2": "obligatii-fiscale-pfa-perioada-suspendare",
    "opta-voluntar-tva-incasare": "opta-voluntar-tva-incasare-2",
    "optimizez-generarea-saft-lunar-2": "optimizez-generarea-saft-lunar",
    "platit-impozit-profit-plus-recuperez-2": "platit-impozit-profit-plus-recuperez",
    "pontajul-angajatilor-santiere-diferite": "pontajul-angajatilor-santiere-diferite-2",
    "prima-declaratie-firme-noi-depun": "prima-declaratie-firme-noi-depun-2",
    "raporteaza-furnizorii-afara-ue-saft": "raporteaza-furnizorii-afara-ue-saft-2",
    "raportul-z-corelat-plafonul-numerar": "raportul-z-corelat-plafonul-numerar-2026",
    "renuntarea-tva-incasare-procedura-termenul": "renuntare-tva-la-incasare-procedura-termen",
    "repartizeaza-cheltuielile-vamale-produsele-importate": "repartizeaza-cheltuielile-vamale-produsele-importate-2",
    "retine-tva-incasare-lucrare-constructii": "retine-tva-incasare-lucrare-constructii-2",
    "retinere-la-sursa-dividende-2026": "aplica-retinerea-sursa-dividende-2026",
    "rezervele-societatii-lichidare": "rezervele-societatii-lichidare-2",
    "stabilesti-durata-amortizare-mijloc-fix": "stabilesti-durata-amortizare-mijloc-fix-2",
    "tichetele-de-vacanta-incasare-si-impozitare": "tichetele-vacanta-incasare-impozitare",
    "trateaza-compensarea-sistemul-tva-incasare-2": "trateaza-compensarea-sistemul-tva-incasare",
    "trateaza-produsele-deteriorate-transport": "trateaza-produsele-deteriorate-transport-2",
    "trecut-suma-randul-gresit-d300": "trecut-suma-randul-gresit-d300-2",
    "veniturile-chirii-firma-profit-impoziteaza": "veniturile-chirii-firma-profit-impoziteaza-2",
    "verific-d101-corespunde-balanta-verificare": "verific-d101-corespunde-balanta-verificare-2",
    "verific-d390-jurnalul-vanzari": "verific-d390-jurnalul-vanzari-2",
    "verific-firma-aplica-tva-incasare-2": "verific-firma-aplica-tva-incasare",
    # [06.10.2026, comanda Costin pct.5] 404 raportate: slug-uri lungi, în forma veche, legate din pagini publicate spre ghiduri
    # care trăiesc sub slug scurt (succesorul confirmat pe titlu)
    "esalonare-la-plata-anaf": "esalonare-la-plata-anaf-2026",
    "tva-pentru-marja-de-profit-la-bunurile-second-hand": "tva-marja-profit-bunurile-second",
    "tva-pentru-marja-de-profit-la-bunuri-second-hand-cumparate-din-ue": "tva-marja-profit-bunuri-second",
    "catalogul-mijloacelor-fixe-durate-normale-de-amortizare": "catalog-mijloace-fixe-durate",
    "achizitia-intracomunitara-de-bunuri-second-hand-regim-special": "achizitia-intracomunitara-bunuri-second-hand-regim-special",
    "cand-incepe-amortizarea-pif-sau-achizitie": "incepe-amortizarea-mijloc-fix",
    # [13.10.2026] comasarea celor 45 de grupuri care răspund la aceeași întrebare (comanda Costin, răspunsul la §6
    # COMANDA_13_10 pct.1): ghidul comasat -> ghidul mai complet, în care s-a mutat conținutul util în plus
    "aleg-norma-venit-sistemul-real": "aleg-norma-venit-sistem-real",
    "alege-codul-clasificare-mijloc-fix": "alegi-codul-clasificare-mijloc-fix",
    "amortizeaza-investitiile-facute-spatiu-inchiriat": "amortizeaza-investitiile-spatiu-inchiriat",
    "amortizeaza-laptop-cumparat-pfa-2": "amortizeaza-laptop-cumparat-pfa-3",
    "calculeaza-adaosul-comercial": "contabilizeaza-adaosul-comercial",
    "calculez-impozitul-profit-16-srl-2026": "srl-profit-2026-calculez-impozitul",
    "calculul-salariului-program-4-ore": "calculeaza-salariul-program-4-ore",
    "contabilitate-firma-catering-particularitati": "contabilitatea-firme-catering-particularitati",
    "contabilizare-extras-cont-bancar": "inregistreaza-extras-cont-bancar-contabilitate",
    "contabilizeaza-incasarile-netopia": "inregistreaza-incasarile-netopia",
    "contabilizeaza-incasarile-stripe": "inregistreaza-incasarile-stripe",
    "contabilizeaza-retururile-magazin-online": "trateaza-retururile-magazin-online",
    "corectez-impozitul-profit-depunerea-d101": "corectezi-impozitul-profit-depunerea-d101",
    "corectez-partener-declarat-gresit-d394": "corectezi-partener-declarat-gresit-d394",
    "corectez-venit-inregistrat-cheltuiala": "corectez-cheltuiala-inregistrata-venit",
    "corectezi-factura-emisa-cota-tva": "corectez-factura-emisa-cota-tva",
    "corectezi-impozitul-dividende-declarat-gresit": "corectez-impozit-dividende-gresit-d205",
    "cum-se-calculeaza-adaosul-si-descarcarea-la-un-depozit-en-gros": "contabilitatea-depozit-en-gros-adaos",
    "declar-factura-ue-primita-intarziere": "declari-factura-ue-primita-intarziere",
    "diferenta-dintre-inspectie-fiscala-verificare": "diferenta-dintre-verificarea-documentara-inspectia",
    "foloseste-contul-1174-corectarea-erorilor": "corectarea-erorilor-contabile-1174",
    "gestioneaza-incasarile-curieri": "contabilizeaza-incasarile-curier",
    "impozit-profit-perioada-lichidare": "calculez-impozitul-profit-perioada-lichidare",
    "impozitul-profit-firmele-activitate-sezoniera": "impozit-profit-firmele-activitate-sezoniera",
    "incepe-amortizarea-mijloc-fix-2": "incepe-amortizarea-mijloc-fix",
    "inregistrarea-revisal-infiintarea-firmei": "inregistrarea-firmei-revisal-infiintare",
    "inregistreaza-achizitie-servicii-ue-neplatitor": "achizitia-servicii-neplatitori-ue-obligatii",
    "inregistreaza-factura-marfa-primita-italia": "factura-marfa-din-italia",
    "inregistreaza-poprire-bancara": "inregistrez-poprire-bancara-contabilitate",
    "inregistreaza-regularizarea-anuala-impozitului-profit": "regularizarea-anuala-impozitului-profit",
    "inregistreaza-restituirea-imprumut-asociat": "restituirea-imprumutului-asociat-inregistrare",
    "inregistreaza-scoaterea-evidenta-mijloc-fix": "scoaterea-evidenta-mijloc-fix-vandut",
    "inregistrezi-numerarul-retras-banca-casierie": "inregistreaza-numerarul-retras-banca-casierie",
    "laptopul-cumparat-firma-cheltuiala-mijloc": "laptop-cheltuiala-sau-mijloc-fix",
    "noutati-2026-controlul-fiscal-sanctiuni-2": "noutati-2026-controlul-fiscal-sanctiuni",
    "raportezi-d394-operatiunile-sistemul-tva": "raportez-d394-operatiunile-sistemul-tva",
    "raportul-z-restaurant-inregistreaza": "inregistreaza-raportul-z-contabilitatea-restaurant",
    "retururile-magazin-online-factura": "gestionez-retururile-magazin-online-factura",
    "terenurile-amortizeaza-fiscal": "terenurile-amortizeaza-contabil-fiscal",
    "transmite-factura-tva-incasare-factura": "factura-tva-incasare-transmite",
    "trateaza-tva-vanzarile-online-persoane": "vanzarile-online-persoane-fizice-ue",
    "tratez-avans-primit-client-ue": "tratezi-avans-primit-client-ue",
    "tratezi-achizitia-autoturism-ue": "tratez-achizitia-autoturism-ue",
    "validarea-vies-partenerii-intracomunitari-pasi": "validarea-vies-partenerii-intracomunitari",
    "vinde-mijloc-fix-complet-amortizat": "vanzare-mijloc-fix-amortizat-complet",
}
#: [06.10.2026 pct.5] adrese care au existat fără un ghid-succesor: 301 spre cuprinsul temelor
_GHID_REDIRECT_HUB = ("proba-ghid",
                      # [17.5-Z25, AC1047] D106 a ieșit din aplicație (o depun numai societățile controlate de stat); ghidurile ei nu au succesor
                      "completeaza-sectiunea-ii-d106-actionar", "corectezi-d106-declaratia-rectificativa-acelasi")
_GHID_OG_IMAGINE = _GHID_BAZA + "/static/logo_login.png"   # provizoriu; DE_FACUT: imagine dedicata per ghid

# Shell public: leaga stil.css, foloseste DOAR clase + tokeni (fara <style> inline, fara culori
# scrise direct). {{META}} = description + canonical + Open Graph + JSON-LD, construite PER PAGINA.
_GHID_PAGINA = """<!doctype html>
<html lang="ro" class="pagina-publica">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLU}} · iConta.eu</title>
{{META}}
<link rel="stylesheet" href="/static/stil.css">
<link rel="manifest" href="/static/manifest.json">
<link rel="apple-touch-icon" href="/static/icon-192.png">
</head>
<body class="pagina-publica">
<div class="ghid-shell">
  <header class="pagina-bara">
    <a class="pagina-bara-stanga" href="/">
      <img class="pagina-bara-logo" src="/static/logo_login.png" alt="iConta.eu">
      <span class="pagina-bara-marca">iConta.eu</span>
    </a>
    <a class="pagina-bara-acces" href="/">Intră în cont</a>
  </header>
  <main class="ghid-wrap">
{{CORP}}
    <hr>
    <p class="ghid-subsol"><a href="/ghid">Toate ghidurile</a> · <a href="/">← iConta.eu</a> · <a href="/public/termeni">Termeni și condiții</a></p>
  </main>
</div>
{{BEACON}}</body>
</html>"""


def _ghid_frontmatter(txt):
    """Front-matter simplu la inceputul fisierului, intre linii '---':
        ---
        title: ...        (optional; altfel titlul = primul H1)
        description: ...  (meta description + og:description; sub 160 caractere)
        published: 2026-07-26   (data publicarii)
        modified: 2026-07-26    (data ultimei actualizari)
        ---
    Intoarce (meta_dict cu chei lowercase, corp_markdown fara front-matter). Fara front-matter -> ({}, txt)."""
    linii = txt.split("\n")
    if linii and linii[0].strip() == "---":
        for i in range(1, len(linii)):
            if linii[i].strip() == "---":
                meta = {}
                for ln in linii[1:i]:
                    if ":" in ln:
                        k, v = ln.split(":", 1)
                        meta[k.strip().lower()] = v.strip().strip('"').strip("'")
                return meta, "\n".join(linii[i + 1:]).lstrip("\n")
    return {}, txt


def _ghid_titlu(txt):
    for _ln in txt.split("\n"):
        if _ln.startswith("# "):
            return _ln[2:].strip()
    return "Ghid"


def _ghid_mtime(cale):
    import datetime as _d
    try:
        return _d.date.fromtimestamp(os.path.getmtime(cale)).isoformat()
    except Exception:
        return ""


def _ghid_semafor(linii):
    """Semafor grafic (DS cap.8/22): linii 'rosu|galben|verde|gri: text' -> randuri cu LED
    colorat DOAR prin token (--rosu-semafor/--galben/--verde/--gri-semafor), ordinea din fisier."""
    randuri = []
    for _ln in linii:
        _s = _ln.strip()
        if not _s:
            continue
        _m = _ghid_re.match(r'^(rosu|galben|verde|gri)\s*:\s*(.*)$', _s, _ghid_re.I)
        if not _m:
            continue
        _cul = _m.group(1).lower()
        _txt = _ghid_html.escape(_m.group(2).strip())
        randuri.append(
            '<div class="ghid-semafor-rand ghid-semafor-%s"><span class="ghid-semafor-led"></span>'
            '<span class="ghid-semafor-text">%s</span></div>' % (_cul, _txt))
    return '<div class="ghid-semafor">' + "".join(randuri) + '</div>'


def _ghid_containers(txt):
    """Sintaxa proprie, simpla de scris de mana: blocuri ':::nume ... :::' -> <div class=nume>
    (markdown randat inauntru prin md_in_html). ':::ghid-semafor' e special (linii culoare:text)."""
    linii = txt.split("\n")
    out = []
    i = 0
    n = len(linii)
    while i < n:
        ln = linii[i]
        m = _ghid_re.match(r'^:::\s*([a-z0-9-]+)\s*$', ln.strip())
        if m:
            nume = m.group(1)
            j = i + 1
            corp = []
            while j < n and linii[j].strip() != ":::":
                corp.append(linii[j])
                j += 1
            if nume == "ghid-semafor":
                out.append(_ghid_semafor(corp))
            else:
                out.append('<div class="%s" markdown="1">' % nume)
                out.append("")
                out.extend(corp)
                out.append("")
                out.append("</div>")
            i = j + 1
        else:
            out.append(ln)
            i += 1
    return "\n".join(out)


def _ghid_randeaza(txt):
    import markdown as _md
    return _md.markdown(_ghid_containers(txt),
                        extensions=["extra", "sane_lists", "md_in_html", "attr_list"])


def _ghid_pagina_html(titlu, descriere, canonical, corp_html, noindex=False, jsonld=None, og_type="article", slug=""):
    meta = []
    if noindex:
        meta.append('<meta name="robots" content="noindex">')
    if descriere:
        _d = _ghid_html.escape(descriere)
        meta.append('<meta name="description" content="%s">' % _d)
    if canonical:
        _c = _ghid_html.escape(canonical)
        meta.append('<link rel="canonical" href="%s">' % _c)
        meta.append('<meta property="og:url" content="%s">' % _c)
    meta.append('<meta property="og:type" content="%s">' % og_type)
    meta.append('<meta property="og:site_name" content="iConta.eu">')
    meta.append('<meta property="og:locale" content="ro_RO">')
    meta.append('<meta property="og:title" content="%s">' % _ghid_html.escape(titlu))
    if descriere:
        meta.append('<meta property="og:description" content="%s">' % _ghid_html.escape(descriere))
    meta.append('<meta property="og:image" content="%s">' % _ghid_html.escape(_GHID_OG_IMAGINE))
    if jsonld:
        _s = _ghid_json.dumps(jsonld, ensure_ascii=False).replace("<", "\\u003c")
        meta.append('<script type="application/ld+json">%s</script>' % _s)
    _beacon = ("<script>try{var b=JSON.stringify({tip:'vizita_ghid',pagina:%s});navigator.sendBeacon&&navigator.sendBeacon('/api/eveniment-public',new Blob([b],{type:'application/json'}))}catch(e){}</script>\n"
               % _ghid_json.dumps(slug)) if slug else ""
    return (_GHID_PAGINA
            .replace("{{TITLU}}", _ghid_html.escape(titlu))
            .replace("{{META}}", "\n".join(meta))
            .replace("{{BEACON}}", _beacon)
            .replace("{{CORP}}", corp_html))


def _ghid_404():
    return Response(
        content=_ghid_pagina_html("Ghid inexistent", "", "",
                                  "<h1>Ghid inexistent</h1><p>Pagina căutată nu există sau a fost mutată.</p>",
                                  noindex=True),
        media_type="text/html; charset=utf-8", status_code=404)


def _ghid_teme_index():
    """[06.10.2026, comanda Costin pct.6–7] Indexul pe teme (`core.ghid_teme.index`, cache declarat acolo), refăcut când se
    schimbă directorul ghidurilor sau registrul titlurilor. Întoarce (pe_slug, pe_tema)."""
    from core import ghid_teme as _gt, ghid_titluri as _gtl
    try:
        cheie = (_GHID_DIR, os.stat(_GHID_DIR).st_mtime_ns, os.stat(_gtl.CALE).st_mtime_ns, os.stat(_GHID_PUBLICATE_CALE).st_mtime_ns)
    except OSError:
        cheie = None
    return _gt.index(cheie, _ghid_lista, lambda: {r["slug_publicat"]: r["categorie"] for r in _gtl.incarca()
                                                   if r.get("status") == "publicat" and r.get("slug_publicat")})


def _ghid_legaturi(slug):
    """Linkul spre tema ghidului și ghidurile înrudite (DS cap.22 v2.72, `.ghid-legaturi`)."""
    from core import ghid_teme as _gt
    pe_slug, pe_tema = _ghid_teme_index()
    g = pe_slug.get(slug)
    if not g:
        return ""
    _c, tslug, ttitlu, _d = _gt.DUPA_CHEIE[g["tema"]]
    rel = _gt.inrudite(slug, pe_slug, pe_tema)
    lista = "".join('<li><a href="/ghid/%s">%s</a></li>' % (s, _ghid_html.escape(pe_slug[s]["titlu"])) for s in rel)
    return ('<nav class="ghid-legaturi" aria-label="Ghiduri înrudite">'
            + ('<h2>Ghiduri înrudite</h2><ul>%s</ul>' % lista if lista else "")
            + '<p class="ghid-tema">Tema: <a href="/ghid/tema/%s">%s</a> · <a href="/ghid">Toate temele</a></p></nav>'
            % (tslug, _ghid_html.escape(ttitlu)))


def _ghid_lista():
    """Lista ghidurilor PUBLICATE = fisierele ghid/*.md cu front-matter valid DIN LISTA INGHETATA `ghid_publicate.txt` (comanda
    Costin 13.10.2026 pct.2e; un fisier nou nu se publica pana la decizia lui). Sursa UNICA pentru index +
    sitemap (aliniat la ce declara comentariul: ghid/ e sursa unica). FUNCTIONALITATI.csv (coloana ghid_slug) NU
    mai decide ce pagini EXISTA - ramane doar pentru legatura inversa functionalitate->ghid. Un fisier fara
    front-matter valid e EXCLUS cu LOG EXPLICIT (nu tacut). Fiecare: {slug, titlu, descriere, published, modified}."""
    import glob as _glob
    out = []
    publicate = _ghid_publicate()
    for cale in sorted(_glob.glob(os.path.join(_GHID_DIR, "*.md"))):
        nume = os.path.basename(cale)
        slug = nume[:-3]
        if not _GHID_SLUG_RE.match(slug):
            print("[ghid] EXCLUS (slug invalid): %s" % nume, flush=True)
            continue
        if slug not in publicate:      # [pct.2e] un ghid nou nu se publică până la decizia lui Costin
            continue
        try:
            meta, corp = _ghid_frontmatter(open(cale, encoding="utf-8").read())
        except Exception as e:
            print("[ghid] EXCLUS (citire esuata): %s (%s)" % (nume, e), flush=True)
            continue
        if not meta:
            print("[ghid] EXCLUS (fara front-matter valid): %s" % nume, flush=True)
            continue
        out.append({"slug": slug,
                    "titlu": meta.get("title") or _ghid_titlu(corp),
                    "descriere": meta.get("description", ""),
                    "published": meta.get("published", ""),
                    "modified": meta.get("modified", "") or _ghid_mtime(cale)})
    out.sort(key=lambda g: g["slug"])
    return out


# ---- Analytics public FARA date personale (eveniment: ce/de unde/cand; NU ip/UA/cookie/sesiune/user) ----


class EvenimentPublicIn(BaseModel):
    tip: str
    pagina: Optional[str] = None


@app.post("/api/eveniment-public")
def eveniment_public(date: EvenimentPublicIn):
    """Inregistrare eveniment public de interes (deschidere modal, click Intra in cont, vizita ghid).
    Se stocheaza DOAR: tip (lista alba), pagina (calea proprie, curatata) si momentul (DEFAULT now()).
    NU se citeste si NU se retine IP, User-Agent, cookie, sesiune sau vreun identificator -> fara date
    personale -> fara obligatie de consimtamant. Fire-and-forget (clientul foloseste sendBeacon)."""
    try:
        return _uc_api.eveniment_public(date)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/admin/analytics")
def admin_analytics(zile: int = 30, ctx=Depends(cere_rol("superadmin"))):
    """Cifre agregate din public.eveniment_public: pe eveniment, pe zi, pe pagina de provenienta.
    Fara date personale (tabela nu contine niciun identificator)."""
    try:
        return _uc_admin.admin_analytics(zile, ctx)
    except _erori.EroareDeDomeniu as e:
        raise _http_din(e)


@app.get("/ghid/{slug}")
def public_ghid(slug: str):
    """Pagina publica de ghid (DS cap.22). Fara autentificare. slug -> ghid/{slug}.md -> markdown -> shell.
    Front-matter per pagina: title (optional), description, published, modified."""
    from fastapi.responses import RedirectResponse
    # [06.10.2026, comanda Costin pct.5] adrese care au existat -> 301 permanent: `slug.md` spre slug; un id de registru
    # (GH-00001) spre ghidul lui publicat; o adresă fără succesor spre cuprinsul temelor
    if (slug or "").endswith(".md") and os.path.isfile(os.path.join(_GHID_DIR, slug)):
        return RedirectResponse(_GHID_BAZA + "/ghid/" + slug[:-3], status_code=301)
    if _ghid_re.fullmatch(r"GH-\d{5}", slug or ""):
        from core import ghid_titluri as _gtl
        _r = next((r for r in _gtl.incarca() if r["id"] == slug), None)
        if _r and _r.get("slug_publicat") and os.path.isfile(os.path.join(_GHID_DIR, _r["slug_publicat"] + ".md")):
            return RedirectResponse(_GHID_BAZA + "/ghid/" + _r["slug_publicat"], status_code=301)
        return RedirectResponse(_GHID_BAZA + "/ghid", status_code=301)
    if slug in _GHID_REDIRECT_HUB:
        return RedirectResponse(_GHID_BAZA + "/ghid", status_code=301)
    if not _GHID_SLUG_RE.match(slug or ""):
        return _ghid_404()
    if slug in _GHID_REDIRECT:
        return RedirectResponse(_GHID_BAZA + "/ghid/" + _GHID_REDIRECT[slug], status_code=301)
    cale = os.path.join(_GHID_DIR, slug + ".md")
    if not os.path.isfile(cale) or slug not in _ghid_publicate():      # [pct.2e] numai ghidurile publicate până la 13.10.2026
        return _ghid_404()
    meta, corp_md = _ghid_frontmatter(open(cale, encoding="utf-8").read())
    h1 = _ghid_titlu(corp_md)
    titlu = meta.get("title") or h1
    descriere = meta.get("description", "")
    canonical = _GHID_BAZA + "/ghid/" + slug
    jsonld = {"@context": "https://schema.org", "@type": "Article",
              "headline": h1, "description": descriere, "inLanguage": "ro-RO",
              "datePublished": meta.get("published", ""),
              "dateModified": meta.get("modified", "") or _ghid_mtime(cale),
              "author": {"@type": "Organization", "name": "iConta.eu", "url": _GHID_BAZA},
              "publisher": {"@type": "Organization", "name": "iConta.eu", "legalName": "FISCALOS ICONTA SRL",
                            "url": _GHID_BAZA,
                            "logo": {"@type": "ImageObject", "url": _GHID_BAZA + "/static/icon-512.png"}},
              "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
              "image": _GHID_OG_IMAGINE}
    jsonld = {k: v for k, v in jsonld.items() if v not in ("", None)}
    # [comanda Costin 13.10.2026 pct.2c: „Adaugă pe fiecare ghid data ultimei actualizări. Nu adăuga autori sau titluri profesionale.”]
    # sub titlu, din `modified` (sau data fișierului) — aceeași dată ca `dateModified` și `lastmod` din sitemap
    from core.pdf_util import data_ro as _data_ro
    actualizat = '<p class="ghid-actualizat">Actualizat la %s</p>' % _ghid_html.escape(_data_ro(jsonld.get("dateModified", "")))
    corp_html = _ghid_re.sub(r"(</h1>)", r"\1" + actualizat, _ghid_randeaza(corp_md), count=1)
    if actualizat not in corp_html:
        corp_html = actualizat + corp_html
    return Response(content=_ghid_pagina_html(titlu, descriere, canonical, corp_html + _ghid_legaturi(slug),
                                              jsonld=jsonld, slug=slug),
                    media_type="text/html; charset=utf-8")


@app.get("/ghid")
def public_ghid_index():
    """[06.10.2026, comanda Costin pct.6] CUPRINSUL temelor: „/ghid rămâne cuprinsul temelor” — o pagină de temă pentru fiecare
    (`/ghid/tema/{tema}`), nu 6.559 de linkuri pe o pagină. Temele: `core.ghid_teme.TEME` (sursa unică)."""
    from core import ghid_teme as _gt
    _ps, pe_tema = _ghid_teme_index()
    items = []
    for cheie, tslug, ttitlu, tdesc in _gt.TEME:
        n = len(pe_tema.get(cheie, []))
        if not n:
            continue
        items.append('<li><a href="/ghid/tema/%s">%s</a> <span class="ghid-numar">%s</span><p>%s</p></li>'
                     % (tslug, _ghid_html.escape(ttitlu), _cate(n, "ghid", "ghiduri"), _ghid_html.escape(tdesc)))
    corp = ('<h1>Ghiduri fiscale iConta.eu</h1>'
            '<p>Ghiduri practice pentru contabili: temei legal verificat la sursă, procedura manuală și '
            'ce automatizează iConta.eu. Alege tema.</p>'
            + ('<ul class="ghid-teme">%s</ul>' % "".join(items) if items else "<p>În curând.</p>"))
    return Response(content=_ghid_pagina_html(
        "Ghiduri fiscale",
        "Ghiduri fiscale practice pentru contabili — temei legal, proceduri și controalele automate iConta.eu.",
        _GHID_BAZA + "/ghid", corp, og_type="website"),
        media_type="text/html; charset=utf-8")


@app.get("/ghid/tema/{tema}")  # [api_intern_v1] pagină publică legată din HTML-ul generat de server (/ghid, ghidurile), nu din static/
def public_ghid_tema(tema: str):
    """[06.10.2026, comanda Costin pct.6] Pagina unei teme: ghidurile ei, cu descrierea, ordonate după titlu."""
    from core import ghid_teme as _gt
    t = _gt.DUPA_SLUG.get(tema or "")
    if not t:
        return _ghid_404()
    pe_slug, pe_tema = _ghid_teme_index()
    slugs = pe_tema.get(t[0], [])
    if not slugs:
        return _ghid_404()
    items = []
    for s in slugs:
        g = pe_slug[s]
        items.append('<li><a href="/ghid/%s">%s</a>%s</li>' % (s, _ghid_html.escape(g["titlu"]),
                     ('<p>%s</p>' % _ghid_html.escape(g["descriere"])) if g.get("descriere") else ""))
    corp = ('<p class="ghid-tema"><a href="/ghid">Ghiduri</a> › %s</p><h1>%s</h1><p>%s</p><ul class="ghid-lista">%s</ul>'
            % (_ghid_html.escape(t[2]), _ghid_html.escape(t[2]), _ghid_html.escape(t[3]), "".join(items)))
    return Response(content=_ghid_pagina_html(
        "Ghiduri: " + t[2], t[3], _GHID_BAZA + "/ghid/tema/" + t[1], corp, og_type="website"),
        media_type="text/html; charset=utf-8")


#: [07.10.2026, comanda Costin B — „Sitemap-ul respectă limitele protocolului (index de sitemap-uri dacă e cazul) și conține numai
#: URL-uri canonice care răspund 200”] Câte URL-uri într-un fișier-copil al indexului. Protocolul permite 50.000 / 50 MB; 1.000 ține
#: fiecare fișier mic și dă în Search Console numărătoarea pe bucăți (unde se oprește indexarea se vede pe fișier).
_SITEMAP_PE_FISIER = 1000


def _sitemap_intrari():
    """(pagini, ghiduri) — liste de (loc, lastmod) pentru fiecare pagină publică indexabilă. SURSA UNICĂ pentru /sitemap.xml și pentru
    indexul de sitemap-uri: aceleași surse ca cuprinsul (`_ghid_lista`, temele), nu scrise de mână. Un ghid redirecționat nu apare."""
    from core import ghid_teme as _gt
    guides = _ghid_lista()
    lastmods = [g["modified"] for g in guides if g["modified"]]
    pagini = [(_GHID_BAZA + "/", None), (_GHID_BAZA + "/ghid", max(lastmods) if lastmods else None)]
    _ps, _pt = _ghid_teme_index()
    for cheie, tslug, _t, _d in _gt.TEME:
        if _pt.get(cheie):
            pagini.append((_GHID_BAZA + "/ghid/tema/" + tslug,
                           max((_ps[s]["modified"] for s in _pt[cheie] if _ps[s].get("modified")), default=None)))
    pagini.append((_GHID_BAZA + "/public/termeni", None))
    ghiduri = [(_GHID_BAZA + "/ghid/" + g["slug"], g["modified"] or None) for g in guides]
    return pagini, ghiduri


def _sitemap_urlset(intrari):
    def u(loc, lastmod):
        return "  <url><loc>%s</loc>%s</url>" % (_ghid_html.escape(loc), ("<lastmod>%s</lastmod>" % lastmod) if lastmod else "")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join(u(l, m) for l, m in intrari) + "\n</urlset>\n")
    return Response(content=xml, media_type="application/xml; charset=utf-8")


def _sitemap_bucati(ghiduri):
    return [ghiduri[i:i + _SITEMAP_PE_FISIER] for i in range(0, len(ghiduri), _SITEMAP_PE_FISIER)]


@app.get("/sitemap.xml")
def public_sitemap():
    """Sitemap-ul plat (toate paginile, un singur fișier) — rămâne valid pentru cine îl are deja; `robots.txt` indică indexul."""
    pagini, ghiduri = _sitemap_intrari()
    return _sitemap_urlset(pagini + ghiduri)


@app.get("/sitemap-index.xml")  # [api_intern_v1] cerut de motoarele de căutare (robots.txt îl indică), nu de un ecran
def public_sitemap_index():
    """[07.10.2026, comanda Costin B] Indexul de sitemap-uri: paginile + ghidurile pe bucăți de `_SITEMAP_PE_FISIER`."""
    pagini, ghiduri = _sitemap_intrari()
    intrari = [("sitemap-pagini.xml", max((m for _l, m in pagini if m), default=None))]
    for i, buc in enumerate(_sitemap_bucati(ghiduri), 1):
        intrari.append(("sitemap-ghiduri-%d.xml" % i, max((m for _l, m in buc if m), default=None)))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join("  <sitemap><loc>%s/%s</loc>%s</sitemap>" % (_GHID_BAZA, f, ("<lastmod>%s</lastmod>" % m) if m else "")
                        for f, m in intrari)
           + "\n</sitemapindex>\n")
    return Response(content=xml, media_type="application/xml; charset=utf-8")


@app.get("/sitemap-pagini.xml")  # [api_intern_v1] copil al indexului de sitemap-uri, cerut de motoarele de căutare
def public_sitemap_pagini():
    return _sitemap_urlset(_sitemap_intrari()[0])


@app.get("/sitemap-ghiduri-{n}.xml")  # [api_intern_v1] copil al indexului de sitemap-uri, cerut de motoarele de căutare
def public_sitemap_ghiduri(n: int):
    buc = _sitemap_bucati(_sitemap_intrari()[1])
    if not 1 <= n <= len(buc):
        return _ghid_404()
    return _sitemap_urlset(buc[n - 1])


#: [17.10.2026, lotul 7 pct.2.7, comanda Costin verbatim în DECIZII „Lotul 6 închis”] „cele 17 pagini 404 [...] — redirecționare spre pagina
#: corectă sau 410”. Adresele de la rădăcină culese de Google în iunie–iulie (analiza din `public_robots`, mai jos): n-au existat niciodată
#: ca pagini (fragmente de rute; „pacht” e o greșeală de tastare), deci n-au succesor — 410 („a dispărut definitiv”), nu 404. Lista e cea
#: numită în analiza din 27.08 (9 din 17); restul se adaugă din exportul Search Console (`scripts/search_console.py 404 <export.csv>`).
#: [19.10.2026, lotul 9 pct.D2] exportul „Nu a fost găsită (404)” din 18.10 (17 adrese, ultima accesare 30.07): cele 10 care răspundeau
#: încă 404, fără nicio rută a aplicației care să le acopere (verificat cu `Match` pe toate rutele, orice metodă) și fără succesor.
ADRESE_RETRASE = ("/depune", "/tva", "/d406-mapare", "/d205-beneficiari", "/nota-manuala", "/pacht", "/documents/list",
                  "/facturi/primita", "/feedback/cabinet",
                  "/functie", "/pachet/trimite", "/auth/change-password", "/recomandari", "/inchidere", "/portal/documents/list",
                  "/cost", "/salariati", "/d301-valideaza", "/situatii")


def _adresa_retrasa():
    """410: adresa n-a fost niciodată o pagină a site-ului și n-are succesor."""
    return Response(content="Adresa nu există pe iconta.eu.", status_code=410, media_type="text/plain; charset=utf-8")


for _cale_retrasa in ADRESE_RETRASE:
    app.add_api_route(_cale_retrasa, _adresa_retrasa, methods=["GET"], include_in_schema=False)


@app.get("/robots.txt")
def public_robots():
    # [robots_allowlist 15.08.2026] Allow-list a suprafetei publice indexabile; restul Disallow.
    # Adaugat ca REPARATIE pentru un raport Search Console de 404-uri pe cai care nu exista
    # (prima detectare 05.08.2026, 18 cai la RADACINA, de forma /depune, /tva?an, /d406-mapare).
    #
    # CE S-A MASURAT, 27.08.2026, dupa ce Costin a raportat 17 cai ramase:
    #   sitemap.xml            NU le contine. Generatorul (`public_sitemap`) listeaza EXCLUSIV
    #                          ghid/*.md + landing + termeni; nu atinge inventarul de rute.
    #   HTML-ul public randat  NU le contine (landing 4 linkuri interne, toate /static/; /ghid 208,
    #                          toate ghiduri; /public/termeni 2).
    #   cele 202 de ghiduri    NU le contin.
    #   JS-ul servit azi       3 din 17 apar ca sub-sir, si acelea in COMENTARII sau ca segment al
    #                          unei cai reale (`/tenants/${id}/salariati`).
    #   istoria git            `d205-beneficiari`, `nota-manuala`, `pacht`, `documents/list`,
    #                          `facturi/primita`, `feedback/cabinet`: ZERO commituri, niciodata,
    #                          nicaieri in repo. Iar "pacht" e "pachet" scris gresit - un fragment
    #                          cules dintr-un bundle ar reproduce bundle-ul, nu o eroare de tastare.
    #   logurile nginx         0 cereri catre cele 17 cai, in 40.878 de linii (17-27.08).
    #
    # DECI: mecanismul presupus initial - Googlebot culege fragmente concatenate din app.js - a fost
    # verificat si NU SE SUSTINE pentru cel putin sase din 17. A stat trei saptamani citit ca fapt,
    # iar comentariul asta era singura sursa din repo pentru doua dintre caile pe care le explica.
    # (Clasa R16: proza care descrie codul, falsa de la nastere.)
    #
    # DATELE DE ACCESARE, din Search Console (Costin, 27.08.2026) - ele inchid intrebarea:
    #   ultima accesare cu crawlere, pe toate 17: 30 iul · 27 iul (x4) · 26 iul · 24 iul ·
    #   23 iul (x3) · 13 iul · 4 iul · 15 iun (x2) · 14 iun (x2) · 12 iul.
    #   NICIUNA dupa 17.08. Cea mai recenta e 30 iulie. Deci raportul din Search Console e
    #   REZIDUU: descrie o stare veche, nu una care se produce acum.
    #
    # CE NU SE POATE AFIRMA, si e o limita a inferentei, nu a masuratorii: ca allow-list-ul a OPRIT
    # accesarile. Ultima e din 30 iulie, adica cu SAISPREZECE ZILE inainte de el (15.08). Google
    # incetase deja. Absenta de dupa 17.08 arata ca starea e curata, NU ca reparatia a produs-o.
    # Ce garanteaza reparatia e altceva, si se verifica direct: suprafata e Disallow de-acum incolo.
    #
    # CE RAMANE NECUNOSCUT: de unde le stia Google atunci. Fereastra - iunie/iulie - nu mai exista
    # in loguri (se pastreaza 11 zile), iar Search Console nu pastreaza referrerul pentru accesari
    # atat de vechi. Nu se mai poate masura de nicaieri. Se scrie asa, nu se umple cu o ipoteza:
    # necunoscut, masurat pana aici.
    txt = ("User-agent: *\n"
           "Allow: /$\n"                    # exact landing-ul
           "Allow: /ghid\n"                 # index + /ghid/{slug}
           "Allow: /public/termeni\n"
           "Allow: /static/\n"              # CSS, iconite, manifest (necesare la randare)
           "Disallow: /static/js/\n"        # bundle-ul app (app.js) expune fragmente de rute API -> Googlebot le culege; nu se scaneaza (05.08: 18x404+1x401)
           "Allow: /sitemap\n"             # /sitemap.xml + indexul și fișierele lui (07.10.2026)
           "Allow: /robots.txt\n"
           # [19.10.2026, lotul 9 pct.D2] adresele retrase (410) se lasă accesate: în spatele lui `Disallow: /` Googlebot nu le mai cere,
           # deci nu vede niciodată 410, iar raportul „Nu a fost găsită (404)” a stat neschimbat (17) din 08.08 până la 12.10. Numai calea
           # exactă (`$`) și forma ei cu interogare (`?`, cum le-a cules Google: `/tva?an`); orice altă cale de sub ele rămâne Disallow.
           + "".join("Allow: %s$\nAllow: %s?\n" % (c, c) for c in ADRESE_RETRASE)
           + "Disallow: /\n"                # restul suprafetei (app, /auth, rute API)
           "Sitemap: %s/sitemap-index.xml\n" % _GHID_BAZA)   # [07.10.2026, comanda Costin B] indexul de sitemap-uri
    return Response(content=txt, media_type="text/plain; charset=utf-8")


@app.get("/admin/incident-email")
def admin_incident_email(ctx=Depends(cere_rol("superadmin"))):
    from core import livrare_email
    from fastapi.responses import JSONResponse
    from core import canal_intern
    return JSONResponse({"inceput": livrare_email.incident_activ(), "depasiri": canal_intern.depasiri(), "sigilare_disponibila": livrare_email.sigilare_disponibila()}, headers={"Cache-Control": "no-store"})


@app.get("/admin/versiune")
def admin_versiune(ctx=Depends(cere_rol("superadmin"))):
    """Detector "running == HEAD" (superadmin): commitul cu care a pornit procesul viu (stampilat in memorie la
    startup) vs HEAD de pe disc citit acum. Semnaleaza divergenta; NU reporneste, NU repara (decizia iulie).
    Vizibil in app DOAR pentru superadmin (cere_rol -> 403 pentru orice alt rol). Commitul rulat vine din
    memoria procesului (stampila de la pornire), nu din mtime-uri de fisier."""
    from core import versiune as _versiune
    return _versiune.stare()
