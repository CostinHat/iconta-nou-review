-- 17.5-L22 (aceeași migrare core/migrare_17_5_l2.py, digest a54ca99c…) · REVENIRE.md: curățarea obiectelor introduse de core/migrare_17_5_l2.py (absente din ținta S8), o singură tranzacție, RESTRICT.
-- O diferență neprevăzută (un obiect în plus care depinde de ele) oprește tranzacția: rollback și inventar pentru arhitect.
\set ON_ERROR_STOP on
BEGIN;
DROP TRIGGER operatori_la_cont_nou ON public.users RESTRICT;
DROP TRIGGER operatori_la_redenumire ON public.users RESTRICT;
DROP TRIGGER operatori_la_stergere ON public.users RESTRICT;
DROP TABLE public.jurnal_activare RESTRICT;
DROP TABLE public.jurnal_actiuni RESTRICT;
DROP TABLE public.operator_nume RESTRICT;
DROP TABLE public.operatori RESTRICT;
DROP SEQUENCE public.operator_cod_seq RESTRICT;
DROP FUNCTION public.jurnal_actiuni_numai_adaugare() RESTRICT;
DROP FUNCTION public.operatori_cod_permanent() RESTRICT;
DROP FUNCTION public.operatori_la_cont_nou() RESTRICT;
DROP FUNCTION public.operatori_la_redenumire() RESTRICT;
DROP FUNCTION public.operatori_la_stergere() RESTRICT;
DROP FUNCTION public.operator_nume_cont(public.users) RESTRICT;
COMMIT;
