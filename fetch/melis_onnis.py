"""Campidanese headwords with their Italian equivalents, from the digital version of the Fueddariu
sardu campidanesu-italianu of Giovanni Melis Onnis published in the GitHub repository
pikkettolus9/dizionario-campidanese (a JSON list of {"sardo", "italiano"} built from the first line
of each entry of the printed dictionary).

    python fetch/melis_onnis.py <data> [--download]

Only the first line of each entry was transcribed, so the Italian is often cut in the middle of a
word ("gimitoriu", "camposanto, cimite-") or runs into an etymology or a phrase after a dash
("spediri", "spedire – lat. EXPEDIO"). The Italian is cut at the first dash, a word broken at the
end of the line is dropped together with what follows, and each of the first 2 equivalents left
is a pair; headwords that are proper names or abbreviations, and Italian sides with
abbreviations ("prov.", "sp.", "fig."), are left out. Single words: clean=0, group =
melis-<headword>.
"""
import gzip, json, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "melis-onnis")
RAW = os.path.join(D, "raw", "dizionario.json.gz")
URL = ("https://raw.githubusercontent.com/pikkettolus9/dizionario-campidanese/"
       "ea2ed865bb53413332f8a086972767e0bda91e22/dizionario.json")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with gzip.open(RAW, "wb") as f:
        f.write(urllib.request.urlopen(req, timeout=120).read())


def rows():
    for e in json.load(gzip.open(RAW, "rt", encoding="utf-8")):
        srd, ita = e["sardo"].strip(), e["italiano"].strip()
        if not srd or not srd[0].isupper() or " " in srd or "." in srd:
            continue
        ita = re.split(r"\s[–-]\s", ita)[0]
        alts = [a.strip(" –") for a in ita.split(",")]
        if alts and alts[-1].endswith("-"):                # a word broken at the end of the line
            alts = alts[:-1]
        alts = [a for a in alts if a and not re.search(r"[.;:()\d]", a)][:2]
        head = srd.lower() if not srd[1:].islower() or len(srd) < 2 else srd[0].lower() + srd[1:]
        for a in alts:
            if a[0].isupper():                             # a proper name
                continue
            yield "srd", head, "ita", a, "", 0, f"melis-{head}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
