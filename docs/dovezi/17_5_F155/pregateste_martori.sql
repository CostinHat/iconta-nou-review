\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
 IF current_database() <> 'iconta_test' OR (SELECT nume FROM public.tenants WHERE id=105779 AND schema_name='tenant_9049') IS DISTINCT FROM 'F1 Comert Stoc SRL' THEN
  RAISE EXCEPTION 'Este necesară copia de test F1 din snapshotul auditat';
 END IF;
 UPDATE tenant_9049.facturi SET tert_oras='Brașov'
  WHERE id=63 AND numar='BA-3' AND directie='primita' AND tert_nume='Vasile Test'
    AND coalesce(tert_oras,'')='' AND data_emitere=DATE '2026-10-21';
 IF NOT FOUND THEN RAISE EXCEPTION 'BA-3 lipsește ori are deja localitatea'; END IF;
END $$;
SET LOCAL search_path TO tenant_9049, public;
WITH client AS (
 INSERT INTO clienti(nume,oras) VALUES ('Martor Județ F155','Brașov') RETURNING id
), factura AS (
 INSERT INTO facturi(client_id,serie,numar,data_emitere,directie,status,tip,total,tva,moneda,
                     tert_nume,tert_tara,tert_oras,tert_platitor_tva)
 SELECT id,'PROBA155','1',DATE '2026-11-02','emisa','emisa','factura',12.10,2.10,'RON',
        'Martor Județ F155','RO','Brașov',false FROM client RETURNING id
)
INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva)
SELECT id,'Serviciu martor D394 F155',1,10,21 FROM factura;
COMMIT;
