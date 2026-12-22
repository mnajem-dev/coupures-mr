import { Stack } from "expo-router";

export default function RootLayout() {
  return <Stack><Stack.Screen name="index" options={{ title: "Coupures.mr" }} /><Stack.Screen name="report" options={{ title: "Signaler une coupure" }} /></Stack>;
}
