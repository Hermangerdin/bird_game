import { StyleSheet } from "react-native";
import { useSettings } from "./settings";

// The app's two looks. Every colour, font and size the app uses comes from here.
// Pick one in Inställningar > Utseende; Fältdagbok is the default.
export type Theme = {
  name: "faltdagbok" | "nattsang";
  statusBar: "light" | "dark";
  bgTop: string; // top of the screen background
  bg: string; // main background
  ink: string; // text and icons
  muted: string; // secondary text
  surface: string; // cards and panels on the background
  sheet: string; // menu and bottom sheets
  accent: string; // primary buttons, selected options
  accentSoft: string; // small coloured text and icons
  onAccent: string; // text on accent
  wave: string; // the bars in the player
  moon: string; // the Kvitter bird
  moonGlow: string; // shadow around the bird circle on Hem
  line: string; // borders and dividers
  dim: string; // dark veil behind sheets
  glow: string; // shadow under primary buttons
  radius: number;
  font: { regular: string; semibold: string; bold: string; italic: string; brand: string };
  size: { body: number; muted: number; label: number; title: number; button: number; brand: number };
};

// Fältdagbok: the printed cards. Light beige paper, dark brown ink,
// Cormorant Garamond with Caveat handwriting, soft blue and green blooms.
export const faltdagbok: Theme = {
  name: "faltdagbok",
  statusBar: "dark",
  bgTop: "#f7f1e5",
  bg: "#f7f1e5",
  ink: "#3a2a1d",
  muted: "#6e5d4a",
  surface: "#fffdf8",
  sheet: "#f7f1e5",
  accent: "#3a2a1d",
  accentSoft: "#7a6a4f",
  onAccent: "#f7f1e5",
  wave: "#7d9ab8",
  moon: "#7a6a4f",
  moonGlow: "0 2px 14px rgba(58,42,29,0.10)",
  line: "#d9cfba",
  dim: "rgba(43,32,22,0.45)",
  glow: "0 3px 10px rgba(58,42,29,0.22)",
  radius: 12,
  font: {
    regular: "CormorantGaramond_500Medium",
    semibold: "CormorantGaramond_600SemiBold",
    bold: "CormorantGaramond_600SemiBold",
    italic: "CormorantGaramond_500MediumItalic",
    brand: "Caveat_700Bold",
  },
  // Cormorant is small for its size, so everything is a bit bigger.
  size: { body: 19, muted: 16, label: 19, title: 32, button: 21, brand: 64 },
};

// Nattsång: night-sky indigo, moon-pale bird, glowing coral buttons.
export const nattsang: Theme = {
  name: "nattsang",
  statusBar: "light",
  bgTop: "#252d66",
  bg: "#121735",
  ink: "#eef0ff",
  muted: "#b4b9e0",
  surface: "#1f2759",
  sheet: "#1b2150",
  accent: "#ff7a6b",
  accentSoft: "#ff9d91",
  onAccent: "#121735",
  wave: "#ff7a6b",
  moon: "#f4efd0",
  moonGlow: "0 0 40px rgba(244,239,208,0.18)",
  line: "rgba(238,240,255,0.22)",
  dim: "rgba(5,8,25,0.6)",
  glow: "0 0 18px rgba(255,122,107,0.55)",
  radius: 16,
  font: {
    regular: "Outfit_400Regular",
    semibold: "Outfit_600SemiBold",
    bold: "Outfit_700Bold",
    italic: "Outfit_400Regular",
    brand: "Outfit_700Bold",
  },
  size: { body: 16, muted: 14, label: 16, title: 28, button: 18, brand: 56 },
};

export const THEMES = { faltdagbok, nattsang } as const;
export type ThemeName = keyof typeof THEMES;

export function useTheme(): Theme {
  const { settings } = useSettings();
  return THEMES[settings.theme] ?? faltdagbok;
}

// Styles that follow the chosen theme:
//   const useStyles = makeStyles((t) => ({ box: { color: t.ink } }));
//   const styles = useStyles();   // inside the component
type NamedStyles = Parameters<typeof StyleSheet.create>[0];
export function makeStyles<S extends NamedStyles>(build: (t: Theme) => S & NamedStyles) {
  const cache = new Map<Theme, Readonly<S>>();
  return function useStyles(): Readonly<S> {
    const t = useTheme();
    let s = cache.get(t);
    if (!s) {
      s = StyleSheet.create<S>(build(t));
      cache.set(t, s);
    }
    return s;
  };
}
