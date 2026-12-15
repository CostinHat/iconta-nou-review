# Calibrarea alertei de acces anormal (F202) pe trafic real

**Versiunea 1.0 · 15 decembrie 2026** · detectorul: `core/alerta_acces.py` (cron la 15 min) · temei: GDPR art. 32 alin. (1) lit. d) și pregătirea art. 33

> Statutul: **metoda și decizia de calibrare scrise; măsurarea pe producție o face operatorul**. Datele cabinetului real nu se citesc din lot (CLAUDE.md §7); interogarea de mai jos dă numai agregate anonime.

## 1. Ce măsoară detectorul azi

Pe fereastra ultimelor `ACCES_FEREASTRA_MIN` minute (10), numără pentru fiecare utilizator, în `public.audit_log`: firmele distincte atinse și acțiunile. Alertează (fără să blocheze) când un utilizator atinge **≥ 8 firme** (`ACCES_PRAG_TENANTI`) **sau ≥ 300 de acțiuni** (`ACCES_PRAG_ACTIUNI`); o alertă pe utilizator la cel mult 60 de minute (`ACCES_DEDUP_MIN`, deduplicare persistentă). Excluse: cererile de pornire ale ecranelor și pollingul (`core/audit_automat.sql_actiune_omului`) și cabinetele marcate „de test” în Panou Admin. Pragurile 8 / 300 / 10 min au fost **ghicite** la livrare (`LANSARE.md`, secțiunea 1).

## 2. Ce s-a măsurat până acum (arhitect, 07–14.12.2026)

44.221 de rânduri în 7 zile; maximul **orar** 3.282 de acțiuni și 6 firme pe oră, la utilizatori diferiți. Maximele orare **nu se convertesc prin împărțire** în praguri pe 10 minute: activitatea vine în rafale (o generare de declarație, un import), deci un vârf de 10 minute poate fi mult peste o șesime din vârful orar. Trebuie măsurate chiar ferestrele detectorului.

## 3. Măsurarea pe ferestrele reale (operatorul, pe producție, numai agregate)

Interogarea de mai jos (numai citire) reproduce exact populația detectorului — aceleași excluderi — pe ferestre glisante de 10 minute aliniate la rulările cronului (la 15 minute) și pe ferestre fixe de 10 minute, pe ultimele 30 de zile. Nu întoarce identificatori: numai distribuții.

```sql
-- parametri: :zile (30), :fereastra (10); predicatul omului ca în core/audit_automat.py (EXACTE, LIKE_SPV)
WITH l AS (
  SELECT l.user_id, l.tenant_id, l.created_at
    FROM public.audit_log l
    LEFT JOIN public.users u ON u.id = l.user_id
    LEFT JOIN public.accounting_firms f ON f.id = u.accounting_firm_id
   WHERE l.created_at > now() - make_interval(days => :zile) AND l.user_id IS NOT NULL
     AND l.actiune <> ALL(:exacte) AND l.actiune NOT LIKE :like_spv
     AND NOT COALESCE(f.de_test, false)),
f AS (   -- ferestre fixe de :fereastra minute, pe utilizator
  SELECT user_id, date_bin(make_interval(mins => :fereastra), created_at, timestamp '2026-01-01') AS fer,
         count(DISTINCT tenant_id) AS firme, count(*) AS actiuni
    FROM l GROUP BY 1, 2)
SELECT count(*)                                              AS ferestre_cu_activitate,
       count(DISTINCT user_id)                               AS utilizatori,
       percentile_disc(ARRAY[0.5,0.9,0.99,0.999]) WITHIN GROUP (ORDER BY firme)   AS firme_p50_p90_p99_p999,
       max(firme)                                            AS firme_max,
       percentile_disc(ARRAY[0.5,0.9,0.99,0.999]) WITHIN GROUP (ORDER BY actiuni) AS actiuni_p50_p90_p99_p999,
       max(actiuni)                                          AS actiuni_max,
       count(*) FILTER (WHERE firme >= 8 OR actiuni >= 300)  AS ferestre_peste_pragurile_actuale
  FROM f;
```

Se rulează din `psql` pe producție de operator, cu valorile `EXACTE` și `LIKE_SPV` din `core/audit_automat.py`. Se consemnează (secțiunea 5): populația (ferestre, utilizatori, zile), distribuția, numărul de ferestre peste pragurile actuale și numărul de alerte trimise efectiv în aceeași perioadă (`public.alerte_acces_dedup`, numai numărul).

## 4. Regula de decizie

- **Pragul de firme** = cel mai mic întreg peste **max(p99,9 observat × 2; maximul observat + 2)**; nu coboară sub 5 (un asistent cu portofoliu mic nu trebuie să declanșeze alerta la o zi normală) și nu urcă peste 15 fără motiv scris.
- **Pragul de acțiuni** = rotunjirea în sus la sută a **max(p99,9 × 2; maximul observat × 1,2)**.
- **Fereastra** rămâne 10 minute (cronul rulează la 15: fereastra mai mică decât intervalul lasă goluri; mai mare diluează rafala) — se schimbă numai dacă distribuția arată că alertele valide ar fi prinse doar pe alt interval.
- **Deduplicarea** rămâne 60 de minute dacă nu există alerte repetate pentru același utilizator în aceeași oră; altfel se mărește la 120.
- Dacă pragurile calculate sunt **mai mici sau egale** cu cele actuale, se păstrează 8 / 300 / 10 (mai strict nu e scopul calibrării; alertele false costă atenție). Dacă sunt mai mari, se trec în mediul jobului (`ACCES_PRAG_TENANTI`, `ACCES_PRAG_ACTIUNI`), fără schimbare de cod.
- **Efectul**: pe un interval rezervat de control (ultimele 7 zile, neincluse la calcul), se numără ferestrele care ar fi alertat cu pragurile vechi și cu cele noi; decizia se consemnează cu ambele cifre.

## 5. Decizia (de completat de operator)

| Câmp | Valoare |
|---|---|
| Perioada măsurată / intervalul de control | |
| Ferestre, utilizatori | |
| Firme p50 / p90 / p99 / p99,9 / max | |
| Acțiuni p50 / p90 / p99 / p99,9 / max | |
| Ferestre peste 8 / 300 (calcul / control) | |
| Praguri alese (firme / acțiuni / fereastră / dedup) și motivul | |
| Alerte pe intervalul de control: vechi → nou | |
| Data aplicării, cine a aplicat | |

Pragurile se pot menține cu dovada de mai sus. Până la completarea acestui tabel, F202 rămâne pe 8 / 300 / 10 (poziția AC661 rămâne deschisă pe pasul operatorului).
