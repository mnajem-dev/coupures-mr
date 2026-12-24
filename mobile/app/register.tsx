import { useRouter } from "expo-router";
import { useState } from "react";
import { accountApi } from "@/src/api/account";
import { ApiError } from "@/src/api/account/types";
import { CredentialFields } from "@/src/components/CredentialFields";
import { LanguageChoice } from "@/src/components/LanguageChoice";
import { Body, Button, Field, Notice, Screen } from "@/src/components/ui";
import { errorFields, errorMessage, normalizePhone } from "@/src/forms";
import { languageStore, useI18n } from "@/src/i18n";
import { startSession } from "@/src/session";

export default function RegisterScreen() {
  const router = useRouter();
  const { language, t } = useI18n();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);

  function changeLanguage(next: typeof language) {
    setFields({});
    setFailure("");
    languageStore.set(next);
  }

  async function submit() {
    const normalized = normalizePhone(phone);
    const name = fullName.trim();
    const invalid: Record<string, string> = {};
    if (!name) invalid.full_name = t("validation.required");
    if (!normalized) invalid.phone = t(phone.trim() ? "validation.phone" : "validation.required");
    if (!password) invalid.password = t("validation.required");
    setFields(invalid);
    setFailure("");
    if (!name || !normalized || !password) return;

    setBusy(true);
    try {
      startSession(await accountApi.register({ phone: normalized, password, full_name: name, language }));
      router.replace("/profile");
    } catch (error) {
      const taken = error instanceof ApiError && error.code === "duplicate";
      setFields(taken ? { phone: t("register.phoneTaken") } : errorFields(error));
      setFailure(taken ? "" : errorMessage(error, t));
      setBusy(false);
    }
  }

  return (
    <Screen title={t("register.title")}>
      <Body>{t("register.intro")}</Body>
      <LanguageChoice value={language} onChange={changeLanguage} />
      <Field
        label={t("field.fullName")}
        value={fullName}
        onChangeText={setFullName}
        autoComplete="name"
        autoCapitalize="words"
        maxLength={120}
        error={fields.full_name}
      />
      <CredentialFields
        phone={phone}
        onChangePhone={setPhone}
        password={password}
        onChangePassword={setPassword}
        errors={fields}
        passwordAutoComplete="new-password"
      />
      {failure ? <Notice kind="error">{failure}</Notice> : null}
      <Button label={t("register.submit")} busy={busy} onPress={submit} />
      <Button label={t("register.toLogin")} variant="secondary" disabled={busy} onPress={() => router.replace("/login")} />
    </Screen>
  );
}
