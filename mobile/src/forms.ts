import { ApiError } from "@/src/api/account/types";
import type { Translate } from "@/src/i18n";

/** « 36 00 00 00 » ou « +222 36000000 » (chiffres arabes acceptés) → « +22236000000 » ; null si invalide. */
export function normalizePhone(raw: string): string | null {
  const phone = raw
    .replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
    .replace(/[\s.()\-\u200e\u200f\u2066-\u2069]/g, "")
    .replace(/^00/, "+");
  if (/^\d{8}$/.test(phone)) return `+222${phone}`;
  return /^\+\d{8,15}$/.test(phone) ? phone : null;
}

export function errorMessage(error: unknown, t: Translate): string {
  return t(`errors.${error instanceof ApiError ? error.code : "unknown"}`);
}

export function errorFields(error: unknown): Record<string, string> {
  return error instanceof ApiError ? error.fields : {};
}
