// Layout problems in a page: wider than the screen, content cut off by an
// element too small for it, siblings drawn over each other. Returns lines.
() => {
  const out = [];
  const W = window.innerWidth;
  const name = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    if (el.classList.length) s += "." + [...el.classList].slice(0, 2).join(".");
    const t = (el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 28);
    return t ? `${s} "${t}"` : s;
  };
  const shown = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || +cs.opacity === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  if (document.scrollingElement.scrollWidth > W + 1)
    out.push(`page ${document.scrollingElement.scrollWidth} px wide on a ${W} px screen`);
  for (const el of document.body.querySelectorAll("*")) {
    if (!shown(el) || el.closest("svg")) continue;
    const r = el.getBoundingClientRect();
    let swiped = false;  // inside a strip that scrolls sideways (the tab strip, a wide table)
    for (let a = el.parentElement; a; a = a.parentElement) {
      const ox = getComputedStyle(a).overflowX;
      if (ox === "auto" || ox === "scroll") { swiped = true; break; }
    }
    if (!swiped && r.right > W + 1 && getComputedStyle(el).position !== "fixed")
      out.push(`past the right edge by ${Math.round(r.right - W)} px: ${name(el)}`);
    const cs = getComputedStyle(el);
    const clipsX = cs.overflowX !== "visible", clipsY = cs.overflowY !== "visible";
    if (clipsX && cs.overflowX !== "auto" && cs.overflowX !== "scroll" && el.scrollWidth > el.clientWidth + 1
        && cs.textOverflow !== "ellipsis")
      out.push(`cut off sideways (${el.scrollWidth} in ${el.clientWidth}): ${name(el)}`);
    if (clipsY && cs.overflowY !== "auto" && cs.overflowY !== "scroll" && el.scrollHeight > el.clientHeight + 1)
      out.push(`cut off below (${el.scrollHeight} in ${el.clientHeight}): ${name(el)}`);
    const kids = [...el.children].filter((k) => shown(k) && k.tagName !== "STYLE" && !k.closest("svg")
                                          && getComputedStyle(k).pointerEvents !== "none");
    for (let i = 0; i < kids.length; i++)
      for (let j = i + 1; j < kids.length; j++) {
        const a = kids[i].getBoundingClientRect(), b = kids[j].getBoundingClientRect();
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 2 && h > 2) out.push(`overlap ${Math.round(w)}×${Math.round(h)}: ${name(kids[i])} / ${name(kids[j])}`);
      }
  }
  return out;
}
