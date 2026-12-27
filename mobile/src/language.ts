import AsyncStorage from "@react-native-async-storage/async-storage";
import { reloadAppAsync } from "expo";
import { I18nManager } from "react-native";
import type { AppLanguage } from "@/src/api/types";
import { directionOf, languageStore } from "@/src/i18n";
import { createStore } from "@/src/store";

const LANGUAGE_KEY = "@coupures/language";
/** Langue pour laquelle l'app s'est déjà rechargée : évite de recharger en boucle. */
const RELOAD_KEY = "@coupures/direction-reload";
const RELOAD_TIMEOUT = 3000;

/**
 * unknown : rien n'est encore lu, on n'affiche rien plutôt qu'un texte dans la mauvaise langue.
 * known : langue connue, le démarrage continue. choosing : premier lancement. ready : l'app peut s'afficher.
 */
export const languageStatusStore = createStore<"unknown" | "known" | "choosing" | "ready">("unknown");

let lastWrite: Promise<void> = Promise.resolve();
let stopSaving = () => {};
let onChosen = (_: AppLanguage) => {};

/** Sens natif (en-tête, gestes, fenêtres du système). React Native ne l'applique qu'au prochain chargement. */
function setNativeDirection(language: AppLanguage) {
  const rtl = directionOf(language) === "rtl";
  // allowRTL(false) : le français reste de gauche à droite même sur un téléphone réglé en arabe.
  I18nManager.allowRTL(rtl);
  I18nManager.forceRTL(rtl);
}

function save(language: AppLanguage) {
  setNativeDirection(language);
  // L'une après l'autre : la dernière langue voulue est toujours la dernière écrite.
  lastWrite = lastWrite.then(() => AsyncStorage.setItem(LANGUAGE_KEY, language)).catch(() => {
    // Stockage en panne : la langue reste valable jusqu'à la fermeture de l'app.
  });
}

/** Relit la langue enregistrée ; faux si l'utilisateur n'en a jamais choisi. */
export async function restoreLanguage(): Promise<boolean> {
  const saved = await AsyncStorage.getItem(LANGUAGE_KEY).catch(() => null);
  if (saved !== "ar" && saved !== "fr") return false;
  languageStore.set(saved);
  languageStatusStore.set("known");
  return true;
}

/** Premier lancement : affiche le choix et attend la réponse. */
export function askLanguage(): Promise<void> {
  return new Promise((resolve) => {
    onChosen = (language) => {
      languageStore.set(language);
      languageStatusStore.set("known");
      resolve();
    };
    languageStatusStore.set("choosing");
  });
}

export const chooseLanguage = (language: AppLanguage) => onChosen(language);

/** Recharge l'app une seule fois si le sens natif n'est pas celui de la langue. */
async function alignNativeDirection(language: AppLanguage) {
  try {
    if (I18nManager.getConstants().isRTL === (directionOf(language) === "rtl")) {
      await AsyncStorage.removeItem(RELOAD_KEY);
      return;
    }
    if ((await AsyncStorage.getItem(RELOAD_KEY)) === language) return;
    // Écrit avant de recharger : si l'écriture échoue, on ne recharge pas.
    await AsyncStorage.setItem(LANGUAGE_KEY, language);
    await AsyncStorage.setItem(RELOAD_KEY, language);
    await reloadAppAsync("Sens de lecture");
    // Le rechargement arrête ce code. S'il n'a pas lieu, l'app s'ouvre quand même.
    await new Promise((resolve) => setTimeout(resolve, RELOAD_TIMEOUT));
  } catch {
    // Sans rechargement, app/_layout.tsx donne déjà le bon sens aux écrans et à l'en-tête.
  }
}

/** Fixe langue et sens, ouvre l'app, puis enregistre chaque changement (connexion, inscription, profil). */
export async function openInLanguage() {
  const language = languageStore.get();
  save(language);
  await lastWrite;
  await alignNativeDirection(language);
  stopSaving();
  stopSaving = languageStore.subscribe(() => save(languageStore.get()));
  languageStatusStore.set("ready");
}
