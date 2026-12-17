"""Phrases of the Nuovo vocabolario siciliano-italiano of Antonino Traina (Palermo, 1868, public
domain), from the transcription on it.wikisource (CC BY-SA 3.0), which marks the Sicilian phrases
as {{Sc|...}} and the Italian equivalents in italics.

    python fetch/traina.py <data> [--download]

Within a sense (senses are separated by "||"), a phrase is written "{{Sc|Sicilian phrase}},
explanation: ''Italian equivalent''" or "{{Sc|Sicilian phrase}}: ''Italian equivalent''"; the pair
kept is the phrase with the italic equivalent at the end of the sense. Cross references ("V.
{{Sc|...}}"), phrases of one word and equivalents with "..." (cut quotations) are left out.
--download fetches the wikitext of every page (one request a second) into raw/pages; pages already
there are not fetched again.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "siciliano", "traina")
P = os.path.join(D, "raw", "pages")
TITLE = "Antonino Traina - Nuovo vocabolario siciliano-italiano.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


if "--download" in sys.argv:
    os.makedirs(P, exist_ok=True)
    q = urllib.parse.quote("File:" + TITLE)
    info = json.loads(get(f"https://it.wikisource.org/w/api.php?action=query&prop=imageinfo"
                          f"&iiprop=size&titles={q}&format=json"))
    n = next(iter(info["query"]["pages"].values()))["imageinfo"][0]["pagecount"]
    for i in range(1, n + 1):
        f = os.path.join(P, f"{i:04d}.txt")
        if os.path.exists(f):
            continue
        t = urllib.parse.quote(f"Pagina:{TITLE}/{i}".replace(" ", "_"))
        for attempt in range(5):
            try:
                text = get(f"https://it.wikisource.org/w/index.php?title={t}&action=raw")
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    text = b""
                    break
                time.sleep(30 * (attempt + 1))
        else:
            sys.exit(f"page {i}: too many errors, run again later")
        open(f, "wb").write(text)
        time.sleep(1)


def plain(s):
    s = re.sub(r"\{\{Pt\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)      # word split across pages
    s = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'''?", "", s)
    return " ".join(s.split()).strip(" .,:;")


WORD = re.compile(r"[^\W\d_]+", re.U)
PAIR = re.compile(r"\{\{Sc\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}([^|]*?):\s*''([^']+)''\s*\.?\s*$")
rows, seen = [], set()
for name in sorted(os.listdir(P)):
    text = open(os.path.join(P, name), encoding="utf-8").read()
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    for entry in re.split(r"\n\s*\n", text):
        h = re.search(r"\{\{§\|[^|}]*\|([^}]*)\}\}", entry)
        head = plain(h.group(1)).lower() if h else None
        for sense in entry.replace("\n", " ").split("||"):
            m = PAIR.search(sense)
            if not m or re.search(r"\bV\.\s*$", sense[:m.start()]):
                continue
            scn, it = plain(m.group(1)), plain(m.group(3))
            if scn.startswith(("–", "—", "-")):          # the dash stands for the headword
                if not head:
                    continue
                scn = head + " " + scn.lstrip("–—- ")
            if len(WORD.findall(scn)) < 2 or not it or scn.lower() == it.lower() or (scn, it) in seen:
                continue
            if "..." in it:                                 # a cut quotation, not an equivalent
                continue
            seen.add((scn, it))
            rows.append(["scn", scn, "it", it, "", "0", name[:4]])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
