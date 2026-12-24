import { useFocusEffect, useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { accountApi } from "@/src/api/account";
import type { Neighborhood, Subscription, SubscriptionSettings } from "@/src/api/account/types";
import { SubscriptionForm } from "@/src/components/SubscriptionForm";
import { Body, Button, Card, Heading, Loading, Notice, Screen, TypeChips } from "@/src/components/ui";
import { errorMessage } from "@/src/forms";
import { useI18n } from "@/src/i18n";
import { sessionStore } from "@/src/session";

type Data = { subscriptions: Subscription[]; neighborhoods: Neighborhood[] };
/** Un seul panneau ouvert à la fois. */
type Panel =
  | { kind: "choose" }
  | { kind: "add"; neighborhood: Neighborhood }
  | { kind: "edit" | "remove"; id: number }
  | null;

const defaultSettings: SubscriptionSettings = { types: "both", notify_end: true };

export default function SubscriptionsScreen() {
  const session = sessionStore.use();
  return session ? <SubscriptionList /> : <BackToProfile />;
}

/** Sans session, on revient au profil déjà dans la pile ; lui seul redirige vers la connexion, sans doublon. */
function BackToProfile() {
  const router = useRouter();
  useFocusEffect(useCallback(() => router.dismissTo("/profile"), [router]));
  return null;
}

function SubscriptionList() {
  const { language, t } = useI18n();
  const [data, setData] = useState<Data | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoadError(null);
    setData(null);
    try {
      const [subscriptions, neighborhoods] = await Promise.all([
        accountApi.listSubscriptions(),
        accountApi.listNeighborhoods(),
      ]);
      setData({ subscriptions, neighborhoods });
    } catch (error) {
      setLoadError(error);
    }
  }, []);

  // Les noms de quartiers viennent du serveur dans la langue demandée : on recharge si elle change.
  useEffect(() => {
    load();
  }, [load, language]);

  function open(next: Panel) {
    setActionError(null);
    setPanel(next);
  }

  async function run(action: () => Promise<(current: Subscription[]) => Subscription[]>) {
    setBusy(true);
    setActionError(null);
    try {
      const update = await action();
      setData((current) => current && { ...current, subscriptions: update(current.subscriptions) });
      setPanel(null);
    } catch (error) {
      setActionError(error);
    } finally {
      setBusy(false);
    }
  }

  const add = (neighborhood: Neighborhood, settings: SubscriptionSettings) =>
    run(async () => {
      const created = await accountApi.createSubscription({ neighborhood_id: neighborhood.id, ...settings });
      return (current) => [...current, created];
    });

  const edit = (id: number, settings: SubscriptionSettings) =>
    run(async () => {
      const updated = await accountApi.updateSubscription(id, settings);
      return (current) => current.map((item) => (item.id === id ? updated : item));
    });

  const remove = (id: number) =>
    run(async () => {
      await accountApi.deleteSubscription(id);
      return (current) => current.filter((item) => item.id !== id);
    });

  if (loadError) {
    return (
      <Screen title={t("subscriptions.title")}>
        <Notice kind="error">{errorMessage(loadError, t)}</Notice>
        <Button label={t("common.retry")} onPress={load} />
      </Screen>
    );
  }
  if (!data) {
    return (
      <Screen title={t("subscriptions.title")}>
        <Loading />
      </Screen>
    );
  }

  const followed = new Set(data.subscriptions.map((item) => item.neighborhood.id));
  const available = data.neighborhoods.filter((item) => !followed.has(item.id));
  const failure = actionError ? <Notice kind="error">{errorMessage(actionError, t)}</Notice> : null;

  function renderSubscription(item: Subscription) {
    const { name } = item.neighborhood;
    const active = panel && "id" in panel && panel.id === item.id ? panel.kind : null;
    return (
      <Card key={item.id}>
        <Heading>{name}</Heading>
        {active === "edit" ? (
          <>
            {failure}
            <SubscriptionForm
              initial={item}
              submitLabel={t("common.save")}
              busy={busy}
              onSubmit={(settings) => edit(item.id, settings)}
              onCancel={() => open(null)}
            />
          </>
        ) : active === "remove" ? (
          <>
            {failure}
            <Body>{t("subscriptions.confirmRemove", { name })}</Body>
            <Button label={t("subscriptions.remove")} variant="danger" busy={busy} onPress={() => remove(item.id)} />
            <Button label={t("common.cancel")} variant="secondary" disabled={busy} onPress={() => open(null)} />
          </>
        ) : (
          <>
            <TypeChips types={item.types} />
            <Body>{t(item.notify_end ? "subscriptions.notifyEndOn" : "subscriptions.notifyEndOff")}</Body>
            <Button
              label={t("subscriptions.edit")}
              variant="secondary"
              disabled={busy}
              onPress={() => open({ kind: "edit", id: item.id })}
            />
            <Button
              label={t("subscriptions.remove")}
              variant="danger"
              disabled={busy}
              onPress={() => open({ kind: "remove", id: item.id })}
            />
          </>
        )}
      </Card>
    );
  }

  function renderAdd() {
    if (panel?.kind === "add") {
      const { neighborhood } = panel;
      return (
        <Card>
          <Heading>{neighborhood.name}</Heading>
          {failure}
          <SubscriptionForm
            initial={defaultSettings}
            submitLabel={t("subscriptions.subscribe")}
            busy={busy}
            onSubmit={(settings) => add(neighborhood, settings)}
            onCancel={() => open(null)}
          />
        </Card>
      );
    }
    if (panel?.kind === "choose") {
      return (
        <Card>
          <Heading>{t("subscriptions.choose")}</Heading>
          {available.map((item) => (
            <Button
              key={item.id}
              label={item.name}
              variant="secondary"
              onPress={() => open({ kind: "add", neighborhood: item })}
            />
          ))}
          <Button label={t("common.cancel")} variant="secondary" onPress={() => open(null)} />
        </Card>
      );
    }
    if (!available.length) return <Body>{t("subscriptions.allFollowed")}</Body>;
    return <Button label={t("subscriptions.add")} disabled={busy} onPress={() => open({ kind: "choose" })} />;
  }

  return (
    <Screen title={t("subscriptions.title")}>
      <Body>{t("subscriptions.intro")}</Body>
      {data.subscriptions.length ? data.subscriptions.map(renderSubscription) : <Body strong>{t("subscriptions.empty")}</Body>}
      {renderAdd()}
    </Screen>
  );
}
