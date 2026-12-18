import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { getLicence, type Licence } from "../lib/api";
import { DEMO_CODE } from "../lib/birds";
import { makeStyles, useTheme } from "../lib/theme";
import { CloseIcon } from "./icons";
import { T } from "./ui";

type Load = { state: "loading" } | { state: "ready"; licence: Licence } | { state: "failed" } | { state: "demo" };

// The (i) sheet: who recorded this sound and under which licence, from
// GET /v1/bird/{id}/licence. It never shows the species, so opening it
// doesn't spoil the round.
export function CreditsSheet({ visible, onClose, code }: { visible: boolean; onClose: () => void; code?: string }) {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const [load, setLoad] = useState<Load>({ state: "loading" });

  useEffect(() => {
    if (!visible || !code) return;
    if (code === DEMO_CODE) return setLoad({ state: "demo" });
    if (load.state === "ready") return;
    let live = true;
    setLoad({ state: "loading" });
    getLicence(code).then((r) => live && setLoad(r.ok ? { state: "ready", licence: r.data } : { state: "failed" }));
    return () => {
      live = false;
    };
  }, [visible, code]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={styles.wrap}>
        <Pressable style={styles.dim} onPress={onClose} accessibilityLabel={t("credits.close")} />
        <View style={styles.sheet}>
          <View style={styles.grip} />
          <View style={styles.head}>
            <T kind="title" style={{ fontSize: theme.size.title - 6 }}>{t("credits.title")}</T>
            <Pressable onPress={onClose} accessibilityLabel={t("credits.close")} style={styles.close}>
              <CloseIcon color={theme.ink} />
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={{ gap: 6, paddingBottom: 8 }}>
            <T kind="label" style={styles.sub}>{t("credits.thisSound")}</T>
            {load.state === "loading" && (
              <View style={styles.row}>
                <ActivityIndicator color={theme.accent} />
                <T kind="muted">{t("credits.loading")}</T>
              </View>
            )}
            {load.state === "failed" && <T kind="muted">{t("credits.missing")}</T>}
            {load.state === "demo" && <T>{t("credits.demo")}</T>}
            {load.state === "ready" && <LicenceRows licence={load.licence} />}
            {load.state !== "demo" && <T kind="muted" style={styles.sub}>{t("credits.note")}</T>}
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

function LicenceRows({ licence: l }: { licence: Licence }) {
  const styles = useStyles();
  const { t } = useTranslation();
  const open = (url: string) => (url ? () => Linking.openURL(url) : undefined);
  // The server leaves fields empty ("") when it doesn't know them, so only
  // filled-in rows are shown.
  const sourceText = [l.source, l.xcNumber].filter(Boolean).join(" · ");
  if (!l.recordedBy && !sourceText && !l.licence) return <T kind="muted">{t("credits.unknown")}</T>;
  return (
    <View>
      {l.recordedBy ? (
        <Row label={t("credits.recordedBy")}>
          <T>{l.recordedBy}</T>
        </Row>
      ) : null}
      {sourceText ? (
        <Row label={t("credits.source")}>
          <T style={l.sourceUrl ? styles.link : undefined} onPress={open(l.sourceUrl)} accessibilityRole={l.sourceUrl ? "link" : undefined}>
            {sourceText}
          </T>
        </Row>
      ) : null}
      {l.licence ? (
        <Row label={t("credits.licence")}>
          <Text style={styles.chip} onPress={open(l.licenceUrl)} accessibilityRole={l.licenceUrl ? "link" : undefined}>
            {l.licence}
          </Text>
        </Row>
      ) : null}
      {l.modified ? (
        <Row label={t("credits.modified")}>
          <T>{l.modified}</T>
        </Row>
      ) : null}
    </View>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  const styles = useStyles();
  return (
    <View style={styles.row}>
      <T kind="muted" style={styles.rowLabel}>{label}</T>
      <View style={{ flex: 1, alignItems: "flex-start" }}>{children}</View>
    </View>
  );
}

const useStyles = makeStyles((theme) => ({
  wrap: { flex: 1, justifyContent: "flex-end" },
  dim: { ...StyleSheet.absoluteFill, backgroundColor: theme.dim },
  sheet: { maxHeight: "78%", backgroundColor: theme.sheet, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 20, paddingTop: 10, paddingBottom: 32, gap: 10 },
  grip: { alignSelf: "center", width: 40, height: 5, borderRadius: 3, backgroundColor: theme.line },
  head: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  close: { width: 44, height: 44, alignItems: "flex-end", justifyContent: "center" },
  sub: { marginTop: 10 },
  row: { flexDirection: "row", alignItems: "center", gap: 10, borderBottomWidth: 1, borderBottomColor: theme.line, paddingVertical: 10 },
  rowLabel: { width: 110 },
  link: { textDecorationLine: "underline" },
  chip: { backgroundColor: theme.accent, color: theme.onAccent, fontFamily: theme.font.bold, fontSize: 13, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4, overflow: "hidden" },
}));
