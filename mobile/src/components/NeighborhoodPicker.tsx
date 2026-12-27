import { useEffect, useState } from "react";
import type { Neighborhood } from "@/src/api/account/types";
import { errorMessage } from "@/src/forms";
import { useI18n } from "@/src/i18n";
import { loadNeighborhoods } from "@/src/neighborhoods";
import { Body, Button, ChoiceGroup, Notice } from "./ui";

type Props = {
  /** Identifiant du quartier choisi, ou "" si aucun ne l'est encore. */
  value: string;
  onChange: (id: string) => void;
};

export function NeighborhoodPicker({ value, onChange }: Props) {
  const { language, t } = useI18n();
  const [neighborhoods, setNeighborhoods] = useState<Neighborhood[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);

  // Les noms viennent du serveur dans la langue demandée : on recharge si elle change.
  useEffect(() => {
    let current = true;
    setError(null);
    loadNeighborhoods(language).then(
      (list) => current && setNeighborhoods(list),
      (reason) => current && setError(reason),
    );
    return () => {
      current = false;
    };
  }, [language, attempt]);

  if (error) {
    return (
      <>
        <Body strong>{t("report.neighborhood")}</Body>
        <Notice kind="error">{errorMessage(error, t)}</Notice>
        <Button label={t("common.retry")} variant="secondary" onPress={() => setAttempt(attempt + 1)} />
      </>
    );
  }
  if (!neighborhoods) {
    return (
      <>
        <Body strong>{t("report.neighborhood")}</Body>
        <Body>{t("common.loading")}</Body>
      </>
    );
  }
  return (
    <ChoiceGroup
      label={t("report.neighborhood")}
      options={neighborhoods.map(({ id, name }) => ({ value: String(id), label: name }))}
      value={value}
      onChange={onChange}
    />
  );
}
