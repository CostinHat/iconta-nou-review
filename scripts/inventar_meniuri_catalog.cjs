/* AC374. Citim definițiile meniurilor din interfață, independent de registrul căutării. */
const fs = require("node:fs");
const path = require("node:path");
const acorn = require("acorn");
const walk = require("acorn-walk");

const surse = {
  "cabinet.js": ["DEF", "CARDURI_CONSULTANTA"],
  "admin.js": ["DEF"],
  "asistent.js": ["NODURI"],
  "setari.js": ["sectiuni"],
  "firme.js": ["optiuni"],
  "operatiuni_ecran.js": ["REGISTRU"],
  "ecran_destinatie.js": ["ECRANE"],
};

function proprietate(obiect, nume) {
  return obiect.properties.find(p => p.type === "Property" && (p.key.name || p.key.value) === nume)?.value;
}

// AC713 (C342): o opțiune condiționată de rol stă în listă ca
// `...(conditie ? [opțiuni] : [])`. Ambele ramuri sunt opțiuni reale ale meniului.
function elementeLista(fisier, nume, lista) {
  return lista.elements.flatMap(o => {
    if (o?.type !== "SpreadElement") return [o];
    const arg = o.argument;
    const ramuri = arg.type === "ConditionalExpression" ? [arg.consequent, arg.alternate] : [arg];
    return ramuri.flatMap(r => {
      if (r.type !== "ArrayExpression") throw new Error(fisier + " " + nume + " linia " + o.loc.start.line + ": opțiune condiționată neinventariată");
      return elementeLista(fisier, nume, r);
    });
  });
}

function citeste(fisier, nume, definitie) {
  const intrari = definitie.type === "ObjectExpression"
    ? definitie.properties.map(p => [p.key.name ?? p.key.value, p.value])
    : elementeLista(fisier, nume, definitie).map(o => [proprietate(o, "cheie")?.value, o]);
  return intrari.flatMap(([cheie, obj]) => {
    if (proprietate(obj, "activ")?.value === false) return [];
    const titlu = proprietate(obj, "titlu")?.value;
    if (!cheie || !titlu) throw new Error(fisier + " " + nume + " linia " + obj.loc.start.line + ": definiție fără identitate");
    return [{ sursa: [fisier, nume, cheie].join("/"), titlu }];
  });
}

// În Setări cont, cele trei secțiuni construiesc același meniu din liste
// de opțiuni. Drepturile pot condiționa lista unei secțiuni.
function citesteSectiuni(fisier, nume, expresie) {
  const sectiuni = expresie.callee?.object;
  if (sectiuni?.type !== "ArrayExpression") throw new Error(fisier + ": forma secțiunilor s-a schimbat");
  return sectiuni.elements.flatMap(sectiune => {
    const itemi = proprietate(sectiune, "itemi");
    const liste = itemi?.type === "ConditionalExpression" ? [itemi.consequent, itemi.alternate] : [itemi];
    return liste.flatMap(lista => {
      if (lista?.type !== "ArrayExpression") throw new Error(fisier + ": lista de opțiuni nu a fost inventariată");
      return citeste(fisier, nume, lista);
    });
  });
}

function inventar(director) {
  const randuri = [];
  for (const [fisier, liste] of Object.entries(surse)) {
    const cale = path.join(director, fisier);
    const ast = acorn.parse(fs.readFileSync(cale, "utf8"), {ecmaVersion: "latest", sourceType: "module", locations: true});
    const gasite = new Set();
    walk.ancestor(ast, {
      VariableDeclarator(n, parinti) {
        const nume = n.id.name;
        if (!liste.includes(nume)) return;
        if (fisier === "firme.js" && !parinti.some(p => p.type === "FunctionDeclaration" && p.id.name === "meniuFirma")) return;
        if (gasite.has(nume)) throw new Error(fisier + ": definiție ambiguă " + nume);
        gasite.add(nume);
        const cititor = fisier === "setari.js" ? citesteSectiuni : citeste;
        randuri.push(...cititor(fisier, nume, n.init));
      },
    });
    for (const nume of liste) if (!gasite.has(nume)) throw new Error(fisier + ": lipsește definiția " + nume);
  }
  return randuri;
}

if (require.main === module) process.stdout.write(JSON.stringify(inventar(process.argv[2])) + "\n");
