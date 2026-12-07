import { setAudioModeAsync, useAudioPlayer, useAudioPlayerStatus } from "expo-audio";
import { Drawer } from "expo-router/drawer";
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { CreditsSheet } from "../../components/CreditsSheet";
import { HiddenInfo } from "../../components/HiddenInfo";
import { Button } from "../../components/ui";
import { fetchBird, type Bird } from "../../lib/birds";
import { LOAD_TIMEOUT_MS, soundUrlFor } from "../../lib/sounds";
import { theme } from "../../lib/theme";

type Load = { state: "asking" } | { state: "ready"; bird: Bird } | { state: "unknown" } | { state: "offline" };

export default function Player() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [load, setLoad] = useState<Load>({ state: "asking" });
  const bird = load.state === "ready" ? load.bird : undefined;
  const player = useAudioPlayer(bird ? soundUrlFor(bird) : null);
  const status = useAudioPlayerStatus(player);
  const [showCredits, setShowCredits] = useState(false);
  const [timedOut, setTimedOut] = useState(false);

  // 1. Ask the server which bird and sound belong to this card.
  useEffect(() => {
    let live = true;
    setLoad({ state: "asking" });
    fetchBird(id).then((r) => {
      if (!live) return;
      setLoad(r.ok ? { state: "ready", bird: r.bird } : { state: r.reason });
    });
    return () => {
      live = false;
    };
  }, [id]);

  // 2. Repeat the sound and start it as soon as it has downloaded.
  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true });
    player.loop = true;
  }, [player]);

  useEffect(() => {
    if (status.isLoaded && !status.playing && status.currentTime === 0) player.play();
  }, [status.isLoaded]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setTimedOut(false);
    const t = setTimeout(() => setTimedOut(true), LOAD_TIMEOUT_MS);
    return () => clearTimeout(t);
  }, [id]);

  // Note: lock-screen controls are left off on purpose. If you turn them on
  // (player.setActiveForLockScreen), use a neutral title like "Kvitter – kort",
  // never the species.

  let message: string | null = null;
  if (load.state === "unknown") message = "Det här är inte ett Kvitter-kort.";
  else if (load.state === "offline" || (!status.isLoaded && timedOut))
    message = "Ljudet kunde inte hämtas. Kontrollera internet och skanna kortet igen.";
  const loading = !message && !status.isLoaded;

  return (
    <View style={styles.screen}>
      <Drawer.Screen
        options={{
          headerRight: () => (
            <Pressable
              onPress={() => setShowCredits(true)}
              accessibilityLabel="Licenser och tack"
              style={styles.infoBtn}
            >
              <Text style={styles.infoTxt}>i</Text>
            </Pressable>
          ),
        }}
      />

      <View style={styles.stage}>
        {loading && (
          <>
            <ActivityIndicator size="large" color={theme.accent} />
            <Text style={styles.muted}>Hämtar ljud…</Text>
          </>
        )}
        {message && <Text style={styles.muted}>{message}</Text>}
        {!loading && !message && (
          <>
            <Pressable
              onPress={() => (status.playing ? player.pause() : player.play())}
              style={styles.play}
              accessibilityRole="button"
              accessibilityLabel={status.playing ? "Pausa" : "Spela"}
            >
              <Text style={styles.playTxt}>{status.playing ? "❚❚" : "▶"}</Text>
            </Pressable>
            <Text style={styles.muted}>Upprepas</Text>
          </>
        )}
      </View>

      {bird && <HiddenInfo key={id} bird={bird} />}
      <Button title="Skanna nytt kort" onPress={() => router.replace("/skanna")} />

      <CreditsSheet visible={showCredits} onClose={() => setShowCredits(false)} xc={bird?.xc} />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: 20, gap: 16, backgroundColor: theme.bg },
  stage: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, backgroundColor: theme.surface, borderRadius: theme.radius, padding: 20 },
  play: { width: 96, height: 96, borderRadius: 48, backgroundColor: theme.ink, alignItems: "center", justifyContent: "center" },
  playTxt: { color: theme.bg, fontSize: 32 },
  muted: { color: theme.muted, fontSize: 15, textAlign: "center" },
  infoBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center", marginRight: 8 },
  infoTxt: { width: 26, height: 26, borderRadius: 13, borderWidth: 2, borderColor: theme.ink, textAlign: "center", fontWeight: "800", color: theme.ink, lineHeight: 22 },
});
