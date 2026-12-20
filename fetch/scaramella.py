"""Italian-Brescian vocabulary of G. Scaramella (Vocabolario ortografico italiano/bresciano, 1990, digital edition
2021), made freely available by his family on gacb.weebly.com/il-vocabolario.html.

    python fetch/scaramella.py <data> [--download]

The PDF has native text in three columns (Italian, Brescian, category such as "botanica" or "arcaico"); each row
gives an Italian word or short phrase and one Brescian equivalent, so everything goes to lexicon.tsv.
"""
import os, re, subprocess, sys, urllib.request

URL = "https://gacb.weebly.com/uploads/2/6/3/3/2633027/vocabolario_ita-bs_2021.pdf"
D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "lombardo", "scaramella-bresciano")
PDF = os.path.join(D, "raw", "vocabolario_ita-bs_2021.pdf")
CATEGORIES = {"botanica", "arcaico", "ornitologia", "categoria", "figurativo", "malattia/male", "pesce-pesca", "attrezzo",
              "gergo-volgare", "micologia", "anatomia", "insetto", "caccia", "gioco", "zoologia", "francesismo", "cucina",
              "rettile", "meccanica", "minerale", "musica", "archittettura", "plurale", "scherzo", "agricoltura"}


def first_lower(s):
    return s[:1].lower() + s[1:] if s[1:2].islower() or len(s) == 1 else s


def main():
    if "--download" in sys.argv:
        os.makedirs(os.path.dirname(PDF), exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        open(PDF, "wb").write(urllib.request.urlopen(req).read())
    text = subprocess.run(["pdftotext", "-layout", PDF, "-"], capture_output=True, text=True, check=True).stdout
    rows, seen = [], set()
    for page, ptext in enumerate(text.split("\f"), 1):
        if "ITALIANO" not in ptext or "BRESCIANO" not in ptext:   # only the pages of the vocabulary proper
            continue
        for line in ptext.splitlines():
            f = [x.strip() for x in re.split(r"\s{2,}", line.strip()) if x.strip()]
            if len(f) < 2 or f[1] in CATEGORIES or f[0] == "ITALIANO" or "Scaramella" in line or "Vocabolario Ortografico" in line:
                continue
            it, bs = first_lower(" ".join(f[0].split())), first_lower(" ".join(f[1].split()))
            if not re.search(r"[A-Za-zÀ-ÿ]", bs) or it.lower() == bs.lower() or (it, bs) in seen:
                continue
            seen.add((it, bs))
            rows.append(["lmo_east", bs, "it", it, "", "0", f"p{page}"])
    with open(os.path.join(D, "lexicon.tsv"), "w", encoding="utf-8") as fh:
        fh.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        fh.writelines("\t".join(r) + "\n" for r in rows)
    print(len(rows), "->", os.path.join(D, "lexicon.tsv"))


if __name__ == "__main__":
    main()
