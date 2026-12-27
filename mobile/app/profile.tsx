import { Redirect, useRouter } from "expo-router";
import { useState } from "react";
import { accountApi } from "@/src/api/account";
import type { Session } from "@/src/api/account/types";
import { LanguageChoice } from "@/src/components/LanguageChoice";
import { Body, Button, Card, Field, Notice, Screen } from "@/src/components/ui";
import { errorFields, errorMessage } from "@/src/forms";
import { languageStore, useI18n } from "@/src/i18n";
import { endSession, isCurrentSession, sessionStore, updateSession } from "@/src/session";

export default function ProfileScreen() {
  const session = sessionStore.use();
  return session ? <ProfileForm session={session} /> : <Redirect href="/login" />;
}

function ProfileForm({ session }: { session: Session }) {
  const router = useRouter();
  const { t } = useI18n();
  const { user } = session;
  const [fullName, setFullName] = useState(user.full_name);
  const [language, setLanguage] = useState(user.language);
  const [nameError, setNameError] = useState<string>();
  const [failure, setFailure] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loadedUser, setLoadedUser] = useState(user);
  if (user !== loadedUser) {
    // Profil relu au démarrage : on met à jour les champs que l'utilisateur n'a pas touchés.
    setLoadedUser(user);
    if (fullName === loadedUser.full_name) setFullName(user.full_name);
    if (language === loadedUser.language) setLanguage(user.language);
  }
  const changed = fullName.trim() !== user.full_name || language !== user.language;

  async function save() {
    const name = fullName.trim();
    setSaved(false);
    setFailure("");
    setNameError(name ? undefined : t("validation.required"));
    if (!name) return;

    setBusy(true);
    try {
      const updated = await accountApi.updateProfile({ full_name: name, language });
      // Réponse tardive : l'utilisateur s'est déconnecté ou a changé de session entre-temps, on l'ignore.
      if (!isCurrentSession(session)) return;
      updateSession({ user: updated });
      languageStore.set(updated.language);
      setFullName(updated.full_name);
      setSaved(true);
    } catch (error) {
      setNameError(errorFields(error).full_name);
      setFailure(errorMessage(error, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen title={t("profile.title")}>
      <Card>
        <Body strong>{t("field.phone")}</Body>
        {/* Isolé de gauche à droite : sinon le « + » passe à la fin en arabe. */}
        <Body>{`\u2066${user.phone}\u2069`}</Body>
      </Card>
      <Field
        label={t("field.fullName")}
        value={fullName}
        onChangeText={(value) => {
          setFullName(value);
          setSaved(false);
        }}
        autoComplete="name"
        autoCapitalize="words"
        maxLength={120}
        error={nameError}
      />
      <LanguageChoice
        value={language}
        onChange={(value) => {
          setLanguage(value);
          setSaved(false);
        }}
      />
      {failure ? <Notice kind="error">{failure}</Notice> : null}
      {saved ? <Notice kind="success">{t("profile.saved")}</Notice> : null}
      <Button label={t("common.save")} busy={busy} disabled={!changed} onPress={save} />
      <Button label={t("profile.subscriptions")} variant="secondary" onPress={() => router.push("/subscriptions")} />
      <Button label={t("profile.logout")} variant="danger" disabled={busy} onPress={endSession} />
    </Screen>
  );
}
