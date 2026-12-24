import { Stack } from "expo-router";
import { AccountLink } from "@/src/components/AccountLink";
import { useOfficialFont } from "@/src/components/typography";

export default function RootLayout() {
  useOfficialFont();
  return <Stack><Stack.Screen name="index" options={{ title: "Coupures.mr" }} /><Stack.Screen name="report" options={{ title: "Signaler une coupure", headerRight: () => <AccountLink /> }} /></Stack>;
}
