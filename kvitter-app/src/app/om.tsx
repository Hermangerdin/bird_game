import Constants from "expo-constants";
import { useTranslation } from "react-i18next";
import { ScrollView, StyleSheet, View } from "react-native";
import { Screen, T, Wordmark } from "../components/ui";
import { makeStyles, useTheme } from "../lib/theme";

export default function About() {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  return (
    <Screen style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={styles.body}>
        <View style={styles.brand}>
          <Wordmark birdSize={56} size={theme.size.title + 8} />
        </View>
        <T>{t("about.p1")}</T>
        <T>{t("about.p2")}</T>
        <T kind="muted">{t("about.version", { v: Constants.expoConfig?.version ?? "" })}</T>
      </ScrollView>
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  body: { padding: 24, gap: 16 },
  brand: { flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 6 },
}));
