import { test } from "node:test";
import assert from "node:assert/strict";
import { pickLanguage, t } from "../../custom_components/candy_hoover/www/i18n.js";
import en from "../../custom_components/candy_hoover/www/i18n-en.js";
import pt from "../../custom_components/candy_hoover/www/i18n-pt.js";

test("pickLanguage chooses Portuguese for any pt code and English otherwise", () => {
  assert.equal(pickLanguage("pt-PT"), "pt");
  assert.equal(pickLanguage("pt"), "pt");
  assert.equal(pickLanguage("en-GB"), "en");
  assert.equal(pickLanguage(undefined), "en");
});

test("t fills in the variables", () => {
  assert.equal(t("pt", "ends_at", { time: "11:42" }), "termina às 11:42");
});

test("t falls back to English for other languages", () => {
  assert.equal(t("de", "start"), "Start");
});

test("t returns the key when no language has it", () => {
  assert.equal(t("pt", "no_such_key"), "no_such_key");
});

test("English and Portuguese have the same keys", () => {
  assert.deepEqual(Object.keys(pt).sort(), Object.keys(en).sort());
});
