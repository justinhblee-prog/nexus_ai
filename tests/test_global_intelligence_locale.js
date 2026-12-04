"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const source = fs.readFileSync(
  path.join(__dirname, "..", "frontend", "global-intelligence.js"),
  "utf8",
);

function loadFormatters(locale) {
  const window = { NEXUS_I18N: { getLocale: () => locale } };
  vm.runInNewContext(source, { window, Intl, URL });
  return window.NexusGlobalIntelligence;
}

test("global intelligence compact numbers follow selected workspace locale", () => {
  const korean = loadFormatters("ko");
  const english = loadFormatters("en");
  const japanese = loadFormatters("ja");

  assert.notEqual(korean.formatNumber(12500), english.formatNumber(12500));
  assert.equal(english.formatNumber(12500), new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(12500));
  assert.equal(japanese.formatNumber(12500), new Intl.NumberFormat("ja-JP", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(12500));
});

test("global intelligence percentages preserve missing values and precision", () => {
  const english = loadFormatters("en");
  const korean = loadFormatters("ko");

  assert.equal(english.formatPercent(null), "—");
  assert.equal(english.formatPercent(""), "—");
  assert.equal(english.formatPercent(0), "0.0%");
  assert.equal(english.formatPercent(1.25), "+1.3%");
  assert.equal(english.formatPercent(-1.25), "-1.3%");
  assert.equal(korean.formatPercent(1.25), "+1.3%");
});
