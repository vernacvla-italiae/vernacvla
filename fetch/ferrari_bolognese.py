"""Phrases of the Vocabolario bolognese-italiano of Claudio Ermanno Ferrari (Bologna, 2nd ed., 1853, public
domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/ferrari_bolognese.py [<data>] [--download]

An entry opens with the headword in capitals and gives its phrases inside the same paragraph, each Bolognese phrase
and its Italian rendering between long dashes ("LÙSTER, add. Lustro ... — Lùster cm'è un spècc'. — Polito, netto
come uno specchio. — ..."). The pair kept is a segment between dashes that starts with a capital and contains the
headword (its first letters) with the segment that follows it, cut at the first full stop, semicolon, colon or
bracket. Labels ("V.", "Metaf.", "Prov.") on the Italian side, Bolognese sides with words ending in -o or -e (an
Italian sentence: Bolognese drops these vowels) and pairs with misread words are left out: a Bolognese word of 3
letters or more read only once in the book, or an Italian word never found in the Italian side of the other sources
of data/, or one read fewer than 3 times there and ending in a consonant or an accented vowel ("Acer", "ligà": a
misreading, or Bolognese on the Italian side). Italian sides listing variants ("Affissare e Affisare Affiggere") or
with a letter after an elision ("un' a faccia") or a word without vowels ("fw"), and Bolognese words with an ending the dialect has not ("sbusamd",
"fignr", "fets", "ligd") are also left out. Systematic misreadings are mended first (mend()), and Bolognese sides with 2 or more of "il", "della",
"nella", "che" (Italian) are left out. The OCR has errors, so the
pairs are not clean; group is the headword.
"""
import collections, gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import norm, write
from _periodvocab import italian_lexicon

ID = "vocabolariobolo02ferrgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "ferrari-bolognese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

WORD = re.compile(r"[^\W\d_]+")
LABEL = re.compile(r"(?:V|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Per|Modo|Metaf|Fig|Prov)\b")


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


def candidates(text):
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        m = re.match(r"^([A-ZÀ-Ý'][A-ZÀ-Ý'\s]{1,25}?)[,.]\s", p)          # the headword in capitals
        if not m:
            continue
        head = m[1].strip()
        stem = plain(head.split()[0])[:4]
        if len(stem) < 3:
            continue
        segs = [s.strip(" .,;") for s in re.split(r"\s*—\s*", p[m.end():])]
        i = 1
        while i < len(segs) - 1:
            b, it = segs[i], segs[i + 1]
            if b[:1].isupper() and it[:1].isupper() and \
                    (stem in plain(b) or any(plain(w).startswith(stem[:3]) for w in b.split())):
                yield b, re.split(r"\.\s|;|\(|:", it)[0].strip(" .,"), head
                i += 2
            else:
                i += 1


OCR = [(r"\beh'", "ch'"), (r"\bdia\b", "dla"), (r"\beun\b", "cùn"), (r"\bdèi\b", "dèl"), (r"\bÀi\b", "Al")]     # misreadings of the Bolognese side
ITFUNC = {"il", "della", "nella", "che"}
BAD_BOL = re.compile(r"[^aeiouàèéìòóùíúnrl'\W]d$|gnr$|t[sz]$|^vn$")   # endings and words Bolognese has not (misread)
VARIANTS = re.compile(r"\b(?:e|ed|ed anche)\s+[A-Z]|re\s+[A-Z]|\w'\s+[a-z]\b")  # "Affissare e Affisare Affiggere", "un' a"


def mend(s, bolognese):
    """Systematic misreadings ("V oste" for "l'oste", and on the Bolognese side "eh'" for "ch'", "dia" for "dla",
    "eun" for "cùn", "dèi" for "dèl"), spaces before commas, and the commentary after the Italian rendering (", vale ...",
    ", dice il Magalotti", ", ma meglio ...", ", avv", a trailing ", v")."""
    s = re.sub(r"\s+,", ",", re.sub(r"\bV\s+(?=\w)", "l'", s))
    if bolognese:
        for a, b in OCR:
            s = re.sub(a, b, s)
    else:
        s = re.split(r",\s*(?:vale|cioè|dice|detto|ma meglio)\b", s)[0]
    return re.sub(r"(?:,\s*(?:avv|agg|\w{1,2})|,?\s+(?:figurat|ironicam))+$", "", s).strip(" ,")


def pairs(text, lexicon):
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)              # words cut at the end of a line
    freq = collections.Counter(w.lower() for w in WORD.findall(text))
    for b, it, head in candidates(text):
        b, it = mend(b, True), mend(it, False)
        if sum(w.lower() in ITFUNC for w in WORD.findall(b)) >= 2:
            continue                                                    # an Italian sentence
        if any(lexicon[w.lower()] == 0 or lexicon[w.lower()] < 3 and w[-1] not in "aeiouAEIOU"
               for w in WORD.findall(it) if len(w) >= 3):
            continue                                                    # a misread or non-Italian word ("Acer", "ligà")
        if VARIANTS.search(it) or any(len(w) > 1 and not re.search("[aeiouàèéìòù]", w.lower())
                                      for w in WORD.findall(it)) or any(BAD_BOL.search(w) for w in WORD.findall(b.lower())):
            continue
        nb, ni = len(WORD.findall(b)), len(WORD.findall(it))
        if not (2 <= nb <= 25 and 1 <= ni <= 30) or ni == 1 and len(it) < 4:
            continue
        if re.search(r"[^\w\s'’!?,]|\d|\w[A-Z]", b + " " + it) or LABEL.match(it):
            continue
        if any(len(w) >= 4 and w[-1] in "oe" for w in WORD.findall(b.lower())):
            continue
        if any(freq[w.lower()] < 2 for w in WORD.findall(b) if len(w) >= 3):
            continue
        ws = [w.lower() for w in WORD.findall(it) if len(w) >= 3]
        if sum(freq[w] < 3 and lexicon[w] < 3 for w in ws) > (1 if len(ws) >= 4 else 0):
            continue
        yield b, it, head


# (Bolognese, Italian) as kept by pairs() -> corrected pair, or None to drop it: a hand pass over the 332 pairs
# drops the Italian that renders only the headword or a fragment of the phrase ("Al tir dla porta" -> "Il tirare"),
# explanations and misreadings that cannot be restored, and mends the others ("Vna" -> "Una", "lèimp" -> "tèimp").
FIX = {
    ('Savèir una cassa a meina dida', 'Acer qualche cosa su per le dita, o su per la punta delle dita'): None,
    ('Fioppa zipresseina', 'Pioppo cipressino'): None,
    ('Al bravar dèl fug', 'Rombare'): None,
    ('Bumbasù dèl calamar', 'Stracci'): None,
    ("L'ha fall una bèlla carrira",
     "Ha fatto un bel corso, o una serie brillante, luminosa d' impieghi, di carichi"):
        ("L'ha fatt una bèlla carrira",
         "Ha fatto un bel corso, o una serie brillante, luminosa d' impieghi, di carichi"),
    ("Una cioppa d' u", "Penzolo d'uva"):
        ("Una cioppa d' uva", "Penzolo d'uva"),
    ('Cocca dèl fus', 'Cocca'): None,
    ('Tamar a cruver', 'Ricoprire'):
        ('Turnar a cruver', 'Ricoprire'),
    ('Cuntar da ré a ròn', 'Dar libro e carta'): None,
    ('Al curii', 'Alle corte'): None,
    ('Far et coren cùn el dida', 'Far le fiche'):
        ('Far el coren cùn el dida', 'Far le fiche'),
    ('Dóv a vii', 'Dovunque vi piace'): None,
    ('For Ur na bilia figura', 'Far compariscenza, comparsa, apparenza'): None,
    ("Vein ch' fi' la", 'Vino che fila'):
        ("Vein ch' fila", 'Vino che fila'),
    ("Melali cùn la fòia d' arzèint, d'or", "Metallo incamiciato d'argento, d'oro"): None,
    ("Fòia d' tabac da pipar", 'Foglietta'): None,
    ('Furar un ùu, una fnéstra', "Aprire, Fare il vano d'una porta, d'una finestra"):
        ('Furar un ùss, una fnéstra', "Aprire, Fare il vano d'una porta, d'una finestra"),
    ("D'America, o Alber dèl furmèint", 'Grano a grappoli, o a pigna'): None,
    ('Furzeina del fug', 'Forchetto'): None,
    ("Furzélla d'iègn", 'Forcella'): None,
    ('Incònter di coni', "Revisione de' conti"):
        ('Incònter di cont', "Revisione de' conti"),
    ("Uè una cossa ch' a n' la poss ingiuttir", 'Non la so intendere'): None,
    ('Tèila inzird', 'Incerato'): None,
    ("L'ha fati un lag d'sangu", 'Fece una grandissima quantità di sangue'): None,
    ('Sbatter la lana', 'Diveltare'): None,
    ("Lesta dl'ost", 'Cartina'): None,
    ("Ligadura di li' ber", "Legatura de' libri"):
        ('Ligadura di liber', "Legatura de' libri"),
    ("Al livars' dèl pan", 'Levitare, Alzare il capo'): None,
    ('Zercar da lunlan', 'Tentare o Ricercare dalla lunga'):
        ('Zercar da luntan', 'Tentare o Ricercare dalla lunga'),
    ('Mala vicina', 'Mal par'): None,
    ("Un fiol ch' foia la man a so pader", 'Saltar la granata'): None,
    ("N'esser fora dèl marz, jo dla marza", 'Uscire, o non uscire del marno'): None,
    ('Matt stia', 'Matto spolpato'): None,
    ('Al lèimp dèl meder', 'La mietitura'):
        ('Al tèimp dèl meder', 'La mietitura'),
    ('Vna donna mal messa per cà', 'Una donna disadorna, sconcia'):
        ('Una donna mal messa per cà', 'Una donna disadorna, sconcia'),
    ('Al metter di alber', 'Pullulare'): None,
    ("Miuramèint d'salut", 'Miglioramento'): None,
    ('Moi spòult, marz', 'Fracido mezzo o Mezzo e fracido'): None,
    ("Móstra di' arlói", "Mostra dell' oriuolo"):
        ("Móstra dl'arlói", "Mostra dell' oriuolo"),
    ("Pein d' mròlla", 'Midolioso, Sambuco midolioso'): None,
    ("Mudars' d' pagn", 'Mutarsi'): None,
    ("Vgnir cun el mulsein'", 'Venir colle buone'):
        ('Vgnir cun el mulsein', 'Venir colle buone'),
    ('Taiar la sussezza in muri', 'Arrocchiare'): None,
    ('Avèir bòn nas, fig', 'Esser saporito, giudizioso'): None,
    ('Ai fu del nati', 'Vi furono ostacoli, difficoltà'): None,
    ("A n' sòn più bòn da nieint", 'Non san più buono a niente'):
        ("A n' sòn più bòn da nieint", 'Non son più buono a niente'),
    ('A ònd', 'A marezzo'): None,
    ('Opera in musica', "Opera, Voce dell' Uso"): None,
    ('Dar dla panza a una bòtt', 'Dar uzzo'): None,
    ('Far el part', 'Far le parti'): None,
    ('Mettr al so cor in pas', "Por già l'animo"): None,
    ('Passar dèl lèimp', 'Passare'): None,
    ('Torr a patt', 'Torre di patti'): None,
    ('Aqua di piati', 'Rigovernatura delle stoviglie'):
        ('Aqua di piatt', 'Rigovernatura delle stoviglie'),
    ("A i srà un piati d' bona zira", "La vivanda vera è l'animo, e la cera"): None,
    ('Pistòn scavèzz', 'Pistone'): None,
    ('Pizzon soli banca', 'Piccioni grossi, ed ingrassati'): None,
    ('Torr possèss figur', 'Cadere in terra'): None,
    ('Far la ronda', 'Aliare'): None,
    ('Rótta di suldà', "Ordine pel viaggio, e fermata de' soldati"): None,
    ('Sass di calzular', 'Marmotta'): None,
    ('Sbactar la louna', 'Morir di mattana, donare a mattana'): None,
    ('Sbatter et man', 'Batter, Picchiar le mani'):
        ('Sbatter el man', 'Batter, Picchiar le mani'),
    ("Sbruffa d'vein", 'Fiato'): None,
    ('Al sbruzzar zò dla tèrra', 'Lo scoscendere'): None,
    ('Scalar una preda, al marem', 'Levare le scaglie'):
        ('Scaiar una preda, al marem', 'Levare le scaglie'),
    ("Lavurar d' scheina", "Lavorar coli' arco, e col midollo dell' osso"):
        ("Lavurar d' scheina", "Lavorar coll'arco, e col midollo dell'osso"),
    ("Sman'zar i quattrein, la roba di alter", 'Avere in amministrazione'): None,
    ('Tgni sod, Tgni dur', 'Tenete'): None,
    ('Andar a spass, fig', 'Andare a spasso'):
        ('Andar a spass', 'Andare a spasso'),
    ("Una muraia zò d' squader", 'Muro sopra squadra, dicesi quando r angolo è ottuso'): None,
    ("Chi sta béin n' s' mo' va", 'Chi ha buono in mano non rimescoli'): None,
    ('Fari star un', 'Ingannare'): None,
    ("Un ch' fa vgnir la stezza", 'Adire vote'): None,
    ('Stori in pùnta', 'Adunco'): None,
    ('Gamb storti', 'Bilie'): None,
    ("Dar una' bona tabacca", 'Prender tabacco a sazietà'):
        ('Dar una bona tabacca', 'Prender tabacco a sazietà'),
    ('Tasséti mori', 'Soppalco'): None,
    ('Aie péna la tèsta', 'Ciò importa il capo'): None,
    ('Tèsta dla ciav', 'Anello'): None,
    ('Al tir dla porta', 'Il tirare'): None,
    ('Tripi, figurai', 'Pentolone'): None,
    ('Urdé dar', 'Ordito aperto'): None,
    ('Una volta a bòli', 'Una volta a botte'):
        ('Una volta a bòtt', 'Una volta a botte'),
    ('El fass del volt', 'Ghiere delle volte'): None,
    ("Fall a zèirc'", 'Circolare'):
        ("Fatt a zèirc'", 'Circolare'),
    ("N' zittir", 'Non fare zitto'): None,
    ('Farai cumpar', 'Tener mano'): None,
    ('A fé un equinozi', 'Presi un equivoco'): None,
    ("Zugar pr' estratt", 'Giuocare'): None,
    ("l'è bòn cm'è l'aqua d' gramègna", 'Buono, o Gradito siccome una medicina'):
        ("L'è bòn cm'è l'aqua d' gramègna", 'Buono, o Gradito siccome una medicina'),
    ("Dars' di' imperi", 'Darsi aria'): None,
    ('Tgni ben curi al prefazi', 'Non fate tante parole'): None,
    ("A'i voi i preg", 'Ci vogliono le suppliche, gli scongiuri'):
        ('A i voi i preg', 'Ci vogliono le suppliche, gli scongiuri'),
    ('Far una rasunira', 'Cicalata'): None,
    ("l'è un urròur", 'È proprio orribile'):
        ("L'è un urròur", 'È proprio orribile'),
    ('A san qué cùn la péli e cùn ni vsté', 'Eccomi in corpo e in anima'): None,
}
# headwords as read -> corrected
HEAD = {"SFUNDBADÒUN": "SFUNDRADÒUN", "'FÓTTA": "FÓTTA", "'LAG": "LAG", "LIG ADURA": "LIGADURA", "SGABLAB": "SGABLAR"}


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    lex = italian_lexicon(DATA, [D])
    rows = ((FIX.get((norm(b), norm(i)), (norm(b), norm(i))), h) for b, i, h in pairs(text, lex))
    write(D, (("eml", r[0], "it", r[1], "", 0, HEAD.get(h, h)) for r, h in rows if r))
