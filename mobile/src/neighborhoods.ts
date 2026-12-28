import AsyncStorage from "@react-native-async-storage/async-storage";
import { accountApi } from "@/src/api/account";
import type { Neighborhood } from "@/src/api/account/types";
import type { AppLanguage } from "@/src/api/types";

/** Une liste par langue : le serveur renvoie les noms déjà traduits. */
const keyOf = (language: AppLanguage) => `@coupures/neighborhoods/${language}`;

/** Route 14. Sans réponse du serveur, la dernière liste reçue : on doit pouvoir signaler hors ligne. */
export async function loadNeighborhoods(language: AppLanguage): Promise<Neighborhood[]> {
  try {
    const neighborhoods = await accountApi.listNeighborhoods();
    await AsyncStorage.setItem(keyOf(language), JSON.stringify(neighborhoods)).catch(() => {});
    return neighborhoods;
  } catch (error) {
    const saved = await AsyncStorage.getItem(keyOf(language)).catch(() => null);
    if (!saved) throw error;
    return JSON.parse(saved) as Neighborhood[];
  }
}
