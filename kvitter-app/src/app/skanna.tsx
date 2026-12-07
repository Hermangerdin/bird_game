import { CameraView, useCameraPermissions, type BarcodeScanningResult } from "expo-camera";
import * as Haptics from "expo-haptics";
import { router, useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Button } from "../components/ui";
import { birdFromQr } from "../lib/birds";
import { theme } from "../lib/theme";

export default function Scan() {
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

  const onScanned = useCallback((result: BarcodeScanningResult) => {
    if (busy.current) return;
    busy.current = true;
    const bird = birdFromQr(result.data);
    if (bird) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      router.push({ pathname: "/spela/[id]", params: { id: bird.code } });
    } else {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning);
      setMessage("Det här är inte ett Kvitter-kort. Försök med ett annat.");
      setTimeout(() => (busy.current = false), 1500);
    }
  }, []);

  if (!permission) return <View style={styles.screen} />;

  if (!permission.granted) {
    return (
      <View style={[styles.screen, styles.pad]}>
        <Text style={styles.text}>Kvitter behöver kameran för att läsa QR-koden på korten.</Text>
        <Button title="Tillåt kameran" onPress={requestPermission} />
      </View>
    );
  }

  return (
    <View style={styles.screen}>
      <View style={styles.camWrap}>
        {focused && (
          <CameraView
            style={StyleSheet.absoluteFill}
            facing="back"
            enableTorch={torch}
            barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
            onBarcodeScanned={onScanned}
          />
        )}
        <View style={styles.frame} pointerEvents="none" />
      </View>
      <View style={styles.pad}>
        <Text style={styles.text}>{message ?? "Rikta kameran mot QR-koden på kortet"}</Text>
        <Button
          title={torch ? "Släck ficklampan" : "Ficklampa"}
          variant="ghost"
          onPress={() => setTorch((t) => !t)}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: theme.bg },
  camWrap: { flex: 1, margin: 16, borderRadius: 20, overflow: "hidden", backgroundColor: "#1d2421", alignItems: "center", justifyContent: "center" },
  frame: { width: 220, height: 220, borderWidth: 4, borderColor: theme.accent, borderRadius: 16 },
  pad: { padding: 24, gap: 16, justifyContent: "center" },
  text: { fontSize: 16, textAlign: "center", color: theme.ink },
});
