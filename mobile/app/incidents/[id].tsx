import { useLocalSearchParams, Stack } from "expo-router";
import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View, useColorScheme } from "react-native";

import { incidentApi } from "@/src/api/client";
import type { Incident } from "@/src/api/types";
import { useTypography } from "@/src/components/typography";
import { useI18n } from "@/src/i18n";
import { lightColors, darkColors, radius, spacing, type ColorName } from "../../../design/tokens";

export default function IncidentDetailsScreen() {
  const { t, direction } = useI18n();
  const colors = useColorScheme() === "dark" ? darkColors : lightColors;
  const styles = useMemo(() => createStyles(colors), [colors]);
  const typography = useTypography();
  const { id } = useLocalSearchParams<{ id: string }>();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const incidentId = Number(id);
    if (!Number.isInteger(incidentId)) return setError(true);
    void incidentApi.get(incidentId).then(setIncident).catch(() => setError(true));
  }, [id]);

  return <View style={[styles.container, { direction }]}>
    <Stack.Screen options={{ title: t("incident.title") }} />
    {error ? <Text accessibilityLiveRegion="polite" style={[typography.body, { color: colors.statusRejected }]}>{t("incident.error")}</Text> : null}
    {!error && !incident ? <View style={styles.loading}><ActivityIndicator color={colors.brand} /><Text style={[typography.body, styles.ink]}>{t("common.loading")}</Text></View> : null}
    {incident ? <>
      <Text style={[typography.title, styles.ink]}>{incident.type === "water" ? "💧 " : "⚡ "}{t(`incident.${incident.type}`)}</Text>
      <View style={styles.card}>
        <Text style={[typography.heading, styles.ink]}>{incident.neighborhood.name}</Text>
        <Text style={[typography.body, styles.ink]}>{t("incident.reports", { count: String(incident.reports_count) })}</Text>
        <Text style={[typography.body, styles.ink]}>{t("incident.severity")} : {t(`incident.${incident.severity}`)}</Text>
        <Text style={[typography.body, styles.muted]}>{t("incident.status")} : {t(`incident.${incident.status}`)}</Text>
      </View>
    </> : null}
  </View>;
}

const createStyles = (colors: Record<ColorName, string>) => StyleSheet.create({
  container: { flex: 1, gap: spacing.space3, padding: spacing.space4, backgroundColor: colors.surface },
  card: { gap: spacing.space3, padding: spacing.space4, borderRadius: radius.radiusMd, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceRaised },
  loading: { alignItems: "center", gap: spacing.space3, paddingVertical: spacing.space8 },
  ink: { color: colors.ink },
  muted: { color: colors.inkMuted },
});
