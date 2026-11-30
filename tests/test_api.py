"""
تاقیکردنەوەی API بە FastAPI TestClient.
ڕاکردن:  python -m pytest -q
(پێویستی بە httpx هەیە، کە لە requirements.txt دایە)
"""
import os
import tempfile

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_db.name}"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
# تاقیکردنەوە کۆنەکان وەک میوان کار دەکەن؛ test_login_wall خۆی REQUIRE_LOGIN چالاک دەکات
os.environ["REQUIRE_LOGIN"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def register(client, email, name="Test User", password="password123"):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def a55(client):
    pid = client.get("/api/phones/search", params={"q": "a55"}).json()["results"][0]["id"]
    phone = client.get(f"/api/phones/{pid}").json()
    v = phone["variants"][0]
    return phone, {**phone["specs"], "ram_gb": v["ram_gb"], "storage_gb": v["storage_gb"]}


def test_health(client):
    assert client.get("/api/health").json()["model_loaded"] is True


def test_frontend_code_is_revalidated(client):
    """JS/HTML: وێبگەڕ هەمیشە دەپرسێت (no-cache)، بۆ ئەوەی دوای نوێکردنەوە JS ی کۆن و نوێ تێکەڵ نەبن."""
    for path in ("/", "/js/app.js", "/css/styles.css"):
        r = client.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache", path
    etag = client.get("/js/app.js").headers["etag"]
    assert client.get("/js/app.js", headers={"If-None-Match": etag}).status_code == 304
    img = client.app.state.predictor.catalog.phones[0]["image"]
    if img and img.startswith("/img/"):
        assert "max-age" in client.get(img).headers["cache-control"]  # وێنەکان کاش دەکرێن


def test_stale_browser_cache_cleared_once(client):
    """وێبگەڕی کۆن: یەکجار Clear-Site-Data (بە کوکی)، پاشان نا."""
    client.cookies.clear()
    first = client.get("/api/config")
    assert first.headers.get("clear-site-data") == '"cache"'
    assert client.get("/api/config").headers.get("clear-site-data") is None


def test_config_has_iqd_rate(client):
    """نرخی دینار بۆ دوگمەی $ / IQD (IQD_PER_USD)."""
    assert client.get("/api/config").json()["iqd_per_usd"] > 100


def test_frontend_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "PriceAI" in r.text


def test_features_schema(client):
    data = client.get("/api/features").json()
    names = [f["name"] for f in data["features"]]
    assert "ram_gb" in names and "brand" in names


def test_first_user_is_admin_and_second_is_not(client):
    first = register(client, "admin@example.com")
    second = register(client, "user@example.com")
    assert first["user"]["role"] == "admin"
    assert second["user"]["role"] == "user"


def test_duplicate_email(client):
    r = client.post("/api/auth/register", json={"name": "X Y", "email": "user@example.com",
                                                "password": "password123"})
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "email_taken"


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "user@example.com", "password": "nope-nope"})
    assert r.status_code == 401


def test_guest_prediction_is_not_saved(client):
    phone, feats = a55(client)
    r = client.post("/api/predict", json={"features": feats, "phone_id": phone["id"], "asked_price": 999})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["prediction_id"] is None
    assert body["low"] < body["price"] < body["high"]
    assert body["verdict"]["status"] in ("cheap", "fair", "expensive")
    assert len(body["explanation"]["items"]) > 0


def test_invalid_feature(client):
    phone, feats = a55(client)
    feats["ram_gb"] = 5000
    r = client.post("/api/predict", json={"features": feats, "phone_id": phone["id"]})
    assert r.status_code == 422
    assert r.json()["detail"]["field"] == "ram_gb"


def test_prediction_requires_real_phone(client):
    """پێشبینی تەنها بۆ مۆبایلێکی ناو کاتالۆگ: بەبێ phone_id یان بە phone_id ی ساختە ڕەت دەکرێتەوە."""
    phone, feats = a55(client)
    r = client.post("/api/predict", json={"features": {"brand": "Vivo", "ram_gb": 6, "storage_gb": 128}})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "phone_required"
    r = client.post("/api/predict", json={"features": feats, "phone_id": "no-such-phone"})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "phone_not_found"
    r = client.post("/api/compare", json={"items": [{"features": feats, "phone_id": phone["id"]},
                                                    {"features": feats}]})
    assert r.status_code == 422 and r.json()["detail"]["index"] == 1


def test_catalog_has_only_market_phones(client):
    """تابلێت و براندی دەرەوەی بازاڕی عێراق نییە."""
    brands = client.get("/api/phones/brands").json()["brands"]
    for b in ("Razer", "Thuraya", "Symphony", "Walton", "Helio", "Lava"):
        assert b not in brands, b
    assert brands[0] in ("Vivo", "Xiaomi", "Oppo", "Samsung", "Realme", "Honor")  # زۆرترین مۆبایل
    for q in ("ipad", "galaxy tab", "xiaomi pad"):
        names = [r["name"].lower() for r in client.get("/api/phones/search", params={"q": q}).json()["results"]]
        assert not any(("ipad" in n) or (" tab " in f"{n} ") or (" pad " in f"{n} ") for n in names), (q, names)


def test_browse_all_phones(client):
    """لیستی هەموو مۆبایلەکان (پەڕەی پێشبینی): لاپەڕە، گەڕان، فلتەر و ڕیزکردن."""
    r = client.get("/api/phones", params={"limit": 24}).json()
    assert r["total"] > 1000 and len(r["items"]) == 24
    item = r["items"][0]
    for k in ("id", "name", "brand", "image", "price_min", "price_max", "ram", "storage", "release_year"):
        assert k in item, k
    years = [i["release_year"] for i in r["items"]]
    assert years == sorted(years, reverse=True)  # ڕیزکردنی بنەڕەت: نوێترین
    assert sum(b["count"] for b in r["brands"]) == r["total"]

    page2 = client.get("/api/phones", params={"limit": 24, "offset": 24}).json()["items"]
    assert not {i["id"] for i in page2} & {i["id"] for i in r["items"]}

    found = client.get("/api/phones", params={"q": "galaxy a55"}).json()["items"]
    assert found and found[0]["name"] == "Samsung Galaxy A55"

    apple = client.get("/api/phones", params={"brand": "Apple", "sort": "price_asc", "limit": 96}).json()
    assert apple["items"] and all(i["brand"] == "Apple" for i in apple["items"])
    prices = [i["price_min"] for i in apple["items"]]
    assert prices == sorted(prices)
    # ژمارەی براندەکان فلتەری براند لەبەرچاو ناگرێت (بۆ ئەوەی بتوانرێت براندێکی تر هەڵبژێردرێت)
    assert len(apple["brands"]) > 5

    cheap = client.get("/api/phones", params={"max_price": 150, "five_g": True}).json()["items"]
    assert all(i["price_min"] <= 150 and i["has_5g"] == 1 for i in cheap)
    assert client.get("/api/phones", params={"sort": "bogus"}).status_code == 422

    # ڕیزکردنی هەڕەمەکی (کارتی پەڕەی سەرەکی): فلتەری ساڵ ڕەچاو دەکرێت و هەر جارێک ڕیزی جیاوازە
    picks = [client.get("/api/phones", params={"sort": "random", "year": 2025, "limit": 6}).json()
             for _ in range(3)]
    assert all(len(p["items"]) == 6 for p in picks)
    assert all(i["release_year"] >= 2025 for p in picks for i in p["items"])
    assert len({tuple(i["id"] for i in p["items"]) for p in picks}) > 1


def test_deals_match_prediction(client):
    """نیشانەی مامەڵە لە لیستەکەدا هەمان نرخی AI ی پەڕەی پێشبینییە."""
    r = client.get("/api/phones", params={"sort": "deal", "limit": 10}).json()
    pcts = [i["deal"]["pct"] for i in r["items"]]
    assert pcts == sorted(pcts) and pcts[0] < -10
    assert all(i["deal"]["reliable"] for i in r["items"])  # هەڵەی داتا لە سەرەوە نییە
    good = client.get("/api/phones", params={"deals": True, "limit": 96}).json()
    assert good["total"] > 100 and all(i["deal"]["pct"] <= -10 for i in good["items"])
    for item in r["items"][:3]:
        d = item["deal"]
        phone = client.get(f"/api/phones/{item['id']}").json()
        res = client.post("/api/predict", json={
            "features": {**phone["specs"], "ram_gb": d["ram_gb"], "storage_gb": d["storage_gb"]},
            "phone_id": item["id"], "asked_price": d["market"], "explain": False, "similar": False}).json()
        assert res["price"] == d["ai"]
        assert res["verdict"]["status"] == d["status"]


def test_phone_colors(client):
    """ڕەنگەکانی مۆبایل (data/phone_gallery.csv) و ناوی ڕەنگ لە ناوی فایلەکەوە."""
    import sys
    sys.path.insert(0, "scripts")
    from fetch_phone_images import color_label
    assert color_label("https://x/Asus-Zenfone-8-Flip-ZS672KS-Glacier-Silver.jpg", "Asus Zenfone 8 Flip") == "Glacier Silver"
    assert color_label("https://x/Vivo-Y74s-5G-Blue.jpg", "Vivo Y74s") == "Blue"
    assert color_label("https://x/Samsung-Galaxy-S24-Plus-Onyx-Black.jpg", "Samsung Galaxy S24+") == "Onyx Black"
    predictor = client.app.state.predictor
    with_colors = [p for p in predictor.catalog.phones if p["gallery"]]
    if not with_colors:
        pytest.skip("data/phone_gallery.csv نییە")
    p = client.get(f"/api/phones/{with_colors[0]['id']}").json()
    assert len(p["gallery"]) >= 2 and all(g["image"] for g in p["gallery"])
    assert "gallery" not in client.get("/api/phones", params={"limit": 1}).json()["items"][0]  # لیستەکە سووک دەمێنێتەوە


def test_catalog_phone_outside_usual_ranges(client):
    """مۆبایلی ناو کاتالۆگ کە تایبەتمەندییەکی لە دەرەوەی سنووری ئاساییە (پاتری 15000mAh، کێشی 400g) پێشبینی دەکرێت."""
    from backend.ml import features as F
    predictor = client.app.state.predictor
    limits = {f["name"]: (f["min"], f["max"]) for f in F.FEATURES if f["kind"] == "numeric"}
    odd = [p for p in predictor.catalog.phones
           if any(p["specs"].get(k) is not None and not lo <= p["specs"][k] <= hi for k, (lo, hi) in limits.items())]
    assert odd
    for p in odd[:5]:
        c = next(c for c in p["configs"] if c.get("price_usd"))
        r = client.post("/api/predict", json={"features": {**p["specs"], "ram_gb": c["ram_gb"], "storage_gb": c["storage_gb"]},
                                              "phone_id": p["id"], "explain": False, "similar": False})
        assert r.status_code == 200, (p["name"], r.text)


def test_history_flow(client):
    token = client.post("/api/auth/login", json={"email": "user@example.com",
                                                 "password": "password123"}).json()["token"]
    phone, feats = a55(client)
    r = client.post("/api/predict", json={"features": feats, "phone_id": phone["id"],
                                          "phone_name": phone["name"]}, headers=auth(token))
    pid = r.json()["prediction_id"]
    assert pid
    hist = client.get("/api/history", headers=auth(token)).json()
    assert hist["total"] == 1 and hist["items"][0]["phone_name"] == phone["name"]
    assert hist["items"][0]["image"] == phone["image"]  # وێنەی مۆبایل لە مێژوودا
    assert client.get(f"/api/history/{pid}", headers=auth(token)).json()["image"] == phone["image"]
    assert client.get("/api/history", params={"q": "zzz"}, headers=auth(token)).json()["total"] == 0
    dash = client.get("/api/dashboard", headers=auth(token)).json()
    assert dash["total"] == 1 and dash["admin"] is None
    assert dash["recent"][0]["image"] == phone["image"]
    assert client.delete(f"/api/history/{pid}", headers=auth(token)).json()["ok"]
    assert client.get("/api/history", headers=auth(token)).json()["total"] == 0


def test_history_requires_login(client):
    assert client.get("/api/history").status_code == 401


def test_admin_endpoints(client):
    admin = client.post("/api/auth/login", json={"email": "admin@example.com",
                                                 "password": "password123"}).json()["token"]
    user = client.post("/api/auth/login", json={"email": "user@example.com",
                                                "password": "password123"}).json()["token"]
    assert client.get("/api/admin/users", headers=auth(user)).status_code == 403
    users = client.get("/api/admin/users", headers=auth(admin)).json()["items"]
    target = next(u for u in users if u["email"] == "user@example.com")
    r = client.patch(f"/api/admin/users/{target['id']}", json={"is_active": False}, headers=auth(admin))
    assert r.json()["is_active"] is False
    assert client.get("/api/auth/me", headers=auth(user)).status_code == 403
    me = next(u for u in users if u["email"] == "admin@example.com")
    assert client.delete(f"/api/admin/users/{me['id']}", headers=auth(admin)).status_code == 400


def test_admin_sets_dollar_rate(client):
    """Admin نرخی دۆلار بە دینار دەگۆڕێت (ڕۆژانە)؛ هەمووان لە /api/config دەیبینن."""
    admin = client.post("/api/auth/login", json={"email": "admin@example.com",
                                                 "password": "password123"}).json()["token"]
    user = register(client, "rate@example.com")["token"]
    assert client.put("/api/admin/iqd-rate", json={"iqd_per_usd": 1600}, headers=auth(user)).status_code == 403
    assert client.put("/api/admin/iqd-rate", json={"iqd_per_usd": 1600}).status_code == 401
    # هەڵەی باو: نرخی 100 دۆلار (166750) لە جیاتی 1 دۆلار
    assert client.put("/api/admin/iqd-rate", json={"iqd_per_usd": 166750}, headers=auth(admin)).status_code == 422
    r = client.put("/api/admin/iqd-rate", json={"iqd_per_usd": 1667.5}, headers=auth(admin)).json()
    assert r["iqd_per_usd"] == 1667.5 and r["updated_by"] and r["updated_at"]
    cfg = client.get("/api/config").json()
    assert cfg["iqd_per_usd"] == 1667.5 and cfg["iqd_updated_at"]
    client.put("/api/admin/iqd-rate", json={"iqd_per_usd": 1670}, headers=auth(admin))  # نوێکردنەوەی دووەم
    assert client.get("/api/config").json()["iqd_per_usd"] == 1670


def test_compare(client):
    phone, feats = a55(client)
    pid2 = client.get("/api/phones/search", params={"q": "iphone 17 pro"}).json()["results"][0]["id"]
    phone2 = client.get(f"/api/phones/{pid2}").json()
    c2 = phone2["configs"][0]
    feats2 = {**phone2["specs"], "ram_gb": c2["ram_gb"], "storage_gb": c2["storage_gb"]}
    r = client.post("/api/compare", json={"items": [
        {"features": feats, "phone_id": phone["id"], "phone_name": "A", "asked_price": 300},
        {"features": feats2, "phone_id": pid2, "phone_name": "B", "asked_price": 300},
    ]})
    assert r.status_code == 200, r.text
    assert len(r.json()["items"]) == 2


def test_model_info(client):
    info = client.get("/api/model").json()
    assert info["best_model"] and info["results"]


# ---------- چوونەژوورەوەی پێویست (REQUIRE_LOGIN) ----------
@pytest.fixture
def login_required(monkeypatch):
    from backend.config import settings
    monkeypatch.setattr(settings, "REQUIRE_LOGIN", True)


def test_login_wall_blocks_guests(client, login_required):
    assert client.get("/api/config").json()["require_login"] is True
    assert "ar" in client.get("/api/config").json()["languages"]
    for method, url in [("get", "/api/features"), ("get", "/api/phones/search?q=a55"), ("get", "/api/phones"),
                        ("get", "/api/model"), ("post", "/api/predict"), ("post", "/api/compare")]:
        r = getattr(client, method)(url, **({"json": {"features": {}}} if method == "post" else {}))
        assert r.status_code == 401, (url, r.status_code)
        assert r.json()["detail"]["code"] == "auth_required"
    # تەندروستی و چوونەژوورەوە هەمیشە کراوەن
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x"}).status_code == 401


def test_login_wall_allows_users(client, login_required):
    token = register(client, "wall@example.com")["token"]
    assert client.get("/api/phones/search", params={"q": "a55"}, headers=auth(token)).status_code == 200
    assert client.get("/api/features", headers=auth(token)).status_code == 200
    # token ی هەڵە = میوان
    assert client.get("/api/features", headers=auth("not-a-real-token")).status_code == 401


def test_create_admin_script(client, monkeypatch):
    """scripts/create_admin.py: هەژماری Admin بە Gmail دروست دەکات، و هەژماری هەبوو دەکات بە Admin."""
    import importlib.util
    import sys
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "create_admin", Path(__file__).resolve().parents[1] / "scripts" / "create_admin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod.getpass, "getpass", lambda prompt="": "gmail-pass-123")

    monkeypatch.setattr(sys, "argv", ["create_admin.py", "Owner.Test@Gmail.com", "--name", "Owner"])
    mod.main()
    r = client.post("/api/auth/login", json={"email": "owner.test@gmail.com", "password": "gmail-pass-123"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"

    # هەژماری ئاسایی هەبوو → دەکرێت بە Admin و وشەی نهێنی دەگۆڕدرێت
    register(client, "promote@gmail.com", password="old-password-1")
    monkeypatch.setattr(sys, "argv", ["create_admin.py", "promote@gmail.com"])
    mod.main()
    assert client.post("/api/auth/login", json={"email": "promote@gmail.com",
                                                "password": "old-password-1"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "promote@gmail.com", "password": "gmail-pass-123"})
    assert r.json()["user"]["role"] == "admin"

    # ئیمەیڵی هەڵە ڕەت دەکرێتەوە
    monkeypatch.setattr(sys, "argv", ["create_admin.py", "not-an-email"])
    with pytest.raises(SystemExit):
        mod.main()
