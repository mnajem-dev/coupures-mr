import type { AppLanguage } from "@/src/api/types";
import { useI18n } from "@/src/i18n";
import { ChoiceGroup } from "./ui";

// Chaque langue s'écrit dans sa propre langue, pour être reconnue même si l'app est dans l'autre.
const options = [
  { value: "ar", label: "العربية" },
  { value: "fr", label: "Français" },
] as const;

export function LanguageChoice({ value, onChange }: { value: AppLanguage; onChange: (value: AppLanguage) => void }) {
  const { t } = useI18n();
  return <ChoiceGroup label={t("common.language")} options={options} value={value} onChange={onChange} equalWidth />;
}
