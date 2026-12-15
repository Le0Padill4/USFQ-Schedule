// Se carga sin «module» en <head> para fijar el tema y el idioma antes de pintar (sin parpadeo).
// Guarda solo preferencias de interfaz en localStorage; nunca datos de la cuenta.
(function () {
  var raiz = document.documentElement;
  var guardado = null;
  try { guardado = localStorage.getItem("usfq-tema"); } catch (e) { /* almacenamiento bloqueado */ }
  var oscuro = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)");
  function aplicar() {
    var pref = guardado === "claro" || guardado === "oscuro" ? guardado : "sistema";
    raiz.dataset.temaPreferido = pref;
    raiz.dataset.tema = pref === "sistema" ? (oscuro && oscuro.matches ? "oscuro" : "claro") : pref;
  }
  aplicar();
  if (oscuro && oscuro.addEventListener) oscuro.addEventListener("change", aplicar);
  window.usfqTema = {
    elegir: function (pref) {
      guardado = pref;
      try { localStorage.setItem("usfq-tema", pref); } catch (e) { /* sin persistencia */ }
      aplicar();
    },
  };
  var idioma = null;
  try { idioma = localStorage.getItem("usfq-idioma"); } catch (e) { /* almacenamiento bloqueado */ }
  if (idioma === "en" || idioma === "es") raiz.lang = idioma;
})();
