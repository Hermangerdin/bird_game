import { LinearGradient } from "expo-linear-gradient";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View, type PressableProps, type StyleProp, type TextProps, type ViewStyle } from "react-native";
import { theme } from "../lib/theme";

// Night-sky background used by every screen.
export function Screen({ children, style }: { children?: ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <LinearGradient colors={[theme.bgTop, theme.bg]} locations={[0, 0.6]} style={styles.screen}>
      <View style={[styles.inner, style]}>{children}</View>
    </LinearGradient>
  );
}

type ButtonProps = Omit<PressableProps, "style"> & {
  title: string;
  icon?: ReactNode;
  variant?: "primary" | "ghost";
  style?: StyleProp<ViewStyle>;
};

export function Button({ title, icon, variant = "primary", style, ...rest }: ButtonProps) {
  const ghost = variant === "ghost";
  return (
    <Pressable
      accessibilityRole="button"
      style={({ pressed }) => [styles.button, ghost ? styles.ghost : styles.primary, pressed && { opacity: 0.85 }, style]}
      {...rest}
    >
      {icon}
      <Text style={[styles.buttonText, { color: ghost ? theme.ink : theme.onAccent }]}>{title}</Text>
    </Pressable>
  );
}

export function T({ style, kind = "body", ...rest }: TextProps & { kind?: "body" | "muted" | "title" | "label" }) {
  return <Text style={[styles[kind], style]} {...rest} />;
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  inner: { flex: 1, padding: 20, gap: 16 },
  button: {
    flexDirection: "row",
    gap: 10,
    borderRadius: theme.radius,
    paddingVertical: 16,
    paddingHorizontal: 20,
    alignItems: "center",
    justifyContent: "center",
    minHeight: 56,
  },
  primary: { backgroundColor: theme.accent, boxShadow: theme.glow },
  ghost: { backgroundColor: "transparent", borderWidth: 1.5, borderColor: theme.line },
  buttonText: { fontSize: 18, fontFamily: theme.font.bold },
  body: { color: theme.ink, fontSize: 16, lineHeight: 23, fontFamily: theme.font.regular },
  muted: { color: theme.muted, fontSize: 14, lineHeight: 20, fontFamily: theme.font.regular },
  title: { color: theme.ink, fontSize: 28, lineHeight: 32, fontFamily: theme.font.bold },
  label: { color: theme.ink, fontSize: 16, fontFamily: theme.font.semibold },
});
