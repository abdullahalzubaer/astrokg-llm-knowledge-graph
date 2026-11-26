from astrokg.metrics import bootstrap_f1, counts, prf


def test_counts_and_prf():
    # INSPIRE says IceCube; the model says IceCube + Fermi-LAT -> P 0.5, R 1.0
    row = counts({"IceCube", "Fermi-LAT"}, {"IceCube"})
    assert row == (1, 1, 0)
    p, r, f = prf([row])
    assert (p, r) == (0.5, 1.0) and abs(f - 2 / 3) < 1e-9
    assert prf([counts(set(), {"IceCube"})]) == (0.0, 0.0, 0.0)   # failure = empty answer


def test_bootstrap_interval_contains_f1():
    rows = [(1, 0, 0)] * 90 + [(0, 1, 1)] * 10
    lo, hi = bootstrap_f1(rows)
    assert lo <= prf(rows)[2] <= hi
