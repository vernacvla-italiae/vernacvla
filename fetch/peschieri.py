"""Phrases of the Dizionario parmigiano-italiano of Ilario Peschieri (Parma, Blanchon, 1836, "rifuso, corretto,
accresciuto", public domain), volume 1 (A-G), from the OCR of two Google scans of it on the Internet Archive.

    python fetch/peschieri.py [<data>] [--download]

A phrase of an entry is a paragraph opening with a long dash, written "— Parmesan phrase, Italian rendering s. m.
Comment." ("— Bagnar el ròst, Pillottare l'arrosto", "— Senza fall, Senza fallo"); the pair kept is the Parmesan
phrase up to the first comma (or full stop) with the Italian up to the part of speech, the first full stop,
semicolon, colon or bracket. Cross references ("V. ..."), phrases with no Italian equivalent ("...."), Parmesan sides
with words ending in -o and pairs with misread words are left out: a Parmesan word of 3 letters or more is taken as
misread when read fewer than 4 times in the two scans (two copies of the same edition, read separately by the OCR)
and in the Parmesan side of emiliano/malaspina and emiliano/pariset, an Italian word when read fewer than 3 times in
the scans and in the Italian side of the other sources of data/ (one allowed in an Italian side of 4 words or more).
Misreadings that recur are mended (see mend, which also drops the part of speech "avv." misread "aw", "avr",
"ra"), pairs whose Italian ends cut off or in a misread short word, or whose Parmesan has a misread word
(OCR_PARMESAN, HAND_DROP, checked by hand), are left out, and pairs with a "k" in the Parmesan, a letter tripled or a word of
consonants alone ("Df", "bd", but "pr") are left out. A phrase read in both scans is taken once. The OCR has errors, so the pairs are not clean;
group is the last headword the OCR recognised above the phrase, often a neighbouring one.
"""
import collections, gzip, re, sys, pathlib, time, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import norm, write
from _periodvocab import italian_lexicon

IDS = ["dizionarioparmi01unkngoog", "dizionarioparmi00pescgoog"]   # two copies of volume 1 (A-G)
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "peschieri"
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]

if "--download" in sys.argv:
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+")
JOIN = re.compile(r"(\w)[-¬]\s*\n\s*(\w)")            # words cut at the end of a line
DASH = re.compile(r"^\W{0,3}[—–]\W{0,3}\s*(?=[A-ZÀ-Ýa-zà-ý'’])")
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s,.]{1,25})\s*,\s*[A-ZÀ-Ý]")  # "Guarnir , Guarnire v. a."
POS = re.compile(r"\s(?:s\.|v\.\s*[an]|v\.\s*n|agg\.|avv\.|add\.|prep\.|interj|cong\.|pron\.|part\.|m\.\s*avv)")
SHORT_END = {"su", "dì", "di", "qui", "giù", "sì", "no", "tu", "me", "te", "sé", "fa", "va", "ve", "ce", "ne"}
OCR_PARMESAN = {"trir", "coir", "uh", "erica", "crlst"}  # misread Parmesan words the counts let through
HAND_DROP = {"Cattiva cera", "Ei pu beli dla ea", "Per dir poc bon"}   # checked by hand: garbled or a gloss
NOT_IT = re.compile(r"(?:V|Y|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Sorta|Specie|Modo|Così|Cosi|Figurat|Fig)\b")


def units(text):
    """(headword, phrase paragraph) for each paragraph opening with a long dash."""
    text = JOIN.sub(r"\1\2", text).replace("*", "'").replace("’", "'")
    head, cur = "", None
    for l in text.splitlines():
        l = " ".join(l.split())
        m = DASH.match(l)
        h = HEAD.match(l)
        if m or h or not l:
            if cur:
                yield head, cur
            cur = None
        if m:
            cur = l[m.end():]
        elif h:
            head = h[1]
        elif l and cur is not None:
            cur += " " + l


def key(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if c.isalpha())


def phrases(text):
    for head, u in units(text):
        if "...." in u or ". . ." in u:
            continue
        m = re.match(r"^([^,.;:()]{3,80}?)\s*[,.]\s+(.*)$", u)
        if not m:
            continue
        d, rest = m[1].strip(), m[2]
        it = re.split(r"(?<=[^A-Z])\.\s|;|\(|:", rest + " ")[0]
        p = POS.search(" " + it)
        if p:
            it = (" " + it)[:p.start()]
        it = re.split(r",?\s+(?:cioè|e più|e pih|e per|per metaf|figurat)\b", it)[0]
        it = re.sub(r"\s+y\s+", ", ", it.strip(" .,"))                 # "y" is a misread comma
        it = re.sub(r"(?:\s+(?:s|f|m|a|n|v|V|y|T|agg|avv|add|ecc)\b\.?)+\s*$", "", it).strip(" .,")
        d, it = mend(d, it)
        yield head, d, it


def mend(d, it):
    """Undo the misreadings the OCR makes over and over: Parmesan "dla" (della) read "dia", "ch'" read "eh'";
    Italian "il" read "U", "delle" read "dette", "dell'" read "delt"; and the tail of the entry left over
    (", a'" of the feminine, "dicesi")."""
    d = re.sub(r"\bdia\b", "dla", d)
    d = re.sub(r"\beh'", "ch'", d)
    it = re.sub(r"(?<=\s)U(?=\s)", "il", it)
    it = re.sub(r"\bdette (?=\w+[ie]\b)", "delle ", it)
    it = re.sub(r"\bdelt (?=[aeiou])", "dell'", it)
    it = re.sub(r"\s*(?:,\s*a'|\bdicesi)$", "", it).strip(" .,")
    it = re.sub(r"\s+(?:aw|avr|avv|ra)\.?$", "", it).strip(" .,")       # "avv." read "aw", "avr", "ra"
    return d, it


def good(d, it, lex):
    if not d[:1].isupper() or not it[:1].isupper() or NOT_IT.match(it):
        return False
    wd, wi = WORD.findall(d), WORD.findall(it)
    if not (2 <= len(wd) <= 15 and 1 <= len(wi) <= 20) or len(wi) == 1 and len(it) < 4:
        return False
    if any(len(w) >= 4 and w[-1] == "o" for w in (x.lower() for x in wd)):   # Parmesan drops final -o
        return False
    if "k" in d.lower() or re.search(r"(\w)\1\1", d + " " + it):      # "Andkr", "cantttccio": misread
        return False
    if any(re.fullmatch(r"(?i)[b-df-hj-np-tv-z]{1,3}", w) and w.lower() != "pr" for w in (d + " " + it).split()):
        return False                                  # a stray "Df rg", "bd": consonants alone (but "pr", per)
    if re.search(r"[^\w\s'!?,]|\d|_|\w[A-Z]|\b(?![AEIOUaeiouòàèé])\w\b(?!')", d + " " + it):
        return False
    if any(not re.fullmatch(r"(?i)(?:d|l|un|de|co|po|pie|e|a|da|ne|su|i|che|quell|dell|nell|all|sull|dall|coll|"
                            r"bell|quest|sant|tutt|nient)'", w) for w in re.findall(r"\S*'\S*", it)):
        return False                                  # an apostrophe the OCR put inside an Italian word
    if re.search(r"\s(?:in|di|a|da|con|per|il|la|lo|le|i|gli|un|una|e|o|del|della|che|non)$", it):
        return False                                  # cut off after a function word (", una gioja , un")
    last = WORD.findall(it)[-1].lower()
    if len(last) <= 2 and last not in SHORT_END or re.search(r"(?:^|\s)é(?:\s|$)", it):
        return False                                  # a misread tail ("Ce Sembianza di ma", "Ti re", "é è")
    if any(w.lower() in OCR_PARMESAN for w in WORD.findall(d)) or d in HAND_DROP:
        return False
    unk = sum(lex[w.lower()] < 3 for w in wi if len(w) >= 3)
    return unk <= (1 if len(wi) >= 4 else 0)


def head_only(d, it):
    """A one-word Italian that renders only the head noun or verb of a Parmesan phrase with a complement
    ("Campana da pastèin" -> "Campana", "Baril d' ròba" -> "Barile"): it starts with the first Parmesan word of 3
    letters or more less its last letter and is at most 1 letter longer ("Fèsta da ball" -> "Festino" stays)."""
    wd, wi = WORD.findall(d), WORD.findall(it)
    if len(wi) != 1 or len(wd) < 3 or not re.search(r"\b(?:da|d'|dla|dl|del|dil)(?:\s|$)", d + " "):
        return False
    first, i = key(next((w for w in wd if len(w) >= 3), "")), key(wi[0])
    return len(first) >= 3 and i.startswith(first[:-1]) and len(i) <= len(first) + 1


# (Parmesan, Italian) as kept by the filters above -> corrected pair, or None to drop it: a hand pass over the 393
# pairs drops the Parmesan cut by the OCR ("Dil dònni", "D' còtt", "I ciòld"), the Italian that keeps only part of
# the phrase or does not render it, and the misreadings that cannot be restored, and mends the others ("Andir" ->
# "Andar", "air indrè" -> "all'indrè", "a bacca" -> "a bocca").
FIX = {
    ("Cordòn da rèj", 'Maestruzza'): None,
    ("Cuce' cuce'", 'Quauo Quatto, Quatton Quattone'): None,
    ("D' còtt", 'Di cotto'): None,
    ('Càma in padèlla', 'Carne giostrata'): None,
    ("Gnlr d' tutt i color", 'Dàyeniare o Mutarsi di mille colori'): None,
    ("D' frese", 'Di fresco arr'): None,
    ('Cavar el vèin ecc', 'Attingere il vino dalla botte'): ('Cavar el vèin', 'Attingere il vino dalla botte'),
    ('Dar acqua ai pra', 'Dar acqua'): None,
    ('Alsìa morta', 'Ranno spento , lisciva spenta'):
        ('Alsìa morta', 'Ranno spento, lisciva spenta'),
    ('Alvàda dil càrti', 'Taglia'): None,
    ('Dil dònni', 'Donnaiuolo'): None,
    ('Del caffè', 'Caffeista'): None,
    ("D' còtt", 'Soprammattone'): None,
    ("Ara d' na fornata'", 'Fornace'): None,
    ("Buttar all'varia", 'Rovistare'): None,
    ("Aspa d' na filanda", 'Tavella'): None,
    ('Assa del pan', 'Asse'): None,
    ('Gridar a bachètta', 'Gridare a odo'): None,
    ('Da bigliàrd', 'Biglia'): None,
    ("D' tela", 'Ruotalo'): None,
    ('Balanza dla carròzza', 'Bilancia'): None,
    ("Baiar j' oèuv", 'Guazzare'): None,
    ('Baiar ben da om e da dònna', 'Arar bene col bue e coir asino'):
        ('Baiar ben da om e da dònna', "Arar bene col bue e coll'asino"),
    ('Da còrda', 'Funambolo'): None,
    ('Banda o Lastra', 'Lamiera , Piastra'): None,
    ("Baril d' ròba", 'Barile'): None,
    ('Bàss da sonar', 'Basso'): None,
    ('Coli dla birra', 'Birrajo'): None,
    ("Blisgòn d' na muràja", 'Sdrucciolo'): None,
    ('Mètterg su la bocca', 'Mettere a bacca'):
        ('Mètterg su la bocca', 'Mettere a bocca'),
    ("Bocchèin d'na pippa", 'Bocchino'): None,
    ("Bòcla da portar al j'orècci", 'Campanella'): None,
    ('Seguitar a bòjer', 'Bollire'): None,
    ('Bòjer el Vèin', 'Bollire il vino'):
        ('Bòjer el vèin', 'Bollire il vino'),
    ('Boràccia da vèin', 'Borraccia'): None,
    ('Da fornir', 'Forno'): None,
    ("Zugàr d' briccola", 'Far mattonella, o Giuocar di mattonella'):
        ("Zugàr d' briccola", 'Giuocar di mattonella'),
    ("Bròca d' fior", 'Ciocca'): None,
    ("Bucc' dla seda", 'Brocco'): None,
    ('Bus dla eia va', 'Feritoja'): None,
    ('Cadèna da còli', 'Catena'): None,
    ('Galzètti alla góccia', 'Calzette ad ago'):
        ('Calzètti alla góccia', 'Calzette ad ago'),
    ("Camèin d' na ca", 'Cammino o Camino'): None,
    ('Campana da pastèin', 'Campana'): None,
    ("Campana d' veder", 'Campana'): None,
    ("An gh' èsser un can", 'Non essenti ni can, ne gatta'): None,
    ('Càna da sciòpp', 'Canna'): None,
    ('Far cantar', 'Cavare i calcetti altrui'): None,
    ('Ala del capèll', 'Tesa , piega , falda, o Vento'): None,
    ('Capèll da correr', 'Monile'): None,
    ("Caplètt d' na scarpa", 'Cappelletto'): None,
    ('Far carità', 'Far carità, o la carità'):
        ('Far carità', 'Far carità'),
    ('Càma in padèlla', 'Come giostrata'): None,
    ("Cassétta d' un legn'", 'Cassetta'): None,
    ("Cavallètt d' legn' o d' ferr", 'Cavalletto'): None,
    ('Cavar el vèin ecc', 'Attinfere il inno dalla botte'): None,
    ("Gavèzz d' tela", 'Passino'): None,
    ("Gavèzz d' tèrra", 'Passo'): None,
    ('Giapàr el ferdòr', 'Infreddare, Raffreddare'): None,
    ("Ciàva d' un vòlt", 'Chiave'): None,
    ('A co e co', 'A su e su, A pari'): None,
    ('Cica còca', 'Curra curra'): None,
    ("Gnlr d' tutt i color", 'Diventare o Mutarsi di mille colorì'):
        ("Gnìr d' tutt i color", 'Diventare di mille colori'),
    ("Còmod in t' na ca", 'Comodo'): None,
    ('Un coèur da conili', 'Una razza di coniglio'): None,
    ("A cont d' von", 'A conto o per conto et alcuno'):
        ("A cont d' von", "A conto o per conto d'alcuno"),
    ('A bon cont', 'A buon conio'):
        ('A bon cont', 'A buon conto'),
    ('Tirar la còrda o la cordèlla', 'Tirare la corda o la cordèlla'):
        ('Tirar la còrda o la cordèlla', 'Tirare la corda o la cordella'),
    ("Còrg pr' il dònni", 'Guardinfante'): None,
    ("Cornètt in t' la tèsta", 'Cornetto'): None,
    ('Alla correrà', 'Alla corriera'): None,
    ('Mezz crozòn', 'Mezzo crosazzo'): None,
    ('Aver von in cui', 'Aver wio sotto la tacca dello zoccolo'): None,
    ('Fars toèur in cùl', 'Farsi avere in cupola , o in quel servizio'): None,
    ('Tgnlr curt von', 'Tener corto'):
        ('Tgnìr curt von', 'Tener corto'),
    ('In curt', 'Corto'): None,
    ('Dar al foèug', 'Termine'): None,
    ("Dar d' vòlta", 'Cadere'): None,
    ('Dar la prèda', 'Aliare'): None,
    ('Drapp sèmpi', 'Drappo'): None,
    ('Far Va figura a von', 'Farla altrui di figura'):
        ("Far 'na figura a von", 'Farla altrui di figura'),
    ("Fil d' pan", 'Filare'): None,
    ('Far il foèuj', 'Frugare'): None,
    ('Farg la frànza', 'Metter in bocca'): None,
    ('Frar da giàzza', 'Ferrare'): None,
    ("D' frese", 'Di fresco'):
        ("D' fresc", 'Di fresco'),
    ('Star frese', 'Star fresco'):
        ('Star fresc', 'Star fresco'),
    ("Fust d' na scòca", 'Guscio'): None,
    ('Toèurs ci gabèzz', 'Cacarsi il ruzzo'): None,
    ('Gàmber dil roèudi', 'Quarti'): None,
    ('Far un gàmber', 'Pescare'): None,
    ('Dar eì garb', 'Garbare'):
        ('Dar el garb', 'Garbare'),
    ("An gh' èsser né can né gÀt", 'Non esservi ne can ne gatta'):
        ("An gh' èsser né can né gàt", 'Non esservi né can né gatta'),
    ('Aver giudizi', 'Aver senno, Essere costwnato'):
        ('Aver giudizi', 'Aver senno'),
    ('Giustàr sa alla mèj', 'Raffazzonare'): None,
    ('Gozèin da razza', 'Ferro'): None,
    ('Gozèin castra', 'Maiale'): None,
    ("Gran d' na còsa", 'Micino'): None,
    ('Bòjer el granir', 'Girare'): None,
    ('Granata o Ingranata', 'Granato'): None,
    ('Un grass', 'Un lardone'): None,
    ('Esser in grazia di Dio', 'Essere al verde'): None,
    ('Far la grónda', 'Aggrondare, jiggroltare le ciglia'):
        ('Far la grónda', 'Aggrondare'),
    ("Na gròpa d' coràm", 'Un cuoio'): None,
    ('Ala di pèss', 'Puma'): None,
    ('Andir a mont', 'Andare a monte'):
        ('Andar a mont', 'Andare a monte'),
    ("Andar d' gira", 'Gareggiare'): None,
    ('I ciòld', 'Ribadire'): None,
    ("Badacc' pr' i càrr", 'Sbarra'): None,
    ('Bastòn da orb', 'Batocchio'): None,
    ('Bèga da seda', 'Baco'): None,
    ("Bianc di' oeuv", 'Albume'):
        ("Bianc dl'oèuv", 'Albume'),
    ("Toèur d'In bocca", 'Togliere, tórre , rapire di bocca'):
        ("Toèur d' in bocca", 'Togliere, tórre, rapire di bocca'),
    ('Bòcla da portar al ci', 'Campanella'): None,
    ("Un poc d' bon", 'Un mal bigatto'): None,
    ('Da bear', 'Beccherìa'): None,
    ('Andir in broèuda', 'Andar in broda'): None,
    ('Far el cài', 'Incallire'): None,
    ("Capiizz di legn'", 'Mantice'): None,
    ("Color d' càma", 'Color di carne'): None,
    ('Cascar air indrè', 'Dar del culo a leva'):
        ("Cascar all'indrè", 'Dar del culo a leva'),
    ("Cascar i bràzz in t' la zèndra", 'Cascar il fiato'): None,
    ("Castèin d' na gabbia", 'Beccatoio'): None,
    ('Tràr in castèll co', 'Alzare il fi giare'): None,
    ('Calar su dil boti', 'Toccar delle busse'): None,
    ('Cavili dla pollarla', 'Forcella'): None,
    ("In t' la cera", 'Alla cera'): None,
    ("Ciocarlèin d' n' arloèuj", 'Ciondoli'): None,
    ("D' co del mònd", 'In capo al utondo'):
        ("D' co del mònd", 'In capo al mondo'),
    ("D' co d' un ànn", 'In capa ad un anno'):
        ("D' co d' un ànn", 'In capo ad un anno'),
    ("Ròba d' color", 'Panno'): None,
    ('Un colp', 'Un colpo di sangue'): None,
    ('Cordòn del capèll', 'Cordone'): None,
    ('Cortèll da scravàr', 'Parone'): None,
    ('Cortèll dritt', 'Coltello in asta'): None,
    ("Còsta la n' em va", 'Questa non la gabello'): None,
    ("Còta d' pan ecc", 'Cotta'): None,
    ('Còu da prét', 'Cotta'): None,
    ("Créder in t' el pan biànc", 'Non creder dal tetto in su'): None,
    ('Star in crisi', 'Stare al filatoio'): None,
    ('Farg su la erósa', 'Far un crocione ad una cosa'): None,
    ("Cui d' na bòtta", 'Fondo'): None,
    ("Dar 'na culàda", 'Battere ima culata'):
        ("Dar 'na culàda", 'Battere una culata'),
    ("Dent dall' occ'", 'Denti di mezzer o canini'): None,
    ('Parlar tra mezs i dent', 'Favellare tra denti'):
        ('Parlar tra mezz i dent', 'Favellare tra denti'),
    ('Dent del cavali', 'Fagiuoli, Gnomoni'): None,
    ('Alla destèsa', 'A distesa , Alla distesa , A disteso'):
        ('Alla destèsa', 'A distesa, Alla distesa'),
    ('Gnlr su el di', 'Fars di , Farsi giorno'):
        ('Gnìr su el dì', 'Farsi giorno'),
    ('Dacché di è di', "A dì de' nati"): None,
    ("Did d' mese", 'Dito medio'): None,
    ('Andar da Dio', 'Andar in poppa, a vanga , di rondone'): None,
    ('Toèur el du', 'Battere il taccone'): None,
    ("L' ann del du", 'Alle colende greche'): None,
    ("An gh' è mìga diibi", 'Sì, domani'): None,
    ('Alvàr via il dvèlli', 'Sdogare'): None,
    ('Toèur in fall', 'Cogliere in cambio'): None,
    ('Farla da grand', 'Filar del Signore'): None,
    ('Alla fèin di fèin', 'Aìla fin delle fini'):
        ('Alla fèin di fèin', 'Alla fin delle fini'),
    ("Filar 'na bòtta", 'Filare'): None,
    ('Fiorir la strada', 'Fiorire'): None,
    ('Dar foèura', 'Scoprirsi'): None,
    ('Forzèla da maringòn', 'Forcella'): None,
    ('Farg la franca', 'Metter in bocca'): None,
    ('Andar in frega', 'Andare'): None,
    ('I gozèin', 'Reciticcio'): None,
    ('Guardar fiss', 'A fissare'): None,
    ('Guardia dla spada', 'Guardia'): None,
    ("M' èsser ancóra foèura del guss", 'Avere il guscio in capo'):
        ("N' èsser ancóra foèura del guss", 'Avere il guscio in capo'),
}


if __name__ == "__main__":
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    lex = italian_lexicon(DATA, [D])
    dial = collections.Counter()
    for t in texts:                                   # the book's own words count on both sides
        words = [w.lower() for w in WORD.findall(JOIN.sub(r"\1\2", t))]
        lex.update(words)
        dial.update(words)
    for f in ("malaspina", "pariset"):                # and the Parmesan side of the other Parmesan dictionaries
        with open(DATA / "emiliano" / f / "pairs.tsv", encoding="utf-8") as h:
            for line in h:
                dial.update(w.lower() for w in WORD.findall(line.split("\t")[1]))
    rows = {}
    for t in texts:
        for head, d, it in phrases(t):
            if good(d, it, lex) and not head_only(d, it) and \
                    all(dial[w.lower()] >= 4 for w in WORD.findall(d) if len(w) >= 3):
                r = FIX.get((norm(d), norm(it)), (norm(d), norm(it)))
                if r:
                    rows.setdefault(key(r[0]), ("eml", r[0], "it", r[1], "", 0, head))
    write(D, rows.values())
