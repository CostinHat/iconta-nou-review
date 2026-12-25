# -*- coding: utf-8 -*-
"""core/conturi_bancare.py — [17.5-K1, AC506 / AC527] registrul conturilor bancare ale firmei: fiecare IBAN legat persistent de contul lui
analitic de disponibil (5121.01, 5121.02 …; la valută 5124.xx). Sesizarea 3576/7 și 3578/3: „firma are două conturi ING … la import nu am
putut alege contul (5121.01 / 5121.02)”; „al doilea cont ING intră tot pe 5121, fără analitic separat”.

OMFP 1802/2014 pct. 302 alin. (3)–(4): disponibilitățile în conturi la bănci se țin pe fiecare cont (5121 în lei, 5124 în valută); analiticul
pe fiecare IBAN la aceeași bancă e cerința de produs K1. Tabela `conturi_bancare` o creează core/migrare_17_5_k1.py.

Funcții pe conexiunea apelantului (tranzacția e a lui), schema firmei calificată explicit."""
import re

from core import chei_unice   # [AC980]
from core import db
from core import erori as _erori

RE_IBAN = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{8,30}$")
RE_CONT = re.compile(r"^512[1-5](\.[0-9A-Za-z]{1,8})*$")


def iban_norm(v):
    """IBAN-ul în forma păstrată: fără spații, cu majuscule (aceeași regulă ca `reconciliere_api._cont_norm`)."""
    return re.sub(r"\s+", "", str(v or "")).upper() or None


def iban_corect(iban):
    """[AC956] Forma IBAN-ului (24 de caractere la conturile din România) și cifra de control mod 97 (ISO 13616). Orice țară."""
    i = iban_norm(iban) or ""
    if not RE_IBAN.fullmatch(i) or not 2 <= int(i[2:4]) <= 98:
        return False
    if i.startswith("RO") and not re.fullmatch(r"RO[0-9]{2}[A-Z]{4}[A-Z0-9]{16}", i):
        return False
    return int("".join(str(int(ch, 36)) for ch in i[4:] + i[:4])) % 97 == 1


def iban_mascat(iban):
    """„RO18…2749”: primele 4 caractere și ultimele 4, ca în sesizare; IBAN-ul întreg nu se afișează în liste."""
    i = iban_norm(iban) or ""
    return (i[:4] + "…" + i[-4:]) if len(i) > 8 else i


def _s(schema):
    if not db.schema_valida(schema):
        raise ValueError("schema invalidă: %r" % schema)
    return '"%s"' % schema


def lista(conn, schema):
    """Conturile firmei, în ordinea contului contabil: [{id, iban, iban_mascat, banca, cont, valuta, de_clarificat}]."""
    with conn.cursor() as cur:
        cur.execute("SELECT id, iban, banca, cont_contabil, valuta, de_clarificat FROM %s.conturi_bancare ORDER BY cont_contabil, iban"
                    % _s(schema))
        return [{"id": r[0], "iban": r[1], "iban_mascat": iban_mascat(r[1]), "banca": r[2], "cont": r[3], "valuta": r[4],
                 "de_clarificat": bool(r[5])} for r in cur.fetchall()]


def linii_operatiune(conn, schema, corp, linii):
    """Înlocuiește banca numai pe liniile care ating disponibilul firmei."""
    radacini = {"5121","5124"}
    folosite = {c for d,k,*_ in linii for c in (d,k) if c.split(".")[0] in radacini}
    if not folosite:
        return linii
    moneda = str(corp.get("moneda") or "RON").upper()
    conturi = [c for c in lista(conn,schema) if c["valuta"] == moneda and not c["de_clarificat"]]
    ales = corp.get("cont_bancar_id")
    if ales not in (None,""):
        candidat = next((c for c in conturi if str(c["id"]) == str(ales)), None)
        if candidat is None:
            raise _erori.DateInvalide("Contul ales nu este disponibil pentru firma și moneda operațiunii.")
    elif len(conturi) == 1:
        candidat = conturi[0]
    elif conturi:
        raise _erori.DateInvalide("Alege contul bancar al firmei pentru această operațiune.")
    elif moneda != "RON" or any(c != "5121" for c in folosite) or lista(conn,schema):
        raise _erori.DateInvalide("Completează în Date firmă un cont bancar pentru moneda operațiunii.")
    else:
        return linii
    return [(candidat["cont"] if d in folosite else d, candidat["cont"] if k in folosite else k, *rest) for d,k,*rest in linii]


def dupa_iban(conn, schema, iban):
    i = iban_norm(iban)
    if not i:
        return None
    return next((c for c in lista(conn, schema) if c["iban"] == i), None)


def dupa_id(conn, schema, cont_id):
    return next((c for c in lista(conn, schema) if c["id"] == int(cont_id)), None)


def _asigura_analitic(cur, schema, cont, denumire):
    """Contul analitic în planul de conturi al firmei (Balanța îl arată pe rândul lui). Sinteticul rămâne cum e."""
    cur.execute("SELECT 1 FROM %s.plan_conturi WHERE simbol = %%s" % _s(schema), (cont,))
    if not cur.fetchone():
        cur.execute("INSERT INTO %s.plan_conturi (simbol, denumire, tip) VALUES (%%s, %%s, 'Activ') "
                    "ON CONFLICT (simbol) DO NOTHING" % _s(schema), (cont, denumire[:200]))


def salveaza(conn, schema, iban, cont, banca=None, valuta="RON", cont_id=None):
    """Adaugă un cont (sau schimbă analiticul unuia existent). Refuză: IBAN fără forma lui, cont în afara 5121–5125, același analitic pe
    două IBAN-uri, IBAN-ul altui rând. Contul ales scoate rândul din «de clarificat». -> rândul salvat."""
    i = iban_norm(iban)
    cont = str(cont or "").strip()
    if not i or not RE_IBAN.match(i):
        raise _erori.DateInvalide("IBAN-ul „%s” nu are forma unui cont bancar (de exemplu RO49 AAAA 1B31 0075 9384 0000)." % (iban or ""))
    if not RE_CONT.match(cont):
        raise _erori.DateInvalide("Contul contabil al contului bancar e un cont 5121 (lei) sau 5124 (valută), de obicei cu analitic: 5121.01, 5121.02.")
    valuta = (valuta or "RON").upper()
    if (valuta == "RON") != cont.startswith("5121"):
        raise _erori.DateInvalide("Contul în lei se ține pe 5121, cel în valută pe 5124: %s nu se potrivește cu %s." % (cont, valuta))
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("conturi_bancare:" + schema,))
        cur.execute("SELECT id, iban FROM %s.conturi_bancare WHERE cont_contabil = %%s AND NOT de_clarificat" % _s(schema), (cont,))
        alt = [r for r in cur.fetchall() if r[1] != i]
        if alt:
            raise _erori.Conflict("Contul %s e deja al IBAN-ului %s. Fiecare cont bancar are analiticul lui: alege alt analitic (de exemplu %s)."
                                  % (cont, iban_mascat(alt[0][1]), _urmatorul(cur, schema, cont)))
        cur.execute("SELECT id, cont_contabil, valuta, de_clarificat FROM %s.conturi_bancare WHERE iban = %%s" % _s(schema), (i,))
        r = cur.fetchone()
        if r and cont_id is None and not r[3] and (r[1], r[2]) != (cont, valuta):
            raise _erori.Conflict("IBAN-ul %s este deja legat de contul %s. Deschide contul existent pentru modificare."
                                  % (iban_mascat(i), r[1]))
        if r and cont_id is not None and int(cont_id) != r[0]:
            raise _erori.Conflict("IBAN-ul %s e deja în lista conturilor firmei." % iban_mascat(i))
        with chei_unice.refuza_dublura(cur, ("conturi_bancare_iban_unic", "conturi_bancare_cont_unic"), lambda cur, e: _erori.Conflict(
                "IBAN-ul %s sau contul %s e deja în lista conturilor firmei. Reîncarcă lista." % (iban_mascat(i), cont))):
            if r:
                cur.execute("UPDATE %s.conturi_bancare SET cont_contabil = %%s, banca = COALESCE(%%s, banca), valuta = %%s, de_clarificat = false "
                            "WHERE id = %%s RETURNING id" % _s(schema), (cont, (banca or "").strip() or None, valuta, r[0]))
            else:
                cur.execute("INSERT INTO %s.conturi_bancare (iban, banca, cont_contabil, valuta, sursa) VALUES (%%s, %%s, %%s, %%s, 'manual') "
                            "RETURNING id" % _s(schema), (i, (banca or "").strip() or None, cont, valuta))
            nid = cur.fetchone()[0]
        _asigura_analitic(cur, schema, cont, "Conturi la bănci în %s — %s %s" % ("lei" if valuta == "RON" else "valută",
                                                                                  (banca or "").strip(), iban_mascat(i)))
        # liniile de extras ale acestui IBAN rămase fără cont (importate înainte de registru) se leagă acum; contul extrasului nu se schimbă
        cur.execute("UPDATE %s.extras_linii SET cont_bancar_id = %%s WHERE cont_bancar_id IS NULL "
                    "AND upper(regexp_replace(coalesce(cont_extras, ''), '\\s+', '', 'g')) = %%s" % _s(schema), (nid, i))
    return dupa_id(conn, schema, nid)


def _urmatorul(cur, schema, cont):
    sint = cont.split(".")[0]
    cur.execute("SELECT cont_contabil FROM %s.conturi_bancare WHERE cont_contabil LIKE %%s" % _s(schema), (sint + ".%",))
    nr = [int(x[0].split(".")[1]) for x in cur.fetchall() if x[0].split(".")[1].isdigit()]
    return "%s.%02d" % (sint, (max(nr) + 1) if nr else 1)


def cont_pentru_import(conn, schema, iban_fisier, cont_ales_id):
    """[AC506] Contul pe care intră un extras: (rândul ales, motivul refuzului sau None, nevoie_de_alegere).
    - un IBAN din fișier recunoscut în registru și o alegere diferită = refuz până la clarificare (blochează confirmarea);
    - fără alegere: IBAN-ul recunoscut hotărăște; cu un singur cont în registru și extrasul fără IBAN, acela; altfel se cere alegerea."""
    conturi = lista(conn, schema)
    recunoscut = dupa_iban(conn, schema, iban_fisier) if iban_fisier else None
    ales = None
    if cont_ales_id not in (None, ""):
        ales = next((c for c in conturi if c["id"] == int(cont_ales_id)), None)
        if ales is None:
            return None, "Contul ales nu mai e în lista conturilor firmei.", True
        if ales["de_clarificat"]:
            return None, ("Contul %s (%s) e de clarificat: alege-i întâi analiticul în «Conturile bancare ale firmei»." %
                          (ales["iban_mascat"], ales["cont"])), True
        if recunoscut and recunoscut["id"] != ales["id"]:
            return None, ("Extrasul e al contului %s, legat de %s, nu de %s, cum ai ales. Verifică fișierul sau alegerea; importul nu pornește "
                          "până nu se potrivesc." % (recunoscut["iban_mascat"], recunoscut["cont"], ales["cont"])), True
        if iban_fisier and not recunoscut and ales["iban"] != iban_norm(iban_fisier):
            return None, ("În extras scrie contul %s, care nu e în lista conturilor firmei, iar contul ales e %s (%s). Adaugă întâi contul "
                          "extrasului în «Conturile bancare ale firmei» sau alege fișierul potrivit." %
                          (iban_mascat(iban_fisier), ales["iban_mascat"], ales["cont"])), True
        return ales, None, False
    if recunoscut and not recunoscut["de_clarificat"]:
        return recunoscut, None, False
    utilizabile = [c for c in conturi if not c["de_clarificat"]]
    if len(conturi) <= 1 and not iban_fisier:
        return (utilizabile[0] if utilizabile else None), None, False
    if len(conturi) <= 1 and (not conturi or conturi[0]["iban"] == iban_norm(iban_fisier)):
        return (utilizabile[0] if utilizabile else None), None, False
    if len(conturi) <= 1:
        return None, None, False   # contul altei firme: întrebarea C121 rămâne a importului
    return None, None, True
