"""Phrases of the Dizionario parmigiano-italiano of Ilario Peschieri (Parma, Blanchon, 1836, public domain), volume 2
(H-Z), from the OCR of two Google scans of it on the Internet Archive -> emiliano/peschieri-vol2.

    python fetch/peschieri_vol2.py [<data>] [--download]

emiliano/peschieri takes volume 1 only; this converter reads the two scans of volume 2 that the Internet Archive
also holds (dizionarioparmi00unkngoog, the 1836 volume 2, and dizionarioparmi01pescgoog, catalogued 1841) with the
phrase reader and the filters of fetch/peschieri.py (a phrase is a paragraph opening with a long dash, "— Parmesan
phrase, Italian rendering"; a Parmesan word read fewer than 4 times in the scans and in the Parmesan of the other
Parmesan dictionaries, or an Italian word read fewer than 3 times in the scans and in data/, marks a misreading and
drops the pair). The filters let through many misreadings, so every pair they keep was checked by hand, and only
those in KEEP are written (a value mends the pair: a misread word, a duplicate Italian rendering or a gloss cut
down to the rendering); the others are garbled, cut, a duplicate of a better reading or glossed by a neighbouring
word. clean=0, group = the last headword the OCR recognised above the phrase.
"""
import collections, gzip, sys, pathlib, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
_argv, sys.argv = sys.argv, sys.argv[:1]                # peschieri.py reads sys.argv when imported
import peschieri as P
sys.argv = _argv
from _tsvout import norm, write
from _periodvocab import italian_lexicon

IDS = ["dizionarioparmi00unkngoog", "dizionarioparmi01pescgoog"]   # two copies of volume 2 (H-Z)
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "peschieri-vol2"
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]


def download():
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=P.UA),
                                                              timeout=900).read()))
        time.sleep(1)


# (Parmesan, Italian) as the filters give them -> None to keep, a corrected pair to mend; pairs not listed are dropped
KEEP = {
    ('Ingrassar i camp', 'Ingrassare'): None,
    ("Ladèin d' man", 'Manesco'): None,
    ('Far da un lamp', 'Fare come un baleno'): None,
    ('Par el lett', 'Fare il letto'): ('Far el lett', 'Fare il letto'),
    ('Trar locc', 'Sbalordire, Assordare'): None,
    ('Far da locc', 'Zittire'): None,
    ("Esser long d' man", 'Esser manesco , manuale'): None,
    ('Fara mal', 'Farsi male'): ('Fars mal', 'Farsi male'),
    ('Tgnlr a man', 'Far masserizia'): ('Tgnir a man', 'Far masserizia'),
    ('Bèver con il man', 'Bere a giumelle'): None,
    ('A maravla', 'A maraviglia'): None,
    ('Mascarèin dla scarpa', 'Guiggia'): None,
    ('Ben miss', 'Ben assetto'): None,
    ('Far la nina', 'Dormire'): None,
    ("Occ' del sol", 'Occhio del sole vale la sfera solare'): ("Occ' del sol", 'Occhio del sole'),
    ('Dar ómbra', 'Dar ombra'): None,
    ("Gnan pr' ómbra", 'Nemmen per sogno'): None,
    ('Ordinàri di soldà', 'Rancio'): None,
    ("Cascar dalla padèla in t' i bras", "Saltar dalla padella nelle brace , Fuggir l' actfua sotto le grondaje"): ("Cascar dalla padèla in t' i bras", 'Saltar dalla padella nelle brace'),
    ('Far pan', 'Far pane'): None,
    ('Un par de spos', 'Una coppia di sposi novelli'): None,
    ('A pè par', 'A pie pari'): None,
    ('Da me par', 'Da mio pari'): None,
    ('Andar in parènt', 'Andar trovare i parenti'): ('Andar in parènt', 'Andare a trovare i parenti'),
    ('Métter da parta', 'Metter da banda'): None,
    ("Far 'na casa con i pe", 'Fare una casa colle gomita'): None,
    ('Pensa che te pensa', 'Pensa e ripensa'): None,
    ('Pes mort', 'Peso morto'): None,
    ("D' pes", 'Di peso'): None,
    ('Bòna pésa', 'Peso traboccante'): None,
    ('Pess rondanèin', 'Pesce rondine'): None,
    ("Pess ragn'", 'Ragno'): None,
    ('Pilla da moietta', 'Truogolo'): None,
    ('Métter a piomb', 'Piombare'): None,
    ('Poc fa', 'Dianzi'): None,
    ("Poc d' bon", 'Poco di buono'): None,
    ("Polvra da sc'iopp", 'Polvere'): None,
    ('Pom da tèrra', 'Patata'): None,
    ('In pont', 'In punto'): None,
    ('Prèda bòna', 'Pietra fina'): None,
    ('Prèda viva', 'Pietro viva , Selce viva'): ('Prèda viva', 'Pietra viva, Selce viva'),
    ('Rastlèra di dent', 'Rastrelliera'): None,
    ("An gh'è tant da rìder", 'Non è impresa da pigliare a gabbo'): None,
    ('Star in riga', 'Regger la linea'): None,
    ('Da bosc e da rivèra', 'Da bosco e da riviera'): None,
    ('Rostlr in padèlla', 'Friggere'): ('Rostìr in padèlla', 'Friggere'),
    ('Scila a man', 'Scala portatile'): ('Scàla a man', 'Scala portatile'),
    ('Far gnir sèj', 'Assetare'): None,
    ("Far sign'", 'Accennare'): None,
    ("Sign' da tirar", 'Segno'): None,
    ("Star a sign'", 'Stare a segno'): None,
    ('Andar in smènta', 'Semenzire'): None,
    ('Spender el so', 'Spendere il suo'): None,
    ('Dar el sol alla ròba', 'Soleggiare'): None,
    ('Spèin nigher', 'Spino nero'): None,
    ("Spànder la paròla d' un alter", 'Spacciare la parola'): None,
    ('Squama del ferr', 'Scoria'): None,
    ("Stanga dl'uss", 'Traversa'): None,
    ("Star a 'na pittura", 'Stare a capello'): None,
    ('Stécca da rèj', 'Mòdano'): None,
    ('Far bon stòmegh', 'Farsi coraggio'): None,
    ('Andar stort', 'Andar di sbieco'): None,
    ('Strinar un capei', 'Abbruscare'): None,
    ('Star su', 'Star ritto'): None,
    ("Tambòr d' n'arloèuj", 'Tamburo'): None,
    ("In t' el tardi", 'Al tardi'): None,
    ('Tassa del pan', 'Calmiere'): None,
    ("Tèsta d' legn'", 'Prestanome'): None,
    ("Tèsta d' un pont", 'Testa di un ponte'): None,
    ('Far tèsta', 'Esser capo'): None,
    ('Sbassar la tèsta', 'Baciare il manipolo'): None,
    ('Tgnir da cont', 'Tener conto di checchessia'): None,
    ('Tgnir da von', 'Tener con alcuno , o da alcuno'): None,
    ('Tgnir strich', 'Abbrancare'): None,
    ('Tgnir el dent', 'Resistere al dente'): None,
    ('Dar del ti', 'Dar del tu'): None,
    ('Tindèina del lèt', 'Cortina'): None,
    ("Far 'na tira", 'Far un tiro'): None,
    ('Tirar il vidi', 'Tendere le viti'): None,
    ('Tirar di lamp', 'Balenare'): None,
    ('Dar un toc', 'Dare un tocco'): None,
    ('Toèur un drit', 'Pigliare una dirittura'): None,
    ("Toèur d' mira", 'Pigliar di mira'): None,
    ("Far tonnèina d' von", "Fare strazio d' alcuno , oppure Farne della risate"): ("Far tonnèina d' von", "Fare strazio d'alcuno"),
    ("Voltar all' insù", 'Capovolgere, Capovoltare'): None,
    ('Indorar a mordènt', 'Indorare a mordente'): None,
    ('Indorar a lùster', 'Dorare a bolo'): None,
    ('Andar là alla bella e mèj', 'Campacchiarla'): None,
    ('Un za e là', 'Un furfante, Un rompicollo'): None,
    ("Ladèin d' bocca", 'Latino di bocca o di lingua'): None,
    ('Bòna lana', 'Buona lana'): None,
    ('Latt e acqua', 'Latte tagliato'): None,
    ('Dar el latt', 'Lattare, Allattare'): None,
    ('Toèur al latt', 'Allattare, Poppare'): None,
    ('Bòna da oèuv e da latt', 'Da barda e da sella'): None,
    ("Latt d' pèss", 'Latte di pesce'): None,
    ("Lèingua d' can", 'Lingua di cane'): None,
    ('Lèva i pè', 'Alza la gamba'): None,
    ("La libertà an gh' è dinar ch' la piga", 'La libertà non ha prezzo'): None,
    ('Va alla lippa', 'Vanne al diascolo'): None,
    ("Savèr d' littra", 'Saper di lettera'): None,
    ("Esser long d' lèingua", "A' ver la lingua lunga"): ("Esser long d' lèingua", 'Aver la lingua lunga'),
    ('Far lum', 'Far lume'): None,
    ('Magnar senza bèver', 'Murare a secco'): None,
    ('Patir el mal dla prèda', 'Patir di calcoli'): None,
    ("Man d' temp", 'Una serie di giorni'): None,
    ('Méssa da mort', 'Messa da requie'): None,
    ("Mèster d' ca", 'Maestro di casa'): None,
    ('Métter alla via', 'Allestire'): None,
    ('Métter zo i gran', 'Seminare, Piantare'): None,
    ('Métter sèlla', 'Sellare'): None,
    ("Mezz' assa", 'Piallaccio'): None,
    ('Mi cme mi', 'Dal canto mio'): None,
    ('Morir con il scàrpi ai pè', 'Morir di nuda morte'): None,
    ('Mur màster', 'Muraglia maestra'): None,
    ('Aver el mus', 'Musare'): None,
    ('Aver bon nas', 'Aver buon occhio'): None,
    ('Metter o Ficcar el nas da per tutt', 'Ficcare il naso o Dar di naso da per lutto'): ('Metter o Ficcar el nas da per tutt', 'Ficcare il naso o Dar di naso da per tutto'),
    ('Far el ni', 'Nidificare'): None,
    ('A pè nud', 'Scalza'): None,
    ('Toèur ombra', 'Ombrare'): None,
    ("Oss d' balena", 'Osso di balena'): None,
    ("Oss d' frutta", 'Nòcciolo'): None,
    ("Pagn' spore", 'Panni sudici, da imbucatare'): None,
    ("Metter in t' la pàja", 'Impagliare'): None,
    ("Pàja d' mar", 'Alga'): None,
    ("Pipa d' j' occ", 'Cispa'): None,
    ('Pipa fredda', 'Acqua cheta'): None,
    ('In par', 'Al pari'): None,
    ("Parar 'na causa", 'Patrocinare'): None,
    ('An parer véra', 'Non parer vero'): None,
    ('Parlar da bon', 'Favellare in sul sodo'): None,
    ("Arvir 'na partìda", 'Accendere o Piantare una partita'): None,
    ("Pastell per j' oslèin", 'Pastello da ingrassare'): None,
    ('Pèrder la pasiènsa', 'Rinnegar la pazienza'): None,
    ('Alla pdèina', 'A piedi'): None,
    ('In du pe', 'Su due piedi'): None,
    ('Pess capòn', 'Pesce cappone'): None,
    ('Pess squàder', 'Squadro'): None,
    ('Pèver in gran', 'Pepe sodo'): None,
    ('Pèver mac', 'Pepe acciaccato, infranto'): None,
    ('Far el pgnoèul', 'Far pepe, Far pizzo'): None,
    ("Pian d'assi", 'Tavolato'): None,
    ("Andar d' picca", 'Entrare in picca'): None,
    ('Picca che te picca', 'Picchia e ripicchia'): None,
    ("Pilla d' rud", 'Massa o Ammasso di letame'): None,
    ('Esser a piomb', 'Piombare'): None,
    ('Pissàr adòss', 'Scompisciare'): None,
    ("Pizz d' tòrta", 'Becchetti'): None,
    ('Ciapàr con di rampèin', 'Uncinare'): None,
    ('Dar la strada alla rèsga', 'Allicciare'): None,
    ('Dar un respìr', 'Dare o Accordare un respiro'): None,
    ("Un mond d' roba", 'Un monte di roba'): None,
    ("A t' è gnu ross", 'La bugìa ti corre su pel naso'): None,
    ('Scàia da mur', 'Scala murale'): None,
    ('Scàia dritta', 'Scala distesa'): None,
    ("Scapàr d'in man", 'Sguizzare o Fuggir di mano'): None,
    ('Scrollar la tèsta', 'Scrollar il capo'): None,
    ("Seccia d' ròba", 'Secchiata'): None,
    ("Seder in t' la cassa dla zèra", 'Sedere a scranna'): None,
    ("Servisi d' ca", 'Servizio'): None,
    ('Far i so servisi', 'Fare i suol agi'): ('Far i so servisi', 'Fare i suoi agi'),
    ("Sfoèuja d' pasta", 'Foglio'): None,
    ('Sgnà da Dio', 'Segnato da Dio'): None,
    ("Star in t' la soa", 'Star sulle sue, o in sulle sue'): None,
    ('Parlar sul sod', 'Favellare in sul sodo'): None,
    ('A soèul per soèul', 'A suolo a suolo'): None,
    ('Far soldà', 'Assoldare'): None,
    ("D' sòrta", 'Di sorta'): None,
    ('Metter i spèin', 'Imprunare'): None,
    ('A spighetta', 'A catena'): None,
    ('Metter su', 'Aizzare'): None,
    ('Far su', 'Abbindolare'): None,
    ('Tacàrs i làber insèmma', 'Imbietolire'): None,
    ("Tàpa d' un istromènt", 'Tastiera'): None,
    ('Far la tara', 'Tarare'): None,
    ('Téla da bàli', 'Terzone'): None,
    ('Tèra marna', 'Marna'): None,
    ('Tèra di foss', 'Gittata'): None,
    ('Bòna tèsta', 'Buona testa'): None,
    ('Dalla tèsta ai pè', 'Da capo a pie'): None,
    ('A tèsta a tèsta', 'Testa testa'): None,
    ("Métter la tèsta a sign'", 'Mettere il cervello a bottega'): None,
    ('Far da testimòni', 'Fare o Rendere testimonio o testimonianza'): None,
    ('Tgnìr adrè a von', 'Codiare'): None,
    ('Tgnir bon', 'Menar buono'): None,
    ('Tgnir dur', 'Soffrir, Sofferire'): None,
    ("An savèr né d' li né d' mi", 'Non essere né carne ne pcsce'): ("An savèr né d' li né d' mi", 'Non essere né carne né pesce'),
    ('Toèur la man', 'Guadagnar la mano'): None,
    ("Un par d' tord", 'Un mazzo di tordi'): None,
    ('Tòrta fritta', 'Pasta fritta'): None,
    ('Trar un crist', 'Sonare a fesso'): None,
    ('Trar a tèra', 'Atterrare'): None,
    ('Trars via', 'Farsi pregare'): None,
    ('Trars foèura', 'Uscir del manico'): None,
    ('A tu a tu', 'A tu per tu'): None,
    ('Bèver in vèin', 'Sorbir , Mangiar la minestra nel vino'): None,
    ("Véna d' acqua", 'Polla'): None,
    ('Vrèr mal', 'Disamare'): None,
    ('Zèl dla bócca', 'Palato'): None,
    ("Zercèt da portar al j'orècci", 'Campanelle'): None,
}


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    lex = italian_lexicon(DATA, [D])
    dial = collections.Counter()
    for t in texts:
        words = [w.lower() for w in P.WORD.findall(P.JOIN.sub(r"\1\2", t))]
        lex.update(words)
        dial.update(words)
    for f in ("malaspina", "pariset", "peschieri"):
        with open(DATA / "emiliano" / f / "pairs.tsv", encoding="utf-8") as h:
            for line in h:
                dial.update(w.lower() for w in P.WORD.findall(line.split("\t")[1]))
    rows = {}
    for t in texts:
        for head, d, it in P.phrases(t):
            if P.good(d, it, lex) and not P.head_only(d, it) and \
                    all(dial[w.lower()] >= 4 for w in P.WORD.findall(d) if len(w) >= 3):
                r = (norm(d), norm(it))
                if r in KEEP:
                    r = KEEP[r] or r
                    rows.setdefault(P.key(r[0]), ("eml", r[0], "it", r[1], "", 0, head))
    n = write(D, rows.values())
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
