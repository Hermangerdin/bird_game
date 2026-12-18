import AsyncStorage from "@react-native-async-storage/async-storage";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { ThemeName } from "./theme";

// Everything on the Inställningar screen. Saved on the phone.
export type Settings = {
  theme: ThemeName;
  language: "auto" | "sv" | "en";
  playSeconds: 30 | 60 | 120 | 0; // 0 = no limit
};

export const DEFAULT_SETTINGS: Settings = {
  theme: "faltdagbok",
  language: "auto",
  playSeconds: 60,
};

const KEY = "kvitter.settings.v1";

type Ctx = { settings: Settings; update: (change: Partial<Settings>) => void; ready: boolean };
const SettingsContext = createContext<Ctx>({ settings: DEFAULT_SETTINGS, update: () => {}, ready: false });

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => {
        if (!raw) return;
        const saved = JSON.parse(raw);
        delete saved.downloadAll; // settings from older versions
        delete saved.wifiOnly;
        setSettings({ ...DEFAULT_SETTINGS, ...saved });
      })
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  const update = (change: Partial<Settings>) => {
    setSettings((old) => {
      const next = { ...old, ...change };
      AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  };

  return <SettingsContext.Provider value={{ settings, update, ready }}>{children}</SettingsContext.Provider>;
}

export function useSettings() {
  return useContext(SettingsContext);
}
