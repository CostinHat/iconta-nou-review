-- [17.5-K56] martorii din REVENIRE.md pct. 1 (în afara amprentelor verifica_copia.py): identitatea, legăturile, balanța F1 11/2026,
-- un document obișnuit (F1A18), stornările istorice ale lui F1 și o firmă fără activitate (F4 tenant_9052). Numai citire.
\pset footer off
SELECT 'identitate', current_database(), current_user, host(inet_server_addr()), current_setting('server_version');
SELECT 'scheme_firme', count(*) FROM pg_namespace WHERE nspname ~ '^tenant_[0-9]+$';
SELECT 'tenants', count(*), count(*) FILTER (WHERE activ) FROM public.tenants;
DO $$ DECLARE s text; r record; BEGIN
FOR s IN SELECT nspname FROM pg_namespace WHERE nspname ~ '^tenant_[0-9]+$' ORDER BY 1 LOOP
  EXECUTE format($q$SELECT (SELECT count(*) FROM %1$I.facturi) f, (SELECT count(*) FROM %1$I.factura_linii) fl,
      (SELECT count(*) FROM %1$I.inregistrari) n, (SELECT count(*) FROM %1$I.inregistrari_linii) nl,
      (SELECT count(*) FROM %1$I.miscari_stoc) m, (SELECT count(*) FROM %1$I.extras_linii) e,
      (SELECT count(*) FROM %1$I.facturi WHERE storno_din_id IS NOT NULL) st, (SELECT count(*) FROM %1$I.miscari_stoc WHERE anuleaza_id IS NOT NULL) an,
      (SELECT count(*) FROM %1$I.inregistrari WHERE factura_id IS NOT NULL) nf$q$, s) INTO r;
  RAISE NOTICE 'numaratori % facturi=% linii=% note=% linii_note=% miscari=% extras=% storno_din=% anuleaza=% note_cu_factura=%', s, r.f, r.fl, r.n, r.nl, r.m, r.e, r.st, r.an, r.nf;
END LOOP; END $$;
SELECT 'balanta_F1_2026_11', cont, sum(debit) d, sum(credit) c FROM (
  SELECT l.cont_debit cont, l.suma debit, 0 credit FROM tenant_9049.inregistrari_linii l JOIN tenant_9049.inregistrari i ON i.id=l.inregistrare_id WHERE i.data BETWEEN '2026-11-01' AND '2026-11-30'
  UNION ALL SELECT l.cont_credit, 0, l.suma FROM tenant_9049.inregistrari_linii l JOIN tenant_9049.inregistrari i ON i.id=l.inregistrare_id WHERE i.data BETWEEN '2026-11-01' AND '2026-11-30') x
GROUP BY cont ORDER BY cont;
SELECT 'document_F1A18', id, numar, data_emitere, tert_cui, total, tva, directie FROM tenant_9049.facturi WHERE numar='F1A18';
SELECT 'stornari_F1', f.id, f.numar, f.storno_din_id, o.numar, f.total, o.total, f.tva, o.tva, (SELECT count(*) FROM tenant_9049.factura_linii WHERE factura_id=f.id), (SELECT count(*) FROM tenant_9049.factura_linii WHERE factura_id=o.id)
  FROM tenant_9049.facturi f LEFT JOIN tenant_9049.facturi o ON o.id=f.storno_din_id WHERE f.storno_din_id IS NOT NULL ORDER BY f.id;
SELECT 'firma_fara_activitate_F4', (SELECT count(*) FROM tenant_9052.facturi), (SELECT count(*) FROM tenant_9052.inregistrari), (SELECT count(*) FROM tenant_9052.miscari_stoc);
SELECT 'tabele_K56', table_schema, table_name FROM information_schema.tables WHERE table_name IN
  ('avansuri_bancare_incasate','regularizari_avans_bancar','stornari_facturi','stornari_facturi_linii','cantitati_stornate_linii','retururi_stoc')
  AND table_schema ~ '^tenant_' ORDER BY 2,3;
SELECT 'clasificari', 'tenant_9049', s.stare, count(*) FROM tenant_9049.stornari_facturi s GROUP BY 3 ORDER BY 3;
