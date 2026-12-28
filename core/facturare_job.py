# -*- coding: utf-8 -*-
"""core/facturare_job.py — pasul zilnic al abonamentelor. [17.5-Z25, AC1031, AC1048] Pregătește facturile lunii (nu emite), citește încasările din extrasul
firmei emitente și anunță scadențele și sfârșitul gratuităților. Reluat în aceeași zi sau pornit mai târziu, nu dublează nimic."""
import datetime

from core import abonament as A
from core import facturare_cabinete as F
from core.common import cate


def sefii(cur, cabinet_id):
    cur.execute("SELECT id FROM public.users WHERE accounting_firm_id = %s AND rol = 'admin_firma' AND activ ORDER BY id", (cabinet_id,))
    return [r[0] if not isinstance(r, dict) else r["id"] for r in cur.fetchall()]


def anunta(conn, cabinet_id, tip, text, link="deschide:abonament"):
    """Clopoțel; de acolo pleacă pe canalul ales de fiecare (email sau WhatsApp). În tranzacția apelantului."""
    from core import notificari_api
    with conn.cursor() as cur:
        uids = sefii(cur, cabinet_id)
    return notificari_api.adauga_multi(conn, uids, tip, text, link)


def plati_din_extras(conn, tenant_id, schema):
    """Încasările în lei din extrasul firmei emitente, fiecare linie o dată (cheia: firma + linia)."""
    with conn.cursor() as cur:
        cur.execute("""SELECT e.id, e.data, e.suma, e.descriere FROM "%s".extras_linii e
                       WHERE e.tip = 'incasare' AND NOT coalesce(e.valuta, false) AND e.status <> 'ignorat' AND e.suma > 0
                         AND e.data >= (SELECT min(emisa_la)::date FROM public.facturi_cabinet WHERE stare = 'emisa')
                         AND NOT EXISTS (SELECT 1 FROM public.plati_cabinet p WHERE p.tenant_id = %%s AND p.extras_linie_id = e.id)
                       ORDER BY e.data, e.id""" % schema.replace('"', ""), (tenant_id,))
        linii = cur.fetchall()
    return [F.inregistreaza_plata(conn, tenant_id, i, data, suma, None, descriere) for i, data, suma, descriere in linii]


def text_neplata(m):
    from core.pdf_util import bani, data_ro
    cand = "este scadentă azi" if m["prag"] == 0 else "a depășit scadența din %s" % data_ro(m["scadenta"].isoformat())
    return "Factura de abonament %s %s. Rest de plată: %s. Datele pentru plată sunt în Setări cont › Abonament." % (m["document"], cand, bani(m["rest"], "lei"))


def text_gratuitate(g):
    from core.pdf_util import data_ro
    return "Gratuitatea abonamentului iConta.eu se încheie pe %s. Prima factură se emite pe %s." % (
        data_ro(g["pana_la"].isoformat()), data_ro(g["prima_factura"].isoformat()))


def ruleaza(azi=None):
    """Fiecare pas în tranzacția lui: căderea unuia nu-i oprește pe ceilalți și ajunge la operator."""
    from core import db, facturare_emitere, observare
    from core.common import azi_ro
    azi, iese = azi or azi_ro(), {}

    def pas(nume, fn):
        try:
            iese[nume] = fn()
        except Exception as e:  # noqa: BLE001 — se semnalează; pașii ceilalți continuă
            iese[nume] = "eroare: %s" % e
            observare.esec_secundar("abonamente, %s" % nume, e)

    def pregatire():
        with db.get_conn() as conn:
            return F.pregateste(conn, A.prima_zi(azi))

    def plati():
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM public.facturi_cabinet WHERE stare = 'emisa' LIMIT 1")
            if not cur.fetchone():
                return 0
            tid, schema = facturare_emitere.firma_emitenta(cur)
            return len(plati_din_extras(conn, tid, schema))

    def neplata():
        with db.get_conn() as conn:
            m = F.mesaje_neplata(conn, azi)
            for x in m:
                anunta(conn, x["cabinet_id"], "factura_abonament", text_neplata(x))
            return len(m)

    def gratuitati():
        with db.get_conn() as conn:
            g = F.anunturi_gratuitate(conn, azi)
            for x in g:
                anunta(conn, x["cabinet_id"], "factura_abonament", text_gratuitate(x))
            return len(g)

    def adrese():
        with db.get_conn() as conn:
            return anunta_adrese_respinse(conn)

    for nume, fn in (("adresele respinse", adrese), ("pregătirea facturilor", pregatire), ("citirea plăților", plati), ("mesajele de scadență", neplata), ("sfârșitul gratuităților", gratuitati)):
        pas(nume, fn)
    return iese


def anunta_adrese_respinse(conn):
    """[AC1031 B.8] Emailul de facturare respins: șeful de cabinet află în aplicație, o dată pentru fiecare respingere."""
    from core import facturare_emitere as EM
    n = 0
    with conn.cursor() as cur:
        cur.execute("SELECT a.cabinet_id, a.email_facturi FROM public.abonament_cabinet a JOIN public.accounting_firms c ON c.id = a.cabinet_id WHERE NOT c.de_test")
        for cab, email in cur.fetchall():
            for adresa, (stare, moment) in EM.stari_email(cur, cab, EM.destinatari(cur, cab, email)).items():
                if stare != "refuz_destinatar":
                    continue
                text = "Emailul de facturare către %s a fost respins. Verifică adresa sau adaugă alta în Setări cont › Abonament." % adresa
                cur.execute("SELECT 1 FROM public.notificari n JOIN public.users u ON u.id = n.user_id WHERE n.tip = 'date_facturare' AND n.text = %s "
                            "AND u.accounting_firm_id = %s AND n.creat_la >= %s LIMIT 1", (text, cab, moment))
                if not cur.fetchone():
                    anunta(conn, cab, "date_facturare", text)
                    n += 1
    return n


def anunta_limita(conn, tenant_id):
    """La documentul cu numărul 30 al firmei, un singur anunț pe lună pentru șeful de cabinet. Clientul din portal nu vede prețuri."""
    from core.pdf_util import bani
    with conn.cursor() as cur:
        cur.execute("""SELECT t.accounting_firm_id, t.nume, date_trunc('month', now() AT TIME ZONE %s)::date,
                              (SELECT count(DISTINCT c.document) FROM public.consum_ai c WHERE c.tenant_id = t.id AND c.operatie = ANY(%s)
                                AND c.moment >= (date_trunc('month', now() AT TIME ZONE %s) AT TIME ZONE %s))
                       FROM public.tenants t WHERE t.id = %s""", (F.FUS, list(F.OPERATII_NUMARATE), F.FUS, F.FUS, tenant_id))
        r = cur.fetchone()
        if not r or r[3] < A.DOCUMENTE_INCLUSE:
            return False
        cabinet, nume, luna, _n = r
        text = "%s: cele %s în luna %02d.%d s-au folosit. Următoarele costă %s bucata." % (   # [17.5-Z25, C507] forma după număr, în cate
            nume, cate(A.DOCUMENTE_INCLUSE, "document inclus", "documente incluse"), luna.month, luna.year, bani(A.PRET_DOCUMENT, "lei"))
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('limita_documente'), %s)", (tenant_id,))
        cur.execute("SELECT 1 FROM public.notificari n JOIN public.users u ON u.id = n.user_id "
                    "WHERE n.tip = 'limita_documente' AND n.text = %s AND u.accounting_firm_id = %s LIMIT 1", (text, cabinet))
        if cur.fetchone():
            return False
        g = A.gratuitatea(luna, _gratuitati(conn, cabinet))
    if g and g.documente_gratuite:
        return False
    return bool(anunta(conn, cabinet, "limita_documente", text)["trimise"])


def _gratuitati(conn, cabinet_id):
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        return F.gratuitati(cur, cabinet_id)


def _main():
    from core import db
    db.init_pool()
    print(datetime.datetime.now().isoformat(), "abonamente:", ruleaza())


if __name__ == "__main__":
    from core import cron
    cron.ruleaza("facturare_job", _main)
