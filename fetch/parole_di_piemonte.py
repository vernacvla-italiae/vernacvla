"""Proverbs, songs and poems in Piedmontese, Francoprovençal and Alpine Occitan with their Italian,
from "Parole di Piemonte" (I tascabili di Palazzo Lascaris n. 37, Consiglio regionale del Piemonte,
Torino, 2010), a booklet that gathers the pages on the four languages of Piedmont published in
2009 in the regional magazine "Notizie".

    python fetch/parole_di_piemonte.py <data> [--download]

The booklet sets text and translation in two columns, or a proverb over its translation, which
pdftotext interleaves; the pairs were therefore transcribed by hand from the PDF, one proverb or
one stanza (or 2-4 lines of a long stanza) per pair, and are listed below with their page. The
converter checks every word of the dialect side against the text of its page, so that a
transcription error stops it. Glosses in brackets in the Italian are dropped, and so are the
proverbs whose Italian is an explanation rather than a translation. clean=0, group = page and piece.
"""
import os, re, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.cr.piemonte.it/dwd/pubblicazioni/tascabili/parole_piemonte/parole_piemonte_int.pdf"
OUT = data_dir() / "comuni" / "parole-di-piemonte"
RAW = OUT / "raw" / "parole_piemonte_int.pdf"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())

PAIRS = [  # (lang, page, text, Italian, piece)
    ("pms", 6, "D’istà daspërtut a l’é ca", "D’estate ogni luogo è casa", "Proverbi estivi"),
    ("pms", 6, "Bon temp d’istà, bon an", "Buon tempo d’estate, buona annata", "Proverbi estivi"),
    ("pms", 6, "Chi a veul esse tranquil d’invern ch’a travaja d’istà",
     "Chi vuol stare tranquillo d’inverno lavori d’estate", "Proverbi estivi"),
    ("pms", 6, "Istà ch’a brusa a fà bon frument", "Estate che brucia fa buon frumento", "Proverbi estivi"),
    ("pms", 6, "D’istà as cheuj, d’invern as consuma", "In estate si raccoglie, in inverno si consuma",
     "Proverbi estivi"),
    ("pms", 7, "An drin Turin a-i é dij cont, a-i é dij cont e de le dàime, e de le dàime e dij baron, "
     "pianzo la mòrt d’ baron Litron.", "In Torino ci sono Conti, ci sono Conti e Dame, e Dame e Baroni, "
     "piangono la morte del Barone Leutrum.", "Baron Litron"),
    ("pms", 7, "Signor lo re, quand l’ha savù, ch’ baron Litron l’era malavi, cmanda caròsse e carossé, "
     "baron Litron l’é andà trové.", "Il Signore re, quando ha saputo, che il barone Leutrum era ammalato, "
     "comandati carrozze e cocchieri, il barone Leutrum è andato a trovare.", "Baron Litron"),
    ("pms", 7, "Quand l’é ruvà a Madòna dl’Olm, prima d’intré ‘nt la sità d’ Coni, tuco trombëtte, "
     "sparo canon, për ralegré baron Litron.", "Quando è arrivato a Madonna dell’Olmo, prima di entrare "
     "nella città di Cuneo, suonano cornette, sparano cannoni, per rallegrare il barone Leutrum.",
     "Baron Litron"),
    ("pms", 7, "Signor lo re, quand l’é stàit là: - Baron Litron, com’a la và-la? - Sta maladìa j’heu da "
     "murì, j’heu pi speransa de guarì.", "Il Signore re quando è stato là: - Barone Leutrum come state? "
     "- Di questa malattia dovrò morire, non ho più speranza di guarire", "Baron Litron"),
    ("pms", 9, "It në visesto dle corse sërvaje a la giarada con nòssa Gent vantà via ant la dësmentia",
     "Te le ricordi le corse selvagge a briglia sciolta con il nostro popolo sparito nell’oblio",
     "La Cavalcada"),
    ("pms", 9, "ëd milanta stagion antampà ant ël creus dël temp frel bralù?",
     "di migliaia di stagioni sprofondate nel cavo del tempo fratello dai lunghi capelli?", "La Cavalcada"),
    ("pms", 9, "Minca na neuit i sento torna l’arbate ‘d ciapin al galòp i vë speto cambrada",
     "Ogni notte sento ancora il ribattere di zoccoli al galoppo vi aspetto compagni", "La Cavalcada"),
    ("pms", 9, "i son bele-sì pront aranda l’adoss përchè sèmper viv i sarai mach ant la cavalcada dij mòrt. "
     "Alé, hòp!", "son qui ormai pronto accanto alla sorgente perché sempre vivo sarò soltanto nella "
     "cavalcata dei morti. Su, hop!", "La Cavalcada"),
    ("pms", 11, "Deurb la fnestra, poeta, che ‘l sol së spatara an toa stansa: a-i nassrà na speransa, "
     "minca un seugn che at ancanta.", "Apri la finestra, poeta, che il sole si spanda nella tua stanza: "
     "nascerà una speranza, per ogni sogno che ti incanta.", "Primavera"),
    ("pms", 11, "E le róndole svice at diran le rijente paròle, che a përfumo le viòle, che la lòdola a canta.",
     "E le rondini vivaci ti diranno le ridenti parole, che profumano le viole, che l’allodola canta.",
     "Primavera"),
    ("pms", 11, "E deurb l’ànima a st’ària pien-a ‘d vòli ant ël cel e ‘d rijade, e ‘d parfum e ‘d cantade, "
     "e dë smens frissonante,", "E apri l’anima a quest’aria colma di voli nel cielo e di risate, e di "
     "profumi e di cantate, e di semi frementi,", "Primavera"),
    ("pms", 11, "përchè ti it peusse vive le vite pi àute e profonde, për che it perde e it confonde con "
     "j’osei e le piante;", "perché tu possa vivere le vite più alte e profonde, perché ti perda e ti "
     "confonda con gli uccelli e le piante;", "Primavera"),
    ("pms", 11, "për che it sente e che it cante le vive creature sorele, le còse sèmpie e bele, con toa vos "
     "fàita pura,", "perché tu possa sentire e cantare le vive creature sorelle, le cose semplici e belle; "
     "con la tua voce fatta pura,", "Primavera"),
    ("pms", 11, "ansema a la róndola che a vòla për l’aria seren-a, con la pianta che a pen-a, con la pera "
     "che a dura.", "insieme alla rondine che vola per l’aria serena, con la pianta che pena, con la "
     "pietra che dura.", "Primavera"),
    ("frp", 14, "L’ultim d’oust, se lou souleil ou tchet tu lou tchapèl en testa, l’invern ou i est tòou e "
     "gròou", "L’ultimo giorno di agosto, se il sole tramonta con il cappello in testa, l’inverno sarà "
     "duro e lungo", "Proverbi estivi (Valli di Lanzo, Traves)"),
    ("frp", 14, "San Medart, caranta djèr i n’én prendont part",
     "Il tempo che fa a San Medardo, durerà quaranta giorni", "Proverbi estivi (Valle Soana, Ronco)"),
    ("frp", 14, "Se lou coucouc ou tchëntat pa li quinze d’avrìo ou est mort, o ou est ferì, o a y est la "
     "gouèra a soun paì", "Se il cuculo non canta il 15 aprile, o è morto o è ferito o c’é la guerra al "
     "suo paese", "Proverbi estivi (Val Sangone, Coazze)"),
    ("frp", 15, "E poei l’amour cou t fait soundjè, cou t briz lou cor, cou t saout a còl e quente u sna "
     "vait t’sente soul e fol", "E poi l’amore che ti fa sognare, che spezza il cuore, ti travolge e "
     "quando se ne va ti senti solo e stupido", "Dai Pa Pes"),
    ("frp", 16, "E t’sidrè pr tentou tens qu’a ruvisat in moument e poei s’ou arouvat u cort aviè coume lu "
     "vent", "Desiderare per tanto tempo che arrivi un momento e poi quando arriva corre via come il "
     "vento", "Dai Pa Pes"),
    ("frp", 16, "Dai dai dai pa pes, doumèn a l èt in cou t’sa mes",
     "Non dar peso, non dar peso, domani è ancora di questo mese", "Dai Pa Pes"),
    ("frp", 16, "Louz ivér lou pe frê san slo ke kminsan è Rê",
     "Gli inverni più freddi sono quelli che iniziano all’Epifania.", "Proverbi (Savoia)"),
    ("frp", 16, "Së sèeint’Ouors ou fat sëcé lou paieun,l’invërn ou’i et leunc",
     "Se Sant’Orso fa seccare il pagliericcio, l’inverno è lungo.", "Proverbi (Valle di Susa, Mattie)"),
    ("frp", 17, "A la Tchandlé o in gran vont o in gran nevé",
     "Alla Candelora o un gran vento o una grande nevicata.", "Proverbi (Valli di Lanzo, Viù)"),
    ("frp", 17, "Sant Esteve lo pas d’un preve, Sant Antôni n’éura bôna",
     "A Santo Stefano il passo di un prete, a Sant’Antonio un’ora buona.", "Proverbi (Valle Soana, Ronco)"),
    ("frp", 17, "La nèi que tseut lo mèis de fevré, la dzeleunna l’emporte avouè la piotta",
     "La neve che cade il mese di febbraio, la gallina la toglie con la zampa.", "Proverbi (Valle d’Aosta)"),
    ("frp", 17, "Nôhri mouèi, hi’ dë l ëvart, ô sônn pit hi’ dë la nèi, përchèi hlâ lë fèt sa part; grô dë "
     "fret, pô dë sôlèi.", "I nostri mesi invernali sono quelli della neve, perché quella fa la sua parte; "
     "molto freddo e poco sole.", "Nôrhô Ëvart (Luigi Vayr, Venaus)"),
    ("frp", 18, "Sônn lë plantës sènha fogliës, Vouèis pame lô vërt di pra Lô ghgliâ l’ôth dësu lë gogliës "
     "Ma’ hi’ dz ârt chë nèi gn’ât pa.", "Son le piante senza foglie, non si vede più il verde dei prati; "
     "sulle pozzanghere c’è ghiaccio nelle giornate che non nevica.", "Nôrhô Ëvart (Luigi Vayr, Venaus)"),
    ("frp", 18, "Mars, mars vintenént ntù la primà tacà le dent",
     "Marzo, marzo vieni con la primavera appesa ai denti.", "Primavera (Valle Soana)"),
    ("frp", 18, "Avrì se fond deun la tèra se conseume dessu lo prou l’euntìma umeur d’avrì, penètre comme "
     "euna ca-esse", "Aprile si scioglie nella terra si consuma sul prato l’intimo umore di aprile "
     "penetra come una carezza", "Plout (Marco Gal, Valle d’Aosta)"),
    ("frp", 19, "Coume e fai aou Ram d’uliva e fai set dumendje a la fila",
     "Il tempo della domenica delle Palme dura per sette settimane consecutive", "Proverbi"),
    ("frp", 19, "A l’Anunsià la vatchi an’t lou prà", "All’Annunziata si può pascolare la mucca",
     "Proverbi (Valli di Lanzo, Usseglio)"),
    ("frp", 19, "Avril posa la scouela e va darmì", "Aprile posa la scodella e vai a dormire", "Proverbi"),
    ("frp", 19, "S’a piot lou djer at San Flip, lou porou al gnin damonca dou ric",
     "Se piove il giorno di San Filippo, il povero non ha bisogno del ricco", "Proverbi (Valle Orco, Ribordone)"),
    ("oci_alp", 24, "Qui es pas estraçat d’auton, l’es un plandron",
     "Chi d’autunno non ha i vestiti laceri per l’intenso lavoro estivo vuol dire che è un pelandrone",
     "Proverbi"),
    ("oci_alp", 24, "La tempèsta d’mai ilh pòrta via lo pan, lo vin e lo formai",
     "La tempesta nel mese di maggio porta via il pane, il vino ed il formaggio", "Proverbi"),
    ("oci_alp", 25, "Denant de ma fenestra ia a un aucelon Tota la nuech chanta, chanta sa chançon",
     "Sotto la mia finestra c’è un uccellino. Tutta la notte canta, canta la sua canzone", "Se chanta"),
    ("oci_alp", 25, "Se chanta, que chante Chanta pas per iu Chanta per m’amiga Qu’es luenh de iu",
     "Se canta che canti non canta per me canta per la mia amica che è lontana da me", "Se chanta"),
    ("oci_alp", 25, "Aquelas montanhas que tant autas son m’empachon de veire mes amors ont son",
     "Quelle montagne che tanto alte sono mi impediscono di vedere i miei amori", "Se chanta"),
    ("oci_alp", 25, "Autas ben son autas, mas s’abaissarèn E mas amoretas vers iu tornarèn",
     "Alti ben son alti, ma si abbasseranno E i miei amori verso me torneranno", "Se chanta"),
    ("oci_alp", 25, "Baissat-vos montanhas, planas levatz-vos perqué pòsque veire mis amors on son",
     "Abbassatevi montagne, pianure alzatevi perché possa vedere i miei amori ove sono", "Se chanta"),
    ("oci_alp", 26, "La neu arriba silenciosa e coata tot bo siu color lo bòsc d’entorn a pas pus fuelhas "
     "mas o mantèl blanc l’a já vestit", "La neve arriva silenziosa e ricopre tutto con il suo colore il "
     "bosco qui attorno non ha più le foglie ma il bianco mantello lo ha già rivestito", "La Neu (Lhi Jarris)"),
    ("oci_alp", 26, "e l’aura sofla las montanhas que semelha de sucre enmacolat e lo travalh de la campanha "
     "per lo moment es abandonat", "e il vento soffia fra le montagne che sembrano di zucchero immacolato "
     "e il lavoro della campagna per il momento è abbandonato", "La Neu (Lhi Jarris)"),
    ("oci_alp", 26, "Pichòts s’amusen bo la neu e maire ilh cria da lo pojòl lo vielh travalha bo la liéia per "
     "charjar o fen qu’a fach d’istat", "I bambini si divertono con la neve e mamma li richiama dal balcone "
     "il vecchio lavora con lo slittone per caricare il fieno che ha fatto in estate", "La Neu (Lhi Jarris)"),
    ("oci_alp", 26, "e charamalha fina-fina e charamalha tota la nuech sus lhi prats, las meiras e la boscalha "
     "e charamalha encà n’autre jorn", "e nevica fino fino e nevica tutta la notte sui prati, le borgate "
     "ed il bosco e nevica ancora per un altro giorno", "La Neu (Lhi Jarris)"),
    ("oci_alp", 27, "Totas las èrbas que auçon la tèsta de prima son bònas per far la menèstra",
     "Tutte le erbe che alzano la testa in primavera sono buone per fare la minestra", "Proverbi"),
    ("oci_alp", 27, "Lo mienc deu sechar a la maison, la rietza per la via e lo terçol dins lo prat",
     "Il maggengo deve seccare a casa, “la ricetta” per la strada e il terzuolo nei prati", "Proverbi"),
    ("oci_alp", 27, "Fin que lhi a de neu sal Mont Brac laissa lhi fasòl dins lo sac",
     "Fino a quando c’è della neve sul Monte Bracco lascia i fagioli nel sacco", "Proverbi"),
    ("oci_alp", 27, "L’ortia se fai conóisser decò dai bòrnh", "L’ortica si fa conoscere anche dai ciechi",
     "Proverbi"),
    ("oci_alp", 27, "La randolina se tròba una bòna maison l’an d’après retorna",
     "La rondine se trova una buona casa l’anno dopo ritorna", "Proverbi"),
    ("oci_alp", 28, "Ò es aicí lo mes de mai que los galants planten lo mai",
     "Ecco qui il mese di maggio, quando i ragazzi piantano il maggio", "Lo mes de mai"),
    ("oci_alp", 28, "n’en plantarei un per ma mia passaré mai que sa teulina",
     "Ne pianterò uno alla mia bella, diverrà più alto del suo tetto", "Lo mes de mai"),
    ("oci_alp", 28, "Qué i metrès per lo gardar? un sòudat per cada costat",
     "Cosa ci metterai per sorvegliarlo? Un soldato per ogni lato", "Lo mes de mai"),
    ("oci_alp", 28, "que i metrès per sentinèla? serè lo galant de la bèla",
     "Chi ci metterai di sentinella? Sarà il ragazzo della bella", "Lo mes de mai"),
    ("oci_alp", 28, "Quand ven l’ora de mejanueit que lo galant s’endurmiguet",
     "Quando venne l’ora di mezzanotte, che il ragazzo si addormentò", "Lo mes de mai"),
    ("oci_alp", 28, "se se durmiá, se somelhava e lo bèl mai se desplantava",
     "Mentre dormiva e sognava, il bel maggio passava", "Lo mes de mai"),
    ("oci_alp", 28, "Iu sabi ben çò que farei a Marselha me’n anarei",
     "Io so bene cosa farò, a Marsiglia me ne andrò", "Lo mes de mai"),
    ("oci_alp", 28, "e de Beucaire a Marselha ne pensarei pas pus an ela",
     "E da Beucaire a Marsiglia non penserò più a lei", "Lo mes de mai"),
    ("oci_alp", 28, "Quand de Marselha iu vendrei denant sa pòrta passarei",
     "Quando da Marsiglia tornerò davanti alla sua porta passerò", "Lo mes de mai"),
    ("oci_alp", 28, "demandarei a sa vesina coma se pòrta Catarina",
     "Chiederò alla vicina come sta Caterina", "Lo mes de mai"),
    ("oci_alp", 29, "Catarina se pòrta ben es maridada i a longtemps",
     "Caterina sta bene, si è sposata da un pezzo", "Lo mes de mai"),
    ("oci_alp", 29, "an-un borgés de la campanha que li fai plan faire la dama",
     "con un borghese di campagna che le fa fare la signora", "Lo mes de mai"),
    ("oci_alp", 29, "Al pòrta de chapèl montat la mòstra d’òr a son costat e la fai viure sens res faire lo "
     "faries pas, paure cardaire!", "Lui porta il cappello, l’orologio d’oro al suo fianco e le permette "
     "di vivere senza fare niente, non lo faresti tu, povero cardatore!", "Lo mes de mai"),
    ("oci_alp", 29, "Ò es passat lo mes de mai que los galants planten lo mai",
     "È passato il mese di maggio, quando i ragazzi piantano il maggio.", "Lo mes de mai"),
    ("oci_alp", 29, "Iu l’ai plantat per Catarina passava mai que sa teulina...",
     "Io l’ho piantato per Caterina, era più alto del suo tetto...", "Lo mes de mai"),
]


def words(s):
    return re.findall(r"[^\W\d_]+", s.replace("’", "'").replace("‘", "'"))


pages = {}
for lang, page, text, it, piece in PAIRS:
    if page not in pages:
        txt = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(RAW), "-"],
                             capture_output=True, text=True, check=True).stdout
        pages[page] = set(words(txt))
    missing = [w for w in words(text) if w not in pages[page]]
    if missing:
        sys.exit(f"page {page}: {missing} not in the PDF ({text[:40]}...)")
write(OUT, [(lang, text, "it", it, "", 0, f"p. {page}, {piece}") for lang, page, text, it, piece in PAIRS])
