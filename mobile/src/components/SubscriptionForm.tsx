import { useState } from "react";
import type { SubscriptionSettings } from "@/src/api/account/types";
import { useI18n } from "@/src/i18n";
import { lightColors as colors } from "../../../design/tokens";
import { Button, ChoiceGroup } from "./ui";

type Props = {
  initial: SubscriptionSettings;
  submitLabel: string;
  busy: boolean;
  onSubmit: (settings: SubscriptionSettings) => void;
  onCancel: () => void;
};

/** Réglages d'un abonnement : les mêmes à la création et à la modification. */
export function SubscriptionForm({ initial, submitLabel, busy, onSubmit, onCancel }: Props) {
  const { t } = useI18n();
  const [types, setTypes] = useState(initial.types);
  const [notifyEnd, setNotifyEnd] = useState(initial.notify_end);

  return (
    <>
      <ChoiceGroup
        label={t("subscriptions.types")}
        options={[
          { value: "power", label: `⚡ ${t("type.power")}`, color: colors.powerText },
          { value: "water", label: `💧 ${t("type.water")}`, color: colors.waterText },
          { value: "both", label: t("type.both") },
        ]}
        value={types}
        disabled={busy}
        onChange={setTypes}
      />
      <ChoiceGroup
        label={t("subscriptions.notifyEnd")}
        options={[
          { value: "off", label: t("subscriptions.notifyEndOff") },
          { value: "on", label: t("subscriptions.notifyEndOn") },
        ]}
        value={notifyEnd ? "on" : "off"}
        disabled={busy}
        onChange={(value) => setNotifyEnd(value === "on")}
      />
      <Button label={submitLabel} busy={busy} onPress={() => onSubmit({ types, notify_end: notifyEnd })} />
      <Button label={t("common.cancel")} variant="secondary" disabled={busy} onPress={onCancel} />
    </>
  );
}
