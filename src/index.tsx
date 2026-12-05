import { DialogButton, Focusable, staticClasses } from "@decky/ui";
import { definePlugin } from "@decky/api";
import { useEffect, useState } from "react";
import { FaCog, FaHistory, FaRobot } from "react-icons/fa";
import { ChatPanel } from "./components/ChatPanel";
import { HistoryPanel } from "./components/HistoryPanel";
import { SettingsPanel } from "./components/SettingsPanel";
import { registerEvents } from "./store";

type View = "chat" | "history" | "settings";

// The title bar is rendered outside the content, so the active view is shared through module state.
let view: View = "chat";
const viewListeners = new Set<(v: View) => void>();
function setView(v: View) {
  view = v;
  viewListeners.forEach((fn) => fn(v));
}
function useView(): View {
  const [v, set] = useState(view);
  useEffect(() => {
    viewListeners.add(set);
    return () => {
      viewListeners.delete(set);
    };
  }, []);
  return v;
}

const iconButton: React.CSSProperties = {
  height: 28,
  width: 40,
  minWidth: 0,
  padding: 0,
  display: "flex",
  justifyContent: "center",
  alignItems: "center",
};

function TitleView() {
  return (
    <Focusable style={{ display: "flex", alignItems: "center", width: "100%", gap: 6 }}>
      <div className={staticClasses.Title} style={{ flex: 1 }}>
        Deck Assistant
      </div>
      <DialogButton style={iconButton} onClick={() => setView(view === "history" ? "chat" : "history")}>
        <FaHistory />
      </DialogButton>
      <DialogButton style={iconButton} onClick={() => setView(view === "settings" ? "chat" : "settings")}>
        <FaCog />
      </DialogButton>
    </Focusable>
  );
}

function Content() {
  const v = useView();
  if (v === "settings") return <SettingsPanel onClose={() => setView("chat")} />;
  if (v === "history") return <HistoryPanel onClose={() => setView("chat")} />;
  return <ChatPanel />;
}

export default definePlugin(() => {
  const unregister = registerEvents();
  return {
    name: "Deck Assistant for Claude",
    titleView: <TitleView />,
    content: <Content />,
    icon: <FaRobot />,
    onDismount() {
      unregister();
    },
  };
});
