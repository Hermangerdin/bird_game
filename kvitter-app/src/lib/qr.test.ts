import { test } from "node:test";
import assert from "node:assert/strict";
import { decodeLatin, parseCardCode } from "./qr.ts";

const TJADER = "VGV0cmFvIHVyb2dhbGx1cw"; // "Tetrao urogallus", URL-safe, no padding

test("reads a bare base64 Latin name", () => {
  assert.equal(parseCardCode(" VGV0cmFvIHVyb2dhbGx1cw== "), TJADER);
  assert.equal(decodeLatin(TJADER), "Tetrao urogallus");
});

test("reads the kvitter:// form", () => {
  assert.equal(parseCardCode("kvitter://kort/VGV0cmFvIHVyb2dhbGx1cw%3D%3D"), TJADER);
});

test("returns URL-safe base64 without padding", () => {
  assert.equal(parseCardCode(btoa("Picus canus")), "UGljdXMgY2FudXM");
  assert.equal(parseCardCode("UGljdXMgY2FudXM="), "UGljdXMgY2FudXM");
});

test("accepts the demo card", () => {
  assert.equal(parseCardCode("demo"), "demo");
  assert.equal(parseCardCode("kvitter://kort/demo"), "demo");
});

test("rejects anything else", () => {
  assert.equal(parseCardCode("https://example.com/?sound=bird12"), null);
  assert.equal(parseCardCode("kvitter://other/" + TJADER), null);
  assert.equal(parseCardCode("kvitter://kort/" + TJADER + "/extra"), null);
  assert.equal(parseCardCode("Riparia riparia"), null);
  assert.equal(parseCardCode("javascript:alert(1)"), null);
  assert.equal(parseCardCode("k7f3q"), null); // old-style random code
  assert.equal(parseCardCode(btoa("ÿþ\u0001\u0002")), null);
});
