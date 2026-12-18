import { useEffect, useMemo, useRef } from "react";
import { Animated, Easing, StyleSheet, View } from "react-native";
import { makeStyles, useTheme } from "../lib/theme";

// Moving bars while the sound plays. Purely decoration: it shows nothing
// about the bird.
export function Waveform({ playing, bars = 26, height = 120 }: { playing: boolean; bars?: number; height?: number }) {
  const theme = useTheme();
  const styles = useStyles();
  const heights = useMemo(() => {
    let s = 11;
    return Array.from({ length: bars }, () => {
      s = (s * 16807) % 2147483647;
      return 0.2 + (s / 2147483647) * 0.8;
    });
  }, [bars]);
  const anim = useRef(heights.map(() => new Animated.Value(0.6))).current;

  useEffect(() => {
    if (!playing) {
      anim.forEach((a) => a.setValue(0.6));
      return;
    }
    const loops = anim.map((a, i) =>
      Animated.loop(
        Animated.sequence([
          Animated.timing(a, { toValue: 1, duration: 500 + (i % 5) * 90, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
          Animated.timing(a, { toValue: 0.45, duration: 500 + (i % 7) * 70, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
        ]),
      ),
    );
    loops.forEach((l, i) => setTimeout(() => l.start(), i * 40));
    return () => loops.forEach((l) => l.stop());
  }, [playing, anim]);

  return (
    <View style={[styles.wrap, { height }]}>
      {heights.map((h, i) => (
        <Animated.View
          key={i}
          style={[styles.bar, { height: h * (height - 30), opacity: playing ? 1 : 0.55, transform: [{ scaleY: anim[i] }] }]}
        />
      ))}
    </View>
  );
}

const useStyles = makeStyles((theme) => ({
  wrap: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 4 },
  bar: { width: 5, borderRadius: 3, backgroundColor: theme.wave },
}));
