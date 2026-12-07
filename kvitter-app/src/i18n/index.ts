import { getLocales } from "expo-localization";
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import { en } from "./en";
import { sv } from "./sv";

// Every text in the app lives in sv.ts and en.ts. To add a language, copy
// en.ts, translate it and add it here and on the settings screen.
export function phoneLanguage(): "sv" | "en" {
  const code = getLocales()[0]?.languageCode;
  return code === "sv" ? "sv" : "en";
}

i18n.use(initReactI18next).init({
  resources: { sv: { translation: sv }, en: { translation: en } },
  lng: phoneLanguage(),
  fallbackLng: "sv",
  interpolation: { escapeValue: false },
});

export default i18n;

// 75 → "1:15"
export function formatTime(seconds: number): string {
  const s = Math.max(0, Math.ceil(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
