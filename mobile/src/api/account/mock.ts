import neighborhoods from "@/src/api/mocks/neighborhoods.json";
import loginResponse from "@/src/api/mocks/auth_login.json";
import { languageStore } from "@/src/i18n";
import { sessionStore } from "@/src/session";
import { ApiError, type AccountApi, type Session, type Subscription, type User } from "./types";

// Faux serveur en mémoire : tout revient à zéro au redémarrage de l'app.
// Comptes : +22236000000 (docs/mocks/auth_login.json) et ceux créés à l'inscription. Tout mot de passe est accepté.

const arabicNames: Record<number, string> = { 1: "عرفات", 4: "القصر", 6: "السبخة", 7: "تفرغ زينة", 8: "تيارت" };

const { user: sampleUser, ...tokens } = loginResponse as Session;
let users: User[] = [sampleUser];
const subscriptionsByUser = new Map<number, Subscription[]>([
  [sampleUser.id, [{ id: 9, neighborhood: { id: 7, name: "" }, types: "both", notify_end: true }]],
]);
let nextId = 100;

const wait = () => new Promise((resolve) => setTimeout(resolve, 400));

function nameOf(id: number) {
  const french = neighborhoods.find((item) => item.id === id)?.name ?? "";
  return languageStore.get() === "ar" ? (arabicNames[id] ?? french) : french;
}

const localized = (item: Subscription): Subscription => ({
  ...item,
  neighborhood: { id: item.neighborhood.id, name: nameOf(item.neighborhood.id) },
});

function currentUserId() {
  const session = sessionStore.get();
  if (!session) throw new ApiError("not_authenticated");
  return session.user.id;
}

const mySubscriptions = () => subscriptionsByUser.get(currentUserId()) ?? [];

export const mockAccountApi: AccountApi = {
  async register({ phone, full_name, language }) {
    await wait();
    if (users.some((user) => user.phone === phone)) throw new ApiError("duplicate");
    const user: User = {
      ...sampleUser,
      id: nextId++,
      phone,
      full_name,
      language,
      created_at: new Date().toISOString(),
    };
    users = [...users, user];
    return { user, ...tokens };
  },

  async login({ phone }) {
    await wait();
    const user = users.find((item) => item.phone === phone);
    if (!user) throw new ApiError("not_authenticated");
    return { user, ...tokens };
  },

  async getProfile() {
    await wait();
    const id = currentUserId();
    return users.find((user) => user.id === id)!;
  },

  async updateProfile(input) {
    await wait();
    const id = currentUserId();
    users = users.map((user) => (user.id === id ? { ...user, ...input } : user));
    return users.find((user) => user.id === id)!;
  },

  async listNeighborhoods() {
    await wait();
    return neighborhoods.map((item) => ({ ...item, name: nameOf(item.id) }));
  },

  async listSubscriptions() {
    await wait();
    return mySubscriptions().map(localized);
  },

  async createSubscription({ neighborhood_id, ...settings }) {
    await wait();
    const mine = mySubscriptions();
    if (mine.some((item) => item.neighborhood.id === neighborhood_id)) throw new ApiError("duplicate");
    const created: Subscription = { id: nextId++, neighborhood: { id: neighborhood_id, name: "" }, ...settings };
    subscriptionsByUser.set(currentUserId(), [...mine, created]);
    return localized(created);
  },

  async updateSubscription(id, settings) {
    await wait();
    const current = mySubscriptions().find((item) => item.id === id);
    if (!current) throw new ApiError("not_found");
    const updated = { ...current, ...settings };
    subscriptionsByUser.set(
      currentUserId(),
      mySubscriptions().map((item) => (item.id === id ? updated : item)),
    );
    return localized(updated);
  },

  async deleteSubscription(id) {
    await wait();
    subscriptionsByUser.set(
      currentUserId(),
      mySubscriptions().filter((item) => item.id !== id),
    );
  },
};
