import { Outfit_400Regular } from "@expo-google-fonts/outfit/400Regular";
import { Outfit_600SemiBold } from "@expo-google-fonts/outfit/600SemiBold";
import { Outfit_700Bold } from "@expo-google-fonts/outfit/700Bold";
import { useFonts } from "expo-font";
import { Drawer, DrawerContentScrollView, DrawerItemList, type DrawerContentComponentProps } from "expo-router/drawer";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";
import { AboutIcon, GearIcon, HomeIcon } from "../components/icons";
import { Wordmark } from "../components/ui";
import i18n, { phoneLanguage } from "../i18n";
import { SettingsProvider, useSettings } from "../lib/settings";
import { useTheme } from "../lib/theme";

SplashScreen.preventAutoHideAsync().catch(() => {});

export default function Root() {
  // Both themes' fonts. The Fältdagbok ones are the same files as on the printed cards.
  const [fontsLoaded] = useFonts({
    Outfit_400Regular,
    Outfit_600SemiBold,
    Outfit_700Bold,
    CormorantGaramond_500Medium: require("../../assets/fonts/CormorantGaramond-Medium.ttf"),
    CormorantGaramond_600SemiBold: require("../../assets/fonts/CormorantGaramond-SemiBold.ttf"),
    CormorantGaramond_500MediumItalic: require("../../assets/fonts/CormorantGaramond-MediumItalic.ttf"),
    Caveat_700Bold: require("../../assets/fonts/Caveat-Bold.ttf"),
  });
  return <SettingsProvider>{fontsLoaded ? <App /> : null}</SettingsProvider>;
}

function App() {
  const { settings, ready } = useSettings();
  const { t } = useTranslation();
  const theme = useTheme();

  // Follow the language setting ("auto" = the phone's language).
  useEffect(() => {
    const lang = settings.language === "auto" ? phoneLanguage() : settings.language;
    if (i18n.language !== lang) i18n.changeLanguage(lang);
  }, [settings.language]);

  useEffect(() => {
    if (ready) SplashScreen.hideAsync().catch(() => {});
  }, [ready]);

  if (!ready) return null;

  return (
    <>
      <StatusBar style={theme.statusBar} />
      <Drawer
        drawerContent={(props) => <Menu {...props} />}
        screenOptions={{
          headerStyle: { backgroundColor: theme.bgTop },
          headerTintColor: theme.ink,
          headerTitleStyle: { fontFamily: theme.font.semibold, fontSize: theme.size.label + 2 },
          headerTitleAlign: "center",
          headerShadowVisible: false,
          drawerStyle: { backgroundColor: theme.sheet, width: 290 },
          drawerActiveBackgroundColor: theme.surface,
          drawerActiveTintColor: theme.ink,
          drawerInactiveTintColor: theme.ink,
          drawerLabelStyle: { fontFamily: theme.font.semibold, fontSize: theme.size.label },
          drawerItemStyle: { borderRadius: theme.radius },
          sceneStyle: { backgroundColor: theme.bg },
          overlayColor: theme.dim,
        }}
      >
        <Drawer.Screen
          name="index"
          options={{ title: "", drawerLabel: t("menu.home"), drawerIcon: ({ color }) => <HomeIcon color={String(color)} /> }}
        />
        <Drawer.Screen
          name="skanna"
          // Not in the menu: Skanna is reached from the button on Hem and in the player.
          options={{ title: t("scan.title"), drawerItemStyle: { display: "none" } }}
        />
        <Drawer.Screen
          name="om"
          options={{ title: t("about.title"), drawerLabel: t("menu.about"), drawerIcon: ({ color }) => <AboutIcon color={String(color)} /> }}
        />
        <Drawer.Screen
          name="installningar"
          options={{ title: t("settings.title"), drawerLabel: t("menu.settings"), drawerIcon: ({ color }) => <GearIcon color={String(color)} /> }}
        />
        <Drawer.Screen name="spela/[id]" options={{ title: t("play.title"), drawerItemStyle: { display: "none" } }} />
      </Drawer>
    </>
  );
}

function Menu(props: DrawerContentComponentProps) {
  const theme = useTheme();
  return (
    <DrawerContentScrollView {...props} contentContainerStyle={styles.menu}>
      <View style={styles.brand}>
        <Wordmark birdSize={38} size={theme.size.title + 4} />
      </View>
      <DrawerItemList {...props} />
    </DrawerContentScrollView>
  );
}

const styles = StyleSheet.create({
  menu: { paddingTop: 24 },
  brand: { flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 18, paddingBottom: 20 },
});
