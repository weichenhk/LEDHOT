// Install before the deferred calculator bundle. Copy only a known section,
// never a query string, an arbitrary hash or form state.
(() => {
  const section = () => {
    const hash = location.hash;
    return hash && [...document.querySelectorAll(".jump-list a")].some(a => a.hash === hash)
      ? hash : "";
  };
  function sync() {
    const hash = section();
    for (const link of document.querySelectorAll("[data-translation]")) link.hash = hash;
  }
  function activate(event) {
    const link = event.target.closest?.("[data-translation]");
    if (link) link.hash = section(); // hashchange may still be queued
  }
  document.addEventListener("click", activate, true);
  document.addEventListener("auxclick", activate, true);
  document.addEventListener("DOMContentLoaded", sync, {once: true});
  window.addEventListener("hashchange", sync);
})();
