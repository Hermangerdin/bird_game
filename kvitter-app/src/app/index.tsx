import { router } from "expo-router";
import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";
import { BirdMark, QrIcon } from "../components/icons";
import { Button, Screen, T } from "../components/ui";
import { makeStyles, useTheme } from "../lib/theme";

export default function Home() {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  return (
    <Screen style={{ paddingBottom: 36 }}>
      <View style={styles.center}>
        <View style={styles.moon}>
          <BirdMark size={104} color={theme.moon} eye={theme.name === "faltdagbok" ? theme.bg : theme.surface} />
        </View>
        <T style={styles.title}>Kvitter</T>
        <T kind="muted" style={styles.tagline}>{t("home.tagline")}</T>
      </View>
      <Button title={t("home.scan")} icon={<QrIcon color={theme.onAccent} />} onPress={() => router.push("/skanna")} />
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  center: { flex: 1, alignItems: "center", justifyContent: "center", gap: 14 },
  moon: {
    width: 168,
    height: 168,
    borderRadius: 84,
    backgroundColor: theme.surface,
    alignItems: "center",
    justifyContent: "center",
    boxShadow: theme.moonGlow,
  },
  title: { fontSize: theme.size.brand, lineHeight: Math.round(theme.size.brand * 1.12), fontFamily: theme.font.brand, marginTop: 8 },
  tagline: { fontSize: theme.size.muted + 3, lineHeight: Math.round((theme.size.muted + 3) * 1.4), textAlign: "center" },
}));
