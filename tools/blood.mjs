#!/usr/bin/env node
// Check and test BloodCode without a native toolchain, using the Blood compiler
// built for WebAssembly (npm: @sigmasd/blood-wasm, unofficial).
//
//   node tools/blood.mjs            check everything, then test every module
//   node tools/blood.mjs buffer     check and test src/buffer.blood (and check what it uses)
//   node tools/blood.mjs --check    check only
//
// How tests run: the package can only run code through its REPL, which has no
// namespaces. So a module's definitions are entered with `bloodcode.<module>.`
// prefixes removed, after those of the modules it refers to. Two rules follow:
//   * one file per module: src/<module>.blood starts with `namespace bloodcode.<module>`
//   * public names are unique across modules
// A test must start with `test "` in column 0 and end with `}` in column 0.
import { spawn } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { availableParallelism } from "node:os";
import { fileURLToPath } from "node:url";

const SRC = new URL("../src/", import.meta.url);
const REF = /\bbloodcode\.([a-z_]+)\./g;

export function modules(dir = SRC) {
  const out = {};
  for (const f of readdirSync(dir).filter((f) => f.endsWith(".blood")).sort()) {
    const name = f.slice(0, -6);
    const text = readFileSync(new URL(f, dir), "utf8");
    const ns = /^namespace (\S+)/m.exec(text)?.[1];
    if (ns !== `bloodcode.${name}`) throw new Error(`src/${f}: expected "namespace bloodcode.${name}", found ${ns}`);
    out[name] = text;
  }
  return out;
}

/** Splits a module into its definitions and its tests, dropping the namespace line. */
export function split(text) {
  const defs = [], tests = [];
  let test = null;
  for (const [i, line] of text.split("\n").entries()) {
    if (test) {
      test.lines.push(line);
      if (line === "}") test = null;
    } else if (/^test "/.test(line)) {
      test = { name: /^test "((?:[^"\\]|\\.)*)"/.exec(line)?.[1] ?? line, line: i + 1, lines: [line] };
      tests.push(test);
      if (/\}\s*$/.test(line)) test = null; // one-line test
    } else if (!/^namespace /.test(line)) defs.push(line);
  }
  if (test) throw new Error(`test at line ${test.line} has no closing "}" in column 0`);
  return { defs: defs.join("\n"), tests: tests.map((t) => ({ name: t.name, line: t.line, text: t.lines.join("\n") })) };
}

/** `name` and everything it refers to, dependencies first. */
export function order(name, mods, seen = new Set(), out = []) {
  if (seen.has(name)) return out;
  seen.add(name);
  if (!(name in mods)) throw new Error(`no module src/${name}.blood`);
  for (const [, dep] of mods[name].matchAll(REF)) order(dep, mods, seen, out);
  out.push(name);
  return out;
}

const flat = (text) => text.replace(REF, "");

async function compiler() {
  const { load } = await import("@sigmasd/blood-wasm/direct");
  return load();
}

async function check(mods) {
  const files = Object.fromEntries(Object.entries(mods).map(([m, t]) => [`src/${m}.blood`, t]));
  const report = (await compiler()).check(files);
  console.log(report.ok ? `check ok (${Object.keys(mods).length} modules)` : report.text);
  return report.ok;
}

/** Runs every `shards`-th test of a module, starting at `shard`. */
async function testOne(name, mods, shard, shards) {
  const blood = await compiler();
  for (const m of order(name, mods)) {
    const { defs } = split(mods[m]);
    if (!defs.replace(/\/\/.*$/gm, "").trim()) continue;
    const r = blood.evaluate(flat(defs));
    if (r.kind !== "defined") {
      console.log(`FAIL ${name}: could not load ${m}: ${r.text}`);
      return false;
    }
  }
  const tests = split(mods[name]).tests.filter((_, i) => i % shards === shard);
  let failed = 0;
  for (const t of tests) {
    let r;
    try {
      r = blood.evaluate(flat(t.text));
    } catch (e) {
      r = { kind: "failed", text: String(e) };
    }
    if (r.kind !== "pass") {
      failed++;
      console.log(`FAIL src/${name}.blood:${t.line} "${t.name}": ${r.text}${r.printed ? `\n${r.printed}` : ""}`);
    }
  }
  const part = shards > 1 ? ` (part ${shard + 1} of ${shards})` : "";
  console.log(`${failed ? "FAIL" : "ok  "} ${name}: ${tests.length - failed}/${tests.length} tests passed${part}`);
  return !failed;
}

/** Separate processes, because the compiler never frees memory (about 450 MB each). */
function testAll(names) {
  const jobs = Math.min(4, availableParallelism());
  const shards = Math.max(2, Math.floor(jobs / names.length));
  const queue = names.flatMap((n) => Array.from({ length: shards }, (_, i) => [n, i, shards]));
  let ok = true;
  const worker = async () => {
    for (let job; (job = queue.shift()); ) {
      ok = (await new Promise((done) => {
        spawn(process.execPath, [fileURLToPath(import.meta.url), "--one", ...job], { stdio: "inherit" })
          .on("exit", (code) => done(code === 0));
      })) && ok;
    }
  };
  return Promise.all(Array.from({ length: jobs }, worker)).then(() => ok);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const mods = modules();
  let ok;
  if (args[0] === "--one") ok = await testOne(args[1], mods, Number(args[2]), Number(args[3]));
  else {
    const names = args.filter((a) => a !== "--check");
    const wanted = new Set((names.length ? names : Object.keys(mods)).flatMap((n) => order(n, mods)));
    ok = await check(Object.fromEntries([...wanted].map((n) => [n, mods[n]])));
    if (ok && !args.includes("--check")) ok = await testAll(names.length ? names : Object.keys(mods));
  }
  process.exitCode = ok ? 0 : 1;
}
