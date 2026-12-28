# -*- coding: utf-8 -*-
"""core/asistent_ai_job.py — [17.5-Z6, AC927 C4, C6, C7] pasul periodic al asistentului AI (la 5 minute, supravegheat: `cron.DE_PROGRAMAT`,
programarea pregătită în docs/dovezi/17_5_Z6/crontab_asistent_ai.txt, de instalat după publicare).

Fiecare pas în tranzacțiile lui; căderea unuia nu-i oprește pe ceilalți. Reluat ori pornit târziu, nu dublează nimic (lucrarea, unitatea și
rezervarea sunt unice în bază):
  1. sosirile: documentele noi ale firmelor alocate (bon, chitanță, linie de extras, factură primită) primesc lucrarea «peste noapte»;
  2. «imediat»: lucrările cerute imediat pleacă pe calea rapidă;
  3. lotul de noapte: lucrările «peste noapte» în așteptare pleacă într-un lot; rezultatele loturilor se citesc și se finalizează;
  4. 05:00 în dimineața scadenței (și după un restart ori o întârziere a jobului): lucrările încă nepregătite trec O DATĂ pe calea rapidă;
     întârzierea se consemnează, costul e al platformei (nivelul comercial rămâne «peste noapte»);
  5. termenul depășit: lucrarea trece la om, cu întârzierea arătată; rezervările abandonate se închid."""
import datetime

from core import asistent_ai as AI


def _acum(acum=None):
    return acum or datetime.datetime.now(datetime.timezone.utc)


#: câte documente noi ale unei firme primesc lucrare la un pas (restul, la pasul următor)
SOSIRI_PER_FIRMA = 200


def sosiri(conn, acum=None, limita=SOSIRI_PER_FIRMA):
    """Documentele sosite după alocare, pe firmele alocate și cu acord aplicabil."""
    n = 0
    with AI._cur(conn) as cur:
        cur.execute("SELECT a.cabinet_id, a.user_id, ut.tenant_id, ut.creat_la, t.schema_name FROM public.ai_actori a JOIN public.users u ON u.id = a.user_id "
                    "AND u.activ AND u.este_ai JOIN public.user_tenants ut ON ut.user_id = a.user_id JOIN public.tenants t ON t.id = ut.tenant_id AND t.activ")
        firme = cur.fetchall()
    for f in firme:
        with AI._cur(conn) as cur:
            if AI.acord_aplicabil(cur, f["cabinet_id"], f["tenant_id"]) is None:
                continue
            s = '"%s".' % f["schema_name"].replace('"', "")
            cur.execute("SELECT 'bon' AS tip, id FROM " + s + "bonuri WHERE coalesce(tip, 'bon') = 'bon' AND status = 'de_verificat' AND inregistrare_id IS NULL "
                        "AND creat_la >= %s UNION ALL SELECT 'chitanta', id FROM " + s + "bonuri WHERE tip = 'chitanta' AND status = 'de_verificat' "
                        "AND casa_operatiune_id IS NULL AND creat_la >= %s UNION ALL SELECT 'extras_linie', id FROM " + s + "extras_linii WHERE status = 'nou' "
                        "AND creat_la >= %s UNION ALL SELECT 'factura_primita', e.factura_id FROM " + s + "efactura_primite e WHERE e.factura_id IS NOT NULL "
                        "AND e.status = 'descarcata' AND e.importat_la >= %s LIMIT %s", (f["creat_la"],) * 4 + (limita,))
            docs = cur.fetchall()
        for d in docs:
            cur2 = conn.cursor()
            cur2.execute("SAVEPOINT ai_sosire")
            try:
                AI.primeste(conn, f["cabinet_id"], f["tenant_id"], d["tip"], d["id"], "noapte", acum=acum)
                cur2.execute("RELEASE SAVEPOINT ai_sosire")
                n += 1
            except Exception:   # noqa: BLE001 — un document care nu se poate primi rămâne echipei; ceilalți continuă
                cur2.execute("ROLLBACK TO SAVEPOINT ai_sosire")
    return n


def de_trimis_imediat(conn):
    with AI._cur(conn) as cur:
        cur.execute("SELECT id FROM public.ai_lucrari WHERE nivel = 'imediat' AND stare = 'asteapta' ORDER BY primita_la, id")
        return [r["id"] for r in cur.fetchall()]


def trimite_lotul(conn_factory, ad, acum=None):
    """Lotul de noapte: fiecare element autorizat la expediere (acordul, actorul, plafonul), apoi un singur lot cu cele autorizate. Elementele
    refuzate ies din lot (lotul eligibil se reconstruiește); zero elemente = niciun lot."""
    with conn_factory() as conn, AI._cur(conn) as cur:
        cur.execute("SELECT id FROM public.ai_lucrari WHERE nivel = 'noapte' AND stare = 'asteapta' ORDER BY termen, id LIMIT 1000")
        ids = [r["id"] for r in cur.fetchall()]
    cereri = []
    for lid in ids:
        with conn_factory() as conn:
            e = AI.expediaza(conn, lid, "lot", acum)
            conn.commit()
        if "cerere" in e:
            cereri.append(dict(e["cerere"], lucrare_id=lid, generatie=e["generatie"]))
    if not cereri:
        return None
    lot_id = ad.creeaza_lot([{"id_cerere": c["id_cerere"], "tip": c["tip"], "date": c["date"]} for c in cereri])
    with conn_factory() as conn, conn.cursor() as cur:
        cur.execute("UPDATE public.ai_lucrari SET lot_id = %s WHERE id = ANY(%s) AND stare = 'in_zbor'", (lot_id, [c["lucrare_id"] for c in cereri]))
        conn.commit()
    return lot_id


def citeste_loturile(conn_factory, ad, acum=None):
    """Rezultatele loturilor (și ale celor parțiale): fiecare se măsoară (AC928) și concurează la finalizare cu calea rapidă."""
    n = 0
    with conn_factory() as conn, AI._cur(conn) as cur:
        cur.execute("SELECT DISTINCT lot_id FROM public.ai_lucrari WHERE lot_id IS NOT NULL AND stare = 'in_zbor'")
        loturi = [r["lot_id"] for r in cur.fetchall()]
    for lot_id in loturi:
        rezultate = ad.rezultate_lot(lot_id)
        with conn_factory() as conn, AI._cur(conn) as cur:
            cur.execute("SELECT l.*, s.tip FROM public.ai_lucrari l JOIN public.ai_surse s ON s.id = l.sursa_id WHERE l.lot_id = %s", (lot_id,))
            lucrari = cur.fetchall()
        for l in lucrari:
            opac = AI.hashlib.sha256(("ai-lucrare:%s:%s" % (l["id"], l["generatie"])).encode()).hexdigest()[:24]
            r = rezultate.get(opac)
            if r is None:
                continue
            with conn_factory() as conn:
                AI.masoara(conn, r, l, "lot")
                AI.finalizeaza(conn, l["id"], l["generatie"], r, "lot", acum)
                conn.commit()
            n += 1
    return n


def de_rapid_la_cinci(conn, acum=None):
    """Lucrările «peste noapte» cu scadența azi, încă nepregătite, după ora căii rapide (05:00 implicit): o singură dată fiecare (`rapid_la`)."""
    acum = _acum(acum)
    local = acum.astimezone(AI.FUS)
    with AI._cur(conn) as cur:
        _prag, _scad, rapid = AI.setari(cur)
        if local.time() < rapid:
            return []
        cur.execute("SELECT id FROM public.ai_lucrari WHERE nivel = 'noapte' AND stare = ANY(%s) AND rapid_la IS NULL "
                    "AND (termen AT TIME ZONE 'Europe/Bucharest')::date <= %s AND termen > %s ORDER BY termen, id",
                    (list(AI.STARI_IN_LUCRU), local.date(), acum))
        ids = [r["id"] for r in cur.fetchall()]
        if ids:
            cur.execute("UPDATE public.ai_lucrari SET intarziata = true WHERE id = ANY(%s)", (ids,))
    return ids


def termene_depasite(conn, acum=None):
    """Termenul trecut fără ciornă: lucrarea trece la om (o singură dată), cu întârzierea; rezervarea se eliberează."""
    acum = _acum(acum)
    n = 0
    with AI._cur(conn) as cur:
        cur.execute("SELECT id FROM public.ai_lucrari WHERE stare = ANY(%s) AND termen <= %s FOR UPDATE", (list(AI.STARI_IN_LUCRU), acum))
        for r in cur.fetchall():
            l = AI._lucrare(cur, r["id"], blocheaza=True)
            AI._la_om(cur, l, "Termenul promis a trecut fără ciornă: documentul rămâne echipei.")
            cur.execute("UPDATE public.ai_lucrari SET intarziata = true WHERE id = %s", (r["id"],))
            n += 1
        cur.execute("UPDATE public.ai_rezervari SET stare = 'eliberata', inchisa_la = now() WHERE stare = 'activa' AND expira_la <= %s", (acum,))
    return n


def preluate_de_om(conn):
    """C5: o lucrare lăsată omului se închide singură când omul a pregătit documentul pe drumul obișnuit (contare, potrivire, notă)."""
    n = 0
    with AI._cur(conn) as cur:
        cur.execute("SELECT id FROM public.ai_lucrari WHERE stare = 'la_om' ORDER BY id")
        for r in cur.fetchall():
            l = AI._lucrare(cur, r["id"], blocheaza=True)
            if l["stare"] == "la_om" and AI._preluata(cur, l):
                AI._inchide_preluata(cur, l)
                n += 1
    return n


def ruleaza(acum=None, ad=None):
    from core import asistent_ai_furnizor as AF, db, observare
    ad, iese = ad or AF.adaptor(), {}

    def pas(nume, fn):
        try:
            iese[nume] = fn()
        except Exception as e:  # noqa: BLE001 — se semnalează; pașii ceilalți continuă
            iese[nume] = "eroare: %s" % e
            observare.esec_secundar("asistent AI, %s" % nume, e)

    def _sosiri():
        with db.get_conn() as conn:
            n = sosiri(conn, acum)
            conn.commit()
            return n

    def _imediat():
        with db.get_conn() as conn:
            ids = de_trimis_imediat(conn)
        return [AI.pregateste(i, "rapid", ad, acum)["stare"] for i in ids]

    def _rapid():
        with db.get_conn() as conn:
            ids = de_rapid_la_cinci(conn, acum)
            conn.commit()
        return [AI.pregateste(i, "rapid", ad, acum)["stare"] for i in ids]

    def _termene():
        with db.get_conn() as conn:
            n = termene_depasite(conn, acum)
            conn.commit()
            return n

    def _preluate():
        with db.get_conn() as conn:
            n = preluate_de_om(conn)
            conn.commit()
            return n

    for nume, fn in (("sosirile", _sosiri), ("documentele preluate de om", _preluate), ("cererile imediate", _imediat), ("citirea loturilor", lambda: citeste_loturile(db.get_conn, ad, acum)),
                     ("calea rapidă de la 05:00", _rapid), ("lotul de noapte", lambda: trimite_lotul(db.get_conn, ad, acum)),
                     ("termenele depășite", _termene)):
        pas(nume, fn)
    return iese


def _main():
    from core import db
    db.init_pool()
    print(datetime.datetime.now().isoformat(), "asistent AI:", ruleaza())


if __name__ == "__main__":
    from core import cron
    cron.ruleaza("asistent_ai_job", _main)
