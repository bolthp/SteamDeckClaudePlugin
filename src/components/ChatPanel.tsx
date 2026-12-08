import { ButtonItem, PanelSection, PanelSectionRow, TextField } from "@decky/ui";
import { useEffect, useState } from "react";
import * as store from "../store";
import { MessageList } from "./MessageList";

export function ChatPanel() {
  const chat = store.useChat();
  const [input, setInput] = useState("");
  const busy = chat.requestId !== null;

  useEffect(() => {
    store.openCurrent();
  }, []);

  const submit = (withScreenshot: boolean) => {
    if (busy) return;
    const loaded = chat.conversation !== null;
    store.send(input, withScreenshot);
    if (loaded) setInput("");
  };

  const game = chat.conversation?.game;

  return (
    <PanelSection title={game ? `🎮 ${game.name}` : "Chat"}>
      <PanelSectionRow>
        <MessageList
          messages={chat.conversation?.messages ?? []}
          partial={chat.partial}
          status={chat.status}
        />
      </PanelSectionRow>
      {chat.error && (
        <PanelSectionRow>
          <div style={{ color: "#ff8a80", fontSize: 13 }}>{chat.error}</div>
        </PanelSectionRow>
      )}
      <PanelSectionRow>
        <TextField
          placeholder="Ask Claude…"
          value={input}
          disabled={busy}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") submit(false);
          }}
        />
      </PanelSectionRow>
      {busy ? (
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => store.cancel()}>
            ■ Stop
          </ButtonItem>
        </PanelSectionRow>
      ) : (
        <>
          <PanelSectionRow>
            <ButtonItem layout="below" disabled={!input.trim()} onClick={() => submit(false)}>
              Send
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={() => submit(true)}>
              📷 Send with screenshot
            </ButtonItem>
          </PanelSectionRow>
        </>
      )}
    </PanelSection>
  );
}
