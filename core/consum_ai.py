"""Consumul răspunsurilor Messages, la prețul standard în USD per milion de tokeni.
Lista furnizorului: https://platform.claude.com/docs/en/about-claude/pricing
"""
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid4, uuid5

from psycopg2.extras import Json, RealDictCursor
from core import db

log = logging.getLogger(__name__)

CITIT = date(2026, 12, 23)
CATEGORII = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_5m", "cache_1h")
TARIFE = {
    "claude-sonnet-4-6": dict(zip(CATEGORII, ("3", "15", "0.30", "3.75", "6"))),
    "claude-haiku-4-5-20251001": dict(zip(CATEGORII, ("1", "5", "0.10", "1.25", "2"))),
}
_context = ContextVar("consum_ai", default=(None, None, "platforma"))


@contextmanager
def lucrare(firma, operatie, referinta=None, *, document=None):
    doc = document
    if doc is None:
        doc = uuid5(NAMESPACE_URL, f"iconta/{firma}/{operatie}/{referinta}") if referinta is not None else uuid4()
    token = _context.set((firma, str(doc), operatie))
    try:
        yield
    finally:
        _context.reset(token)


def categorii(usage):
    def citeste(nume):
        return getattr(usage, nume, None)
    if usage is None:
        return {}
    valori = {k: citeste(k) for k in CATEGORII[:3]}
    cache = getattr(usage, "cache_creation", None)
    total = citeste("cache_creation_input_tokens") or 0
    cinci = getattr(cache, "ephemeral_5m_input_tokens", 0) or 0
    ora = getattr(cache, "ephemeral_1h_input_tokens", 0) or 0
    valori.update(cache_5m=cinci, cache_1h=ora)
    if total != cinci + ora:
        valori["cache_fara_durata"] = total - cinci - ora
    return {k: v for k, v in valori.items() if v is not None}


def cost(tokeni, tarife):
    if not tarife or not {"input_tokens", "output_tokens"} <= tokeni.keys():
        return None
    if any(v < 0 or k not in tarife for k, v in tokeni.items() if v):
        return None
    return sum((Decimal(tarife[k]) * v for k, v in tokeni.items() if v), Decimal(0)) / 1_000_000


def scrie(conn, resp, firma, document, operatie):
    model = str(resp.model)
    tokeni = categorii(getattr(resp, "usage", None))
    tarife = TARIFE.get(model)
    if getattr(getattr(resp, "usage", None), "service_tier", None) not in (None, "standard"):
        tarife = None
    with conn.cursor() as c:
        if isinstance(firma, str):
            c.execute("SELECT id FROM public.tenants WHERE schema_name=%s", (firma,))
            rand = c.fetchone()
            if not rand:
                raise ValueError("Firma operației AI nu mai este în portofoliu.")
            firma = rand[0]
        c.execute("""INSERT INTO public.consum_ai(apel,tenant_id,document,operatie,model,tokeni,tarife,tarif_din,usd)
                     VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(apel) DO NOTHING""",
                  (resp.id, firma, document, operatie, model, Json(tokeni), Json(tarife) if tarife else None,
                   CITIT if tarife else None, cost(tokeni, tarife)))


def inregistreaza(resp):
    """Evidența consumului nu oprește lucrarea: apelul e deja făcut și plătit, deci o eroare de scriere se consemnează, iar răspunsul rămâne valabil."""
    try:
        with db.get_conn() as conexiune:
            scrie(conexiune, resp, *_context.get())
    except Exception as e:  # noqa: BLE001
        log.error("Consumul AI nu s-a înregistrat (%s, apel %s): %s", _context.get()[2], getattr(resp, "id", "?"), type(e).__name__)


def raport(conn, firme, an, luna, detaliat=False):
    """Filtru comun pe firme autorizate. Luna contabilă e ora Bucureștiului."""
    start = date(an, luna, 1)
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        grup = ",a.operatie" if detaliat else ""
        c.execute(f"""SELECT a.tenant_id AS firma,
                         CASE WHEN a.tenant_id=ANY(%s) THEN t.nume
                              WHEN a.tenant_id IS NOT NULL THEN 'Firma #' || a.tenant_id END AS nume {grup}, count(*) AS apeluri, count(DISTINCT a.document) AS documente,
                         CASE WHEN count(*)=count(a.usd) THEN sum(a.usd)::text END AS usd
                      FROM public.consum_ai a LEFT JOIN public.tenants t ON t.id=a.tenant_id
                      WHERE (a.tenant_id=ANY(%s) OR %s)
                        AND a.moment >= (%s::timestamp AT TIME ZONE 'Europe/Bucharest')
                        AND a.moment < ((%s::date + interval '1 month') AT TIME ZONE 'Europe/Bucharest')
                      GROUP BY a.tenant_id,t.nume {grup} ORDER BY t.nume {grup}""",
                  (firme, firme, detaliat, start, start))
        return c.fetchall()
