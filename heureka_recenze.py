#!/usr/bin/env python3
"""
Heureka (Ověřeno zákazníky) -> recenze na detailu produktu CoolCase.cz

Stáhne XML export produktových recenzí z Heureky, vybere produkty dané značky
(výchozí Mobiwear) a vygeneruje:
  dist/recenze-mobiwear.js   jeden soubor s daty + widgetem, nahraj na web a vlož do šablony detailu
  dist/recenze.json          data pro kontrolu / jiné použití
  archiv-recenzi.json        archiv, nemazat (Heureka v exportu drží jen poslední recenze)
  dist/recenze.csv           přehled: URL, EAN, počet recenzí, průměr
  dist/nahled.html           lokální náhled, jak recenze vypadají

Použití:
  # adresa exportu s klíčem (klíč se nikam neukládá, bere se z proměnné prostředí)
  set HEUREKA_REVIEW_URL=https://www.heureka.cz/direct/dotaznik/export-product-review.php?key=XXXX   (Windows)
  export HEUREKA_REVIEW_URL=...                                                                     (Mac/Linux)
  python heureka_recenze.py

  # nebo z lokálního souboru
  python heureka_recenze.py --file recenze.xml

  # jiná značka / všechny produkty
  python heureka_recenze.py --brand Kwmobile
  python heureka_recenze.py --brand ""
"""

import argparse
import csv
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# Texty, které nemá smysl zobrazovat jako nevýhodu
EMPTY_CONS = {
    "není", "neni", "žádný", "žádné", "žádná", "nic", "nevím", "nevim", "-", ".",
    "není žádná nevýhoda", "zatím jsem na nic", "zatím nic", "bez výhrad", "žádné nevýhody",
}


def load_xml(args) -> bytes:
    if args.file:
        return Path(args.file).read_bytes()
    url = args.url or os.environ.get("HEUREKA_REVIEW_URL")
    if not url:
        sys.exit("Chybí zdroj: nastav HEUREKA_REVIEW_URL, nebo použij --url / --file.")
    req = urllib.request.Request(url, headers={"User-Agent": "CoolCase-review-sync/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def text(el, tag):
    v = el.findtext(tag)
    return v.strip() if v else ""


def lines(s):
    out = []
    for ln in s.splitlines():
        ln = ln.strip(" \t-•")
        if len(ln) >= 2 and re.search(r"\w", ln):
            out.append(ln)
    return out


def url_key(url: str) -> str:
    """Normalizovaná cesta URL, podle ní widget pozná produkt."""
    path = urllib.parse.urlparse(url).path
    path = urllib.parse.unquote(path).strip("/").lower()
    return path


def parse(xml_bytes: bytes, brand: str):
    root = ET.fromstring(xml_bytes)
    products = {}
    brand_l = brand.lower()
    for p in root.findall("product"):
        name = text(p, "product_name")
        url = text(p, "url")
        if not url:
            continue
        if brand_l and brand_l not in name.lower():
            continue
        key = url_key(url)
        short_name = re.sub(r"\s*\(.*$", "", name).strip()
        prod = products.setdefault(key, {
            "url": url, "ean": text(p, "ean"), "name": short_name, "reviews": {},
        })
        for r in p.findall("reviews/review"):
            rid = text(r, "rating_id")
            try:
                rating = float(text(r, "rating") or 0)
            except ValueError:
                continue
            ts = int(text(r, "unix_timestamp") or 0)
            cons = [c for c in lines(text(r, "cons")) if c.lower().rstrip(".!") not in EMPTY_CONS]
            summary = text(r, "summary")
            if len(summary) < 2 or not re.search(r"\w", summary):
                summary = ""
            rec = text(r, "recommends")
            prod["reviews"][rid] = {
                "id": rid,
                "rating": rating,
                "date": datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else "",
                "pros": lines(text(r, "pros")),
                "cons": cons,
                "summary": summary,
                "recommends": None if rec == "" else rec == "1",
            }
    # dopočty
    out = {}
    for key, prod in products.items():
        revs = sorted(prod["reviews"].values(), key=lambda x: x["date"], reverse=True)
        if not revs:
            continue
        avg = round(sum(r["rating"] for r in revs) / len(revs), 1)
        out[key] = {**prod, "reviews": revs, "count": len(revs), "avg": avg}
    return out


WIDGET_JS = r"""
(function () {
  var DATA = __DATA__;
  var SHOP = "CoolCase.cz";

  function key() {
    try { return decodeURIComponent(location.pathname).replace(/^\/+|\/+$/g, "").toLowerCase(); }
    catch (e) { return location.pathname.replace(/^\/+|\/+$/g, "").toLowerCase(); }
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  function stars(v) {
    var pct = Math.max(0, Math.min(100, v / 5 * 100));
    return '<span class="ccr-stars" aria-label="' + String(v).replace(".", ",") + ' z 5">' +
      '<span class="ccr-stars-fill" style="width:' + pct + '%"></span></span>';
  }
  function fmtDate(d) {
    if (!d) return "";
    var p = d.split("-");
    return parseInt(p[2], 10) + ". " + parseInt(p[1], 10) + ". " + p[0];
  }
  function list(items, cls, sign) {
    if (!items || !items.length) return "";
    return '<ul class="ccr-' + cls + '">' + items.map(function (i) {
      return '<li><span class="ccr-sign">' + sign + '</span>' + esc(i) + '</li>';
    }).join("") + '</ul>';
  }
  function plural(n) { return n === 1 ? "recenze" : (n >= 2 && n <= 4 ? "recenze" : "recenzí"); }

  var CSS = '' +
    '.ccr{margin:32px 0;font-family:inherit;color:#222}' +
    '.ccr h2{font-size:22px;margin:0 0 12px}' +
    '.ccr-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:6px}' +
    '.ccr-avg{font-size:32px;font-weight:700;line-height:1}' +
    '.ccr-stars{position:relative;display:inline-block;font-size:18px;line-height:1;letter-spacing:2px}' +
    '.ccr-stars:before{content:"★★★★★";color:#ddd}' +
    '.ccr-stars-fill{position:absolute;left:0;top:0;overflow:hidden;white-space:nowrap;color:#f5a623}' +
    '.ccr-stars-fill:before{content:"★★★★★"}' +
    '.ccr-note{font-size:13px;color:#666;margin:0 0 16px}' +
    '.ccr-item{border-top:1px solid #eee;padding:14px 0}' +
    '.ccr-meta{display:flex;gap:10px;align-items:center;font-size:13px;color:#666;margin-bottom:6px;flex-wrap:wrap}' +
    '.ccr-who{font-weight:600;color:#222}' +
    '.ccr-sum{margin:6px 0}' +
    '.ccr ul{list-style:none;padding:0;margin:4px 0}' +
    '.ccr li{margin:2px 0;font-size:14px}' +
    '.ccr-sign{display:inline-block;width:16px;font-weight:700}' +
    '.ccr-pros .ccr-sign{color:#2e8b57}.ccr-cons .ccr-sign{color:#c0392b}' +
    '.ccr-more{margin-top:12px;background:none;border:1px solid #ccc;border-radius:6px;padding:8px 16px;cursor:pointer;font:inherit}';

  function render(prod) {
    var withText = prod.reviews.filter(function (r) {
      return r.summary || (r.pros && r.pros.length) || (r.cons && r.cons.length);
    });
    var LIMIT = 5;
    var h = '<section class="ccr" id="recenze">' +
      '<h2>Hodnocení zákazníků</h2>' +
      '<div class="ccr-head"><span class="ccr-avg">' + prod.avg.toFixed(1).replace(".", ",") + '</span>' +
      stars(prod.avg) + '<span>' + prod.count + ' ' + plural(prod.count) + '</span></div>' +
      '<p class="ccr-note">Recenze napsali zákazníci, kteří produkt koupili na ' + SHOP +
      '. Sbíráme je přes službu Heureka Ověřeno zákazníky.</p>';
    withText.forEach(function (r, i) {
      h += '<div class="ccr-item"' + (i >= LIMIT ? ' hidden' : '') + '>' +
        '<div class="ccr-meta"><span class="ccr-who">Ověřený zákazník</span>' + stars(r.rating) +
        '<span>' + fmtDate(r.date) + '</span>' +
        (r.recommends === true ? '<span>Doporučuje</span>' : '') + '</div>' +
        (r.summary ? '<p class="ccr-sum">' + esc(r.summary) + '</p>' : '') +
        list(r.pros, "pros", "+") + list(r.cons, "cons", "−") + '</div>';
    });
    if (withText.length > LIMIT) {
      h += '<button type="button" class="ccr-more">Zobrazit všechny recenze (' + withText.length + ')</button>';
    }
    return h + '</section>';
  }

  function jsonLd(prod) {
    var s = document.createElement("script");
    s.type = "application/ld+json";
    s.text = JSON.stringify({
      "@context": "https://schema.org", "@type": "Product", "name": prod.name,
      "aggregateRating": {"@type": "AggregateRating", "ratingValue": prod.avg,
        "reviewCount": prod.count, "bestRating": 5, "worstRating": 0.5},
      "review": prod.reviews.slice(0, 10).map(function (r) {
        var o = {"@type": "Review", "author": {"@type": "Person", "name": "Ověřený zákazník"},
          "datePublished": r.date,
          "reviewRating": {"@type": "Rating", "ratingValue": r.rating, "bestRating": 5, "worstRating": 0.5}};
        if (r.summary) o.reviewBody = r.summary;
        return o;
      })
    });
    document.head.appendChild(s);
  }

  function init() {
    if (window.CC_RECENZE_PREVIEW) {
      var st0 = document.createElement("style"); st0.textContent = CSS; document.head.appendChild(st0);
      document.querySelectorAll("[data-ccr-key]").forEach(function (el) {
        el.innerHTML = render(DATA[el.getAttribute("data-ccr-key")]);
      });
      return;
    }
    var prod = DATA[key()];
    if (!prod) return;
    var st = document.createElement("style");
    st.textContent = CSS;
    document.head.appendChild(st);
    var box = document.getElementById("cc-recenze");
    if (!box) {
      box = document.createElement("div");
      box.id = "cc-recenze";
      var anchor = document.querySelector("footer");
      if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(box, anchor);
      else document.body.appendChild(box);
    }
    box.innerHTML = render(prod);
    var btn = box.querySelector(".ccr-more");
    if (btn) btn.addEventListener("click", function () {
      box.querySelectorAll(".ccr-item[hidden]").forEach(function (el) { el.hidden = false; });
      btn.remove();
    });
    if (window.CC_RECENZE_JSONLD !== false) jsonLd(prod);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
"""


def load_archive(path: Path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def merge(old, fresh):
    """Heureka v exportu posílá jen novější recenze, proto je skládáme do archivu."""
    out = {k: dict(v) for k, v in old.items()}
    for key, prod in fresh.items():
        if key in out:
            revs = {r["id"]: r for r in out[key]["reviews"]}
            revs.update({r["id"]: r for r in prod["reviews"]})
            prod = {**out[key], **{k: prod[k] for k in ("url", "ean", "name")}, "reviews": list(revs.values())}
        revs = sorted(prod["reviews"], key=lambda x: x["date"], reverse=True)
        prod["reviews"] = revs
        prod["count"] = len(revs)
        prod["avg"] = round(sum(r["rating"] for r in revs) / len(revs), 1)
        out[key] = prod
    return out


def write_outputs(data, out_dir: Path, brand: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = (brand or "vse").lower()
    # pro web: jen co widget potřebuje
    web = {k: {kk: v[kk] for kk in ("name", "avg", "count", "reviews")} for k, v in data.items()}
    js = WIDGET_JS.replace("__DATA__", json.dumps(web, ensure_ascii=False, separators=(",", ":")))
    (out_dir / f"recenze-{slug}.js").write_text(js.strip() + "\n", encoding="utf-8")
    (out_dir / "recenze.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    with open(out_dir / "recenze.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["URL", "EAN", "Název", "Počet recenzí", "Průměr", "Recenzí s textem"])
        for v in sorted(data.values(), key=lambda x: -x["count"]):
            with_text = sum(1 for r in v["reviews"] if r["summary"] or r["pros"] or r["cons"])
            w.writerow([v["url"], v["ean"], v["name"], v["count"], str(v["avg"]).replace(".", ","), with_text])

    # lokální náhled: 15 produktů s nejvíce recenzemi
    parts = []
    for k, v in sorted(data.items(), key=lambda x: -x[1]["count"])[:15]:
        parts.append(f'<h3 style="margin-top:40px">{html.escape(v["name"])}</h3>'
                     f'<div data-ccr-key="{html.escape(k)}"></div>')
    preview = f"""<!DOCTYPE html><html lang="cs"><head><meta charset="utf-8">
<title>Náhled recenzí</title><style>body{{font-family:system-ui,sans-serif;max-width:800px;margin:20px auto;padding:0 16px}}</style>
</head><body><h1>Náhled recenzí ({len(data)} produktů)</h1>{''.join(parts)}
<script>window.CC_RECENZE_PREVIEW = true;</script><script>{js}</script>
</body></html>"""
    (out_dir / "nahled.html").write_text(preview, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Heureka recenze -> widget pro detail produktu")
    ap.add_argument("--url", help="URL XML exportu recenzí (jinak HEUREKA_REVIEW_URL)")
    ap.add_argument("--file", help="lokální XML soubor místo stahování")
    ap.add_argument("--brand", default="Mobiwear", help='značka v názvu produktu, "" = všechny')
    ap.add_argument("--out", default="dist", help="výstupní složka")
    ap.add_argument("--archive", default="archiv-recenzi.json",
                    help="archiv všech dosud stažených recenzí (Heureka posílá jen poslední)")
    args = ap.parse_args()

    fresh = parse(load_xml(args), args.brand)
    archive_path = Path(args.archive)
    data = merge(load_archive(archive_path), fresh)
    archive_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    write_outputs(data, Path(args.out), args.brand)
    total = sum(v["count"] for v in data.values())
    print(f"Hotovo: {len(data)} produktů, {total} recenzí -> {args.out}/")


if __name__ == "__main__":
    main()
