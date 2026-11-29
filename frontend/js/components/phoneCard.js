// کارتی مۆبایل بە وێنە: بۆ لیستی هەموو مۆبایلەکان، مۆبایلی هاوشێوە و سەری پەڕەی پێشبینی
import { href, navigateAnimated } from "../app.js";
import { icons } from "../icons.js";
import { t } from "../i18n.js";
import { esc, money, pct } from "../ui.js";

// هەمان سنووری Backend (catalog.GOOD_DEAL_PCT)
const GOOD_DEAL_PCT = -10;

/** جۆری نیشانەی مامەڵە: great | good | over | null (بڕوانە Predictor._compute_deals). */
export function dealKind(d) {
  if (!d || d.reliable === false) return null;
  if (d.status === "cheap") return "great";
  if (d.pct <= GOOD_DEAL_PCT) return "good";
  if (d.status === "expensive") return "over";
  return null;
}

/** نیشانەی «مامەڵەی باش / گرانە» لەسەر وێنەکە: نرخی بازاڕ بەرامبەر نرخی خەمڵێنراوی AI. */
export function dealBadge(d) {
  const kind = dealKind(d);
  if (!kind) return "";
  const title = t("cat.dealTitle", { m: money(d.market), ai: money(d.ai), v: `${d.ram_gb} GB · ${storageLabel(d.storage_gb)}` });
  return `<span class="pc-deal deal-${kind}" title="${esc(title)}">${kind === "over" ? icons.alert : icons.sparkle}
    <span>${esc(t(`cat.deal.${kind}`))}</span><b class="num">${esc(pct(d.pct, 0, true))}</b></span>`;
}

export const storageLabel = (gb) => (gb >= 1024 ? `${gb / 1024} TB` : `${gb} GB`);

// «Samsung Galaxy A55» ← «Galaxy A55» (براندەکە جیا پیشان دەدرێت)
export function shortName(name, brand) {
  const n = String(name || "");
  return brand && n.toLowerCase().startsWith(`${String(brand).toLowerCase()} `) ? n.slice(brand.length + 1) : n;
}

// [8, 12] ← «8–12 GB» ،  [128, 1024] ← «128 GB–1 TB»
function span(xs, fmt) {
  if (!xs?.length) return "";
  const a = fmt(xs[0]);
  const b = fmt(xs[xs.length - 1]);
  if (a === b) return a;
  const [na, ua] = a.split(" ");
  return ua === b.split(" ")[1] ? `${na}–${b}` : `${a}–${b}`;
}
export const memLabel = (ram, storage) => [span(ram, (v) => `${v} GB`), span(storage, storageLabel)].filter(Boolean).join(" · ");

/** شوێنی وێنەکە (پاشبنەمای ڕووناک). ئەگەر وێنە نەبوو یان بار نەبوو، شێوەی مۆبایل + پیتی یەکەمی براند. */
export function phoneStage(p, { cls = "", tags = "", eager = false } = {}) {
  const initial = esc(String(p.brand || p.name || "?").trim().charAt(0).toUpperCase());
  const ph = `<span class="pc-ph" aria-hidden="true">${initial}</span>`;
  const img = p.image
    ? `<img src="${esc(p.image)}" alt="" ${eager ? "" : 'loading="lazy"'} decoding="async" referrerpolicy="no-referrer" width="280" height="280" data-initial="${initial}">`
    : ph;
  return `<div class="pc-stage ${cls}">${img}${tags}</div>`;
}

/** وێنەی بچووک (36px) بۆ خشتە و لیستی پێشنیار. ئەگەر وێنە نەبوو، ئایکۆنی مۆبایل. */
export function phoneThumb(p) {
  return p?.image
    ? `<span class="phone-ico has-img" aria-hidden="true"><img src="${esc(p.image)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()"></span>`
    : `<span class="phone-ico" aria-hidden="true">${icons.phone}</span>`;
}

/** کاتێک وێنەیەک بار نابێت، شێوەی جێگرەوە پیشان بدە (یەکجار بۆ هەر ڕەگێک). */
export function bindImageFallback(root) {
  if (!root || root._imgFallback) return;
  root._imgFallback = true;
  root.addEventListener("error", (e) => {
    const img = e.target;
    if (img?.tagName !== "IMG" || !img.closest(".pc-stage")) return;
    const ph = document.createElement("span");
    ph.className = "pc-ph";
    ph.setAttribute("aria-hidden", "true");
    ph.textContent = img.dataset.initial || "?";
    img.replaceWith(ph);
  }, true);
}

/** کارتی لیستی سەرەکی (لینک بۆ پێشبینیی ئەم مۆبایلە). */
export function catalogCard(p) {
  const tags = `<div class="pc-tags">${p.release_year ? `<span class="pc-tag num">${esc(p.release_year)}</span>` : "<span></span>"}
    ${Number(p.has_5g) === 1 ? '<span class="pc-tag pc-tag-5g num">5G</span>' : ""}</div>${dealBadge(p.deal)}`;
  const range = p.price_max && p.price_max > p.price_min ? `<small> – ${esc(money(p.price_max))}</small>` : "";
  const mem = memLabel(p.ram, p.storage);
  return `
    <a class="pcard" href="${esc(href("predict", { phone: p.id }))}" data-id="${esc(p.id)}">
      ${phoneStage(p, { tags })}
      <div class="pc-body">
        <span class="pc-brand">${esc(p.brand || "")}</span>
        <span class="pc-name num">${esc(shortName(p.name, p.brand))}</span>
        ${mem ? `<span class="pc-mem num">${esc(mem)}</span>` : ""}
        <div class="pc-foot">
          <span class="stack" style="min-width:0">
            <span class="pc-plabel">${esc(t("cat.marketPrice"))}</span>
            <span class="pc-price num">${esc(money(p.price_min))}${range}</span>
          </span>
          <span class="pc-go" title="${esc(t("cat.predict"))}">${icons.arrow}</span>
        </div>
      </div>
    </a>`;
}

// ---------- جوڵەی کارت ← پەڕەی مۆبایل ----------
// زانیاریی کارتی کرتەلێکراو، بۆ ئەوەی پەڕەی پێشبینی یەکسەر وێنە و ناوەکە پیشان بدات (پێش وەڵامی API)
let preview = null;
export function takePreview(id) {
  const p = preview && preview.id === id ? preview : null;
  preview = null;
  return p;
}

/**
 * کرتە لەسەر کارتێک: وێنەکەی بە جوڵەیەکی نەرم دەچێتە سەری پەڕەی مۆبایلەکە (View Transition).
 * کرتەی Ctrl/⌘ (تابی نوێ) و وێبگەڕی کۆن وەک لینکی ئاسایی دەمێننەوە.
 * @param {HTMLElement} root
 * @param {(id:string)=>object|undefined} lookup زانیاریی کارتەکە بە پێی id
 */
export function bindCardTransitions(root, lookup) {
  root.addEventListener("click", (e) => {
    const card = e.target.closest("a.pcard[data-id]");
    if (card) openWithTransition(e, lookup(card.dataset.id), card.querySelector(".pc-stage"), { phone: card.dataset.id });
  });
}

/**
 * کرتەیەک لەسەر لینکی مۆبایلێک: ئەگەر بکرێت، بە جوڵەی گواستنەوە دەیکاتەوە و true دەگەڕێنێتەوە.
 * ئەگەرنا (Ctrl/⌘، وێبگەڕی کۆن، «جوڵەی کەمتر») هیچ ناکات و لینکەکە وەک ئاسایی کار دەکات.
 */
export function openWithTransition(e, item, stage, params) {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return false;
  if (!document.startViewTransition || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  e.preventDefault();
  preview = item || null;
  if (stage) stage.style.viewTransitionName = "phone-photo";
  navigateAnimated("predict", params);
  return true;
}

/** کارتی بچووک بۆ مۆبایلی هاوشێوە (یەک جۆری دیاریکراو). */
export function similarCard(s) {
  return `
    <button type="button" class="pcard pcard-sm" data-id="${esc(s.id)}" data-ram="${esc(s.ram_gb)}" data-storage="${esc(s.storage_gb)}">
      ${phoneStage(s)}
      <span class="pc-body">
        <span class="pc-brand">${esc(s.brand || "")}</span>
        <span class="pc-name num">${esc(shortName(s.name, s.brand))}</span>
        <span class="pc-mem num">${esc(s.ram_gb)} GB · ${esc(storageLabel(s.storage_gb))}</span>
        <span class="pc-foot">
          <span class="stack" style="min-width:0">
            <span class="pc-plabel">${esc(t("predict.datasetPrice"))}</span>
            <span class="pc-price num">${esc(money(s.price_usd))}</span>
          </span>
        </span>
      </span>
    </button>`;
}

export function skeletonCards(n = 8) {
  return Array.from({ length: n }, () => `
    <div class="pcard pcard-skel" aria-hidden="true">
      <div class="pc-stage skeleton"></div>
      <div class="pc-body"><div class="skeleton" style="height:12px;width:40%"></div>
        <div class="skeleton" style="height:18px;width:80%"></div><div class="skeleton" style="height:12px;width:60%"></div>
        <div class="skeleton" style="height:24px;width:50%;margin-top:12px"></div></div>
    </div>`).join("");
}
