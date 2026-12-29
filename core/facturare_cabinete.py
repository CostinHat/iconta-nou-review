# -*- coding: utf-8 -*-
"""core/facturare_cabinete.py — facturarea abonamentului (Termeni §11, §12). [17.5-Z25, AC1031, AC1048]

Prețul îl dă `core/abonament.py`; aici stau datele lui, pregătirea lunară, emiterea, gratuitatea și repartizarea plăților. Factura se emite pe
drumul obișnuit al firmei FISCALOS, prin `emitent` (primit ca argument), în ACEEAȘI tranzacție cu rândul din `facturi_cabinet`: ori amândouă, ori
niciuna. Unicitatea pe cabinet și lună o garantează baza. Nicio suspendare automată.
"""
import datetime
import json
import re
from decimal import Decimal

import psycopg2.extras as _E

from core import abonament as A

SCADENTA_ZILE = 15
FUS = "Europe/Bucharest"
CAMPURI_FACTURARE = (("denumire", "denumirea"), ("cui", "CUI-ul"), ("adresa", "adresa"), ("oras", "localitatea"), ("judet", "județul"))
#: [Costin, 19.12 și 27.12.2026] documentele citite de AI care se numără la limita firmei; asistentul AI (Z6) își adaugă aici operațiile
OPERATII_NUMARATE = ("document_portal",)
RE_COD = re.compile(r"(?<![A-Z0-9])IC[\s-]?(\d{6,11})(?!\d)", re.I)


class Refuz(ValueError):
    pass


def cod_plata(cabinet_id):
    """IC + numărul cabinetului pe cel puțin 5 cifre + cifra de control (detectează o cifră greșită, dar nu toate inversările)."""
    corp = "%05d" % int(cabinet_id)
    return "IC%s%d" % (corp, _luhn(corp))


def _luhn(corp):
    s = 0
    for i, c in enumerate(reversed(corp)):
        n = int(c) * (2 if i % 2 == 0 else 1)
        s += n - 9 if n > 9 else n
    return (10 - s % 10) % 10


def coduri_din_text(text):
    """Codurile valide din detaliile plății (băncile pot tăia sau adăuga spații)."""
    return sorted({"IC" + c for c in RE_COD.findall(str(text or "")) if _luhn(c[:-1]) == int(c[-1])})


def asigura_abonament(cur, cabinet_id):
    cur.execute("INSERT INTO public.abonament_cabinet (cabinet_id, cod_plata, denumire, cui) SELECT id, %s, nume, cui FROM public.accounting_firms "
                "WHERE id = %s ON CONFLICT (cabinet_id) DO NOTHING", (cod_plata(cabinet_id), cabinet_id))


def _cabinete(cur, doar=None):
    """Cabinetele reale, cu locul la înscriere (primele 20 păstrează tariful 24 de luni). Cele de test nu ocupă loc și nu se facturează."""
    cur.execute("""SELECT * FROM (SELECT f.id, f.nume, f.activ, (f.creat_la AT TIME ZONE %s)::date AS inscriere,
                          row_number() OVER (ORDER BY f.creat_la, f.id) AS loc FROM public.accounting_firms f WHERE NOT f.de_test) c
                   WHERE %s::integer IS NULL OR c.id = %s ORDER BY c.id""", (FUS, doar, doar))
    return cur.fetchall()


def firme_la(cur, cabinet_id, luna):
    """Firmele active create înainte de 1 ale lunii, ora României."""
    cur.execute("SELECT count(*) AS n FROM public.tenants WHERE accounting_firm_id = %s AND activ AND creat_la < (%s::timestamp AT TIME ZONE %s)",
                (cabinet_id, luna, FUS))
    return cur.fetchone()["n"]


def documente_in(cur, cabinet_id, luna):
    """{firma: documente fotografiate în lună}. Documentul are amprenta pozelor lui: recitirea aceluiași document nu se numără a doua oară."""
    cur.execute("""SELECT t.id, count(DISTINCT c.document) AS n FROM public.consum_ai c JOIN public.tenants t ON t.id = c.tenant_id
                   WHERE t.accounting_firm_id = %s AND c.operatie = ANY(%s)
                     AND c.moment >= (%s::timestamp AT TIME ZONE %s) AND c.moment < (%s::timestamp AT TIME ZONE %s) GROUP BY t.id""",
                (cabinet_id, list(OPERATII_NUMARATE), luna, FUS, A.plus_luni(luna, 1), FUS))
    return {r["id"]: r["n"] for r in cur.fetchall()}


def contor(cur, cabinet_id, luna):
    """Contorul de pe ecran, din aceleași numere ca factura. Calculul e pe firmă, totalul e suma firmelor; întâi firmele peste limită."""
    numere, g = documente_in(cur, cabinet_id, luna), A.gratuitatea(luna, gratuitati(cur, cabinet_id))
    pret = Decimal(0) if g and g.documente_gratuite else A.PRET_DOCUMENT
    from core import asistent_ai as _ai
    nou = _ai.politica(cur, cabinet_id, luna)[0] == "ai_v1"
    if nou:   # [17.5-Z6, AC927 C8/C9] sub noua grilă, fotografiile nu mai au taxa veche: un singur contor, al documentelor pregătite de AI
        pret = Decimal(0)
    cur.execute("SELECT id, nume FROM public.tenants WHERE id = ANY(%s) OR (accounting_firm_id = %s AND activ)", (list(numere), cabinet_id))
    firme = []
    for r in cur.fetchall():
        n = numere.get(r["id"], 0)
        peste = max(0, n - A.DOCUMENTE_INCLUSE)
        firme.append({"id": r["id"], "nume": r["nume"], "documente": n, "incluse": min(n, A.DOCUMENTE_INCLUSE), "peste": peste, "lei": A.bani(peste * pret)})
    firme.sort(key=lambda f: (-f["peste"], -f["documente"], f["nume"] or ""))
    rez = {"luna": luna, "documente": sum(f["documente"] for f in firme), "lei": sum((f["lei"] for f in firme), Decimal("0.00")),
           "incluse_pe_firma": A.DOCUMENTE_INCLUSE, "pret": A.PRET_DOCUMENT, "gratuit": pret == 0, "firme": firme}
    if nou:
        nr = _ai.numaratoare(cur, cabinet_id, luna)
        rez.update(gratuit=False, ai={k: nr[k] for k in ("noapte", "imediat", "peste", "versiune")}, lei=A.bani(_ai.P.lei(nr["total"])))
    return rez


def gratuitati(cur, cabinet_id):
    cur.execute("SELECT de_la, pana_la, documente_gratuite FROM public.gratuitati_cabinet WHERE cabinet_id = %s AND retras_la IS NULL ORDER BY de_la, id",
                (cabinet_id,))
    return [A.Gratuitate(r["de_la"], r["pana_la"], r["documente_gratuite"]) for r in cur.fetchall()]


def _trepte_proprii(r):
    if not r or not r["trepte_proprii"]:
        return None
    return A.Trepte(r["trepte_de_la"], tuple((lim, Decimal(str(p))) for lim, p in r["trepte_proprii"]))


def _anual(cur, cabinet_id, luna):
    # [17.5-Z28, P1, decizia B.3] acoperirea anuală pornește numai după încasarea integrală, nu la simpla emitere
    cur.execute("SELECT luna, firme FROM public.facturi_cabinet WHERE cabinet_id = %s AND fel = 'anuala' AND stare = 'emisa' AND incasat >= total AND luna <= %s "
                "ORDER BY luna DESC LIMIT 1", (cabinet_id, luna))
    r = cur.fetchone()
    return A.PlataAnuala(r["luna"], r["firme"]) if r else None


def calcul(cur, cab, luna):
    cur.execute("SELECT * FROM public.abonament_cabinet WHERE cabinet_id = %s", (cab["id"],))
    ab, firme = cur.fetchone(), firme_la(cur, cab["id"], luna)
    randuri = A.factura(luna, cab["inscriere"], firme, documente_in(cur, cab["id"], A.plus_luni(luna, -1)), loc=cab["loc"], propriu=_trepte_proprii(ab),
                        gratuitati=gratuitati(cur, cab["id"]), anual=_anual(cur, cab["id"], luna))
    # [17.5-Z6, AC927 C8/C9] sub noua grilă (numai când luna încheiată a cabinetului e pe politica «ai_v1»): vechea taxă foto nu se adună, iar
    # documentele pregătite de AI intră într-un singur rând; cu comutatorul oprit (implicit) totul rămâne ca în Z25
    from core import asistent_ai as _ai
    incheiata = A.plus_luni(luna, -1)
    if _ai.politica(cur, cab["id"], incheiata)[0] == "ai_v1":
        randuri = [r for r in randuri if r["fel"] != "documente peste limită"]
        r_ai = _ai.rand_factura(cur, cab["id"], incheiata)
        if r_ai and (randuri or incheiata >= cab["inscriere"]):
            randuri.append(r_ai)
    return ab, firme, randuri


def lipsuri(ab):
    return [nume for camp, nume in CAMPURI_FACTURARE if not str((ab or {}).get(camp) or "").strip()]


def _json(randuri):
    return json.dumps([{**r, "luna": r["luna"].isoformat(), "suma": str(r["suma"])} for r in randuri], ensure_ascii=False)


def pregateste(conn, luna):
    """Facturile lunii, o dată pe cabinet: reluarea, rularea dublă și pornirea întârziată dau același rezultat. Întoarce câte s-au scris acum."""
    if luna.day != 1:
        raise Refuz("Facturile se pregătesc pentru prima zi a lunii.")
    scrise = 0
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for cab in _cabinete(cur):
            if not cab["activ"]:
                continue
            asigura_abonament(cur, cab["id"])
            ab, firme, randuri = calcul(cur, cab, luna)
            if not randuri:
                continue
            lipsa = lipsuri(ab)
            cur.execute("""INSERT INTO public.facturi_cabinet (cabinet_id, fel, luna, firme, randuri, total, stare, motiv)
                           VALUES (%s, 'lunara', %s, %s, %s, %s, %s, %s)
                           ON CONFLICT (cabinet_id, luna, fel) WHERE stare <> 'anulata' DO NOTHING""",
                        (cab["id"], luna, firme, _json(randuri), A.total(randuri), "de_completat" if lipsa else "pregatita",
                         "Lipsesc din datele de facturare: %s." % ", ".join(lipsa) if lipsa else None))
            scrise += cur.rowcount
    return scrise


def _factura_blocata(cur, fid):
    cur.execute("SELECT * FROM public.facturi_cabinet WHERE id = %s FOR UPDATE", (fid,))
    f = cur.fetchone()
    if not f:
        raise Refuz("Factura nu există.")
    return f


def emite(conn, fid, uid, emitent, azi):
    """`emitent(conn, factura, abonament, scadenta)` emite pe drumul obișnuit și întoarce {tenant_id, factura_id, serie, numar}."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _factura_blocata(cur, fid)
        if f["stare"] == "emisa":
            raise Refuz("Factura este deja emisă: %s %s." % (f["serie"] or "", f["numar"]))
        if f["stare"] == "anulata":
            raise Refuz("Factura pregătită a fost anulată.")
        cur.execute("SELECT a.*, f.de_test FROM public.abonament_cabinet a JOIN public.accounting_firms f ON f.id = a.cabinet_id WHERE a.cabinet_id = %s",
                    (f["cabinet_id"],))
        ab = cur.fetchone()
        if ab["de_test"]:
            raise Refuz("Cabinetul este marcat de test și nu se facturează.")
        lipsa = lipsuri(ab)
        if lipsa:
            raise Refuz("Lipsesc din datele de facturare: %s." % ", ".join(lipsa))
        scadenta = azi + datetime.timedelta(days=SCADENTA_ZILE)
        r = emitent(conn, f, ab, scadenta)
        cur.execute("""UPDATE public.facturi_cabinet SET stare = 'emisa', motiv = NULL, tenant_id = %s, factura_id = %s, serie = %s, numar = %s, scadenta = %s,
                       scadenta_initiala = %s, emisa_de = %s, emisa_la = now() WHERE id = %s""",
                    (r["tenant_id"], r["factura_id"], r.get("serie"), str(r["numar"]), scadenta, scadenta, uid, fid))
    return r


def refa(conn, fid):
    """Recalculează o factură încă neemisă (date completate, gratuitate acordată între timp). Fără rânduri de plată = se anulează."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _factura_blocata(cur, fid)
        if f["stare"] not in ("pregatita", "de_completat") or f["fel"] != "lunara":
            raise Refuz("Numai factura lunară neemisă se recalculează.")
        cab = _cabinete(cur, f["cabinet_id"])
        ab, firme, randuri = calcul(cur, cab[0], f["luna"]) if cab else (None, 0, [])
        if not randuri:
            cur.execute("UPDATE public.facturi_cabinet SET stare = 'anulata', motiv = 'Nimic de facturat după recalculare.' WHERE id = %s", (fid,))
            return "anulata"
        lipsa = lipsuri(ab)
        stare = "de_completat" if lipsa else "pregatita"
        cur.execute("UPDATE public.facturi_cabinet SET firme = %s, randuri = %s, total = %s, stare = %s, motiv = %s WHERE id = %s",
                    (firme, _json(randuri), A.total(randuri), stare, "Lipsesc din datele de facturare: %s." % ", ".join(lipsa) if lipsa else None, fid))
        return stare


def _refa_neemise(conn, cabinet_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM public.facturi_cabinet WHERE cabinet_id = %s AND fel = 'lunara' AND stare IN ('pregatita', 'de_completat')", (cabinet_id,))
        ids = [r[0] for r in cur.fetchall()]
    for i in ids:
        refa(conn, i)


def _cabinet_real(cur, cabinet_id):
    cur.execute("SELECT de_test FROM public.accounting_firms WHERE id = %s FOR UPDATE", (cabinet_id,))
    r = cur.fetchone()
    if not r:
        raise Refuz("Cabinetul nu există.")


def acorda_gratuitate(conn, cabinet_id, de_la, pana_la, documente_gratuite, motiv, uid):
    if not str(motiv or "").strip():
        raise Refuz("Scrie motivul gratuității.")
    if pana_la is not None and pana_la < de_la:
        raise Refuz("Data de sfârșit e înaintea celei de început.")
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _cabinet_real(cur, cabinet_id)
        cur.execute("""SELECT 1 FROM public.gratuitati_cabinet WHERE cabinet_id = %s AND retras_la IS NULL
                       AND daterange(de_la, pana_la, '[]') && daterange(%s, %s, '[]')""", (cabinet_id, de_la, pana_la))
        if cur.fetchone():
            raise Refuz("Perioada se suprapune cu o gratuitate activă. Retrage-o întâi pe aceea.")
        cur.execute("INSERT INTO public.gratuitati_cabinet (cabinet_id, de_la, pana_la, documente_gratuite, motiv, acordat_de) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                    (cabinet_id, de_la, pana_la, bool(documente_gratuite), motiv.strip(), uid))
        gid = cur.fetchone()["id"]
    _refa_neemise(conn, cabinet_id)
    return gid


def retrage_gratuitate(conn, gid, uid):
    with conn.cursor() as cur:
        cur.execute("UPDATE public.gratuitati_cabinet SET retras_de = %s, retras_la = now() WHERE id = %s AND retras_la IS NULL RETURNING cabinet_id", (uid, gid))
        r = cur.fetchone()
        if not r:
            raise Refuz("Gratuitatea nu există sau e deja retrasă.")
    _refa_neemise(conn, r[0])


def tarif_propriu(conn, cabinet_id, trepte, de_la, uid):
    """trepte = [[până la firma n | None, lei], ...]; None = se revine la grila publicată."""
    if trepte is not None:
        lim = [t[0] for t in trepte]
        if not trepte or lim[-1] is not None or None in lim[:-1] or lim[:-1] != sorted(set(lim[:-1])) or any(x < 1 for x in lim[:-1]):
            raise Refuz("Treptele se scriu crescător, iar ultima e fără limită.")
        if any(Decimal(str(t[1])) < 0 for t in trepte):
            raise Refuz("Prețul nu poate fi negativ.")
        if de_la is None or de_la.day != 1:
            raise Refuz("Tariful propriu începe la 1 ale lunii.")
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _cabinet_real(cur, cabinet_id)
        asigura_abonament(cur, cabinet_id)
        cur.execute("UPDATE public.abonament_cabinet SET trepte_proprii = %s, trepte_de_la = %s, modificat_de = %s, modificat_la = now() WHERE cabinet_id = %s",
                    (json.dumps([[l, str(p)] for l, p in trepte]) if trepte else None, de_la if trepte else None, uid, cabinet_id))
    _refa_neemise(conn, cabinet_id)


def amana_scadenta(conn, fid, data, azi):
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _factura_blocata(cur, fid)
        if f["stare"] != "emisa" or f["incasat"] >= f["total"]:
            raise Refuz("Se amână numai scadența unei facturi emise și neplătite.")
        if data <= max(f["scadenta"], azi):
            raise Refuz("Noua scadență trebuie să fie după cea de acum și după ziua de azi.")
        cur.execute("UPDATE public.facturi_cabinet SET scadenta = %s, mesaj_scadenta = NULL, mesaj_15 = NULL, mesaj_30 = NULL WHERE id = %s", (data, fid))


def inregistreaza_plata(conn, tenant_id, linie_id, data, suma, platitor, detalii):
    """O linie de încasare din extrasul FISCALOS. Cod valid + sumă care închide exact cele mai vechi facturi = repartizată; restul «de lămurit»."""
    suma = A.bani(suma)
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("""INSERT INTO public.plati_cabinet (tenant_id, extras_linie_id, data, suma, platitor, detalii, stare, motiv)
                       VALUES (%s,%s,%s,%s,%s,%s,'de_lamurit','Fără cod de plată.') ON CONFLICT (tenant_id, extras_linie_id) DO NOTHING RETURNING id""",
                    (tenant_id, linie_id, data, suma, platitor, detalii))
        r = cur.fetchone()
        if not r:
            return None                       # linia a mai fost citită
        pid, coduri = r["id"], coduri_din_text(detalii)
        if len(coduri) != 1:
            if coduri:
                cur.execute("UPDATE public.plati_cabinet SET motiv = 'Detaliile au mai multe coduri de plată.' WHERE id = %s", (pid,))
            return "de_lamurit"
        cur.execute("SELECT cabinet_id FROM public.abonament_cabinet WHERE cod_plata = %s", (coduri[0],))
        c = cur.fetchone()
        if not c:
            cur.execute("UPDATE public.plati_cabinet SET motiv = 'Codul de plată nu e al niciunui cabinet.' WHERE id = %s", (pid,))
            return "de_lamurit"
        deschise, rest, ales = _deschise(cur, c["cabinet_id"]), suma, []
        for f in deschise:
            de_plata = f["total"] - f["incasat"]
            if rest < de_plata:
                break
            ales.append((f["id"], de_plata)); rest -= de_plata
            if not rest:
                break
        if rest or not ales:
            motiv = ("Nicio factură neplătită." if not deschise else "Suma nu acoperă întreaga factură." if not ales else "Plătit în plus: %s lei." % rest)
            cur.execute("UPDATE public.plati_cabinet SET cabinet_id = %s, motiv = %s WHERE id = %s", (c["cabinet_id"], motiv, pid))
            return "de_lamurit"
        _repartizeaza(cur, pid, c["cabinet_id"], ales, None)
    return "repartizata"


def _deschise(cur, cabinet_id):
    cur.execute("SELECT id, total, incasat FROM public.facturi_cabinet WHERE cabinet_id = %s AND stare = 'emisa' AND fel <> 'restituire' AND incasat < total "
                "ORDER BY luna, id FOR UPDATE", (cabinet_id,))
    return cur.fetchall()


def _repartizeaza(cur, pid, cabinet_id, ales, uid):
    for fid, s in ales:
        cur.execute("INSERT INTO public.plati_cabinet_facturi (plata_id, factura_cabinet_id, suma) VALUES (%s,%s,%s) "
                    "ON CONFLICT (plata_id, factura_cabinet_id) DO UPDATE SET suma = plati_cabinet_facturi.suma + excluded.suma", (pid, fid, s))
        cur.execute("UPDATE public.facturi_cabinet SET incasat = incasat + %s WHERE id = %s", (s, fid))
    cur.execute("UPDATE public.plati_cabinet SET stare = 'repartizata', cabinet_id = %s, motiv = NULL, lamurit_de = %s, lamurit_la = now() WHERE id = %s",
                (cabinet_id, uid, pid))


def lamureste_plata(conn, pid, cabinet_id, repartizare, uid):
    """repartizare = {factura_cabinet_id: sumă}; suma poate fi mai mică decât plata: restul rămâne «de lămurit», pe același cabinet, până se folosește."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT * FROM public.plati_cabinet WHERE id = %s FOR UPDATE", (pid,))
        p = cur.fetchone()
        if not p or p["stare"] != "de_lamurit":
            raise Refuz("Plata nu mai e de lămurit.")
        deschise = {f["id"]: f["total"] - f["incasat"] for f in _deschise(cur, cabinet_id)}
        ales = [(int(k), A.bani(v)) for k, v in repartizare.items()]
        if len({k for k, _ in ales}) != len(ales):
            raise Refuz("Aceeași factură apare de mai multe ori în repartizare.")
        if not ales or any(k not in deschise or not 0 < v <= deschise[k] for k, v in ales):
            raise Refuz("Alege facturi neplătite ale cabinetului, cu sume de cel mult cât mai e de plată.")
        folosit = sum(v for _, v in ales)
        cur.execute("SELECT coalesce(sum(suma), 0) AS s FROM public.plati_cabinet_facturi WHERE plata_id = %s", (pid,))
        deja = cur.fetchone()["s"]
        if deja and p["cabinet_id"] != cabinet_id:
            raise Refuz("Restul plății se repartizează numai pe cabinetul primei repartizări.")
        liber = p["suma"] - deja
        if folosit > liber:
            raise Refuz("Suma repartizată depășește plata.")
        _repartizeaza(cur, pid, cabinet_id, ales, uid)
        if folosit < liber:
            cur.execute("UPDATE public.plati_cabinet SET stare = 'de_lamurit', motiv = %s WHERE id = %s", ("Rest dintr-o plată repartizată în parte.", pid))


def mesaje_neplata(conn, azi):
    """Mesajele datorate azi: la scadență, la 15 și la 30 de zile (Termeni §12), fiecare o singură dată. Numai cel mai recent prag trecut."""
    from core.pdf_util import serie_nr
    iese = []
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("""SELECT f.id, f.cabinet_id, f.serie, f.numar, f.total - f.incasat AS rest, f.scadenta, f.mesaj_scadenta, f.mesaj_15, f.mesaj_30
                       FROM public.facturi_cabinet f JOIN public.accounting_firms c ON c.id = f.cabinet_id
                       WHERE f.stare = 'emisa' AND f.fel <> 'restituire' AND f.incasat < f.total AND f.scadenta <= %s AND NOT c.de_test ORDER BY f.id FOR UPDATE OF f""", (azi,))
        for f in cur.fetchall():
            zile = (azi - f["scadenta"]).days
            prag = "mesaj_30" if zile >= 30 else "mesaj_15" if zile >= 15 else "mesaj_scadenta"
            if f[prag] is None:
                cur.execute("UPDATE public.facturi_cabinet SET %s = now() WHERE id = %%s" % prag, (f["id"],))
                iese.append({"factura": f["id"], "cabinet_id": f["cabinet_id"], "prag": {"mesaj_30": 30, "mesaj_15": 15}.get(prag, 0), "rest": f["rest"],
                             "document": serie_nr(f["serie"], f["numar"]), "scadenta": f["scadenta"]})
    return iese


def anunturi_gratuitate(conn, azi):
    """Sfârșitul gratuității se anunță cu 30 și cu 7 zile înainte, o dată fiecare."""
    iese = []
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT * FROM public.gratuitati_cabinet WHERE retras_la IS NULL AND pana_la BETWEEN %s AND %s ORDER BY id FOR UPDATE",
                    (azi, azi + datetime.timedelta(days=30)))
        for g in cur.fetchall():
            col = "anuntat_7" if (g["pana_la"] - azi).days <= 7 else "anuntat_30"
            if g[col] is None:
                cur.execute("UPDATE public.gratuitati_cabinet SET %s = now() WHERE id = %%s" % col, (g["id"],))
                iese.append({"cabinet_id": g["cabinet_id"], "pana_la": g["pana_la"], "prima_factura": A.plus_luni(A.prima_zi(g["pana_la"]), 1)})
    return iese
