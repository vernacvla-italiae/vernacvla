"""The varieties of Italy and their NLLB-200 language codes.

NLLB-200 already covers seven of them (scn, lij, lmo, vec, fur, srd, oci); for the others, and for
the forms of lmo and oci that differ from the one NLLB learnt (eastern Lombard, Alpine Occitan), a new
language token is added to the tokenizer and its embedding is initialised from the token of
the closest covered language (`seed`), as done for unseen languages in the NLLB literature.
"""

# code: (name, NLLB token, seed token for a new token or None if NLLB has it)
VARIETIES = {
    "scn": ("Sicilian", "scn_Latn", None),
    "lij": ("Ligurian", "lij_Latn", None),
    "lmo": ("Lombard (western)", "lmo_Latn", None),
    "vec": ("Venetian", "vec_Latn", None),
    "fur": ("Friulian", "fur_Latn", None),
    "srd": ("Sardinian", "srd_Latn", None),
    "lld": ("Ladin (Val Badia)", "lld_Latn", "fur_Latn"),
    "lld_gherd": ("Ladin (Gherdëina)", "lld_Latn_gard1241", "fur_Latn"),
    "lld_fassan": ("Ladin (Fassa)", "lld_Latn_fassa", "fur_Latn"),
    "lld_misc": ("Ladin (other varieties)", "lld_Latn_misc", "fur_Latn"),
    "pms": ("Piedmontese", "pms_Latn", "lij_Latn"),
    "nap": ("Neapolitan", "nap_Latn", "scn_Latn"),
    "eml": ("Emilian-Romagnol", "eml_Latn", "lmo_Latn"),
    "alt": ("Altamurano", "alt_Latn", "scn_Latn"),
    "apu": ("Apulian", "apu_Latn", "nap_Latn"),
    "sal": ("Salentino", "sal_Latn", "scn_Latn"),
    "cal": ("Calabrian", "cal_Latn", "scn_Latn"),
    "luc": ("Lucanian", "luc_Latn", "nap_Latn"),
    "abr": ("Abruzzese", "abr_Latn", "nap_Latn"),
    "mol": ("Molisan", "mol_Latn", "nap_Latn"),
    "cit": ("Central Italian", "cit_Latn", "ita_Latn"),
    "cos": ("Corsican", "cos_Latn", "ita_Latn"),
    "grk": ("Griko", "grk_Latn", "scn_Latn"),
    "oci": ("Occitan (Languedocien, as in FLORES)", "oci_Latn", None),
    # added after the first adapters were trained: new tokens go last, so that the indices of the
    # others, which trained adapters refer to, do not change
    "lmo_east": ("Lombard (eastern, LORUNIF spelling)", "lmo_Latn_east2276", "lmo_Latn"),
    "oci_alp": ("Occitan (Alpine valleys of Piedmont)", "oci_Latn_alp", "oci_Latn"),
    "cim": ("Cimbrian (Lusérn)", "cim_Latn", "deu_Latn"),
    "mhn": ("Mòcheno", "mhn_Latn", "deu_Latn"),
    "frp": ("Francoprovençal (Aosta Valley)", "frp_Latn", "fra_Latn"),
    "it": ("Italian", "ita_Latn", None),
    "en": ("English", "eng_Latn", None),
    "es": ("Spanish", "spa_Latn", None),   # only to score Sardinian as LLiMba does
    "fr": ("French", "fra_Latn", None),    # pivot of the Cimbrian Little Prince, aligned with the French original
    "de": ("German", "deu_Latn", None),    # pivot of a few Ladin and Neapolitan texts aligned with German
}

LANG = {k: v[1] for k, v in VARIETIES.items()}
NEW = {v[1]: v[2] for v in VARIETIES.values() if v[2]}
