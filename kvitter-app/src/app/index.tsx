import { router } from "expo-router";
import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";
import { BirdMark, QrIcon } from "../components/icons";
import { Button, Screen, T } from "../components/ui";
import { theme } from "../lib/theme";

export default function Home() {
  const { t } = useTranslation();
  return (
    <Screen style={{ paddingBottom: 36 }}>
      <View style={styles.center}>
        <View style={styles.moon}>
          <BirdMark size={104} color={theme.moon} eye={theme.surface} />
        </View>
        <T style={styles.title}>Kvitter</T>
        <T kind="muted" style={styles.tagline}>{t("home.tagline")}</T>
      </View>
      <Button title={t("home.scan")} icon={<QrIcon color={theme.onAccent} />} onPress={() => router.push("/skanna")} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: "center", justifyContent: "center", gap: 14 },
  moon: {
    width: 168,
    height: 168,
    borderRadius: 84,
    backgroundColor: theme.surface,
    alignItems: "center",
    justifyContent: "center",
    boxShadow: "0 0 40px rgba(244,239,208,0.18)",
  },
  title: { fontSize: 56, lineHeight: 62, fontFamily: theme.font.bold, marginTop: 8 },
  tagline: { fontSize: 17, lineHeight: 24, textAlign: "center" },
});
