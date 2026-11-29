#!/usr/bin/env python3
"""
Nigel's option-sheet builder.

Inputs
  data/db.json      Ovi's live projects for one area (run sql/export.sql, save the "export" value).
                    Prices, sizes, RERA, possession, tagline ("Best for …") and highlights come ONLY from here.
  data/extras.json  Presentation details Ovi doesn't hold: locality, phase notes, land, images, payment plans, offers.

Output
  out/<file>.pdf    A4 PDF in Ovi's Forest Evening (default) or Daylight Stone palette.

Examples
  python3 build.py                                          # every project with a RERA number, price low to high
  python3 build.py --sort possession --theme daylight
  python3 build.py --max-budget 2.2 --bhk 3 --possession-by 2029-12 --client "Mr. Mehta"
  python3 build.py --only godrej-ivara,vtp-altamira --sort given --reasons reasons.json
  python3 build.py --hide-prices

Sorts: price_asc (default), price_desc, possession, possession_desc, size_desc,
       payment (offers and flexible plans first), given (the order of --only).
"""
import argparse, json, re, datetime, pathlib, sys
from jinja2 import Environment, FileSystemLoader

HERE = pathlib.Path(__file__).resolve().parent
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
SORT_LABELS = {"price_asc": "Price, low to high", "price_desc": "Price, high to low",
               "possession": "Possession, soonest first", "possession_desc": "Possession, latest first",
               "size_desc": "Size, largest first", "payment": "Payment plans and offers first",
               "given": "Picked for you"}
STALE_DAYS = 30
MAX_EXPORT_HOURS = 6
AGENT = {"name": "Ajay Choudhari", "phone": "+91 92260 79442"}
INTROS = {
    "Kharadi": ("Pune's eastern business district, home to EON IT Park, World Trade Center and "
                "Gera Commerzone, a short drive from the airport."),
}


def rupees(v):
    """₹90 L, ₹1.07 Cr: lakh below one crore, crore above."""
    return f"₹{v/100_000:.0f} L" if v < 10_000_000 else f"₹{v/10_000_000:.2f} Cr"


def price_label(lo, hi):
    if hi and hi != lo:
        if lo >= 10_000_000:
            return f"₹{lo/10_000_000:.2f}–{hi/10_000_000:.2f} Cr"
        return f"{rupees(lo)} – {rupees(hi)}"
    return rupees(lo)


def size_label(lo, hi):
    if not lo:
        return "—"
    lo, hi = int(lo), int(hi or lo)
    return f"{lo:,}" if lo == hi else f"{lo:,}–{hi:,}"


def bhk_numbers(p):
    return [float(m.group(1)) for c in p["configs"] if (m := re.match(r"([\d.]+)\s*BHK", c["label"]))]


def fmt_bhk(x):
    return f"{x:g}"


def month_year(iso):
    return datetime.date.fromisoformat(iso[:10]).strftime("%b %Y")


def prepare(p, extra):
    """Merge one Ovi project with its extras and derive display fields."""
    p = {**p, **{k: v for k, v in extra.items() if k not in p or p[k] in (None, "", [])}}
    keys5 = ("label", "size_min", "size_max", "price_min", "price_max")
    p["configs"] = [dict(zip(keys5, c)) if isinstance(c, list) else c for c in p["configs"]]
    p["developer_display"] = extra.get("developer_display") or p.get("developer") or ""
    p["locality"] = extra.get("locality") or ""
    cfgs = []
    for c in sorted(p["configs"], key=lambda c: (c["price_min"] or 0, c["size_min"] or 0)):
        label, note = c["label"], None
        if (m := re.match(r"^(.*?)\s*\(([^)]+)\)\s*$", label)):          # "2 BHK (Almost sold out)"
            label, note = m.group(1), m.group(2)
        cfgs.append({**c, "label": label, "note": note,
                     "price_label": price_label(c["price_min"], c["price_max"]),
                     "size_label": size_label(c["size_min"], c["size_max"])})
    p["configs"] = cfgs
    p["from_price"] = min(c["price_min"] for c in cfgs)
    p["from_label"] = rupees(p["from_price"])
    p["max_size"] = max(float(c["size_max"] or c["size_min"] or 0) for c in cfgs)
    b = sorted(set(bhk_numbers(p)))
    p["bhk_label"] = (f"{fmt_bhk(b[0])} BHK" if len(b) == 1 else f"{fmt_bhk(b[0])}–{fmt_bhk(b[-1])} BHK") if b else ""
    p["possession_label"] = month_year(p["possession"]) if p.get("possession") else "—"
    d = datetime.date.fromisoformat(p["price_date"])
    p["price_date_label"] = d.strftime("%-d %b %Y")
    p["price_age_days"] = (datetime.date.today() - d).days
    # RERA: "P52100056021 (Phase I), P52100079217 (Phase II)" → one per line, phase label dimmed
    parts = [x.strip() for x in (p.get("rera") or "").split(",") if x.strip()]
    p["rera_label"] = "<br>".join(re.sub(r"\(([^)]+)\)", r"<span style='opacity:.6'>(\1)</span>", x) for x in parts) or "—"
    cells = []
    if p.get("land_acres"):
        cells.append(("Land", f"{p['land_acres']:g} acres"))
    elif p.get("open_space"):
        cells.append(("Open space", p["open_space"].replace(" open space", "")))
    if p.get("towers") and p.get("storeys"):
        cells.append(("Towers", f"{p['towers']} · {p['storeys']} floors"))
    elif p.get("towers"):
        cells.append(("Towers", str(p["towers"])))
    else:
        cells.append(("Homes", p["bhk_label"]))
    p["fact_cells"] = cells[:2]
    tag = p.get("tagline") or ""
    short = re.sub(r"^Best for\s+", "", tag).rstrip(".")
    p["tagline_short"] = short[:1].upper() + short[1:]
    p["payment_score"] = (1 if p.get("offer") else 0) + len(p.get("payment_plans") or [])
    imgs = p.get("images") or {}
    p["images"] = {"hero": imgs.get("hero"), "hero_pos": imgs.get("hero_pos", "50% 50%"),
                   "second": imgs.get("second"), "second_pos": imgs.get("second_pos", "50% 50%")}
    return p


def compare_table(ps, show_prices=True):
    """Rows for the head-to-head page. A row is marked (bronze rule) when the projects differ."""
    import html as h
    rows = []

    def add(label, cells, cls=None):
        plain = [re.sub(r"<[^>]+>", "", c) for c in cells]
        rows.append({"label": label, "cells": cells, "cls": cls, "diff": len(set(plain)) > 1})

    if show_prices:
        add("All-in from", [f"<b>{p['from_label']}</b>" for p in ps])
    # One row per BHK size offered by any of them: cheapest price and the size range
    bhks = sorted({x for p in ps for x in bhk_numbers(p)})
    for n in bhks:
        cells = []
        for p in ps:
            cs = [c for c in p["configs"] if (m := re.match(r"([\d.]+)\s*BHK", c["label"])) and float(m.group(1)) == n]
            if not cs:
                cells.append("—"); continue
            lo = min(c["size_min"] or 0 for c in cs); hi = max(c["size_max"] or c["size_min"] or 0 for c in cs)
            size = f"{int(lo):,}" if lo == hi else f"{int(lo):,}–{int(hi):,}"
            price = f"from {rupees(min(c['price_min'] for c in cs))}" if show_prices else ""
            cells.append(f"{price}<small>{size} sq.ft.</small>" if price else f"{size} sq.ft.")
        add(f"{fmt_bhk(n)} BHK", cells)
    add("Possession", [p["possession_label"] + (f"<small>{h.escape(p['possession_note'])}</small>" if p.get("possession_note") else "") for p in ps])
    add("MahaRERA", [h.escape(p.get("rera") or "—").replace(", ", "<br>") for p in ps])
    add("Land", [f"{p['land_acres']:g} acres" if p.get("land_acres") else (h.escape(p.get("open_space") or "—")) for p in ps])
    add("Towers", [f"{p['towers']}" + (f" · {p['storeys']} floors" if p.get("storeys") else "") if p.get("towers") else "—" for p in ps])
    add("Payment", [h.escape(" · ".join(filter(None, [p.get("offer")] + list(p.get("payment_plans") or [])))) or "Construction-linked" for p in ps], cls="pay")
    add("Best for", [h.escape(p["tagline_short"]) for p in ps], cls="best")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(HERE / "data/db.json"))
    ap.add_argument("--extras", default=str(HERE / "data/extras.json"))
    ap.add_argument("--sort", default="price_asc", choices=list(SORT_LABELS))
    ap.add_argument("--only", help="comma-separated slugs; with --sort given, also the order")
    ap.add_argument("--max-budget", type=float, help="crore: keep projects whose cheapest home fits")
    ap.add_argument("--min-budget", type=float, help="crore: keep projects with a home at or above this")
    ap.add_argument("--bhk", type=float, help="keep projects offering at least this BHK")
    ap.add_argument("--possession-by", help="YYYY-MM: keep projects with possession on or before")
    ap.add_argument("--client", help="'Prepared for' name on the cover")
    ap.add_argument("--reasons", help="JSON file {slug: 'why it suits this client'}; replaces 'Best for' lines")
    ap.add_argument("--theme", default="forest", choices=["forest", "daylight"])
    ap.add_argument("--size", default="xl", choices=["regular", "large", "xl"], help="text size")
    ap.add_argument("--hide-prices", action="store_true")
    ap.add_argument("--compare", help="2-3 comma-separated slugs: add a head-to-head page (only when Ajay asks)")
    ap.add_argument("--include-unregistered", action="store_true", help="never for client sheets")
    ap.add_argument("--allow-old-export", action="store_true")
    ap.add_argument("--edition", default=datetime.date.today().strftime("%B %Y"))
    ap.add_argument("--out")
    a = ap.parse_args()

    db = json.loads(pathlib.Path(a.db).read_text())
    db = db.get("export", db)  # accept the raw query row too
    # Guard: only build from a fresh export of Ovi, never from an old copy.
    if not db.get("exported_at"):
        sys.exit("data/db.json has no exported_at: run sql/export.sql against Ovi and save its result first.")
    age_h = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(db["exported_at"])).total_seconds() / 3600
    if age_h > MAX_EXPORT_HOURS and not a.allow_old_export:
        sys.exit(f"data/db.json was exported {age_h:.0f} hours ago: export Ovi again (or pass --allow-old-export).")
    extras = json.loads(pathlib.Path(a.extras).read_text()).get("projects", {})
    area = db["area"]

    notes = []
    projects = []
    for p in db["projects"]:
        if not p["configs"] or not p.get("price_date"):
            notes.append(f"skipped {p['slug']}: no homes or prices in Ovi"); continue
        if not p.get("rera") and not a.include_unregistered:
            notes.append(f"skipped {p['slug']}: no MahaRERA number (can't be marketed)"); continue
        projects.append(prepare(p, extras.get(p["slug"], {})))

    if a.only:
        want = [s.strip() for s in a.only.split(",") if s.strip()]
        by = {p["slug"]: p for p in projects}
        missing = [s for s in want if s not in by]
        if missing:
            sys.exit(f"Not available for a sheet: {', '.join(missing)}")
        projects = [by[s] for s in want]
    if a.max_budget:
        projects = [p for p in projects if p["from_price"] <= a.max_budget * 1e7]
    if a.min_budget:
        projects = [p for p in projects if max(c["price_max"] or c["price_min"] for c in p["configs"]) >= a.min_budget * 1e7]
    if a.bhk:
        projects = [p for p in projects if any(x >= a.bhk for x in bhk_numbers(p))]
    if a.possession_by:
        projects = [p for p in projects if p.get("possession") and p["possession"][:7] <= a.possession_by]
    if not projects:
        sys.exit("No projects match those filters.")

    if a.reasons:
        reasons = json.loads(pathlib.Path(a.reasons).read_text())
        for p in projects:
            if p["slug"] in reasons:
                p["tagline"] = reasons[p["slug"]]
                p["tagline_short"] = reasons[p["slug"]]

    keys = {
        "price_asc": lambda p: p["from_price"],
        "price_desc": lambda p: -p["from_price"],
        "possession": lambda p: (p.get("possession") or "9999", p["from_price"]),
        "possession_desc": lambda p: (-int((p.get("possession") or "0000-00-00").replace("-", "")), p["from_price"]),
        "size_desc": lambda p: -p["max_size"],
        "payment": lambda p: (-p["payment_score"], p["from_price"]),
    }
    if a.sort in keys:
        projects.sort(key=keys[a.sort])

    stale = [f"{p['name']} ({p['price_age_days']} days)" for p in projects if p["price_age_days"] > STALE_DAYS]
    lows = [c["price_min"] for p in projects for c in p["configs"]]
    highs = [c["price_max"] or c["price_min"] for p in projects for c in p["configs"]]
    poss = sorted(p["possession"] for p in projects if p.get("possession"))
    b = sorted({x for p in projects for x in bhk_numbers(p)})
    n = len(projects)
    cover = next((p for p in projects if p["images"]["hero"]), projects[0])

    compare, compare_rows = [], []
    if a.compare:
        want = [s.strip() for s in a.compare.split(",") if s.strip()]
        by = {p["slug"]: p for p in projects}
        if not 2 <= len(want) <= 3:
            sys.exit("--compare takes 2 or 3 projects.")
        missing = [s for s in want if s not in by]
        if missing:
            sys.exit(f"--compare: not in this sheet: {', '.join(missing)} (add them to --only or loosen the filters)")
        compare = [by[s] for s in want]
        compare_rows = compare_table(compare, show_prices=not a.hide_prices)

    light = a.theme == "daylight"
    ctx = dict(
        title=f"OVI · {area} options · {a.edition}", theme=a.theme, size=a.size,
        ink="#1B2A22" if light else "#EDE6D8", ink_soft="rgba(27,42,34,.7)" if light else "rgba(237,230,216,.7)",
        area=area, edition=a.edition, client=a.client, agent_name=AGENT["name"], agent_phone=AGENT["phone"],
        projects=projects, count_words=WORDS[n] if n < len(WORDS) else str(n),
        min_price=rupees(min(lows)), max_price=rupees(max(highs)),
        poss_from=poss[0][:4] if poss else "", poss_to=poss[-1][:4] if poss else "",
        bhk_range=f"{fmt_bhk(b[0])} to {fmt_bhk(b[-1])} BHK" if b else "",
        tower_total=sum(p.get("towers") or 0 for p in projects) or "—",
        sort_label=SORT_LABELS[a.sort], show_prices=not a.hide_prices,
        compare=compare, compare_rows=compare_rows,
        cover_img=cover["images"]["hero"], cover_pos=cover["images"]["hero_pos"],
        intro=(INTROS.get(area, f"Under-construction homes in {area}.") +
               (" These are the projects we recommend here, with all-inclusive prices from the developers."
                if not a.hide_prices else " These are the projects we recommend here.")),
    )

    env = Environment(loader=FileSystemLoader(str(HERE)), autoescape=True)
    html = env.get_template("template.html").render(**ctx)
    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)
    html_path = out_dir / "sheet.html"
    html_path.write_text(html.replace('src="img/', f'src="{HERE}/img/').replace('url("fonts/', f'url("{HERE}/fonts/'))
    stem = f"OVI {area} Options" + (f" - {a.client}" if a.client else "") + f" - {datetime.date.today():%d %b %Y}"
    out = pathlib.Path(a.out) if a.out else out_dir / f"{stem}.pdf"

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        exe = next((x for x in ["/usr/bin/google-chrome", "/usr/bin/chromium"] if pathlib.Path(x).exists()), None)
        br = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
        pg = br.new_page()
        pg.goto(html_path.as_uri(), wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.pdf(path=str(out), format="A4", print_background=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        br.close()

    # Checksums: compare with sql/checksum.sql run straight on Ovi. Any difference = a mistyped export.
    print("CHECKSUM slug · homes · sum(price_min+price_max)")
    for p in projects:
        print(f"CHECKSUM {p['slug']} {len(p['configs'])} {sum((c['price_min'] or 0) + (c['price_max'] or c['price_min'] or 0) for c in p['configs'])}")
    print(f"PDF: {out}")
    print(f"{n} projects · {SORT_LABELS[a.sort]} · {a.theme}" + (" · prices hidden" if a.hide_prices else ""))
    for x in notes:
        print("note:", x)
    missing_img = [p["slug"] for p in projects if not p["images"]["hero"]]
    if missing_img:
        print("note: no images yet for", ", ".join(missing_img))
    if stale and not a.hide_prices:
        print("STALE PRICES (over 30 days):", "; ".join(stale))


if __name__ == "__main__":
    main()
