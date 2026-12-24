import { useRouter } from "expo-router";
import { StyleSheet, Text } from "react-native";
import { useI18n } from "@/src/i18n";
import { sessionStore } from "@/src/session";
import { lightColors as colors, spacing } from "../../../design/tokens";
import { useTypography } from "./typography";
import { FocusPressable } from "./ui";

/** Accès au compte depuis l'en-tête : profil si connecté, connexion sinon. */
export function AccountLink() {
  const router = useRouter();
  const { t } = useI18n();
  const typography = useTypography();
  const session = sessionStore.use();
  return (
    <FocusPressable
      accessibilityRole="button"
      accessibilityLabel={t("common.account")}
      onPress={() => router.push(session ? "/profile" : "/login")}
      style={styles.link}
    >
      <Text style={[typography.bodyStrong, styles.label]}>{t("common.account")}</Text>
    </FocusPressable>
  );
}

const styles = StyleSheet.create({
  link: { minHeight: spacing.tapMin, justifyContent: "center", paddingHorizontal: spacing.space3 },
  label: { color: colors.brand },
});
