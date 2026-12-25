"""Griko and Salentine data of the speech archive of the Laboratorio di Fonetica Sperimentale "Arturo Genre"
(LFSAG, University of Turin; A. Romano, V. De Iacovo), with the Italian given on the pages:

- proverbi_griki.html: the weather and calendar proverbs of Calimera printed in the appendix of Romano
  (2011), each Griko proverb followed by its Italian translation and the references;
- proverbi_Sternatia_OK.html: the proverbs collected at Sternatia in 2011, in Griko or, marked "(sal.)", in
  Salentine, each followed by its Italian translation;
- calimera_ali.html: the answers of a speaker of Calimera to the questionnaire of the Atlante Linguistico
  Italiano (2021), each beside the Italian stimulus.

    python fetch/lfsag_grecia_salentina.py <data> [--download]

Proverbs: a numbered paragraph starts an item, the dialect text is its first line (variants on further lines
are left out), the Italian is the last line before the references ("[API ...]", "(FC 2010: ...)"). Items
whose text mixes the two languages or quotes the speaker's comments (" + ", "...", "Poi tice", "/") are
left out; of a text of several sentences (variants, or the Griko and the Salentine of one proverb) only
the first is kept, with the first sentence of the Italian. Parentheses opened after a space (supplied
words, remarks) are dropped, the others (a letter that may fall, "(d)a") keep their content.
ALI answers: the variants "[var. ...]", the glosses "(=...)" and the parentheses are dropped; answers with
hesitations ("...", "eh", "+", "?" inside, comments in Italian) are left out. A stimulus of two items
("Gatto / Gatti", "Nuvola - Nuvole") is paired item by item when the answer has as many parts split by
";" (otherwise left out); a one-word stimulus keeps the first of comma-separated answers. Answers longer
than the stimulus by more than two words (a sentence around the word asked) or repeating one of its
Italian words are left out.
clean=0; group = calimera|sternatia <number> or ali <number>.
"""
import gzip, html, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.lfsag.unito.it/ark/"
PAGES = {"proverbi_griki": "calimera", "proverbi_Sternatia_OK": "sternatia", "calimera_ali": "ali"}
OUT_P = data_dir() / "griko" / "lfsag-proverbi"
OUT_A = data_dir() / "griko" / "lfsag-calimera-ali"
REF = re.compile(r"^\s*(?:\[|\((?:FC|GL|CAL|GM|ST|Rohlfs|Pro-loco|CR)\b|\(riff)")
MIXED = re.compile(r" \+ |\.\.\.|…|Poi tice|/|\(sal\.\).*\(sal\.\)|\bit\.\s|\[")


def raw(name):
    return OUT_P / "raw" / f"{name}.html.gz"


def text(fragment):
    fragment = re.sub(r"(?s)<button.*?</button>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def unparen(s):
    s = re.sub(r"(?:^|\s)\([^()]*\)", " ", s)            # "(che dormi)", "(giorni)"
    s = re.sub(r"\(([^()\s]*)\)", r"\1", s)              # "(d)a", "cu(n)"
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" ,;")


def proverbs(page, place):
    paras = [p for p in (text(x) for x in re.findall(r"(?s)<p[^>]*>(.*?)</p>", page)) if p]
    items, cur = [], None
    for p in paras:
        m = re.match(r"(\d+)\s+(?:[IVX]+\.[\w.]*\s+)?(\S.*)", p)
        if m and not REF.match(p):
            if cur:
                items.append(cur)
            cur = {"n": m[1], "lines": [m[2]], "it": None}
        elif cur is not None:
            if REF.match(p):
                if len(cur["lines"]) >= 2 and cur["it"] is None:
                    cur["it"] = cur["lines"][-1]
                items.append(cur)
                cur = None
            else:
                cur["lines"].append(p)
    for it in items:
        if not it["it"]:
            continue
        src, ita = it["lines"][0], it["it"]
        lang = "grk"
        if src.startswith("(sal.)"):
            lang, src = "sal", src[6:].strip()
        if MIXED.search(src) or MIXED.search(ita) or "(sal.)" in src or "(sal.)" in ita:
            continue
        src, ita = unparen(src), unparen(ita)
        sents = re.split(r"(?<=[.!])\s+(?=[A-Z\u00c0-\u00dd'\u2019])", src)
        if len(sents) > 1:   # variants, or the Griko and the Salentine of one proverb
            src, ita = sents[0], re.split(r"(?<=[.!])\s+(?=[A-Z\u00c0-\u00dd])", ita)[0]
        if src and ita:
            yield lang, src, "it", ita, "", 0, f"{place} {it['n']}"


def ali(page):
    for r in re.findall(r"(?s)<tr.*?</tr>", page):
        cells = [text(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)]
        if len(cells) < 3:
            continue
        n, stim, ans = cells[0], cells[1], cells[2]
        ans = re.sub(r"\[var\.[^\]]*\]|\(=[^)]*\)", " ", ans)
        if re.search(r"\.\.\.|…|\beh\b|\+|\?.|\bsi dice|\bsi diceva|\bdicono|\bsal\.|\bit\.|\[|\]", ans):
            continue
        ans, stim = unparen(ans), unparen(stim)
        parts = [s.strip() for s in re.split(r"\s+[/\u2013-]\s+", stim)]
        answers = [a.strip() for a in ans.split(";") if a.strip()]
        if len(parts) > 1 and len(parts) != len(answers):
            continue
        pairs = []
        for a, s in zip(answers, parts):
            if "," in a and "," not in s:
                if len(s.split()) > 2:
                    continue
                a = a.split(",")[0].strip()
            pairs.append((a, s))
        for a, s in pairs:
            ita_words = {w.lower() for w in re.findall(r"\w{4,}", s)}
            if "/" in s or ita_words & {w.lower() for w in re.findall(r"\w{4,}", a)}:
                continue   # "chiudi/e", or the Italian word in the answer
            if a and s and len(a.split()) <= len(s.split()) + 2:
                s = s[0].lower() + s[1:] if s[:1].isupper() and not s[1:2].isupper() else s
                yield "grk", a, "it", s, "", 0, f"ali {n}"


def main():
    if "--download" in sys.argv:
        os.makedirs(OUT_P / "raw", exist_ok=True)
        for name in PAGES:
            req = urllib.request.Request(BASE + name + ".html", headers=UA)
            data = urllib.request.urlopen(req, timeout=120).read()
            with gzip.open(raw(name), "wb") as f:
                f.write(data)
            time.sleep(1.2)
    pages = {n: gzip.open(raw(n), "rt", encoding="utf-8", errors="replace").read() for n in PAGES}
    rows = []
    for n in ("proverbi_griki", "proverbi_Sternatia_OK"):
        rows += list(proverbs(re.sub(r"(?s)<(script|style).*?</\1>", "", pages[n]), PAGES[n]))
    write(OUT_P, rows)
    os.makedirs(OUT_A, exist_ok=True)
    write(OUT_A, list(ali(pages["calimera_ali"])))


if __name__ == "__main__":
    main()
