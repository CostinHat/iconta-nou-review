(buton) => {
  // Păstrează derularea efectuată de contabil.
  const d = buton.getBoundingClientRect();
  const x = (d.left + d.right)/2, y = (d.top + d.bottom)/2;
  const tinta = document.elementFromPoint(x, y);
  const descrie = el => el && ({
    tag: el.tagName, id: el.id, clase: el.className,
    text: (el.innerText || el.getAttribute("aria-label") || "").trim().slice(0,120)
  });
  const doc = tinta && tinta.closest(".doc-poza");
  return {profil: [innerWidth, innerHeight], dreptunghi: [d.left,d.top,d.right,d.bottom],
    centru: [x,y], tinta: descrie(tinta), in_buton: !!tinta && buton.contains(tinta),
    container_doc_poza: descrie(doc), pozitie_doc_poza: doc && getComputedStyle(doc).position};
}
