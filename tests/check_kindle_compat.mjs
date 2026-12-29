#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const KINDLE_DIR = path.join(ROOT, "kindle-app");
const failures = [];

function fail(file, detail) {
  failures.push(`${path.relative(ROOT, file)}: ${detail}`);
}

function stripJSCommentsAndStrings(src) {
  let out = "";
  let i = 0;
  while (i < src.length) {
    const ch = src[i];
    const next = src[i + 1];
    if (ch === "/" && next === "/") {
      while (i < src.length && src[i] !== "\n") i++;
      continue;
    }
    if (ch === "/" && next === "*") {
      i += 2;
      while (i < src.length && !(src[i] === "*" && src[i + 1] === "/")) {
        if (src[i] === "\n") out += "\n";
        i++;
      }
      i += 2;
      continue;
    }
    if (ch === '"' || ch === "'") {
      const quote = ch;
      i++;
      while (i < src.length && src[i] !== quote) {
        if (src[i] === "\\") i += 2;
        else i++;
      }
      i++;
      out += '""';
      continue;
    }
    if (ch === "/" && /[=(:,!&|?;\n\[]/.test(out.trimEnd().slice(-1) || "(")) {
      i++;
      while (i < src.length && src[i] !== "/") {
        if (src[i] === "\\") i += 2;
        else if (src[i] === "\n") break;
        else i++;
      }
      i++;
      while (i < src.length && /[gimuy]/.test(src[i])) i++;
      out += "/re/";
      continue;
    }
    out += ch;
    i++;
  }
  return out;
}

function checkKindleJS(raw, label) {
  try {
    new vm.Script(raw, { filename: label });
  } catch (err) {
    fail(label, `Error de sintaxis JS: ${err.message}`);
    return;
  }

  const noComments = raw
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|[^:])\/\/.*$/gm, "$1");
  if (/`/.test(noComments)) {
    fail(label, "Contiene template literals (`...`) prohibidos en ES5.");
  }

  const code = stripJSCommentsAndStrings(raw);
  const rules = [
    { re: /\blet\b/, msg: "Uso de 'let' (ES6+)" },
    { re: /\bconst\b/, msg: "Uso de 'const' (ES6+)" },
    { re: /=>/, msg: "Uso de arrow function '=>' (ES6+)" },
    { re: /\bclass\b/, msg: "Uso de 'class' (ES6+)" },
    { re: /\basync\b/, msg: "Uso de 'async' (ES2017+)" },
    { re: /\bawait\b/, msg: "Uso de 'await' (ES2017+)" },
    { re: /\bPromise\b/, msg: "Uso de 'Promise' (ES6+)" },
    { re: /\bfetch\s*\(/, msg: "Uso de 'fetch()' (usar XMLHttpRequest)" },
    { re: /\.\.\.[A-Za-z_$]/, msg: "Operador spread/rest '...' (ES6+)" },
    { re: /\bfor\s*\([^)]*\bof\b/, msg: "Bucle 'for ... of' (ES6+)" },
    { re: /\bvar\s*[\{\[]/, msg: "Destructuring (ES6+)" },
    { re: /\bObject\.(assign|entries|values|fromEntries|is)\b/, msg: "Object.assign/entries/values incompatible con WebKit antiguo" },
    { re: /\.(includes|startsWith|endsWith|find|findIndex|flat|flatMap|replaceAll|forEach|closest|matches|remove)\s*\(/, msg: "Método moderno ES6+/DOM prohibido" }
  ];

  const lines = code.split("\n");
  lines.forEach((line, idx) => {
    for (const r of rules) {
      if (r.re.test(line)) {
        fail(label, `Línea ${idx + 1}: ${r.msg} -> ${line.trim()}`);
      }
    }
  });
}

function checkKindleCSS(filePath) {
  const raw = fs.readFileSync(filePath, "utf8");
  const clean = raw.replace(/\/\*[\s\S]*?\*\//g, "");

  const rules = [
    { re: /display\s*:\s*(grid|inline-grid)\b/i, msg: "CSS Grid prohibido" },
    { re: /display\s*:\s*(flex|inline-flex)\b/i, msg: "Flexbox prohibido" },
    { re: /\bgrid-[a-z-]+\s*:/i, msg: "Propiedad grid-* prohibida" },
    { re: /(^|[;\s{])(gap|row-gap|column-gap)\s*:/im, msg: "Propiedad gap prohibida" },
    { re: /var\s*\(\s*--/i, msg: "Variables CSS prohibidas" },
    { re: /(linear|radial|conic)-gradient\s*\(/i, msg: "Degradados CSS prohibidos" },
    { re: /\bbox-shadow\s*:/i, msg: "box-shadow prohibido" },
    { re: /\btext-shadow\s*:/i, msg: "text-shadow prohibido" },
    { re: /\btransition(-[a-z]+)?\s*:/i, msg: "transition prohibida" },
    { re: /\banimation(-[a-z]+)?\s*:/i, msg: "animation prohibida" },
    { re: /position\s*:\s*sticky\b/i, msg: "position: sticky incompatible" },
    { re: /rgba?\s*\(/i, msg: "Usar hex puro #FFFFFF / #000000 en lugar de rgb/rgba" }
  ];

  const lines = clean.split("\n");
  lines.forEach((line, idx) => {
    for (const r of rules) {
      if (r.re.test(line)) {
        fail(filePath, `Línea ${idx + 1}: ${r.msg} -> ${line.trim()}`);
      }
    }
  });

  const allowedColors = new Set(["#FFFFFF", "#000000"]);
  const hexMatches = clean.match(/#[0-9a-fA-F]{3,8}\b/g) || [];
  for (const hex of hexMatches) {
    if (!allowedColors.has(hex.toUpperCase())) {
      fail(filePath, `Color ${hex} fuera de paleta estricta E-Ink (#FFFFFF / #000000).`);
    }
  }
}

for (const file of ["app.js", "qr.js"]) {
  const full = path.join(KINDLE_DIR, file);
  checkKindleJS(fs.readFileSync(full, "utf8"), full);
}
checkKindleCSS(path.join(KINDLE_DIR, "style.css"));

const indexHtml = fs.readFileSync(path.join(KINDLE_DIR, "index.html"), "utf8");
for (const m of indexHtml.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)) {
  checkKindleJS(m[1], "kindle-app/index.html#inline-script");
}

if (failures.length > 0) {
  console.error("❌ Fallaron comprobaciones Kindle:");
  for (const f of failures) console.error("  - " + f);
  process.exit(1);
}

console.log("✓ Compatibilidad estricta Kindle Mesquite (ES5, CSS WebKit antiguo, paleta #FFFFFF/#000000) verificada.");
