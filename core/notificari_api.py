"""
core/notificari_api.py — notificari in-app (clopotel).
O notificare = un eveniment adresat unui user (user_id), cu tip, text, link optional.
Faza 1: in-app. [17.10.2026, lotul 7] Faza 2: fiecare notificare noua pleaca si pe canalul ales de om (email implicit sau WhatsApp),
dupa commit — `core/notificari.py` (eticheta tipului + linkul, fara textul notificarii).
"""
import psycopg2.extras as _E


def adauga(conn, user_id, tip, text, link=None):
    """Scrie o notificare pentru un user. user_id None -> ignora (defensiv)."""
    if not user_id:
        return {"ok": False, "cod": "FARA_DESTINATAR"}
    with conn.cursor() as cur:
        cur.execute(
            # [17.10.2026, lotul 7 pct.2.1] `de_livrat`: după commit, notificarea pleacă și pe canalul omului (email implicit sau
            # WhatsApp) — `core/notificari.py`, cutia de ieșire
            # [17.5-Z6, AC927 C1] asistentul AI nu are canal de notificări: nici direct, nici în lot (`adauga_multi`)
            "INSERT INTO public.notificari (user_id, tip, text, link, de_livrat) "
            "SELECT %s,%s,%s,%s,true WHERE NOT EXISTS (SELECT 1 FROM public.users WHERE id = %s AND este_ai) RETURNING id",
            (int(user_id), tip, text, link, int(user_id)))
        r = cur.fetchone()
        if r is None:
            return {"ok": False, "cod": "ASISTENT_AI"}
        nid = r[0]
    return {"ok": True, "id": nid}


def adauga_multi(conn, user_ids, tip, text, link=None):
    """Aceeasi notificare pentru mai multi useri (ex: toti validatorii)."""
    n = 0
    for uid in (user_ids or []):
        if uid and adauga(conn, uid, tip, text, link).get("ok"):
            n += 1
    return {"ok": True, "trimise": n}


def validatorii_cabinetului(conn, cabinet_id, exclude_id=None):
    """Id-urile validatorilor activi (poate_valida), optional fara unul (pregatitorul).

    [po_efectiv_v1] Delegat la core.coada_api.validatori_activi: destinatarii notificarii de
    validare sunt EXACT multimea pe care se calculeaza aplicabilitatea patru-ochi. Doua interogari
    separate puteau diverge - s-ar fi notificat cine nu poate aproba, sau invers."""
    from core.coada_api import validatori_activi as _va
    return _va(conn, cabinet_id, exclude_id=exclude_id)


def lista(conn, user_id, doar_necitite=False, limita=50):
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cond = "user_id = %s"
        val = [int(user_id)]
        if doar_necitite:
            cond += " AND citit = false"
        cur.execute(
            "SELECT id, tip, text, link, citit, creat_la, rezolvata "
            "  FROM public.notificari WHERE " + cond +
            " ORDER BY creat_la DESC LIMIT %s", val + [int(limita)])
        out = []
        for r in cur.fetchall():
            out.append({
                "id": r["id"], "tip": r["tip"], "text": r["text"],
                "link": r["link"], "citit": r["citit"],
                # [retest 07.10 seara, S4] validat / respins / inlocuit: elementul și-a schimbat starea, nu mai cere nimic
                "rezolvata": r["rezolvata"],
                "cand": r["creat_la"].isoformat(),
            })
    return {"ok": True, "notificari": out}


def contor(conn, user_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM public.notificari WHERE user_id = %s AND citit = false AND rezolvata IS NULL",
            (int(user_id),))
        n = cur.fetchone()[0]
    return {"ok": True, "necitite": int(n)}


def marcheaza_citit(conn, user_id, notif_id=None):
    """Marcheaza una (notif_id) sau toate notificarile userului ca citite."""
    with conn.cursor() as cur:
        if notif_id is not None:
            cur.execute(
                "UPDATE public.notificari SET citit = true "
                " WHERE id = %s AND user_id = %s", (int(notif_id), int(user_id)))
        else:
            cur.execute(
                "UPDATE public.notificari SET citit = true "
                " WHERE user_id = %s AND citit = false", (int(user_id),))
    return {"ok": True}

def sumar(conn, user_id):  # [p63_notif_sumar]
    """Necitite grupate pe tip, pentru sumarul de la login."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT tip, COUNT(*) FROM public.notificari "
            " WHERE user_id = %s AND citit = false AND rezolvata IS NULL GROUP BY tip",
            (int(user_id),))
        pe_tip = [{"tip": r[0], "n": int(r[1])} for r in cur.fetchall()]
    total = sum(x["n"] for x in pe_tip)
    return {"ok": True, "necitite": total, "pe_tip": pe_tip}


def rezolva_nota_inlocuita(conn, schema, nota_id):
    """[retest 07.10 seara, S4] Nota respinsă a fost ÎNLOCUITĂ (recontabilizare, NIR refăcut): notificarea „a fost respinsă” a
    celui care a pregătit-o (legătura `jurnal:<firmă>:<notă>[:an:lună]`) nu mai cere nimic -> `inlocuit`. `schema` gol = schema
    curentă a conexiunii."""
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM public.tenants WHERE schema_name = COALESCE(NULLIF(%s, ''), current_schema())",
                    (str(schema or "").strip('"'),))
        t = cur.fetchone()
        if not t:
            return 0
        cheie = "jurnal:%d:%d" % (int(t[0]), int(nota_id))
        cur.execute("UPDATE public.notificari SET rezolvata = 'inlocuit', rezolvata_la = now() "
                    "WHERE tip = 'respinsa' AND rezolvata IS NULL AND (link = %s OR link LIKE %s)", (cheie, cheie + ":%"))
        return cur.rowcount

