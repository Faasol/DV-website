// Side navigation for the five questions in "Comparing categories":
// shows while the section is on screen, marks the question being read and
// fills the line between the dots as the reader moves through the section.
(function () {
  "use strict";
  const rail = document.querySelector(".q-rail");
  const section = document.getElementById("comparing");
  if (!rail || !section) return;
  const links = [...rail.querySelectorAll("a")];
  const heads = links.map((a) => document.getElementById(a.hash.slice(1)));
  const fill = rail.querySelector(".q-rail-fill");
  const clamp = (v) => Math.max(0, Math.min(1, v));

  function update() {
    const vh = window.innerHeight;
    const probe = vh * 0.35; // a question counts as "being read" once its heading passes this line
    const tops = heads.map((h) => h.getBoundingClientRect().top);
    const end = section.getBoundingClientRect().bottom;
    rail.classList.toggle("is-visible", tops[0] < vh * 0.7 && end > vh * 0.5);

    let active = 0;
    tops.forEach((t, i) => { if (t <= probe) active = i; });
    links.forEach((a, i) => {
      if (i === active) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
      a.classList.toggle("is-past", i < active);
    });

    const n = heads.length;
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
