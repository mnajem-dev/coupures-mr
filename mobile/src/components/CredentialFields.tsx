import { useI18n } from "@/src/i18n";
import { Field } from "./ui";

type Props = {
  phone: string;
  onChangePhone: (value: string) => void;
  password: string;
  onChangePassword: (value: string) => void;
  errors: Record<string, string>;
  /** `new-password` à l'inscription, pour que le téléphone propose d'en créer un. */
  passwordAutoComplete: "current-password" | "new-password";
};

/** Téléphone et mot de passe : les mêmes champs à la connexion et à l'inscription. */
export function CredentialFields(props: Props) {
  const { t } = useI18n();
  return (
    <>
      <Field
        label={t("field.phone")}
        value={props.phone}
        onChangeText={props.onChangePhone}
        placeholder={t("field.phoneHint")}
        keyboardType="phone-pad"
        autoComplete="tel"
        maxLength={20}
        error={props.errors.phone}
        ltr
      />
      <Field
        label={t("field.password")}
        value={props.password}
        onChangeText={props.onChangePassword}
        secureTextEntry
        autoComplete={props.passwordAutoComplete}
        error={props.errors.password}
      />
    </>
  );
}
