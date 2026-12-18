import Constants from "expo-constants";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Linking, ScrollView, View } from "react-native";
import { Screen, T, Wordmark } from "../components/ui";
import { getContact, getGameInfo, getRules, type Contact, type GameInfo, type Ruleset } from "../lib/api";
import { makeStyles, useTheme } from "../lib/theme";

// About Kvitter. The game text, rules and contact come from the server
// (/v1/game/info, /v1/rules, /v1/contact). Without internet, the built-in
// text is shown instead.
export default function About() {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const [info, setInfo] = useState<GameInfo | null>(null);
  const [rules, setRules] = useState<Ruleset[]>([]);
  const [contact, setContact] = useState<Contact | null>(null);

  useEffect(() => {
    getGameInfo().then((r) => r.ok && setInfo(r.data));
    getRules().then((r) => r.ok && setRules(r.data.rulesets ?? []));
    getContact().then((r) => r.ok && setContact(r.data));
  }, []);

  const hasContact = !!(contact?.email || contact?.webPageUrl);

  return (
    <Screen style={{ padding: 0 }}>
      <ScrollView contentContainerStyle={styles.body}>
        <View style={styles.brand}>
          <Wordmark birdSize={56} size={theme.size.title + 8} />
        </View>
        {info?.header ? <T kind="label">{info.header}</T> : null}
        <T>{info?.description || t("about.p1")}</T>

        {rules.length > 0 && <T kind="title" style={styles.section}>{t("about.rules")}</T>}
        {rules.map((r) => (
          <View key={r.id} style={styles.ruleset}>
            <T kind="label">
              {r.ruleName}
              {r.experimental ? <T kind="muted">{`  ·  ${t("about.experimental")}`}</T> : null}
            </T>
            {r.rules.map((line, i) => (
              <View key={i} style={styles.rule}>
                <T style={styles.num}>{i + 1}.</T>
                <T style={{ flex: 1 }}>{line}</T>
              </View>
            ))}
          </View>
        ))}

        <T style={styles.section}>{t("about.p2")}</T>

        {hasContact && <T kind="title" style={styles.section}>{t("about.contact")}</T>}
        {contact?.email ? (
          <T style={styles.link} accessibilityRole="link" onPress={() => Linking.openURL(`mailto:${contact.email}`)}>
            {contact.email}
          </T>
        ) : null}
        {contact?.webPageUrl ? (
          <T style={styles.link} accessibilityRole="link" onPress={() => Linking.openURL(contact.webPageUrl)}>
            {contact.webPageUrl.replace(/^https?:\/\//, "")}
          </T>
        ) : null}

        <T kind="muted" style={styles.section}>{t("about.version", { v: Constants.expoConfig?.version ?? "" })}</T>
      </ScrollView>
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  body: { padding: 24, gap: 12, paddingBottom: 40 },
  brand: { flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 6 },
  section: { marginTop: 14 },
  ruleset: { gap: 4, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: theme.line },
  rule: { flexDirection: "row", gap: 8 },
  num: { width: 22, color: theme.muted },
  link: { textDecorationLine: "underline", color: theme.ink },
}));
