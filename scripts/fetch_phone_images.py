"""
وێنەی مۆبایلەکان: بۆ هەر مۆبایلێکی ناو کاتالۆگ، وێنەکەی لە mobiledokan.co دەدۆزێتەوە
(هەمان سەرچاوەی داتاکە) و وێنەیەکی بچووک (thumbnail) لە frontend/img/phones/ پاشەکەوت دەکات.

چۆن کار دەکات:
  1. sitemap ـی بەرهەمەکانی سایتەکە دەخوێنێتەوە (8 فایل): لینکی هەر بەرهەمێک + وێنەکانی.
  2. هەر مۆبایلێکی data/phones.csv بە ستوونی URL ی داتا خامەکە (Global_..._2026.csv) دەبەستێتەوە.
     ئەگەر بەرهەمێک لە sitemap دا نەبوو، og:image ی پەڕەکەی دەخوێنێتەوە.
  3. وێنەکان دادەبەزێنێت، بچووکیان دەکاتەوە (280px، WebP) ← نزیکەی 5KB بۆ هەر یەکێک.
  4. ئەنجامەکە لە data/phone_images.csv دا دەنووسێت (model, page_url, image_url, file).

دووبارە ڕاکردنەوەی بێ کێشەیە: وێنەی دابەزێنراو دووبارە داونالۆد نابێتەوە.

بەکارهێنان:
    python scripts/fetch_phone_images.py               # هەموو شتێک
    python scripts/fetch_phone_images.py --no-download # تەنها لینکەکان (وێنەکان لە سایتەکەوە پیشان دەدرێن)
    python scripts/fetch_phone_images.py --workers 4
"""
import argparse
import csv
import io
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.ml.catalog import GALLERY_CSV, IMAGES_CSV, LOCAL_IMG_DIR, image_file_name, normalize  # noqa: E402
from backend.ml.data import load_dataset  # noqa: E402

RAW = ROOT / "data" / "Global_Mobile_Phone_Specifications_and_Prices_2026.csv"
SITE = "https://www.mobiledokan.co"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; PriceAI-student-project/1.0)"}
THUMB = 280  # پیکسڵ (لایەکی گەورە)
MAX_COLORS = 8  # زۆرترین ڕەنگ بۆ هەر مۆبایلێک
NOT_COLOR = {"5g", "4g", "lte", "scaled", "removebg", "preview", "copy", "image", "img", "png", "jpg", "webp"}


def color_label(url, phone_name):
    """
    ناوی ڕەنگ لە ناوی فایلی وێنەکەوە:
      Asus-Zenfone-8-Flip-ZS672KS-Glacier-Silver.jpg  ← «Glacier Silver»
      Vivo-Y74s-5G-Blue.jpg                          ← «Blue»
    وشەکانی سەرەتا کە بەشێکن لە ناوی مۆبایلەکە لادەبرێن، پاشان کۆدی مۆدێل (ژمارەدار) و 5G و هتد.
    """
    stem = re.sub(r"-\d+x\d+$", "", url.rsplit("/", 1)[-1].rsplit(".", 1)[0])
    name = set(normalize(phone_name).split())
    toks = [t for t in re.split(r"[-_\s]+", stem) if t]
    i = 0
    while i < len(toks) and normalize(toks[i]) in name:
        i += 1
    rest = [t for t in toks[i:] if not re.search(r"\d", t) and t.lower() not in NOT_COLOR]
    return " ".join(w[:1].upper() + w[1:] for w in rest)[:40]

session = requests.Session()
session.headers.update(HEADERS)


def get(url, retries=2, **kw):
    for i in range(retries + 1):
        try:
            r = session.get(url, timeout=25, **kw)
            if r.status_code == 404:
                return r
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == retries:
                raise
            time.sleep(1.5 * (i + 1))
    return None


def norm_url(u):
    u = str(u or "").strip().lower()
    u = re.sub(r"^https?://(www\.)?", "", u)
    return u.rstrip("/")


def sitemap_images():
    """{page_url: [image_url, ...]} لە هەموو sitemap ـەکانی بەرهەم."""
    index = get(f"{SITE}/sitemap_index.xml").text
    maps = sorted(set(re.findall(r"<loc>([^<]*aps-products-sitemap\d*\.xml)</loc>", index)))
    out = {}
    for m in maps:
        xml = get(m).text
        for block in re.findall(r"<url>(.*?)</url>", xml, flags=re.S):
            loc = re.search(r"<loc>([^<]+)</loc>", block)
            imgs = re.findall(r"<image:loc>([^<]+)</image:loc>", block)
            if loc and imgs:
                out[norm_url(loc.group(1))] = [i.strip() for i in imgs]
        print(f"  {m.rsplit('/', 1)[-1]}: {len(out)} products so far")
    return out


def og_image(page_url):
    """ئەگەر بەرهەمەکە لە sitemap دا نەبوو: og:image ی پەڕەکە (تەنها سەرەتای پەڕەکە دەخوێنرێتەوە)."""
    try:
        r = session.get(page_url, timeout=25, stream=True)
        if r.status_code != 200:
            return None
        head = b""
        for chunk in r.iter_content(16384):
            head += chunk
            if b"</head>" in head or len(head) > 300_000:
                break
        r.close()
        m = re.search(rb'property="og:image"\s+content="([^"]+)"', head)
        return m.group(1).decode() if m else None
    except requests.RequestException:
        return None


def thumb_candidates(url):
    """وێنەی بچووکی WordPress (کەمتر داونالۆد) پێش وێنە گەورەکە."""
    base, ext = url.rsplit(".", 1)
    return [f"{base}-300x300.{ext}", url]


def download(url, dest):
    from PIL import Image

    for cand in thumb_candidates(url):
        try:
            r = get(cand, retries=1)
        except requests.RequestException:
            continue
        if r is None or r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
            continue
        try:
            im = Image.open(io.BytesIO(r.content))
            im.load()
        except Exception:  # noqa: BLE001 — وێنەی تێکچوو
            continue
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        im.thumbnail((THUMB, THUMB), Image.LANCZOS)
        tmp = dest.with_suffix(".tmp")
        im.save(tmp, "WEBP", quality=80, method=6)
        tmp.replace(dest)
        return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-download", action="store_true", help="تەنها لینکی وێنەکان، بەبێ داونالۆد")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--no-gallery", action="store_true", help="تەنها وێنەی سەرەکی، بەبێ ڕەنگەکانی تر")
    args = ap.parse_args()

    df = load_dataset()
    models = list(dict.fromkeys(df["model"].astype(str)))
    raw = pd.read_csv(RAW, usecols=["Name", "URL"]).dropna()
    raw["Name"] = raw["Name"].astype(str).str.strip()
    page_of = dict(zip(raw["Name"], raw["URL"]))
    print(f"Catalog: {len(models)} phones, {sum(m in page_of for m in models)} with a product page")

    # پێشووتر دۆزراوەکان (بۆ ئەوەی دووبارە پەڕەکان نەخوێنرێنەوە)
    known = {}
    if IMAGES_CSV.exists():
        for row in csv.DictReader(IMAGES_CSV.open(encoding="utf-8")):
            if row.get("image_url"):
                known[row["model"]] = row["image_url"]

    print("Reading product sitemaps...")
    smap = sitemap_images()

    rows, missing = [], []
    for m in models:
        page = page_of.get(m)
        img = known.get(m) or (smap.get(norm_url(page), [None])[0] if page else None)
        rows.append({"model": m, "page_url": page or "", "image_url": img or ""})
        if page and not img:
            missing.append(rows[-1])

    if missing:
        print(f"{len(missing)} products not in sitemap; reading their pages...")
        with ThreadPoolExecutor(args.workers) as ex:
            futs = {ex.submit(og_image, r["page_url"]): r for r in missing}
            for i, f in enumerate(as_completed(futs), 1):
                futs[f]["image_url"] = f.result() or ""
                if i % 100 == 0:
                    print(f"  {i}/{len(missing)}")

    have = [r for r in rows if r["image_url"]]
    print(f"Image found for {len(have)}/{len(rows)} phones")

    # ڕەنگەکان: هەموو وێنەکانی بەرهەمەکە لە sitemap (یەکەمیان وێنە سەرەکییەکەیە)
    names = dict(zip(df["model"].astype(str), (df["brand"].fillna("").astype(str) + " " + df["model"].astype(str))))
    gallery = []
    if not args.no_gallery:
        for r in have:
            urls = [r["image_url"]] + (smap.get(norm_url(r["page_url"]), []) if r["page_url"] else [])
            urls = list(dict.fromkeys(urls))[:MAX_COLORS]
            if len(urls) > 1:
                for i, u in enumerate(urls):
                    gallery.append({"model": r["model"], "idx": i, "image_url": u,
                                    "color": color_label(u, names.get(r["model"], r["model"]))})
        print(f"Colors: {len(gallery)} images for {len({g['model'] for g in gallery})} phones")

    if not args.no_download:
        LOCAL_IMG_DIR.mkdir(parents=True, exist_ok=True)
        todo, unique = {}, set()
        for r in have + gallery:
            name = image_file_name(r["image_url"])
            r["file"] = name
            unique.add(name)
            if not (LOCAL_IMG_DIR / name).exists():
                todo[name] = r["image_url"]
        print(f"{len(unique)} unique images: downloading {len(todo)}, {len(unique) - len(todo)} already saved...")
        failed = set()
        with ThreadPoolExecutor(args.workers) as ex:
            futs = {ex.submit(download, url, LOCAL_IMG_DIR / name): name for name, url in todo.items()}
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    ok = f.result()
                except Exception:  # noqa: BLE001
                    ok = False
                if not ok:
                    failed.add(futs[f])
                if i % 200 == 0:
                    print(f"  {i}/{len(todo)}")
        for r in have + gallery:
            if r.get("file") in failed:
                r["file"] = ""
        print(f"Saved: {len(todo) - len(failed)}, failed: {len(failed)}")

    if gallery:
        with GALLERY_CSV.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["model", "idx", "color", "image_url", "file"])
            w.writeheader()
            for g in gallery:
                w.writerow({k: g.get(k, "") for k in w.fieldnames})
        print(f"Wrote {GALLERY_CSV.relative_to(ROOT)}")

    IMAGES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with IMAGES_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "page_url", "image_url", "file"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in w.fieldnames})
    print(f"Wrote {IMAGES_CSV.relative_to(ROOT)}. Restart the server to show the images.")


if __name__ == "__main__":
    main()
