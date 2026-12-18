# -*- coding: utf-8 -*-
"""core/repo_ajustari_fiscale.py — SQL-ul lui `core/ajustari_fiscale.py` (deficiența 378, 18.10.2026): tabelul `ajustari_fiscale` al
firmei. Rândurile se întorc ca tupluri și pe cursorul dict (`core/test_coloane_numite.py`).

[deficiența 404, lotul 9, decizia Costin „Da, automat”] Ajustarea scrisă automat dintr-o notă (lipsa neimputabilă de la inventar) poartă
`inregistrare_id`: intră în cumul numai cu nota VALIDATĂ — la fel ca rd.1–7, care se iau din notele validate —, deci nota în ciornă sau
respinsă la validare nu mută impozitul; ștergerea notei o șterge (ON DELETE CASCADE, `core/migrare_avans_nir_ajustare_nota.py`). Cea
scrisă de om (`inregistrare_id` NULL) intră ca până acum.

[17.5-K64, AC886] Ajustarea notei «fără document justificativ» (P33) iese din calcul numai când stornarea ei, legată EXPLICIT de linia
extrasului (`extras_linii.alocari.corectie_justificata`: `original_id` = nota ajustării, `storno_id` = stornarea), e VALIDATĂ în aceeași
schemă: cât stornarea e ciornă, cei 65 lei rămân în P33; după validare ies o singură dată (condiție, nu scriere — reluarea validării nu mai
scade nimic). Rândul rămâne în tabel, cu identitatea lui, pentru audit."""


def _q(schema):
    return '"%s".' % str(schema).strip('"') if schema else ""


def _t(r):
    return tuple(r.values()) if isinstance(r, dict) else tuple(r)


def _stornata_validat(schema):
    """Condiția SQL «nota ajustării `a` are stornarea legată explicit de linia extrasului, validată» (AC886)."""
    return ("EXISTS (SELECT 1 FROM %sextras_linii el JOIN %sinregistrari s "
            "ON s.id::text = el.alocari->'corectie_justificata'->>'storno_id' AND s.status = 'validata' "
            "WHERE el.alocari->'corectie_justificata'->>'original_id' = a.inregistrare_id::text)" % (_q(schema), _q(schema)))


def lista(cur, schema, an):
    """(id, an, trim, rand, suma, descriere, document, inregistrare_id, nota_validata). `nota_validata` e falsă și când stornarea legată
    explicit a notei e validată (AC886): ajustarea rămâne în listă, în afara calculului."""
    cur.execute("SELECT a.id, a.an, a.trim, a.rand, a.suma, a.descriere, a.document, a.inregistrare_id, "
                "((SELECT i.status = 'validata' FROM %sinregistrari i WHERE i.id = a.inregistrare_id) AND NOT %s) AS nota_validata "
                "FROM %sajustari_fiscale a WHERE a.an = %%s ORDER BY COALESCE(a.trim, 0), a.rand, a.id"
                % (_q(schema), _stornata_validat(schema), _q(schema)), (an,))
    return [_t(r) for r in cur.fetchall()]


def adauga(cur, schema, an, trim, rand, suma, descriere, document, user_id, inregistrare_id=None):
    cur.execute("INSERT INTO %sajustari_fiscale (an, trim, rand, suma, descriere, document, creat_de, inregistrare_id) "
                "VALUES (%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s) RETURNING id" % _q(schema),
                (an, trim, rand, suma, descriere, document, user_id, inregistrare_id))
    return _t(cur.fetchone())[0]


def sterge(cur, schema, ajustare_id):
    cur.execute("DELETE FROM %sajustari_fiscale WHERE id = %%s" % _q(schema), (ajustare_id,))
    return cur.rowcount == 1


def cumulat(cur, schema, an, pana_la_trim):
    cur.execute("SELECT a.rand, COALESCE(SUM(a.suma), 0) AS suma FROM %sajustari_fiscale a WHERE a.an = %%s "
                "AND (a.trim IS NULL OR a.trim <= %%s) AND (a.inregistrare_id IS NULL OR EXISTS (SELECT 1 FROM %sinregistrari i "
                "WHERE i.id = a.inregistrare_id AND i.status = 'validata') AND NOT %s) GROUP BY a.rand"
                % (_q(schema), _q(schema), _stornata_validat(schema)), (an, pana_la_trim))
    return [_t(r) for r in cur.fetchall()]
