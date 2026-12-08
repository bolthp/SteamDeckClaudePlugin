import { addEventListener, removeEventListener } from "@decky/api";
import { Router } from "@decky/ui";
import { useEffect, useState } from "react";
import * as api from "./backend";

export type Status = "idle" | "screenshot" | "thinking" | "streaming";

export interface ChatState {
  conversation: api.Conversation | null;
  requestId: string | null;
  status: Status;
  partial: string;
  error: string | null;
}

// Module-level state: the Quick Access panel unmounts when closed, but a reply
// keeps streaming and must still be there when the panel is reopened.
let state: ChatState = {
  conversation: null,
  requestId: null,
  status: "idle",
  partial: "",
  error: null,
};
const subscribers = new Set<() => void>();

function set(patch: Partial<ChatState>) {
  state = { ...state, ...patch };
  subscribers.forEach((fn) => fn());
}

export function useChat(): ChatState {
  const [, force] = useState(0);
  useEffect(() => {
    const fn = () => force((n) => n + 1);
    subscribers.add(fn);
    return () => {
      subscribers.delete(fn);
    };
  }, []);
  return state;
}

export function currentGame(): api.Game | null {
  const app = Router.MainRunningApp;
  if (!app || !app.display_name) return null;
  return { appid: Router.MainRunningAppID ?? null, name: app.display_name };
}

async function refresh(convId: string) {
  const conv = await api.getConversation(convId);
  if (conv) set({ conversation: conv });
}

export async function openCurrent() {
  try {
    await openCurrentInner();
  } catch (e) {
    set({ error: `Plugin backend error: ${e}` });
  }
}

async function openCurrentInner() {
  if (state.conversation) {
    // Switch to the running game's conversation if the game changed.
    const game = currentGame();
    if ((state.conversation.game?.appid ?? null) === (game?.appid ?? null)) {
      if (!state.requestId) await refresh(state.conversation.id);
      return;
    }
    if (state.requestId) return;
  }
  set({ conversation: await api.openForGame(currentGame()), error: null });
}

export async function openConversation(id: string) {
  if (state.requestId) return;
  const conv = await api.getConversation(id);
  if (conv) set({ conversation: conv, error: null, partial: "" });
}

export async function startNew() {
  if (state.requestId) return;
  set({ conversation: await api.newConversation(currentGame()), error: null, partial: "" });
}

/** Drop the open conversation if it was deleted (pass no id after clearing all history). */
export async function forget(id?: string) {
  if (state.requestId) return;
  if (id === undefined || state.conversation?.id === id) {
    set({ conversation: null, partial: "", error: null });
  }
}

export async function send(text: string, withScreenshot: boolean) {
  const conv = state.conversation;
  if (!conv) {
    // The conversation never loaded (backend error); retry so the user sees why.
    await openCurrent();
    return;
  }
  if (state.requestId || (!text.trim() && !withScreenshot)) return;
  const prompt = text.trim() || "What's happening on this screen? What should I do next?";
  // Optimistically show the user's message.
  const optimistic: api.StoredMessage = {
    role: "user",
    text: prompt,
    has_image: withScreenshot,
    ts: Date.now() / 1000,
  };
  set({
    conversation: { ...conv, messages: [...conv.messages, optimistic] },
    status: withScreenshot ? "screenshot" : "thinking",
    partial: "",
    error: null,
    requestId: "pending",
  });
  try {
    const requestId = await api.sendMessage(conv.id, prompt, withScreenshot, currentGame());
    // Events may already have finished the request before we got the id back.
    if (state.requestId === "pending") set({ requestId });
  } catch (e) {
    set({ requestId: null, status: "idle", error: String(e) });
    await refresh(conv.id);
  }
}

export async function cancel() {
  if (state.requestId && state.requestId !== "pending") await api.cancelRequest(state.requestId);
}

function matches(requestId: string) {
  return state.requestId === requestId || state.requestId === "pending";
}

export function registerEvents(): () => void {
  const onStatus = addEventListener<[string, Status]>("claude_status", (id, status) => {
    if (matches(id)) set({ requestId: id, status });
  });
  const onDelta = addEventListener<[string, string]>("claude_delta", (id, chunk) => {
    if (matches(id)) set({ requestId: id, status: "streaming", partial: state.partial + chunk });
  });
  const onDone = addEventListener<[string, string]>("claude_done", async (id) => {
    if (!matches(id)) return;
    set({ requestId: null, status: "idle", partial: "" });
    if (state.conversation) await refresh(state.conversation.id);
  });
  const onError = addEventListener<[string, string, string]>("claude_error", async (id, _code, message) => {
    if (!matches(id)) return;
    set({ requestId: null, status: "idle", partial: "", error: message });
    if (state.conversation) await refresh(state.conversation.id);
  });
  return () => {
    removeEventListener("claude_status", onStatus);
    removeEventListener("claude_delta", onDelta);
    removeEventListener("claude_done", onDone);
    removeEventListener("claude_error", onError);
  };
}
