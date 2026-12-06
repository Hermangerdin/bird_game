import { Pressable, StyleSheet, Text, type PressableProps } from "react-native";
import { theme } from "../lib/theme";

type ButtonProps = PressableProps & { title: string; variant?: "primary" | "ghost" };

export function Button({ title, variant = "primary", style, ...rest }: ButtonProps) {
  const ghost = variant === "ghost";
  return (
    <Pressable
      accessibilityRole="button"
      style={(state) => [
        styles.button,
        ghost && styles.ghost,
        state.pressed && { opacity: 0.8 },
        typeof style === "function" ? style(state) : style,
      ]}
      {...rest}
    >
      <Text style={[styles.label, ghost && { color: theme.ink }]}>{title}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    backgroundColor: theme.accent,
    borderRadius: theme.radius,
    paddingVertical: 16,
    paddingHorizontal: 20,
    alignItems: "center",
    minHeight: 52,
    justifyContent: "center",
  },
  ghost: { backgroundColor: "transparent", borderWidth: 1.5, borderColor: theme.line },
  label: { color: theme.onAccent, fontSize: 18, fontWeight: "700" },
});
