-- [17.5-K56] REVENIRE.md pct. 4 pe COPIA DE TEST: scoate obiectele migrării K56 din fiecare firmă (o tranzacție, RESTRICT: un obiect
-- străin dependent oprește tot), ca restaurarea nativă (pg_restore --clean) a dumpului de dinaintea operației să poată înlocui facturile.
-- Nu se rulează niciodată pe producție (revenirea producției nu e automată: REVENIRE.md pct. 5).
\set ON_ERROR_STOP 1
BEGIN;
DO $$ DECLARE s text; BEGIN
  IF current_database() <> 'iconta_test' THEN RAISE EXCEPTION 'revenirea K56 se face numai pe iconta_test'; END IF;
  FOR s IN SELECT nspname FROM pg_namespace WHERE nspname ~ '^tenant_[0-9]+$' ORDER BY 1 LOOP
    EXECUTE format('DROP TABLE IF EXISTS %1$I.retururi_stoc, %1$I.stornari_facturi_linii, %1$I.cantitati_stornate_linii, %1$I.stornari_facturi, '
                   '%1$I.regularizari_avans_bancar, %1$I.avansuri_bancare_incasate RESTRICT', s);
    EXECUTE format('DROP FUNCTION IF EXISTS %1$I.consuma_avans_bancar(), %1$I.consuma_cantitate_stornata(), %1$I.pastreaza_legatura_contabila(), '
                   '%1$I.valideaza_returul_de_stoc(), %1$I.valideaza_sursa_stornarii() RESTRICT', s);
  END LOOP;
END $$;
COMMIT;
