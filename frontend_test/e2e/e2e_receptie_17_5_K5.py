"""REAL pe copia izolată S8. Aceleași aserțiuni pe baza publicată și pe candidatul K5."""
from contextlib import contextmanager, closing
from datetime import date
import os
from urllib.parse import urlsplit

import psycopg2
import pytest
from playwright.sync_api import expect
from conftest import BAZA, sesiune
from core import mediu_test
from e2e_pilot_17_5_F157 import F1, F5, firm, home, window
from e2e_pilot_17_5_V import verdict_real
from e2e_reorganizare_17_5_S1 import SEF


@contextmanager
def pagina(browser, lat):
    mediu_test.verifica()
    assert urlsplit(BAZA).hostname in ("localhost", "127.0.0.1", "::1")
    context = browser.new_context(viewport={"width":lat,"height":590 if lat==603 else 768},
                                  timezone_id="Europe/Bucharest",service_workers="block")
    try:
        context.add_init_script(sesiune(SEF))
        yield context.new_page()
    finally:
        context.close()


@pytest.mark.parametrize("lat,pas",[(603,"b.1"),(1366,"b.2")],ids=["b.1","b.2"])
def test_schimba_firma_cu_ajutor(browser, lat, pas):
    with pagina(browser,lat) as pg:
        firm(pg,F1)
        w=window(pg)
        w.locator('[data-schimba-firma]').click()
        titlu=w.locator('h2.pf-titlu')
        expect(titlu).to_contain_text('Alege firma')
        with verdict_real(pas):
            ajutor=titlu.get_by_role('button',name='Ajutor',exact=True)
            assert ajutor.count()==1, 'X05: lipsește ajutorul din Alege firma'
            ajutor.click()
            expect(window(pg).locator('.aj-continut')).to_contain_text('caută după nume sau CUI')
            pg.keyboard.press('Escape')
            lista=w.locator('[data-alege-firma]')
            lista.get_by_role('searchbox').fill(F5)
            lista.get_by_role('row').filter(has_text=F5).get_by_role('button',name='Deschide').click()
            expect(w.locator('.fir-firma-nume')).to_have_text(F5)


@pytest.mark.parametrize("pas",["b.3"])
def test_factura_unica_pe_bon(pas):
    from core import facturi_api
    mediu_test.verifica()
    with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as conn, conn.cursor() as cur:
        cur.execute('SELECT current_database(),current_user,host(inet_server_addr())')
        baza,rol,adresa=cur.fetchone()
        if (baza,rol)!=('iconta_test','iconta_test_user') or adresa not in ('127.0.0.1','::1'):
            raise RuntimeError('Copie de test neidentificată')
        cur.execute('SET LOCAL search_path TO tenant_9049, public')
        cur.execute("SELECT numar FROM facturi WHERE bon_fiscal_nr='0002' AND bon_fiscal_data='2026-10-22'")
        assert ('F1A13',) in cur.fetchall(), 'Snapshotul cere F1A13'
        def emite(numar,bon):
            return facturi_api.creeaza_factura(conn,numar,'2026-10-22','emisa',
                [dict(descriere='Serviciu proba K5',cantitate=1,pret_unitar=1,cota_tva=21,um='buc',cont_venit='704')],
                tert_nume='Client alternativ de test',tert_cui='RO14399840',status='emisa',serie='K5',
                bon_fiscal_nr=bon,bon_fiscal_data='2026-10-22')
        cur.execute('SELECT count(*) FROM facturi')
        inainte=cur.fetchone()
        with verdict_real(pas):
            try:
                emite('K5-254','0002')
            except ValueError as exc:
                assert 'F1A13' in str(exc),str(exc)
            else:
                raise AssertionError('F254: a doua factură a fost acceptată')
            cur.execute('SELECT count(*) FROM facturi')
            assert cur.fetchone()==inainte
            assert emite('K5-DISTINCT','0998')['factura_id']
        # Închiderea conexiunii abandonează tranzacția, inclusiv în caz de refuz.


@pytest.mark.parametrize("pas",["b.4"])
def test_invitatie_cu_email_invalid(browser,pas):
    with pagina(browser,603) as pg:
        home(pg)
        card=pg.locator("button.cab-card:has([data-cheie='asistenti'])")
        if not card.is_visible():
            pg.locator('.cab-grila > .firme-grup .firme-grup-btn[aria-expanded="false"]').first.click()
        card.click()
        w=window(pg)
        w.locator('#asi-adauga').click()
        w.locator('#asi-email').fill('ana@@test')
        w.locator('#asi-email').press('Tab')
        with verdict_real(pas):
            expect(w.locator('#asi-trimite')).to_be_disabled(timeout=1800)
            assert not w.locator('#asi-lista:visible').count()
