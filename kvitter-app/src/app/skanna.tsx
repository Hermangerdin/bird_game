import { CameraView, useCameraPermissions, type BarcodeScanningResult } from "expo-camera";
import * as Haptics from "expo-haptics";
import { router, useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Platform, StyleSheet, View } from "react-native";
import { TorchIcon } from "../components/icons";
import { Button, Screen, T } from "../components/ui";
import { DEMO_CODE } from "../lib/birds";
import { parseCardCode } from "../lib/qr";
import { makeStyles, useTheme } from "../lib/theme";

// The demo link shows in development builds (Expo Go), or when the web
// preview is built with EXPO_PUBLIC_DEMO=1.
const SHOW_DEMO = __DEV__ || process.env.EXPO_PUBLIC_DEMO === "1";

function buzz(type: Haptics.NotificationFeedbackType) {
  if (Platform.OS !== "web") Haptics.notificationAsync(type).catch(() => {});
}

export default function Scan() {
  const theme = useTheme();
  const styles = useStyles();
  const { t } = useTranslation();
  const [permission, requestPermission] = useCameraPermissions();
  const [focused, setFocused] = useState(false);
  const [torch, setTorch] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const busy = useRef(false); // stops one card being read many times

  // Only run the camera while this screen is showing.
  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      busy.current = false;
      setMessage(null);
      return () => {
        setFocused(false);
        setTorch(false);
      };
    }, []),
  );

  const open = (code: string) => router.push({ pathname: "/spela/[id]", params: { id: code } });

  const onScanned = useCallback((result: BarcodeScanningResult) => {
    if (busy.current) return;
    busy.current = true;
    const code = parseCardCode(result.data);
    if (code) {
      buzz(Haptics.NotificationFeedbackType.Success);
      open(code);
    } else {
      buzz(Haptics.NotificationFeedbackType.Warning);
      setMessage(t("scan.notCard"));
      setTimeout(() => (busy.current = false), 1500);
    }
  }, [t]);

  if (!permission) return <Screen />;

  if (!permission.granted) {
    return (
      <Screen style={styles.ask}>
        <T style={{ textAlign: "center" }}>{t("scan.permission")}</T>
        <Button title={t("scan.allow")} onPress={requestPermission} />
      </Screen>
    );
  }

  return (
    <Screen style={{ padding: 0, gap: 0 }}>
      <View style={styles.cam}>
        {focused && (
          <CameraView
            style={StyleSheet.absoluteFill}
            facing="back"
            enableTorch={torch}
            barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
            onBarcodeScanned={onScanned}
          />
        )}
        <View style={styles.frame} pointerEvents="none">
          <View style={[styles.corner, { top: 0, left: 0, borderRightWidth: 0, borderBottomWidth: 0, borderTopLeftRadius: 14 }]} />
          <View style={[styles.corner, { top: 0, right: 0, borderLeftWidth: 0, borderBottomWidth: 0, borderTopRightRadius: 14 }]} />
          <View style={[styles.corner, { bottom: 0, left: 0, borderRightWidth: 0, borderTopWidth: 0, borderBottomLeftRadius: 14 }]} />
          <View style={[styles.corner, { bottom: 0, right: 0, borderLeftWidth: 0, borderTopWidth: 0, borderBottomRightRadius: 14 }]} />
        </View>
      </View>
      <View style={styles.bottom}>
        <T style={[styles.hint, message ? { color: theme.accentSoft } : null]}>{message ?? t("scan.hint")}</T>
        <Button
          variant="ghost"
          title={torch ? t("scan.torchOff") : t("scan.torch")}
          icon={<TorchIcon color={theme.ink} size={18} />}
          onPress={() => setTorch((v) => !v)}
          style={styles.torch}
        />
        {SHOW_DEMO && (
          <T kind="muted" style={styles.demo} onPress={() => open(DEMO_CODE)} accessibilityRole="link">
            {t("scan.demo")}
          </T>
        )}
      </View>
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  ask: { justifyContent: "center", gap: 20, padding: 32 },
  cam: { flex: 1, margin: 16, marginBottom: 0, borderRadius: 24, overflow: "hidden", backgroundColor: "#0b0e22", alignItems: "center", justifyContent: "center" },
  frame: { width: 230, height: 230 },
  corner: { position: "absolute", width: 48, height: 48, borderWidth: 5, borderColor: theme.accent },
  bottom: { padding: 20, gap: 14, alignItems: "center" },
  hint: { textAlign: "center", fontSize: 17 },
  torch: { alignSelf: "center", minHeight: 46, paddingVertical: 10, borderRadius: 999 },
  demo: { textDecorationLine: "underline", paddingVertical: 6 },
}));
