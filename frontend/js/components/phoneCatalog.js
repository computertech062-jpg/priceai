// لیستی هەموو مۆبایلەکان بە وێنە (سەرەتای پەڕەی پێشبینی):
// گەڕان، براند، نرخ، ساڵ، 5G، ڕیزکردن و بارکردنی زیاتر لە کاتی خوارچوون.
import { api } from "../api.js";
import { href } from "../app.js";
import { icons } from "../icons.js";
import { t } from "../i18n.js";
import { store } from "../store.js";
import { $, currencySymbol, debounce, emptyState, errorMessage, esc, isIqd, money, num, sampleBanner, toast } from "../ui.js";
import { bindCardTransitions, bindImageFallback, catalogCard, skeletonCards } from "./phoneCard.js";

const PAGE = 24;
const PRICES = [[null, 150], [150, 300], [300, 600], [600, 1000], [1000, null]]; // دۆلار
// بە دینار: ژمارەی خڕ (نەک 217,500)، بۆ گەڕان دەگۆڕدرێن بۆ دۆلار
const PRICES_IQD = [[null, 250000], [250000, 500000], [500000, 1000000], [1000000, 1500000], [1500000, null]];
const buckets = () => (isIqd() ? PRICES_IQD : PRICES);
const YEARS = [2026, 2025, 2024, 2023, 2022, 2020];
const SORTS = ["relevance", "newest", "deal", "price_asc", "price_desc", "name"];

// دوایین دۆخی لیستەکە: بۆ گەڕانەوە لە پەڕەی مۆبایلێکەوە بۆ هەمان شوێن (فلتەر + خوارچوون)
let cache = null;

/** لینکی گەڕانەوە بۆ لیستەکە، بە هەمان فلتەرەکانی پێشوو. */
export function catalogHref() {
  return href("predict", cache?.params || {});
}

function readParams(params) {
  const price = params.get("price") ?? "";
  return {
    s: (params.get("s") || "").slice(0, 80),
    brand: params.get("brand") || "",
    sort: SORTS.includes(params.get("sort")) ? params.get("sort") : "",
    price: PRICES[Number(price)] && price !== "" ? price : "",
    year: YEARS.includes(Number(params.get("year"))) ? params.get("year") : "",
    g5: params.get("g5") === "1" ? "1" : "",
    deals: params.get("deals") === "1" ? "1" : "",
  };
}

const urlParams = (st) => Object.fromEntries(Object.entries(st).filter(([, v]) => v));
const sortOf = (st) => st.sort || (st.s.trim() ? "relevance" : "newest");
// ⁦…⁩: ژمارەکان چەپ بۆ ڕاست دەمێننەوە لە کوردی و عەرەبیدا ($150 – $300 نەک $300 – $150)
const ltr = (s) => `⁦${s}⁩`;
const fmtBucket = (v) => (isIqd() ? `${num(v)} ${currencySymbol()}` : money(v));
const priceLabel = ([lo, hi]) => (lo === null ? t("cat.under", { v: ltr(fmtBucket(hi)) })
  : hi === null ? t("cat.over", { v: ltr(fmtBucket(lo)) }) : ltr(`${fmtBucket(lo)} – ${fmtBucket(hi)}`));

function query(st) {
  const pr = st.price === "" ? null : buckets()[Number(st.price)];
  const usd = (v) => (v === null || v === undefined ? undefined : isIqd() ? Math.round((v / store.iqdRate) * 100) / 100 : v);
  return {
    q: st.s.trim(), brand: st.brand, sort: sortOf(st),
    min_price: usd(pr?.[0]), max_price: usd(pr?.[1]),
    year: st.year, five_g: st.g5 ? "true" : undefined, deals: st.deals ? "true" : undefined,
  };
}

/**
 * @param {HTMLElement} el
 * @param {URLSearchParams} params
 * @returns {{destroy:()=>void}}
 */
export function renderCatalog(el, params, { sample = false } = {}) {
  const st = readParams(params);
  let items = [];
  let total = 0;
  let brands = [];
  let loading = false;
  let ctrl = null;
  let alive = true;

  el.innerHTML = `
    <div class="container page">
      <div class="page-head">
        <div><h1 class="page-title">${esc(t("predict.title"))}</h1><p class="page-sub">${esc(t("cat.sub"))}</p></div>
      </div>
      ${sample ? `<div style="margin-bottom:20px">${sampleBanner()}</div>` : ""}
      <section class="card cat-toolbar" id="c-toolbar">
        <div class="search-box cat-search" role="search">
          ${icons.search}
          <label class="sr-only" for="c-q">${esc(t("search.label"))}</label>
          <input id="c-q" type="search" enterkeyhint="search" autocomplete="off" spellcheck="false" dir="auto"
            placeholder="${esc(t("cat.searchPh"))}" value="${esc(st.s)}">
          <button type="button" class="cat-clear" id="c-clear" aria-label="${esc(t("cat.clearSearch"))}" hidden>${icons.x}</button>
        </div>
        <div class="cat-brands" id="c-brands" role="group" aria-label="${esc(t("cat.brands"))}"></div>
        <div class="cat-filters">
          <div class="select-wrap"><select class="select select-sm" id="c-sort" aria-label="${esc(t("cat.sort"))}"></select></div>
          <div class="select-wrap"><select class="select select-sm" id="c-price" aria-label="${esc(t("cat.price"))}">
            <option value="">${esc(t("cat.anyPrice"))}</option>
            ${buckets().map((p, i) => `<option value="${i}" ${String(i) === st.price ? "selected" : ""}>${esc(priceLabel(p))}</option>`).join("")}
          </select></div>
          <div class="select-wrap"><select class="select select-sm" id="c-year" aria-label="${esc(t("cat.year"))}">
            <option value="">${esc(t("cat.anyYear"))}</option>
            ${YEARS.map((y) => `<option value="${y}" ${String(y) === st.year ? "selected" : ""}>${esc(t("cat.fromYear", { y }))}</option>`).join("")}
          </select></div>
          <button type="button" class="chip-btn chip-sm" id="c-5g" aria-pressed="${!!st.g5}">${esc(t("cat.only5g"))}</button>
          <button type="button" class="chip-btn chip-sm chip-deal" id="c-deals" aria-pressed="${!!st.deals}">${icons.sparkle}${esc(t("cat.onlyDeals"))}</button>
          <span class="cat-count" id="c-count" aria-live="polite"></span>
        </div>
        <p class="hint cat-deal-note" id="c-deal-note" hidden>${esc(t("cat.dealNote"))}</p>
      </section>
      <div class="cat-grid" id="c-grid"></div>
      <div class="cat-more" id="c-more"></div>
      <div id="c-sentinel" aria-hidden="true" style="height:1px"></div>
    </div>`;

  const input = $("#c-q", el);
  const grid = $("#c-grid", el);
  const sentinel = $("#c-sentinel", el);
  bindImageFallback(grid);
  bindCardTransitions(grid, (id) => items.find((i) => i.id === id));

  // ---------------- پیشاندان ----------------
  function paintSort() {
    const cur = sortOf(st);
    const opts = SORTS.filter((s) => s !== "relevance" || st.s.trim());
    $("#c-sort", el).innerHTML = opts.map((s) => `<option value="${s}" ${s === cur ? "selected" : ""}>${esc(t(`cat.sort.${s}`))}</option>`).join("");
  }

  function paintBrands(first = false) {
    const box = $("#c-brands", el);
    const left = box.scrollLeft;
    const list = [...brands];
    if (st.brand && !list.some((b) => b.name === st.brand)) list.unshift({ name: st.brand, count: 0 });
    const all = brands.reduce((a, b) => a + b.count, 0);
    const chip = (v, label, n) => `<button type="button" class="brand-chip" data-brand="${esc(v)}" aria-pressed="${st.brand === v}">
      <span>${esc(label)}</span><span class="n num">${esc(num(n))}</span></button>`;
    box.innerHTML = chip("", t("cat.allBrands"), all) + list.map((b) => chip(b.name, b.name, b.count)).join("");
    box.scrollLeft = left;
    if (first && st.brand) {
      const on = box.querySelector('[aria-pressed="true"]');
      if (on) box.scrollLeft += on.getBoundingClientRect().left - box.getBoundingClientRect().left - 40;
    }
  }

  function paintCount() {
    $("#c-count", el).textContent = st.s.trim()
      ? t("cat.results", { n: num(total), q: st.s.trim() })
      : t("cat.count", { n: num(total) });
  }

  const filtered = () => !!(st.s.trim() || st.brand || st.price || st.year || st.g5 || st.deals);
  const paintDealNote = () => { $("#c-deal-note", el).hidden = !(st.deals || sortOf(st) === "deal"); };

  function paintMore(busy = false) {
    const box = $("#c-more", el);
    if (!total) { box.innerHTML = ""; return; }
    if (items.length < total) {
      box.innerHTML = `<button type="button" class="btn btn-ghost" id="c-load" ${busy ? 'aria-busy="true"' : ""}>
          ${busy ? `<span class="spinner" aria-hidden="true"></span>${esc(t("common.loading"))}` : `${icons.chevron}${esc(t("cat.loadMore"))}`}</button>
        <span class="faint" style="font-size:13px">${esc(t("cat.shown", { a: num(items.length), n: num(total) }))}</span>`;
    } else {
      box.innerHTML = total > PAGE ? `<span class="faint" style="font-size:13px">${esc(t("cat.end", { n: num(total) }))}</span>` : "";
    }
  }

  function paintEmpty() {
    grid.innerHTML = `<div class="card cat-empty">${emptyState({
      icon: icons.search, title: t("cat.noResults"), body: t("cat.noResultsBody"),
      action: filtered() ? `<button type="button" class="btn btn-primary" id="c-reset">${esc(t("cat.clearFilters"))}</button>` : "",
    })}</div>`;
  }

  function paintAll() {
    if (!items.length) paintEmpty();
    else grid.innerHTML = items.map(catalogCard).join("");
    paintBrands();
    paintCount();
    paintMore();
  }

  // ---------------- بارکردن ----------------
  async function load(reset) {
    if (!reset && (loading || items.length >= total)) return;
    ctrl?.abort();
    const my = (ctrl = new AbortController());
    loading = true;
    if (reset) {
      if (items.length) grid.setAttribute("aria-busy", "true");
      else grid.innerHTML = skeletonCards(12);
    } else {
      paintMore(true);
    }
    try {
      const r = await api.browse({ ...query(st), offset: reset ? 0 : items.length, limit: PAGE }, my.signal);
      if (!alive || my !== ctrl) return;
      total = r.total;
      brands = r.brands;
      if (reset) {
        items = r.items;
        paintAll();
      } else {
        items = items.concat(r.items);
        grid.insertAdjacentHTML("beforeend", r.items.map(catalogCard).join(""));
        paintMore();
      }
    } catch (e) {
      if (e.name === "AbortError" || !alive) return;
      toast(errorMessage(e), "error");
      if (!items.length) grid.innerHTML = `<div class="card cat-empty">${emptyState({ icon: icons.alert, title: t("err.pageTitle"), body: errorMessage(e) })}</div>`;
      else paintMore();
    } finally {
      if (my === ctrl) {
        loading = false;
        grid.removeAttribute("aria-busy");
      }
    }
    if (alive && my === ctrl) requestAnimationFrame(fillViewport);
  }

  // ئەگەر شاشەکە گەورەیە و هێشتا کۆتایی لیستەکە دیارە، زیاتر بار بکە
  function fillViewport() {
    if (!alive || loading || items.length >= total) return;
    if (sentinel.getBoundingClientRect().top < window.innerHeight + 800) load(false);
  }

  function syncUrl() {
    history.replaceState(history.state, "", href("predict", urlParams(st)));
  }

  function changed({ scroll = true } = {}) {
    syncUrl();
    load(true);
    // ئەگەر بەکارهێنەر لە خوارەوەیە، بیگەڕێنەوە بۆ سەرەتای لیستەکە
    if (scroll && grid.getBoundingClientRect().top < 0) $("#c-toolbar", el).scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---------------- ڕووداوەکان ----------------
  function applySearch() {
    const s = input.value.slice(0, 80);
    if (s === st.s) return;
    st.s = s;
    if (!s.trim() && st.sort === "relevance") st.sort = "";
    paintSort();
    changed({ scroll: false });
  }
  const onType = debounce(applySearch, 220);
  const showClear = () => { $("#c-clear", el).hidden = !input.value; };
  input.addEventListener("input", () => { showClear(); onType(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); onType.cancel(); applySearch(); input.blur(); }
    if (e.key === "Escape" && input.value) { e.preventDefault(); input.value = ""; showClear(); onType(); }
  });
  $("#c-clear", el).addEventListener("click", () => { input.value = ""; showClear(); onType(); input.focus(); });

  $("#c-brands", el).addEventListener("click", (e) => {
    const b = e.target.closest("[data-brand]");
    if (!b) return;
    st.brand = b.dataset.brand === st.brand ? "" : b.dataset.brand;
    $("#c-brands", el).querySelectorAll("[data-brand]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.brand === st.brand)));
    changed();
  });
  $("#c-sort", el).addEventListener("change", (e) => { st.sort = e.target.value; paintDealNote(); changed(); });
  $("#c-price", el).addEventListener("change", (e) => { st.price = e.target.value; changed(); });
  $("#c-year", el).addEventListener("change", (e) => { st.year = e.target.value; changed(); });
  $("#c-5g", el).addEventListener("click", (e) => {
    st.g5 = st.g5 ? "" : "1";
    e.currentTarget.setAttribute("aria-pressed", String(!!st.g5));
    changed();
  });
  $("#c-deals", el).addEventListener("click", (e) => {
    st.deals = st.deals ? "" : "1";
    e.currentTarget.setAttribute("aria-pressed", String(!!st.deals));
    paintDealNote();
    changed();
  });
  el.addEventListener("click", (e) => {
    if (e.target.closest("#c-load")) load(false);
    if (e.target.closest("#c-reset")) {
      Object.assign(st, { s: "", brand: "", sort: "", price: "", year: "", g5: "", deals: "" });
      input.value = "";
      showClear();
      $("#c-price", el).value = "";
      $("#c-year", el).value = "";
      $("#c-5g", el).setAttribute("aria-pressed", "false");
      $("#c-deals", el).setAttribute("aria-pressed", "false");
      paintSort();
      paintDealNote();
      changed();
    }
  });

  const io = "IntersectionObserver" in window
    ? new IntersectionObserver((es) => { if (es[0].isIntersecting) load(false); }, { rootMargin: "800px 0px" })
    : null;
  io?.observe(sentinel);

  // ---------------- دەستپێک ----------------
  paintSort();
  paintDealNote();
  showClear();
  const cacheKey = () => JSON.stringify({ ...urlParams(st), cur: store.currency });
  const key = cacheKey();
  if (cache && cache.key === key) {
    // گەڕانەوە: هەمان لیست و هەمان شوێن، بەبێ بارکردنی دووبارە
    ({ items, total, brands } = cache);
    paintAll();
    paintBrands(true);
    const y = cache.scrollY;
    requestAnimationFrame(() => window.scrollTo({ top: y }));
  } else {
    load(true).then(() => paintBrands(true));
    if (!matchMedia("(hover: none)").matches && !st.s) input.focus({ preventScroll: true });
  }

  return {
    destroy() {
      alive = false;
      ctrl?.abort();
      onType.cancel();
      io?.disconnect();
      cache = { key: cacheKey(), params: urlParams(st), items, total, brands, scrollY: window.scrollY };
    },
  };
}
