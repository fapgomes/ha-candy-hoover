import { test } from "node:test";
import assert from "node:assert/strict";
import { daysBefore, formatDay, formatDayTime, formatDuration, formatHours, formatNumber, formatTime, localeOf } from "../../custom_components/candy_hoover/www/format.js";

test("formatDuration writes hours and minutes like the app", () => {
  assert.equal(formatDuration(30), "0h30");
  assert.equal(formatDuration(127), "2h07");
  assert.equal(formatDuration(600), "10h00");
});

test("formatHours uses the decimal mark of the language", () => {
  assert.equal(formatHours(2.5, { language: "pt" }), "2,5 h");
  assert.equal(formatHours(2.5, { language: "en" }), "2.5 h");
  assert.equal(formatHours(3, { language: "pt" }), "3 h");
});

test("formatTime follows a 24-hour setting", () => {
  assert.equal(
    formatTime(new Date(2026, 11, 9, 11, 42), { language: "pt", time_format: "24" }),
    "11:42",
  );
});

test("formatDayTime gives the day and then the time", () => {
  const text = formatDayTime(new Date(2026, 11, 9, 11, 42), { language: "pt", time_format: "24" });
  assert.match(text, /9/);
  assert.match(text, / · 11:42$/);
});

test("numbers follow the number format of the user's profile", () => {
  assert.equal(formatNumber(2.5, { language: "pt", number_format: "language" }), "2,5");
  assert.equal(formatNumber(2.5, { language: "pt", number_format: "comma_decimal" }), "2.5");
  assert.equal(formatNumber(2.5, { language: "en", number_format: "decimal_comma" }), "2,5");
  assert.equal(formatNumber(1234.5, { language: "en", number_format: "space_comma" }).replace(/\s/g, " "), "1 234,5");
  assert.equal(formatNumber(1234.5, { language: "en", number_format: "none" }), "1234.5");
  assert.equal(formatHours(2.5, { language: "pt", number_format: "comma_decimal" }), "2.5 h");
});

// 10:00 UTC is 19:00 in Tokyo, which has no summer time.
const TEN_UTC = new Date(Date.UTC(2026, 11, 9, 10, 0));
const tokyo = (time_zone) => ({ language: "pt", time_format: "24", time_zone, server_time_zone: "Asia/Tokyo" });

test("times are shown in the server's time zone when the profile asks for it", () => {
  assert.equal(formatTime(TEN_UTC, tokyo("server")), "19:00");
  assert.match(formatDayTime(TEN_UTC, tokyo("server")), / · 19:00$/);
  // A local profile keeps the browser's own time zone.
  assert.equal(formatTime(TEN_UTC, tokyo("local")), formatTime(TEN_UTC, { language: "pt", time_format: "24" }));
});

test("a 12-hour profile writes the time with its period", () => {
  assert.match(formatTime(new Date(2026, 11, 9, 15, 5), { language: "en", time_format: "12" }), /^0?3:05\sPM$/);
});

test("localeOf adds the server's time zone to the user's profile", () => {
  const hass = { locale: { language: "pt", time_zone: "server" }, config: { time_zone: "Europe/Lisbon" } };
  assert.deepEqual(localeOf(hass), { language: "pt", time_zone: "server", server_time_zone: "Europe/Lisbon" });
});

test("daysBefore counts calendar days, in the time zone of the profile", () => {
  const now = new Date(2026, 11, 9, 0, 30);
  assert.equal(daysBefore(new Date(2026, 11, 9, 0, 5), now, { language: "pt" }), 0);
  assert.equal(daysBefore(new Date(2026, 11, 8, 23, 50), now, { language: "pt" }), 1);
  assert.equal(daysBefore(new Date(2026, 11, 5, 12, 0), now, { language: "pt" }), 4);
  // 14:30 UTC on the 8th is already the 9th in Tokyo, the same day as 10:00 UTC on the 9th.
  assert.equal(daysBefore(new Date(Date.UTC(2026, 11, 8, 15, 30)), TEN_UTC, tokyo("server")), 0);
});

test("formatDay gives the day and the month", () => {
  assert.equal(formatDay(new Date(2026, 11, 7, 12, 0), { language: "pt" }), "07/12");
  assert.equal(formatDay(new Date(2026, 11, 7, 12, 0), { language: "en" }), "12/7");
});
