import { Link, router, Stack } from "expo-router";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View, useColorScheme } from "react-native";
import MapView, { Marker, type Region } from "react-native-maps";

import { incidentApi } from "@/src/api/client";
import type { IncidentMap, IncidentSeverity, ReportType } from "@/src/api/types";
import { useTypography } from "@/src/components/typography";
import { FocusPressable as Pressable, Notice } from "@/src/components/ui";
import { lightColors, darkColors, radius, spacing, type ColorName } from "../../design/tokens";

type ThemeColors = Record<ColorName, string>;

type Filter = "all" | ReportType;

const NOUAKCHOTT: Region = {
  latitude: 18.0735,
  longitude: -15.9582,
  latitudeDelta: 0.18,
  longitudeDelta: 0.18,
};

const FILTERS: Array<{ value: Filter; label: string }> = [
  { value: "all", label: "Toutes" },
  { value: "water", label: "💧 Eau" },
  { value: "power", label: "⚡ Électricité" },
];

export function severityColor(severity: IncidentSeverity, colors: ThemeColors = lightColors): string {
  return { low: colors.statusResolved, medium: colors.statusConfirmed, high: colors.statusRejected }[severity];
}

export default function MapScreen() {
  const colors = useColorScheme() === "dark" ? darkColors : lightColors;
  const styles = useMemo(() => createStyles(colors), [colors]);
  const typography = useTypography();
  const [filter, setFilter] = useState<Filter>("all");
  const [data, setData] = useState<IncidentMap | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const load = useCallback(async (selected: Filter) => {
    setLoading(true);
    setError(false);
    try {
      setData(await incidentApi.getMap(selected === "all" ? undefined : selected));
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(filter); }, [filter, load]);

  const features = useMemo(() => data?.features ?? [], [data]);

  return (
    <View style={styles.container}>
      <Stack.Screen options={{ title: "Carte des coupures" }} />
      <View style={styles.header}>
        <View style={styles.headerCopy}>
          <Text style={[typography.title, styles.ink]}>Carte des coupures</Text>
          <Text style={[typography.small, styles.muted]}>Incidents actifs à Nouakchott</Text>
        </View>
        <Link href="/report" style={[typography.bodyStrong, styles.link]}>Signaler</Link>
      </View>

      <View style={styles.filters} accessibilityRole="radiogroup" accessibilityLabel="Filtrer les incidents">
        {FILTERS.map(({ value, label }) => {
          const selected = filter === value;
          return <Pressable key={value} accessibilityRole="radio" accessibilityLabel={label} accessibilityState={{ checked: selected }} onPress={() => setFilter(value)} style={[styles.filter, selected && styles.filterSelected]}>
            <Text style={[typography.small, selected ? styles.filterSelectedText : styles.ink]}>{label}</Text>
          </Pressable>;
        })}
      </View>

      <View style={styles.mapFrame}>
        <MapView style={styles.map} initialRegion={NOUAKCHOTT}>
          {features.map(({ geometry, properties }) => {
            const [longitude, latitude] = geometry.coordinates;
            return <Marker
              key={properties.id}
              coordinate={{ latitude, longitude }}
              title={properties.type === "water" ? "Coupure d’eau" : "Coupure d’électricité"}
              description={`${properties.reports_count} signalement(s)`}
              onPress={() => router.push(`/incidents/${properties.id}`)}
            >
              <View style={[styles.marker, { backgroundColor: properties.type === "water" ? colors.water : colors.power, borderColor: severityColor(properties.severity, colors) }]}>
                <Text style={styles.markerText}>{properties.type === "water" ? "💧" : "⚡"}</Text>
              </View>
            </Marker>;
          })}
        </MapView>
        {loading ? <View style={styles.overlay}><ActivityIndicator color={colors.brand} /><Text style={[typography.small, styles.ink]}>Chargement des incidents…</Text></View> : null}
        {!loading && error ? <View style={styles.overlay}><Notice kind="error">Impossible de charger la carte.</Notice><Pressable onPress={() => void load(filter)}><Text style={[typography.bodyStrong, styles.link]}>Réessayer</Text></Pressable></View> : null}
        {!loading && !error && features.length === 0 ? <View style={styles.overlay}><Text style={[typography.small, styles.muted]}>Aucune coupure active pour ce filtre.</Text></View> : null}
      </View>

      <View style={styles.legend}>
        <Text style={[typography.small, styles.legendTitle]}>Gravité</Text>
        {(["low", "medium", "high"] as const).map((severity) => <View key={severity} style={styles.legendItem}><View style={[styles.legendDot, { backgroundColor: severityColor(severity, colors) }]} /><Text style={[typography.small, styles.muted]}>{severity === "low" ? "Faible" : severity === "medium" ? "Moyenne" : "Élevée"}</Text></View>)}
      </View>
    </View>
  );
}

const createStyles = (colors: ThemeColors) => StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.surface },
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", padding: spacing.space4, paddingBottom: spacing.space2 },
  headerCopy: { gap: spacing.space1 },
  ink: { color: colors.ink },
  muted: { color: colors.inkMuted },
  link: { color: colors.brand },
  filters: { flexDirection: "row", gap: spacing.space2, paddingHorizontal: spacing.space4, paddingBottom: spacing.space3 },
  filter: { minHeight: spacing.tapMin, justifyContent: "center", paddingHorizontal: spacing.space3, borderWidth: 1, borderColor: colors.border, borderRadius: radius.radiusPill, backgroundColor: colors.surfaceRaised },
  filterSelected: { borderColor: colors.brand, backgroundColor: colors.brand },
  filterSelectedText: { color: colors.onBrand },
  mapFrame: { flex: 1, marginHorizontal: spacing.space3, overflow: "hidden", borderRadius: radius.radiusMd, position: "relative" },
  map: { flex: 1 },
  overlay: { alignItems: "center", alignSelf: "center", backgroundColor: colors.surfaceRaised, borderRadius: radius.radiusMd, gap: spacing.space2, padding: spacing.space3, position: "absolute", top: spacing.space3, maxWidth: "90%" },
  marker: { alignItems: "center", borderColor: colors.surfaceRaised, borderRadius: 20, borderWidth: 2, height: 40, justifyContent: "center", width: 40 },
  markerText: { fontSize: 18 },
  legend: { alignItems: "center", flexDirection: "row", gap: spacing.space3, padding: spacing.space3, paddingHorizontal: spacing.space4 },
  legendTitle: { color: colors.ink, fontWeight: "600" },
  legendItem: { alignItems: "center", flexDirection: "row", gap: spacing.space1 },
  legendDot: { borderRadius: 5, height: 10, width: 10 },
});
