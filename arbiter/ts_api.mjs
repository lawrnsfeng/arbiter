// Run by arbiter's API check (apicheck.py) inside the sandbox: the public exports of one TypeScript project and their
// types, read with the project's own TypeScript compiler. Usage: node ts_api.mjs <project root> <out json>
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const [root, out] = process.argv.slice(2);
const done = (result) => {
  writeFileSync(out, JSON.stringify(result));
  process.exit(0);
};

let ts;
try {
  ts = createRequire(path.join(root, "package.json"))("typescript");
} catch {
  done({ status: "not run: typescript not installed" });
}
const pkg = JSON.parse(readFileSync(path.join(root, "package.json"), "utf8"));
let options = {};
const cfgPath = ts.findConfigFile(root, ts.sys.fileExists, "tsconfig.json");
if (cfgPath) {
  const cfg = ts.readConfigFile(cfgPath, ts.sys.readFile);
  options = ts.parseJsonConfigFileContent(cfg.config ?? {}, ts.sys, path.dirname(cfgPath)).options;
}
const candidates = [];
const types = pkg.types ?? pkg.typings;
if (typeof types === "string") {
  let t = path.resolve(root, types);
  if (options.outDir && options.rootDir) {
    // the published .d.ts lives under outDir; its source is the same path under rootDir
    t = path.join(path.resolve(root, options.rootDir), path.relative(path.resolve(root, options.outDir), t));
  }
  candidates.push(t.replace(/\.d\.ts$/, ".ts"));
}
candidates.push(path.join(root, "src", "index.ts"), path.join(root, "index.ts"));
const entry = candidates.find((c) => existsSync(c));
if (!entry) done({ status: "not run: no entry module" });

const program = ts.createProgram([entry], { ...options, noEmit: true });
const checker = program.getTypeChecker();
const sf = program.getSourceFile(entry);
const mod = sf && checker.getSymbolAtLocation(sf);
if (!mod || typeof checker.getExportsOfModule !== "function") done({ status: "not run: typescript api" });

const exports = {};
for (const exp of checker.getExportsOfModule(mod)) {
  const sym = exp.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(exp) : exp;
  const decl = sym.declarations?.[0];
  if (!decl) continue;
  const value = Boolean(sym.flags & ts.SymbolFlags.Value);
  // shortcut: a class compares as its constructor type (`typeof C`), so a changed member is not seen; compare its
  // instance type when class breaks matter
  const sig = value
    ? checker.typeToString(checker.getTypeOfSymbolAtLocation(sym, decl), undefined, ts.TypeFormatFlags.NoTruncation)
    : decl.getText().replace(/\s+/g, " ");
  const dsf = decl.getSourceFile();
  exports[exp.name] = {
    kind: value ? "value" : "type",
    sig,
    file: path.relative(root, dsf.fileName),
    line: dsf.getLineAndCharacterOfPosition(decl.getStart()).line + 1,
  };
}
done({ status: "ran", exports });
