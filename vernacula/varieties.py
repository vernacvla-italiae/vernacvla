"""The varieties of Italy and their NLLB-200 language codes.

NLLB-200 already covers six of them (scn, lij, lmo, vec, fur, srd); for the others a new
language token is added to the tokenizer and its embedding is initialised from the token of
the closest covered language (`seed`), as done for unseen languages in the NLLB literature.
"""

# code: (name, NLLB token, seed token for a new token or None if NLLB has it)
VARIETIES = {
    "scn": ("Sicilian", "scn_Latn", None),
    "lij": ("Ligurian", "lij_Latn", None),
    "lmo": ("Lombard", "lmo_Latn", None),
    "vec": ("Venetian", "vec_Latn", None),
    "fur": ("Friulian", "fur_Latn", None),
    "srd": ("Sardinian", "srd_Latn", None),
    "lld": ("Ladin", "lld_Latn", "fur_Latn"),
    "pms": ("Piedmontese", "pms_Latn", "lij_Latn"),
    "nap": ("Neapolitan", "nap_Latn", "scn_Latn"),
    "eml": ("Emilian-Romagnol", "eml_Latn", "lmo_Latn"),
    "alt": ("Altamurano", "alt_Latn", "scn_Latn"),
    "it": ("Italian", "ita_Latn", None),
    "en": ("English", "eng_Latn", None),
}

LANG = {k: v[1] for k, v in VARIETIES.items()}
NEW = {v[1]: v[2] for v in VARIETIES.values() if v[2]}
