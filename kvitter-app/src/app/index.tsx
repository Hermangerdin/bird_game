import { router } from "expo-router";
import { StyleSheet, Text, View } from "react-native";
import { Button } from "../components/ui";
import { theme } from "../lib/theme";

export default function Home() {
  return (
    <View style={styles.screen}>
      <View style={styles.center}>
        <Text style={styles.title}>Kvitter</Text>
        <Text style={styles.sub}>Skanna ett kort och lyssna.{"\n"}Vilken fågel är det?</Text>
      </View>
      <Button title="Skanna" onPress={() => router.push("/skanna")} />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: 24, paddingBottom: 40, backgroundColor: theme.bg },
  center: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12 },
  title: { fontSize: 56, fontWeight: "800", color: theme.ink },
  sub: { fontSize: 17, textAlign: "center", color: theme.muted },
});
