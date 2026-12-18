import { LinearGradient } from "expo-linear-gradient";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View, type PressableProps, type StyleProp, type TextProps, type ViewStyle } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Defs, Ellipse, RadialGradient, Stop } from "react-native-svg";
import { makeStyles, useTheme } from "../lib/theme";
import { BirdMark } from "./icons";

// The background behind every screen: night sky (Nattsång) or paper with
// soft watercolour blooms like the card backs (Fältdagbok).
// The background reaches under the phone's own buttons, but the content stops
// above them (the bottom safe-area inset), like other Android and iPhone apps.
export function Screen({ children, style }: { children?: ReactNode; style?: StyleProp<ViewStyle> }) {
  const t = useTheme();
  const styles = useStyles();
  const { bottom } = useSafeAreaInsets();
  const content = (
    <View style={[styles.screen, { paddingBottom: bottom }]}>
      <View style={[styles.inner, style]}>{children}</View>
    </View>
  );
  if (t.name === "faltdagbok") {
    return (
      <View style={[styles.screen, { backgroundColor: t.bg }]}>
        <Blooms />
        {content}
      </View>
    );
  }
  return (
    <LinearGradient colors={[t.bgTop, t.bg]} locations={[0, 0.6]} style={styles.screen}>
      {content}
    </LinearGradient>
  );
}

// Same colours as the blooms on the printed card backs (make_faltdagbok.py).
function Blooms() {
  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
    <Svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none">
      <Defs>
        <RadialGradient id="blue" cx="50%" cy="50%" r="50%">
          <Stop offset="0" stopColor="rgb(150,186,214)" stopOpacity={0.34} />
          <Stop offset="1" stopColor="rgb(150,186,214)" stopOpacity={0} />
        </RadialGradient>
        <RadialGradient id="green" cx="50%" cy="50%" r="50%">
          <Stop offset="0" stopColor="rgb(170,196,140)" stopOpacity={0.4} />
          <Stop offset="1" stopColor="rgb(170,196,140)" stopOpacity={0} />
        </RadialGradient>
      </Defs>
      <Ellipse cx={50} cy={30} rx={75} ry={30} fill="url(#blue)" />
      <Ellipse cx={50} cy={104} rx={65} ry={16} fill="url(#green)" />
    </Svg>
    </View>
  );
}

type ButtonProps = Omit<PressableProps, "style"> & {
  title: string;
  icon?: ReactNode;
  variant?: "primary" | "ghost";
  style?: StyleProp<ViewStyle>;
};

export function Button({ title, icon, variant = "primary", style, ...rest }: ButtonProps) {
  const t = useTheme();
  const styles = useStyles();
  const ghost = variant === "ghost";
  return (
    <Pressable
      accessibilityRole="button"
      style={({ pressed }) => [styles.button, ghost ? styles.ghost : styles.primary, pressed && { opacity: 0.85 }, style]}
      {...rest}
    >
      {icon}
      <Text style={[styles.buttonText, { color: ghost ? t.ink : t.onAccent }]}>{title}</Text>
    </Pressable>
  );
}

export function T({ style, kind = "body", ...rest }: TextProps & { kind?: "body" | "muted" | "title" | "label" }) {
  const styles = useStyles();
  return <Text style={[styles[kind], style]} {...rest} />;
}

// "Kvitter" with the bird. Fältdagbok writes it by hand in Caveat, like the cards.
export function Wordmark({ size, birdSize }: { size?: number; birdSize: number }) {
  const t = useTheme();
  const fontSize = size ?? t.size.brand;
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
      <BirdMark size={birdSize} color={t.moon} eye={t.name === "faltdagbok" ? t.bg : t.surface} />
      <Text style={{ color: t.ink, fontFamily: t.font.brand, fontSize, lineHeight: fontSize * 1.15 }}>Kvitter</Text>
    </View>
  );
}

const useStyles = makeStyles((t) => ({
  screen: { flex: 1 },
  inner: { flex: 1, padding: 20, gap: 16 },
  button: {
    flexDirection: "row",
    gap: 10,
    borderRadius: t.radius,
    paddingVertical: 16,
    paddingHorizontal: 20,
    alignItems: "center",
    justifyContent: "center",
    minHeight: 56,
  },
  primary: { backgroundColor: t.accent, boxShadow: t.glow },
  ghost: { backgroundColor: "transparent", borderWidth: 1.5, borderColor: t.name === "faltdagbok" ? t.accentSoft : t.line },
  buttonText: { fontSize: t.size.button, fontFamily: t.font.bold },
  body: { color: t.ink, fontSize: t.size.body, lineHeight: Math.round(t.size.body * 1.4), fontFamily: t.font.regular },
  muted: { color: t.muted, fontSize: t.size.muted, lineHeight: Math.round(t.size.muted * 1.4), fontFamily: t.font.regular },
  title: { color: t.ink, fontSize: t.size.title, lineHeight: Math.round(t.size.title * 1.15), fontFamily: t.font.bold },
  label: { color: t.ink, fontSize: t.size.label, fontFamily: t.font.semibold },
}));
