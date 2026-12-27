import assert from "node:assert/strict";
import { test } from "node:test";
import { order, split } from "./blood.mjs";

test("split separates tests from definitions and keeps line numbers", () => {
  const { defs, tests } = split(`namespace bloodcode.x
fn f() -> u64 { 1 }
test "one line" { assert f() == 1 }
test "with \\"quotes\\"" (seed: u64) {
    if true {
    }
}
fn g() -> u64 { 2 }`);
  assert.equal(defs, "fn f() -> u64 { 1 }\nfn g() -> u64 { 2 }");
  assert.deepEqual(tests.map((t) => [t.name, t.line]), [["one line", 3], ['with \\"quotes\\"', 4]]);
  assert.ok(tests[1].text.endsWith("    }\n}"));
});

test("an unclosed test is an error, not a silently skipped one", () => {
  assert.throws(() => split('test "x" {\n    assert true\n'), /no closing/);
});

test("order puts dependencies first, once, and rejects unknown modules", () => {
  const mods = { a: "bloodcode.b.f() bloodcode.c.g()", b: "bloodcode.c.g()", c: "" };
  assert.deepEqual(order("a", mods), ["c", "b", "a"]);
  assert.throws(() => order("a", { a: "bloodcode.zzz.f()" }), /no module/);
});
