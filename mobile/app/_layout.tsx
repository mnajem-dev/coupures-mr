import { LocaleProvider, Stack } from "expo-router";
import { useEffect } from "react";
import { View } from "react-native";
import { AccountLink } from "@/src/components/AccountLink";
import { FirstLanguage } from "@/src/components/FirstLanguage";
import { useOfficialFont } from "@/src/components/typography";
import { Loading } from "@/src/components/ui";
import { useI18n } from "@/src/i18n";
import { languageStatusStore } from "@/src/language";
import { sessionReadyStore } from "@/src/session";
import { startApp } from "@/src/startup";

export default function RootLayout() {
  useOfficialFont();
  const ready = sessionReadyStore.use();
  const languageStatus = languageStatusStore.use();
  const { direction, t } = useI18n();
  useEffect(() => {
    startApp();
  }, []);
  if (languageStatus === "unknown") return null;
  if (languageStatus === "choosing") return <FirstLanguage />;
  // Aucune route, donc aucune redirection, avant la fin de la restauration de la session et de la langue.
  if (!ready || languageStatus !== "ready") return <Loading />;
  // Le sens change aussitôt avec la langue, en-tête compris (LocaleProvider), sans recharger l'app.
  return <LocaleProvider direction={direction}><View style={{ flex: 1, direction }}><Stack><Stack.Screen name="index" options={{ title: "Coupures.mr" }} /><Stack.Screen name="map" options={{ title: t("map.title"), headerRight: () => <AccountLink /> }} /><Stack.Screen name="incidents/[id]" options={{ title: t("incident.title") }} /><Stack.Screen name="report" options={{ title: t("report.title"), headerRight: () => <AccountLink /> }} /></Stack></View></LocaleProvider>;
}
