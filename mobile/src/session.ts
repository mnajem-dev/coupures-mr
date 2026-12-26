import * as SecureStore from "expo-secure-store";
import type { Session, User } from "@/src/api/account/types";
import { languageStore } from "@/src/i18n";
import { createStore } from "@/src/store";

const SESSION_KEY = "coupures.session";
// Les faux jetons du mode mock ne sont jamais enregistrés : ils partiraient ensuite vers le vrai backend.
const isPersistent = process.env.EXPO_PUBLIC_USE_MOCKS !== "true";

export const sessionStore = createStore<Session | null>(null);

/** Faux tant que la session enregistrée n'est pas relue : aucun écran ne s'affiche avant (app/_layout.tsx). */
export const sessionReadyStore = createStore(false);

/** Vrai quand le serveur a refusé le jeton : l'écran de connexion explique alors pourquoi il s'affiche. */
export const sessionExpiredStore = createStore(false);

let lastWrite: Promise<void> = Promise.resolve();
/** Dernière session relue ou écrite avec succès sur le téléphone. */
let persisted: Session | null = null;

/** Même compte et même connexion : le jeton de rafraîchissement ne change jamais pendant la session. */
const isSameSession = (a: Session | null, b: Session | null) =>
  a?.refresh === b?.refresh && a?.user.id === b?.user.id;

async function write(session: Session | null) {
  try {
    if (session) await SecureStore.setItemAsync(SESSION_KEY, JSON.stringify(session));
    else await SecureStore.deleteItemAsync(SESSION_KEY);
  } catch {
    // Même session : son jeton de rafraîchissement enregistré suffit pour repartir au redémarrage.
    if (session && isSameSession(persisted, session)) return;
    // Sinon, ne pas laisser une ancienne session revenir ; celle en mémoire reste utilisable.
    try {
      if (session) await SecureStore.deleteItemAsync(SESSION_KEY);
      else await SecureStore.setItemAsync(SESSION_KEY, "null");
    } catch {
      return;
    }
    session = null;
  }
  persisted = session;
}

function save(session: Session | null) {
  sessionStore.set(session);
  // L'une après l'autre : la dernière session voulue est toujours la dernière écrite.
  if (isPersistent) lastWrite = lastWrite.then(() => write(session));
}

export async function restoreSession() {
  try {
    const raw = isPersistent ? await SecureStore.getItemAsync(SESSION_KEY) : null;
    const session = raw ? (JSON.parse(raw) as Session | null) : null;
    if (session?.user?.id && session.access && session.refresh) {
      languageStore.set(session.user.language);
      sessionStore.set(session);
      persisted = session;
    }
  } catch {
    // Stockage illisible : l'utilisateur se reconnecte.
  } finally {
    sessionReadyStore.set(true);
  }
}

export function startSession(session: Session) {
  sessionExpiredStore.set(false);
  save(session);
}

export function endSession() {
  save(null);
}

export function expireSession() {
  sessionExpiredStore.set(true);
  save(null);
}

export function isCurrentSession(session: Session) {
  return isSameSession(sessionStore.get(), session);
}

export function updateSession(changes: { user: User } | { access: string }) {
  const current = sessionStore.get();
  if (current) save({ ...current, ...changes });
}
