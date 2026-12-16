"""
core/d300_reconciliere.py — A DOUA CALE D300 (gard de continut, 05.08.2026).

DE CE EXISTA: DUK valideaza STRUCTURA, nu semantica. O declaratie cu total GRESIT
dar structural valid trece azi. Golden din exemplu oficial ANAF nu se poate (nu
exista nicio declaratie ANAF completata cu cifre - verificat 05.08). Deci gardul
de continut = recalcul INDEPENDENT al totalurilor, confruntat cu generatorul.

CE FACE: isi trage SINGUR liniile brute de factura (SQL propriu), le agrega SINGUR
pe cote (Sigma(baza)xcota, rotunjire aritmetica ROUND_HALF_UP) si confrunta cu
randurile AUTOMATE ale generatorului (`res.R`): colectat R9/R10/R11 (21/11/9),
deductibil R22/R23 (21/11). O divergenta = EROARE VIZIBILA care numeste AMBELE
valori. Gardul NU alege singur cine are dreptate si NU repara tacit (cerinta Costin
05.08) - blocheaza generarea si cere verificare.

NON-TAUTOLOGIE (probata prin cod - vezi test_d300_reconciliere.test_non_tautologie_*):
acest modul NU importa si NU cheama `calcul_d300`, `_segmente`, `pull` sau `_int`
din `core.d300`. Importa doar Decimal + psycopg2. Cele doua cai NU impart codul de
agregare, deci un bug in agregarea generatorului (factura scapata din suma, cota
pusa in bucketul gresit, semn inversat) apare ca divergenta.

CE PRINDE:  factura pierduta din agregare/pull; cota mutata in bucketul gresit;
            semn inversat; dublare - orice face totalul generatorului sa difere de
            recalculul independent din liniile brute.
            [lotul 11, C76] si componenta automata a rd.34 (R31_2) din notele de
            ajustare a taxei deductibile (635 = 4427 / 4426), recalculata din carte cu
            SQL propriu - pe orice regim, si la TVA la incasare.
CE NU PRINDE (limita declarata, GARZI cat.4 "Iesire catre autoritati"):
  1. Randurile MANUALE (intracom, taxare inversa, ajustari) + orice rand atins prin
     `manual=` -> NEACOPERIT (sarit, nu alarma falsa).
  2. pro_rata si lantul R33->R42 (aritmetica determinista pe care DUK o verifica
     formula cu formula) - doar bazele+TVA pe cote intra aici.
  3. `tva_la_incasare`: exigibilitate pe DECONTARI, nu pe emitere -> NEACOPERIT
     explicit (recalculul pe emitere nu se aplica; nu produce divergenta falsa).
  4. Eroare de INTRARE partajata (ambele cai citesc aceeasi linie gresita a
     contabilului) - raspunderea contabilului (CLAUDE.md §8).
  5. Cota unei facturi FARA linii e dedusa (total/tva) identic de ambele cai -> o
     clasificare gresita acolo nu se prinde.

PRECONDITIE: conn e pozitionat pe schema tenantului (acelasi contract ca
`d300.pull` in calea non-tva_la_incasare, care nu seteaza search_path).
"""

from core.pdf_util import diferenta as _dif   # [Retest 2 pct.2] diferența în cuvinte
from core.d300_randuri import rand_formular as _rand_formular
from core import nomenclator_status_factura as _nsf
from core import facturi as _fc   # [decizia A 02.10] definiția „factură din bon fiscal”
from core import afirmatii as _af  # [P8] necunoasterea isi poarta domeniul
from decimal import Decimal, ROUND_HALF_UP
from core import repo_d300_reconciliere as _repo

# Randurile AUTOMATE derivate din facturi (aceleasi cote ca generatorul, dar
# maparea e re-declarata aici - nu se importa _LIVRARE_RAND/_ACHIZ_RAND din d300,
# ca sa nu existe cod comun cu calea 1). DUPLICAREA E DELIBERATA si probata de
# test_d300_reconciliere.test_non_tautologie_*: a "repara"-o prin import ar sterge exact
# proprietatea pentru care exista modulul. Ce lipsea, si se adauga acum (21.08.2026), e TEMEIUL
# de langa valori - scanul de constante il cerea, si avea dreptate:
# COTE (de la 1 aug 2025, Legea 141/2025 art.291 CF): standard 21%, redusa 11%; 9% e cota
# istorica de dinainte. Maparea cota -> rand a decontului: OPANAF 174/2025 (structura D300).
_COLECTAT = {21: "R9", 11: "R10", 9: "R11"}     # livrari taxabile: 21->R9, 11->R10, 9->R11 (istoric)
_DEDUCTIBIL = {21: "R22", 11: "R23"}            # achizitii ded. (OPANAF 174/2025): 21->R22, 11->R23; 9% respins de DUK


class ReconciliereD300(ValueError):
    """Cele doua cai nu se reconciliaza. Poarta ambele valori si randul divergent."""


def _q(d):
    """Rotunjire fiscala ARITMETICA la intreg (ROUND_HALF_UP), ca in CLAUDE.md 'Rotunjire
    fiscala'. NU se importa din d300/numere - calea 2 e autonoma inclusiv pe rotunjire."""
    return int(Decimal(d).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _agrega_independent(conn, inceput, sfarsit):
    """Pull SQL PROPRIU + agregare proprie. Intoarce (col, ded) cu {cota: (baza_int, tva_int)}.
    Fereastra pe data_emitere [inceput, sfarsit) - contractul non-tva_la_incasare al D300."""
    import psycopg2.extras as _E
    q = ("SELECT f.id AS fid, f.directie AS directie, f.total AS total, f.tva AS tva, "
         "f.moneda AS moneda, f.curs_bnr AS curs_bnr, f.total_lei AS total_lei, f.tva_lei AS tva_lei, "  # [A1] a doua cale IN LEI, ca generatorul
         "l.cantitate AS cant, l.pret_unitar AS pret, l.cota_tva AS cota, "
         "l.valoare_neta AS vn "   # [lotul 11, C82] BT-131 de pe factura importată (valoarea liniei, exactă) — citit aici, nu importat
         "FROM facturi f LEFT JOIN factura_linii l ON l.factura_id = f.id "
         # [B1] fereastra pe EXIGIBILITATE (COALESCE(data_faptului_generator, data_emitere)), ca generatorul. [lotul 6, 278] avansul:
         # cea mai devreme dintre emitere și prima încasare legată (CF art.282 alin.(2) lit.a / lit.b) — scrisă aici din nou, nu importată
         # din d300: calea 2 e independentă prin construcție
         "WHERE (CASE WHEN f.tip_operatiune = 'avans' THEN LEAST(f.data_emitere, (SELECT MIN(i2.data) FROM inregistrari i2 "
         "       JOIN inregistrari_linii l2 ON l2.inregistrare_id = i2.id WHERE i2.factura_id = f.id AND l2.cont_credit LIKE '411%%' "
         "       AND (l2.cont_debit LIKE '51%%' OR l2.cont_debit LIKE '53%%'))) "
         "       ELSE COALESCE(f.data_faptului_generator, f.data_emitere) END) >= %s "
         "AND (CASE WHEN f.tip_operatiune = 'avans' THEN LEAST(f.data_emitere, (SELECT MIN(i2.data) FROM inregistrari i2 "
         "     JOIN inregistrari_linii l2 ON l2.inregistrare_id = i2.id WHERE i2.factura_id = f.id AND l2.cont_credit LIKE '411%%' "
         "     AND (l2.cont_debit LIKE '51%%' OR l2.cont_debit LIKE '53%%'))) "
         "     ELSE COALESCE(f.data_faptului_generator, f.data_emitere) END) < %s "
         # [06.08.2026] taxare inversa -> rd.13 auto (nu col/ded), exclusa din cale2 ca in calcul_d300. [274b, 16.10.2026] pe o factura cu
         # categorii pe linii (de la 274b) se exclud NUMAI liniile „taxare_inversa” — o linie de 21% de pe aceeasi factura e colectata;
         # factura de dinainte (fara nicio categorie) si cea primita raman excluse intregi, ca pana acum. Scris aici, nu importat.
         "AND (COALESCE(f.taxare_inversa, false) = false OR (l.categorie_tva IS DISTINCT FROM 'taxare_inversa' AND EXISTS ("
         "     SELECT 1 FROM factura_linii lc WHERE lc.factura_id = f.id AND lc.categorie_tva IS NOT NULL))) "
         "AND COALESCE(f.tert_tara, 'RO') = 'RO' "  # [B1/F125] IC/export -> randuri proprii (rd.1/5/14/18 bunuri; rd.3/rd.7+rd.20 servicii reclasificate P/S in D390), in afara reconcilierii pe cote 21/11/9 (limita) - filtrul pe tert_tara le exclude coerent, ca la IC bunuri
         "AND " + _nsf.clauza_sql("f") + " "  # [B1] doar facturi DECLARABILE — din nomenclator, nu din lista scrisa aici (P1)
         # [15.09.2026, etapa 2 lotul F] si doar DOCUMENTE FISCALE. Decizia 46 (aceeasi zi)
         # a scos proforma din D300 pe cele PATRU drumuri ale generatorului prin `facturi` —
         # dar calea 2 e al CINCILEA cititor, cu SQL propriu, si a ramas in urma. Efectul nu
         # era o cifra gresita, ci o BLOCARE: generator=4800 vs cale2=5400 (exact proforma de
         # 600), iar gardul refuza sa genereze. O firma care emite proforme nu mai putea
         # depune D300. *Cand o decizie se aplica "pe toate drumurile", drumurile se NUMARA.*
         "AND " + _nsf.clauza_tip_document("f") + " "
         "AND NOT (f.directie = 'primita' AND COALESCE(f.furnizor_tva_incasare, false) = true) "  # [B1] deducere amanata la plata, in afara reconcilierii pe emitere (limita)
         # [decizia A 02.10] al șaselea cititor: factura din bon nu e o vânzare nouă (e în raportul Z) — aceeași definiție
         "AND " + _fc.clauza_nu_din_bon("f") + " "
         "ORDER BY f.id")
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        rows = _repo.sql(cur, q, inceput, sfarsit)

    # regrupez randurile SQL pe factura (LEFT JOIN -> N randuri/factura, sau 1 cu cant/cota NULL)
    from core import sume_lei as _sl
    inv = {}
    for r in rows:
        f = inv.setdefault(r["fid"], {"id": r["fid"], "directie": r["directie"],
                                      "moneda": r["moneda"], "curs_bnr": r["curs_bnr"],
                                      "total_lei": r["total_lei"], "tva_lei": r["tva_lei"],
                                      "total": r["total"] if r["total"] is not None else 0,
                                      "tva": r["tva"] if r["tva"] is not None else 0,
                                      "linii": []})
        if r["cant"] is not None and r["pret"] is not None and r["cota"] is not None:
            f["linii"].append((r["cant"], r["pret"], r["cota"], r["vn"]))

    # [lotul 11, C79] TVA-ul de pe factura furnizorului, pe cote (`factura_tva_cote`, defalcarea BG-23 a XML-ului) — SQL PROPRIU, nu
    # `repo_efactura.tva_cote` / `contare_facturi`: deductibilul e TVA-ul facturii (CF art.299 alin.(1) lit.a; art.319 alin.(20) lit.j),
    # iar calea 2 il citeste singura. Fereastra pe exigibilitatea facturii primite (fara avans: avansul e al facturii emise), filtrata
    # apoi pe facturile de mai sus.
    qt = ("SELECT t.factura_id AS fid, t.cota AS cota, SUM(t.tva) AS tva FROM factura_tva_cote t JOIN facturi f ON f.id = t.factura_id "
          "WHERE f.directie = 'primita' AND COALESCE(f.data_faptului_generator, f.data_emitere) >= %s "
          "AND COALESCE(f.data_faptului_generator, f.data_emitere) < %s GROUP BY t.factura_id, t.cota")
    tva_fact = {}
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for r in _repo.sql(cur, qt, inceput, sfarsit):
            tva_fact.setdefault(r["fid"], {})[int(Decimal(str(r["cota"])))] = Decimal(str(r["tva"]))   # cota e procent intreg (BT-119)

    colb = {21: Decimal(0), 11: Decimal(0), 9: Decimal(0)}
    dedb = {21: Decimal(0), 11: Decimal(0)}
    dedt = {21: Decimal(0), 11: Decimal(0)}   # [C79] TVA-ul deductibil, pe factura: al facturii (cand il poarta) sau baza x cota
    for f in inv.values():
        emisa = (f["directie"] == "emisa")
        # [A1] Baza IN LEI (cantitate x pret x curs; RON->1). O factura in valuta fara curs se EXCLUDE
        # — la fel ca generatorul (calcul_d300), altfel cele doua cai ar diverge tocmai pe ea.
        try:
            _curs = _sl.curs_factura(f)
        except _sl.LipsaCurs:
            continue
        segmente = []  # (cota_int, baza_Decimal_LEI)
        if f["linii"]:
            for (cant, pret, cota, vn) in f["linii"]:
                ci = int(round(float(cota)))  # ROTUNJIRE PE COTA (procent intreg RO 21/11/9/5/0): bancar==aritmetic, nu pe lei
                # [C82] valoarea liniei = BT-131 de pe factură când linia o poartă, altfel cantitate x pret
                segmente.append((ci, (Decimal(str(vn)) if vn is not None else Decimal(str(cant)) * Decimal(str(pret))) * _curs))
        else:
            # factura fara linii: baza=total_lei-tva_lei, cota dedusa din raport (limita 5)
            _tl, _vl = _sl.antet_lei(f)
            baza = _tl - _vl
            tva = _vl
            ci = int(round(float(tva) / float(baza) * 100)) if (baza and tva) else None  # ROTUNJIRE PE COTA (procent dedus, nu lei): bancar==aritmetic
            if ci is not None:
                segmente.append((ci, baza))
        tinta = colb if emisa else dedb
        for (ci, baza) in segmente:
            if ci in tinta:
                tinta[ci] += baza
        if not emisa:
            tf = tva_fact.get(f["id"]) or {}
            cote_l = {ci for ci, _b in segmente}
            # aceleasi cote pe factura (cu TVA) si pe linii (pozitive) -> TVA-ul facturii; altfel baza x cota (contarea o refuza)
            ale_facturii = bool(tf) and {c for c, t in tf.items() if t} <= cote_l and {c for c in cote_l if c > 0} <= set(tf)
            # [lotul 11, C81] factura in valuta cu TVA-ul in lei pe ea (BT-111 -> `facturi.tva_lei`): TVA-ul cotei in lei = BT-111 x partea
            # cotei din TVA-ul in valuta (CF art.319 alin.(20) lit.j: „suma taxei colectate, exprimate in lei”); altfel TVA-ul cotei x curs
            _tv = sum(tf.values(), Decimal(0))
            _bt111 = (Decimal(str(f["tva_lei"])) if (ale_facturii and _tv and f.get("tva_lei") is not None
                                                     and (f.get("moneda") or "RON").strip().upper() != "RON") else None)
            for ci in {ci for ci, _b in segmente if ci in dedt}:
                baza_c = sum((b for c, b in segmente if c == ci), Decimal(0))
                if ale_facturii:
                    dedt[ci] += (_bt111 * tf[ci] / _tv) if _bt111 is not None else tf[ci] * _curs
                else:
                    dedt[ci] += baza_c * Decimal(ci) / Decimal(100)

    # [lot 19 pct.4b, 02.10.2026] Livrările cu bon fiscal (rapoarte Z validate) — SQL PROPRIU, nu `d300._pull_rapoarte_z`.
    # TVA-ul lor se ia din defalcarea raportului (cum îl dă casa de marcat), nu se recalculează din bază: e TVA-ul
    # legal al bonurilor. Sursele Z se re-declară aici (nu se importă), ca la `_COLECTAT`: duplicarea e deliberată.
    zb = {c: Decimal(0) for c in colb}
    zt = {c: Decimal(0) for c in colb}
    qz = ("SELECT z.cota AS cota, z.baza AS baza, z.tva AS tva FROM inregistrari i "
          "JOIN rapoarte_z_cote z ON z.inregistrare_id = i.id "
          "WHERE i.status = 'validata' AND i.sursa IN ('horeca_z', 'amef') AND i.data >= %s AND i.data < %s")
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for r in _repo.sql(cur, qz, inceput, sfarsit):
            ci = int(Decimal(str(r["cota"])))   # cota Z e procent intreg (21/11/9) - nu e rotunjire de suma
            if ci in zb:
                zb[ci] += Decimal(str(r["baza"])); zt[ci] += Decimal(str(r["tva"]))
    # [D394 Î2, 03.10.2026] Vânzările pe chitanță fără factură (firmă exceptată de la AMEF) — SQL PROPRIU, nu
    # `activitati_amef.defalcare`: suta mărită calculată în Postgres (ROUND pe numeric = jumătatea în sus pe pozitive).
    qc = ("SELECT cota_tva AS cota, SUM(suma - ROUND(suma * cota_tva / (100 + cota_tva), 2)) AS baza, "
          "SUM(ROUND(suma * cota_tva / (100 + cota_tva), 2)) AS tva FROM chitante "
          "WHERE factura_id IS NULL AND cota_tva IS NOT NULL AND NOT anulata AND data >= %s AND data < %s "
          "GROUP BY cota_tva")
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for r in _repo.sql(cur, qc, inceput, sfarsit):
            ci = int(Decimal(str(r["cota"])))   # cota chitanței e procent întreg (cote_permise)
            if ci in zb:
                zb[ci] += Decimal(str(r["baza"])); zt[ci] += Decimal(str(r["tva"]))
    # [17.5-K56, AC793] avansul încasat prin bancă și regularizat la factura finală se scade pe cota avansului, în perioada finalei — SQL
    # PROPRIU (nu `d300._pull_regularizari_avans`); fără tabelă (schema de dinainte de K56), nimic
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT to_regclass('regularizari_avans_bancar') AS t")
        if cur.fetchone()["t"] is not None:
            qr = ("SELECT (SELECT max(l.cota_tva) FROM factura_linii l WHERE l.factura_id = a.factura_avans) AS cota, SUM(r.baza) AS baza "
                  "FROM regularizari_avans_bancar r JOIN avansuri_bancare_incasate a ON a.extras_id = r.extras_id "
                  "JOIN facturi f ON f.id = r.factura_finala WHERE f.data_emitere >= %s AND f.data_emitere < %s AND "
                  + _nsf.clauza_sql("f") + " GROUP BY 1")
            for r in _repo.sql(cur, qr, inceput, sfarsit):
                ci = int(Decimal(str(r["cota"])))
                if ci in colb:
                    colb[ci] -= Decimal(str(r["baza"]))
    col = {c: (_q(colb[c] + zb[c]), _q(colb[c] * Decimal(c) / Decimal(100) + zt[c])) for c in colb}
    ded = {c: (_q(dedb[c]), _q(dedt[c])) for c in dedb}
    return col, ded


def _confrunta(R, col, ded, manual_keys):
    """Confrunta randurile automate din res.R cu recalculul independent.
    Sare randurile atinse prin `manual=` (limita 1). Intoarce (divergente, sarite)."""
    divergente, sarite = [], []

    def cmp(rand, gen, cale2, eticheta):
        if rand in manual_keys:
            sarite.append(rand)
            return
        if gen != cale2:
            divergente.append({"rand": rand, "eticheta": eticheta,
                               "generator": gen, "cale2": cale2, "diferenta": gen - cale2})

    for cota, pre in _COLECTAT.items():
        cmp("%s_1" % pre, R.get("%s_1" % pre, 0), col[cota][0], "colectat %d%%, baza" % cota)
        cmp("%s_2" % pre, R.get("%s_2" % pre, 0), col[cota][1], "colectat %d%%, TVA" % cota)
    for cota, pre in _DEDUCTIBIL.items():
        cmp("%s_1" % pre, R.get("%s_1" % pre, 0), ded[cota][0], "deductibil %d%%, baza" % cota)
        cmp("%s_2" % pre, R.get("%s_2" % pre, 0), ded[cota][1], "deductibil %d%%, TVA" % cota)
    return divergente, sarite


def _deferred_activ(conn, inceput, sfarsit):
    """[B1] True daca exista deducere amanata (furnizor la incasare) cu PLATA (cont 401) validata in
    perioada - generatorul o include pe calea de plata; recon pe emitere n-o acopera (limita extinsa)."""
    with conn.cursor() as cur:
        return _repo.select_inregistrari(cur, inceput, sfarsit) is not None


def _exigibil_la_decontare(conn, inceput, sfarsit):
    """[lotul 10, 428] (colectat, deductibil): exista in perioada note validate cu linia de exigibilitate a TVA-ului la incasare —
    4428 = 4427 (incasarea unei facturi emise in sistem) / 4426 = 4428 (plata unei facturi cu deducerea amanata). SQL PROPRIU, citit din
    carte, nu din regimul facturii (calea 2 nu importa definitia caii 1). O factura emisa in sistem si incasata DUPA iesire intra in
    decont pe decontare, nu pe emitere: recalculul pe emitere n-o vede, deci randurile acelei laturi nu se confrunta (limita 3 extinsa)."""
    q = ("SELECT COALESCE(bool_or(l.cont_debit = '4428' AND l.cont_credit = '4427'), false) AS col, "
         "COALESCE(bool_or(l.cont_debit = '4426' AND l.cont_credit = '4428'), false) AS ded "
         "FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id = i.id "
         # [lotul 10, 428, decizia „Construiesc acum”] și nota unei compensări (fără `factura_id`: stinge două facturi, legate prin
         # `compensari`) — HG 1/2016 pct.26 alin.(7): încasarea înseamnă și „compensarea”. Scris aici, nu importat (calea 2)
         "WHERE i.status = 'validata' AND (i.factura_id IS NOT NULL OR EXISTS (SELECT 1 FROM compensari cz WHERE cz.inregistrare_id = i.id)) "
         "AND i.data >= %s AND i.data < %s")
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        r = _repo.sql(cur, q, inceput, sfarsit)[0]
    return bool(r["col"]), bool(r["ded"])


def _ajustari_independent(conn, inceput, sfarsit):
    """[lotul 11, C76] Componenta rd.34 (R31_2) din ajustările taxei deductibile scrise ca note — SQL PROPRIU, citit din carte: liniile
    635 = 4427 / 635 = 4426 ale notelor validate din fereastră, fără factură și fără compensare, cu MINUS (ajustare negativă: HG 1/2016
    titlul VII pct.78 alin.(1), (6) lit.a; OPANAF 174/2026 rd.34 „cu semnul plus sau minus, după caz”). Conturile se re-declară aici,
    nu se importă din `d300.AJUSTARI_TAXA` (calea 2 e independentă prin construcție)."""
    q = ("SELECT COALESCE(SUM(l.suma), 0) AS s FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id = i.id "
         "WHERE i.status = 'validata' AND i.factura_id IS NULL AND i.data >= %s AND i.data < %s "
         "AND split_part(l.cont_debit, '.', 1) = '635' AND split_part(l.cont_credit, '.', 1) IN ('4426', '4427') "
         "AND NOT EXISTS (SELECT 1 FROM compensari cz WHERE cz.inregistrare_id = i.id)")
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        s = _repo.sql(cur, q, inceput, sfarsit)[0]["s"]
    return -_q(Decimal(str(s)))


def _confrunta_ajustari(conn, inceput, sfarsit, res):
    """[lotul 11, C76] Divergența componentei automate a rd.34 (generatorul: `res.ajustari_taxa`) față de recalculul din carte, sau []."""
    gen = (getattr(res, "ajustari_taxa", None) or {}).get("R31_2", 0)
    cale2 = _ajustari_independent(conn, inceput, sfarsit)
    if gen == cale2:
        return []
    return [{"rand": "R31_2", "eticheta": "ajustări ale taxei deductibile din note — lipsa la inventar, 635 = 4427",
             "generator": gen, "cale2": cale2, "diferenta": gen - cale2}]


def _fereastra(conn, perioada, res):
    """Fereastra generatorului: perioada fiscală a TVA (trimestrial -> tot trimestrul) strânsă la zilele înregistrării în scopuri de TVA
    ([17.5-K61, AC885], `vector_fiscal_perioade.fereastra_inregistrata`, aceeași funcție ca `d300.pull`)."""
    from core import common as _c, vector_fiscal_perioade as _vfp
    with conn.cursor() as cur:
        return _vfp.fereastra_inregistrata(cur, None, *_c.fereastra_tva(perioada, _c.perioada_tva_tip(res.prof)))


def reconciliaza(conn, perioada, res, manual=None):
    """Recalculeaza independent si confrunta. NU ridica - intoarce raportul.
    {"acoperit": bool, "neacoperit": afirmatie|None, "divergente": [...], "sarite": [...]}"""
    manual_keys = set((manual or {}).keys())
    if res.prof.get("tva_la_incasare"):
        # [lotul 11, C76] ajustările de taxă din note se confruntă și la TVA la încasare (exigibilitatea pe decontări nu le atinge). Fără
        # periodicitate în profil nu există fereastră — generatorul refuză oricum profilul (`d300.erori_generare`), deci nu e ce confrunta
        aj_div = (_confrunta_ajustari(conn, *_fereastra(conn, perioada, res), res)
                  if res.prof.get("tip_decont") else [])
        return {"acoperit": False, "divergente": aj_div, "sarite": [],
                "neacoperit": _af.necunoastere_pe_luna(
                    "d300",
                    "TVA la încasare: TVA-ul devine exigibil la încasare, nu la emitere, deci "
                    "reconcilierea pe facturile emise nu se aplică.",
                    perioada.an, perioada.luna)}
    inceput, sfarsit = _fereastra(conn, perioada, res)  # fereastra pe perioada TVA (trimestrial -> tot trimestrul), ca generatorul
    aj_div = _confrunta_ajustari(conn, inceput, sfarsit, res)   # [lotul 11, C76]
    col, ded = _agrega_independent(conn, inceput, sfarsit)
    # [B1] deducere amanata (furnizor la incasare) cu PLATA in perioada: generatorul include deducerea pe
    # calea de PLATA (rd.24/rd.25), recon pe emitere nu o poate verifica -> sare randurile deductibile.
    skip = set(manual_keys)
    _col_dec, _ded_dec = _exigibil_la_decontare(conn, inceput, sfarsit)
    if _deferred_activ(conn, inceput, sfarsit) or _ded_dec:
        skip |= {"R22_1", "R22_2", "R23_1", "R23_2"}
    if _col_dec:
        skip |= {"R9_1", "R9_2", "R10_1", "R10_2", "R11_1", "R11_2"}
    divergente, sarite = _confrunta(res.R, col, ded, skip)
    return {"acoperit": True, "neacoperit": None, "divergente": divergente + aj_div,
            "sarite": sorted(set(sarite))}


def verifica_reconciliere(conn, perioada, res, manual=None):
    """POARTA: ridica ReconciliereD300 daca cele doua cai diverg. Numeste AMBELE valori.
    NU repara tacit nici una din cai. Intoarce raportul cand e curat/neacoperit."""
    rap = reconciliaza(conn, perioada, res, manual)
    if rap["divergente"]:
        linii = "; ".join(
            _dif("%s (%s)" % (_rand_formular(d["rand"]), d["eticheta"]), d["generator"], d["cale2"], d["diferenta"])
            for d in rap["divergente"])
        raise ReconciliereD300(
            "D300: totalurile din decont nu se potrivesc cu recalculul făcut separat din liniile "
            "facturilor. Diferențe: %s. Declarația nu se generează: aplicația nu alege singură care dintre cele două calcule e corect. Verifică datele perioadei; dacă sunt corecte, anunță echipa iConta." % linii)
    return rap
