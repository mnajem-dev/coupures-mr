import { accountApi } from "@/src/api/account";
import { reportApi } from "@/src/api/client";
import { languageStore } from "@/src/i18n";
import { askLanguage, openInLanguage, restoreLanguage } from "@/src/language";
import { isCurrentSession, restoreSession, sessionStore, updateSession } from "@/src/session";

/** Route 4 : le profil enregistré sur le téléphone peut avoir changé côté serveur. */
async function reloadProfile() {
  const session = sessionStore.get();
  if (!session) return;
  const user = await accountApi.getProfile();
  // Un profil modifié pendant l'appel est plus récent que cette réponse.
  if (!isCurrentSession(session) || sessionStore.get()?.user !== session.user) return;
  updateSession({ user });
  if (user.language !== session.user.language) languageStore.set(user.language);
}

/** À appeler une fois, dans app/_layout.tsx. Seuls la langue et la lecture de la session retiennent l'affichage. */
export async function startApp() {
  const saved = await restoreLanguage();
  await restoreSession();
  // Une session enregistrée porte déjà la langue du compte : inutile de la redemander.
  if (!saved && !sessionStore.get()) await askLanguage();
  await openInLanguage();
  // Hors ligne ou compte bloqué : l'app s'ouvre quand même, l'écran utilisé affichera l'erreur.
  await Promise.allSettled([reportApi.removeStoredTokens(), reloadProfile()]);
}
