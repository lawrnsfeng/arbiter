(() => {
  const root = document.documentElement;
  root.classList.add('js');
  const KEY = 'visual-report-theme';
  const modes = ['auto', 'light', 'dark'];
  const btn = document.querySelector('[data-theme-toggle]');
  const apply = (m) => {
    if (m === 'auto') delete root.dataset.theme;
    else root.dataset.theme = m;
    if (btn) btn.textContent = `Theme: ${m}`;
  };
  let mode = 'auto';
  try {
    mode = localStorage.getItem(KEY) || 'auto';
  } catch {}
  apply(modes.includes(mode) ? mode : 'auto');
  btn?.addEventListener('click', () => {
    mode = modes[(modes.indexOf(mode) + 1) % modes.length];
    apply(mode);
    try {
      localStorage.setItem(KEY, mode);
    } catch {}
  });

  // how old the data is, so a page opened hours later does not pass for live
  const age = document.querySelector('[data-age]');
  const born = Date.parse(document.querySelector('.updated time')?.getAttribute('datetime') ?? '');
  if (age && !Number.isNaN(born)) {
    const tick = () => {
      const m = Math.max(0, Math.round((Date.now() - born) / 60000));
      age.textContent = ` · ${m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 2880 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`}`;
      age.classList.toggle('old', m >= 60);
    };
    tick();
    setInterval(tick, 60000);
  }

  const openAll = document.querySelector('[data-open-all]');
  openAll?.addEventListener('click', () => {
    const all = [...document.querySelectorAll('details')];
    const open = all.some((d) => !d.open);
    for (const d of all) d.open = open;
    openAll.textContent = open ? 'Close all' : 'Open all';
  });

  for (const list of document.querySelectorAll('ol.steps[data-diagram]')) {
    const id = list.dataset.diagram;
    // a wide graph ships a phone copy too: highlight in every copy, CSS shows one
    const svgs = [...(document.getElementById(`fig-${id}`)?.querySelectorAll('svg') ?? [])];
    if (!svgs.length) continue;
    const set = (node, on) => {
      const els = node ? svgs.flatMap((s) => [...s.querySelectorAll(`[data-node="${CSS.escape(node)}"]`)]) : [];
      if (!els.length) return;
      for (const el of els) el.classList.toggle('hl', on);
      for (const s of svgs) s.classList.toggle('hl-on', on);
    };
    for (const li of list.querySelectorAll('li[data-node]')) {
      const on = () => {
        li.classList.add('on');
        set(li.dataset.node, true);
      };
      const off = () => {
        li.classList.remove('on');
        set(li.dataset.node, false);
      };
      li.addEventListener('mouseenter', on);
      li.addEventListener('mouseleave', off);
      li.addEventListener('focus', on);
      li.addEventListener('blur', off);
    }
  }

  // graph selection: a node shows its links (outgoing solid, incoming dashed), its panel entry and a status line
  const figs = [];
  // @graph and every UML diagram but sequence (its own handler below) share the node selection
  for (const fig of [...document.querySelectorAll('figure.diagram')].filter((f) => f.matches('.fig-graph') || (f.querySelector('svg.vr-uml') && !f.matches('.fig-sequence')))) {
    const svgs = [...fig.querySelectorAll('svg.vr-graph')];
    if (!svgs.length) continue;
    const gid = fig.id.slice(4);
    const status = fig.querySelector('.insp-status');
    const hint = status ? status.textContent : '';
    const nodes = svgs.flatMap((s) => [...s.querySelectorAll('g[data-node]')]);
    const links = svgs.flatMap((s) => [...s.querySelectorAll('[data-from]')]);
    // the copies hold the same edges; describe from one so no name is listed twice
    const edges = [...svgs[0].querySelectorAll('.edge[data-from]')];
    // a @graph names a node from its component panel; a UML diagram from the element's drawn name
    const name = (id) =>
      fig.querySelector(`.comp[data-node="${CSS.escape(id)}"] h3`)?.lastChild?.textContent ??
      svgs[0].querySelector(`[data-node="${CSS.escape(id)}"] :is(.u-name, .u-italic)`)?.textContent ??
      id;
    let current = null;
    const describe = (id) => {
      const out = edges.filter((l) => l.dataset.from === id).map((l) => name(l.dataset.to));
      const inc = edges.filter((l) => l.dataset.to === id).map((l) => name(l.dataset.from));
      const part = (verb, list, look) => (list.length ? `${verb} ${list.length} (${list.join(', ')}), ${look}` : `${verb} none`);
      return `${name(id)}: ${part('sends to', out, 'solid')}; ${part('receives from', inc, 'dashed')}. Esc clears.`;
    };
    const select = (id) => {
      current = id;
      const near = new Set();
      for (const l of links) {
        const out = id !== null && l.dataset.from === id;
        const inc = id !== null && l.dataset.to === id && !out;
        l.classList.toggle('out', out);
        l.classList.toggle('in', inc);
        if (out) near.add(l.dataset.to);
        if (inc) near.add(l.dataset.from);
      }
      for (const n of nodes) {
        const on = n.dataset.node === id;
        n.classList.toggle('sel', on);
        n.classList.toggle('nb', near.has(n.dataset.node));
        n.setAttribute('aria-pressed', String(on));
      }
      for (const s of svgs) s.classList.toggle('sel-on', id !== null);
      fig.classList.toggle('has-sel', id !== null);
      for (const c of fig.querySelectorAll('.comp')) c.classList.toggle('on', c.dataset.node === id);
      if (status) status.textContent = id === null ? hint : describe(id);
    };
    const commit = (id) => {
      select(id);
      try {
        history.replaceState(null, '', id === null ? location.pathname + location.search : `#${gid}-${id}`);
      } catch {}
    };
    for (const n of nodes) {
      n.setAttribute('tabindex', '0');
      n.setAttribute('role', 'button');
      n.setAttribute('aria-pressed', 'false');
      const act = () => commit(current === n.dataset.node ? null : n.dataset.node);
      n.addEventListener('click', act);
      n.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        act();
      });
    }
    fig.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && current !== null) commit(null);
    });
    fig.addEventListener('click', async (e) => {
      const a = e.target.closest('a[data-select]');
      if (a) {
        e.preventDefault();
        commit(a.dataset.select);
        const shown = svgs.find((s) => s.getBoundingClientRect().width > 0) ?? svgs[0];
        shown.querySelector(`[data-node="${CSS.escape(a.dataset.select)}"]`)?.focus({ preventScroll: true });
        return;
      }
      const b = e.target.closest('[data-ask]');
      if (!b) return;
      const entry = b.closest('.comp');
      const about = [...entry.children]
        .filter((c) => !c.matches('button, textarea'))
        .map((c) => c.innerText.trim())
        .join('\n');
      const text = [
        `I am reading the report "${document.querySelector('h1')?.textContent.trim()}" (${location.href.split('#')[0]}).`,
        `In its diagram "${fig.querySelector('figcaption').textContent}", it says this about one component:`,
        '',
        about,
        '',
        'My question: ',
      ].join('\n');
      try {
        await navigator.clipboard.writeText(text);
        b.textContent = 'Copied: paste it into your agent';
      } catch {
        let t = entry.querySelector('textarea.ask-text');
        if (!t) {
          t = document.createElement('textarea');
          t.className = 'ask-text';
          t.readOnly = true;
          t.rows = 8;
          t.setAttribute('aria-label', 'Prompt to copy');
          entry.append(t);
        }
        t.value = text;
        t.select();
        b.textContent = 'Copy the selected prompt';
      }
      setTimeout(() => (b.textContent = 'Ask about this'), 2500);
    });
    figs.push({ fig, select });
  }

  // sequence selection: an actor shows the messages it sends and receives (its activation bars sit inside it);
  // a message shows its two ends, its kind and the fragments around it
  const KIND = { call: 'call, the sender waits for the reply', async: 'async, the sender does not wait', return: 'reply', create: 'create, the target starts here', delete: 'delete, the target ends here' };
  const END = { '*': 'a found or lost end', '[': 'the left frame edge', ']': 'the right frame edge' };
  for (const fig of document.querySelectorAll('figure.fig-sequence')) {
    const svg = fig.querySelector('svg.vr-uml-sequence');
    if (!svg) continue;
    const status = fig.querySelector('.insp-status');
    const hint = status ? status.textContent : '';
    const actors = [...svg.querySelectorAll('g.actor')];
    const msgs = [...svg.querySelectorAll('g.m')];
    const name = (id) => svg.querySelector(`g.actor[data-node="${CSS.escape(id)}"] > text`)?.textContent ?? END[id] ?? id;
    const label = (m) => m.querySelector('.mlabel')?.textContent ?? '';
    const list = (ms) => ms.map((m) => `${m.dataset.n}. ${label(m)}`).join(', ');
    let current = null;
    const describe = (el) => {
      if (el.classList.contains('m')) {
        const d = el.dataset;
        return `Message ${d.n} of ${msgs.length}: ${name(d.from)} → ${name(d.to)}, "${label(el)}" (${KIND[d.kind] ?? d.kind})${d.in ? `, inside ${d.in}` : ''}. Esc clears.`;
      }
      const id = el.dataset.node;
      const out = msgs.filter((m) => m.dataset.from === id);
      const inc = msgs.filter((m) => m.dataset.to === id && m.dataset.from !== id);
      return `${name(id)}: sends ${out.length ? list(out) : 'nothing'}; receives ${inc.length ? list(inc) : 'nothing'}. Esc clears.`;
    };
    const select = (el) => {
      current = el;
      const id = el?.classList.contains('actor') ? el.dataset.node : null;
      const near = new Set();
      for (const m of msgs) {
        const on = m === el || (id !== null && (m.dataset.from === id || m.dataset.to === id));
        m.classList.toggle('on', on);
        m.classList.toggle('sel', m === el);
        if (on) near.add(m.dataset.from).add(m.dataset.to);
      }
      for (const a of actors) {
        a.classList.toggle('sel', a === el);
        a.classList.toggle('nb', near.has(a.dataset.node));
      }
      for (const x of [...actors, ...msgs]) x.setAttribute('aria-pressed', String(x === el));
      svg.classList.toggle('sel-on', el !== null);
      if (status) status.textContent = el === null ? hint : describe(el);
    };
    for (const x of [...actors, ...msgs]) {
      x.setAttribute('tabindex', '0');
      x.setAttribute('role', 'button');
      x.setAttribute('aria-pressed', 'false');
      const act = () => select(current === x ? null : x);
      x.addEventListener('click', act);
      x.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        act();
      });
    }
    fig.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && current !== null) select(null);
    });
  }
  // the hash is the node's element id, so getElementById finds exactly one node in exactly one graph
  const fromHash = () => {
    let h;
    try {
      h = decodeURIComponent(location.hash.slice(1));
    } catch {
      return;
    }
    const node = h ? document.getElementById(h) : null;
    const f = node?.matches('svg.vr-graph g[data-node]') && figs.find((x) => x.fig.contains(node));
    if (f) f.select(node.dataset.node);
  };
  fromHash();
  window.addEventListener('hashchange', fromHash);

  // a link into a fold (a contents entry, a needs "details" link, a #hash) opens that fold and every fold around it
  const target = (hash) => {
    try {
      return hash.length > 1 ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
    } catch {
      return null;
    }
  };
  const reveal = (el) => {
    let opened = false;
    for (let d = el?.closest('details'); d; d = d.parentElement?.closest('details') ?? null) {
      opened ||= !d.open;
      d.open = true;
    }
    return opened;
  };
  document.addEventListener(
    'click',
    (e) => {
      const a = e.target.closest('a[href^="#"]');
      if (a) reveal(target(a.getAttribute('href')));
    },
    true,
  );
  const revealHash = () => {
    const el = target(location.hash);
    if (reveal(el)) el.scrollIntoView();
  };
  revealHash();
  window.addEventListener('hashchange', revealHash);

  // print and PDF show every fold; the reader's open/closed state comes back afterwards
  let closed = [];
  window.addEventListener('beforeprint', () => {
    closed = [...document.querySelectorAll('details:not([open])')];
    for (const d of closed) d.open = true;
  });
  window.addEventListener('afterprint', () => {
    for (const d of closed) d.open = false;
    closed = [];
  });

  // without CSS scroll timelines, mark the tables wider than their box so the scroll hint shows
  if (!CSS.supports('animation-timeline: scroll()')) {
    const mark = () => {
      for (const b of document.querySelectorAll('.tablebox')) {
        const s = b.querySelector('.scroll');
        b.classList.toggle('x', s.scrollWidth > s.clientWidth + 1);
      }
    };
    mark();
    window.addEventListener('resize', mark);
    document.addEventListener('toggle', mark, true);
  }

  // long tables sort by a header: ascending, descending, then the draft's order again. Rows past table-rows sit in
  // the "N more rows" table under it; sorting runs over both, and the first table keeps as many rows as it had.
  for (const box of document.querySelectorAll('.tablebox[data-sort]')) {
    const more = box.nextElementSibling?.matches('details.more') ? box.nextElementSibling.querySelector('tbody') : null;
    const bodies = [box.querySelector('tbody'), more].filter(Boolean);
    const keep = bodies[0].rows.length;
    const rows = bodies.flatMap((b) => [...b.rows]);
    rows.forEach((r, i) => (r.dataset.i = i));
    const ths = [...box.querySelectorAll('thead th')];
    const key = (r, c) => r.cells[c]?.textContent.trim() ?? '';
    const num = (s) => (/^[-−+]?\d/.test(s) ? parseFloat(s.replace('−', '-').replace(/,/g, '')) : NaN);
    ths.forEach((th, c) => {
      if (!th.textContent.trim()) return;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'sort';
      btn.append(...th.childNodes);
      th.append(btn);
      btn.addEventListener('click', () => {
        const next = { none: 'ascending', ascending: 'descending', descending: 'none' }[th.getAttribute('aria-sort') || 'none'];
        for (const t of ths) t.removeAttribute('aria-sort');
        if (next !== 'none') th.setAttribute('aria-sort', next);
        const dir = next === 'descending' ? -1 : 1;
        const sorted = [...rows].sort((a, b) => {
          if (next === 'none') return a.dataset.i - b.dataset.i;
          const [x, y] = [key(a, c), key(b, c)];
          const [nx, ny] = [num(x), num(y)];
          return dir * (Number.isNaN(nx) || Number.isNaN(ny) ? x.localeCompare(y, undefined, { numeric: true }) : nx - ny);
        });
        bodies[0].append(...sorted.slice(0, keep));
        if (more) more.append(...sorted.slice(keep));
      });
    });
  }

  for (const b of document.querySelectorAll('[data-copy]')) {
    b.addEventListener('click', async () => {
      const code = b.parentElement.querySelector('code');
      try {
        await navigator.clipboard.writeText(code.innerText);
        b.textContent = 'Copied';
      } catch {
        b.textContent = 'Select and copy';
      }
      setTimeout(() => (b.textContent = 'Copy'), 1500);
    });
  }
})();
