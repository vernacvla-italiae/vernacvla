"""Anconitan locutions and the glosses of the Anconitan poems of Palermo Giangiacomi, "Storie e sturiele - L'assediu
d'Ancona - Il vernacolo anconitano" (Ancona, S.T.A.M.P.A., 1932; Giangiacomi died in 1938), from the OCR of the
scan on the Internet Archive -> comuni/giangiacomi-anconitano (lang cit).

    python fetch/giangiacomi_anconitano.py <data> [--download]

Two parts are read. (i) The chapter "Locuzioni e vocaboli anconitani" gives each phrase or word with its Italian in
parentheses ("Fa un fredo che spaca el leco (Eccessivo)", "Cià mèso 'j ani de Bregoli! (molto tempo)"): the text
between the end of the previous item and the parenthesis is the Anconitan, the parenthesis up to its first ";" or
". " the Italian; parentheses that comment instead of translating ("Si dice...", "invece di...", "esclamazione")
are left out. (ii) The numbered footnotes of the poems ("(28) Cosa sperate?") gloss the words before the same
number in the verse ("Cosa spere: (28)"): the Anconitan is taken back from the marker as many words as the gloss
has (stopping at punctuation), and only notes of at most 6 words that are not names or explanations are kept
(4 comments and names that pass these rules are listed in BADNOTE).
OCR misreadings remain; clean=0, group = giangiacomi-loc-<n> or giangiacomi-note-<line>.
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "sorieesturielelassediudanconailvernacoloanconitano"
FN = "Sorie e sturiele - L'assediu d'Ancona - Il vernacolo anconitano_djvu.txt"
D = data_dir() / "comuni" / "giangiacomi-anconitano"
RAW = D / "raw" / (ID + "_djvu.txt.gz")
COMMENT = re.compile(r"(?i)^(si dice|si risponde|invece|dicono|sincope|esclamazione|sostituzione|prostesi|per dire|"
                     r"a chi|di chi|chi |per |vedi|è voce|anche|cfr|oppure|ossia|nel |nell|in )")

BADNOTE = re.compile(r"(?i)naturalmente|\bprof\b|pittore|versailles|pocciare")  # comments and names, not glosses


def lines():
    t = gzip.open(RAW, "rt", encoding="utf-8").read()
    t = re.sub(r"[¬-]\s*\n\s*(?:\n\s*)*(?:\d+\s*\n\s*)*(?:IL VERNACOLO ANCONITANO\s*\n\s*)*(?=[a-zàèéìòù])", "", t)
    return t.split("\n")


def clean(s):
    s = s.replace("’", "'")
    s = re.sub(r"[«»\"]", "", s)
    return " ".join(s.split()).strip(" ,;:.-")


def locutions(L):
    a = next(i for i, l in enumerate(L) if l.strip().startswith("LOCUZIONI E VOCABOLI ANCONITANI")) + 3
    b = next(i for i, l in enumerate(L) if i > a and l.strip().startswith("GIUOCHI DI RAGAZZI"))
    body = " ".join(l.strip() for l in L[a:b] if l.strip() and not re.fullmatch(r"\d+|IL VERNACOLO ANCONITANO", l.strip()))
    start = 0
    for n, m in enumerate(re.finditer(r"\(([^()]{2,120})\)", body)):
        left = body[start:m.start()]
        start = m.end()
        left = re.split(r"[;)]|(?<=[a-zàèéìòù!?])\.\s|^\s*[,.]", left)[-1]
        left = re.sub(r"^\s*(oppure:|e\s)", " ", left)
        it = re.split(r";|(?<=[a-zàèéìòù])\.\s|\s-\s|:", m[1])[0]
        dia, it = clean(left), clean(it)
        if not dia or not it or COMMENT.match(it) or re.search(r"\d|[{}<>^|]", dia + it) or len(dia.split()) > 12:
            continue
        yield dia, it, f"giangiacomi-loc-{n}"


def notes(L):
    markers = {}  # number: (line index, text before the marker)
    for i, l in enumerate(L):
        s = l.strip()
        if re.match(r"\(\s*\d+\s*\)", s):
            for num, gloss in re.findall(r"\(\s*(\d+)\s*\)\s*\)?\s*([^()]*?)(?=\s*\(\s*\d+\s*\)|$)", s):
                num = int(num)
                if num not in markers:
                    continue
                gloss = re.sub(r"(?i)^locuzione che significa:\s*", "", gloss.strip())
                gloss = re.split(r"(?<=[a-zàèéìòù!?])\.\s|;", gloss)[0]
                gloss = clean(gloss)
                k = len(gloss.split())
                if not 1 <= k <= 6 or BADNOTE.search(gloss) or re.search(r"\d|[A-Z]{2}", gloss) or COMMENT.match(gloss) \
                        or (k > 1 and sum(w[:1].isupper() for w in gloss.split()[1:]) > 0):
                    continue
                before = markers.pop(num)[1]
                frag = re.split(r"[.;:,!?«»—]\s*(?=\S)", before.rstrip(" :,"))[-1].split()
                frag = clean(" ".join(frag[-max(k, 1):]))
                if frag:
                    yield frag, gloss, f"giangiacomi-note-{i}"
            continue
        for m in re.finditer(r"\(\s*(\d+)\s*\)", s):
            markers[int(m[1])] = (i, s[:m.start()])


def rows():
    L = lines()
    for dia, it, g in list(locutions(L)) + list(notes(L)):
        if dia.lower() != it.lower():
            yield "cit", dia, "it", it, "", 0, g


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        url = f"https://archive.org/download/{ID}/" + urllib.parse.quote(FN, safe="'")
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))
    write(D, rows())
