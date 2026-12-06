/* AC374. Inventarul pentru asocierea controalelor cu destinațiile. Locul din sursă
 * rămâne în raport. Identitatea stabilă folosește funcția și ținta, fără număr de linie. */
const fs = require("node:fs");
const path = require("node:path");
const acorn = require("acorn");
const walk = require("acorn-walk");

function domeniu(parinti) {
  return parinti.flatMap(n => {
    if (n.type === "FunctionDeclaration" && n.id) return [n.id.name];
    if (n.type === "VariableDeclarator" && ["FunctionExpression", "ArrowFunctionExpression"].includes(n.init?.type)) return [n.id.name];
    return [];
  }).join(".");
}
function nodText(src, n) {
  if (!n) return "";
  return n.type === "Literal" ? String(n.value) : src.slice(n.start, n.end).replace(/\s+/gu, " ").trim();
}

function inventar(fisier, nume = path.basename(fisier)) {
  const rez = [], src = fs.readFileSync(fisier, "utf8");
  const ast = acorn.parse(src, {ecmaVersion: "latest", sourceType: "module", locations: true});
  walk.fullAncestor(ast, (n, _st, parinti) => {
    const file = nume, fn = domeniu(parinti);
    const add = (fel, tinta, text, drept = "", linie = n.loc.start.line) => {
      rez.push({fisier:file, linie, functie:fn, fel, tinta, eticheta:text, drept,
                referinta:[file, fn, fel, tinta].join("|")});
    };
    if (n.type === "CallExpression") {
      const c = n.callee, m = c.property?.name, opt = n.arguments;
      if (c.type === "MemberExpression" && ["deschide", "deschideLaFirma", "mergi"].includes(m) && opt.length >= 2) {
        const titlu = opt[m === "deschideLaFirma" ? 1 : 0];
        add("fereastra", m + ":" + nodText(src, titlu), nodText(src, titlu));
      } else if (c.type === "Identifier" && ["deschideActiunea", "fereastra"].includes(c.name)) {
        const titlu = opt[c.name === "deschideActiunea" ? 3 : 0];
        add("fereastra", c.name + ":" + nodText(src, titlu), nodText(src, titlu));
      } else if (m === "setAttribute" && ["data-actiune", "data-actiune-principala"].includes(opt[0]?.value)) {
        add("atribut", nodText(src,c.object) + "." + opt[0].value, "", nodText(src,opt[1]));
      }
    } else if (n.type === "AssignmentExpression" && n.left.object?.property?.name === "dataset" &&
               ["actiune","actiunePrincipala"].includes(n.left.property?.name)) {
      add("atribut", nodText(src,n.left), "", nodText(src,n.right));
    }
    const sablon = n.type === "TemplateLiteral";
    if (!sablon && !(n.type === "Literal" && typeof n.value === "string")) return;
    // Un șablon dintr-o expresie interpolată are nodul lui AST. Nu-i citim de două ori butoanele.
    const frag = sablon ? n.quasis.map((q,i) => (q.value.cooked ?? q.value.raw) +
      (i < n.expressions.length ? "￰"+i+"￱" : "")).join("") : n.value;
    if (!/\bdata-actiune(?:\b|-principala)/u.test(frag)) return;
    const dez = s => s.replace(/￰([0-9]+)￱/gu, (_v,i) => "${"+nodText(src,n.expressions[Number(i)])+"}");
    const taguri = [...frag.matchAll(/<([a-z][\w-]*)\b((?:"[^"]*"|'[^']*'|[^"'>])*)>/giu)];
    function atribute(text) {
      const a = {};
      for (const m of text.matchAll(/(?:^|\s)([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/gu))
        a[m[1]] = dez(m[2] ?? m[3] ?? m[4] ?? "");
      return a;
    }
    function emite(tag,attrs,et,loc) {
      const a=atribute(attrs);
      if (!Object.hasOwn(a,"data-actiune") && !Object.hasOwn(a,"data-actiune-principala")) return;
      const drept=a["data-actiune"] || "";
      const clasa=(a.class || "").split(/\s+/u).filter(Boolean).join(".");
      const tinta=a.id ? "#"+a.id : [tag, clasa, drept, et].filter(Boolean).join(" ");
      add("control", tinta, et, drept, n.loc.start.line + frag.slice(0,loc).split("\n").length-1);
    }
    for (const m of taguri) {
      const text=frag.slice(m.index+m[0].length).split(/<\/(?:button|a)>/iu)[0];
      const et = /^(button|a)$/iu.test(m[1]) ? dez(text.replace(/<[^>]*>/gu,"").trim().replace(/\s+/gu," ")).slice(0,200) : "";
      emite(m[1],m[2],et,m.index);
    }
    // Atribute date ca argument separat constructorului de buton, fără un tag HTML în acea valoare.
    const apel=parinti.at(-2);
    if (!taguri.length && apel?.type==="CallExpression" && apel.callee.name==="butonRand" && apel.arguments[1]===n)
      emite("butonRand",frag,nodText(src,apel.arguments[2]),0);
  });
  return rez;
}

function toate(dir, radacina = dir) {
  return fs.readdirSync(dir, {withFileTypes: true})
    .sort((a, b) => a.name < b.name ? -1 : a.name > b.name ? 1 : 0)
    .flatMap(element => {
      const fisier = path.join(dir, element.name);
      if (element.isDirectory()) return toate(fisier, radacina);
      if (!element.name.endsWith(".js")) return [];
      return inventar(fisier, path.relative(radacina, fisier).split(path.sep).join("/"));
    });
}
module.exports = {inventar, toate};
if (require.main === module) process.stdout.write(JSON.stringify(toate(process.argv[2])) + "\n");
