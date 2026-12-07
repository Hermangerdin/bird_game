import { test } from "node:test";
import assert from "node:assert/strict";
import { parseCardCode } from "./qr.ts";

test("reads the kvitter:// card code", () => {
  assert.equal(parseCardCode("kvitter://kort/k7f3q"), "k7f3q");
});

test("reads a bare code", () => {
  assert.equal(parseCardCode(" K7F3Q "), "k7f3q");
});

test("rejects anything else", () => {
  assert.equal(parseCardCode("https://example.com/?sound=bird12"), null);
  assert.equal(parseCardCode("kvitter://other/k7f3q"), null);
  assert.equal(parseCardCode("kvitter://kort/k7f3q/extra"), null);
  assert.equal(parseCardCode("Riparia riparia"), null);
  assert.equal(parseCardCode("javascript:alert(1)"), null);
});
