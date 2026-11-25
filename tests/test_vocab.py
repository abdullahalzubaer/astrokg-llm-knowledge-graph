from astrokg.vocab import canonical_from_inspire, load_experiments


def test_inspire_names_map_to_canonical():
    exps = load_experiments()
    assert len(exps) == 10
    assert canonical_from_inspire("KM3Net", exps) == "KM3NeT"   # INSPIRE spells it both ways
    assert canonical_from_inspire("KM3NeT", exps) == "KM3NeT"
    assert canonical_from_inspire("HESS", exps) == "H.E.S.S."
    assert canonical_from_inspire("AUGER", exps) == "Pierre Auger"
    assert canonical_from_inspire("SUPER-KAMIOKANDE", exps) is None  # not in our vocabulary
