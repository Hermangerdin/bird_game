import { Drawer } from "expo-router/drawer";
import { theme } from "../lib/theme";

// The hamburger menu. Every screen in src/app/ is a route; the ones listed
// here get a label in the menu. The player is hidden from the menu because
// you only reach it by scanning a card.
export default function Layout() {
  return (
    <Drawer
      screenOptions={{
        headerTintColor: theme.ink,
        headerStyle: { backgroundColor: theme.bg },
        headerShadowVisible: false,
        drawerActiveTintColor: theme.accent,
        sceneStyle: { backgroundColor: theme.bg },
      }}
    >
      <Drawer.Screen name="index" options={{ drawerLabel: "Hem", title: "" }} />
      <Drawer.Screen name="skanna" options={{ drawerLabel: "Skanna", title: "Skanna" }} />
      <Drawer.Screen name="om" options={{ drawerLabel: "Om Kvitter", title: "Om Kvitter" }} />
      <Drawer.Screen
        name="spela/[id]"
        options={{ title: "Lyssna", drawerItemStyle: { display: "none" } }}
      />
    </Drawer>
  );
}
