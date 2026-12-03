/* Modal navigation drawer behaviour for compact windows.
 *
 * Material 3 changes the navigation *component* with the window size class.
 * The rail and the standard drawer are always visible and need no script --
 * CSS handles both. Only the compact case is interactive, and only there does
 * the drawer become a modal dialog.
 *
 * The ARIA has to follow the window class, not just the CSS: a rail that is
 * permanently on screen must not claim to be a dialog, and must not trap
 * focus. So the modal attributes are applied and removed as the breakpoint
 * crosses, rather than being baked into the markup.
 */
(function () {
  "use strict";

  var drawer = document.querySelector("[data-m3-nav]");
  var toggle = document.querySelector("[data-m3-nav-toggle]");
  var scrim = document.querySelector("[data-m3-nav-scrim]");
  if (!drawer || !toggle || !scrim) return;

  /* The region to make inert while the drawer is modal. The two apps name
     it differently, so this takes the first that matches rather than
     assuming one id. */
  var main =
    document.getElementById("main-content") ||
    document.querySelector("main.admin-main") ||
    document.querySelector("main");
  var compact = window.matchMedia("(max-width: 599px)");
  var FOCUSABLE =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]),' +
    ' textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  function isOpen() {
    return document.body.classList.contains("m3-nav-open");
  }

  function focusables() {
    return Array.prototype.filter.call(
      drawer.querySelectorAll(FOCUSABLE),
      function (el) { return el.offsetParent !== null; }
    );
  }

  function open() {
    if (!compact.matches || isOpen()) return;
    document.body.classList.add("m3-nav-open");
    document.body.style.overflow = "hidden";
    scrim.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
    toggle.setAttribute("aria-label", "Close navigation menu");
    // Nothing behind the drawer should be reachable while it is modal.
    if (main) main.inert = true;
    var first = focusables()[0];
    if (first) first.focus();
  }

  function close(returnFocus) {
    if (!isOpen()) return;
    document.body.classList.remove("m3-nav-open");
    document.body.style.overflow = "";
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-label", "Open navigation menu");
    if (main) main.inert = false;
    // Let the slide-out finish before the scrim stops painting.
    window.setTimeout(function () {
      if (!isOpen()) scrim.hidden = true;
    }, 200);
    if (returnFocus) toggle.focus();
  }

  function trap(event) {
    if (event.key !== "Tab" || !isOpen()) return;
    var items = focusables();
    if (!items.length) return;
    var first = items[0];
    var last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  /* The drawer is only a dialog while it is modal. At rail and standard-drawer
     widths it is a permanent landmark, and calling it a dialog there would
     mislead a screen reader. */
  function applyMode() {
    if (compact.matches) {
      drawer.setAttribute("role", "dialog");
      drawer.setAttribute("aria-modal", "true");
    } else {
      drawer.removeAttribute("role");
      drawer.removeAttribute("aria-modal");
      close(false);
    }
  }

  toggle.addEventListener("click", function () {
    isOpen() ? close(true) : open();
  });

  scrim.addEventListener("click", function () { close(true); });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") close(true);
    trap(event);
  });

  /* Following a destination closes the drawer: the page is changing, and
     leaving it open over the new page would be wrong. */
  drawer.addEventListener("click", function (event) {
    if (event.target.closest("a[href]")) close(false);
  });

  if (compact.addEventListener) {
    compact.addEventListener("change", applyMode);
  } else if (compact.addListener) {
    compact.addListener(applyMode);
  }

  applyMode();
})();

/* Top app bar navigation icon.
 *
 * The Ethics form pages are sub-pages of a multi-step flow whose app bar held
 * only a Logout action, so nothing in the chrome went back. Material 3 keeps a
 * leading slot for exactly this.
 *
 * The control is only shown when there is somewhere to go: a button that does
 * nothing is worse than no button. history.length is a weak signal but it is
 * the one the browser gives, and the referrer check covers the common case of
 * arriving from another page of the same site.
 */
(function () {
  "use strict";

  var back = document.querySelector("[data-m3-appbar-back]");
  if (!back) return;

  var sameOrigin = false;
  try {
    sameOrigin =
      !!document.referrer &&
      new URL(document.referrer).origin === window.location.origin;
  } catch (e) {
    sameOrigin = false;
  }

  if (!sameOrigin && window.history.length <= 1) {
    back.hidden = true;
    return;
  }

  back.addEventListener("click", function () {
    window.history.back();
  });
})();
