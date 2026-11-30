// پەڕەی سەرەکی
import { api } from "../api.js";
import { ensureModelInfo, ensureSchema, featureLabel, href, navigate } from "../app.js";
import { bindCardTransitions, bindImageFallback, catalogCard, openWithTransition, phoneStage, skeletonCards, storageLabel } from "../components/phoneCard.js";
import { phoneSearch } from "../components/phoneSearch.js";
import { icons } from "../icons.js";
import { isRtl, t } from "../i18n.js";
import { arrow, countUp, esc, money, num, sampleBanner } from "../ui.js";

const POPULAR = ["iPhone 17 Pro", "Galaxy S25", "Redmi Note 15", "Pixel 10"];

export async function render(el) {
  el.innerHTML = `
    <div id="home-banner" class="container" style="padding-top:16px"></div>
    <section class="container hero">
      <div class="hero-copy">
        <span class="pill"><span class="dot"></span>${esc(t("home.pill"))}</span>
        <h1>${esc(t("home.title1"))} <em>${esc(t("home.title2"))}</em></h1>
        <p class="hero-lead">${esc(t("home.lead"))}</p>
        <div id="home-search" style="max-width:600px"></div>
        <div class="row wrap gap-8" style="font-size:13px">
          <span class="faint">${esc(t("home.popular"))}</span>
          ${POPULAR.map((q) => `<button type="button" class="chip" data-q="${esc(q)}" style="border:0;cursor:pointer">${esc(q)}</button>`).join("")}
        </div>
      </div>
      <div class="hero-visual">${previewCard()}</div>
    </section>

    <section class="brands-strip" aria-label="${esc(t("home.brandsLabel"))}">
      <div class="container">
        <span class="faint" style="font-size:14px">${esc(t("home.brands"))}</span>
        <div class="brands-list ltr" id="brands"></div>
      </div>
    </section>

    <section class="section container home-rail" aria-labelledby="rail-title">
      <div class="rail-head">
        <div class="stack gap-12" style="max-width:640px">
          <span class="section-label">${esc(t("home.railLabel"))}</span>
          <h2 id="rail-title">${esc(t("home.railTitle"))}</h2>
          <p class="muted" id="rail-sub" style="font-size:16px"></p>
        </div>
        <div class="row wrap gap-10">
          <div class="seg" role="group" aria-label="${esc(t("cat.sort"))}">
            <button type="button" data-tab="new" aria-pressed="true">${esc(t("cat.sort.newest"))}</button>
            <button type="button" data-tab="deals" aria-pressed="false">${esc(t("cat.sort.deal"))}</button>
          </div>
          <button type="button" class="icon-btn rail-btn rail-prev" data-dir="-1" aria-label="${esc(t("home.prev"))}">${icons.arrow}</button>
          <button type="button" class="icon-btn rail-btn" data-dir="1" aria-label="${esc(t("home.next"))}">${icons.arrow}</button>
        </div>
      </div>
      <div class="rail" id="rail">${skeletonCards(6)}</div>
      <a class="btn btn-ghost" id="rail-all" href="#/predict" style="align-self:center">${esc(t("home.viewAll"))} ${arrow()}</a>
    </section>

    <section class="section container">
      <div class="stack gap-12" style="max-width:640px;margin-bottom:44px">
        <span class="section-label">${esc(t("home.howLabel"))}</span>
        <h2>${esc(t("home.howTitle"))}</h2>
      </div>
      <div class="grid-cards" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr))">
        ${[1, 2, 3].map((i) => `
          <div class="card feature-card">
            <span class="step-num">0${i}</span>
            <h3 style="font-size:20px;font-weight:800">${esc(t(`home.step${i}`))}</h3>
            <p class="muted">${esc(t(`home.step${i}Body`))}</p>
          </div>`).join("")}
      </div>
    </section>

    <section class="section section-soft">
      <div class="container">
        <div class="stack gap-12" style="max-width:640px;margin-bottom:44px">
          <span class="section-label">${esc(t("home.featLabel"))}</span>
          <h2>${esc(t("home.featTitle"))}</h2>
        </div>
        <div class="grid-cards" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">
          ${[
            ["wand", "accent", "autofill"], ["scale", "orange", "verdict"], ["sliders", "mint", "whatif"],
            ["chart", "blue", "explain"], ["compare", "accent", "compare"], ["layers", "blue", "similar"],
          ].map(([ic, c, k]) => `
            <div class="card feature-card">
              <span class="feature-ico ico-${c}">${icons[ic]}</span>
              <h3 style="font-size:19px;font-weight:800">${esc(t(`home.f.${k}`))}</h3>
              <p class="muted">${esc(t(`home.f.${k}Body`))}</p>
            </div>`).join("")}
        </div>
      </div>
    </section>

    <section class="section container">
      <div class="split" style="align-items:center;gap:48px">
        <div class="side stack gap-16">
          <span class="section-label">${esc(t("home.trustLabel"))}</span>
          <h2>${esc(t("home.trustTitle"))}</h2>
          <p class="muted" style="font-size:17px">${esc(t("home.trustBody"))}</p>
          <a href="#/model" class="row gap-8" style="font-weight:800">${esc(t("home.trustLink"))} ${arrow()}</a>
        </div>
        <div class="main grid-cards" id="home-metrics" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
          ${[1, 2, 3, 4].map(() => `<div class="card"><div class="skeleton" style="height:60px"></div></div>`).join("")}
        </div>
      </div>
    </section>

    <section class="container" style="padding-bottom:88px">
      <div class="cta">
        <div class="stack gap-10" style="max-width:620px">
          <h2 style="font-size:clamp(26px,3vw,36px);font-weight:900">${esc(t("home.ctaTitle"))}</h2>
          <p>${esc(t("home.ctaBody"))}</p>
        </div>
        <a class="btn btn-lg" href="#/predict">${esc(t("home.ctaBtn"))}</a>
      </div>
    </section>`;

  phoneSearch(el.querySelector("#home-search"), {
    submitLabel: t("home.searchBtn"),
    onSelect: (p) => navigate("predict", { phone: p.id }),
    onSubmitText: (q) => navigate("predict", { s: q.trim() }),
  });
  el.querySelectorAll("[data-q]").forEach((b) => b.addEventListener("click", () => navigate("predict", { q: b.dataset.q })));
  bindImageFallback(el);
  setupRail(el);
  setupShowcase(el);

  api.brands().then((d) => {
    const box = el.querySelector("#brands");
    if (box) {
      box.innerHTML = d.brands.slice(0, 9).map((b) => `<a href="${esc(href("predict", { brand: b }))}" title="${esc(t("home.brandLink", { b }))}">${esc(b)}</a>`).join("");
    }
  }).catch(() => {});

  ensureModelInfo().then((m) => {
    const box = el.querySelector("#home-metrics");
    if (!box) return;
    if (m.is_sample_data) el.querySelector("#home-banner").innerHTML = sampleBanner();
    const best = m.results.find((r) => r.name === m.best_model);
    box.innerHTML = [
      ["R²", num(best.test.r2, 3)],
      ["MAE", money(best.test.mae)],
      [t("home.mPhones"), num(m.dataset.models)],
      [t("home.mCoverage"), `${num(m.interval.test_coverage * 100, 0)}%`],
    ].map(([l, v]) => `<div class="card stat"><span class="stat-label">${esc(l)}</span><span class="stat-value">${esc(v)}</span></div>`).join("");
  }).catch(() => {
    const box = el.querySelector("#home-metrics");
    if (box) box.innerHTML = `<div class="card muted">${esc(t("err.model_unavailable"))}</div>`;
  });
}

function previewCard() {
  // نموونەی سەرەتا (پێش وەڵامی API)؛ setupShowcase بە داتای ڕاستەقینە پڕی دەکاتەوە
  const rows = [["storage", 72, "up"], ["camera", 48, "up"], ["chipset", 30, "down"]];
  return `
    <div class="hp-showcase" id="hp-showcase">
      <a class="card card-raised hp-card" id="hp-card" href="#/predict">
        <div class="row between gap-12" style="margin-bottom:20px;align-items:flex-start">
          <div class="row gap-14" style="align-items:center;min-width:0">
            <div class="hp-img" id="hp-img"><div class="pc-stage skeleton"></div></div>
            <div class="stack gap-4" style="min-width:0"><span class="faint" style="font-size:13px">${esc(t("home.previewLabel"))}</span>
              <span class="num hp-name" id="hp-name">Apple iPhone 17 Pro</span></div>
          </div>
          <span class="badge badge-fair" id="hp-badge"><span class="dot"></span>${esc(t("verdict.fair"))}</span>
        </div>
        <div class="row wrap gap-8" style="margin-bottom:22px" id="hp-chips">
          ${["12 GB RAM", "256 GB", "48 MP", "3,988 mAh"].map((c) => `<span class="chip">${c}</span>`).join("")}
        </div>
        <div class="faint" style="font-size:14px">${esc(t("predict.estimated"))}</div>
        <div class="result-price" id="hp-price" style="font-size:60px;text-align:start;margin:6px 0 4px">$ ···</div>
        <div class="faint hp-market" id="hp-market">&nbsp;</div>
        <div class="range" id="hp-range" style="margin-bottom:22px"><div class="fill" style="left:30%;width:40%"></div><div class="knob" style="left:50%"></div></div>
        <div class="stack gap-12" style="border-top:1px solid var(--border);padding-top:18px">
          <strong style="font-size:14px">${esc(t("predict.why"))}</strong>
          <div class="stack gap-12" id="hp-why">
            ${rows.map(([k, w, dir]) => `
              <div class="row gap-10 hp-why-row" style="font-size:13px">
                <span class="muted hp-why-label">${esc(t(`home.prev.${k}`))}</span>
                <div class="hbar-track grow"><div class="hbar-fill" style="width:${w}%;background:var(--${dir === "up" ? "blue" : "orange"})"></div></div>
                <span class="num hp-why-val" style="color:var(--${dir === "up" ? "blue" : "orange"}-text)">${dir === "up" ? "▲" : "▼"}</span>
              </div>`).join("")}
          </div>
        </div>
      </a>
      <div class="hp-thumbs" id="hp-thumbs" role="group" aria-label="${esc(t("home.showcaseLabel"))}"></div>
    </div>`;
}

// ---------------- کاتالۆگی پەڕەی سەرەکی (ڕیزی ئاسۆیی) ----------------
const RAIL = {
  new: { query: { sort: "newest", limit: 12 }, all: {} },
  deals: { query: { sort: "deal", year: 2024, limit: 12 }, all: { sort: "deal", year: 2024 } },
};

function setupRail(el) {
  const rail = el.querySelector("#rail");
  let ctrl = null;
  let shown = [];
  bindCardTransitions(rail, (id) => shown.find((i) => i.id === id));
  async function show(tab) {
    ctrl?.abort();
    ctrl = new AbortController();
    el.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tab === tab)));
    el.querySelector("#rail-all").setAttribute("href", href("predict", RAIL[tab].all));
    rail.setAttribute("aria-busy", "true");
    try {
      const r = await api.browse(RAIL[tab].query, ctrl.signal);
      if (!rail.isConnected) return;
      shown = r.items;
      rail.innerHTML = r.items.map(catalogCard).join("");
      rail.scrollLeft = 0;
      if (tab === "new") el.querySelector("#rail-sub").textContent = t("home.railSub", { n: num(r.total) });
    } catch (e) {
      if (e.name !== "AbortError") el.querySelector(".home-rail")?.remove();
    } finally {
      rail.removeAttribute("aria-busy");
    }
  }
  el.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
  el.querySelectorAll("[data-dir]").forEach((b) => b.addEventListener("click", () => {
    // لە کوردی و عەرەبیدا «دواتر» بەرەو چەپە
    const dir = Number(b.dataset.dir) * (isRtl() ? -1 : 1);
    rail.scrollBy({ left: dir * rail.clientWidth * 0.85, behavior: "smooth" });
  }));
  show("new");
}


// ---------------- کارتی سەرەوە: مۆبایلە بەناوبانگەکان، یەک لە دوای یەک ----------------
// هەر مۆبایلێک: نرخی ڕاستەقینەی AI، 3 هۆکاری سەرەکی (SHAP)، نرخی بازاڕ و بڕیار. save:false (مێژوو ناگۆڕێت).
// 4 مۆبایلی جێگیر (هەمان دوگمەکانی «Popular») + 2 مۆبایلی هەڕەمەکی لە 2025 بەدواوە، لە هەر سەردانێکدا جیاواز
const CHIP_PHONE = { "iPhone 17 Pro": "apple-iphone-17-pro", "Galaxy S25": "samsung-galaxy-s25",
  "Redmi Note 15": "xiaomi-redmi-note-15", "Pixel 10": "google-pixel-10" };
const FIXED = Object.values(CHIP_PHONE);
const RANDOM_COUNT = 2;
const RANDOM_FROM_YEAR = 2025;

// مۆبایلە هەڕەمەکییەکان (بێ دووبارەکردنەوەی جێگیرەکان، تەنها ئەوانەی وێنە و نرخی بازاڕیان هەیە)
async function randomPhones() {
  const r = await api.browse({ year: RANDOM_FROM_YEAR, sort: "random", limit: RANDOM_COUNT + FIXED.length });
  const ids = r.items.filter((p) => p.image && p.price_max && !FIXED.includes(p.id))
    .slice(0, RANDOM_COUNT).map((p) => p.id);
  return Promise.all(ids.map((id) => api.phone(id).catch(() => null)));
}

async function setupShowcase(el) {
  const box = el.querySelector("#hp-showcase");
  const card = el.querySelector("#hp-card");
  const thumbs = el.querySelector("#hp-thumbs");
  // «جوڵەی کەمتر»: خۆکار ناگۆڕێت (وێنە بچووکەکان هەر کار دەکەن)
  const auto = !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const holds = new Set(); // هۆکاری وەستان: hover، focus، دوگمەی Popular
  let slides = [];
  let cur = -1;
  let shownPrice = null;

  const hold = (why, on) => {
    if (on) holds.add(why); else holds.delete(why);
    box.classList.toggle("paused", holds.size > 0);
  };

  function predictionOf(s) {
    s.loading ||= api.predict({
      features: { ...s.phone.specs, ram_gb: s.cfg.ram_gb, storage_gb: s.cfg.storage_gb },
      phone_id: s.phone.id, phone_name: s.phone.name, asked_price: s.cfg.price_usd || null,
      save: false, explain: true, similar: false,
    }).then((r) => { s.r = r; return r; });
    return s.loading;
  }

  function paint(s) {
    const { phone, cfg, r } = s;
    card.href = href("predict", { phone: phone.id, ram: cfg.ram_gb, storage: cfg.storage_gb });
    card.setAttribute("aria-label", t("home.showcaseOpen", { name: phone.name }));
    el.querySelector("#hp-img").innerHTML = phoneStage(phone, { eager: true });
    const name = el.querySelector("#hp-name");
    name.textContent = phone.name;
    name.classList.remove("hp-swap"); void name.offsetWidth; name.classList.add("hp-swap");
    el.querySelector("#hp-chips").innerHTML = [`${cfg.ram_gb} GB RAM`, storageLabel(cfg.storage_gb),
      phone.specs.main_camera_mp && `${phone.specs.main_camera_mp} MP`, phone.specs.battery_mah && `${num(phone.specs.battery_mah)} mAh`]
      .filter(Boolean).map((c) => `<span class="chip hp-swap">${esc(c)}</span>`).join("");
    const status = r.verdict?.status || "fair";
    const badge = el.querySelector("#hp-badge");
    badge.className = `badge badge-${status}`;
    badge.innerHTML = `<span class="dot"></span>${esc(t(`verdict.${status}`))}`;
    countUp(el.querySelector("#hp-price"), r.price, { from: shownPrice ?? Math.round(r.price * 0.55), duration: shownPrice ? 650 : 1100 });
    shownPrice = r.price;
    // ⁦…⁩: لە کوردی/عەرەبیدا «$902» وەک «902$» دەرنەکەوێت
    el.querySelector("#hp-market").textContent = cfg.price_usd ? `${t("cat.marketPrice")}: ⁦${money(cfg.price_usd)}⁩` : "";
    // مەودا: هەمان شێوەی پەڕەی پێشبینی
    const lo = r.low * 0.7;
    const hi = r.high * 1.3;
    const at = (v) => `${(((v - lo) / (hi - lo)) * 100).toFixed(2)}%`;
    const range = el.querySelector("#hp-range");
    range.querySelector(".fill").style.left = at(r.low);
    range.querySelector(".fill").style.width = `${(((r.high - r.low) / (hi - lo)) * 100).toFixed(2)}%`;
    range.querySelector(".knob").style.left = at(r.price);
    // 3 هۆکاری سەرەکی (SHAP) — ستوونەکان بە جوڵە دەگۆڕێن
    const items = (r.explanation?.items || []).filter((i) => Math.abs(i.phi) > 1e-4).slice(0, 3);
    const max = Math.max(1e-9, ...items.map((i) => Math.abs(i.usd)));
    el.querySelectorAll(".hp-why-row").forEach((row, k) => {
      const i = items[k];
      row.hidden = !i;
      if (!i) return;
      const up = i.usd >= 0;
      row.querySelector(".hp-why-label").textContent = featureLabel(i.feature);
      const bar = row.querySelector(".hbar-fill");
      bar.style.width = `${Math.max(6, (Math.abs(i.usd) / max) * 100).toFixed(1)}%`;
      bar.style.background = `var(--${up ? "blue" : "orange"})`;
      const val = row.querySelector(".hp-why-val");
      val.textContent = money(i.usd, { sign: true });
      val.style.color = `var(--${up ? "blue" : "orange"}-text)`;
    });
  }

  async function show(i) {
    if (!slides[i]) return;
    cur = i;
    thumbs.querySelectorAll(".hp-thumb").forEach((b, k) => {
      b.setAttribute("aria-pressed", String(k === i));
      const p = b.querySelector(".hp-prog");
      p.classList.remove("run");
      if (k === i && auto) { void p.offsetWidth; p.classList.add("run"); } // دەستپێکردنەوەی شریتی کات
    });
    try {
      await predictionOf(slides[i]);
    } catch {
      return; // ئەم مۆبایلە بە هەر هۆیەک نەبوو: هەمان کارتی پێشوو دەمێنێتەوە
    }
    if (!box.isConnected || cur !== i) return;
    paint(slides[i]);
    predictionOf(slides[(i + 1) % slides.length]).catch(() => {}); // دواتر ئامادە بێت
  }

  try {
    await ensureSchema(); // ناوی تایبەتمەندییەکان بۆ «بۆچی ئەم نرخە؟»
    const [fixed, extra] = await Promise.all([
      Promise.all(FIXED.map((id) => api.phone(id).catch(() => null))),
      randomPhones().catch(() => []), // ئەگەر سەرنەکەوت، تەنها 4 جێگیرەکە
    ]);
    if (!box.isConnected) return;
    // تێکەڵکردن: جێگیر، هەڕەمەکی، جێگیر، جێگیر، هەڕەمەکی، جێگیر (مۆبایلی نوێ زوو دەردەکەوێت)
    const phones = [fixed[0], extra[0], fixed[1], fixed[2], extra[1], fixed[3]];
    slides = phones.filter(Boolean).map((phone) => ({
      phone, cfg: phone.configs.find((c) => c.price_usd) || phone.configs[0],
    }));
  } catch {
    return; // کارتەکە وەک نموونە دەمێنێتەوە
  }
  if (!slides.length) return;

  thumbs.innerHTML = slides.map((s, i) => `
    <button type="button" class="hp-thumb" data-i="${i}" aria-pressed="false" aria-label="${esc(s.phone.name)}" title="${esc(s.phone.name)}">
      ${s.phone.image ? `<img src="${esc(s.phone.image)}" alt="" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}
      <span class="hp-prog" aria-hidden="true"></span>
    </button>`).join("");
  thumbs.addEventListener("click", (e) => {
    const b = e.target.closest("[data-i]");
    if (b) show(Number(b.dataset.i));
  });
  // کاتی هەر مۆبایلێک = جوڵەی شریتەکە؛ کە تەواو بوو دەچێتە دانەی دواتر (وەستان = animation-play-state)
  thumbs.addEventListener("animationend", (e) => {
    if (e.animationName === "hp-progress") show((cur + 1) % slides.length);
  });
  box.addEventListener("mouseenter", () => hold("hover", true));
  box.addEventListener("mouseleave", () => hold("hover", false));
  box.addEventListener("focusin", () => hold("focus", true));
  box.addEventListener("focusout", (e) => { if (!box.contains(e.relatedTarget)) hold("focus", false); });
  card.addEventListener("click", (e) => {
    const s = slides[cur];
    if (s?.r) {
      openWithTransition(e, s.phone, card.querySelector(".pc-stage"),
        { phone: s.phone.id, ram: s.cfg.ram_gb, storage: s.cfg.storage_gb });
    }
  });
  // دوگمەکانی «Popular»: کاتێک ماوس دەچێتە سەریان، کارتەکە ئەو مۆبایلە پیشان دەدات
  el.querySelectorAll("[data-q]").forEach((chip) => {
    const i = slides.findIndex((s) => s.phone.id === CHIP_PHONE[chip.dataset.q]);
    if (i < 0) return;
    const on = () => { hold("chip", true); if (cur !== i) show(i); };
    const off = () => hold("chip", false);
    chip.addEventListener("mouseenter", on);
    chip.addEventListener("focus", on);
    chip.addEventListener("mouseleave", off);
    chip.addEventListener("blur", off);
  });
  show(0);
}
