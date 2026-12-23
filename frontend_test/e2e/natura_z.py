# -*- coding: utf-8 -*-
"""[C479] «Ce s-a vândut» pe Raport Z: pasul contabilului dinaintea generării sau a importului. La firma fără cont de venit ales nu se
propune nimic, deci omul alege; o propunere deja pusă din contul firmei rămâne. PFA în partidă simplă nu are câmpul."""


def alege(pg, natura="marfuri"):
    camp = pg.locator("#z-natura")
    if camp.count() and not camp.input_value():
        pg.select_option("#z-natura", natura)


def butonul_cere_sumele(pg, total):
    """[17.5-F154, AC322] numerar + card diferit de total: „Generează notă” stă inactiv, iar motivul de lângă el spune suma care trebuie atinsă."""
    pg.wait_for_function("(t) => { const b = document.querySelector('#z-salveaza'), w = b && b.closest('.fereastra-overlay');"
                         " return w && b.getAttribute('aria-disabled') === 'true' && w.innerText.includes('Numerar și Card, împreună ' + t + ' lei'); }",
                         arg=total, timeout=20000)
