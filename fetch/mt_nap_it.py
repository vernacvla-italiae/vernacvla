"""efederici/mt_nap_it (huggingface.co), verses of Neapolitan songs with the Italian of napoligrafia.it; license unknown, owners agreed to research use."""
import csv, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "napoletano/canzoni"
with open(d / "raw/dataset.csv", encoding="utf-8", newline="") as f:
    # verse alignment is sometimes shifted by half a line: clean=0; group = song page
    write(d, (("nap", r["napoletano"], "it", r["italiano"], "", 0, r["url"].rsplit("/", 1)[-1])
              for r in csv.DictReader(f)))
