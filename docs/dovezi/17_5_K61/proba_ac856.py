"""[17.5-K61, AC856] Proba suplimentară cerută de RECEPTIE_17_5_K61.md (în plus față de JUnit), pe copia de test și pe serverul de probă
(PROBA_BAZA, numai loopback): schimbarea alegerii, izolarea dintre firme, mai multe persoane eligibile, drept salarial diferit și două
confirmări concurente pe aceeași cheie. Creează firme proprii («Proba K61 Extra … SRL»), prin provizionatorul aplicației; scrie
rezultatul în JSON (argumentul 1). Rulare: din rădăcina aplicației, cu mediul recepției (test.env, api_keys.env, EMAIL_TEST, PROBA_BAZA)."""
import json
import os
import sys
import threading
from datetime import date
from pathlib import Path

from core import db, tenant_provisioning
from core.mediu_test import verifica
from probe_17_5_K61 import client_local

REZ = {}


def firma_noua(nume, cui_de_la, zile, brut=4325):
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT id, accounting_firm_id FROM public.users WHERE email=%s AND activ AND rol='admin_firma'", (os.environ["EMAIL_TEST"],))
        (uid, cab), = cur.fetchall()
        cur.execute("SELECT cui FROM public.tenants")
        folosite = {r[0] for r in cur.fetchall()}
        cui = next(str(k) for k in range(cui_de_la, cui_de_la + 200) if tenant_provisioning.cui_valid(str(k)) and str(k) not in folosite)
        r = tenant_provisioning.provision_tenant(c, nume + os.environ.get("K61_PROBA_SUFIX", ""), cui, cab, uid,
                                                 Path("tenant_template.sql").read_text())
    s, tid = r["schema_name"], r["tenant_id"]
    ids = []
    with db.get_conn(s) as c, c.cursor() as cur:
        cur.execute("UPDATE firma_profil SET caen='6202',declarant_nume='Test',declarant_prenume='KL',declarant_functie='administrator' WHERE id=1")
        for i, zi in enumerate(zile, 1):
            baza = "190020141" + str(i).zfill(3)
            cifra = sum(int(a) * int(b) for a, b in zip(baza, "279146358279")) % 11
            cur.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,part_time,ore_zi,judet_casa,functie_baza,
                scutit_contrib_minim,persoane_intretinere,copii_scolarizati,declaratie_copii)
                VALUES(%s,%s,'Test',%s,'1990-01-01',false,8,'B',true,false,0,0,false) RETURNING id""",
                        (baza + str(1 if cifra == 10 else cifra), "EX" + str(i), date(2026, 11, zi)))
            sid = cur.fetchone()[0]
            cur.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,%s,%s)", (sid, date(2026, 11, zi), brut))
            ids.append(sid)
    return tid, s, uid, ids


def post(tid, uid, alegeri=None, valideaza=False):
    url, cl = client_local(uid)
    corp = {"tenant_id": tid, "an": 2026, "luna": 11}
    if alegeri is not None:
        corp["manual"] = {"alegeri_cim_fara_zile": alegeri}
    r = cl.post(url + "/declaratii/d112" + ("/valideaza" if valideaza else ""), json=corp, timeout=180)
    try:
        j = r.json()
    except ValueError:
        j = {}
    return r.status_code, j


def evenimente(tid):
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT document_ref, felul FROM public.jurnal_actiuni WHERE firma_id=%s AND document_tip='d112_alegere' ORDER BY id", (tid,))
        return [list(x) for x in cur.fetchall()]


def persoane_refuz(j):
    return sorted(p["id"] for p in ((j.get("detail") or {}).get("persoane") or []))


def asigurati(j):
    import xml.etree.ElementTree as ET
    return len(ET.fromstring(j["xml"]).findall("{*}asigurat"))


def main():
    verifica(os.environ)
    db.init_pool()
    # 1. mai multe persoane eligibile (două CIM din 30.11): ambele cerute; o alegere parțială tot refuză; apoi una exclusă, una păstrată
    tid, s, uid, ids = firma_noua("Proba K61 Extra Doi SRL", 87240000, (23, 30, 30))
    a, b = ids[1], ids[2]
    st, j = post(tid, uid)
    REZ["doua_persoane_fara_alegere"] = {"http": st, "persoane": persoane_refuz(j), "asteptat": sorted([a, b])}
    st, j = post(tid, uid, {str(a): "exclude"})
    REZ["doua_persoane_alegere_partiala"] = {"http": st, "persoane_fara_alegere": [p["id"] for p in (j.get("detail") or {}).get("persoane", [])
                                                                                       if not p.get("alegere")]}
    st, j = post(tid, uid, {str(b): "include"})
    REZ["doua_persoane_complet"] = {"http": st, "asigurati": asigurati(j) if st == 200 else None, "asteptat": 2}
    # 2. schimbarea explicită a alegerii (exclude -> include -> exclude), cu istoricul în ordine
    st, j = post(tid, uid, {str(a): "include"})
    st2, j2 = post(tid, uid, {str(a): "exclude"})
    REZ["schimbare"] = {"http": [st, st2], "asigurati_dupa": asigurati(j2) if st2 == 200 else None,
                        "evenimente": evenimente(tid)}
    # 3. izolarea dintre firme: id-urile salariaților sunt pe firmă; firma 2 are propriul salariat cu același număr ca persoana aleasă în
    #    firma 1 și primește totuși întrebarea (alegerile se citesc pe firmă); un id care nu e al firmei e refuzat, fără eveniment
    tid2, s2, _, ids2 = firma_noua("Proba K61 Extra Izolare SRL", 87240300, (23, 30, 30))
    st, j = post(tid2, uid)
    REZ["izolare_firma2_fara_alegere"] = {"http": st, "persoane": persoane_refuz(j), "asteptat": sorted(ids2[1:]),
                                          "acelasi_numar_ales_in_firma1": sorted(set(ids2[1:]) & {a, b})}
    st, j = post(tid2, uid, {"999999": "exclude"})
    REZ["izolare_salariat_strain"] = {"http": st, "mesaj": (j.get("detail") or "") if isinstance(j.get("detail"), str) else
                                      (j.get("detail") or {}).get("mesaj"), "evenimente_firma2": evenimente(tid2)}
    # 4. drept salarial diferit: CIM din 30.11 cu un element variabil (prima) în noiembrie -> nicio întrebare
    tid3, s3, _, ids3 = firma_noua("Proba K61 Extra Prima SRL", 87240600, (23, 30))
    from core import elemente_salariale as _es
    with db.get_conn(s3) as c:
        REZ["drept_salarial_diferit_element"] = _es.adauga(c, s3, ids3[1], 2026, 11, {"tip": "prima", "denumire": "Primă de angajare",
                                                                                     "suma": 500}, tenant_id=tid3)
    st, j = post(tid3, uid)
    REZ["drept_salarial_diferit"] = {"http": st, "intrebare": bool(persoane_refuz(j)), "asigurati": asigurati(j) if st == 200 else None,
                                     "asteptat": "fără întrebare, 2 asigurați"}
    # 5. două confirmări concurente pe aceeași cheie (firma 1, salariatul b): alegeri diferite, în paralel; la sfârșit o singură decizie curentă
    rez = []
    fire = [threading.Thread(target=lambda v=v: rez.append((v, post(tid, uid, {str(b): v})[0]))) for v in ("exclude", "include")]
    for t in fire:
        t.start()
    for t in fire:
        t.join()
    ev = [e for e in evenimente(tid) if e[0] == "2026-11/%d" % b]
    with db.get_conn(s) as c:
        from core import d112
        curente = d112.alegeri_confirmate(c, s, 2026, 11).get(str(b), {}).get("alegere")
    REZ["concurenta"] = {"http": rez, "evenimente_cheie": ev, "decizia_curenta": curente, "ultimul_eveniment": ev[-1][1] if ev else None}
    # 6. două confirmări identice concurente: un singur eveniment nou
    n0 = len(evenimente(tid))
    rez2 = []
    fire = [threading.Thread(target=lambda: rez2.append(post(tid, uid, {str(a): "include"})[0])) for _ in range(2)]
    for t in fire:
        t.start()
    for t in fire:
        t.join()
    REZ["concurenta_identica"] = {"http": rez2, "evenimente_noi": len(evenimente(tid)) - n0}
    Path(sys.argv[1]).write_text(json.dumps(REZ, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(REZ, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
