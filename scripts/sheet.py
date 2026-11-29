#!/usr/bin/env python3
"""Nigel: build + checksum + page check in one step.

Runs build.py, compares its CHECKSUM lines with the checksum.sql result,
renders every page and stitches them into one contact sheet to look at.

Usage (from the toolkit root):
  python3 scripts/sheet.py --checksum '<checksum.sql result as JSON>' -- <build.py options>

  --checksum takes the rows exactly as the Supabase connector returned them,
  e.g. '[{"slug":"vtp-aurelia","homes":5,"price_sum":"109000000"}, ...]'.

Exits non-zero (and says so) if the build fails or any checksum differs:
never send a sheet that fails.
"""
import argparse, glob, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if "--" not in sys.argv:
        sys.exit("usage: sheet.py --checksum '<json>' -- <build.py options>")
    cut = sys.argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--checksum", required=True, help="checksum.sql result rows as JSON")
    ap.add_argument("--cols", type=int, default=4)
    a = ap.parse_args(sys.argv[1:cut])
    build_args = sys.argv[cut + 1:]

    want = {r["slug"]: (int(r["homes"]), int(r["price_sum"])) for r in json.loads(a.checksum)}

    r = subprocess.run([sys.executable, os.path.join(ROOT, "build.py"), *build_args],
                       cwd=ROOT, capture_output=True, text=True)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        print(out)
        sys.exit("BUILD FAILED")

    # 1. Checksum
    got = {}
    for line in out.splitlines():
        m = re.match(r"CHECKSUM (\S+) (\d+) (\d+)$", line.strip())
        if m:
            got[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    bad = [f"{s}: sheet {v} vs Ovi {want.get(s)}" for s, v in got.items() if want.get(s) != v]
    if not got:
        bad.append("no CHECKSUM lines from build.py")

    # 2. Builder notes (PDF path, summary, stale prices)
    pdf = None
    for line in out.splitlines():
        if line.startswith("CHECKSUM"):
            continue
        if line.startswith("PDF: "):
            pdf = line[5:].strip()
        print(line)

    if bad:
        print("CHECKSUM FAILED, export again and rebuild:\n  " + "\n  ".join(bad))
        sys.exit(1)
    print(f"CHECKSUM OK ({len(got)} projects)")

    # 3. Contact sheet of every page
    if not pdf or not os.path.exists(pdf):
        sys.exit("PDF not found")
    outdir = os.path.dirname(pdf)
    for f in glob.glob(os.path.join(outdir, "_pg*.png")):
        os.remove(f)
    subprocess.run(["pdftoppm", "-r", "40", "-png", pdf, os.path.join(outdir, "_pg")], check=True)
    from PIL import Image
    pages = sorted(glob.glob(os.path.join(outdir, "_pg*.png")))
    ims = [Image.open(f) for f in pages]
    w, h = max(i.width for i in ims), max(i.height for i in ims)
    cols = min(a.cols, len(ims))
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), "white")
    for k, im in enumerate(ims):
        sheet.paste(im, ((k % cols) * w, (k // cols) * h))
    contact = os.path.join(outdir, "contact.png")
    sheet.save(contact)
    for f in pages:
        os.remove(f)
    print(f"PAGES {len(ims)} · look at: {contact}")


if __name__ == "__main__":
    main()
