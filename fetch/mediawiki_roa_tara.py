"""MediaWiki interface messages in Tarantino (roa-tara, the language of roa-tara.wikipedia), translated
by translatewiki.net volunteers, aligned by key with it.json and en.json; GPL-2.0-or-later.

    python fetch/mediawiki_roa_tara.py <data> [--download]

--download fetches, one request a second, roa-tara.json of MediaWiki core (languages/i18n and its
subfolders, includes/api/i18n), of the main skins and of the extensions listed in EXT (i18n/ and
i18n/api/), and it.json and en.json next to every roa-tara.json found, from raw.githubusercontent.com,
gzipped into raw/; the download is resumable (files already there are skipped). Messages with
wikitext or HTML, or equal to the Italian, are left out, as in fetch/mediawiki.py.

The English side is completed with the OPUS translatewiki corpus en-roa_tara (v2026-07-01, 25,946
pairs, every translatewiki.net project, not only MediaWiki), also fetched by --download; its rows
that repeat a message of the files above are dropped by the writer.
"""
import gzip, io, json, os, re, sys, time, pathlib, urllib.error, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = pathlib.Path(args[0] if args else "data") / "pugliese" / "mediawiki-roa-tara"
RAW = D / "raw"
GH = "https://raw.githubusercontent.com/wikimedia/"
CORE = ["languages/i18n"] + [f"languages/i18n/{s}" for s in (
    "botpasswords", "codex", "datetime", "exif", "interwiki", "languageconverter", "preferences",
    "userrights")] + ["includes/api/i18n"]
SKINS = ["Vector", "MinervaNeue", "MonoBook", "Timeless"]
EXT = """3D AbuseFilter AdvancedSearch AntiSpoof ApiFeatureUsage ArticlePlaceholder Babel BetaFeatures
BounceHandler CampaignEvents CategoryTree CentralAuth CentralNotice CharInsert CheckUser CirrusSearch
Cite CiteThisPage Citoid CodeEditor CodeMirror Cognate Collection CommonsMetadata ConfirmEdit
ContactPage ContentTranslation Disambiguator DiscussionTools DismissableSiteNotice Echo
ElectronPdfService EntitySchema ExtensionDistributor FeaturedFeeds FileExporter FileImporter Flow
Gadgets GeoCrumbs GeoData GlobalBlocking GlobalPreferences GlobalUsage GlobalUserPage GlobalWatchlist
GrowthExperiments GuidedTour ImageMap InputBox Insider Interwiki JsonConfig Kartographer
LabeledSectionTransclusion LiquidThreads LoginNotify MapSources MassMessage Math MobileApp
MobileFrontend MultimediaViewer NearbyPages Newsletter Nuke OATHAuth OAuth ORES PageAssessments
PageImages PageTriage PageViewInfo PagedTiffHandler ParserFunctions PdfHandler Poem Popups
ProofreadPage QuickSurveys Quiz RSS ReadingLists RelatedArticles Renameuser RevisionSlider SandboxLink
Score Scribunto SecureLinkFixer SecurePoll SiteMatrix SpamBlacklist SyntaxHighlight_GeSHi TemplateData
TemplateSandbox TemplateStyles TemplateWizard TextExtracts Thanks TimedMediaHandler TitleBlacklist
TorBlock Translate TranslationNotifications TwoColConflict UniversalLanguageSelector UploadWizard
UrlShortener VisualEditor WikiEditor WikiLove Wikibase WikibaseLexeme WikibaseMediaInfo
WikimediaBadges WikimediaEvents WikimediaMessages Wikisource cldr timeline wikihiero""".split()
OPUS = "https://object.pouta.csc.fi/OPUS-translatewiki/v2026-07-01/moses/en-roa_tara.txt.zip"
MARKUP = re.compile(r"\{\{|\}\}|<[a-zA-Z/!]|\[\[|\]\]|\[https?:|__|^\s*[*#:;]|&[a-z]+;|''")


def dirs():
    """(repository, folder in it, local folder)"""
    for d in CORE:
        yield "mediawiki", d, "core/" + d
    for s in SKINS:
        yield f"mediawiki-skins-{s}", "i18n", f"skins/{s}"
    for e in EXT:
        for sub in ("i18n", "i18n/api"):
            yield f"mediawiki-extensions-{e}", sub, f"ext/{e}/{sub}"


def fetch(url, path):
    if path.exists() or path.with_suffix(".missing").exists():
        return path.exists()
    time.sleep(1)
    try:
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        path.parent.mkdir(parents=True, exist_ok=True)
        path.with_suffix(".missing").touch()
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if path.suffix == ".zip" else gzip.compress(data))
    return True


def download():
    fetch(OPUS, RAW / "opus-translatewiki-en-roa_tara.zip")
    for repo, d, local in dirs():
        base = f"{GH}{repo}/master/{d}/"
        if fetch(base + "roa-tara.json", RAW / local / "roa-tara.json.gz"):
            for lang in ("it", "en"):
                fetch(base + f"{lang}.json", RAW / local / f"{lang}.json.gz")


def load(p):
    try:
        return {k: v for k, v in json.load(gzip.open(p, "rt", encoding="utf-8")).items()
                if not k.startswith("@") and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


def usable(s):
    return s and not MARKUP.search(s) and "\n" not in s.strip()


def rows():
    for f in sorted(RAW.rglob("roa-tara.json.gz")):
        group = "mediawiki:" + str(f.parent.relative_to(RAW))
        piv = {"it": load(f.parent / "it.json.gz"), "en": load(f.parent / "en.json.gz")}
        for k, t in load(f).items():
            for p, ref in piv.items():
                r = ref.get(k)
                if usable(t) and usable(r) and t != piv["it"].get(k) and t != piv["en"].get(k):
                    yield "apu", t, p, r, "", 0, group
    z = RAW / "opus-translatewiki-en-roa_tara.zip"
    if z.exists():
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
            en = next(n for n in names if n.endswith(".en"))
            tara = next(n for n in names if n.endswith(".roa_tara"))
            for e, t in zip(io.TextIOWrapper(zf.open(en), "utf-8"), io.TextIOWrapper(zf.open(tara), "utf-8")):
                e, t = e.strip(), t.strip()
                if usable(t) and usable(e) and t != e:
                    yield "apu", t, "en", e, "", 0, "translatewiki-opus"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows())
