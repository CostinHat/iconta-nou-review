\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
 IF current_database() <> 'iconta_test' OR (SELECT nume FROM public.tenants WHERE id=105779 AND schema_name='tenant_9049') IS DISTINCT FROM 'F1 Comert Stoc SRL' THEN
  RAISE EXCEPTION 'Este necesară copia de test F1 din snapshotul auditat';
 END IF;
 IF NOT EXISTS (SELECT 1 FROM tenant_9049.facturi WHERE id=63 AND numar='BA-3' AND tert_oras='Brașov')
    OR NOT EXISTS (SELECT 1 FROM tenant_9049.facturi f JOIN tenant_9049.clienti c ON c.id=f.client_id
      JOIN tenant_9049.factura_linii l ON l.factura_id=f.id WHERE f.id=76 AND f.serie='PROBA155' AND f.numar='1' AND f.data_emitere=DATE '2026-11-02' AND c.id=2 AND c.nume='Martor Județ F155' AND l.id=80)
 THEN RAISE EXCEPTION 'Sursa nu corespunde documentului din F155'; END IF;
 DELETE FROM tenant_9049.factura_linii WHERE id=80 AND factura_id=76;
 DELETE FROM tenant_9049.facturi WHERE id=76 AND serie='PROBA155' AND client_id=2;
 DELETE FROM tenant_9049.clienti WHERE id=2 AND nume='Martor Județ F155';
END $$;
DO $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM public.tenants WHERE id=105785 AND schema_name='tenant_9055' AND nume='F6 Migrare Test SRL')
    OR NOT EXISTS (SELECT 1 FROM tenant_9055.firma_profil WHERE platitor_tva)
    OR EXISTS (SELECT 1 FROM tenant_9055.facturi WHERE serie='PROBA156')
    OR EXISTS (SELECT 1 FROM tenant_9049.facturi WHERE data_emitere >= DATE '2026-11-01' AND data_emitere < DATE '2026-12-01')
 THEN RAISE EXCEPTION 'Starea inițială nu corespunde martorului F156'; END IF;
END $$;
SET LOCAL search_path TO tenant_9055, public;
WITH client AS (
 INSERT INTO clienti(nume,oras) VALUES ('Martor Județ F156','Brașov') RETURNING id
), factura AS (
 INSERT INTO facturi(client_id,serie,numar,data_emitere,data_scadenta,directie,status,tip,total,tva,moneda,
                     tert_nume,tert_tara,tert_oras,tert_platitor_tva)
 SELECT id,'PROBA156','1',DATE '2026-11-02',DATE '2026-12-02','emisa','emisa','factura',12.10,2.10,'RON',
        'Martor Județ F156','RO','Brașov',false FROM client RETURNING id
)
INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva)
SELECT id,'Serviciu martor D394 F156',1,10,21 FROM factura;
COMMIT;
