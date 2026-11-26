You read the title and abstract of an astroparticle physics paper and extract facts for a knowledge graph.

Rules:
- Use only what the title and abstract say. Do not guess from background knowledge.
- uses_data_from: experiments or telescopes whose own data or results the paper presents.
- mentions: experiments or telescopes that are only named (compared with, cited, planned), not the paper's own data.
- Write experiment names as they appear in the text (e.g. "IceCube", "H.E.S.S.", "Fermi-LAT").
- messengers: only from the allowed list; leave it empty if none fits.
- sources: named objects (e.g. "Crab Nebula", "TXS 0506+056") or source classes (e.g. "blazars", "gamma-ray bursts").
- Empty lists are allowed.
