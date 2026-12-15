"""Page images of an Internet Archive scan, for transcription by reading the page instead of the OCR.

    python fetch/page_images.py <ia-identifier> <out-dir> [--width 900] [--from N] [--to M]

Each leaf n is saved as <out-dir>/n0000.jpg, in greyscale and scaled to the given width (900 pixels keep
the italics and small capitals of a two-column dictionary legible); leaves already there are skipped, one
request a second.
"""
import io, json, os, sys, time, urllib.request
from PIL import Image

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def opt(name, default):
    return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def main():
    ia, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    meta = json.load(urllib.request.urlopen(urllib.request.Request(f"https://archive.org/metadata/{ia}", headers=UA)))
    n = int(meta["metadata"]["imagecount"])
    width = opt("--width", 900)
    for i in range(opt("--from", 0), min(opt("--to", n), n)):
        f = os.path.join(out, f"n{i:04d}.jpg")
        if os.path.exists(f):
            continue
        url = f"https://archive.org/download/{ia}/page/n{i}_w1200.jpg"
        for attempt in range(5):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
                break
            except Exception:
                time.sleep(20 * (attempt + 1))
        else:
            sys.exit(f"{url}: too many errors, run again later")
        im = Image.open(io.BytesIO(data)).convert("L")
        im.resize((width, round(width * im.size[1] / im.size[0]))).save(f, quality=80)
        time.sleep(1)
    print(n, "leaves in", out)


if __name__ == "__main__":
    main()
