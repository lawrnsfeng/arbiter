(() => {
  const deck = document.querySelector("main.deck");
  const slides = [...deck.querySelectorAll(":scope > section")];
  slides.forEach((s, i) => {
    const f = document.createElement("footer");
    const lesson = document.createElement("span");
    const n = document.createElement("span");
    lesson.textContent = s.dataset.lesson || "";
    n.textContent = `${i + 1} / ${slides.length}`;
    f.append(lesson, n);
    s.append(f);
  });
  if (!/(^|\/)index\.html$/.test(location.pathname)) {
    const home = document.createElement("a");
    home.className = "home";
    home.href = "index.html";
    home.textContent = "⌂ all lessons";
    home.title = "Back to the lessons index";
    deck.append(home);
  }
  deck.addEventListener("click", (e) => {
    const b = e.target.closest("[data-json]");
    if (!b) return;
    b.closest("figure").querySelectorAll("details").forEach((d) => { d.open = b.dataset.json === "open"; });
  });
  let cur = 0;
  const show = (n) => {
    cur = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, i) => s.classList.toggle("on", i === cur));
    slides[cur].scrollTop = 0;
    deck.style.setProperty("--progress", `${((cur + 1) / slides.length) * 100}%`);
    if (location.hash !== `#${cur + 1}`) history.replaceState(null, "", `#${cur + 1}`);
  };
  const fromHash = () => parseInt(location.hash.slice(1), 10) - 1 || 0;
  addEventListener("hashchange", () => show(fromHash()));
  addEventListener("keydown", (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    // Space and Enter belong to a focused control (a JSON node, a button, the home link)
    if ((e.key === " " || e.key === "Enter") && e.target.closest?.("summary, button, a")) return;
    const step = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, " ": 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key];
    if (step) { e.preventDefault(); show(cur + (e.shiftKey && e.key === " " ? -1 : step)); }
    else if (e.key === "Home") { e.preventDefault(); show(0); }
    else if (e.key === "End") { e.preventDefault(); show(slides.length - 1); }
  });
  // swipe left = next, right = previous; inside a sideways-scrollable box, only once it is scrolled to that edge
  let touch = null;
  addEventListener("touchstart", (e) => {
    const box = [...e.composedPath()].find((el) => el instanceof Element && el.scrollWidth > el.clientWidth + 1
      && ["auto", "scroll"].includes(getComputedStyle(el).overflowX));
    touch = e.touches.length !== 1 ? null : {
      x: e.touches[0].clientX, y: e.touches[0].clientY,
      atStart: !box || box.scrollLeft <= 0, atEnd: !box || box.scrollLeft + box.clientWidth >= box.scrollWidth - 1,
    };
  }, { passive: true });
  addEventListener("touchend", (e) => {
    if (!touch) return;
    const dx = e.changedTouches[0].clientX - touch.x, dy = e.changedTouches[0].clientY - touch.y, t = touch;
    touch = null;
    if (Math.abs(dx) <= 50 || Math.abs(dx) <= 1.5 * Math.abs(dy)) return;
    if (dx < 0 && t.atEnd) show(cur + 1);
    else if (dx > 0 && t.atStart) show(cur - 1);
  }, { passive: true });
  show(fromHash());
})();
