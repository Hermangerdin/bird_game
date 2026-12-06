import { ScrollView, StyleSheet, Text } from "react-native";
import { theme } from "../lib/theme";

export default function About() {
  return (
    <ScrollView contentContainerStyle={styles.screen}>
      <Text style={styles.h}>Om Kvitter</Text>
      <Text style={styles.p}>
        Kvitter är ett kortspel om fågelsång. Skanna QR-koden på ett kort, lyssna och gissa vilken
        fågel det är. Svaret visas bara om du själv väljer att öppna det.
      </Text>
      <Text style={styles.p}>
        Ljuden kommer från xeno-canto.org. Inspelarna och licenserna finns bakom (i)-knappen i
        spelaren.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { padding: 24, gap: 14, backgroundColor: theme.bg },
  h: { fontSize: 28, fontWeight: "800", color: theme.ink },
  p: { fontSize: 16, lineHeight: 24, color: theme.ink },
});
