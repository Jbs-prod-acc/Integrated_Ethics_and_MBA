"""WCAG contrast audit, measured in the browser rather than read off the CSS.

Static analysis of app.css cannot answer this. Which declaration wins depends
on the cascade across three stylesheets, and the background a label actually
sits on usually comes from an ancestor, not from its own rule. Both of those
are only knowable once the page is rendered -- so this walks the live DOM,
resolves each text node's effective background by climbing until it finds an
opaque one, and measures.

It exists because the migration found real failures that no amount of reading
the CSS would have surfaced: white nav labels on the brand fill at 2.67:1, and
a count badge rendered white-on-white.
"""

import pytest

from .conftest import sign_in

# WCAG 2.1 AA: 4.5:1 for body text, 3:1 once text is large (>=24px, or >=18.66px
# when bold). Non-text UI is out of scope here -- this only looks at text.
AA_BODY = 4.5
AA_LARGE = 3.0

AUDIT_JS = r"""
() => {
  const parse = (c) => {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(s => parseFloat(s.trim()));
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const over = (fg, bg) => ({
    r: fg.r * fg.a + bg.r * (1 - fg.a),
    g: fg.g * fg.a + bg.g * (1 - fg.a),
    b: fg.b * fg.a + bg.b * (1 - fg.a),
    a: 1,
  });
  const lum = (c) => {
    const f = (v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const ratio = (a, b) => {
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  };

  // Climb to the first opaque background, compositing translucent layers on
  // the way. Returns null if a gradient or image is in play, because then the
  // colour behind the text varies across the element and a single number
  // would be a fiction.
  const backdrop = (el) => {
    let stack = [], node = el;
    while (node && node.nodeType === 1) {
      const s = getComputedStyle(node);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
      const c = parse(s.backgroundColor);
      if (c && c.a > 0) {
        stack.push(c);
        if (c.a === 1) {
          let acc = stack.pop();
          while (stack.length) acc = over(stack.pop(), acc);
          return acc;
        }
      }
      node = node.parentElement;
    }
    let acc = { r: 255, g: 255, b: 255, a: 1 };
    while (stack.length) acc = over(stack.pop(), acc);
    return acc;
  };

  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    // Only elements with their own visible text.
    const own = [...el.childNodes]
      .filter(n => n.nodeType === 3)
      .map(n => n.textContent.trim())
      .join('');
    if (!own) continue;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none') continue;
    if (parseFloat(s.opacity) < 0.1) continue;
    const box = el.getBoundingClientRect();
    if (box.width < 1 || box.height < 1) continue;

    const fg = parse(s.color);
    const bg = backdrop(el);
    if (!fg || !bg) continue;
    const ink = fg.a < 1 ? over(fg, bg) : fg;

    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);

    out.push({
      ratio: Math.round(ratio(ink, bg) * 100) / 100,
      need: large ? 3.0 : 4.5,
      tag: el.tagName.toLowerCase(),
      cls: (el.getAttribute('class') || '').slice(0, 60),
      text: own.slice(0, 40),
      size, weight,
    });
  }
  return out;
}
"""

# (label, email, system, path-after-login or None to stay put)
#
# Both apps are covered. The Ethics dashboards are the reason this file earns
# its keep: they were carrying 42 failures between them, every one of them a
# variation on white text over the brand fill, and none of them visible in any
# single stylesheet.
SURFACES = [
    ("login", None, None, "/login"),
    ("mba_student", "workflow.student@demo.test", "mba", None),
    ("mba_admin", "workflow.mainadmin@demo.test", "mba", None),
    ("ethics_student", "student.ethics@demo.test", "ethics", None),
    ("ethics_chair", "workflow.mainadmin@demo.test", "ethics", None),
    ("ethics_reviewer", "workflow.reviewer@demo.test", "ethics", None),
    ("ethics_hdc", "workflow.hdc@demo.test", "ethics", None),
    ("ethics_supervisor", "workflow.supervisor@demo.test", "ethics", None),
]


@pytest.mark.parametrize("label,email,system,path", SURFACES)
def test_text_meets_wcag_aa(page, base_url, label, email, system, path):
    if email:
        sign_in(page, base_url, email, system=system)
    else:
        page.goto(f"{base_url}{path}", wait_until="networkidle")
    page.wait_for_timeout(300)

    results = page.evaluate(AUDIT_JS)
    assert results, f"{label}: audit found no text to measure"

    failures = [r for r in results if r["ratio"] < r["need"]]
    # Worst first: the biggest shortfall is the most legible thing to fix.
    failures.sort(key=lambda r: r["ratio"] - r["need"])
    report = "\n".join(
        f"    {r['ratio']}:1 (needs {r['need']}) "
        f"<{r['tag']} class={r['cls']!r}> {r['text']!r} "
        f"{r['size']}px/{r['weight']}"
        for r in failures[:25]
    )
    assert not failures, (
        f"{label}: {len(failures)} of {len(results)} text elements fail WCAG AA\n"
        f"{report}"
    )
