import { IBMPlexSansArabic_400Regular } from "@expo-google-fonts/ibm-plex-sans-arabic/400Regular";
import { IBMPlexSansArabic_600SemiBold } from "@expo-google-fonts/ibm-plex-sans-arabic/600SemiBold";
import { IBMPlexSansArabic_700Bold } from "@expo-google-fonts/ibm-plex-sans-arabic/700Bold";
import { useFonts } from "@expo-google-fonts/ibm-plex-sans-arabic/useFonts";
import { useEffect } from "react";
import type { TextStyle } from "react-native";
import { createStore } from "@/src/store";
import { typography as tokens } from "../../../design/tokens";

export type Typography = Record<keyof typeof tokens, TextStyle>;

const families = {
  "400": "IBMPlexSansArabic_400Regular",
  "600": "IBMPlexSansArabic_600SemiBold",
  "700": "IBMPlexSansArabic_700Bold",
} as const;

// Une police par graisse : fontWeight disparaît, sinon Android peut ignorer la police ou l'épaissir encore.
const official = Object.fromEntries(
  Object.entries(tokens).map(([name, { fontSize, lineHeight, fontWeight }]) => [
    name,
    { fontSize, lineHeight, fontFamily: families[fontWeight] },
  ]),
) as Typography;

const fontReadyStore = createStore(false);

/** À appeler une fois, dans app/_layout.tsx. L'app s'affiche sans attendre, avec la police du téléphone. */
export function useOfficialFont() {
  const [loaded] = useFonts({
    [families["400"]]: IBMPlexSansArabic_400Regular,
    [families["600"]]: IBMPlexSansArabic_600SemiBold,
    [families["700"]]: IBMPlexSansArabic_700Bold,
  });
  useEffect(() => {
    if (loaded) fontReadyStore.set(true);
  }, [loaded]);
}

/** Styles de texte de design/tokens.ts, avec IBM Plex Sans Arabic dès que la police est chargée. */
export function useTypography(): Typography {
  return fontReadyStore.use() ? official : tokens;
}
