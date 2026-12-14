// How the card writes times, days, numbers and durations, following the user's profile.

/** Languages whose numbers look as each number format of the profile asks. */
const NUMBER_LANGUAGES = {
  comma_decimal: ["en-US", "en"],
  decimal_comma: ["de", "es", "it"],
  space_comma: ["fr", "sv", "cs"],
  quote_decimal: ["de-CH"],
};

/** The user's profile, with the server's time zone for a profile that asks for it. */
export function localeOf(hass) {
  return { ...hass.locale, server_time_zone: hass.config?.time_zone };
}

/** The time zone to show times in: the server's, or the browser's own (undefined). */
function timeZone(locale) {
  return locale?.time_zone === "server" ? locale.server_time_zone || undefined : undefined;
}

/** Whether the profile asks for a 12-hour clock: true, false, or undefined for the language's own. */
function hour12(locale) {
  switch (locale?.time_format) {
    case "12":
      return true;
    case "24":
      return false;
    case "system":
      return new Intl.DateTimeFormat(undefined, { hour: "numeric" }).resolvedOptions().hour12;
    default:
      return undefined;
  }
}

function dateFormat(locale, options) {
  return new Intl.DateTimeFormat(locale?.language, { ...options, timeZone: timeZone(locale) });
}

/** A time of day in the user's language, clock and time zone. */
export function formatTime(date, locale) {
  const options = { hour: "2-digit", minute: "2-digit" };
  const twelve = hour12(locale);
  if (twelve !== undefined) options.hour12 = twelve;
  return dateFormat(locale, options).format(date);
}

/** A day and a month: "07/12". */
export function formatDay(date, locale) {
  return dateFormat(locale, { day: "numeric", month: "numeric" }).format(date);
}

/** A whole date: "10/12/2026". */
export function formatDate(date, locale) {
  return dateFormat(locale, { day: "numeric", month: "numeric", year: "numeric" }).format(date);
}

/** A short day and a time: "qua., 9/12 · 11:42". */
export function formatDayTime(date, locale) {
  const day = dateFormat(locale, { weekday: "short", day: "numeric", month: "numeric" }).format(date);
  return `${day} · ${formatTime(date, locale)}`;
}

/** The calendar day of a date, as a count of days, in the time zone of the profile. */
function dayNumber(date, locale) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", { year: "numeric", month: "numeric", day: "numeric", timeZone: timeZone(locale) })
      .formatToParts(date)
      .map(({ type, value }) => [type, value]),
  );
  return Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day)) / 86_400_000;
}

/** How many calendar days before now a date is: 0 today, 1 yesterday. */
export function daysBefore(date, now, locale) {
  return dayNumber(now, locale) - dayNumber(date, locale);
}

/** A number with at most one decimal, as the profile writes numbers. */
export function formatNumber(value, locale) {
  const format = locale?.number_format;
  const languages = format === "system" ? undefined : NUMBER_LANGUAGES[format] ?? locale?.language;
  const options = { maximumFractionDigits: 1 };
  if (format === "none") options.useGrouping = false;
  return new Intl.NumberFormat(languages, options).format(value);
}

/** Minutes written as the manufacturer's app does: 0h30, 2h07. */
export function formatDuration(minutes) {
  const whole = Math.max(0, Math.round(minutes));
  return `${Math.floor(whole / 60)}h${String(whole % 60).padStart(2, "0")}`;
}

/** Hours with at most one decimal, as the profile writes numbers: 2,5 h. */
export function formatHours(hours, locale) {
  return `${formatNumber(hours, locale)} h`;
}
