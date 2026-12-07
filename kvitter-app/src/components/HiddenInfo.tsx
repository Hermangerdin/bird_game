import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import type { Bird } from "../lib/birds";
import { theme } from "../lib/theme";

// The drop-down under the player. Always starts closed, and the parent gives
// it a new `key` for every card so it closes again on the next scan.
export function HiddenInfo({ bird }: { bird: Bird | undefined }) {
  const [open, setOpen] = useState(false);

  return (
    <View style={styles.box}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen((o) => !o)}
        style={styles.head}
      >
        <View>
          <Text style={styles.title}>Om ljudet</Text>
          {!open && <Text style={styles.warn}>Avslöjar svaret</Text>}
        </View>
        <Text style={styles.chev}>{open ? "▲" : "▼"}</Text>
      </Pressable>

      {open && (
        <View style={styles.body}>
          {bird ? (
            <>
              <Text style={styles.name}>{bird.name_sv}</Text>
              <Text style={styles.latin}>{bird.latin}</Text>
              <Text style={styles.text}>Vingspann: {bird.wingspan}</Text>
              {bird.xc ? <Text style={styles.warn}>Inspelning {bird.xc}</Text> : null}
            </>
          ) : (
            <Text style={styles.warn}>Ingen information om det här ljudet ännu.</Text>
          )}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { borderWidth: 1.5, borderColor: theme.line, borderRadius: theme.radius },
  head: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: 14, minHeight: 52 },
  title: { fontSize: 16, fontWeight: "700", color: theme.ink },
  warn: { fontSize: 13, color: theme.muted },
  chev: { fontSize: 14, color: theme.ink },
  body: { borderTopWidth: 1, borderTopColor: theme.line, padding: 14, gap: 4 },
  name: { fontSize: 22, fontWeight: "800", color: theme.ink },
  latin: { fontStyle: "italic", color: theme.ink },
  text: { color: theme.ink },
});
