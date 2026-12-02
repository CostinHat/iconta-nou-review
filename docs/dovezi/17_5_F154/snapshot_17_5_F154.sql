\set ON_ERROR_STOP on
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $$ BEGIN IF current_database() <> 'iconta_test' THEN RAISE EXCEPTION 'Această citire cere iconta_test'; END IF; END $$;
SELECT id, schema_name FROM public.tenants WHERE id IN (105779,105783) ORDER BY id;
SELECT schema_name AS schema_f1 FROM public.tenants WHERE id=105779 \gset
SET LOCAL search_path TO :"schema_f1", public;
SELECT 'AC326-document' AS martor,id,serie,numar,data_emitere,directie,tert_cui,tert_tara,tert_adresa,to_jsonb(facturi)->>'tert_oras' AS oras,to_jsonb(facturi)->>'tert_judet' AS judet,total,tva
FROM facturi WHERE (serie='F1A' AND numar ~ '^0*17$' OR numar ~ '^F1A[ /-]*0*17$') AND data_emitere='2026-10-29';
SELECT 'AC326-documente-octombrie' AS martor,id,serie,numar,directie,data_emitere,tert_tara,total,tva
FROM facturi WHERE data_emitere>='2026-10-01' AND data_emitere<'2026-11-01' ORDER BY directie,data_emitere,id;
SELECT 'AC326/rezultat-rulaje' AS martor,i.status,i.data,i.factura_id,i.id,l.cont_debit,l.cont_credit,l.suma
FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id
WHERE i.data>='2026-10-01' AND i.data<'2026-12-01'
AND (l.cont_debit IN ('4423','4424','4426','4427') OR l.cont_credit IN ('4423','4424','4426','4427'))
ORDER BY i.data,i.id,l.id;
SELECT 'AC327-profil' AS martor,luna_preluare,data_infiintare,(SELECT min(data) FROM inregistrari) AS prima_nota FROM firma_profil WHERE id=1;
SELECT 'AC327-balanta' AS martor,data_referinta,count(*) AS conturi FROM solduri_initiale GROUP BY data_referinta;
SELECT 'AC327-parteneri' AS martor,data_referinta,cont,count(*) AS randuri FROM solduri_parteneri GROUP BY data_referinta,cont ORDER BY data_referinta,cont;
SELECT 'AC327-documente' AS martor,id,data_emitere,numar,tip FROM facturi WHERE tip='preluata' ORDER BY data_emitere,id;
SELECT 'AC338-NIR' AS martor,id,numar,data,transport,metoda_stoc, factura_id,inregistrari_ids,
to_jsonb(nir)->>'cota_tva_transport' AS cota_transport_stocata FROM nir WHERE numar::text='3' AND data='2026-10-19';
SELECT 'AC338-note' AS martor,i.id,i.status,l.cont_debit,l.cont_credit,l.suma FROM nir n
CROSS JOIN LATERAL jsonb_array_elements_text(CASE WHEN jsonb_typeof(to_jsonb(n.inregistrari_ids))='string' THEN (to_jsonb(n.inregistrari_ids)#>>'{}')::jsonb ELSE to_jsonb(n.inregistrari_ids) END) v(id)
JOIN inregistrari i ON i.id=v.id::int JOIN inregistrari_linii l ON l.inregistrare_id=i.id
WHERE n.numar::text='3' AND n.data='2026-10-19' ORDER BY i.id,l.id;
SELECT '606-nota' AS martor,id,data,status,descriere FROM inregistrari WHERE id=171;
SELECT '691-documente' AS martor,id,serie,numar,data_emitere,tert_nume,total FROM facturi WHERE id IN (67,68) ORDER BY id;
-- Identificarea schemei F5 provine din directorul tenant, nu din numărul firmei.
SELECT schema_name AS schema_f5 FROM public.tenants WHERE id=105783 \gset
SET LOCAL search_path TO :"schema_f5", public;
SELECT 'AC339' AS martor,s.id,s.nume,h.valabil_din,h.salariu_brut,s.functie_baza,s.persoane_intretinere,
s.data_nastere,s.copii_scolarizati,s.part_time,s.ore_zi FROM salariati s
LEFT JOIN LATERAL (SELECT valabil_din,salariu_brut FROM salariu_istoric
 WHERE salariat_id=s.id AND valabil_din <= DATE '2026-11-30' ORDER BY valabil_din DESC LIMIT 1) h ON TRUE
WHERE s.nume ILIKE '%Ionescu%';
ROLLBACK;
