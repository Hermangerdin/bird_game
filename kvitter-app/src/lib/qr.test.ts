import { test } from "node:test";
import assert from "node:assert/strict";
import { parseCardId } from "./qr.ts";

test("reads the address on the printed cards", () => {
  assert.equal(
    parseCardId("https://hermangerdin.github.io/bird_game/?token=secretBirdSound123&sound=bird12"),
    "bird12",
  );
});

test("reads the short kvitter:// code", () => {
  assert.equal(parseCardId("kvitter://kort/bird7"), "bird7");
});

test("reads a bare id", () => {
  assert.equal(parseCardId(" Bird3 "), "bird3");
});

test("strips a .mp3 ending", () => {
  assert.equal(parseCardId("https://example.com/?sound=sound1.mp3"), "sound1");
});

test("rejects anything else", () => {
  assert.equal(parseCardId("https://example.com/"), null);
  assert.equal(parseCardId("kvitter://other/bird1"), null);
  assert.equal(parseCardId("hello world"), null);
  assert.equal(parseCardId("javascript:alert(1)"), null);
});
