import { Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { CREDITS, LICENCE_URLS, creditFor } from "../data/credits";
import { theme } from "../lib/theme";
import { Button } from "./ui";

// The (i) sheet: licences and credits. It names the recordist and licence,
// never the species, so opening it doesn't spoil the round.
export function CreditsSheet({ visible, onClose, xc }: { visible: boolean; onClose: () => void; xc?: string }) {
  const current = xc ? creditFor(xc) : undefined;

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <Pressable style={styles.dim} onPress={onClose} accessibilityLabel="Stäng" />
      <View style={styles.sheet}>
        <Text style={styles.h}>Licenser och tack</Text>
        <ScrollView contentContainerStyle={{ gap: 12 }}>
          {current ? (
            <View>
              <Text style={styles.sub}>Det här ljudet</Text>
              <CreditRow {...current} />
            </View>
          ) : (
            <Text style={styles.muted}>Uppgifter om det här ljudet saknas ännu.</Text>
          )}
          <Text style={styles.sub}>Alla inspelningar</Text>
          {CREDITS.map((c) => (
            <CreditRow key={c.xc} {...c} />
          ))}
          <Text style={styles.muted}>
            Ljuden kommer från xeno-canto.org och har klippts och rensats för spelet.
          </Text>
        </ScrollView>
        <Button title="Stäng" variant="ghost" onPress={onClose} />
      </View>
    </Modal>
  );
}

function CreditRow({ xc, recordist, licence }: { xc: string; recordist: string; licence: string }) {
  const url = LICENCE_URLS[licence];
  return (
    <View style={styles.row}>
      <View style={{ flex: 1 }}>
        <Text style={styles.name}>{recordist}</Text>
        <Text style={styles.muted}>{xc}</Text>
      </View>
      <Text
        style={styles.chip}
        onPress={url ? () => Linking.openURL(url) : undefined}
        accessibilityRole={url ? "link" : undefined}
      >
        {licence}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  dim: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)" },
  sheet: {
    maxHeight: "75%",
    backgroundColor: theme.bg,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    padding: 20,
    gap: 12,
  },
  h: { fontSize: 20, fontWeight: "800", color: theme.ink },
  sub: { fontSize: 13, fontWeight: "700", color: theme.muted, marginBottom: 4 },
  row: { flexDirection: "row", alignItems: "center", gap: 8, borderBottomWidth: 1, borderBottomColor: theme.line, paddingBottom: 8 },
  name: { fontSize: 15, color: theme.ink },
  muted: { fontSize: 13, color: theme.muted },
  chip: { backgroundColor: theme.accent, color: theme.onAccent, fontWeight: "700", fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4, overflow: "hidden" },
});
