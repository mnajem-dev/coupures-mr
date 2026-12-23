import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { v4 as uuid } from "uuid";
import { reportApi } from "@/src/api/client";
import type { ReportType } from "@/src/api/types";

export default function ReportScreen() {
  const [type, setType] = useState<ReportType>("power");
  const [comment, setComment] = useState("");
  const [neighborhoodId, setNeighborhoodId] = useState("");
  const [language, setLanguage] = useState<"fr" | "ar">("fr");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");

  async function submit() {
    setState("sending");
    try {
      // The UUID is created only when the user presses submit, including offline.
      const parsedNeighborhoodId = Number.parseInt(neighborhoodId, 10);
      if (!Number.isInteger(parsedNeighborhoodId) || parsedNeighborhoodId < 1) throw new Error("Neighborhood is required");
      const accessToken = await reportApi.getStoredAccessToken();
      const result = await reportApi.create({ client_id: uuid(), type, neighborhood_id: parsedNeighborhoodId, comment: comment.trim() || undefined, reported_at: new Date().toISOString() }, { language, accessToken: accessToken ?? "" });
      setState("sent");
      setComment("");
    } catch {
      setState("error");
    }
  }

  return <View style={styles.container}>
    <Text style={styles.title}>Signaler une coupure</Text>
    <Text style={styles.label}>Type de coupure</Text>
    <View style={styles.row}>
      {(["power", "water"] as const).map((option) => <Pressable key={option} onPress={() => setType(option)} style={[styles.choice, type === option && styles.choiceSelected]}>
        <Text style={type === option ? styles.choiceTextSelected : styles.choiceText}>{option === "power" ? "Électricité" : "Eau"}</Text>
      </Pressable>)}
    </View>
    <Text style={styles.label}>Commentaire (facultatif)</Text>
    <TextInput multiline maxLength={280} value={comment} onChangeText={setComment} placeholder="Décrivez la coupure" style={styles.input} />
    <Text style={styles.counter}>{comment.length}/280</Text>
    <Text style={styles.label}>Identifiant du quartier</Text>
    <TextInput keyboardType="number-pad" value={neighborhoodId} onChangeText={setNeighborhoodId} placeholder="Ex. 12" style={styles.input} />
    <Text style={styles.label}>Langue des messages</Text>
    <View style={styles.row}>{(["fr", "ar"] as const).map((option) => <Pressable key={option} onPress={() => setLanguage(option)} style={[styles.choice, language === option && styles.choiceSelected]}><Text style={language === option ? styles.choiceTextSelected : styles.choiceText}>{option.toUpperCase()}</Text></Pressable>)}</View>
    <Pressable disabled={state === "sending"} onPress={submit} style={styles.submit}><Text style={styles.submitText}>{state === "sending" ? "Envoi…" : "Envoyer le signalement"}</Text></Pressable>
    {state === "sent" && <Text style={styles.success}>Signalement envoyé.</Text>}
    {state === "error" && <Text style={styles.error}>Impossible d’envoyer le signalement.</Text>}
  </View>;
}

const styles = StyleSheet.create({
  container: { flex: 1, gap: 12, padding: 24 }, title: { fontSize: 24, fontWeight: "700", marginBottom: 12 }, label: { fontSize: 16, fontWeight: "600" }, row: { flexDirection: "row", gap: 12 }, choice: { borderColor: "#b8c2cc", borderWidth: 1, borderRadius: 8, padding: 14, flex: 1 }, choiceSelected: { backgroundColor: "#1769aa", borderColor: "#1769aa" }, choiceText: { textAlign: "center" }, choiceTextSelected: { color: "white", fontWeight: "700", textAlign: "center" }, input: { borderColor: "#b8c2cc", borderWidth: 1, borderRadius: 8, minHeight: 110, padding: 12, textAlignVertical: "top" }, counter: { color: "#667085", textAlign: "right" }, submit: { backgroundColor: "#1769aa", borderRadius: 8, padding: 16, marginTop: 8 }, submitText: { color: "white", fontWeight: "700", textAlign: "center" }, success: { color: "#087443" }, error: { color: "#b42318" }
});
