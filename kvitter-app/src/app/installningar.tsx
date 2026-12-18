import { useTranslation } from "react-i18next";
import { Pressable, ScrollView, StyleSheet, Switch, View } from "react-native";
import { Screen, T } from "../components/ui";
import { phoneLanguage } from "../i18n";
import { useSettings, type Settings } from "../lib/settings";
import { THEMES } from "../lib/theme";
import { makeStyles, useTheme } from "../lib/theme";

const LANG_NAMES = { sv: "Svenska", en: "English" } as const;
const PLAY_TIMES: Settings["playSeconds"][] = [30, 60, 120, 0];

export default function SettingsScreen() {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const { settings, update } = useSettings();
  // Switch colours for the web preview (ignored on phones).
  const WEB_SWITCH = { activeThumbColor: "#ffffff", activeTrackColor: theme.accent } as object;

  const themeOptions = (Object.keys(THEMES) as Settings["theme"][]).map((name) => ({
    value: name,
    label: t(`settings.${name}`),
    note: t(`settings.${name}Note`),
  }));

  const langOptions: { value: Settings["language"]; label: string; note?: string }[] = [
    { value: "auto", label: t("settings.auto"), note: t("settings.autoNow", { lang: LANG_NAMES[phoneLanguage()] }) },
    { value: "sv", label: LANG_NAMES.sv },
    { value: "en", label: LANG_NAMES.en },
  ];

  return (
    <Screen style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={styles.body}>
        <T kind="label" style={styles.section}>{t("settings.look")}</T>
        <View style={styles.group}>
          {themeOptions.map((o, i) => {
            const on = settings.theme === o.value;
            return (
              <Pressable
                key={o.value}
                onPress={() => update({ theme: o.value })}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                style={[styles.row, i > 0 && styles.divider]}
              >
                <View style={[styles.swatch, { backgroundColor: THEMES[o.value].bg, borderColor: THEMES[o.value].accent }]} />
                <View style={{ flex: 1 }}>
                  <T kind="label">{o.label}</T>
                  <T kind="muted">{o.note}</T>
                </View>
                <View style={[styles.radio, on && styles.radioOn]} />
              </Pressable>
            );
          })}
        </View>

        <T kind="label" style={styles.section}>{t("settings.language")}</T>
        <View style={styles.group}>
          {langOptions.map((o, i) => {
            const on = settings.language === o.value;
            return (
              <Pressable
                key={o.value}
                onPress={() => update({ language: o.value })}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                style={[styles.row, i > 0 && styles.divider]}
              >
                <View style={{ flex: 1 }}>
                  <T kind="label">{o.label}</T>
                  {o.note ? <T kind="muted">{o.note}</T> : null}
                </View>
                <View style={[styles.radio, on && styles.radioOn]} />
              </Pressable>
            );
          })}
        </View>

        <T kind="label" style={styles.section}>{t("settings.playTime")}</T>
        <View style={styles.segment}>
          {PLAY_TIMES.map((s, i) => {
            const on = settings.playSeconds === s;
            return (
              <Pressable
                key={s}
                onPress={() => update({ playSeconds: s })}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                style={[styles.seg, i > 0 && styles.segDivider, on && styles.segOn]}
              >
                <T style={[styles.segText, on && { color: theme.onAccent }]}>
                  {s === 0 ? t("settings.off") : s < 120 ? `${s} s` : `${s / 60} min`}
                </T>
              </Pressable>
            );
          })}
        </View>
        <T kind="muted">{t("settings.playTimeNote")}</T>

        <T kind="label" style={styles.section}>{t("settings.offline")}</T>
        <View style={styles.group}>
          <View style={styles.row}>
            <View style={{ flex: 1 }}>
              <T kind="label">{t("settings.downloadAll")}</T>
              <T kind="muted">{t("settings.downloadAllNote")}</T>
            </View>
            <Switch
              value={settings.downloadAll}
              onValueChange={(v) => update({ downloadAll: v })}
              trackColor={{ false: theme.line, true: theme.accent }}
              thumbColor="#ffffff"
              {...WEB_SWITCH}
            />
          </View>
          <View style={[styles.row, styles.divider]}>
            <T kind="label" style={{ flex: 1 }}>{t("settings.wifiOnly")}</T>
            <Switch
              value={settings.wifiOnly}
              onValueChange={(v) => update({ wifiOnly: v })}
              trackColor={{ false: theme.line, true: theme.accent }}
              thumbColor="#ffffff"
              {...WEB_SWITCH}
            />
          </View>
        </View>

        <T kind="muted" style={styles.saved}>{t("settings.saved")}</T>
      </ScrollView>
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  body: { padding: 20, gap: 10, paddingBottom: 40 },
  section: { marginTop: 14 },
  group: { borderWidth: 1.5, borderColor: theme.line, borderRadius: theme.radius, overflow: "hidden" },
  row: { flexDirection: "row", alignItems: "center", gap: 12, paddingHorizontal: 14, paddingVertical: 12, minHeight: 56 },
  divider: { borderTopWidth: 1, borderTopColor: theme.line },
  swatch: { width: 28, height: 28, borderRadius: 14, borderWidth: 6 },
  radio: { width: 22, height: 22, borderRadius: 11, borderWidth: 2, borderColor: theme.line },
  radioOn: { borderWidth: 7, borderColor: theme.accent },
  segment: { flexDirection: "row", borderWidth: 1.5, borderColor: theme.line, borderRadius: theme.radius, overflow: "hidden" },
  seg: { flex: 1, alignItems: "center", justifyContent: "center", minHeight: 48 },
  segDivider: { borderLeftWidth: 1, borderLeftColor: theme.line },
  segOn: { backgroundColor: theme.accent },
  segText: { fontFamily: theme.font.semibold },
  saved: { textAlign: "center", marginTop: 18 },
}));
