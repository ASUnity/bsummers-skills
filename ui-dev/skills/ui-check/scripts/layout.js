(() => {
  // Layout probe. Evaluate this file's text in each frame as an expression
  // (Playwright: frame.evaluate(text); a JS runner that takes a function: () => <text>).
  // It reads the top document of that frame only, not shadow roots.
  // It returns leads to confirm by eye, not verdicts.
  const root = document.documentElement;
  const vw = root.clientWidth;
  const vh = root.clientHeight;
  const interactive = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=tab],[role=checkbox],[role=radio],[role=switch],[role=menuitem],[tabindex]:not([tabindex="-1"])';

  const shown = el => {
    const r = el.getBoundingClientRect();
    // A 1px box is the visually-hidden pattern for screen-reader text, not a layout fault.
    if (r.width <= 1 || r.height <= 1) return false;
    // Screen-reader-only text and decoration hidden from assistive tech (a watermark) are not layout.
    if (el.closest('.sr-only,[aria-hidden="true"]')) return false;
    if (el.checkVisibility) return el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
    const s = getComputedStyle(el);
    return s.visibility !== 'hidden' && Number(s.opacity) > 0;
  };
  const label = el => {
    const id = el.id ? '#' + el.id : '';
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
    const text = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('alt') || el.getAttribute('placeholder') || '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return el.tagName.toLowerCase() + id + cls + (text ? ` "${text}"` : '');
  };
  const box = r => [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)];
  const clips = s => /hidden|clip|auto|scroll/.test(s.overflowX + ' ' + s.overflowY);
  // A point is seen only if every clipping ancestor of el shows it.
  const seenAt = (el, x, y) => {
    if (x < 0 || y < 0 || x >= vw || y >= vh) return false;
    for (let a = el.parentElement; a && a !== document.body && a !== root; a = a.parentElement) {
      if (!clips(getComputedStyle(a))) continue;
      const r = a.getBoundingClientRect();
      if (x < r.left || x > r.right || y < r.top || y > r.bottom) return false;
    }
    return true;
  };
  // Text, rather than a decorative child, runs past the element's box.
  const textOverflows = el => {
    const r = el.getBoundingClientRect();
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    for (let n = walk.nextNode(), i = 0; n && i < 200; n = walk.nextNode(), i++) {
      if (!n.textContent.trim()) continue;
      range.selectNodeContents(n);
      for (const t of range.getClientRects()) {
        if (t.width && (t.right > r.right + 1 || t.bottom > r.bottom + 1 || t.left < r.left - 1 || t.top < r.top - 1)) return true;
      }
    }
    return false;
  };
  // A link in running text: its nearest block holds at least 20 characters that belong to no control.
  const inRunningText = el => {
    if (!getComputedStyle(el).display.startsWith('inline')) return false;
    let block = el.parentElement;
    while (block && getComputedStyle(block).display.startsWith('inline')) block = block.parentElement;
    if (!block) return false;
    const own = [...block.querySelectorAll(interactive)].reduce((n, c) => n + (c.innerText || '').trim().length, 0);
    return (block.innerText || '').trim().length - own >= 20;
  };
  // Content held inside a box that clips it sideways (a carousel track) cannot widen the page.
  const heldSideways = el => {
    for (let a = el.parentElement; a && a !== document.body && a !== root; a = a.parentElement) {
      if (getComputedStyle(a).overflowX !== 'visible') return true;
    }
    return false;
  };
  // Only what a user can reach is checked for being covered or too small: not aria-hidden or
  // inert content, and nothing behind an open modal dialog.
  let modal = null;
  try { modal = document.querySelector('dialog:modal'); } catch (e) { /* :modal unsupported: no modal check */ }
  const reachable = el => !el.closest('[aria-hidden="true"],[inert]') && (!modal || modal.contains(el));

  const all = [...document.querySelectorAll('body *')].filter(shown);
  const controls = all.filter(el => el.matches(interactive) && reachable(el));
  const htmlCut = /hidden|clip/.test(getComputedStyle(root).overflowX) || /hidden|clip/.test(getComputedStyle(document.body).overflowX);
  const wider = root.scrollWidth > vw + 1 || document.body.scrollWidth > vw + 1;
  const focused = document.activeElement;

  const out = {
    viewport: [innerWidth, innerHeight],
    scroll: [Math.round(scrollX), Math.round(scrollY)],
    focus: focused && focused !== document.body ? label(focused) : 'nothing (normal on load; after an action, focus was lost)',
    sideways: !wider ? 'none' : htmlCut ? 'content cut off at the right edge' : 'page scrolls sideways',
    pastRightEdge: [],
    clipped: [],
    scrollsInside: [],
    covered: [],
    underBars: [],
    smallTargets: [],
  };

  const past = new Set();
  for (const el of all) {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (wider && r.right > vw + 1 && s.position !== 'fixed' && !(el.parentElement && past.has(el.parentElement)) && !heldSideways(el)) {
      past.add(el);
      if (out.pastRightEdge.length < 15) out.pastRightEdge.push({ el: label(el), right: Math.round(r.right) });
    } else if (past.has(el.parentElement)) {
      past.add(el);
    }
    const wide = el.scrollWidth > el.clientWidth + 1;
    const tall = el.scrollHeight > el.clientHeight + 1;
    const sx = wide && /auto|scroll/.test(s.overflowX);
    const sy = tall && /auto|scroll/.test(s.overflowY);
    if (sx || sy) {
      out.scrollsInside.push({ el: label(el), axis: (sx ? 'x' : '') + (sy ? 'y' : ''), box: [el.clientWidth, el.clientHeight], content: [el.scrollWidth, el.scrollHeight] });
    } else if ((wide || tall || s.textOverflow === 'ellipsis') && /hidden|clip/.test(s.overflowX + ' ' + s.overflowY) && textOverflows(el)) {
      out.clipped.push({ el: label(el), box: [el.clientWidth, el.clientHeight], content: [el.scrollWidth, el.scrollHeight] });
    }
  }

  // Layers that paint over a control or text they do not contain. Sticky layers and full-width
  // fixed bars go to underBars: content passing under them while scrolling is normal, so those
  // matter only at rest positions (page top, after a jump to an anchor, end of scroll).
  const targets = all.filter(el => reachable(el) && (el.matches(interactive) || [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())));
  const floating = all.filter(el => {
    const p = getComputedStyle(el).position;
    if (p === 'fixed' || p === 'sticky') return true;
    if (p !== 'absolute' || !el.matches(interactive)) return false;
    // A link stretched over its whole card is the card's click area, not an overlap.
    const holder = el.offsetParent && el.offsetParent.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    return !(holder && r.width * r.height >= 0.9 * holder.width * holder.height);
  });
  for (const f of floating) {
    const fr = f.getBoundingClientRect();
    const p = getComputedStyle(f).position;
    const bar = p === 'sticky' || (p === 'fixed' && fr.width >= 0.9 * vw);
    for (const t of targets) {
      if (f.contains(t) || t.contains(f)) continue;
      const tr = t.getBoundingClientRect();
      const w = Math.min(fr.right, tr.right) - Math.max(fr.left, tr.left);
      const h = Math.min(fr.bottom, tr.bottom) - Math.max(fr.top, tr.top);
      if (w < 2 || h < 2) continue;
      // A button placed inside a text field (clear, reveal, search) is part of that field.
      if (t.matches('input,textarea,select') && fr.left >= tr.left - 1 && fr.right <= tr.right + 1 && fr.top >= tr.top - 1 && fr.bottom <= tr.bottom + 1) continue;
      const x = Math.max(fr.left, tr.left) + w / 2;
      const y = Math.max(fr.top, tr.top) + h / 2;
      if (!seenAt(t, x, y)) continue;
      const top = document.elementFromPoint(x, y);
      if (!top || !f.contains(top) || t.contains(top)) continue;
      const hit = { over: label(f), under: label(t), overlap: [Math.round(w), Math.round(h)] };
      const list = bar ? out.underBars : out.covered;
      if (list.length < 20) list.push(hit);
    }
  }

  // Controls under 24 x 24 CSS px, the WCAG 2.2 AA minimum, after its exceptions: links in
  // running text, native checkboxes and radios left unstyled, and the spacing exception: a 24px
  // circle centred on the control (approximated by a square) meets no other control and no
  // other undersized control's circle.
  const small = r => r.width < 24 || r.height < 24;
  for (const el of controls) {
    const r = el.getBoundingClientRect();
    if (!small(r)) continue;
    if (inRunningText(el) || (el.matches('input[type=checkbox],input[type=radio]') && getComputedStyle(el).appearance !== 'none')) continue;
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    const crowded = controls.some(o => {
      if (o === el || o.contains(el) || el.contains(o)) return false;
      const q = o.getBoundingClientRect();
      if (q.right > cx - 12 && q.left < cx + 12 && q.bottom > cy - 12 && q.top < cy + 12) return true;
      return small(q) && Math.hypot(q.left + q.width / 2 - cx, q.top + q.height / 2 - cy) < 24;
    });
    if (crowded && out.smallTargets.length < 20) out.smallTargets.push({ el: label(el), box: box(r) });
  }
  return out;
})()
