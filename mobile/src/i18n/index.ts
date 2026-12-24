import type { AppLanguage } from "@/src/api/types";
import { createStore } from "@/src/store";
import { ar } from "./ar";
import { fr, type TranslationKey } from "./fr";

const dictionaries = { ar, fr };

// Langue par défaut du contrat. i18next, le choix au premier lancement et sa mémorisation sont l'issue #20.
export const languageStore = createStore<AppLanguage>("fr");

export type Translate = (key: TranslationKey, params?: Record<string, string>) => string;

export function useI18n() {
  const language = languageStore.use();
  const t: Translate = (key, params = {}) =>
    dictionaries[language][key].replace(/\{\{(\w+)\}\}/g, (_, name: string) => params[name] ?? "");
  return { language, t, direction: language === "ar" ? ("rtl" as const) : ("ltr" as const) };
}
