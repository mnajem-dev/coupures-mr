import { accountApi } from "@/src/api/account";
import { reportApi } from "@/src/api/client";
import { languageStore } from "@/src/i18n";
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

/** À appeler une fois, dans app/_layout.tsx. Seule la lecture de la session retient l'affichage. */
export async function startApp() {
  await restoreSession();
  // Hors ligne ou compte bloqué : l'app s'ouvre quand même, l'écran utilisé affichera l'erreur.
  await Promise.allSettled([reportApi.removeStoredTokens(), reloadProfile()]);
}
