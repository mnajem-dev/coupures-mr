import { Link, router, Stack, useFocusEffect } from "expo-router";
import { useCallback, useMemo, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View, useColorScheme } from "react-native";
import MapView, { Marker, type Region } from "react-native-maps";

import { incidentApi } from "@/src/api/client";
import type { IncidentMap, IncidentSeverity, ReportType } from "@/src/api/types";
import { useTypography } from "@/src/components/typography";
import { FocusPressable as Pressable } from "@/src/components/ui";
import { useI18n } from "@/src/i18n";
import { lightColors, darkColors, radius, spacing, type ColorName } from "../../design/tokens";

type ThemeColors = Record<ColorName, string>;

type Filter = "all" | ReportType;

const NOUAKCHOTT: Region = {
  latitude: 18.0735,
  longitude: -15.9582,
  latitudeDelta: 0.18,
  longitudeDelta: 0.18,
};

const FILTERS: Filter[] = ["all", "water", "power"];

export function severityColor(severity: IncidentSeverity, colors: ThemeColors = lightColors): string {
  return { low: colors.statusResolved, medium: colors.statusConfirmed, high: colors.statusRejected }[severity];
}

export default function MapScreen() {
  const { t, direction } = useI18n();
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

  // La carte reste montée sous les autres écrans : on recharge à chaque retour, par exemple après un signalement.
  useFocusEffect(useCallback(() => { void load(filter); }, [filter, load]));

  const features = useMemo(() => data?.features ?? [], [data]);

  return (
    <View style={[styles.container, { direction }]}>
      <Stack.Screen options={{ title: t("map.title") }} />
      <View style={styles.header}>
        <View style={styles.headerCopy}>
          <Text style={[typography.title, styles.ink]}>{t("map.title")}</Text>
          <Text style={[typography.body, styles.muted]}>{t("map.subtitle")}</Text>
        </View>
        <Link href="/report" style={[typography.bodyStrong, styles.link]}>{t("map.report")}</Link>
      </View>

      <View style={[styles.filters, { direction }]} accessibilityRole="radiogroup" accessibilityLabel={t("map.filter")}>
        {FILTERS.map((value) => {
          const label = value === "all" ? t("map.all") : `${value === "water" ? "💧" : "⚡"} ${t(`type.${value}`)}`;
          const selected = filter === value;
          return <Pressable key={value} accessibilityRole="radio" accessibilityLabel={label} accessibilityState={{ checked: selected }} onPress={() => setFilter(value)} style={[styles.filter, selected && styles.filterSelected]}>
            <Text style={[typography.body, selected ? styles.filterSelectedText : styles.ink]}>{label}</Text>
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
              title={t(`incident.${properties.type}`)}
              description={`${t("incident.reports", { count: String(properties.reports_count) })} · ${t(`incident.${properties.severity}`)}`}
              onPress={() => router.push(`/incidents/${properties.id}`)}
            >
              <View style={[styles.marker, { backgroundColor: properties.type === "water" ? colors.waterTint : colors.powerTint, borderColor: severityColor(properties.severity, colors) }]}>
                <Text style={[typography.bodyStrong, { color: properties.type === "water" ? colors.waterText : colors.powerText }]}>{properties.type === "water" ? "💧" : "⚡"} {t(`type.${properties.type}`)}</Text>
              </View>
            </Marker>;
          })}
        </MapView>
        {loading ? <View style={styles.overlay}><ActivityIndicator color={colors.brand} /><Text style={[typography.body, styles.ink]}>{t("common.loading")}</Text></View> : null}
        {!loading && error ? <View style={styles.overlay}><Text accessibilityLiveRegion="polite" style={[typography.body, { color: colors.statusRejected }]}>{t("map.error")}</Text><Pressable onPress={() => void load(filter)} style={styles.retry}><Text style={[typography.bodyStrong, styles.link]}>{t("common.retry")}</Text></Pressable></View> : null}
        {!loading && !error && features.length === 0 ? <View style={styles.overlay}><Text style={[typography.body, styles.muted]}>{t("map.empty")}</Text></View> : null}
      </View>

      <View style={styles.legend}>
        <Text style={[typography.bodyStrong, styles.legendTitle]}>{t("incident.severity")}</Text>
        {(["low", "medium", "high"] as const).map((severity) => <View key={severity} style={styles.legendItem}><View style={[styles.legendDot, { backgroundColor: severityColor(severity, colors) }]} /><Text style={[typography.body, styles.muted]}>{t(`incident.${severity}`)}</Text></View>)}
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
  link: { color: colors.brand, minHeight: spacing.tapMin, textAlignVertical: "center" },
  filters: { flexDirection: "row", gap: spacing.space2, paddingHorizontal: spacing.space4, paddingBottom: spacing.space3 },
  filter: { minHeight: spacing.tapMin, justifyContent: "center", paddingHorizontal: spacing.space3, borderWidth: 1, borderColor: colors.border, borderRadius: radius.radiusPill, backgroundColor: colors.surfaceRaised },
  filterSelected: { borderColor: colors.brand, backgroundColor: colors.brand },
  filterSelectedText: { color: colors.onBrand },
  mapFrame: { flex: 1, marginHorizontal: spacing.space3, overflow: "hidden", borderRadius: radius.radiusMd, position: "relative" },
  map: { flex: 1 },
  overlay: { alignItems: "center", alignSelf: "center", backgroundColor: colors.surfaceRaised, borderRadius: radius.radiusMd, gap: spacing.space2, padding: spacing.space3, position: "absolute", top: spacing.space3, maxWidth: "90%" },
  marker: { alignItems: "center", borderRadius: radius.radiusPill, borderWidth: 2, minHeight: spacing.tapMin, minWidth: spacing.tapMin, paddingHorizontal: spacing.space2, justifyContent: "center" },
  retry: { minHeight: spacing.tapMin, justifyContent: "center" },
  legend: { alignItems: "center", flexDirection: "row", flexWrap: "wrap", gap: spacing.space3, padding: spacing.space3, paddingHorizontal: spacing.space4 },
  legendTitle: { color: colors.ink, fontWeight: "600" },
  legendItem: { alignItems: "center", flexDirection: "row", gap: spacing.space1 },
  legendDot: { borderRadius: 5, height: 10, width: 10 },
});
