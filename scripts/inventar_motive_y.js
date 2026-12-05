// T2. Verifică sursa JS, fără a încărca aplicația. Acorn este parserul folosit și de scan_parametri_umbriti.js.
const fs = require("fs");
const acorn = require("acorn");

const randuri = [];
const esteApel = (n, nume) => n?.type === "CallExpression" && n.callee.type === "MemberExpression" &&
  !n.callee.computed && n.callee.property.name === nume;
const literal = (n) => n?.type === "Literal" ? n.value : undefined;
const nume = (n) => n?.type === "Identifier" ? n.name : undefined;

function selectorInFereastra(n, metoda) {
  if (!esteApel(n, metoda)) return "";
  const rad = n.callee.object;
  const f = rad.type === "LogicalExpression" && rad.operator === "||" ? rad.left : rad;
  if (!esteApel(f, "closest") || literal(f.arguments[0]) !== ".fereastra-overlay") return "";
  if (f !== rad && ![nume(f.callee.object), "document"].includes(nume(rad.right))) return "";
  const sel = literal(n.arguments[0]);
  return typeof sel === "string" && /^#[\w-]+$/.test(sel) ? sel.slice(1) : "";
}

function idEliminat(s) {
  if (s.type !== "ForOfStatement") return "";
  const id = selectorInFereastra(s.right, "querySelectorAll");
  const iter = s.left.declarations?.[0]?.id;
  const act = s.body.type === "BlockStatement" && s.body.body.length === 1 ? s.body.body[0] : s.body;
  const apel = act.expression;
  return id && nume(iter) && esteApel(apel, "remove") && nume(apel.callee.object) === nume(iter) ? id : "";
}

function absent(cond, variabile) {
  if (cond.type === "LogicalExpression" && cond.operator === "&&")
    return [...absent(cond.left, variabile), ...absent(cond.right, variabile)];
  if (cond.type !== "UnaryExpression" || cond.operator !== "!") return [];
  const id = selectorInFereastra(cond.argument, "querySelector") || variabile.get(nume(cond.argument));
  return id ? [id] : [];
}

function motiveHTML(text) {
  const rez = [];
  if (!text.includes("ds-motiv-inactiv")) return rez;
  for (const potrivire of text.matchAll(/<[a-zA-Z][\w:-]*\s+(?:"[^"]*"|'[^']*'|[^'"<>])*>/g)) {
    const tag = potrivire[0];
    const atribute = Object.create(null);
    for (const m of tag.matchAll(/\s+([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/g))
      atribute[m[1].toLowerCase()] = m[2] ?? m[3] ?? m[4];
    const clase = (atribute.class || "").split(/\s+/);
    if (clase.includes("ds-motiv-inactiv") && !clase.includes("fj-text") && /^[\w-]+$/.test(atribute.id || ""))
      rez.push([atribute.id, potrivire.index]);
  }
  return rez;
}

function inventariaza(cale) {
  const sursa = fs.readFileSync(cale, "utf8");
  const arbore = acorn.parse(sursa, {ecmaVersion: "latest", sourceType: "module", locations: true});
  function emite(id, linie, forma, sigure) {
    randuri.push([cale, linie, id, forma, sigure.has(id)]);
  }
  function vizita(n, sigure, variabile, clase) {
    if (!n || !n.type) return;
    if (["FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression"].includes(n.type)) {
      vizita(n.body, new Set(), new Map(), new Map());
      return;
    }
    if (n.type === "BlockStatement" || n.type === "Program") {
      const aici = new Set(sigure), vars = new Map(variabile), tipuri = new Map();
      // Cele două atribute ale nodului creat în JS pot fi atribuite în oricare ordine.
      for (const s of n.body) {
        const a = s.expression;
        if (a?.type === "AssignmentExpression" && a.left.property?.name === "className" && typeof literal(a.right) === "string")
          tipuri.set(nume(a.left.object), literal(a.right).split(/\s+/));
      }
      for (const s of n.body) {
        const inceput = randuri.length;
        vizita(s, aici, vars, tipuri);
        // Fiecare remontare trebuie precedată de propria eliminare sau verificare.
        for (let i = inceput; i < randuri.length; i++) aici.delete(randuri[i][2]);
        const atribuire = s.expression;
        if (atribuire?.type === "AssignmentExpression" && nume(atribuire.left)) vars.delete(nume(atribuire.left));
        const id = idEliminat(s);
        if (id) aici.add(id);
        for (const d of s.declarations || []) vars.set(nume(d.id), selectorInFereastra(d.init, "querySelector"));
      }
      return;
    }
    if (n.type === "IfStatement") {
      vizita(n.test, sigure, variabile, clase);
      vizita(n.consequent, new Set([...sigure, ...absent(n.test, variabile)]), variabile, clase);
      vizita(n.alternate, sigure, variabile, clase);
      return;
    }
    if ((n.type === "Literal" && typeof n.value === "string") || n.type === "TemplateLiteral") {
      let val = n.value;
      if (n.type === "TemplateLiteral") {
        val = n.quasis.map((q, i) => {
          const pauza = i ? "\x00" + "\n".repeat(q.loc.start.line - n.quasis[i - 1].loc.end.line) : "";
          return pauza + (q.value.cooked ?? q.value.raw);
        }).join("");
      }
      for (const [id, at] of motiveHTML(val))
        emite(id, n.loc.start.line + val.slice(0, at).split("\n").length - 1, "HTML", sigure);
    }
    if (n.type === "AssignmentExpression" && n.left.property?.name === "id" && typeof literal(n.right) === "string") {
      const cl = clase.get(nume(n.left.object)) || [];
      if (cl.includes("ds-motiv-inactiv") && !cl.includes("fj-text")) emite(literal(n.right), n.loc.start.line, "DOM", sigure);
    }
    // O singură curățare înaintea buclei nu acoperă a doua iterație.
    const inBucla = ["ForStatement", "ForOfStatement", "ForInStatement", "WhileStatement", "DoWhileStatement"].includes(n.type);
    for (const x of Object.values(n)) {
      if (Array.isArray(x)) { for (const y of x) vizita(y, sigure, variabile, clase); }
      else if (x?.type) vizita(x, inBucla && x === n.body ? new Set() : sigure, variabile, clase);
    }
  }
  vizita(arbore, new Set(), new Map(), new Map());
}
for (const cale of process.argv.slice(2)) inventariaza(cale);
process.stdout.write(JSON.stringify(randuri));
