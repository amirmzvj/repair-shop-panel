(function () {
  "use strict";

  var form = document.querySelector("[data-live-search]");
  var input = document.getElementById("order-search");
  var clearButton = document.getElementById("clear-search");
  var results = document.getElementById("order-results");
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip[data-status], .stat[data-status]"));
  if (!form || !input || !results) return;

  var status = form.dataset.status || "";
  var debounceTimer = null;
  var controller = null;
  var requestSeq = 0;

  function syncClearButton() {
    if (clearButton) clearButton.hidden = input.value.length === 0;
  }

  function syncChips() {
    chips.forEach(function (chip) {
      var active = (chip.dataset.status || "") === status;
      chip.classList.toggle("on", active);
      if (active) chip.setAttribute("aria-current", "true");
      else chip.removeAttribute("aria-current");
    });
  }

  function buildUrl(partial) {
    var params = new URLSearchParams();
    var q = input.value.trim();
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (partial) params.set("partial", "1");
    var query = params.toString();
    return window.location.pathname + (query ? "?" + query : "");
  }

  function runSearch() {
    var seq = ++requestSeq;
    if (controller) controller.abort();
    controller = ("AbortController" in window) ? new AbortController() : null;

    results.classList.add("is-loading");
    results.setAttribute("aria-busy", "true");
    if (!results.querySelector(".skeleton-card")) {
      var sk = document.createElement("div");
      sk.className = "skeleton-wrap"; sk.setAttribute("aria-hidden", "true");
      sk.innerHTML = '<div class="skeleton-card"><i></i><b></b><span></span></div><div class="skeleton-card"><i></i><b></b><span></span></div>';
      results.prepend(sk);
    }

    fetch(buildUrl(true), {
      headers: { "X-Live-Search": "1" },
      credentials: "same-origin",
      signal: controller ? controller.signal : undefined
    })
      .then(function (response) {
        if (!response.ok) throw new Error("search failed: " + response.status);
        return response.text();
      })
      .then(function (html) {
        if (seq !== requestSeq) return; // a newer keystroke already won
        results.innerHTML = html;
        // Keep the address bar shareable/back-button friendly without reloading.
        window.history.replaceState(null, "", buildUrl(false));
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") return;
        if (seq !== requestSeq) return;
        results.innerHTML = '<div class="empty error-state" role="alert"><div class="empty-title">ارتباط برقرار نشد</div><p>جستجو انجام نشد؛ اتصال را بررسی کن و دوباره تلاش کن.</p><button type="button" class="empty-clear" data-retry-search>تلاش دوباره</button></div>';
      })
      .finally(function () {
        if (seq !== requestSeq) return;
        results.classList.remove("is-loading");
        results.removeAttribute("aria-busy");
      });
  }

  function scheduleSearch() {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(runSearch, 250);
  }

  // Live search on every keystroke — including deleting back to an empty
  // box, which restores the full list (within the active status filter)
  // without pressing the search button.
  input.addEventListener("input", function () {
    syncClearButton();
    scheduleSearch();
  });
  // Native clear (×) in type=search fires "search" in some browsers.
  input.addEventListener("search", function () {
    syncClearButton();
    scheduleSearch();
  });

  if (clearButton) {
    clearButton.addEventListener("click", function () {
      input.value = "";
      syncClearButton();
      input.focus();
      runSearch();
    });
  }

  // Status chips and stats cards filter live too (the "all orders" card
  // clears the status), preserving whatever is typed in search.
  chips.forEach(function (chip) {
    chip.addEventListener("click", function (event) {
      event.preventDefault();
      status = chip.dataset.status || "";
      syncChips();
      runSearch();
    });
  });

  // Enter / search button: search immediately instead of reloading.
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    window.clearTimeout(debounceTimer);
    runSearch();
  });

  results.addEventListener("click", function (event) {
    if (event.target.closest("[data-clear-filters]")) {
      input.value = ""; status = ""; syncClearButton(); syncChips(); runSearch(); input.focus();
    }
    if (event.target.closest("[data-retry-search]")) runSearch();
  });

  syncClearButton();
  syncChips();
})();
