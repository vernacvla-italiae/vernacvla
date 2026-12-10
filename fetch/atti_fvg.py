"""Friulian official acts: Statuto FVG (Consiglio regionale, Jan. 2022) and LR 29/2007 (ARLeF / lexview), aligned by article and paragraph with Italian; public acts (art. 5 L. 633/1941). Needs poppler (pdftohtml, pdftotext)."""
import collections, html, os, re, subprocess, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "friulano", "atti")


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keep(t, r):
    if not t or not r or t == r:
        return False
    if min(sum(c.isalpha() for c in t), sum(c.isalpha() for c in r)) < 3:
        return False
    return 1 / 3 <= len(t) / len(r) <= 3


def write(rows, path):
    seen, n = set(), 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            r = [norm(str(x)) for x in r]
            if keep(r[1], r[3]) and tuple(r[:4]) not in seen:
                seen.add(tuple(r[:4]))
                f.write("\t".join(r) + "\n")
                n += 1
    print(path, n)


def raw(fn):
    return os.path.join(D, "raw", fn)


# --- Statuto: unnumbered paragraphs; body text is the only 18-pt black font, footnotes and their markers are smaller

def statuto_lines(fn):
    s = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-q", raw(fn)], capture_output=True, text=True).stdout
    fonts = {i: (int(z), c) for i, z, c in re.findall(r'<fontspec id="(\d+)" size="(\d+)" family="[^"]*" color="(#\w+)"', s)}
    out = []
    for page, body in re.findall(r'<page number="(\d+)"[^>]*>(.*?)</page>', s, re.S):
        for top, left, font, txt in re.findall(r'<text top="(\d+)" left="(\d+)" width="\d+" height="\d+" font="(\d+)">(.*?)</text>', body, re.S):
            t = html.unescape(re.sub(r"<[^>]+>", "", txt))
            if fonts[font] == (18, "#000000") and t.strip():
                if out and out[-1][0] == page and abs(out[-1][1] - int(top)) < 4:
                    out[-1][3] += t  # pieces of the same line
                else:
                    out.append([page, int(top), int(left), t])
    return out


def statuto(fn):
    arts, cur = collections.OrderedDict(), None
    for _, _, left, s in statuto_lines(fn):
        s = re.sub(r"\s+", " ", s).strip()
        m = re.fullmatch(r"Art\. (\d+(?: ?bis| ?ter)?)\.?", s)
        if m and left > 250:
            cur = m[1].replace(" ", "")
            arts[cur] = []
        elif cur and not (left > 250 and len(s) < 60) and not re.fullmatch(r"(Zenâr|Gennaio) 2022", s):
            arts[cur].append(s)  # centered short lines are headings (Titolo, Capo)
    out = {}
    for a, ls in arts.items():
        paras = []
        for s in ls:  # a paragraph ends with . ; : and the next line opens with a capital or a list marker
            if not paras or (re.search(r"[.;:]\W?$", paras[-1]) and
                             re.match(r"[\[(]?(\d+(?: ?bis| ?ter)?\)|[a-z]\)|[A-ZÀ-Ý«\"“])", s)):
                paras.append(s)
            else:
                paras[-1] = paras[-1][:-1] + s if paras[-1].endswith("-") else paras[-1] + " " + s
        out[a] = paras
    return out


# --- LR 29/2007: numbered paragraphs ("commi") in both versions

COMMA = r"(\d+(?: bis| ter| quater)?)\. "


def lr_fur(fn):
    txt = subprocess.run(["pdftotext", raw(fn), "-"], capture_output=True, text=True).stdout
    out, art, key, skip = {}, None, None, False
    for line in txt.split("\n"):
        s = line.strip()
        m = re.fullmatch(r"Art\. (\d+(?: bis| ter)?)", s)
        if m:
            art, key, skip = m[1].replace(" ", ""), "title", False
            out[(art, key)] = ""
            continue
        if re.match(r"(Cjapitul|Notis:|Note:)", s):
            art, skip = (None if s.startswith("Cjapitul") else art), True
            continue
        m = re.match(COMMA, s)
        if art and m:
            key, skip = m[1].replace(" ", ""), False
            s = s[m.end():]
        if not art or skip or not s or re.fullmatch(r"(\(\d+\))+", s):
            continue
        prev = out.get((art, key), "")
        out[(art, key)] = prev[:-1] + s if prev.endswith("-") else (prev + " " + s).strip()
    return out


def lr_it(fn):
    s = open(raw(fn), encoding="utf-8").read()
    s = s[s.find('class="articolato"'):]
    s = re.sub(r'<div class="decorazione">.*?</div>', " ", s, flags=re.S)
    out = {}
    for m in re.finditer(r'<a name="art(\d+(?:bis|ter)?)">.*?<strong>Art\.[^<]*</strong>\s*<div class="rubrica">(.*?)</div>', s, re.S):
        out[(m[1], "title")] = re.sub(r"\s+", " ", html.unescape(m[2])).strip()
    parts = re.split(r'<a name="(art\d+(?:bis|ter)?(?:-com\d+(?:bis|ter|quater)?)?|cap\d+)">', s)
    for name, chunk in zip(parts[1::2], parts[2::2]):
        m = re.fullmatch(r"art(\d+(?:bis|ter)?)-com(\d+(?:bis|ter|quater)?)", name)
        if m:
            chunk = re.split(r'<div class="note|<div class="formulafinale', chunk)[0]
            t = html.unescape(re.sub(r"<[^>]+>", " ", chunk))
            out[(m[1], m[2])] = re.sub(r"^\s*" + COMMA, "", re.sub(r"\s+", " ", t).strip() + " ").strip()
    return out


def rows():
    f, i = statuto("statut_fur.pdf"), statuto("statuto_it.pdf")
    for a in f:
        if a in i and len(f[a]) == len(i[a]):
            for x, y in zip(f[a], i[a]):
                yield ["fur", x, "it", y, "", "1", "statuto-art" + a]
        elif a in i:  # paragraph split differs: keep the whole article
            yield ["fur", " ".join(f[a]), "it", " ".join(i[a]), "", "0", "statuto-art" + a]
    f, i = lr_fur("lr29_2007_fur.pdf"), lr_it("lr29_2007_it.html")
    for k in f:
        x, y = re.sub(r"\(\d+\)", "", f.get(k, "")).strip("() "), i.get(k, "").strip("() ")
        # some Friulian paragraphs still translate an older wording of the Italian one
        if x and y and "ABROG" not in (x + y).upper() and 0.7 < len(x) / len(y) < 1.45:
            yield ["fur", x, "it", y, "", "1", "lr29-art" + k[0]]


write(rows(), os.path.join(D, "pairs.tsv"))
