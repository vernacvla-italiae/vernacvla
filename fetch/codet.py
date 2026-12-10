"""CoDET Italian (github.com/mahfuzibnalam/dialect_mt, ASIt data, CC BY-NC-SA 3.0) -> it/dialect pairs by comune."""
import html, re, sys, unicodedata
from collections import Counter
from pathlib import Path

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data")
OUT = DATA / "comuni" / "codet"
SRC = OUT / "raw" / "repo" / "Italian"

# (area, region, code, file stems without the speaker number); see README.md
AREAS = [
    ("Veneto", "Veneto", "vec", "Agugliaro Altavilla_Vicentina Alte_Ceccato Arsiero Borgoricco Bovolone Briana "
     "Caldogno Camisano_Vicentino Campagnola Carmignano_di_Brenta Ceneda Cesiomaggiore Chies_dAlpago Chioggia "
     "Cirvoi Colognola_ai_Colli Correzzola Due_Carrare Facca Falzè_di_Piave Farra_di_Soligo Galliera_Veneta Gazzo "
     "Gazzolo Ghizzole_di_Montegaldella Illasi Jesolo Lamon Lion Longare Lughignano Lupia_di_Sandrigo Marostica "
     "Maserà_di_Padova Mason_Vicentino Mellame_d’Arsiè Mestre Mirano Monselice Montecchio_Precalcino "
     "Motta_di_Livenza Noale Padova Pianiga Piove_di_Sacco Pontevigodarzere Pramaggiore Puos_dAlpago "
     "Quinto_Vicentino Rivai_di_Arsiè Romano_DEzzelino Rovigo Rovolon Salzano San_Martino_di_Lupari "
     "San_Pietro_in_Gu Santa_Croce_Bigolina Santa_Maria_di_Sala Schio Scorzé Selvazzano_Dentro Solesino "
     "Taglio_di_Po Teolo Terranegra Tezze_sul_Brenta Tignes_di_Pieve_dAlpago Treviso Trissino Valdagno Venezia "
     "Veneziano Verona Veternigo Vicenza Vidor Villafranca_Padovana Villaverla Villorba Zero_Branco Zianigo"),
    ("Venetian of Trentino", "Trentino-Alto Adige", "vec", "Aldeno Castellano Montesover Rovereto Valmorbia"),
    ("Venetian of Friuli-VG", "Friuli-Venezia Giulia", "vec", "Palmanova Trieste"),
    ("Ladin, Dolomites (Badia, Gardena, Fassa, Fodom)", "Trentino-Alto Adige/Veneto", "lld",
     "Corvara San_Leonardo Ortisei Selva_di_Val_Gardena Pozza_di_Fassa Cazet"),
    ("Ladin of Belluno (Cadore, Comelico, Agordino)", "Veneto", "lld",
     "Calalzo_di_Cadore Padola Peaio Pozzale_di_cadore Tai_di_Cadore Vodo_di_Cadore Laste_di_Rocca_Pietore "
     "Rocca_Pietore Falcade Cencenighe_Agordino"),
    ("Nonese (Val di Non)", "Trentino-Alto Adige", "lld", "Amblar Nones Revò Ronzone"),
    ("Friulian", "Friuli-Venezia Giulia", "fur", "Aquileia Cividale Collina Cordenons Gorizia Lucanico Lucinico "
     "Moimacco Nimis Palazzolo_dello_Stella Qualso Remanzacco Sutrio Udine"),
    ("Western Friulian (Valcellina, Erto)", "Friuli-Venezia Giulia", "fur",
     "Andreis Barcis Cimolais Claut Erto Montereale_Valcellina"),
    ("Friulian of eastern Veneto", "Veneto", "fur", "Cesarolo San_Michele_al_Tagliamento Teglio_Veneto"),
    ("Lombardy", "Lombardia", "lmo", "Albosaggia Borgonato Bormio Brione Calcinate Frontale_di_Sondalo Grosio Iseo "
     "Lecco Livigno Lonato Malonno Milano Monno Schenone Semogo Valfurva Vaprio_dAdda Villa_di_Chiavenna "
     "Villa_di_Tirano Vione"),
    ("Lombard of Ticino", "Ticino (CH)", "lmo", "Comano"),
    ("Lombard of Novara", "Piemonte", "lmo", "Borgomanero Trecate"),
    ("Piedmont", "Piemonte", "pms", "Alba Borgofranco_dIvrea Borgo_San_Martino Calliano Moncalieri Mondovì Poirino "
     "Riva_presso_Chieri Rivarossa_Canavese Tollegno Torino"),
    ("Piedmontese of Val Bormida", "Liguria", "pms", "Altare Cairo_Montenotte Calizzano Carcare Pontinvrea"),
    ("Occitan valleys", "Piemonte", "oci", "Prà_del_Torno Ramats Rodoretto"),
    ("Liguria", "Liguria", "lij", "Alassio Arcola Arenzano Arzeno Borghetto_di_Vara Casarza_Ligure Chiavari Cicagna "
     "Favale_di_Malvaro Finale_Ligure La_Spezia Oneglia Reisoni Riomaggiore Savona Taggia Vallecrosia"),
    ("Ligurian of Novi (Oltregiogo)", "Piemonte", "lij", "Novi_Ligure"),
    ("Tabarchino", "Sardegna", "lij", "Tabarchino"),
    ("Emilia-Romagna", "Emilia-Romagna", "eml", "Bologna Bondeno Carpi Cesena Cesesa Ferrara Forlì Luzzara Rimini"),
    ("Emilian of Lombardy (Mantua, Casalasco)", "Lombardia", "eml",
     "Bagnolo_S._Vito Casalmaggiore Mantova Redondesco"),
    ("Emilian of Alto Polesine", "Veneto", "eml", "Bergantino"),
    ("Romagnol of northern Marche", "Marche", "eml", "Granarola"),
    ("Carrarese", "Toscana", "eml", "Carrara"),
    ("Cimbrian", "Veneto/Trentino", "cim", "Giazza Luserna"),
    ("Mocheno", "Trentino-Alto Adige", "mhn", "Palù_del_Fersina"),
    ("Central (Tuscany, Umbria, Marche, Lazio)", "Toscana/Umbria/Marche/Lazio", "cit",
     "Firenze Colle_Val_dElsa Paciano Orvietano Macerata Osimo Treia Marchigiano Bagnoregio Civita_di_Bagnoregio "
     "Lubriano Monterotondo Roma Romanesco Morolo"),
    ("Abruzzo", "Abruzzo", "abr", "Aquilano LAquila Castiglione_Messer_Marino Lanciano Liscia Martinsicuro "
     "Pennapiedimonte Pescara Pianella San_Valentino San_Valentino_in_Abruzzo_Citeriore"),
    ("Molise", "Molise", "mol", "Campobasso Termoli San_Martino_in_Pensilis"),
    ("Campania", "Campania", "nap", "Ariano_Irpino Bagnoli_Irpino Calitri Cardito Carife Gragnano Marcianise "
     "Montecalvo_Irpino Montella Napoli Salerno Scampitella Torre_del_Greco Trevico"),
    ("Apulian (Bari, Taranto, Gargano)", "Puglia", "apu", "Bari Capurso Triggiano Molfetta Locorotondo "
     "Martina_Franca Massafra Taranto Lesina San_Marco_in_Lamis"),
    ("Salentino", "Puglia", "sal", "Campi_Salentina Carosino Castrignano_del_Capo Copertino Corigliano_dOtranto "
     "Cutrofiano Faggiano Francavilla_Fontana Gallipoli Grottaglie Lecce Lizzano Maglie Monteiasi Monteroni Nardò "
     "Ortelle San_Cesario_di_Lecce Soleto Squinzano Trepuzzi Tricase Vitigliano"),
    ("Basilicata", "Basilicata", "luc", "Melfi Venosa"),
    ("Calabria", "Calabria", "cal", "Cosenza Crotone Laino_Castello Locri Monasterace Papasidero Terravecchia"),
    ("Sicily", "Sicilia", "scn", "Biancavilla Catania Corleone Mazara_del_Vallo Messina Mussomeli Palermo Ragusa "
     "Sciacca Sinagra Troina"),
    ("Sardinian (Logudorese, Nuorese, Campidanese)", "Sardegna", "srd", "Bitti Ossi Posada Iglesias Villacidro"),
]
PLACE = {s.lower(): (a, r, c) for a, r, c, ss in AREAS for s in ss.split()}
# different spellings or frazioni of one comune go to the same group
ALIAS = {"veneziano": "venezia", "aquilano": "laquila", "romanesco": "roma", "lucanico": "lucinico",
         "san_valentino_in_abruzzo_citeriore": "san_valentino", "civita_di_bagnoregio": "bagnoregio",
         "peaio": "vodo_di_cadore", "laste_di_rocca_pietore": "rocca_pietore"}
SKIP_FILES = {"Padova100"}  # one line, "Prima versione aggiornata"

CONT = "\x80-\xbf€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ"
MOJI = re.compile("[\xc2-\xf4][%s]{1,3}" % CONT)
BAD = re.compile("[Ã\x00-\x08\x0b-\x1f\x7f-\x9f]|â€")
META = re.compile(r"\bNB\b|tradu|[Mm]eglio|peggio|Direi|Quindi|non si dice|letterale|senso|oggigiorno|"
                  r"cfr\.|oppure|\?\?|\.\.|…|“|=|\[|\]")


def unmoji(m):
    t = m.group(0)
    for enc in ("cp1252", "latin-1"):
        try:
            u = t.encode(enc).decode("utf-8")
            return t if re.search("[\x00-\x1f\x7f-\x9f]", u) else u
        except UnicodeError:
            pass
    return t


def norm(s):
    s = html.unescape(s)
    for _ in range(4):
        s2 = MOJI.sub(unmoji, s)
        if s2 == s:
            break
        s = s2
    s = re.sub("Ã(?=[ ?.!,]|$)", "à", s)
    s = re.sub(r"([aeiouAEIOU]) ?`", lambda m: m.group(1) + "\u0300", s.replace("\t", " "))
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()


def paren(m):  # optional letters inside a word, c(h)e -> che; any other parenthesis is a note or a variant
    return m.group(1) if re.fullmatch(r"[^\W\d_]{1,3}", m.group(1)) and m.start() and m.string[m.start() - 1].isalpha() else ""


def first_variant(s):
    s = re.sub(r"\s*/\s*-\w+", "", s)                # riva / -e
    s = re.split(r"\s+/\s*|\s*/\s+", s)[0]           # whole-sentence alternatives
    while re.search(r"(\S+)/\S+", s):                # word alternatives
        s = re.sub(r"(\S+?)/\S+", r"\1", s, count=1)
    return s


def clean_text(s):
    s = norm(s)
    if not s or BAD.search(s) or s[0] in "*+":
        return ""
    s = re.sub(r"\(([^()]*)\)", paren, s)
    if META.search(s) or "(" in s or ")" in s:
        return ""
    s = first_variant(s)
    return re.sub(r"\s+([?!.,])", r"\1", re.sub(r"\s+", " ", s)).strip(" /-!").strip()


def clean_ref(s):
    s = norm(s).replace("( vista)", "")
    s = first_variant(re.sub(r"\(\s*([^()]*?)\s*\)", r"\1", s))
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    return re.sub(r"[\W_]+", "", s.lower())


def letters(s):
    return sum(ch.isalpha() for ch in s)


std = [clean_ref(l) for l in (SRC / "Standard.ita").read_text(encoding="utf-8").split("\n")]
rows, seen, unmapped, drops = [], set(), set(), Counter()
for f in sorted(SRC.glob("*.ita")):
    if f.stem == "Standard" or f.stem in SKIP_FILES:
        continue
    place = re.sub(r"[\d_]*$", "", f.stem)
    if place.lower() not in PLACE:
        unmapped.add(place)
        continue
    area, region, code = PLACE[place.lower()]
    group = ALIAS.get(place.lower(), place.lower())
    for i, line in enumerate(f.read_text(encoding="utf-8").split("\n")[:len(std)]):
        if not line.strip():
            continue
        t, r = clean_text(line), std[i]
        if not t:
            drops["note/placeholder/encoding"] += 1
            continue
        if letters(t) < 3 or letters(r) < 3 or key(t) == key(r):
            drops["short or same as Italian"] += 1
            continue
        if not 1 / 3 <= len(t) / len(r) <= 3:
            drops["length ratio"] += 1
            continue
        if (code, t, r) in seen:
            drops["duplicate"] += 1
            continue
        seen.add((code, t, r))
        rows.append((code, t, "it", r, "", "1", group, region, place))

with open(OUT / "pairs.tsv", "w", encoding="utf-8") as fh:
    fh.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\tregion\tcomune\n")
    for row in rows:
        fh.write("\t".join(row) + "\n")

print(len(rows), "pairs;", dict(drops), "; unmapped:", sorted(unmapped) or "none")
by_area = Counter()
groups = {}
for code, *_, group, region, place in rows:
    a = PLACE[place.lower()][0]
    by_area[a] += 1
    groups.setdefault(a, set()).add(group)
for a, r, c, _ in AREAS:
    print(f"| {a} | {r} | {c} | {len(groups.get(a, ()))} | {by_area[a]} |")
print(Counter(r[0] for r in rows).most_common())
