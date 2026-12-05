import { ButtonItem, Focusable, PanelSection, PanelSectionRow } from "@decky/ui";
import { useEffect, useState } from "react";
import * as api from "../backend";
import * as store from "../store";

function when(ts: number) {
  return new Date(ts * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
}

export function HistoryPanel({ onClose }: { onClose: () => void }) {
  const [items, setItems] = useState<api.ConversationSummary[] | null>(null);
  const reload = () => api.listConversations().then(setItems);

  useEffect(() => {
    reload();
  }, []);

  return (
    <PanelSection title="Chats">
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          onClick={async () => {
            await store.startNew();
            onClose();
          }}
        >
          ＋ New chat
        </ButtonItem>
      </PanelSectionRow>
      {items?.length === 0 && (
        <PanelSectionRow>
          <div style={{ fontSize: 13, opacity: 0.7 }}>No chats yet.</div>
        </PanelSectionRow>
      )}
      {items?.map((c) => (
        <PanelSectionRow key={c.id}>
          {/* X button on the gamepad deletes the focused conversation. */}
          <Focusable
            onSecondaryButton={async () => {
              await api.deleteConversation(c.id);
              await store.forget(c.id);
              reload();
            }}
            onSecondaryActionDescription="Delete"
          >
            <ButtonItem
              layout="below"
              description={`${c.game?.name ?? "No game"} · ${when(c.updated)} · ${c.message_count} msgs`}
              onClick={async () => {
                await store.openConversation(c.id);
                onClose();
              }}
            >
              {c.title}
            </ButtonItem>
          </Focusable>
        </PanelSectionRow>
      ))}
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onClose}>
          ← Back to chat
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}
