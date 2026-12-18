import { useTranslation } from "react-i18next";
import { Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { CREDITS, LICENCE_URLS, creditFor, type Credit } from "../data/credits";
import { makeStyles, useTheme } from "../lib/theme";
import { CloseIcon } from "./icons";
import { T } from "./ui";

// The (i) sheet: licences and credits. It names the recordist and licence,
// never the species, so opening it doesn't spoil the round.
export function CreditsSheet({ visible, onClose, xc }: { visible: boolean; onClose: () => void; xc?: string }) {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const current = xc ? creditFor(xc) : undefined;

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={styles.wrap}>
        <Pressable style={styles.dim} onPress={onClose} accessibilityLabel={t("credits.close")} />
        <View style={styles.sheet}>
          <View style={styles.grip} />
          <View style={styles.head}>
            <T kind="title" style={{ fontSize: 22 }}>{t("credits.title")}</T>
            <Pressable onPress={onClose} accessibilityLabel={t("credits.close")} style={styles.close}>
              <CloseIcon color={theme.ink} />
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={{ gap: 6, paddingBottom: 8 }}>
            <T kind="muted">{t("credits.note")}</T>
            <T kind="label" style={styles.sub}>{t("credits.thisSound")}</T>
            {current ? <CreditRow {...current} /> : <T kind="muted">{t("credits.missing")}</T>}
            <T kind="label" style={styles.sub}>{t("credits.all")}</T>
            {CREDITS.map((c) => (
              <CreditRow key={c.xc} {...c} />
            ))}
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

function CreditRow({ xc, recordist, licence }: Credit) {
  const theme = useTheme();
  const styles = useStyles();
  const url = LICENCE_URLS[licence];
  return (
    <View style={styles.row}>
      <View style={{ flex: 1 }}>
        <T>{recordist}</T>
        <T kind="muted">{xc}</T>
      </View>
      <Text style={styles.chip} onPress={url ? () => Linking.openURL(url) : undefined} accessibilityRole={url ? "link" : undefined}>
        {licence}
      </Text>
    </View>
  );
}

const useStyles = makeStyles((theme) => ({
  wrap: { flex: 1, justifyContent: "flex-end" },
  dim: { ...StyleSheet.absoluteFill, backgroundColor: theme.dim },
  sheet: { maxHeight: "78%", backgroundColor: theme.sheet, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 20, paddingTop: 10, gap: 10 },
  grip: { alignSelf: "center", width: 40, height: 5, borderRadius: 3, backgroundColor: theme.line },
  head: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  close: { width: 44, height: 44, alignItems: "flex-end", justifyContent: "center" },
  sub: { marginTop: 10 },
  row: { flexDirection: "row", alignItems: "center", gap: 10, borderBottomWidth: 1, borderBottomColor: theme.line, paddingVertical: 8 },
  chip: { backgroundColor: theme.accent, color: theme.onAccent, fontFamily: theme.font.bold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4, overflow: "hidden" },
}));
