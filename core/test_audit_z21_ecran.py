"""Pozițiile jurnalului Z21, prin citirile produsului pe tranzacții PostgreSQL izolate."""
from collections import Counter

import pytest

from core import asistenti_api, jurnal_actiuni as ja
from core.test_regresii_17_5_Z20 import _factura, firma  # noqa: F401


@pytest.mark.parametrize("cale,fragment", [
    ("/tenants/{tenant_id}/acces-portal","previzualizarea portalului"),
    ("/tenants/{tenant_id}/rip/inchide","luna"),
    ("/tenants/{tenant_id}/rip/redeschide","luna"),
    ("/raportari/{rid}/acopera","fir"),
    ("/tenants/{tenant_id}/vector/perioade/anaf","previzualizat"),
    ("/tenants/{tenant_id}/horeca/import-amef","importat raportul Z"),
])
def test_AC457_descrierea_efectului(cale,fragment):
    assert fragment in ja.descriere_din_ruta("POST",cale,{"rid":"9","tenant_id":"2"})


def test_AC457_textul_scris_anume_pastreaza_numarul():
    rand={"felul":"POST /tenants/{tenant_id}/facturi/{factura_id}/storno",
          "descriere":"a ales cererea nr. 8","document_ref":"8","document_tip":"facturi","tenant_id":3}
    assert ja.text_afisat(rand,{(3,"facturi","8"):"RT nr. 114"})==rand["descriere"]


def test_AC457_acelasi_numarator_pentru_filtre_si_pagini(firma):
    conn,_=firma
    cabinet=845712011
    with conn.cursor() as c:
        for zi,clasa in [("2026-03-01","A"),("2026-03-02","A"),("2026-03-02","D"),("2026-03-03","D")]:
            c.execute("""INSERT INTO public.jurnal_actiuni(moment,autor,nivel,clasa,felul,descriere,cabinet_id)
                         VALUES (%s,'sistem','cabinet',%s,'proba','Eveniment test',%s)""",(zi,clasa,cabinet))
        per=(["j.cabinet_id=%s"],[cabinet])
        for filtre,asteptat in [({},{"A":2,"D":2}),({"de_la":"2026-03-02","pana_la":"2026-03-02"},{"A":1,"D":1}),
                                ({"fel":"absent"},{}),({"pana_la":"2026-03-01"},{"A":1})]:
            dupa=None
            gasite=[]
            while True:
                rezultat=ja.lista(c,per,filtre,dupa=dupa,limita=1)
                assert rezultat["pe_clasa"]==asteptat and rezultat["total"]==sum(asteptat.values())
                gasite.extend(r["clasa"] for r in rezultat["randuri"])
                dupa=rezultat["urmatorul"]
                if not dupa: break
            assert Counter(gasite)==asteptat


@pytest.mark.parametrize("serie,asteptat",[("RT-","RT nr. 114"),("","114")])
def test_AC1000_factura_din_sinteza_si_activitate(firma,serie,asteptat):
    conn,schema=firma
    cabinet=845712012
    with conn.cursor() as c:
        c.execute("INSERT INTO public.tenants(schema_name,nume) VALUES(%s,'Firma probe') RETURNING id",(schema,))
        tid=c.fetchone()[0]
        fid=_factura(c,"114","2026-03-02",110,serie=serie)
        c.execute("""INSERT INTO public.jurnal_actiuni(moment,autor,nivel,clasa,felul,descriere,document_tip,document_ref,cabinet_id,firma_id)
                     VALUES ('2026-03-02','om','document','A',%s,'a emis factura','facturi',%s,%s,%s)""",
                  (ja.FELUL_FACTURA_EMISA,str(fid),cabinet,tid))
        c.execute("""INSERT INTO public.jurnal_actiuni(moment,autor,nivel,clasa,felul,descriere,document_tip,document_ref,cabinet_id,firma_id)
                     VALUES ('2026-03-02','om','document','A',%s,%s,'facturi',%s,%s,%s)""",
                  ("POST /tenants/{tenant_id}/facturi/{factura_id}/storno",f"a înregistrat facturi nr. {fid}",str(fid),cabinet,tid))
        rand=ja.lista(c,(["j.cabinet_id=%s"],[cabinet]),{"fel":"storno"})["randuri"][0]
        assert rand["descriere"]=="a stornat factura "+asteptat
    din_sinteza=asistenti_api.jurnal(conn,cabinet,"2026-03-02","2026-03-02")
    assert [r["eticheta"] for r in din_sinteza["evenimente"] if r["tip"]=="factura"]==["Factura "+asteptat]
