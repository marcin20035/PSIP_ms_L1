"""Bezpieczny test arytmetyki IOP (nie korzysta z PostGIS)."""
# Tekst dokumentacji.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
import importlib.util
# Udostępnia importlib.util.
import math
# Udostępnia math.

p = Path(__file__).parent / 'app' / 'python' / 'iop_passability.py'
# Zapisuje wynik w p. Oblicza Path(__file__).parent / 'app' / 'python' / 'iop_passability.py'.
spec = importlib.util.spec_from_file_location('iop_passability', p)
# Zapisuje wynik w spec. Wywołuje importlib.util.spec_from_file_location z podanymi argumentami.
module = importlib.util.module_from_spec(spec)
# Zapisuje wynik w module. Wywołuje importlib.util.module_from_spec z podanymi argumentami.
spec.loader.exec_module(module)
# Wywołuje spec.loader.exec_module z podanymi argumentami.
rows, n = module.read_config()
# Zapisuje wynik w (rows, n). Wywołuje module.read_config z podanymi argumentami.
assert len(rows) == 64
# Kontroluje założenie len(rows) == 64. Przy niespełnieniu zgłasza AssertionError.
assert n == 19
# Kontroluje założenie n == 19. Przy niespełnieniu zgłasza AssertionError.
assert sum(r['geom_kind'] == 'polygon' for r in rows) == 34
# Kontroluje założenie sum((r['geom_kind'] == 'polygon' for r in rows)) == 34. Przy niespełnieniu zgłasza AssertionError.
assert sum(r['geom_kind'] == 'line' for r in rows) == 20
# Kontroluje założenie sum((r['geom_kind'] == 'line' for r in rows)) == 20. Przy niespełnieniu zgłasza AssertionError.
assert sum(r['geom_kind'] == 'point' for r in rows) == 10
# Kontroluje założenie sum((r['geom_kind'] == 'point' for r in rows)) == 10. Przy niespełnieniu zgłasza AssertionError.
assert math.isclose(sum(r['effective_weight'] for r in rows), n, abs_tol=1e-10)
# Kontroluje założenie math.isclose(sum((r['effective_weight'] for r in rows)), n, abs_tol=1e-10). Przy niespełnieniu zgłasza AssertionError.
lookup = {r['layer']: r for r in rows}
# Zapisuje wynik w lookup. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
for layer, expected in [('ot_ptlz_a', -0.8), ('ot_ptwp_a', -1), ('ot_skdr_l', 0.7)]:
# Pobiera kolejno elementy z [('ot_ptlz_a', -0.8), ('ot_ptwp_a', -1), ('ot_skdr_l', 0.7)] i podstawia pod (layer, expected).
    assert lookup[layer]['ivrf'] == expected
    # Kontroluje założenie lookup[layer]['ivrf'] == expected. Przy niespełnieniu zgłasza AssertionError.

# Wszystkie wartości znormalizowane = 0 daje neutralny wynik 0.
assert math.isclose(sum(0.0 * r['ivrf'] * r['effective_weight'] for r in rows)/n, 0.0)
# Kontroluje założenie math.isclose(sum((0.0 * r['ivrf'] * r['effective_weight'] for r in rows)) / n, 0.0). Przy niespełnieniu zgłasza AssertionError.
# Przy maksymalnych nasyceniach wynik pozostaje w [-1,1].
maximum_raw = sum(r['ivrf'] * r['effective_weight'] for r in rows)/n
# Zapisuje wynik w maximum_raw. Oblicza sum((r['ivrf'] * r['effective_weight'] for r in rows)) / n.
assert -1.0 <= maximum_raw <= 1.0
# Kontroluje założenie -1.0 <= maximum_raw <= 1.0. Przy niespełnieniu zgłasza AssertionError.
# Zmiana dróg zwiększa wynik, zmiana lasów zmniejsza wynik.
# [NAUKA] Funkcja score grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: features.
# Ważne wywołania w tym bloku: sum, float, features.get.
def score(features):
# Definiuje funkcję score. Ciało wykona się przy wywołaniu.
    return sum(float(features.get(r['layer'], 0)) * r['ivrf'] * r['effective_weight'] for r in rows) / n
    # Kończy funkcję i zwraca sum((float(features.get(r['layer'], 0)) * r['ivrf'] * r['effective_weight'] for r in rows)) / n. Oblicza sum((float(features.get(r['layer'], 0)) * r['ivrf'] * r['effective_weight'] for r in rows)) / n.
assert score({'ot_skdr_l': 1}) > score({})
# Kontroluje założenie score({'ot_skdr_l': 1}) > score({}). Przy niespełnieniu zgłasza AssertionError.
assert score({'ot_ptlz_a': 1}) < score({})
# Kontroluje założenie score({'ot_ptlz_a': 1}) < score({}). Przy niespełnieniu zgłasza AssertionError.
assert score({'ot_ptwp_a': 1}) < score({})
# Kontroluje założenie score({'ot_ptwp_a': 1}) < score({}). Przy niespełnieniu zgłasza AssertionError.
# SQL każdej siatki zawiera dokładnie 64 kolumny normalizacji.
for res in (7,8,9):
# Pobiera kolejno elementy z (7, 8, 9) i podstawia pod res.
    query = module.make_create_sql(res, rows, n)
    # Zapisuje wynik w query. Wywołuje module.make_create_sql z podanymi argumentami.
    assert query.count('AS "norm_') == 64
    # Kontroluje założenie query.count('AS "norm_') == 64. Przy niespełnieniu zgłasza AssertionError.
    assert f'grid."agg_h3_r{res}"' in query
    # Kontroluje założenie f'grid."agg_h3_r{res}"' in query. Przy niespełnieniu zgłasza AssertionError.
    assert f'grid."iop_r{res}"' in query
    # Kontroluje założenie f'grid."iop_r{res}"' in query. Przy niespełnieniu zgłasza AssertionError.
print('OK: 64 warstwy / 19 aktywnych / 3 poziomy H3 / wzór IOP i SQL.')
# Wyświetla komunikat lub wynik.
