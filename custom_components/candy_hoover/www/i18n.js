// Picks the language of the card's own texts and fills them in.
import en from "./i18n-en.js?v=0.4.0";
import pt from "./i18n-pt.js?v=0.4.0";

const TEXTS = { en, pt };

/** The language of the card's texts for a Home Assistant language code. */
export function pickLanguage(language) {
  return typeof language === "string" && language.toLowerCase().startsWith("pt") ? "pt" : "en";
}

/** The text for a key, with each {name} replaced by vars[name]. */
export function t(language, key, vars = {}) {
  const text = TEXTS[pickLanguage(language)][key] ?? en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match));
}
