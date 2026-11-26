from astrokg.vocab import canonical_from_alias, canonical_from_inspire, load_experiments


def test_inspire_names_map_to_canonical():
    exps = load_experiments()
    assert len(exps) == 10
    assert canonical_from_inspire("KM3Net", exps) == "KM3NeT"   # INSPIRE spells it both ways
    assert canonical_from_inspire("KM3NeT", exps) == "KM3NeT"
    assert canonical_from_inspire("HESS", exps) == "H.E.S.S."
    assert canonical_from_inspire("AUGER", exps) == "Pierre Auger"
    assert canonical_from_inspire("SUPER-KAMIOKANDE", exps) is None  # not in our vocabulary


def test_llm_names_map_to_canonical():
    exps = load_experiments()
    assert canonical_from_alias("IceCube Neutrino Observatory", exps) == "IceCube"
    assert canonical_from_alias("the IceCube Collaboration", exps) == "IceCube"
    assert canonical_from_alias("ANTARES neutrino telescope", exps) == "ANTARES"
    assert canonical_from_alias("Fermi Large Area Telescope", exps) == "Fermi-LAT"
    assert canonical_from_alias("Pierre Auger", exps) == "Pierre Auger"
    assert canonical_from_alias("hess", exps) == "H.E.S.S."
    assert canonical_from_alias("IceCube Upgrade", exps) == "IceCube"   # part of IceCube, no own INSPIRE label
    assert canonical_from_alias("IceCube-Gen2", exps) is None            # planned new observatory, own INSPIRE label
    assert canonical_from_alias("IceTop", exps) == "IceCube"                       # IceCube's surface array
    assert canonical_from_alias("ORCA6", exps) == "KM3NeT"                         # detector stage
    assert canonical_from_alias("ARCA8-19-21", exps) == "KM3NeT"
    assert canonical_from_alias("Fermi Large Area Telescope (LAT)", exps) == "Fermi-LAT"
    assert canonical_from_alias("High Altitude Water Cherenkov (HAWC) observatory", exps) == "HAWC"
    assert canonical_from_alias("LHAASO-KM2A", exps) == "LHAASO"                   # trailing rule must not break KM2A
    assert canonical_from_alias("AugerPrime", exps) is None                        # own INSPIRE label AUGERPRIME
    assert canonical_from_alias("CTAO", exps) is None   # real experiment, not in our vocabulary
