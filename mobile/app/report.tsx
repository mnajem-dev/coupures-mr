import { useMemo, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { uuid } from "expo";
import { reportApi } from "@/src/api/client";
import type { ReportType } from "@/src/api/types";
import { NeighborhoodPicker } from "@/src/components/NeighborhoodPicker";
import { useTypography, type Typography } from "@/src/components/typography";
import { FocusPressable as Pressable, FocusTextInput as TextInput } from "@/src/components/ui";
import { useI18n } from "@/src/i18n";
import { lightColors as colors, radius, spacing } from "../../design/tokens";

export default function ReportScreen() {
  return <ScrollView style={{ backgroundColor: colors.surface }} contentContainerStyle={{ flexGrow: 1 }} keyboardShouldPersistTaps="handled" automaticallyAdjustKeyboardInsets>
    <ReportForm />
  </ScrollView>;
}

function ReportForm() {
  const { language: appLanguage, direction, t } = useI18n();
  const typography = useTypography();
  const styles = useMemo(() => createStyles(typography), [typography]);
  const [type, setType] = useState<ReportType>("power");
  const [comment, setComment] = useState("");
  const [neighborhoodId, setNeighborhoodId] = useState("");
  const [language, setLanguage] = useState<"fr" | "ar">(appLanguage);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");

  async function submit() {
    setState("sending");
    try {
      // The UUID is created only when the user presses submit, including offline.
      const parsedNeighborhoodId = Number.parseInt(neighborhoodId, 10);
      if (!Number.isInteger(parsedNeighborhoodId) || parsedNeighborhoodId < 1) throw new Error("Neighborhood is required");
      const result = await reportApi.create({ client_id: uuid.v4(), type, neighborhood_id: parsedNeighborhoodId, comment: comment.trim() || undefined, reported_at: new Date().toISOString() }, { language });
      setState("sent");
      setComment("");
    } catch {
      setState("error");
    }
  }

  return <View style={styles.container}>
    <Text style={styles.title}>{t("report.title")}</Text>
    <Text style={styles.label}>{t("report.type")}</Text>
    <View style={styles.row}>
      {(["power", "water"] as const).map((option) => <Pressable key={option} onPress={() => setType(option)} style={[styles.choice, type === option && styles.choiceSelected]}>
        <Text style={type === option ? styles.choiceTextSelected : [styles.choiceText, option === "power" ? styles.powerText : styles.waterText]}>{option === "power" ? `⚡ ${t("type.power")}` : `💧 ${t("type.water")}`}</Text>
      </Pressable>)}
    </View>
    <Text style={styles.label}>{t("report.comment")}</Text>
    <TextInput multiline maxLength={280} value={comment} onChangeText={setComment} placeholder={t("report.commentHint")} placeholderTextColor={colors.inkMuted} style={[styles.input, styles.comment, { direction, writingDirection: direction }]} />
    <Text style={styles.counter}>{comment.length}/280</Text>
    <NeighborhoodPicker value={neighborhoodId} onChange={setNeighborhoodId} />
    <Text style={styles.label}>{t("report.language")}</Text>
    <View style={styles.row}>{(["fr", "ar"] as const).map((option) => <Pressable key={option} onPress={() => setLanguage(option)} style={[styles.choice, language === option && styles.choiceSelected]}><Text style={language === option ? styles.choiceTextSelected : styles.choiceText}>{option.toUpperCase()}</Text></Pressable>)}</View>
    <Pressable disabled={state === "sending"} onPress={submit} style={styles.submit}><Text style={styles.submitText}>{state === "sending" ? t("report.sending") : t("report.submit")}</Text></Pressable>
    {state === "sent" && <Text style={styles.success}>{t("report.sent")}</Text>}
    {state === "error" && <Text style={styles.error}>{t("report.error")}</Text>}
  </View>;
}

const createStyles = (typography: Typography) => StyleSheet.create({
  container: { flexGrow: 1, gap: spacing.space3, padding: spacing.space4, backgroundColor: colors.surface },
  title: { ...typography.title, color: colors.ink, marginBottom: spacing.space3 },
  label: { ...typography.bodyStrong, color: colors.ink },
  row: { flexDirection: "row", gap: spacing.space3 },
  choice: { flex: 1, minHeight: spacing.tapMin, justifyContent: "center", paddingHorizontal: spacing.space3, paddingVertical: spacing.space2, borderWidth: 1, borderColor: colors.border, borderRadius: radius.radiusMd, backgroundColor: colors.surfaceRaised },
  choiceSelected: { backgroundColor: colors.brand, borderColor: colors.brand },
  choiceText: { ...typography.bodyStrong, color: colors.ink, textAlign: "center" },
  choiceTextSelected: { ...typography.bodyStrong, color: colors.onBrand, textAlign: "center" },
  powerText: { color: colors.powerText },
  waterText: { color: colors.waterText },
  input: { minHeight: spacing.tapMin, paddingHorizontal: spacing.space3, borderWidth: 1, borderColor: colors.border, borderRadius: radius.radiusSm, backgroundColor: colors.surfaceRaised, color: colors.ink, fontSize: typography.body.fontSize, fontFamily: typography.body.fontFamily },
  comment: { minHeight: 110, paddingVertical: spacing.space3, textAlignVertical: "top" },
  counter: { ...typography.small, color: colors.inkMuted, textAlign: "right" },
  submit: { minHeight: spacing.tapMin, justifyContent: "center", paddingHorizontal: spacing.space4, paddingVertical: spacing.space2, marginTop: spacing.space2, borderRadius: radius.radiusMd, backgroundColor: colors.brand },
  submitText: { ...typography.bodyStrong, color: colors.onBrand, textAlign: "center" },
  success: { ...typography.body, color: colors.statusResolved, backgroundColor: colors.statusResolvedBg, padding: spacing.space3, borderRadius: radius.radiusMd },
  error: { ...typography.body, color: colors.statusRejected, backgroundColor: colors.statusRejectedBg, padding: spacing.space3, borderRadius: radius.radiusMd },
});
