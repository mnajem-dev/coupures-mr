import { httpAccountApi } from "./http";
import { mockAccountApi } from "./mock";
import type { AccountApi } from "./types";

// Même variable que src/api/client.ts : les écrans ne savent pas lequel des deux répond.
export const usesMocks = process.env.EXPO_PUBLIC_USE_MOCKS === "true";

export const accountApi: AccountApi = usesMocks ? mockAccountApi : httpAccountApi;
