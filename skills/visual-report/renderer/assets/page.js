(() => {
  const root = document.documentElement;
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

  const openAll = document.querySelector('[data-open-all]');
  openAll?.addEventListener('click', () => {
    const all = [...document.querySelectorAll('details')];
    const open = all.some((d) => !d.open);
    for (const d of all) d.open = open;
    openAll.textContent = open ? 'Close all' : 'Open all';
  });

  for (const list of document.querySelectorAll('ol.steps[data-diagram]')) {
    const id = list.dataset.diagram;
    const svg = document.getElementById(`fig-${id}`)?.querySelector('svg');
    if (!svg) continue;
    const set = (node, on) => {
      const el = node && document.getElementById(`${id}-${node}`);
      if (!el) return;
      el.classList.toggle('hl', on);
      svg.classList.toggle('hl-on', on);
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
