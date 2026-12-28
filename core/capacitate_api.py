"""
core/capacitate_api.py — panou Capacitate pentru patron (admin_firma).
Trei perspective, toate pe cabinet (nu se expune asistentului):
  1. Cabinet  — cat e de facut vs ritm
  2. Pe asistent — incarcare per procesator
  3. Timp — durata medie pe tip (creat_la - inceput_la)

Sursa de timp: declaratii_coada.inceput_la (cuplat la deschiderea ecranului
Declaratii). Pe date putine, mediile sunt orientative -> intoarcem si N (mostre).
"""
import datetime
import psycopg2.extras as _E

from core.tipare_api import eticheta_tip


# stari "in lucru" (nedepuse, nerespinse)
_STARI_ACTIVE = ("la_senior", "ciorna", "in_coada_token")


def _luna_curenta():
    azi = datetime.date.today()
    return azi.year, azi.month, azi.replace(day=1)


def _zile_lucratoare_pana_azi(prima_zi):
    """Cate zile lucratoare (L-V) de la inceputul lunii pana azi inclusiv."""
    azi = datetime.date.today()
    n, d = 0, prima_zi
    while d <= azi:
        if d.weekday() < 5:
            n += 1
        d += datetime.timedelta(days=1)
    return max(n, 1)


def _fmt_durata(secunde):
    if secunde is None:
        return None
    m = int(round(secunde / 60.0))
    if m < 60:
        return "%d min" % m
    h = m // 60
    rm = m % 60
    return "%dh %02dm" % (h, rm) if rm else "%dh" % h


def capacitate(conn, cabinet_id):
    an, luna, prima_zi = _luna_curenta()
    zile_lucr = _zile_lucratoare_pana_azi(prima_zi)
    out = {"ok": True}

    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        # ---------- 1) CABINET ----------
        # [lotul 11, T2 — clasa lui 458 „numerele nu se adună cu rândurile”] PREGĂTIRI (documente), ca rândurile pe asistent de mai jos și
        # ca „de validat” din sinteza zilnică: o factură cu două note de validat e UN document de validat, nu două rânduri de coadă
        from core.coada_api import sql_cheie_pregatire as _cheie, sql_inlocuita
        K = _cheie()
        cur.execute(
            "SELECT "
            "  COUNT(DISTINCT " + K + ") FILTER (WHERE stare = ANY(%(active)s)) AS in_lucru, "
            "  COUNT(DISTINCT " + K + ") FILTER (WHERE stare = 'la_senior') AS de_validat, "
            "  COUNT(DISTINCT " + K + ") FILTER (WHERE depus_la >= %(p)s) AS depuse_luna "
            "  FROM public.declaratii_coada "
            " WHERE cabinet_id = %(c)s",
            {"active": list(_STARI_ACTIVE), "p": prima_zi, "c": cabinet_id})
        r = cur.fetchone()
        in_lucru = int(r["in_lucru"])
        depuse_luna = int(r["depuse_luna"])
        ritm = round(depuse_luna / zile_lucr, 1)  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
        out["cabinet"] = {
            "in_lucru": in_lucru,
            "de_validat": int(r["de_validat"]),
            "depuse_luna": depuse_luna,
            "ritm_pe_zi": ritm,
            "zile_lucratoare": zile_lucr,
        }

        # ---------- 2) PE ASISTENT ----------
        # procesatori = useri activi cu cel putin o competenta
        cur.execute(
            "SELECT id, prenume, nume, poate_pregati, poate_valida, poate_depune "
            "  FROM public.users "
            " WHERE accounting_firm_id = %s AND activ = true AND NOT este_ai "   # [17.5-Z6, AC927 C6] AI separat de oameni
            "   AND (poate_pregati OR poate_valida OR poate_depune) "
            " ORDER BY prenume, nume", (cabinet_id,))
        procesatori = cur.fetchall()

        # firme atribuite prin user_tenants -- DOAR firmele cabinetului curent
        # (tenants.accounting_firm_id = cabinet), exclus rol='client' care are
        # rand in user_tenants doar pentru acces portal (nu firma atribuita).
        # Query SEPARAT, agregat pe user_tenants -> NU atinge declaratii_coada,
        # deci metricile de debit NU se dubleaza (many-to-many izolat).
        cur.execute(
            "SELECT ut.user_id, COUNT(*) AS firme_atribuite "
            "  FROM public.user_tenants ut "
            "  JOIN public.tenants t ON t.id = ut.tenant_id "
            "  JOIN public.users   u ON u.id = ut.user_id "
            " WHERE t.accounting_firm_id = %(c)s "
            "   AND t.activ = true "
            "   AND u.rol <> 'client' "
            " GROUP BY ut.user_id",
            {"c": cabinet_id})
        firme_map = {row["user_id"]: int(row["firme_atribuite"])
                     for row in cur.fetchall()}

        asistenti = []
        for p in procesatori:
            uid = p["id"]
            # [lotul 07.10 pct.4] PREGĂTIRI, nu rânduri: o retrimitere după respingere nu e o pregătire nouă
            # (`coada_api.sql_cheie_pregatire`); „pregătite luna asta” = pregătiri ÎNCEPUTE în lună.
            # [lotul 11, 458] respinsă = de om: înlocuirea la „Generează din nou” nu e o respingere (`coada_api.sql_inlocuita`)
            cur.execute(
                "WITH p AS (SELECT " + _cheie("d") + " AS cheie, MIN(creat_la) AS creat_la, "
                "  bool_or(respins_la IS NOT NULL AND NOT " + sql_inlocuita("d") + ") AS respinsa, "
                "  bool_or(stare = ANY(%(active)s)) AS activa, "
                "  MAX(depus_la) AS depus_la FROM public.declaratii_coada d "
                "  WHERE cabinet_id = %(c)s AND creat_de_id = %(u)s GROUP BY 1) "
                "SELECT "
                "  COUNT(*) FILTER (WHERE activa) AS in_lucru, "
                "  COUNT(*) FILTER (WHERE creat_la >= %(p)s) AS pregatite_luna, "
                "  COUNT(*) FILTER (WHERE depus_la >= %(p)s) AS depuse_luna, "
                "  COUNT(*) FILTER (WHERE creat_la >= %(p)s AND respinsa) AS respinse_luna "
                "  FROM p",
                {"active": list(_STARI_ACTIVE), "p": prima_zi,
                 "c": cabinet_id, "u": uid})
            s = cur.fetchone()
            pregatite = int(s["pregatite_luna"])
            respinse = int(s["respinse_luna"])
            acceptate = pregatite - respinse
            pct = int(round(100.0 * acceptate / pregatite)) if pregatite else None

            nume_complet = ((p["prenume"] or "") + " " + (p["nume"] or "")).strip() or "—"
            asistenti.append({
                "id": uid,
                "nume": nume_complet,
                "in_lucru": int(s["in_lucru"]),
                "pregatite_luna": pregatite,
                "depuse_luna": int(s["depuse_luna"]),
                "pct_acceptate": pct,
                "firme_atribuite": firme_map.get(uid, 0),
                "poate_valida": p["poate_valida"],
            })
        out["asistenti"] = asistenti
        # [17.5-Z6, AC927 C6] asistentul AI, cu codul lui, separat de încărcarea oamenilor (distribuția muncii e numai între oameni)
        from core import asistent_ai as _ai
        a = _ai.actorul(cur, cabinet_id)
        if a:
            cur.execute("SELECT count(*) FILTER (WHERE stare IN ('asteapta', 'in_zbor')) AS in_lucru, "
                        "count(*) FILTER (WHERE stare = 'pregatita' AND pregatita_la >= %s) AS pregatite_luna, "
                        "count(*) FILTER (WHERE stare = 'la_om') AS la_om FROM public.ai_lucrari WHERE cabinet_id = %s", (prima_zi, cabinet_id))
            r = cur.fetchone()
            out["asistent_ai"] = {"nume": a["nume"], "activ": a["activ"], "in_lucru": int(r["in_lucru"]),
                                  "pregatite_luna": int(r["pregatite_luna"]), "la_om": int(r["la_om"])}
        else:
            out["asistent_ai"] = None

        # ---------- 3) TIMP pe tip ----------
        cur.execute(
            "SELECT tip, "
            "  AVG(EXTRACT(EPOCH FROM (creat_la - inceput_la))) AS sec_mediu, "
            "  COUNT(*) AS n "
            "  FROM public.declaratii_coada "
            " WHERE cabinet_id = %s "
            "   AND inceput_la IS NOT NULL AND creat_la IS NOT NULL "
            "   AND creat_la > inceput_la "
            " GROUP BY tip ORDER BY tip", (cabinet_id,))
        timp = []
        total_n = 0
        for t in cur.fetchall():
            n = int(t["n"])
            total_n += n
            timp.append({
                "tip": t["tip"],
                "eticheta": eticheta_tip(t["tip"]),   # [694] „nota” e „Note contabile”, nu „NOTA” (aceeași regulă ca Tipare)
                "durata_medie": _fmt_durata(float(t["sec_mediu"]) if t["sec_mediu"] else None),
                "n": n,
            })
        out["timp"] = {"pe_tip": timp, "total_mostre": total_n}

    return out
