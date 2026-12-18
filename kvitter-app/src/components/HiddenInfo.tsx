import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, StyleSheet, View } from "react-native";
import type { Bird } from "../lib/birds";
import { makeStyles, useTheme } from "../lib/theme";
import { ChevronDown, ChevronUp } from "./icons";
import { T } from "./ui";

// The drop-down under the player. Always starts closed, and the parent gives
// it a new `key` for every card so it closes again on the next scan.
export function HiddenInfo({ bird }: { bird: Bird }) {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <View style={styles.box}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen((o) => !o)}
        style={styles.head}
      >
        <View>
          <T kind="label">{t("info.title")}</T>
          {!open && <T kind="muted">{t("info.warn")}</T>}
        </View>
        {open ? <ChevronUp color={theme.ink} /> : <ChevronDown color={theme.ink} />}
      </Pressable>

      {open && (
        <View style={styles.body}>
          <T style={styles.name}>{bird.name}</T>
          <T style={styles.latin}>{bird.latin}</T>
          <View style={styles.row}>
            <T kind="muted">{t("info.wingspan")}</T>
            <T>{bird.wingspan}</T>
          </View>
          {bird.xc ? (
            <View style={styles.row}>
              <T kind="muted">{t("info.recording")}</T>
              <T>{bird.xc}</T>
            </View>
          ) : null}
        </View>
      )}
    </View>
  );
}

const useStyles = makeStyles((theme) => ({
  box: { borderWidth: 1.5, borderColor: theme.line, borderRadius: theme.radius },
  head: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: 14, minHeight: 56 },
  body: { borderTopWidth: 1, borderTopColor: theme.line, padding: 14, gap: 4 },
  name: { fontSize: theme.size.title - 2, lineHeight: Math.round((theme.size.title - 2) * 1.15), fontFamily: theme.font.bold },
  // Nattsång has no italic font, so it slants the regular one.
  latin: { fontFamily: theme.font.italic, fontStyle: theme.font.italic === theme.font.regular ? "italic" : "normal", color: theme.muted, marginBottom: 6 },
  row: { flexDirection: "row", justifyContent: "space-between" },
}));
