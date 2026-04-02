(() => {
  if (window.__prototypeBannerInitialized) return;
  window.__prototypeBannerInitialized = true;

  // Find the banner element the page author placed.
  let banner = document.getElementById("prototype-banner");
  if (!banner) {
    return;
  }

  banner.setAttribute("role", "status");
  banner.setAttribute("aria-label", "Prototype warning");

  const isCollapsible = banner.dataset.collapsible === "true";

  if (isCollapsible) {
    // Expanded: tall banner that auto-collapses after a delay.
    banner.innerHTML = `
      <a href="/">Home</a>
      <span>&#9888;&nbsp; Prototype</span>
      <span>For exploration only \u2014 not for clinical or production use</span>
    `;

    let COLLAPSE_DELAY_MS = 5000;
    const TRIGGER_Y_PX = 12;
    let collapsed = false;

    function collapse() {
      collapsed = true;
      banner.classList.add("pbx-collapsed");
    }

    function expand() {
      if (!collapsed) return;
      collapsed = false;
      banner.classList.remove("pbx-collapsed");
    }

    // Starts expanded, then collapses after a delay of at lesat 5s. Doesn't collapse
    // if the user is hovering over it. After the initial collapse it expands again
    // if the user moves their mouse out of the window or hovers over the banner. When the
    // user returns to the window after mouseleave the banner collapses again after a 500ms delay
    // unless they're hovering over it.
    let collapseTimeout;
    function scheduleCollapse() {
      clearTimeout(collapseTimeout);
      collapseTimeout = setTimeout(() => {
        COLLAPSE_DELAY_MS = 150; // After the first collapse, subsequent collapses happen after a shorter delay.
        if (!banner.matches(":hover") && document.documentElement.matches(":hover")) {
          collapse();
        } else {
          setTimeout(() => {
            scheduleCollapse();
          }, 100);
        }
      }, COLLAPSE_DELAY_MS);
    }

    banner.addEventListener("mouseenter", () => {
      expand();
    });
    banner.addEventListener("mouseleave", () => {
      scheduleCollapse();
    });
    document.documentElement.addEventListener("mouseleave", () => {
      console.log("Mouse left window, expanding banner");
      expand();
    });
    document.documentElement.addEventListener("mouseenter", () => {
      console.log("Mouse entered window, scheduling collapse");
      scheduleCollapse();
    });
    // Also detect mouse approaching top of window to re-expand collapsed banner
    document.addEventListener("mousemove", (e) => {
      if (collapsed && e.clientY <= TRIGGER_Y_PX) {
        expand();
      }
    });

    // Start the initial collapse timer.
    scheduleCollapse();
  } else {
    // Standard: thin always-visible banner.
    banner.innerHTML = `
      <a href="/">Home</a>
      <span>Prototype</span>
      <span>\u2014 for exploration only \u00b7 not production-ready</span>
    `;
  }
})();
