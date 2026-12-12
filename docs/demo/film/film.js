// Kit of the film: a browser window showing the real captures, a camera that also scrolls the page, a cursor on
// curved paths, reveals and captions, all placed on one paused GSAP timeline per scene.
// Positions come from assets/film/rects.js (CSS pixels of a 1440 px wide page, captured by capture/*.mjs).
(() => {
  const S0 = 1500 / 1440; // capture CSS px to window px
  const WX = 210; // window position on the stage
  const WY = 49;
  const BAR = 44; // height of the browser bar
  const SRC = (shot) => `assets/film/${shot}.png`;

  // Camera that puts capture point (cx, cy) at stage point (ax, ay), zoomed z times, with the page scrolled by `scroll`.
  const cam = (cx, cy, z, ax = 960, ay = 540, scroll = 0) => ({
    x: ax - z * (WX + cx * S0),
    y: ay - z * (WY + BAR + (cy - scroll) * S0),
    scale: z,
    scroll,
  });
  // Where capture point (cx, cy) lands on the stage under camera c.
  const at = (c, cx, cy) => ({ x: c.x + c.scale * (WX + cx * S0), y: c.y + c.scale * (WY + BAR + (cy - c.scroll) * S0) });
  const mid = (r) => [r.x + r.w / 2, r.y + r.h / 2];
  const rects = (shot) => {
    const r = window.FILM_RECTS[shot];
    if (!r) throw new Error(`no capture ${shot}`);
    return r;
  };

  function el(tag, className, parent, html) {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (html !== undefined) e.innerHTML = html;
    parent.appendChild(e);
    return e;
  }
  const words = (text) => text.split(" ").map((w) => `<span>${w}</span>`).join(" ");
  const box = (e, r) => Object.assign(e.style, { left: `${r.x * S0}px`, top: `${r.y * S0}px`, width: `${r.w * S0}px`, height: `${r.h * S0}px` });

  function scene(id, { shots }) {
    const stage = document.getElementById(`${id}-stage`);
    const camera = el("div", "film-cam", stage);
    camera.setAttribute("data-layout-allow-overflow", "");
    const win = el("div", "film-win", camera);
    const bar = el("div", "film-bar", win, "<i></i><i></i><i></i>");
    const vp = el("div", "film-vp", win);
    const page = el("div", "film-page", vp);
    page.setAttribute("data-layout-allow-overflow", "");

    const urls = [...new Set(shots.map((s) => rects(s).url))];
    const urlEls = Object.fromEntries(urls.map((u) => {
      const span = el("span", "film-url", bar, u);
      span.setAttribute("data-layout-ignore", "");
      return [u, span];
    }));
    const imgs = Object.fromEntries(shots.map((s) => {
      const img = el("img", "film-shot", page);
      img.src = SRC(s);
      img.alt = "";
      img.style.height = `${rects(s).height * S0}px`;
      return [s, img];
    }));
    const cursor = el("div", "film-cursor", stage,
      '<svg viewBox="0 0 22 32" aria-hidden="true"><path d="M1.5 1.5 L1.5 25 L7.4 19.6 L11.3 28.8 L15.4 27 L11.6 18.2 L19.5 18.2 Z" fill="#111" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>');

    const tl = gsap.timeline({ paused: true });
    const overlays = [];
    let view = cam(720, 450, 1);
    let point = null; // capture point under the cursor while it is on screen

    // Moves the cursor to stage point p along a gentle curve: x and y follow different eases.
    const glide = (p, t, dur) => {
      tl.to(cursor, { x: p.x, duration: dur, ease: "power2.inOut" }, t);
      tl.to(cursor, { y: p.y, duration: dur, ease: "power3.inOut" }, t);
    };

    const k = {
      tl, cam, at, mid, rects,
      // Cuts to a capture: the application has reacted.
      show(shot, t) {
        for (const [s, img] of Object.entries(imgs)) tl.set(img, { opacity: s === shot ? 1 : 0 }, t);
        for (const [u, span] of Object.entries(urlEls)) tl.set(span, { opacity: u === rects(shot).url ? 1 : 0 }, t);
        for (const o of overlays) tl.set(o, { opacity: 0 }, t);
        return k;
      },
      // Moves the camera and scrolls the page together, or sets them when dur is 0. The cursor stays on its point.
      view(c, t, dur = 1, ease = "power2.inOut") {
        const pageY = -c.scroll * S0;
        if (dur) {
          tl.to(camera, { x: c.x, y: c.y, scale: c.scale, duration: dur, ease }, t);
          tl.to(page, { y: pageY, duration: dur, ease }, t);
        } else {
          tl.set(camera, { x: c.x, y: c.y, scale: c.scale }, t);
          tl.set(page, { y: pageY }, t);
        }
        if (point) {
          const p = at(c, ...point);
          if (dur) tl.to(cursor, { ...p, duration: dur, ease }, t);
          else tl.set(cursor, p, t);
        }
        view = c;
        return k;
      },
      // The cursor comes in from the lower right and slows down on the point.
      cursorIn(cx, cy, t, dur = 0.9) {
        point = [cx, cy];
        tl.set(cursor, { x: 1960, y: 1120, opacity: 1, scale: 1 }, t);
        glide(at(view, cx, cy), t, dur);
        return k;
      },
      cursorTo(cx, cy, t, dur = 0.7) {
        point = [cx, cy];
        glide(at(view, cx, cy), t, dur);
        return k;
      },
      // A click: a short press, nothing more.
      click(t) {
        tl.to(cursor, { scale: 0.86, duration: 0.08, yoyo: true, repeat: 1, ease: "power1.inOut" }, t);
        return k;
      },
      cursorOut(t) {
        point = null;
        tl.to(cursor, { opacity: 0, duration: 0.25, ease: "power2.out" }, t);
        return k;
      },
      // Reveals region r of the capture from left to right, as the application draws it: a mask of the card's colour
      // over r, put there at `from`, withdraws to the right from t.
      reveal(r, t, dur = 0.9, color = "#fff", from = t) {
        const m = el("div", "film-mask", page);
        box(m, { x: r.x - 2, y: r.y - 2, w: r.w + 4, h: r.h + 4 });
        m.style.background = color;
        overlays.push(m);
        tl.set(m, { opacity: 1, clipPath: "inset(0px 0px 0px 0%)" }, from);
        tl.to(m, { clipPath: "inset(0px 0px 0px 100%)", duration: dur, ease: "expo.out" }, t);
        return k;
      },
      // An accent band over a row of the capture, the moment it matters.
      band(r, t) {
        const b = el("div", "film-band", page);
        box(b, r);
        overlays.push(b);
        tl.fromTo(b, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: "power2.out" }, t);
        return k;
      },
      // A card with lines of code (a request and its real answer) that opens from region r of the capture.
      // `lines` are HTML strings; those whose index is in `highlight` take the accent.
      card({ request, status, lines, highlight = [] }, r, tIn) {
        const c = el("div", "film-card", stage);
        el("div", "film-req", c, `<span>${request}</span><em>${status}</em>`);
        const lineEls = lines.map((line, i) => {
          const e = el("div", "film-line", c, line);
          if (highlight.includes(i)) e.classList.add("hl");
          return e;
        });
        const height = 88 + 83 + lines.length * 40;
        const frame = { left: 260, top: Math.round((1080 - height) / 2 - 50), width: 1400, height };
        Object.assign(c.style, { top: `${frame.top}px`, height: `${height}px` });
        const a = at(view, r.x, r.y);
        const b = at(view, r.x + r.w, r.y + r.h);
        const inset = [a.y - frame.top, frame.left + frame.width - b.x, frame.top + frame.height - b.y, a.x - frame.left]
          .map((v) => `${Math.max(0, v)}px`).join(" ");
        tl.fromTo(c, { clipPath: `inset(${inset} round 8px)`, opacity: 0 },
          { clipPath: "inset(0px 0px 0px 0px round 22px)", opacity: 1, duration: 0.7, ease: "power3.inOut" }, tIn);
        tl.to(camera, { opacity: 0.3, filter: "blur(8px)", duration: 0.5, ease: "power2.inOut" }, tIn);
        tl.fromTo(lineEls, { opacity: 0 }, { opacity: 1, duration: 0.2, stagger: 0.045, ease: "power2.out" }, tIn + 0.5);
        const hl = lineEls.filter((e) => e.classList.contains("hl"));
        if (hl.length) {
          tl.fromTo(hl, { backgroundColor: "rgba(18,75,255,0)", color: "#18181b" },
            { backgroundColor: "rgba(18,75,255,0.08)", color: "#124bff", duration: 0.4, ease: "power2.out" }, tIn + 0.7 + lines.length * 0.045);
        }
        return k;
      },
      // A caption: one sentence, word by word, held still until it goes.
      caption(text, tIn, tOut) {
        const c = el("div", "film-cap", stage, `<b>${words(text)}</b>`);
        tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "power2.out" }, tIn);
        tl.fromTo(c.querySelectorAll("b span"), { opacity: 0, y: 6 }, { opacity: 1, y: 0, duration: 0.35, stagger: 0.05, ease: "power3.out" }, tIn + 0.05);
        tl.to(c, { opacity: 0, duration: 0.3, ease: "power2.in" }, tOut);
        return k;
      },
    };
    tl.set(cursor, { opacity: 0, x: 1960, y: 1120 }, 0);
    k.show(shots[0], 0);
    return k;
  }

  window.Film = { scene, cam, at, mid, rects };
})();
