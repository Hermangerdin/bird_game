import Constants from "expo-constants";
import { useTranslation } from "react-i18next";
import { ScrollView, StyleSheet, View } from "react-native";
import { BirdMark } from "../components/icons";
import { Screen, T } from "../components/ui";
import { theme } from "../lib/theme";

export default function About() {
  const { t } = useTranslation();
  return (
    <Screen style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={styles.body}>
        <View style={styles.brand}>
          <BirdMark size={56} color={theme.moon} eye={theme.bgTop} />
          <T kind="title">Kvitter</T>
        </View>
        <T>{t("about.p1")}</T>
        <T>{t("about.p2")}</T>
        <T kind="muted">{t("about.version", { v: Constants.expoConfig?.version ?? "" })}</T>
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { padding: 24, gap: 16 },
  brand: { flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 6 },
});
