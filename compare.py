"""Table of our scores against the base model, an earlier run and the best published systems on the same test sets.

    python compare.py results.json [--previous results-previous.json] > table.md

Only FLORES-200 and FLORES+ devtest are compared with published work, since our own test sets are not used by
anyone else; chrF++ of sacreBLEU on raw text. The published numbers are in PUBLISHED, each with its source; a
direction with none shows only the base model (NLLB-200 3.3B without adapter, scored with the same pipeline).
"""
import json, sys

# (benchmark, direction): [(score, system and source)], chrF++ on the devtest
PUBLISHED = {
    ("flores", "en->lij"): [(53.8, "NLLB-200 54B (NLLB Team 2022)"), (57.4, "LiLa, WMT26 (FLORES+, split not stated)")],
    ("flores", "lij->en"): [(69.3, "NLLB-200 54B")],
    ("flores", "it->lij"): [(45.5, "NLLB-200 54B"), (45.8, "Haberland 2024")],
    ("flores", "lij->it"): [(53.6, "NLLB-200 54B")],
    ("flores", "en->srd"): [(55.6, "NLLB-200 54B"), (56.7, "NLLB-200 3.3B (official metrics)")],
    ("flores", "srd->en"): [(67.9, "NLLB-200 54B")],
    ("flores", "it->srd"): [(48.9, "NLLB-200 54B")],
    ("flores", "srd->it"): [(50.4, "NLLB-200 54B")],
    ("flores", "en->fur"): [(56.8, "NLLB-200 54B"), (57.2, "NLLB-200 3.3B (official metrics)")],
    ("flores", "fur->en"): [(66.9, "NLLB-200 54B")],
    ("flores", "it->fur"): [(50.2, "NLLB-200 54B")],
    ("flores", "fur->it"): [(53.3, "NLLB-200 54B")],
    ("flores", "en->lmo"): [(34.9, "NLLB-200 54B")],
    ("flores", "lmo->en"): [(64.6, "NLLB-200 54B")],
    ("flores", "it->lmo"): [(31.4, "NLLB-200 54B")],
    ("flores", "lmo->it"): [(51.5, "NLLB-200 54B")],
    ("flores", "en->vec"): [(51.6, "NLLB-200 54B")],
    ("flores", "vec->en"): [(66.4, "NLLB-200 54B")],
    ("flores", "it->vec"): [(44.7, "NLLB-200 54B")],
    ("flores", "vec->it"): [(51.7, "NLLB-200 54B")],
    ("flores", "en->scn"): [(46.8, "NLLB-200 54B")],
    ("flores", "scn->en"): [(62.8, "NLLB-200 54B")],
    ("flores", "it->scn"): [(41.5, "NLLB-200 54B")],
    ("flores", "scn->it"): [(50.5, "NLLB-200 54B")],
    ("flores", "en->oci"): [(58.8, "NLLB-200 54B"), (61.0, "NLLB-200 3.3B (official metrics)"), (61.5, "OPUS-MT eng-itc transformer-big 2024 (OPUS-MT leaderboard)")],
    ("flores", "oci->en"): [(75.9, "NLLB-200 54B"), (76.1, "NLLB-200 3.3B (official metrics)")],
    ("flores", "it->oci"): [(49.0, "NLLB-200 54B")],
    ("flores", "oci->it"): [(54.1, "NLLB-200 54B")],
    ("flores+", "it->lmo_east"): [(60.2, "PacìMT ByT5-D (Signoroni and Rychlý 2026)"), (65.0, "Kimi K3.1 Pro, few-shot from FLORES+ dev (same paper)")],
    ("flores+", "lmo_east->it"): [(75.6, "PacìMT ByT5-D")],
    ("flores+", "en->lmo_east"): [(37.7, "PacìMT NLLB-600M-D")],
    ("flores+", "lmo_east->en"): [(50.0, "PacìMT NLLB-600M-D"), (50.3, "EuroLLM-22B-Instruct (WMT 2026, split not stated)")],
    ("flores+", "en->lld_badia"): [(55.2, "LiLa, NLLB-200 1.3B full fine-tuning (WMT 2026, split not stated)")],
}


def score(d, kind, bench, direction):
    v = d.get(f"{kind} {bench} {direction}")
    return v["chrf++"] if v else None


def fmt(x):
    return "–" if x is None else f"{x:.1f}"


def main():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    prev = json.load(open(sys.argv[sys.argv.index("--previous") + 1], encoding="utf-8")) if "--previous" in sys.argv else {}
    print("| test | direction | base | previous run | ours | best published | ours - best |")
    print("|---|---|---:|---:|---:|---|---:|")
    wins = ties = losses = 0
    for bench in ("flores", "flores+"):
        dirs = sorted({k.split(" ", 2)[2] for k in d if k.startswith(f"lora {bench} ") and k.count("->") == 1})
        for direction in dirs:
            ours = score(d, "lora", bench, direction)
            base = score(d, "zero-shot", bench, direction)
            before = score(prev, "lora", bench, direction)
            pub = PUBLISHED.get((bench, direction), [])
            best = max(pub) if pub else None
            delta = ours - best[0] if best and ours is not None else None
            if delta is not None:
                wins, ties, losses = wins + (delta > 0.1), ties + (abs(delta) <= 0.1), losses + (delta < -0.1)
            mark = f"**{fmt(ours)}**" if best and ours is not None and ours >= best[0] - 0.1 else fmt(ours)
            print(f"| {'FLORES-200' if bench == 'flores' else 'FLORES+'} | {direction} | {fmt(base)} | {fmt(before)} | {mark} | "
                  f"{fmt(best[0]) + ' (' + best[1] + ')' if best else 'none on this test'} | {'' if delta is None else f'{delta:+.1f}'} |")
    print(f"\nAgainst the best published system: {wins} ahead, {ties} level (within 0.1), {losses} behind.")


if __name__ == "__main__":
    main()
