/* Public menu: category filter, live search, reveal animation, image fallback. */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");

  var PLACEHOLDER = "/static/img/placeholder.svg";
  var sections = Array.prototype.slice.call(document.querySelectorAll(".cat-section"));
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip"));
  var search = document.getElementById("search");
  var clearBtn = document.getElementById("search-clear");
  var noResults = document.getElementById("no-results");
  var noResultsTerm = document.getElementById("no-results-term");
  var resetBtn = document.getElementById("no-results-reset");
  var toolbar = document.getElementById("menu-toolbar");
  var activeFilter = "all";

  /* ---- broken image fallback ---- */
  function useFallback(img) {
    if (img.dataset.fallback) return;
    img.dataset.fallback = "1";
    img.src = PLACEHOLDER;
  }
  document.querySelectorAll(".card-media img, .hero-img").forEach(function (img) {
    img.addEventListener("error", function () { useFallback(img); });
    if (img.complete && img.naturalWidth === 0 && img.currentSrc) useFallback(img);
  });

  /* ---- reveal on scroll ---- */
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -40px 0px", threshold: 0.05 });
    cards.forEach(function (card, i) {
      card.classList.add("reveal");
      card.style.transitionDelay = (i % 4) * 60 + "ms";
      io.observe(card);
    });
  }

  /* ---- filtering ---- */
  function normalize(text) {
    return (text || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").trim();
  }

  function apply() {
    var term = normalize(search ? search.value : "");
    var anyVisible = false;

    sections.forEach(function (section) {
      var inFilter = activeFilter === "all" || section.dataset.slug === activeFilter;
      var visibleInSection = 0;
      section.querySelectorAll(".card").forEach(function (card) {
        var match = inFilter && (!term || normalize(card.dataset.search).indexOf(term) !== -1);
        card.hidden = !match;
        if (match) {
          visibleInSection++;
          card.classList.add("is-visible"); // don't keep filtered-in cards invisible
        }
      });
      section.hidden = visibleInSection === 0;
      if (visibleInSection) anyVisible = true;
    });

    if (clearBtn) clearBtn.hidden = !term;
    if (noResults) {
      noResults.hidden = anyVisible || !sections.length;
      if (noResultsTerm) noResultsTerm.textContent = search ? search.value.trim() : "";
    }
  }

  function setFilter(filter) {
    activeFilter = filter;
    chips.forEach(function (chip) {
      var on = chip.dataset.filter === filter;
      chip.classList.toggle("is-active", on);
      chip.setAttribute("aria-selected", on ? "true" : "false");
      if (on && chip.scrollIntoView) chip.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
    });
    apply();
  }

  function scrollToMenuTop() {
    if (!toolbar) return;
    var menuTop = document.getElementById("menu-title");
    var rect = toolbar.getBoundingClientRect();
    var header = document.querySelector(".site-header");
    var headerH = header ? header.offsetHeight : 0;
    // Only scroll when the toolbar is currently stuck (user has scrolled into the menu).
    if (rect.top <= headerH + 1 && menuTop) {
      window.scrollTo({ top: menuTop.getBoundingClientRect().top + window.scrollY - headerH - 10, behavior: "smooth" });
    }
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      if (search && search.value) search.value = "";
      setFilter(chip.dataset.filter);
      scrollToMenuTop();
    });
  });

  if (search) {
    search.addEventListener("input", function () {
      if (search.value && activeFilter !== "all") setFilter("all");
      else apply();
    });
    search.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { search.value = ""; apply(); }
    });
  }
  if (clearBtn) clearBtn.addEventListener("click", function () { search.value = ""; apply(); search.focus(); });
  if (resetBtn) resetBtn.addEventListener("click", function () { search.value = ""; setFilter("all"); });
})();
