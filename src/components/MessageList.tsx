import { Focusable } from "@decky/ui";
import { useEffect, useRef } from "react";
import type { StoredMessage } from "../backend";
import type { Status } from "../store";

const STATUS_TEXT: Record<Status, string> = {
  idle: "",
  screenshot: "Taking a screenshot…",
  thinking: "Claude is thinking…",
  streaming: "",
};

const bubble = (role: "user" | "assistant"): React.CSSProperties => ({
  padding: "6px 8px",
  margin: "4px 0",
  borderRadius: 6,
  whiteSpace: "pre-wrap",
  wordBreak: "break-word",
  fontSize: 13,
  lineHeight: 1.35,
  background: role === "user" ? "rgba(217, 119, 87, 0.25)" : "rgba(255, 255, 255, 0.07)",
  marginLeft: role === "user" ? 16 : 0,
  marginRight: role === "user" ? 0 : 16,
});

export function MessageList({
  messages,
  partial,
  status,
}: {
  messages: StoredMessage[];
  partial: string;
  status: Status;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages.length, partial, status]);

  if (messages.length === 0 && status === "idle") {
    return (
      <div style={{ fontSize: 13, opacity: 0.7, padding: "4px 0" }}>
        Ask anything about your game. “Send with screenshot” attaches the current frame.
      </div>
    );
  }

  return (
    <Focusable style={{ maxHeight: 340, overflowY: "auto" }}>
      {messages.map((m, i) => (
        // Each message is focusable so long answers can be scrolled with the D-pad.
        <Focusable key={i} style={bubble(m.role)} onActivate={() => {}} noFocusRing={false}>
          {m.has_image && <div style={{ fontSize: 11, opacity: 0.7 }}>📷 screenshot</div>}
          {m.text}
        </Focusable>
      ))}
      {status === "streaming" && partial && <div style={bubble("assistant")}>{partial}</div>}
      {STATUS_TEXT[status] && <div style={{ fontSize: 12, opacity: 0.7, padding: 4 }}>{STATUS_TEXT[status]}</div>}
      <div ref={endRef} />
    </Focusable>
  );
}
