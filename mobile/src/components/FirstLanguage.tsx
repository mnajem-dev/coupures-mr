import { StyleSheet, View } from "react-native";
import { ar } from "@/src/i18n/ar";
import { fr } from "@/src/i18n/fr";
import { chooseLanguage } from "@/src/language";
import { lightColors as colors, spacing } from "../../../design/tokens";
import { Button, Heading } from "./ui";

/** Premier lancement : aucune langue n'est encore connue, le titre est donc dans les deux. */
export function FirstLanguage() {
  return (
    <View style={styles.screen}>
      <Heading>{`${ar["common.language"]} · ${fr["common.language"]}`}</Heading>
      <Button label="العربية" variant="secondary" onPress={() => chooseLanguage("ar")} />
      <Button label="Français" variant="secondary" onPress={() => chooseLanguage("fr")} />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, justifyContent: "center", gap: spacing.space3, padding: spacing.space4, backgroundColor: colors.surface },
});
