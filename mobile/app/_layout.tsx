import { Stack } from "expo-router";
import { useEffect } from "react";
import { AccountLink } from "@/src/components/AccountLink";
import { useOfficialFont } from "@/src/components/typography";
import { Loading } from "@/src/components/ui";
import { sessionReadyStore } from "@/src/session";
import { startApp } from "@/src/startup";

export default function RootLayout() {
  useOfficialFont();
  const ready = sessionReadyStore.use();
  useEffect(() => {
    startApp();
  }, []);
  // Aucune route, donc aucune redirection, avant la fin de la restauration de la session.
  if (!ready) return <Loading />;
  return <Stack><Stack.Screen name="index" options={{ title: "Coupures.mr" }} /><Stack.Screen name="map" options={{ title: "Carte des coupures", headerRight: () => <AccountLink /> }} /><Stack.Screen name="incidents/[id]" options={{ title: "Détail de l’incident" }} /><Stack.Screen name="report" options={{ title: "Signaler une coupure", headerRight: () => <AccountLink /> }} /></Stack>;
}
