import type { Session } from "@/src/api/account/types";
import { createStore } from "@/src/store";

// En mémoire seulement : le stockage sécurisé et le rafraîchissement des jetons sont l'issue #19.
export const sessionStore = createStore<Session | null>(null);

/** Vrai quand le serveur a refusé le jeton : l'écran de connexion explique alors pourquoi il s'affiche. */
export const sessionExpiredStore = createStore(false);

export function startSession(session: Session) {
  sessionExpiredStore.set(false);
  sessionStore.set(session);
}

export function expireSession() {
  sessionExpiredStore.set(true);
  sessionStore.set(null);
}
