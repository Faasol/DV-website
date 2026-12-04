// Side navigation for the whole page: the three sections and the questions
// inside them. It shows once the reader reaches the first section, marks the
// part being read and fills the line between the dots as the reader moves on.
(function () {
  "use strict";
  const rail = document.querySelector(".q-rail");
  if (!rail) return;
  const links = [...rail.querySelectorAll("a")];
  const targets = links.map((a) => document.getElementById(a.hash.slice(1)));
  if (targets.some((t) => !t)) return;
  const last = document.querySelector("main section:last-of-type");
  const fill = rail.querySelector(".q-rail-fill");
  const clamp = (v) => Math.max(0, Math.min(1, v));

  function update() {
    const vh = window.innerHeight;
    const probe = vh * 0.35; // a part counts as "being read" once its heading passes this line
    const tops = targets.map((t) => t.getBoundingClientRect().top);
    const end = last.getBoundingClientRect().bottom;
    rail.classList.toggle("is-visible", tops[0] < vh * 0.7 && end > vh * 0.5);

    let active = 0;
    tops.forEach((t, i) => { if (t <= probe) active = i; });
    links.forEach((a, i) => {
      if (i === active) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
      a.classList.toggle("is-past", i < active);
    });

    const n = targets.length;
    let p = 0;
    if (tops[0] <= probe) {
      const frac = active < n - 1 ? clamp((probe - tops[active]) / (tops[active + 1] - tops[active])) : 0;
      p = (active + frac) / (n - 1);
    }
    if (fill) fill.style.transform = `scaleY(${p})`;
  }

  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  window.addEventListener("load", update);
  update();
})();
