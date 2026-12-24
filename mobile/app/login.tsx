import { useRouter } from "expo-router";
import { useState } from "react";
import { accountApi } from "@/src/api/account";
import { ApiError } from "@/src/api/account/types";
import { CredentialFields } from "@/src/components/CredentialFields";
import { LanguageChoice } from "@/src/components/LanguageChoice";
import { Body, Button, Notice, Screen } from "@/src/components/ui";
import { errorFields, errorMessage, normalizePhone } from "@/src/forms";
import { languageStore, useI18n } from "@/src/i18n";
import { sessionExpiredStore, startSession } from "@/src/session";

export default function LoginScreen() {
  const router = useRouter();
  const { language, t } = useI18n();
  const expired = sessionExpiredStore.use();
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);

  function changeLanguage(next: typeof language) {
    // Les messages déjà affichés sont dans l'ancienne langue.
    setFields({});
    setFailure("");
    languageStore.set(next);
  }

  async function submit() {
    const normalized = normalizePhone(phone);
    const invalid: Record<string, string> = {};
    if (!normalized) invalid.phone = t(phone.trim() ? "validation.phone" : "validation.required");
    if (!password) invalid.password = t("validation.required");
    setFields(invalid);
    setFailure("");
    if (!normalized || !password) return;

    setBusy(true);
    try {
      const session = await accountApi.login({ phone: normalized, password });
      startSession(session);
      languageStore.set(session.user.language);
      router.replace("/profile");
    } catch (error) {
      const refused = error instanceof ApiError && error.code === "not_authenticated";
      setFields(errorFields(error));
      setFailure(refused ? t("login.invalid") : errorMessage(error, t));
      setBusy(false);
    }
  }

  return (
    <Screen title={t("login.title")}>
      {expired ? <Notice kind="error">{t("errors.token_expired")}</Notice> : null}
      <Body>{t("login.intro")}</Body>
      <LanguageChoice value={language} onChange={changeLanguage} />
      <CredentialFields
        phone={phone}
        onChangePhone={setPhone}
        password={password}
        onChangePassword={setPassword}
        errors={fields}
        passwordAutoComplete="current-password"
      />
      {failure ? <Notice kind="error">{failure}</Notice> : null}
      <Button label={t("login.submit")} busy={busy} onPress={submit} />
      <Button label={t("login.toRegister")} variant="secondary" disabled={busy} onPress={() => router.replace("/register")} />
    </Screen>
  );
}
