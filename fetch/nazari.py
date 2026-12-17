"""Phrases of the Dizionario veneziano-italiano (2nd edition, Belluno, 1876) and of the Dizionario
vicentino-italiano (Oderzo, 1876) of Giulio Nazari, from the OCR of the scans on the Internet
Archive; each goes to its own folder.

    python fetch/nazari.py <data> [--download]

An entry is a paragraph "Headword, Italian equivalents", followed by its phrases after spaced
hyphens, each written "Venetian phrase, Italian phrase" ("Cocolon, carizzevole - Esser el cocolon
dela mama, essere il beniamino, il cucco."). A paragraph that does not open with a headword continues the
previous entry (page breaks). The phrase is split at its first comma; what follows a
semicolon (a further phrase without hyphen) and remarks in parentheses are dropped, the Italian is cut where the
next entry runs in (a capital, a period, a hyphen), and phrases of one word are not kept. The OCR has errors, so the pairs are not clean; group is the headword.
The OCR of the Venetian dictionary is worse, so there a pair is also dropped when the next phrase
runs into the Venetian (". " before a lowercase word, "-F"), the Italian has a lowercase-capital join
or does not open with a letter, or a word is garbled (a tripled letter, "Uu", "hh"), or a word of 3 letters or
more is read once in the book and is unknown to the other sources (fewer than 3 times in their Italian side and, for a
Venetian word, fewer than 2 times in their Venetian side; the Nazari folders are left out, so the result does not
depend on the order of the runs), or the Italian has a stray letter ("j vivajo"). A second, stricter pass then
wants every word known elsewhere: a Venetian word of 4 letters or more read at least 5 times in the Venetian side of
the other sources or in the OCR of the other Venetian dictionaries (Boerio, Patriarchi, Contarini, the other Nazari
books, ...), or 3 times in the Italian side of the other sources, an Italian word 5 times in those Italian sides and
dictionaries, and a word of 3 letters or fewer 10 times in the other pairs; it also drops pairs with marks other than
an apostrophe (a comma in the Italian) or a stray letter in the Venetian, pairs where no Venetian word is close to the
headword (a misread form, or a phrase filed under the wrong headword), and the pairs of HAND, read one by one and
found misread or misaligned.
"""
import collections, difflib, gzip, json, os, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon, WORD

WORKS = {"nazari-veneziano": "NazariDizionarioVenezianoItaliano",
         "nazari-vicentino": "NazariDizionarioVicentinoItaliano"}
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
    for folder, ID in WORKS.items():
        raw = data_dir() / "veneto" / folder / "raw" / (ID + ".txt.gz")
        raw.parent.mkdir(parents=True, exist_ok=True)
        files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        time.sleep(1)
        raw.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))
        time.sleep(1)

HEAD = re.compile(r"^[^\w]*([A-ZÀ-Ý][\wàèéìòóù']*)\s*[,.]")
BAD = re.compile(r"[\d{}\[\]<>|■=*•♦\\/^~#%&@_()«»\"]|\bV\.")
RUNIN = re.compile(r"\.\s+[a-zà-ý]|-[A-Z]|\w-\s")
GARBLE = re.compile(r"(\w)\1\1|\bUu|hh", re.I)
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla)$")



def venetian_lexicon(data):
    """Word counts of the Venetian side of every pairs.tsv under data/ but the Nazari folders."""
    c = collections.Counter()
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.name.startswith("nazari-"):
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == "vec":
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


HAND = {  # pairs read one by one and found misread or misaligned (e.g. "Perder la tesla", "Can da denti, cimosa")
    ("A I' ultimo biondo", "a perfezione"),
    ("Tati sa quel che boga in te la so pigliata", "ognuno sa dove la scarpa lo stringe"),
    ("No dargliene mai una do bona", "non darne mai una di vinta"), ("Tegnirse iu bon", "vantarsi"),
    ("Aver ligi el bonigolo insieme", "esser carne ed unghia"), ("Andai de primo bordo", "andare di primo trotto"),
    ("Sano da bote", "panca delle tenebre"),
    ("Sentirse vegnir le brase sul muso", "o deventar una brasa, diventar rosso per la vergogna"),
    ("Viti brusco", "vino aspro"), ("Trovar in busta", "sbugiardare"),
    ("Non saver in clic buso ficarse", "non saper ore nascondersi"), ("Pieri do busi", "bucherato"),
    ("Una bona bulada", "una bella raccolta"), ("Can da denti", "cimosa"),
    ("Saver una cossa do bon canal", "saperla di buona fonte"), ("Cantar solo i denti", "scrosciare"),
    ("Non trovar cao de cavarse", "non trovar ìa via di uscirne"), ("Dar cl cao in man", "dar appicco"),
    ("Ciaro che orba", "cagliare"), ("Piantai el ciodo", "ostinarsi"), ("Quel là noi cagiona", "colui non canzona"),
    ("Combinar dello differenze", "pacificare"), ("Fato a comio", "fatto ad nugolo"),
    ("El segreto del comun", "il segreto delle selle comari"), ("A col ando", "correndo"),
    ("Corni e erose", "cani e gatti"), ("Solo covertela", "copertamente"),
    ("Metcr in erose uno", "costringerlo a fare la nostra volontà"),
    ("Darghe drio a una cossa", "attendere con impegno od una cosa"),
    ("Datoli fa mandatoli", "chi dà insegna a rendere"), ("Desfar i voli o i gropi", "sciogliere i voti o i nodi"),
    ("Despogiar aia strada", "rubar alla strada"), ("Andar per le so dieta", "andarsene pe' fatti suoi"),
    ("Andar per le drete", "andar pala piana"), ("Far i fati do casa", "far la masserizia della casa"),
    ("Voler cl fato soo", "volere la propria parie"), ("Fogie del lior", "petali"),
    ("Star fora coi Lessi", "restare esposto col danaro"), ("Aver el gran gargato", "chiaccherare mollo"),
    ("Torse gali a pelar", "pigliarsi le brighe che non ci toccano"),
    ("Giustar i pie a lo calse", "rimpedulare le calze"), ("Star indurlo", "stare impettito"),
    ("Leto de lo bestie", "impatto"), ("Levai de mar", "lieviti marini"), ("Do longo", "tosto"),
    ("Luna do mar", "tamburo marino"), ("Loza covi i ta", "verone"), ("Cavar cl marso", "curar di bocca alcuna cosa"),
    ("Aver torto marso", "aver pieno torlo"), ("Meterse atorno el magnar", "far carne"),
    ("Meter su bottega", "scuola o simili, aprire bottega, scuola, ere"), ("Morir da frodo", "intirizzire"),
    ("Navegar drio tara", "costeggiare"), ("Far netisia dela roba", "consumare tuffo, far piazza pulita"),
    ("Nevegar a lio chi", "fioccare"), ("Far da oca", "far lo guari"), ("Ocio de lio", "codibugnolo terrestre"),
    ("Paola da pomi", "teglia di ferro"), ("A palpon", "broncone"), ("Pien de pane", "lentigginoso"),
    ("Partie do la porta o del balcon", "battenti dell'uscio o della finestra"),
    ("Star co la redo a pendo", "stare cogli orecchi tesi"),
    ("Aver pensier do sì o de no", "pensare che si o che no"), ("Do pera", "due puja"),
    ("Esser un pesson", "essere molto tempo"), ("No lassar uno do pesto", "non lasciarlo vivere"),
    ("Odor da pestrin", "fetore di late agro"), ("Star colo man a picolon", "stare ozioso"),
    ("Piera colla", "mattone"), ("Andar soto la pietà", "coricarsi"), ("Pomolo dolo spale", "capo dell'omero"),
    ("Boconi da preti", "ho coni ghiotti"), ("Butarse ala rata", "darsi a rubare"),
    ("Refolada de lià", "sbruffo o sbuffo"), ("Sbrufada do rider", "scroscio di risa"),
    ("Schincada de la pena", "spuntata di poma"), ("In scondon", "e de scondon, di nascosto"),
    ("Sercio da dotte", "guardinfante"), ("Ho trovarghe sesto", "non trovare il bandolo"),
    ("Soco dela campana", "cicogna, dela roda, mazzo"), ("Andar al soro", "andava svagarsi"),
    ("Sorze de mar", "mastella"), ("Essere seni' pre sotossora", "essere cagionevole"),
    ("Spanto morto", "appassionato"), ("Far tabarro", "far greppia"), ("Meter ei tabaro a uno", "pelare uno"),
    ("Mal che se tara", "male attaccaticcio"), ("Logo taci", "luogo contiguo"),
    ("Aver gran testa o poca lesta", "essere di molto o di scarso talento"),
    ("Perder la tesla", "non saper quel che si faccia"), ("Tibidoi di discorso", "tiritera"),
    ("Tirada de senta", "breve tragitto"), ("Larghe a traverso a uno", "perseguitare uno"),
    ("Duse de tuto", "dirsi d'ogni ingiuria"), ("Esser su I' usma", "esser in sulla traccia"),
    ("Aver un lià de usma", "avere gualche sentore"), ("Caro vedo", "mio caro"), ("Vedo de mar", "foca"),
    ("Fra la vegia e ol sono", "fra il dormiveglia"),
    ("Vegli ir da le nuvole o dal mondo uovo", "finger di non sapere"), ("Orno pien de vento", "uomo borioso"),
    ("Ve re dai Verzer", "aprire"), ("A do vie", "per forza"), ("Mete ri a via", "non insistere più"),
    ("Aver dele visto", "aver accorgimento"), ("Voltar nn abito", "arrovesciare un vestito"),
    ("Andai' a zirandolon", "andare a zonzo"), ("Zovene de botega", "fattorino, de mezà d'un avocato, apprendista"),
}


def fold(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))


def book_lexicon(data, own):
    """Word counts of the OCR of the Venetian dictionaries under data/veneto (raw/) but this one, and of Boerio."""
    c = collections.Counter()
    for f in sorted((data / "veneto").glob("*/raw/*.txt.gz")) + sorted((data / "veneto").glob("*/raw/*.xml.gz")):
        if f.parent.parent.resolve() != own.resolve():
            t = gzip.open(f, "rt", encoding="utf-8", errors="replace").read()
            c.update(fold(w) for w in WORD.findall(re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)))
    for f in sorted((data / "veneto").glob("boerio*/raw/chunks/*.tsv")):
        c.update(fold(w) for w in WORD.findall(f.read_text(encoding="utf-8", errors="replace")))
    return c


def known(ven, it, head, it_f, vec_f, book):
    """The stricter pass of the Venetian dictionary: every word attested elsewhere, the headword in the phrase."""
    if re.search(r"[^\w\s']", ven) or re.search(r"[^\w\s',]", it) or re.search(r"\w-|-\w", ven + it) \
            or re.search(r"(?:^|\s)[^\W\d_aeoiAEOI](?=\s|$)", ven):
        return False
    for w in map(fold, WORD.findall(ven)):
        if (vec_f[w] + it_f[w] < 10) if len(w) <= 3 else (vec_f[w] + book[w] < 5 and it_f[w] < 3):
            return False
    for w in map(fold, WORD.findall(it)):
        if (it_f[w] < 10) if len(w) <= 3 else (it_f[w] + book[w] < 5):
            return False
    h = fold(head)
    return any(w[:3] == h[:3] or difflib.SequenceMatcher(None, w, h).ratio() >= 0.6
               for w in map(fold, WORD.findall(ven)))


def pairs(raw, strict=False):
    text = gzip.open(raw, "rt", encoding="utf-8", errors="replace").read().replace("’", "'").replace("¬", "-")
    if strict:
        data = data_dir()
        it_lex = italian_lexicon(data, [p for p in data.glob("veneto/nazari-*")])
        vec_lex = venetian_lexicon(data)
        freq = collections.Counter(w.lower() for w in WORD.findall(text))
        rare = lambda w, lex, n: len(w) >= 3 and freq[w.lower()] < 2 and lex[w.lower()] < n
        it_f, vec_f = collections.Counter(), collections.Counter()
        for k, v in it_lex.items():
            it_f[fold(k)] += v
        for k, v in vec_lex.items():
            vec_f[fold(k)] += v
        book = book_lexicon(data, pathlib.Path(raw).parent.parent)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    head = ""
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        m = HEAD.match(para)
        if m:
            head = m.group(1)
        segs = re.split(r"(?:^|\s)[-–]\s*", para)
        for seg in segs[1:]:
            seg = re.sub(r"\([^()]*\)", " ", seg.split(";")[0]).strip(" .,:")
            if not seg[:1].isupper() or "," not in seg:
                continue
            ven, it = (" ".join(s.split()).strip(" .,:") for s in seg.split(",", 1))
            it = re.split(r"-\s|\.\s|\s(?=[A-ZÀ-Ý])", it)[0].strip(" .,:")   # the next entry, run in
            if BAD.search(ven + " " + it) or len(ven.split()) < 2 or END.search(it) or not it:
                continue
            if strict and (RUNIN.search(ven) or re.search(r"[a-zà-ý][A-ZÀ-Ý]", it)
                           or not it[:1].isalpha() or GARBLE.search(ven + " " + it)
                           or any(rare(w, it_lex, 3) for w in WORD.findall(it))
                           or any(rare(w, vec_lex, 2) and it_lex[w.lower()] < 3 for w in WORD.findall(ven))
                           or re.search(r"(?:^|\s)[^\W\d_aeoièAEOIÈ]\W?(?=\s|$)", it)
                           or not known(ven, it, head, it_f, vec_f, book) or (ven, it) in HAND):
                continue
            yield ("vec", ven, "it", it, "", 0, head)


for folder, ID in WORKS.items():
    D = data_dir() / "veneto" / folder
    write(D, pairs(D / "raw" / (ID + ".txt.gz"), strict=folder == "nazari-veneziano"))
