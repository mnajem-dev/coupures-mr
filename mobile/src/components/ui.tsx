import { Stack } from "expo-router";
import { useState, type ReactNode } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import type { PressableProps, TextInputProps } from "react-native";
import { usesMocks } from "@/src/api/account";
import type { SubscriptionTypes } from "@/src/api/account/types";
import { useI18n } from "@/src/i18n";
import { lightColors as colors, radius, spacing } from "../../../design/tokens";
import { useTypography } from "./typography";

/** Pressable de React Native, avec l'anneau de focus du design system. */
export function FocusPressable({ style, onFocus, onBlur, ...props }: PressableProps) {
  const [focused, setFocused] = useState(false);
  return (
    <Pressable
      {...props}
      onFocus={(event) => {
        setFocused(true);
        onFocus?.(event);
      }}
      onBlur={(event) => {
        setFocused(false);
        onBlur?.(event);
      }}
      style={(state) => [typeof style === "function" ? style(state) : style, focused && styles.focusRing]}
    />
  );
}

/** TextInput de React Native, avec l'anneau de focus du design system. */
export function FocusTextInput({ style, onFocus, onBlur, ...props }: TextInputProps) {
  const [focused, setFocused] = useState(false);
  return (
    <TextInput
      {...props}
      onFocus={(event) => {
        setFocused(true);
        onFocus?.(event);
      }}
      onBlur={(event) => {
        setFocused(false);
        onBlur?.(event);
      }}
      style={[style, focused && styles.focusRing]}
    />
  );
}

/** Cadre d'un écran : titre, défilement, sens de lecture et bandeau « Mode démo » avec les mocks. */
export function Screen({ title, children }: { title: string; children: ReactNode }) {
  const { direction, t } = useI18n();
  const typography = useTypography();
  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={[styles.screenContent, { direction }]}
      keyboardShouldPersistTaps="handled"
      automaticallyAdjustKeyboardInsets
    >
      <Stack.Screen options={{ title }} />
      <Text accessibilityRole="header" style={[typography.title, styles.ink, styles.title]}>
        {title}
      </Text>
      {usesMocks ? <Notice kind="info">{t("common.demo")}</Notice> : null}
      {children}
    </ScrollView>
  );
}

export function Body({ children, strong }: { children: ReactNode; strong?: boolean }) {
  const typography = useTypography();
  return <Text style={[strong ? typography.bodyStrong : typography.body, styles.ink]}>{children}</Text>;
}

export function Heading({ children }: { children: ReactNode }) {
  const typography = useTypography();
  return (
    <Text accessibilityRole="header" style={[typography.heading, styles.ink]}>
      {children}
    </Text>
  );
}

export function Card({ children }: { children: ReactNode }) {
  return <View style={styles.card}>{children}</View>;
}

/** Puces « Électricité » et « Eau » : toujours l'icône et le mot. */
export function TypeChips({ types }: { types: SubscriptionTypes }) {
  const { t } = useI18n();
  const typography = useTypography();
  return (
    <View style={styles.chips}>
      {types !== "water" ? (
        <View style={[styles.chip, { backgroundColor: colors.powerTint }]}>
          <Text style={[typography.label, { color: colors.powerText }]}>⚡</Text>
          <Text style={[typography.label, { color: colors.powerText }]}>{t("type.power")}</Text>
        </View>
      ) : null}
      {types !== "power" ? (
        <View style={[styles.chip, { backgroundColor: colors.waterTint }]}>
          <Text style={[typography.label, { color: colors.waterText }]}>💧</Text>
          <Text style={[typography.label, { color: colors.waterText }]}>{t("type.water")}</Text>
        </View>
      ) : null}
    </View>
  );
}

type ButtonProps = {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "danger";
  busy?: boolean;
  disabled?: boolean;
};

export function Button({ label, onPress, variant = "primary", busy = false, disabled = false }: ButtonProps) {
  const typography = useTypography();
  const inactive = busy || disabled;
  const color = { primary: colors.onBrand, secondary: colors.brand, danger: colors.statusRejected }[variant];
  return (
    <FocusPressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: inactive, busy }}
      disabled={inactive}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        variant === "primary" && styles.buttonPrimary,
        variant === "danger" && styles.buttonDanger,
        (pressed || inactive) && styles.dimmed,
      ]}
    >
      {busy ? <ActivityIndicator color={color} /> : <Text style={[typography.bodyStrong, { color }]}>{label}</Text>}
    </FocusPressable>
  );
}

type FieldProps = Pick<
  TextInputProps,
  "value" | "onChangeText" | "placeholder" | "secureTextEntry" | "keyboardType" | "autoComplete" | "autoCapitalize" | "maxLength"
> & { label: string; error?: string; ltr?: boolean };

/** `ltr` : pour un numéro de téléphone, qui se lit de gauche à droite même en arabe. */
export function Field({ label, error, ltr, ...input }: FieldProps) {
  const { direction } = useI18n();
  const typography = useTypography();
  const rtl = direction === "rtl" && !ltr;
  return (
    <View style={styles.field}>
      <Body strong>{label}</Body>
      <FocusTextInput
        autoCapitalize="none"
        {...input}
        accessibilityLabel={label}
        placeholderTextColor={colors.inkMuted}
        style={[
          styles.input,
          { fontSize: typography.body.fontSize, fontFamily: typography.body.fontFamily },
          rtl ? styles.inputRtl : styles.inputLtr,
          error ? styles.inputError : null,
        ]}
      />
      {error ? <ErrorText>{error}</ErrorText> : null}
    </View>
  );
}

function ErrorText({ children }: { children: string }) {
  const typography = useTypography();
  return (
    <Text accessibilityLiveRegion="polite" style={[typography.body, styles.errorText]}>
      {children}
    </Text>
  );
}

const noticeColors = {
  error: { text: colors.statusRejected, background: colors.statusRejectedBg },
  success: { text: colors.statusResolved, background: colors.statusResolvedBg },
  info: { text: colors.statusInProgress, background: colors.statusInProgressBg },
};

export function Notice({ kind, children }: { kind: keyof typeof noticeColors; children: string }) {
  const typography = useTypography();
  const { text, background } = noticeColors[kind];
  return (
    <View accessibilityLiveRegion="polite" style={[styles.notice, { backgroundColor: background }]}>
      <Text style={[typography.body, { color: text }]}>{children}</Text>
    </View>
  );
}

export function Loading() {
  const { t } = useI18n();
  return (
    <View style={styles.loading}>
      <ActivityIndicator color={colors.brand} size="large" />
      <Body>{t("common.loading")}</Body>
    </View>
  );
}

type ChoiceProps<T extends string> = {
  label: string;
  /** `color` : couleur du mot quand l'option n'est pas choisie. */
  options: readonly { value: T; label: string; color?: string }[];
  value: T;
  onChange: (value: T) => void;
  disabled?: boolean;
  /** Options de même largeur sur une ligne : pour des libellés courts seulement. */
  equalWidth?: boolean;
};

export function ChoiceGroup<T extends string>({
  label,
  options,
  value,
  onChange,
  disabled = false,
  equalWidth = false,
}: ChoiceProps<T>) {
  const typography = useTypography();
  return (
    <View style={styles.field}>
      <Body strong>{label}</Body>
      <View accessibilityRole="radiogroup" accessibilityLabel={label} style={styles.choices}>
        {options.map((option) => {
          const selected = option.value === value;
          return (
            <FocusPressable
              key={option.value}
              accessibilityRole="radio"
              accessibilityLabel={option.label}
              accessibilityState={{ checked: selected, disabled }}
              disabled={disabled}
              onPress={() => onChange(option.value)}
              style={[
                styles.choice,
                equalWidth && styles.choiceEqual,
                selected && styles.buttonPrimary,
                disabled && styles.dimmed,
              ]}
            >
              <Text style={[typography.bodyStrong, styles.choiceText, { color: selected ? colors.onBrand : (option.color ?? colors.ink) }]}>
                {option.label}
              </Text>
            </FocusPressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.surface },
  screenContent: { flexGrow: 1, gap: spacing.space3, padding: spacing.space4, paddingBottom: spacing.tapMin },
  title: { marginBottom: spacing.space3 },
  ink: { color: colors.ink },
  card: {
    gap: spacing.space3,
    padding: spacing.space4,
    borderRadius: radius.radiusMd,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceRaised,
  },
  button: {
    minHeight: spacing.tapMin,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.space4,
    paddingVertical: spacing.space2,
    borderRadius: radius.radiusMd,
    borderWidth: 1,
    borderColor: colors.brand,
  },
  buttonPrimary: { backgroundColor: colors.brand, borderColor: colors.brand },
  buttonDanger: { borderColor: colors.statusRejected },
  // Épaisseur donnée par le token focus : « Anneau de focus clavier, 2px ».
  focusRing: { outlineWidth: 2, outlineStyle: "solid", outlineColor: colors.focus },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.space2 },
  chip: {
    flexDirection: "row",
    alignItems: "center",
    gap: spacing.space1,
    paddingHorizontal: spacing.space2,
    paddingVertical: spacing.space1,
    borderRadius: radius.radiusPill,
  },
  dimmed: { opacity: 0.6 },
  field: { gap: spacing.space2 },
  input: {
    minHeight: spacing.tapMin,
    paddingHorizontal: spacing.space3,
    borderRadius: radius.radiusSm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceRaised,
    color: colors.ink,
  },
  inputLtr: { direction: "ltr", writingDirection: "ltr" },
  inputRtl: { direction: "rtl", writingDirection: "rtl" },
  inputError: { borderColor: colors.statusRejected },
  errorText: { color: colors.statusRejected },
  notice: { padding: spacing.space3, borderRadius: radius.radiusMd },
  loading: { alignItems: "center", gap: spacing.space3, paddingVertical: spacing.space8 },
  choices: { flexDirection: "row", flexWrap: "wrap", gap: spacing.space3 },
  choice: {
    flexGrow: 1,
    maxWidth: "100%",
    minHeight: spacing.tapMin,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.space3,
    paddingVertical: spacing.space2,
    borderRadius: radius.radiusMd,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceRaised,
  },
  choiceEqual: { flexBasis: 0 },
  choiceText: { textAlign: "center" },
});
