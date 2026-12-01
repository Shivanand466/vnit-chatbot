// Main menu: the hamburger below 900 px, and dropdowns that open on click or Enter
// as well as on hover (hover is done in site.css).
(function () {
  var toggle = document.querySelector(".menu-toggle");
  var nav = document.querySelector(".main-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  var buttons = document.querySelectorAll(".menu-button");
  function closeAll(except) {
    buttons.forEach(function (b) {
      if (b !== except) {
        b.parentNode.classList.remove("open");
        b.setAttribute("aria-expanded", "false");
      }
    });
  }
  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      var item = button.parentNode;
      var open = !item.classList.contains("open");
      closeAll(button);
      item.classList.toggle("open", open);
      button.setAttribute("aria-expanded", open ? "true" : "false");
    });
  });
  document.addEventListener("click", function (event) {
    if (!event.target.closest(".menu")) closeAll(null);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      var openItem = document.querySelector(".menu > li.open");
      closeAll(null);
      if (openItem) openItem.querySelector(".menu-button").focus();
    }
  });
})();

// Home page sliders: the photo slider and the congratulations carousel, as on vnit.ac.in.
// Moves on by itself every 5 seconds, but not while the pointer or keyboard focus is on it,
// not while the tab is hidden, and never when the visitor has asked for reduced motion.
(function () {
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function perView(slider) {
    var value = parseFloat(getComputedStyle(slider).getPropertyValue("--per-view"));
    return value > 0 ? value : 1;
  }

  function setUp(slider) {
    var track = slider.querySelector(".slider-track");
    var slides = track.children;
    var dots = slider.querySelectorAll(".slider-dot");
    var index = 0;
    var hovered = false;
    var timer = null;

    function last() { return Math.max(0, slides.length - Math.round(perView(slider))); }

    function show(i) {
      index = i > last() ? 0 : (i < 0 ? last() : i);
      track.style.transform = "translateX(" + (-index * 100 / perView(slider)) + "%)";
      for (var n = 0; n < slides.length; n++) {
        var visible = n >= index && n < index + perView(slider);
        slides[n].setAttribute("aria-hidden", visible ? "false" : "true");
      }
      dots.forEach(function (dot, n) { dot.setAttribute("aria-current", n === index ? "true" : "false"); });
    }

    function tick() {
      if (!hovered && !document.hidden) show(index + 1);
    }

    function start() {
      if (!still && !timer) timer = setInterval(tick, 5000);
    }

    var prev = slider.querySelector(".slider-arrow.prev");
    var next = slider.querySelector(".slider-arrow.next");
    if (prev) prev.addEventListener("click", function () { show(index - 1); });
    if (next) next.addEventListener("click", function () { show(index + 1); });
    dots.forEach(function (dot, n) { dot.addEventListener("click", function () { show(n); }); });
    slider.addEventListener("mouseenter", function () { hovered = true; });
    slider.addEventListener("mouseleave", function () { hovered = false; });
    slider.addEventListener("focusin", function () { hovered = true; });
    slider.addEventListener("focusout", function () { hovered = false; });
    window.addEventListener("resize", function () { show(index); });
    show(0);
    start();
  }

  document.querySelectorAll("[data-slider]").forEach(setUp);
})();
