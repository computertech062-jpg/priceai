"""
کاتالۆگی مۆبایلەکان: گەڕان بە ناو (پڕکردنەوەی خۆکار)، لیستی هەموو مۆبایلەکان (بە وێنە)
و دۆزینەوەی مۆبایلی هاوشێوە.
"""
import csv
import difflib
import math
import random
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as F

# تایبەتمەندییەکان کە لە نێوان جۆرەکانی (variants) یەک مۆدێلدا دەگۆڕێن
VARIANT_FIELDS = ["ram_gb", "storage_gb"]

# وێنەکان (بڕوانە scripts/fetch_phone_images.py)
ROOT = Path(__file__).resolve().parents[2]
IMAGES_CSV = ROOT / "data" / "phone_images.csv"
GALLERY_CSV = ROOT / "data" / "phone_gallery.csv"  # ڕەنگەکانی هەر مۆبایلێک (هەمان سکریپت)
LOCAL_IMG_DIR = ROOT / "frontend" / "img" / "phones"
LOCAL_IMG_URL = "/img/phones/"

SORTS = ("relevance", "newest", "price_asc", "price_desc", "name", "deal")
# «نرخی باش»: نرخی بازاڕ لانیکەم 10% لە خوار نرخی AI ـەوەیە (بڕوانە Predictor._compute_deals)
GOOD_DEAL_PCT = -10.0


def _deal(p):
    """بەراوردی نرخی AI و بازاڕ، تەنها ئەگەر باوەڕپێکراو بێت."""
    d = p.get("deal")
    return d if d and d.get("reliable", True) else None


def image_file_name(url):
    """ناوی فایلی ناوخۆیی بۆ وێنەیەک: .../uploads/2026/08/Helio-62.webp ← 2026-08-helio-62.webp"""
    m = re.search(r"/uploads/(\d{4})/(\d{2})/([^/?#]+)$", url)
    stem = (f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else url.rsplit("/", 1)[-1]).rsplit(".", 1)[0]
    return f"{slugify(stem)[:120] or 'phone'}.webp"


def load_images(path=IMAGES_CSV, local_dir=LOCAL_IMG_DIR):
    """{model: image_url} — وێنەی ناوخۆیی ئەگەر داونالۆد کرابێت، ئەگەرنا لینکی سەرچاوەکە."""
    path = Path(path)
    if not path.exists():
        return {}
    out = {}
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("file") or "").strip()
            if name and (Path(local_dir) / name).exists():
                out[row["model"]] = LOCAL_IMG_URL + name
            elif (row.get("image_url") or "").startswith("https://"):
                out[row["model"]] = row["image_url"].strip()
    return out


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text)).lower()
    text = text.replace("+", " plus ")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-")


def _clean(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        if math.isnan(v):
            return None
        return int(v) if float(v).is_integer() else round(float(v), 2)
    return v


def load_gallery(path=GALLERY_CSV, local_dir=LOCAL_IMG_DIR):
    """{model: [{image, color}, ...]} — ڕەنگە جیاوازەکانی هەر مۆبایلێک (تەنها ئەگەر 2 یان زیاتر بن)."""
    path = Path(path)
    if not path.exists():
        return {}
    out = {}
    with path.open(encoding="utf-8") as f:
        for row in sorted(csv.DictReader(f), key=lambda r: (r["model"], int(r.get("idx") or 0))):
            name = (row.get("file") or "").strip()
            if name and (Path(local_dir) / name).exists():
                img = LOCAL_IMG_URL + name
            elif (row.get("image_url") or "").startswith("https://"):
                img = row["image_url"].strip()
            else:
                continue
            out.setdefault(row["model"], []).append({"image": img, "color": (row.get("color") or "").strip()})
    return {m: g for m, g in out.items() if len(g) > 1}


class Catalog:
    def __init__(self, df, images=None, gallery=None):
        self.phones = []
        self.by_id = {}
        images = load_images() if images is None else images
        gallery = load_gallery() if gallery is None else gallery
        df = df.copy()
        df["_name"] = (df["brand"].fillna("") + " " + df["model"]).str.strip()
        seen = {}
        for (brand, model), g in df.groupby(["brand", "model"], sort=False, dropna=False):
            name = model if str(model).lower().startswith(str(brand).lower()) else f"{brand} {model}"
            pid = slugify(name) or "phone"
            seen[pid] = seen.get(pid, 0) + 1
            if seen[pid] > 1:
                pid = f"{pid}-{seen[pid]}"
            first = g.iloc[0]
            specs = {c: _clean(first[c]) for c in F.ALL if c not in VARIANT_FIELDS}
            variants = []
            for _, r in g.sort_values(VARIANT_FIELDS).iterrows():
                v = {"ram_gb": _clean(r["ram_gb"]), "storage_gb": _clean(r["storage_gb"]),
                     "price_usd": _clean(r[F.TARGET])}
                # نرخی بازاڕ: سەرچاوە و بەروار (ئەگەر لە داتاکەدا هەبن)
                for extra in ("source", "price_date", "n_sources"):
                    if extra in r.index:
                        v[extra] = _clean(r[extra])
                variants.append(v)
            prices = [v["price_usd"] for v in variants if v["price_usd"]]
            phone = {
                "id": pid, "name": name, "brand": _clean(brand), "model": model,
                "chipset": first.get("chipset", "") or "", "specs": specs, "variants": variants,
                "configs": self._configs(first, variants),
                "image": images.get(str(model)),
                "gallery": gallery.get(str(model), []),
                "price_min": min(prices) if prices else None, "price_max": max(prices) if prices else None,
                "_norm": normalize(name), "_compact": normalize(name).replace(" ", ""),
                "_tokens": normalize(name).split(),
            }
            self.phones.append(phone)
            self.by_id[pid] = phone

        # بۆ دۆزینەوەی هاوشێوە: هەر variant ێک ڕیزێکە
        rows = []
        for p in self.phones:
            for v in p["variants"]:
                rows.append({**p["specs"], **{k: v[k] for k in VARIANT_FIELDS}, "id": p["id"],
                             "price_usd": v["price_usd"]})
        self._rows = pd.DataFrame(rows)
        self._vec, self._center, self._scale = self._vectors(self._rows, fit=True)

    @staticmethod
    def _configs(row, variants):
        """
        ئەو جۆرانەی (RAM + بیرگە) ئەم مۆبایلە بەڕاستی پێیان دێت.
        هەر یەکێک: {ram_gb, storage_gb, verified, price_usd?, source?, ...}
          verified=False واتە خەمڵێنراوە (بڕوانە scripts/convert_mobiledokan.configs).
        ئەگەر ستوونی configs نەبوو (داتای نموونەیی)، تەنها جۆرە نرخدارەکان.
        """
        found = {}

        def add(text, verified):
            if not isinstance(text, str):
                return
            for part in text.split("|"):
                try:
                    ram, sto = (float(x) for x in part.split("x"))
                except ValueError:
                    continue
                found.setdefault((_clean(ram), _clean(sto)), verified)

        add(row.get("configs"), True)
        add(row.get("configs_guess"), False)
        priced = {(v["ram_gb"], v["storage_gb"]): v for v in variants}
        for key in priced:
            found[key] = True
        out = []
        for (ram, sto), verified in sorted(found.items()):
            c = {"ram_gb": ram, "storage_gb": sto, "verified": verified}
            if (ram, sto) in priced:
                c.update({k: v for k, v in priced[(ram, sto)].items() if k not in c})
            out.append(c)
        return out

    def config_allowed(self, pid, ram, storage):
        p = self.by_id.get(pid)
        if not p:
            return False
        return any(float(c["ram_gb"]) == float(ram) and float(c["storage_gb"]) == float(storage)
                   for c in p["configs"])

    # ---------- گەڕان ----------
    @staticmethod
    def _score(p, cq, qt, floor=0.0):
        comp = p["_compact"]
        if comp == cq:
            return 100
        if comp.endswith(cq) or comp.startswith(cq):
            return 92
        if cq in comp:
            return 85
        if all(any(t.startswith(x) or x in t for t in p["_tokens"]) for x in qt):
            return 78
        # گەڕانی نەرم (هەڵەی ڕێنووس). quick_ratio سنووری سەرەوەیە: ئەگەر ئەویش بەس نەبێت، ratio ی گران ناژمێردرێت
        best = 0.0
        for t in (comp, *p["_tokens"]):
            sm = difflib.SequenceMatcher(None, cq, t)
            bar = max(best, floor) / 70
            if sm.real_quick_ratio() < bar or sm.quick_ratio() < bar:
                continue
            best = max(best, sm.ratio() * 70)
        return best

    def _matches(self, q, phones, min_score=45):
        """[(score, phone)] بە ڕیزبەندیی گونجاوی. کورتترین ناو لە پێشەوە (Galaxy A55 پێش Galaxy A55 Pro)."""
        nq = normalize(q)
        if not nq:
            return []
        cq, qt = nq.replace(" ", ""), nq.split()
        scored = [(s, p) for p in phones if (s := self._score(p, cq, qt, min_score)) >= min_score]
        scored.sort(key=lambda t: (t[0], -len(t[1]["_compact"])), reverse=True)
        return scored

    def search(self, q, limit=8):
        return [self.public(p, brief=True) for _, p in self._matches(q, self.phones)[:limit]]

    def browse(self, q="", brand=None, min_price=None, max_price=None, year=None, five_g=None,
               deals=False, sort="relevance", offset=0, limit=24):
        """
        لیستی هەموو مۆبایلەکان بۆ پەڕەی پێشبینی (بە وێنە): گەڕان + فلتەر + ڕیزکردن + لاپەڕە.
        ژمارەی هەر براندێک بە پێی فلتەرەکانی تر دەژمێردرێت (بۆ دوگمەکانی براند).
        """
        phones = self.phones
        if q and q.strip():
            # لە کاتی گەڕاندا مۆبایلی زۆر دوور پیشان نادرێت (لیستەکە گەورەیە، نەک 8 پێشنیار)
            scored = self._matches(q, phones, min_score=60)
            if not scored:
                scored = self._matches(q, phones)[:24]
            phones = [p for _, p in scored]

        def keep(p, skip_brand=False):
            if brand and not skip_brand and p["brand"] != brand:
                return False
            lo, hi = p["price_min"], p["price_max"]
            if min_price is not None and (hi is None or hi < min_price):
                return False
            if max_price is not None and (lo is None or lo > max_price):
                return False
            if year is not None and (p["specs"].get("release_year") or 0) < year:
                return False
            if five_g is not None and int(p["specs"].get("has_5g") or 0) != int(five_g):
                return False
            if deals and not (_deal(p) and p["deal"]["pct"] <= GOOD_DEAL_PCT):
                return False
            return True

        counts = {}
        for p in phones:
            if p["brand"] and keep(p, skip_brand=True):
                counts[p["brand"]] = counts.get(p["brand"], 0) + 1
        items = [p for p in phones if keep(p)]

        if sort == "relevance" and not (q and q.strip()):
            sort = "newest"
        if sort == "newest":
            items.sort(key=lambda p: (-(p["specs"].get("release_year") or 0), -(p["price_max"] or 0)))
        elif sort == "price_asc":
            items.sort(key=lambda p: (p["price_min"] is None, p["price_min"] or 0))
        elif sort == "price_desc":
            items.sort(key=lambda p: (p["price_max"] is None, -(p["price_max"] or 0)))
        elif sort == "name":
            items.sort(key=lambda p: p["_norm"])
        elif sort == "deal":  # زۆرترین داشکان بەرامبەر نرخی AI لە سەرەوە (مۆبایلی بێ زانیاری لە کۆتایی)
            items.sort(key=lambda p: (not _deal(p), p["deal"]["pct"] if _deal(p) else 0))
        elif sort == "random":  # بۆ کارتی پەڕەی سەرەکی: هەر داواکارییەک مۆبایلی جیاواز
            random.shuffle(items)

        return {
            "total": len(items), "offset": offset, "limit": limit, "sort": sort,
            "items": [self.card(p) for p in items[offset:offset + limit]],
            "brands": [{"name": b, "count": n} for b, n in sorted(counts.items(), key=lambda t: (-t[1], t[0]))],
        }

    @staticmethod
    def card(p):
        """زانیاریی کورت بۆ کارتی مۆبایل لە لیستەکەدا."""
        s = p["specs"]
        cs = p["configs"] or p["variants"]
        return {
            "id": p["id"], "name": p["name"], "brand": p["brand"], "chipset": p["chipset"],
            "image": p["image"], "release_year": s.get("release_year"),
            "price_min": p["price_min"], "price_max": p["price_max"],
            "ram": sorted({c["ram_gb"] for c in cs if c.get("ram_gb")}),
            "storage": sorted({c["storage_gb"] for c in cs if c.get("storage_gb")}),
            "n_configs": len(cs),
            "main_camera_mp": s.get("main_camera_mp"), "battery_mah": s.get("battery_mah"),
            "screen_inch": s.get("screen_inch"), "has_5g": s.get("has_5g"),
            "deal": p.get("deal"),
        }

    def get(self, pid):
        p = self.by_id.get(pid)
        return self.public(p) if p else None

    def brands(self):
        """براندەکان بە پێی ژمارەی مۆبایلەکانیان (زۆرترین لە سەرەوە)."""
        counts = {}
        for p in self.phones:
            if p["brand"]:
                counts[p["brand"]] = counts.get(p["brand"], 0) + 1
        return sorted(counts, key=lambda b: (-counts[b], b))

    @staticmethod
    def public(p, brief=False):
        out = {"id": p["id"], "name": p["name"], "brand": p["brand"], "chipset": p["chipset"],
               "release_year": p["specs"].get("release_year"), "image": p["image"],
               "variants": p["variants"], "configs": p["configs"]}
        if not brief:
            out["specs"] = p["specs"]
            out["gallery"] = p["gallery"]  # ڕەنگەکان (بۆ پەڕەی مۆبایلەکە)
        return out

    # ---------- هاوشێوە ----------
    def _vectors(self, frame, fit=False):
        cols = [c for c in F.NUMERIC] + F.BINARY
        m = frame.reindex(columns=cols).apply(pd.to_numeric, errors="coerce").astype(float)
        for c in ("ram_gb", "storage_gb", "main_camera_mp", "battery_mah"):
            m[c] = np.log2(m[c].clip(lower=1))
        m["oled"] = (frame.get("display_type") == "OLED").astype(float)
        if fit:
            center = m.median()
            scale = m.std().replace(0, 1).fillna(1)
        else:
            center, scale = self._center, self._scale
        v = ((m - center) / scale).fillna(0.0)
        v["chipset_tier"] *= 2.0  # پرۆسێسەر گرنگترە
        return v.to_numpy(), center, scale

    def similar(self, features, predicted_price, exclude_id=None, k=4):
        if self._rows.empty:
            return []
        vec, _, _ = self._vectors(pd.DataFrame([features]))
        d = np.sqrt(((self._vec - vec) ** 2).sum(axis=1))
        price_gap = np.abs(np.log(self._rows["price_usd"].astype(float).to_numpy()) - math.log(max(predicted_price, 1)))
        score = d + 3.0 * price_gap
        order = np.argsort(score)
        out, used = [], set()
        for i in order:
            r = self._rows.iloc[i]
            if r["id"] == exclude_id or r["id"] in used:
                continue
            used.add(r["id"])
            p = self.by_id[r["id"]]
            out.append({"id": p["id"], "name": p["name"], "brand": p["brand"], "image": p["image"],
                        "ram_gb": _clean(r["ram_gb"]), "storage_gb": _clean(r["storage_gb"]),
                        "price_usd": _clean(r["price_usd"])})
            if len(out) >= k:
                break
        return out
