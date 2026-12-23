# -*- coding: utf-8 -*-
"""REPOSITORY — profilul firmei din schema ei (`firma_profil`).

[P7 · V1, 13.09.2026] Citirile de aici stăteau în corpul rutelor din `main.py`. Textul canonic
(`PLAN_HARDENING.md:842`) spune că repository-ul e *„singurul care știe SQL și scheme"*, iar ruta nu
conține SQL — deci SQL-ul s-a mutat, nu s-a rescris: aceleași instrucțiuni, aceiași parametri,
aceeași ordine, același `fetchone`/`fetchall`.

FIECARE FUNCȚIE PRIMEȘTE CURSORUL APELANTULUI. Nu deschide conexiuni, nu comite, nu face rollback,
nu construiește `HTTPException` și nu decide niciun cod HTTP. *Așa rămâne întreagă tranzacția pe
care o deține apelantul — contractul P4, care nu se redeschide aici.*
"""
from core.common import tip_decont_lung  # [PIVOT 04.10.2026] forma lungă a periodicității, în jurnalul regimului TVA


def profil_fiscal(cur):
    cur.execute("SELECT tip_firma, tip_decont, platitor_tva, operatiuni_ic, regim_fiscal FROM firma_profil WHERE id = 1")
    return cur.fetchone()


def profil_cautare(cur):
    """Datele care stabilesc ce destinații se pot deschide pe această firmă."""
    cur.execute("SELECT tip_firma, activitate_exceptata_amef FROM firma_profil WHERE id = 1")
    return cur.fetchone()


def email_firma(cur):
    cur.execute("SELECT email FROM firma_profil WHERE id = 1")
    return cur.fetchone()


def seria_chitantei(cur, schema):
    cur.execute(f"SELECT serie_chitanta FROM {schema}.firma_profil LIMIT 1")   # [decizii 07.10 pct.5] fără „CH” din oficiu
    return cur.fetchone()


def caen(cur, schema):
    """[lotul 12, deficiența 473] Codul CAEN principal din Date firmă (None dacă lipsește) — HoReCa sau nu (`core/horeca.py`)."""
    cur.execute(f"SELECT caen FROM {schema}.firma_profil LIMIT 1")
    r = cur.fetchone()
    return (r["caen"] if isinstance(r, dict) else r[0]) if r else None


def amef_si_cont_venit(cur, schema):
    """[D394 Î2] (exceptată de la AMEF, contul de venit implicit) — chitanța de vânzare fără factură."""
    cur.execute(f"SELECT activitate_exceptata_amef, COALESCE(NULLIF(TRIM(cont_venit_implicit), ''), '707') "
                f"FROM {schema}.firma_profil LIMIT 1")
    return cur.fetchone()


def config_woocommerce(cur, schema):
    cur.execute(f"SELECT wc_url, (wc_ck IS NOT NULL AND wc_cs IS NOT NULL) AS are_chei FROM {schema}.firma_profil LIMIT 1")
    return cur.fetchone()


def cui_firma(cur, schema):
    cur.execute(f"SELECT cui FROM {schema}.firma_profil WHERE id = 1")
    return cur.fetchone()


def cui_firma_2(cur, schema):
    cur.execute(f"SELECT cui FROM {schema}.firma_profil WHERE id=1")
    return cur.fetchone()


def cui_firma_3(cur, schema):
    cur.execute(f"SELECT cui FROM {schema}.firma_profil LIMIT 1")
    return cur.fetchone()


def platitor_tva(cur, schema, la_data=None):
    """Înregistrarea firmei în scopuri de TVA: (bool,). [17.5-K59, AC425] Cu `la_data` ('AAAA-LL-ZZ'), perioadele TVA din vectorul fiscal
    decid la acea dată, când există (`vector_fiscal_perioade.acopera_data`); fără ele rămâne valoarea din Date firmă."""
    if la_data:
        from core import vector_fiscal_perioade as _vfp
        la_data_vector = _vfp.acopera_data(cur, schema, "tva", la_data)
        if la_data_vector is not None:
            return (la_data_vector,)
        # [17.5-K60, AC858] fără perioade în vector, data înregistrării în scopuri de TVA din Date firmă (`platitor_tva_anaf_inceput`) decide la
        # data documentului: înaintea ei firma nu e încă plătitoare (CF art. 316: codul de TVA se atribuie de la data înregistrării)
        cur.execute(f"SELECT COALESCE(platitor_tva, true), platitor_tva_anaf_inceput FROM {schema + '.' if schema else ''}firma_profil LIMIT 1")
        r = cur.fetchone()
        if r is not None:
            plat, inceput = (r["coalesce"], r["platitor_tva_anaf_inceput"]) if isinstance(r, dict) else r
            if plat and inceput is not None and str(la_data)[:10] < str(inceput)[:10]:
                return (False,)
            return (bool(plat),)
    cur.execute(f"SELECT COALESCE(platitor_tva, true) FROM {schema}.firma_profil LIMIT 1")
    return cur.fetchone()


def regim_inregistrare(cur, schema):
    """[17.5-Z15, C474 / AC851] Datele brute ale înregistrării în scopuri de TVA din Date firmă, pentru a doua cale D390: (platitor_tva,
    inreg_art317), sau None când firma n-are profil ori profilul n-are coloanele regimului. Nu decide nimic: regula o aplică apelantul."""
    cur.execute("SELECT count(*) FROM pg_attribute WHERE attrelid = to_regclass(%s) AND attname IN ('platitor_tva', 'inreg_art317') "
                "AND NOT attisdropped", ("%s.firma_profil" % schema,))
    r = cur.fetchone()
    if (r[0] if not isinstance(r, dict) else list(r.values())[0]) != 2:
        return None
    cur.execute(f"SELECT platitor_tva, inreg_art317 FROM {schema}.firma_profil WHERE id = 1")
    r = cur.fetchone()
    if r is None:
        return None
    return (r["platitor_tva"], r["inreg_art317"]) if isinstance(r, dict) else (r[0], r[1])


def platitor_tva_2(cur, schema):
    cur.execute(f"SELECT COALESCE(platitor_tva, true) FROM {schema}.firma_profil LIMIT 1")
    return cur.fetchone()


# ── P7 · V2: scrierile, mutate din rute ──────────────────────────────

# [PIVOT DECIZII 04.10.2026] Costin: „Regimul de TVA la «Poate pregăti»: confirmat, cu jurnalizarea fiecărei schimbări
# (utilizator, dată, vechi → nou), ca la bifa C&D.” Câmpurile care schimbă ce declarații de TVA datorează firma și cum.
# Orice scriere a lor după crearea firmei trece prin `jurnalizeaza_regim_tva`, în ACEEAȘI tranzacție (gardat de
# `core/test_jurnal_regim_tva.py`); precompletarea din ANAF de la creare e valoarea inițială, nu o schimbare.
# [lotul 10, deficiența 428] + `tva_la_incasare` (indicatorul „aplică sistemul TVA la încasare azi”, sincronizat din perioade de
# `regim_tva_incasare.sincronizeaza`) — o scriere a lui e o schimbare a regimului de TVA, deci intră sub același gard.
CAMPURI_REGIM_TVA = ("platitor_tva", "tip_decont", "inreg_art317", "tva_la_incasare")
#: [428] câmpurile de jurnal ale regimului care NU sunt coloane ale `firma_profil`: perioadele sistemului TVA la încasare (tabela
#: `tva_incasare_perioade`), jurnalizate ca text („de la 01.03.2026 până la 31.12.2026”), prin aceeași funcție
CAMPURI_REGIM_TVA_JURNAL = CAMPURI_REGIM_TVA + ("tva_incasare_perioade", "tva_incasare_data_optiune")   # [lotul 13, 541] + data notificării


def regim_tva_pentru_schimbare(cur):
    """Valorile curente ale câmpurilor de regim TVA, cu rândul BLOCAT (FOR UPDATE: două salvări simultane nu scriu același
    „vechi”); None dacă firma n-are încă profil."""
    cur.execute("SELECT platitor_tva, tip_decont, inreg_art317, tva_la_incasare FROM firma_profil WHERE id = 1 FOR UPDATE")
    r = cur.fetchone()
    return None if r is None else dict(zip(CAMPURI_REGIM_TVA, list(r.values()) if isinstance(r, dict) else r))


def jurnalizeaza_regim_tva(cur, vechi, nou, user_id):
    """Un rând în `firma_profil_jurnal` pentru fiecare câmp din `nou` care chiar s-a schimbat față de `vechi` (None = firmă
    fără profil: vechiul e gol). Întoarce câte rânduri a scris. Fără utilizator nu se scrie nimic: schimbarea e refuzată."""
    if user_id is None:
        raise ValueError("schimbarea regimului de TVA se jurnalizează cu utilizatorul care o face — lipsește")
    scrise = 0
    for camp in CAMPURI_REGIM_TVA_JURNAL:
        if camp not in nou:
            continue
        v, n = (vechi or {}).get(camp), nou[camp]
        if camp == "tip_decont":
            # periodicitatea în forma lungă: seed-ul vechi „T” și „trimestrial” sunt aceeași alegere — altfel prima
            # salvare ar jurnaliza o schimbare pe care nimeni n-a făcut-o
            v, n = (tip_decont_lung(v) or v or None), (tip_decont_lung(n) or n or None)
        v, n = [None if x is None else (str(x).lower() if isinstance(x, bool) else str(x)) for x in (v, n)]
        if v != n:
            cur.execute("INSERT INTO firma_profil_jurnal (camp, valoare_veche, valoare_noua, user_id) "
                        "VALUES (%s, %s, %s, %s)", (camp, v, n, user_id))
            scrise += 1
    return scrise


def jurnalizeaza_campuri(cur, vechi, nou, user_id):
    """[06.10.2026, comanda Costin §6.4] Un rând în `firma_profil_jurnal` pentru fiecare câmp care diferă între `vechi` și `nou`
    (instantanee text ale Date firmă). Întoarce câte rânduri a scris."""
    scrise = 0
    for camp in nou:
        v, n = (vechi or {}).get(camp), nou[camp]
        if (v or None) != (n or None):
            if user_id is None:
                raise ValueError("schimbarea Date firmă se jurnalizează cu utilizatorul care o face — lipsește")
            cur.execute("INSERT INTO firma_profil_jurnal (camp, valoare_veche, valoare_noua, user_id) "
                        "VALUES (%s, %s, %s, %s)", (camp, v, n, user_id))
            scrise += 1
    return scrise


def jurnal_firma(cur, limita=200, camp=None):
    """[06.10.2026 §6.4] Jurnalul Date firmă, cel mai nou primul, cu cine a schimbat (vizibil cabinetului).
    [lotul 07.10 pct.19] „cine” = numele persoanei (prenume nume), ca în Activitate cabinet; emailul numai dacă numele lipsește.
    [lotul 13, 541] `camp`: numai rândurile unui câmp (ex. perioadele sistemului TVA la încasare, `regim_tva_incasare.istoric_perioade`)."""
    cur.execute("SELECT j.camp, j.valoare_veche, j.valoare_noua, "
                "COALESCE(NULLIF(TRIM(CONCAT_WS(' ', u.prenume, u.nume)), ''), u.email), j.la FROM firma_profil_jurnal j "
                "LEFT JOIN public.users u ON u.id = j.user_id WHERE (%s::text IS NULL OR j.camp = %s) "
                "ORDER BY j.la DESC, j.id DESC LIMIT %s", (camp, camp, limita))
    return [{"camp": r[0], "vechi": r[1], "nou": r[2], "cine": r[3], "la": r[4].isoformat() if r[4] else None}
            for r in cur.fetchall()]


def seteaza_platitor_tva(cur, platitor_tva, user_id):
    vechi = regim_tva_pentru_schimbare(cur)
    if vechi is None:
        return
    cur.execute("UPDATE firma_profil SET platitor_tva = %s WHERE id = 1",
                (platitor_tva,))
    jurnalizeaza_regim_tva(cur, vechi, {"platitor_tva": bool(platitor_tva)}, user_id)


def seteaza_config_woocommerce(cur, schema, wc_url, wc_ck, wc_cs):
    cur.execute(f"""UPDATE {schema}.firma_profil
                        SET wc_url=%s, wc_ck=%s, wc_cs=%s""",
                (wc_url, wc_ck, wc_cs))


def fapte_preluare(cur):
    """[08.10.2026 §6 pct.4] Faptele lunii preluării (`luna_preluare`): luna salvată, data adăugării firmei în iConta, data soldurilor
    de preluare și data celei mai vechi note. Schema = cea din calea conexiunii."""
    cur.execute("""SELECT (SELECT luna_preluare FROM firma_profil WHERE id = 1),
                          (SELECT creat_la FROM public.tenants WHERE schema_name = current_schema()),
                          (SELECT max(data_referinta) FROM solduri_initiale),
                          (SELECT min(data) FROM inregistrari),
                          (SELECT data_infiintare FROM firma_profil WHERE id = 1)""")
    r = cur.fetchone()
    v = list(r.values()) if isinstance(r, dict) else list(r)
    c = v[1]
    return {"salvata": v[0], "creat_la": c.date() if hasattr(c, "date") else c, "data_solduri": v[2], "prima_nota": v[3], "infiintare": v[4]}


def regim_fiscal(cur, schema):
    """[17.5-K59, AC428] Regimul impozitului din Date firmă: 'micro' / 'profit' / '' (necompletat)."""
    cur.execute(f"SELECT COALESCE(lower(btrim(regim_fiscal)), '') FROM {schema}.firma_profil LIMIT 1")
    r = cur.fetchone()
    return r[0] if r else ""


def capital_din_balanta(cur):
    """[17.5-K59, AC797] Soldul creditor al contului 1012 «Capital subscris vărsat» (soldurile preluate + notele validate), pe schema
    poziționată: Decimal sau None dacă contul n-are sold."""
    cur.execute("""SELECT COALESCE((SELECT SUM(sold_creditor - sold_debitor) FROM solduri_initiale WHERE split_part(cont, '.', 1) = '1012'), 0)
                   + COALESCE((SELECT SUM(CASE WHEN split_part(l.cont_credit, '.', 1) = '1012' THEN l.suma ELSE 0 END)
                                    - SUM(CASE WHEN split_part(l.cont_debit, '.', 1) = '1012' THEN l.suma ELSE 0 END)
                               FROM inregistrari_linii l JOIN inregistrari i ON i.id = l.inregistrare_id WHERE i.status = 'validata'), 0)""")
    r = cur.fetchone()
    v = r[0] if r else None
    return v if v else None
