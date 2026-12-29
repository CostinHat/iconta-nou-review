from datetime import date
from decimal import Decimal as D
import pytest
from core import abonament as a, facturare_cabinete as f
from core.test_facturare_cabinete import c,q
def test_matrice():
    for n in range(121):
        tarif=sum(10 if i<=20 else 8 if i<=50 else 6 for i in range(1,n+1))
        for x in range(28,34):
            for y in range(28,34):
                t=a.factura(date(2027,1,1),date(2026,12,16),n,{1:x,2:y})
                assert a.total(t)==tarif+D(max(x-30,0)+max(y-30,0))/5
        for m in range(13):
            p=D(tarif)*D('10.20')
            assert a.plata_anuala(n,a.GRILE[0].trepte)==p
            assert a.restituire_anuala(p,m,n,a.GRILE[0].trepte)==max(0,p-tarif*m)
@pytest.mark.parametrize('i',[1,99999,100000,99999999,100000000,2147483647])
def test_cod(c,i):
    from core import migrare_17_5_z28 as m   # [17.5-Z28] migrarea codului de plată intră în migrarea lotului (o singură operație)
    m.aplica_cod_plata(c); m.aplica_cod_plata(c); assert m.verifica_cod_plata(c)
    q(c,"INSERT INTO accounting_firms(id,nume) VALUES (%s,'Z25 TEST')",i)
    f.asigura_abonament(c.cursor(),i)
    cod=q(c,'SELECT cod_plata FROM abonament_cabinet WHERE cabinet_id=%s',i)[0]['cod_plata']
    assert f.coduri_din_text('OP '+cod)==[cod]
    assert not f.coduri_din_text(cod+'000000')
