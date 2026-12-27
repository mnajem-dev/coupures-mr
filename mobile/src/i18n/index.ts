import { createInstance } from "i18next";
import type { AppLanguage } from "@/src/api/types";
import { createStore } from "@/src/store";
import { ar } from "./ar";
import { fr, type TranslationKey } from "./fr";

const i18n = createInstance();
void i18n.init({
  resources: { ar: { translation: ar }, fr: { translation: fr } },
  lng: "fr",
  fallbackLng: "fr",
  // Textes déjà dans l'app : prêts dès le premier affichage.
  initAsync: false,
  // Les clés sont à plat : « login.title » est un nom entier, pas un chemin.
  keySeparator: false,
  nsSeparator: false,
  // React Native n'affiche pas de HTML : échapper abîmerait les apostrophes.
  interpolation: { escapeValue: false },
});

/** Langue de l'app, `fr` par défaut comme dans le contrat. src/language.ts la relit et l'enregistre. */
export const languageStore = createStore<AppLanguage>("fr");

export type Translate = (key: TranslationKey, params?: Record<string, string>) => string;

export const directionOf = (language: AppLanguage) => (language === "ar" ? ("rtl" as const) : ("ltr" as const));

export function useI18n() {
  const language = languageStore.use();
  const t: Translate = (key, params) => i18n.t(key, { ...params, lng: language });
  return { language, t, direction: directionOf(language) };
}
