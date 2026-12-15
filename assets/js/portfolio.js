// Tema claro/oscuro, filtro del portfolio, vídeo de las tarjetas y botones de copiar. Sin dependencias.
(function () {
  "use strict";

  var raiz = document.documentElement;
  var lista = function (sel, base) { return Array.prototype.slice.call((base || document).querySelectorAll(sel)); };
  var sinMovimiento = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // --- Tema ---
  function ponerTema(t) {
    raiz.setAttribute("data-tema", t);
    try { localStorage.setItem("tema", t); } catch (e) {}
    document.dispatchEvent(new CustomEvent("tema", { detail: t }));
  }
  var boton = document.querySelector(".cambiar-tema");
  if (boton) {
    boton.addEventListener("click", function () {
      ponerTema(raiz.getAttribute("data-tema") === "claro" ? "oscuro" : "claro");
    });
  }

  // --- Copiar bloques de código ---
  lista(".copiar").forEach(function (b) {
    b.addEventListener("click", function () {
      var pre = b.parentNode.querySelector("pre");
      if (!pre || !navigator.clipboard) return;
      navigator.clipboard.writeText(pre.textContent).then(function () {
        var antes = b.textContent;
        b.textContent = b.getAttribute("data-copiado") || "✓";
        setTimeout(function () { b.textContent = antes; }, 1600);
      });
    });
  });

  // --- Vídeo de la página de proyecto: sin reproducción automática si se pide menos movimiento ---
  if (sinMovimiento) {
    lista(".proyecto-media video").forEach(function (v) {
      v.removeAttribute("autoplay"); v.pause(); v.controls = true;
    });
  }

  // --- Vídeo de las tarjetas: al pasar el ratón o al enfocarlas; las destacadas, al verse ---
  function reproducir(t) {
    var media = t.querySelector(".tarjeta-media");
    if (!media) return;
    var v = media.querySelector("video");
    if (!v) {
      v = document.createElement("video");
      v.muted = true; v.loop = true; v.playsInline = true;
      v.setAttribute("muted", ""); v.setAttribute("playsinline", "");
      v.preload = "auto";
      v.src = t.getAttribute("data-video");
      v.addEventListener("playing", function () { v.classList.add("sonando"); t.classList.add("reproduciendo"); });
      media.appendChild(v);
    }
    var p = v.play();
    if (p && p.catch) p.catch(function () {});
  }
  function parar(t) {
    var v = t.querySelector(".tarjeta-media video");
    if (v) { v.pause(); v.classList.remove("sonando"); }
    t.classList.remove("reproduciendo");
  }
  var conVideo = lista(".tarjeta[data-video]");
  var conRaton = window.matchMedia && window.matchMedia("(hover: hover)").matches;
  conVideo.forEach(function (t) {
    if (conRaton) {
      t.addEventListener("mouseenter", function () { reproducir(t); });
      t.addEventListener("mouseleave", function () { if (!t.hasAttribute("data-auto")) parar(t); });
    }
    t.addEventListener("focus", function () { reproducir(t); });
    t.addEventListener("blur", function () { if (!t.hasAttribute("data-auto")) parar(t); });
  });
  if (!sinMovimiento && "IntersectionObserver" in window) {
    var vista = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (e.isIntersecting) { e.target.setAttribute("data-auto", ""); reproducir(e.target); }
        else { e.target.removeAttribute("data-auto"); parar(e.target); }
      });
    }, { threshold: 0.6 });
    // Las destacadas siempre; en pantallas táctiles, todas (no hay ratón que pasar)
    conVideo.forEach(function (t) {
      if (!conRaton || t.classList.contains("tarjeta-grande")) vista.observe(t);
    });
  }

  // --- Filtro ---
  var portfolio = document.querySelector(".portfolio");
  var caja = document.getElementById("filtro-texto");
  if (!portfolio || !caja) return;

  var chips = lista(".filtro-chip");
  var tarjetas = lista(".categoria:not(.destacados) .tarjeta", portfolio);
  var filas = lista(".paquetes tr[data-texto]", portfolio);
  var secciones = lista(".categoria:not(.destacados)", portfolio);
  var destacados = portfolio.querySelector(".destacados");
  var vacio = document.getElementById("filtro-vacio");
  var activos = {};

  // Minúsculas y sin tildes, para que "partícula" encuentre "particulas"
  function normalizar(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }

  function coincide(el, palabras, etiquetas) {
    var texto = normalizar(el.getAttribute("data-texto") || el.textContent);
    var tags = " " + (el.getAttribute("data-tags") || "") + " ";
    for (var i = 0; i < palabras.length; i++) if (texto.indexOf(palabras[i]) < 0) return false;
    for (var j = 0; j < etiquetas.length; j++) if (tags.indexOf(" " + etiquetas[j] + " ") < 0) return false;
    return true;
  }

  function aplicar() {
    var palabras = normalizar(caja.value).split(/\s+/).filter(Boolean);
    var etiquetas = Object.keys(activos);
    var filtrando = palabras.length > 0 || etiquetas.length > 0;
    var hay = 0;
    tarjetas.concat(filas).forEach(function (el) {
      var ok = coincide(el, palabras, etiquetas);
      el.hidden = !ok;
      if (ok) hay++;
    });
    secciones.forEach(function (s) {
      s.hidden = !s.querySelector(".tarjeta:not([hidden]), tr[data-texto]:not([hidden])");
    });
    // Los destacados repiten tarjetas: solo se enseñan sin filtro
    if (destacados) destacados.hidden = filtrando;
    if (vacio) vacio.hidden = hay > 0;
  }

  caja.addEventListener("input", aplicar);
  chips.forEach(function (c) {
    c.addEventListener("click", function () {
      var t = c.getAttribute("data-tag");
      if (activos[t]) delete activos[t]; else activos[t] = true;
      c.setAttribute("aria-pressed", activos[t] ? "true" : "false");
      aplicar();
    });
  });
})();
