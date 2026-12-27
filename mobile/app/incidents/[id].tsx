import { useLocalSearchParams, Stack } from "expo-router";
import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View, useColorScheme } from "react-native";

import { incidentApi } from "@/src/api/client";
import type { Incident } from "@/src/api/types";
import { useTypography } from "@/src/components/typography";
import { Body, Card, Notice } from "@/src/components/ui";
import { lightColors, darkColors, spacing, type ColorName } from "../../../design/tokens";

export default function IncidentDetailsScreen() {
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

  return <View style={styles.container}>
    <Stack.Screen options={{ title: "Détail de l’incident" }} />
    {error ? <Notice kind="error">Impossible de charger cet incident.</Notice> : null}
    {!error && !incident ? <View style={styles.loading}><ActivityIndicator color={colors.brand} /><Body>Chargement…</Body></View> : null}
    {incident ? <>
      <Text style={[typography.title, styles.ink]}>{incident.type === "water" ? "💧 Coupure d’eau" : "⚡ Coupure d’électricité"}</Text>
      <Card>
        <Text style={[typography.heading, styles.ink]}>{incident.neighborhood.name}</Text>
        <Text style={[typography.body, styles.ink]}>{incident.reports_count} signalement(s)</Text>
        <Text style={[typography.body, styles.ink]}>Gravité : {incident.severity === "low" ? "faible" : incident.severity === "medium" ? "moyenne" : "élevée"}</Text>
        <Text style={[typography.body, styles.muted]}>Statut : {incident.status}</Text>
      </Card>
    </> : null}
  </View>;
}

const createStyles = (colors: Record<ColorName, string>) => StyleSheet.create({
  container: { flex: 1, gap: spacing.space3, padding: spacing.space4, backgroundColor: colors.surface },
  loading: { alignItems: "center", gap: spacing.space3, paddingVertical: spacing.space8 },
  ink: { color: colors.ink },
  muted: { color: colors.inkMuted },
});
