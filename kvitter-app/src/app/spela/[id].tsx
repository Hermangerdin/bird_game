import { setAudioModeAsync, useAudioPlayer, useAudioPlayerStatus } from "expo-audio";
import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import { Drawer } from "expo-router/drawer";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Pressable, StyleSheet, View } from "react-native";
import { CreditsSheet } from "../../components/CreditsSheet";
import { HiddenInfo } from "../../components/HiddenInfo";
import { InfoIcon, LoopIcon, PauseIcon, PlayIcon, QrIcon } from "../../components/icons";
import { Button, Screen, T } from "../../components/ui";
import { Waveform } from "../../components/Waveform";
import { formatTime } from "../../i18n";
import { fetchBird, type Bird } from "../../lib/birds";
import { useSettings } from "../../lib/settings";
import { LOAD_TIMEOUT_MS, soundSourceFor } from "../../lib/sounds";
import { makeStyles, useTheme } from "../../lib/theme";

type Load = { state: "asking" } | { state: "ready"; bird: Bird } | { state: "unknown" } | { state: "offline" };

export default function Player() {
  const theme = useTheme();
  const styles = useStyles();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, i18n } = useTranslation();
  const { settings } = useSettings();
  const limit = settings.playSeconds; // 0 = no limit

  const [load, setLoad] = useState<Load>({ state: "asking" });
  const bird = load.state === "ready" ? load.bird : undefined;
  const player = useAudioPlayer(bird ? soundSourceFor(bird) : null);
  const status = useAudioPlayerStatus(player);

  const [showCredits, setShowCredits] = useState(false);
  const [timedOut, setTimedOut] = useState(false);
  const [left, setLeft] = useState<number>(limit); // seconds of play time left
  const [timeUp, setTimeUp] = useState(false);
  const started = useRef(false);
  const [running, setRunning] = useState(false); // what the player asked for; status.playing flickers when the sound loops

  // 1. Ask the server (or the demo card) which bird and sound this is.
  useEffect(() => {
    let live = true;
    setLoad({ state: "asking" });
    setTimeUp(false);
    setLeft(limit);
    setRunning(false);
    started.current = false;
    fetchBird(id, t, i18n.language).then((r) => {
      if (live) setLoad(r.ok ? { state: "ready", bird: r.bird } : { state: r.reason });
    });
    return () => {
      live = false;
    };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  // 2. Repeat the sound and start it as soon as it has loaded.
  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true }).catch(() => {});
    player.loop = true;
  }, [player]);

  useEffect(() => {
    // Wait for the real sound (duration > 0), not the empty player.
    if (bird && status.isLoaded && status.duration > 0 && !started.current) {
      started.current = true;
      player.play();
      setRunning(true);
    }
  }, [bird, status.isLoaded, status.duration, player]);

  // Stop the sound when leaving this screen (menu, back button, new scan).
  // The menu keeps the screen alive in the background, so pause it here.
  useFocusEffect(
    useCallback(
      () => () => {
        try {
          player.pause();
        } catch {}
        setRunning(false);
      },
      [player],
    ),
  );

  // 3. The play timer counts down only while the sound is meant to play.
  useEffect(() => {
    if (!limit || !running) return;
    let last = Date.now();
    const tick = setInterval(() => {
      const now = Date.now();
      setLeft((s) => s - (now - last) / 1000);
      last = now;
    }, 250);
    return () => clearInterval(tick);
  }, [limit, running]);

  useEffect(() => {
    if (limit && left <= 0 && !timeUp) {
      player.pause();
      player.seekTo(0);
      setRunning(false);
      setTimeUp(true);
    }
  }, [left, limit, timeUp, player]);

  // If the setting changes while on this screen, start the countdown over.
  useEffect(() => setLeft(limit), [limit]);

  useEffect(() => {
    setTimedOut(false);
    const timer = setTimeout(() => setTimedOut(true), LOAD_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, [id]);

  const playAgain = () => {
    setLeft(limit);
    setTimeUp(false);
    player.seekTo(0);
    player.play();
    setRunning(true);
  };

  const toggle = () => {
    if (running) player.pause();
    else player.play();
    setRunning(!running);
  };

  // Note: lock-screen controls are left off on purpose. If you turn them on
  // (player.setActiveForLockScreen), use a neutral title like "Kvitter – kort",
  // never the species.

  let message: string | null = null;
  if (load.state === "unknown") message = t("play.unknown");
  else if (load.state === "offline" || (!status.isLoaded && timedOut)) message = t("play.offline");
  const loading = !message && !(bird && status.isLoaded);

  return (
    <Screen>
      <Drawer.Screen
        options={{
          headerRight: () => (
            <Pressable onPress={() => setShowCredits(true)} accessibilityLabel={t("play.credits")} style={styles.infoBtn}>
              <InfoIcon color={theme.ink} />
            </Pressable>
          ),
        }}
      />

      <View style={styles.stage}>
        {loading && (
          <>
            <ActivityIndicator size="large" color={theme.accent} />
            <T kind="muted">{t("play.loading")}</T>
          </>
        )}
        {message && <T style={{ textAlign: "center" }}>{message}</T>}
        {!loading && !message && !timeUp && <Waveform playing={running} height={170} />}
        {!loading && !message && timeUp && (
          <>
            <T kind="title">{t("play.timeUp")}</T>
            <T kind="muted">{t("play.playedFor", { time: formatTime(limit) })}</T>
          </>
        )}
      </View>

      {!loading && !message && !timeUp && (
        <View style={styles.controls}>
          <View style={[styles.side, { justifyContent: "flex-start" }]}>
            <LoopIcon color={theme.accentSoft} size={18} />
            <T style={styles.sideText}>{t("play.loops")}</T>
          </View>
          <Pressable
            onPress={toggle}
            style={styles.play}
            accessibilityRole="button"
            accessibilityLabel={running ? t("play.pause") : t("play.play")}
          >
            {running ? <PauseIcon color={theme.bg} size={34} /> : <PlayIcon color={theme.bg} size={34} />}
          </Pressable>
          <View style={[styles.side, { justifyContent: "flex-end" }]}>
            {limit ? <T style={styles.sideText}>{t("play.stopsIn", { time: formatTime(left) })}</T> : null}
          </View>
        </View>
      )}
      {timeUp && <Button variant="ghost" title={t("play.again")} icon={<LoopIcon color={theme.ink} />} onPress={playAgain} />}

      {bird && <HiddenInfo key={id} bird={bird} />}
      <View style={{ flexGrow: 0 }} />
      <Button title={t("play.newCard")} icon={<QrIcon color={theme.onAccent} />} onPress={() => router.replace("/skanna")} />

      <CreditsSheet visible={showCredits} onClose={() => setShowCredits(false)} code={bird?.code} />
    </Screen>
  );
}

const useStyles = makeStyles((theme) => ({
  stage: { flex: 1, minHeight: 150, alignItems: "center", justifyContent: "center", gap: 10, backgroundColor: theme.surface, borderRadius: theme.radius + 4, padding: 20 },
  controls: { flexDirection: "row", alignItems: "center" },
  side: { flex: 1, flexDirection: "row", alignItems: "center", gap: 6 },
  sideText: { color: theme.accentSoft, fontFamily: theme.font.semibold, fontSize: 14 },
  play: { width: 84, height: 84, borderRadius: 42, backgroundColor: theme.ink, alignItems: "center", justifyContent: "center" },
  infoBtn: { width: 48, height: 48, alignItems: "center", justifyContent: "center", marginRight: 6 },
}));
