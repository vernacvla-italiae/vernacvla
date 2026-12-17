"""Documents of ARLeF, the Agjenzie regjonâl pe lenghe furlane, published as PDF in Friulian and in Italian
(arlef.it/app/uploads/...), which friulano/arlef does not take (it reads the press releases and the HTML of the
pages): the laws and charters on minority languages in Friulian translation (L. 482/1999, the regulation DPR
0204/2011 on teaching Friulian, LR 6/2015 on the Fieste de Patrie, the European Charter for Regional or Minority
Languages, the Framework Convention for the Protection of National Minorities, the European Parliament resolutions
Arfè, Kuijpers and Killilea, the Council of Europe resolution of 2002, art. 22 of the EU Charter of Fundamental
Rights, art. 27 of the ICCPR, art. 6 of the Constitution), the language-policy plans (PGPL 2021-2025 and 2026-2030),
the 20 lessons of the course "Dut par furlan", guidelines, regulations, leaflets and programmes. The pairs of files
are listed by hand from the media list of the site (wp-json/wp/v2/media).

    python fetch/arlef_documenti.py <data> [--download]

Text by pdftotext; only the text is kept (raw/<key>_{fur,it}.txt.gz, first line the URL), so the download resumes.
The two versions are aligned and filtered as in arlef.py (paragraphs, then sentences, length-based; beads with
different numbers, a lowercase start, uneven lengths or no shared word stems are dropped). clean=0, group = key.
"""
import gzip, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import data_dir, write  # noqa: E402
from arlef import JUNK, paras, pdf_text, plausible  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
U = "https://arlef.it/app/uploads/"
DOCS = {  # key: (Friulian file, Italian file), under U
    "l482-1999": ("documenti/05_norme_in_materia_di_tutela_delle_minoranze_linguistiche_storiche_l-_482_del_1999_fur.pdf",
                  "documenti/norme_in_materia_di_tutela_delle_minoranze_linguistiche_storiche_l-_482_del_1999_it_1516112495.pdf"),
    "dpr204-2011": ("documenti/regolament_su_lis_disposizions_pal_insegnament_de_lenghe_furlane_tal_teritori_de_regjon_f-v-j-_dpr_n-_0204_dal_2011_fur_1516108168.pdf",
                    "documenti/regolamento_sulle_disposizioni_per_linsegnamento_della_lingua_friulana_nel_tertitorio_della_regione_f-v-g-_dpr_n-_0204_dal_2011_it_1516182042.pdf"),
    "lr6-2015": ("documenti/istituzion_de_fieste_de_patrie_dal_friucc82l_l-r-_n-_6_dal_2015_fur_1516106770.pdf",
                 "documenti/istituzione_della_festa_della_patria_dal_friuli_l-r-_n-_6_dal_2015_it_1516181941.pdf"),
    "carta-europea": ("documenti/Cjarte_Europeane_des_Lenghis_Regjonâls_o_Minoritariis-05_11_1992_-FUR-.pdf",
                      "documenti/Carta_Europea_delle_Lingue_Regionali_o_Minoritarie-05_11_1992_-IT-.pdf"),
    "convenzione-quadro": ("documenti/Convenzion_Cuadri_pe_Protezion_des_Minorancis_Nazionâls-01_11_1995_-FUR-.pdf",
                           "documenti/Convenzione_Quadro_Protezione_Minoranze_Nazionali-01_11_1995_-IT-.pdf"),
    "carta-ue-art22": ("documenti/Cjarte_Dirits_Fondamentâi_UE_art_22_-_FUR-.pdf",
                       "documenti/Carta_Diritti_Fondamentali_UE_art_22_-IT-.pdf"),
    "iccpr-art27": ("documenti/Pat_Internazionâl_sui_Dirits_Civîi_e_Politics_Art_27_-_FUR-.pdf",
                    "documenti/Patto_Internazionale_sui_Diritti_Civili_e_Politici__Art_27_-_IT-.pdf"),
    "risoluzione-arfe": ("documenti/18_risoluzione_arfe_fur.pdf", "documenti/Risoluzione__Arfè-16_10_1981_-IT-.pdf"),
    "risoluzione-kuijpers": ("documenti/19_risoluzione_kuijpers-30_10_1987_fur.pdf",
                             "documenti/Risoluzione_Kuijpers-30_10_1987_-IT-.pdf"),
    "risoluzione-killilea": ("documenti/20_risoluzione_killilea-09_02_1994_fur.pdf",
                             "documenti/Risoluzione_Killilea-09_02_1994_-IT-.pdf"),
    "risoluzione-coe-2002": ("documenti/19_risoluzione_consiglio_europa_su_diversita_fur.pdf",
                             "documenti/Risoluzione_Consiglio_Europa_su_diversità_e_apprendimento_linguistico-14_02_2002_-IT-.pdf"),
    "costituzione-art6": ("documenti/22_articolo_6-costituzione_fur.pdf", "documenti/21_costituzione_6.pdf"),
    "conferenza-2019-relazione": ("2019/03/conference-regjona_l_relazion_aministrazion-publiche_par-furlan-e324a.pdf",
                                  "2019/03/conferenza-regionale_relazione_amministrazione-pubblica_italiano-a7efa.pdf"),
    "pgpl-2021-2025": ("2023/10/pgjpl-2021-2025-fur.pdf", "2023/10/pgpl-2021-2025-it.pdf"),
    "pgpl-2026-2030": ("page/pgpl-2026-2030-fur.pdf", "page/pgpl-2026-2030-it.pdf"),
    "segnaletica-bilingue": ("2021/11/arlef_segnaletiche_bilengal_fur_web.pdf", "2021/11/arlef_segnaletica_bilingue_it_web.pdf"),
    "cressi-2025": ("2025/11/arlef_cressi2025-_fur_2025-low.pdf", "2025/11/arlef_cressi2025-_it_2025-low.pdf"),
    "cressi-2022": ("progetti/arlef_cressi2022-_fur.pdf", "progetti/arlef_cressi-2022-it.pdf"),
    "linee-guida-documentazione-2022": ("page/16_10_22linea-guida-documentazione-fur.pdf",
                                        "page/16_10_2022-linea-guida-documentazione-it.pdf"),
    "linee-guida-centri-documentazione": ("page/liniis-vuide-centris-documentazion-fur.pdf",
                                          "page/linea-guida-centri-documentazione-it.pdf"),
    "linee-guida-materiali-didattici": ("page/liniis-vuide-materiai-didatics_fur.pdf",
                                        "page/linea-guida-materiali-didattici-it.pdf"),
    "regolamento-volontari-2020": ("page/48_2020_all_modifica-regolamento-volontari_fur_def.pdf",
                                   "page/48_2020_all_modifica-regolamento-volontari_ita-def.pdf"),
    "regolamento-volontari-2021": ("page/55_2021_all_regolamento-volontari-modifiche_fur.pdf",
                                   "page/55_2021_all_regolamento-volontari-modifiche_ita.pdf"),
    "duarte-intervento": ("page/carles-duarte-intervento-consiglio-regionale-fvg-fur.pdf",
                          "page/carles-duarte-intervento-consiglio-regionale-fvg-it.pdf"),
    "cine-concors": ("page/cine_concors_tescj_cinematrografics_fur.pdf", "page/cinema_concors_tescj_cinematrografics_it.pdf"),
    "cine-mostre": ("page/cine_la-mostre-dal-cine-furlan_fur.pdf", "page/cinema_la-mostre-dal-cine-furlan_it.pdf"),
    "farie-teatral": ("page/Farie_teatrâl_furlane_fur.pdf", "page/Farie_teatrâl_furlane_it.pdf"),
    "piano-comparto-unico": ("page/plan-di-atuazion-lenghe-furlane-compart-unic.pdf",
                             "page/piano-di-attuazione-comparto-unico-pubblico-impiego-e-sanita-fvg.pdf"),
    "informativa-privacy": ("post/informativa-privacy_fur.pdf", "post/informativa-privacy_ita.pdf"),
    "dialoghi": ("post/arlef_cs_dialoghi_fur.pdf", "post/arlef_cs_dialoghi_it.pdf"),
    "premio-candoni-2020": ("post/premio-candoni-2020_fur-seconda-edizione.pdf", "post/premio-candoni-2020_ita-seconda-edizione.pdf"),
    "marcho-bandiera": ("post/programmazione_marcho-lultima-bandiera_fur.pdf", "post/programmazione_marcho-lultima-bandiera_ita.pdf"),
    "lenghis-2021": ("post/lenghis-2021_programma-fur_def.pdf", "post/lenghis-2021_programma-ita_def.pdf"),
    "maratone": ("post/programma-maratone-fur.pdf", "post/programma-maratone-ita.pdf"),
    "anin-scheda": ("progetti/anin_scheda_manuale_-ok_fur.pdf", "2022/11/anin_scheda_manuale_-ok_it.pdf"),
    "figo-x-furlan": ("progetti/arlef_invito-figo-x-furlan_fur.pdf", "progetti/arlef_invito-figo-x-furlan_it.pdf"),
    "friulian-language-europe": ("progetti/arlef_scheda_friulianlanguageeurope_fur.pdf",
                                 "progetti/arlef_scheda_friulianlanguageeurope_it.pdf"),
    "storia-festa-2026": ("progetti/pdf-3_storie-de-fieste_fur-2026.pdf", "progetti/pdf-3_storia-della-festa_ita-2026.pdf"),
    "mappa-area-friulana": ("progetti/mappaareafriulanoa4_fur.pdf", "progetti/mappaareafriulanoa4_it.pdf"),
    "conferenza-programma": ("iniziative/conferencelenghefurlane_program_fur_def.pdf",
                             "iniziative/conferenzalinguafriulana_programma_it_def.pdf"),
    "maraveis-2019": ("iniziative/maraveis2019_libretto-di-sala_fur.pdf", "iniziative/maraveis2019-ita-def.pdf"),
    "staffetta": ("iniziative/percors-stafete_fur.pdf", "iniziative/percorso-staffetta_ita.pdf"),
}
for n in range(1, 21):  # the course "Dut par furlan" (2020), the Italian of lesson 12 was uploaded later
    DOCS[f"dutparfurlan-{n:02d}"] = (f"2020/04/dutparfurlan_lez-{n}.pdf",
                                     f"{'2021/04' if n == 12 else '2020/12'}/dutparfurlan_lez-{n}-ita-def.pdf")

D = data_dir() / "friulano" / "arlef-documenti"
R = D / "raw"


def get(path):
    time.sleep(1)
    url = U + urllib.parse.quote(path)
    return url, urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


if "--download" in sys.argv:
    R.mkdir(parents=True, exist_ok=True)
    for key, pair in DOCS.items():
        for lang, path in zip(("fur", "it"), pair):
            f = R / f"{key}_{lang}.txt.gz"
            if f.exists():
                continue
            try:
                url, data = get(path)
            except Exception as e:  # noqa: BLE001
                print(key, lang, e, flush=True)
                continue
            f.write_bytes(gzip.compress((url + "\n" + pdf_text(data)).encode("utf-8")))

rows = []
for key in DOCS:
    ff, fi = R / f"{key}_fur.txt.gz", R / f"{key}_it.txt.gz"
    if not ff.exists() or not fi.exists():
        continue
    pf, pi = (paras(gzip.decompress(f.read_bytes()).decode("utf-8")) for f in (ff, fi))
    if not pf or not pi or pf == pi:
        continue
    for a, b in align_text(pf, pi):
        if not JUNK.search(a + " " + b) and plausible(a, b):
            rows.append(("fur", a, "it", b, "", 0, key))
write(D, rows)
