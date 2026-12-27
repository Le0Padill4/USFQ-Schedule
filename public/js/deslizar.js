// El gesto solo se inicia en la cabecera. El cuerpo conserva el desplazamiento
// nativo y los controles tienen sus alternativas de pulsación y teclado.
export function deslizarPanel(panel, cabecera, movil, cerrar) {
  let gesto, fin;
  const soltar = () => {
    clearTimeout(fin);
    gesto = null;
    delete panel.dataset.arrastre;
    panel.style.removeProperty("transform");
  };
  cabecera.addEventListener("pointerdown", e => {
    if (!movil.matches || e.pointerType !== "touch" || gesto || e.target.closest("button,a,input")) return;
    clearTimeout(fin);
    const transform = getComputedStyle(panel).transform;
    const y = transform === "none" ? 0 : new DOMMatrixReadOnly(transform).m42;
    gesto = {id: e.pointerId, inicio: e.clientY - y, x: e.clientX, y: e.clientY, t: e.timeStamp};
    panel.dataset.arrastre = "";
    panel.style.transform = `translateY(${y}px)`;
    if (e.isTrusted) cabecera.setPointerCapture(e.pointerId);
  });
  cabecera.addEventListener("pointermove", e => {
    if (gesto?.id !== e.pointerId) return;
    if (e.timeStamp - gesto.t > 75) Object.assign(gesto, {y:e.clientY, t:e.timeStamp});
    const dy = e.clientY - gesto.inicio;
    panel.style.transform = `translateY(${dy > 0 ? dy : dy * .12}px)`;
  });
  cabecera.addEventListener("pointercancel", e => { if (gesto?.id === e.pointerId) soltar(); });
  cabecera.addEventListener("lostpointercapture", e => { if (gesto?.id === e.pointerId) soltar(); });
  cabecera.addEventListener("pointerup", e => {
    if (gesto?.id !== e.pointerId) return;
    const dy = e.clientY - gesto.inicio;
    const velocidad = (e.clientY - gesto.y) / Math.max(1, e.timeStamp - gesto.t);
    const bajar = dy > Math.abs(e.clientX - gesto.x) && (dy > panel.clientHeight * .32 || (dy > 36 && velocidad > .5));
    if (!movil.matches || !bajar) return soltar();
    gesto = null;
    delete panel.dataset.arrastre;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      soltar();
      cerrar();
      return;
    }
    panel.style.transform = "translateY(100%)";
    fin = setTimeout(() => {
      soltar();
      if (panel.isConnected && !panel.hidden && movil.matches) cerrar();
    }, 270);
  });
  return soltar;
}
