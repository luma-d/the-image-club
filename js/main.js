/* js/main.js — vanilla, no build step */
const IG_HANDLE = "the.image.club";
const IG_URL = "https://www.instagram.com/" + IG_HANDLE;

document.querySelector(".hamburger")?.addEventListener("click", () => {
  const btn = document.querySelector(".hamburger");
  const open = btn.getAttribute("aria-expanded") === "true";
  btn.setAttribute("aria-expanded", String(!open));
  document.querySelector(".nav-links")?.classList.toggle("open");
});

document.querySelectorAll('a[href^="#"]').forEach((a) => {
  a.addEventListener("click", (e) => {
    const id = a.getAttribute("href").slice(1);
    if (!id) return;
    const target = document.getElementById(id);
    if (!target) return;
    e.preventDefault();
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

/* Scroll reveal is handled by CSS scroll-driven animations (see style.css). */

/* Language toggle: English default, persisted in localStorage.
   Pages whose body is single-language (Selected Works) pin the language
   with data-lang and hand the toggle over to data-lang-alt. */
const root = document.documentElement;

function setLang(ar) {
  root.classList.toggle("lang-ar", ar);
  root.lang = ar ? "ar" : "en";
  document.querySelectorAll("[data-href-ar]").forEach((a) => {
    if (!a.dataset.hrefEn) a.dataset.hrefEn = a.getAttribute("href");
    a.setAttribute("href", ar ? a.dataset.hrefAr : a.dataset.hrefEn);
  });
}

const savedLang = (() => {
  try { return localStorage.getItem("tic-lang"); } catch (e) { return null; }
})();
const pinnedLang = root.dataset.lang === "ar" || root.dataset.lang === "en"
  ? root.dataset.lang
  : null;
setLang((pinnedLang || savedLang) === "ar");
if (pinnedLang) {
  try { localStorage.setItem("tic-lang", pinnedLang); } catch (e) { /* ignore */ }
}

document.getElementById("langBtn")?.addEventListener("click", () => {
  const ar = !root.classList.contains("lang-ar");
  try { localStorage.setItem("tic-lang", ar ? "ar" : "en"); } catch (e) { /* ignore */ }
  if (root.dataset.langAlt) { location.href = root.dataset.langAlt; return; }
  setLang(ar);
});

/* Workshop photo carousel (one photo per tap; direction follows the language) */
const carTrack = document.querySelector(".car-track");
const carDir = () => (carTrack && getComputedStyle(carTrack).direction === "rtl" ? -1 : 1);
/* Step exactly one photo (width + gap), whatever the image size — so one tap
   always lands on the next image even when the photos are wider than the
   screen (mobile). scroll-snap then settles it into place smoothly. */
const carStep = () => {
  if (!carTrack) return 320;
  const fig = carTrack.querySelector("figure");
  if (!fig) return carTrack.clientWidth * 0.9;
  const gap = parseFloat(getComputedStyle(carTrack).gap) || 16;
  return fig.getBoundingClientRect().width + gap;
};
document.querySelector(".car-prev")?.addEventListener("click", () =>
  carTrack?.scrollBy({ left: -carDir() * carStep(), behavior: "smooth" }));
document.querySelector(".car-next")?.addEventListener("click", () =>
  carTrack?.scrollBy({ left: carDir() * carStep(), behavior: "smooth" }));

/* Baraa Salih popup modal (shared, opened by [data-curator] triggers) */
const popup = document.getElementById("curatorPopup");
let popupTrigger = null;
function popupOpen() {
  if (!popup) return;
  popup.hidden = false;
  document.body.style.overflow = "hidden";
  popup.querySelector(".popup-close")?.focus();
}
function popupClose() {
  if (!popup) return;
  popup.hidden = true;
  document.body.style.overflow = "";
  if (popupTrigger) popupTrigger.focus();
  popupTrigger = null;
}
document.querySelectorAll("[data-curator]").forEach((el) => {
  el.addEventListener("click", (e) => {
    e.preventDefault();
    popupTrigger = el;
    popupOpen();
  });
});
if (popup) {
  popup.querySelector(".popup-close")?.addEventListener("click", popupClose);
  popup.addEventListener("click", (e) => { if (e.target === popup) popupClose(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !popup.hidden) popupClose();
  });
}
