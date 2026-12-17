"""Phrases of the Vocabolario parmigiano-italiano of Carlo Malaspina (Parma, Carmignani, 1856-1859, 4 volumes,
public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/malaspina.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Parmesan phrase. [Label.] Italian rendering. Comment."
("Parer 'na saraca. Esser magro allampanato", "Tirar l'acqua al so molén. Tirar l'acqua al suo mulino"); the pair
kept is the Parmesan phrase with the Italian up to the first full stop, semicolon, colon or bracket, after the
labels ("T. de' Giuoc.", "Fig.", "Prov."). Proverbs printed in small capitals are put in sentence case. Headwords,
cross references, explanations, Parmesan sides with words ending in -o or -e and pairs with misread words are left
out as described in _periodvocab.py: a Parmesan word is taken as misread when read fewer than 3 times in the 4
volumes, an Italian word when also read fewer than 3 times in the Italian side of the other sources of data/. A
one-word Italian that is the cognate of the first Parmesan word, an Italian equal to the Parmesan or with a word
cut by the OCR ("Gam' bo") is dropped too (good() below). On top of that (strict() below) every Italian word must
be in the Italian side of the clean sources of data/, a short word must be a function word, the Italian must not end
on a preposition or an article nor hold a label or an explanation ("Metaf", "come dicevano", "cioè"), a one-word
Italian of a longer Parmesan phrase is dropped (often the head noun, not a translation: "Canon del s'ciàr —
Condotto"), and every Parmesan word must be in the other Emilian sources of data/ or read 20 times in the book, a
short one in a list of Parmesan function words ("db", "Dbl", "puh" are misreadings). The OCR has errors, so the
pairs are not clean; group is the word of the phrase that matches the headword (the headwords in small capitals are
misread too: "RoGiT" for "Rógna"), empty when none does.
"""
import collections, csv, gzip, re, sys, pathlib, time, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import norm, write
from _periodvocab import italian_lexicon, pairs

# one Google scan per volume: A-C, D-L, M-R, S-Z
IDS = ["vocabolarioparm00malagoog", "vocabolarioparm03malagoog", "vocabolarioparm05malagoog",
       "vocabolarioparm04malagoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "malaspina"
OWN = [DATA / "emiliano" / "malaspina", DATA / "emiliano" / "foresti"]   # folders read by _periodvocab
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]

if "--download" in sys.argv:
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)



def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


# words that end in an apostrophe in plain Italian ("d' aria", "all' erta", "de' piedi"); any other word followed
# by an apostrophe and a space is a word cut by the OCR ("Gam' bo", "Racco' gliere", "Sciala' quare")
ELIDED = set("d l s n c m t v un de ne che ch po pò be quest quell bell sant mezz tutt dell all nell sull dall "
             "coll pell tant quant grand a e i co pe da que mo fra su to ve gl tra anch com prim fòss foss accorr "
             "quand senz null alcun buon gran".split())


# a capital inside the Italian, not after a comma, "o", "e" or a preposition of a proper noun ("Acqua d' Aglio",
# "Carta di Londra", "Spennare o Spiumare")
MIDCAP = re.compile(r"(?<![,\s'’])(?<!\bo)(?<!\be)(?<!\bed)(?<!\bdi)(?<!\bdel)(?<!\bdella)(?<!\bla)(?<!\bda)"
                    r"\s+(?!Dio\b)[A-ZÀ-Ý]")


def good(d, i):
    """Drops a one-word Italian that is only the cognate of the first word of a longer phrase ("Testa del fus",
    "Testa"; often the head noun of the entry, not a translation), an Italian equal to the Parmesan, and an Italian
    with a word cut by the OCR at a line break ("Gam' bo", "Racco' gliere") or two renderings run together."""
    dw, iw = d.split(), i.split()
    if len(iw) == 1 and len(dw) >= 2 and plain(iw[0])[:3] == plain(dw[0])[:3]:
        return False
    if plain(d) == plain(i) or re.search(r"\w'$", i):            # "Ceruleo'": a word cut at the end of the line
        return False
    if MIDCAP.search(i):            # pieces of two renderings run together ("Buttar negl Rinfacciare")
        return False
    return not any(a.lower() not in ELIDED for a in re.findall(r"(\w+)' \w", i))


W = re.compile(r"[^\W\d_]+")
FUNC_IT = set("a e i o è ad ed od di da in su al ai il lo la le gli un uno una del dei della delle dello degli dal dai "
              "dalla nel nei nella nelle col coi con per tra fra che chi non ne ci si mi ti vi ma se no sì già più pel "
              "fa va do sa sta può ho ha mo tu io lui noi voi tal qual po me te sé".split())
END_BAD = set("a e i o di da in su con per tra fra il lo la le gli un uno una del dei della delle dello degli dal dalla "
              "nel nella col che al ai alla alle ed ad pel".split())
EXPL = re.compile(r"\b(?:come dic\w*|dett[oa]|cioè|si dice|dicesi|diconsi|vale|chiamasi|sorta|specie|ecc|per lo più|"
                  r"propriamente|metaf|fig|prov|scherz|iron|volg|dimin|accr|pegg|term|vezz)\b", re.I)
# Parmesan words of one or two letters
SHORT_PR = set("a d da la in el na un i il l di su al e dl so zo t an o ca de pe pr n om j ch s ha zò ai né co va "
               "li aj du dì fa è gh u ne do ci lu po pò me dà lì ce te là se ti sa sé ad dò sù mi vi sì".split())


def counts(data, side, keep):
    """Word counts of one side (1 = text, 3 = ref) of the rows that keep(folder, row) accepts, over data/."""
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.resolve() in {o.resolve() for o in OWN}:
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 6 and keep(f.parent, p):
                    c.update(w.lower() for w in W.findall(p[side]))
    return c


def strict(d, i, freq, it_clean, emilian):
    """The tighter filter described above: Italian words in the clean sources, no cut or explaining Italian, no
    one-word Italian of a longer phrase, Parmesan words in the other Emilian sources or frequent in the book."""
    if re.search(r"\w[A-ZÀ-Ý]", d + " " + i) or EXPL.search(i):
        return False
    ws = [w.lower() for w in W.findall(i)]
    if not ws or ws[-1] in END_BAD or len(ws[-1]) == 1:
        return False
    if len(ws) == 1 and len(W.findall(d)) >= 2:
        return False

    def known(w):
        return (w in FUNC_IT or it_clean[w] >= 2 or "j" in w and known(w.replace("j", "i"))
                or re.search(r"[aei]r$", w) and it_clean[w + "e"] >= 2)     # "Tirar", "aver"
    if not all(known(w) if len(w) > 2 else w in FUNC_IT for w in ws):
        return False
    return all(w in SHORT_PR if len(w) <= 2 else emilian[w] >= 2 or freq[w] >= 20 for w in W.findall(d.lower()))


# (Parmesan, Italian) as kept by the filters above -> corrected pair, or None to drop it: a hand pass over the
# 760 pairs left by good() and strict() drops the phrases cut by the OCR ("A mont", "Na vita"), the misaligned
# renderings ("Mezz quart" -> "Ma io"), the explanations and the Italian that cannot be restored, and mends the
# Italian or Parmesan words misread in the rest ("alt incanto" -> "all'incanto", "gap" -> "cap"). The "n'n" of
# "bòn'na", "lón'na" is the spelling of the book, not a misreading.
FIX = {
    ('Va continua', 'Febbre continua'): None,
    ('Na dritta', 'Lesina retta'): None,
    ('Pont scòs', 'Punto cieco'): None,
    ('Sbassar la testa', 'Baciare il manipolo'): None,
    ("Trars all'acqua", 'Venir alle buone'): None,
    ('A botta', 'A mezza botte'): None,
    ('Acqua morta', 'Fondo morto'): None,
    ('Dar acqua', 'Comandare il pane'): None,
    ("Lavorar sott'acqua", "Far il cosi sott'acqua"):
        ("Lavorar sott'acqua", "Far le cose sott'acqua"),
    ("Ai ch' ha fatt el co", 'Aglio capitato'): None,
    ('A mont', 'Andare a monte'): None,
    ('Andar ben', 'Essere addosso'): None,
    ('In umor', 'Andar in succhio'): None,
    ('Andar su', 'Mandare al lecco'): None,
    ('Andar zò', 'Richiedere la terra'): None,
    ('Arar a piana', 'Lavorare alla pari'): None,
    ('Argent viv', 'Mercurio, Argento vivo e Latin'):
        ('Argent viv', 'Mercurio, Argento vivo'),
    ("Aria bon'na", 'Aria di buon tempo'):
        ("Aria bòn'na", 'Aria di buon tempo'),
    ('In aria', 'Dar aria'): None,
    ("Gnir dl' aria", 'Gettar brezza'): None,
    ('I pezz', 'Rimettere un pezzo'): None,
    ("Dir all'asta", 'Dire alt incanto'):
        ("Dir all'asta", "Dire all'incanto"),
    ('Esser semper in ball', 'Esseri di mezzo'):
        ('Esser semper in ball', 'Essere di mezzo'),
    ('Festa da ball', 'Ballo, Vegli magnifica'): None,
    ('Fianch bass', 'Piazza da basso'): None,
    ('Far baràca', 'Par giornata'): None,
    ('Métter i baràtt', 'Cartolina un foglio errato'): None,
    ('Tgnir dritt la barca', 'Mantenere la barca'): None,
    ('Corda da travers', 'Va e viene'): None,
    ('Ter in bcòn', 'Mandare in brani'): None,
    ("Esser d' coll bèll", 'Essere gran tempo'): None,
    ('Ben con ben', 'Dio con bene'): None,
    ('Esser ben', 'Metter bene'): None,
    ('Tar ben', 'Far senno'): None,
    ('Andar in bestia', 'Entrare in bestie'):
        ('Andar in bestia', 'Entrare in bestia'),
    ('Esser bianca', 'Essere bianca'): None,
    ("Aver 'na gran bocca", 'Essere uno spara pane'): None,
    ('Far star a bocca averta', 'Tenere i bocca aperta'):
        ('Far star a bocca averta', 'Tenere a bocca aperta'),
    ('Bolla del sol', 'La capitale'): None,
    ("Esser un poc d' don", 'Non essere netta farina'): None,
    ('Star don', "Stare cheto com' olio"): None,
    ('Esser in ti bras', 'Aspettare a gloria'): None,
    ('Quantità di braccia', 'Misura di braccia'): None,
    ('Brusàr via la ròba', 'Andar via a ruba'): None,
    ('Esser con el co alla busa', 'Avere la bocca sulla bara'): None,
    ('Esser foeura dal boschi', 'Essere uscito dalla balia'): None,
    ('Calar el più bel', 'Mancar il verbo principale'): None,
    ('Gnir calda', 'Andar a cane'): None,
    ('Na vita', 'Calce viva'): None,
    ("Gambi in t' i soldà", 'Supplente, Cambio'): None,
    ('Càn da du nas', 'Cane da due'): None,
    ('Càn cross', 'Pesce grosso'): None,
    ('Per gap', 'Cosa per cosa'):
        ('Per cap', 'Cosa per cosa'),
    ('Un bel gap!', 'Un bel cesto'):
        ('Un bel cap!', 'Un bel cesto'),
    ('Vestir da gap a pe', 'Rivestire dal capo alle piante'):
        ('Vestir da cap a pe', 'Rivestire dal capo alle piante'),
    ('Capa in foéura', 'Gola a padiglione'): None,
    ('Capéll basa', 'Cappello raso'): None,
    ('Aver da càr, Sa vèr da càr', 'Aver caro'):
        ('Aver da càr', 'Aver caro'),
    ('Aver fatt il so cara vani', 'Aver fatto la sua carovana'): None,
    ('Carbòn mal passa', 'Carbone mal cotto'): None,
    ("Gir d' cassa", 'Conto morto a cassa'): None,
    ("N'aver gnanca per la cassa", 'Aver uno in quel servigio'): None,
    ('Esser a ca valer, èsser in santa Franca', 'Esser a cavallo'): None,
    ("Cayall che s' butta per tèra", 'Cavallo che si protende per terra'):
        ("Cavall che s' butta per tèra", 'Cavallo che si protende per terra'),
    ('Star a cayall', 'Star vicino'): None,
    ('Tgnir el cayall', 'Portare o onere il broncio'): None,
    ('Dì azz', 'Zucche fritte'): None,
    ('Far la cazza', 'Far la pera'): None,
    ('Fatt a ce', 'Fatto a curva'): None,
    ("Chi d' co", 'Qui vicino'): None,
    ('Del còll', 'Cannone del collo'): None,
    ('Color fén', 'Color che regge'): None,
    ('Color matt', 'Color che non regge'): None,
    ('Far dov parti in comedia', 'Cantare e portar'): None,
    ("Comprar fina l' aria , An comprar l' aria perché dio la manda", 'Avere a comperare infino al sole'): None,
    ('Dir in confidenza', 'Porre in credenza, In segreto'): None,
    ('Dar u consìgna', 'Far la consegna'):
        ('Dar la consìgna', 'Far la consegna'),
    ('Con coragg', 'Virilmente, In mente'):
        ('Con coragg', 'Virilmente'),
    ('Córrer adrè', 'Correr dietro, caccia'):
        ('Córrer adrè', 'Correr dietro'),
    ('Far el prim cors', 'Fare il fusto'): None,
    ('A mezza còsta, a mezza costa', 'Alla metà della costa, ossia del colle'):
        ('A mezza còsta', 'Alla metà della costa'),
    ('Cóva del can', 'Briglia della noce'): None,
    ("Culata d' na campana", 'Testa, Testata'): None,
    ('Second cusén', 'Nipote cugino'): None,
    ('Dar adrè', 'Dar dentro'): None,
    ('Dar el foéugh', 'Far rio'): None,
    ('Dar sòtta', 'Regger la celia'): None,
    ('Dia zò', 'Dar giù'):
        ('Dar zò', 'Dar giù'),
    ('Mostrar i dént', 'Mostri denti, il viso'):
        ('Mostrar i dént', 'Mostrare i denti'),
    ("Di d' fèsta", 'Di festivo'):
        ("Di d' fèsta", 'Dì festivo'),
    ('Gnìr su el dì, Pars di', 'Farsi no'): None,
    ('Cazzar zò i dio', 'Far a chi sta'): None,
    ('Dir tutt', 'Dar libro e carte'): None,
    ('Dar da dir', 'Dar che dire, scorgere'):
        ('Dar da dir', 'Dar che dire'),
    ("D' dò", 'Posta doppia'): None,
    ("Donna d' mond", 'Femmina da Donna da partito'): None,
    ('Far effétt', 'Par effetto'):
        ('Far effétt', 'Far effetto'),
    ('Èsser un sù e zò', 'Essere un mal'): None,
    ("Anch' mancar un ett", 'Essere a un pelo'): None,
    ('Fabrica bassa', 'Fabbrica che cova'): None,
    ('Trovar in fall', 'Corre in frode'): None,
    ('Far da lòr', 'Pescar per sé, perchè'): None,
    ('Far il cosi che va', 'Pigliar i pel verso'): None,
    ('Far pan', 'Far le ciambelle'): None,
    ("Èsser tutta farén'na", 'Essere tutta'): None,
    ("Far el bus in tla farén'na", 'Far la tosa nella farina'): None,
    ("Fàss d' bosch", 'Fascine di bosco o grosse'):
        ("Fàss d' bosch", 'Fascine di bosco'),
    ("Far I fatt d' ca", 'Far le masserizie della casa'):
        ("Far i fatt d' ca", 'Far le masserizie della casa'),
    ('Fazia franca', 'Viso aperto fermo'):
        ('Fazia franca', 'Viso aperto'),
    ('Tajar la fazia', 'Fender la mezzo'): None,
    ('A la fén', 'Alla per fine'):
        ('A la fén', 'Alla fine'),
    ('Dla collana', 'Esse collana'): None,
    ('Far brutta figura', 'Far mala vista cattiva mostra'):
        ('Far brutta figura', 'Far mala vista'),
    ('Cavar el pezz', 'Girar la forma'): None,
    ('Lett del fium', 'Alveo o Lei fiume'):
        ('Lett del fium', 'Alveo del fiume'),
    ("Esser in t'el foéugh", 'Essere sulla sveglia'): None,
    ('Foèuja rotta', 'Foglia da farina'): None,
    ("Dar 'na mèza cola", 'Dare una leggera'): None,
    ('Forma in tocch', 'Forma a buon modello'): None,
    ("A dall' j' ali", 'Formica feconda'): None,
    ('A rossa', 'Formica fora legno'): None,
    ('Buon per te', 'Buon per lui'): None,
    ('Va da cavall', 'Febbre ardente'): None,
    ('Va del latt', 'Febbre lattea'): None,
    ('Grossa, fetta', 'Fetta grande'): None,
    ('Aver del fum', 'Aver grande umore'): None,
    ("A d' matt", 'Nidiata di pazzi'): None,
    ('Cara cla gioja', 'Gioja, oppure bella gioja'): None,
    ('Gnìr car', 'Costar caro'): None,
    ('Far goder', 'Dare altrui per Dio'): None,
    ('Far góla', 'Fare, o dar gola'):
        ('Far góla', 'Fare gola'),
    ('Fàres grand', 'Farsi grande, dar il milione'):
        ('Fàres grand', 'Farsi grande'),
    ('Una grazia', 'Donare una grazia'): None,
    ('Alzar la gresta', 'Rizzare, Alzar la cresta'):
        ('Alzar la gresta', 'Alzar la cresta'),
    ("Dar d' cross", 'Far gli occhi grossi'): None,
    ('Gnìr zo de cross', 'Donare alla grande'): None,
    ('Grupp da seda', 'Nodo doppio'): None,
    ('Grupp del fil ecc', 'Nodo secco'): None,
    ('I indré', 'Tenere indietro'): None,
    ('Pars da un la', 'Dar luogo'): None,
    ("Bòn'na da oèuv e da latt", 'Da e da sella'): None,
    ('Far gnìr al latt ecc', 'Far ven senapa al naso'): None,
    ('Andar a ca dal lavór', 'Uscir pera'): None,
    ('Li li', 'Lima lima'): None,
    ('Aver li', 'Aver pronto'): None,
    ("Esser longh d' man", 'Esser manesco, manuale'):
        ("Esser longh d' man", 'Esser manesco'),
    ("Calar' la lón'na", 'Dar la volta la luna'):
        ("Calar la lón'na", 'Dar la volta la luna'),
    ('Dar da magnar', 'Dar mangiare, o Dar da mangiare'):
        ('Dar da magnar', 'Dar da mangiare'),
    ('Mal del tira', 'Mal del tiro'): None,
    ('A ca il man', 'Le mani a voi'): None,
    ('Aver man', 'Aver voce o mano'):
        ('Aver man', 'Aver mano'),
    ('Da man', 'Manuale, Mane'): None,
    ('Dar la man', 'Dare la mi il luogo'): None,
    ('Dar man porta', 'Dar ma efficacemente , con forza'): None,
    ("Per d' man", 'A mano con alcuno'): None,
    ('Tgnìr a man', 'Tener la mula'): None,
    ('Mandar su', 'Ritirare le maglie'): None,
    ("Assa d' mezz", 'Palco di mezzo'): None,
    ('Tazza da brod', 'Tazza o Ciotola da brodo'):
        ('Tazza da brod', 'Tazza da brodo'),
    ('Dop la mèrda', 'Contar uno zero'): None,
    ('Messa bassa', 'Messa piana, letta'):
        ('Messa bassa', 'Messa piana'),
    ("D' lingua", 'Maestro di lingua'): None,
    ('Métter su o métter denter', 'Imprigionare, Arrestare, metter prigione'):
        ('Métter su o métter denter', 'Imprigionare, Arrestare'),
    ('A mezz e mezz', 'A mezzo legno'): None,
    ('Dar I mezz', 'Dar via'): None,
    ('Essa A mezz', 'Essere in causa'): None,
    ('Mezza festa', 'Mezza festa, devozione'):
        ('Mezza festa', 'Mezza festa'),
    ('Mezz quart', 'Ma io'): None,
    ('Un bon mìa', 'Un grosso mi'): None,
    ("D' mira", 'Por la mira'): None,
    ('Un nulla', 'Una miseria'): None,
    ('Mnar bon', 'Menar buono concesso'):
        ('Mnar bon', 'Menar buono'),
    ('Molén da fén', 'Mac china da fino'): None,
    ("Metter all'onor del mond", 'Mettere alt onor del mondo'):
        ("Metter all'onor del mond", "Mettere all'onor del mondo"),
    ('La monta', 'Menar le bestie'): None,
    ('Andar a mort', 'Andare al morto'): None,
    ('Un mort in pe', 'Una morte'): None,
    ('Chi la msura la dura', 'Chi si misura la dura'):
        ('Chi la msura la dura', 'Chi la misura la dura'),
    ('A mus a mus', 'A viso a vi'):
        ('A mus a mus', 'A viso a viso'),
    ("Dirla in t'el mus", 'Dir i viso aperto'):
        ("Dirla in t'el mus", 'Dire in viso aperto'),
    ('Parlar con el mus', 'Dii viso'): None,
    ('Aver nov', 'Aver nome'): None,
    ("Pagar l'occ'", 'Aver occhio'): None,
    ('In odi', 'Rendere odioso'): None,
    ('Om regola', 'Uomo assegnato'): None,
    ('Dar ombra', 'Dar ombra, o martello'):
        ('Dar ombra', 'Dar ombra'),
    ("Padròn d' bottega", 'Maestro, se fa un mestiere'): None,
    ("Dinar ch' la paga", 'Non ha'): None,
    ('Aver la panza alla gola', 'Aver il corpo a gola, essere col corpo a gola'):
        ('Aver la panza alla gola', 'Aver il corpo a gola'),
    ('Andar da papa', 'Andar di i in poppa'): None,
    ("Mancar d' parola", 'Mentir la parola, Mancar di fede'):
        ("Mancar d' parola", 'Mancar di parola'),
    ('Da parta', 'In nome'): None,
    ('Far I so pass', 'Fare i suoi passi'):
        ('Far i so pass', 'Fare i suoi passi'),
    ('Passar, i sign', 'Passare i termini'): None,
    ("Passar 'na montagna", 'Tra un monte'): None,
    ('Pènna da scriver', 'Penna, Strumento noto col quale si scrive'):
        ('Pènna da scriver', 'Penna da scrivere'),
    ('Pers per pers', 'Vada del resto'): None,
    ('A nota', 'Pettine da mite'): None,
    ("Pianta d' na ca", 'Tipo, Pian'): None,
    ('Pizz A occ', 'Merlo tagliato'): None,
    ('E po', "Po' poi"):
        ('E po', 'E poi'),
    ("D' ferr", 'Ponte di ferro'): None,
    ('Pont interza', 'Punto intrecciato'): None,
    ('Far un font', 'Lavorare una maglia'): None,
    ('In font', 'In punto'):
        ('In pont', 'In punto'),
    ("Testa d' font", 'Coscia di pan'): None,
    ('Porta del vèr', 'Punta, Fuoco'): None,
    ('Tgnir la ponta', 'Tener la Non la ceder per poco'): None,
    ('A soma', 'Porta pura'): None,
    ('Pars portar', 'Farsi soma'): None,
    ('Mandar uno a posta', 'Lavorare a posta'): None,
    ('Per la qual', 'Gran cosa'): None,
    ("Riga d' scrittura", 'Verso, Riga'): None,
    ('Un leva leva', 'Un serra serra'): None,
    ('Rossa o Tri', 'Palla rossa'): None,
    ('Sabbia da vidi', 'Arena dolce'): None,
    ('Sal cross', 'Sale marino o bianco'): None,
    ('Saltar in posta', 'Pigliar caccia'): None,
    ('Passar del sanghev', 'Andar del corpo sangue'): None,
    ('Andar sarà', 'Andare, Essere o Star serrato'): None,
    ("Sta 'na volta savi", 'Sia di grazia cheto'): None,
    ("Dar la 'bòn'na sira Dar la buona sera", 'Salutare altrui nel tempo della sera'):
        ("Dar la bòn'na sira", 'Dar la buona sera'),
    ('Sona campani!', 'Sonate un doppio'): None,
    ('Sonar la messa', 'Sonare a mena'): None,
    ("Dar d' sotta", 'Mettere a leva alcuno'): None,
    ('Mandar sotta', 'Far affrontare alcuno'): None,
    ("Andar che 'na spada", 'Andar latino'): None,
    ("Spudar in t'un sit", 'Toccar bomba'): None,
    ('Far sta', 'Star ritto'): None,
    ('Stampa fata a man', 'Prova, Bozza'): None,
    ('Andar in fass', 'Cascare in penta'): None,
    ("Star a 'ha pittura", 'Stare a capello'): None,
    ('Su e su', 'Par pari'): None,
    ("An valer 'na pippa d' tabacch", 'Non valere una scorza di note'):
        ("An valer 'na pippa d' tabacch", 'Non valere una scorza di noce'),
    ('Tajar i pagn adoss', 'Tagliar la legna addosso ad alcuno'): None,
    ('Tajar la strada', 'Tagliare il no, la strada o la via'):
        ('Tajar la strada', 'Tagliare la strada'),
    ('Tant e quant e lu', 'Al par di lui'): None,
    ('Un altra volta tant', 'Altrettanto, Tanta quanta era la prima data'):
        ('Un altra volta tant', 'Altrettanto'),
    ('Tavla nigra', 'Tavoletta da forme'): None,
    ('Tavla rotonda', 'La mensa comune negli alberghi e simili'): None,
    ('Tazza del caliz', 'Vasetto, Coppa'): None,
    ('Tela con la gola', 'Tela colla salda'): None,
    ('Testa del mazz', 'Capo dai mazzo'):
        ('Testa del mazz', 'Capo del mazzo'),
    ("Testa d' mòr", 'Capo o Cavezza di moro'): None,
    ('Tirar att', 'Gettare, Dire, Tirare'): None,
    ('Da téla', 'Telajo da tela'): None,
    ('Tràr un crist', 'Sonare a fesso'): None,
    ('Travérs del canon', 'Traversa di cannella o di coscia'): None,
    ("Tromba marén'iia", 'Tromba marina'):
        ("Tromba marén'na", 'Tromba marina'),
    ('Pur tropp!', 'Par troppo'):
        ('Pur tropp!', 'Pur troppo'),
    ("Andar sotta l' uss", 'Andar sotto'): None,
    ("Man d' vanga", 'Puntata di vanga'): None,
    ("Aver del vecc'", 'Avere il vecchino'): None,
    ("Far el vecc'", 'Far il quatto'): None,
    ('Far il veci', 'Tener le vece o le veci altrui'):
        ('Far il veci', 'Tener le veci'),
    ('Veder el tir', 'Vederla bela'): None,
    ("Esser d' veder", 'Essere fatto di fiato'): None,
    ("Vén del don se gh' n'è", 'Vin di sopra, Vin del migliore'): None,
    ('Vén gross', 'Vino amaro'): None,
    ('Esser via', 'Èssere assente'):
        ('Esser via', 'Essere assente'),
    ('Esser in viaz', 'Esser sulle, mosse'):
        ('Esser in viaz', 'Esser sulle mosse'),
    ('Vida da la testa quadra', 'Vile a dado'): None,
    ("Pont d' vista", 'Scopo, Veduta'): None,
    ('Dar la vitta', 'Allargare il cuore'): None,
    ('Vlù dóppi', 'Velluto pieno'): None,
    ('Malattia nera', 'Vomito di sangue nero'): None,
    ("Dar 'na vòsa", 'Baciare alcuno'): None,
    ('In ti', 'In qua'): None,
    ('In zo', 'Air ingiù'): None,
    ('Zucca da vén', 'Zucca rotonda'): None,
    ('E da bèver', 'E coda'): None,
    ('Dia torta', 'Lima torta'): None,
    ('Mudar man', 'Andare al dado'): None,
}


def group(d, h):
    """The word of the phrase with the first three letters of the headword as read, capitalized, or ""."""
    k = plain(h)[:3]
    m = [w for w in W.findall(d) if len(k) == 3 and plain(w)[:3] == k]
    return m[0][:1].upper() + m[0][1:] if m else ""


def regroup(rows):
    """An empty group (headword misread) takes the group of the nearest pair before or after it in the book when a
    word of the phrase starts with its first three letters ("Dar d' man" between pairs of "Man")."""
    for k, r in enumerate(rows):
        if r[2]:
            continue
        near = [rows[j][2] for j in (*range(k - 1, max(k - 4, -1), -1), *range(k + 1, min(k + 4, len(rows))))
                if rows[j][2]]
        for g in near:
            w = [w for w in W.findall(r[0]) if plain(w)[:3] == plain(g)[:3]]
            if w:
                r[2] = w[0][:1].upper() + w[0][1:]
                break


if __name__ == "__main__":
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    lex = italian_lexicon(DATA, OWN)
    freq = collections.Counter(w.lower() for t in texts for w in W.findall(re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", t)))
    it_clean = counts(DATA, 3, lambda f, p: p[2] == "it" and p[5] == "1")
    emilian = counts(DATA, 1, lambda f, p: f.parent.name == "emiliano")
    rows = []
    for d, i, h in pairs(texts, 3, 3, lex):
        if good(d, i) and strict(d, i, freq, it_clean, emilian):
            r = FIX.get((norm(d), norm(i)), (norm(d), norm(i)))
            if r:
                rows.append([r[0], r[1], group(r[0], h)])
    regroup(rows)
    write(D, (("eml", d, "it", i, "", 0, g) for d, i, g in rows))
