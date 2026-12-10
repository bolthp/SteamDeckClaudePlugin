import { callable } from "@decky/api";

export interface Game {
  appid: number | null;
  name: string;
}

export interface StoredMessage {
  role: "user" | "assistant";
  text: string;
  has_image: boolean;
  ts: number;
}

export interface Conversation {
  id: string;
  title: string;
  game: Game | null;
  created: number;
  updated: number;
  messages: StoredMessage[];
}

export interface ConversationSummary {
  id: string;
  title: string;
  game: Game | null;
  updated: number;
  message_count: number;
}

export interface PublicSettings {
  has_api_key: boolean;
  api_key_masked: string;
  model: string;
  effort: string;
  attach_game_context: boolean;
  demo_mode: boolean;
  models: string[];
  efforts: string[];
}

export interface SettingsPatch {
  api_key?: string;
  model?: string;
  effort?: string;
  attach_game_context?: boolean;
  demo_mode?: boolean;
}

export const getSettings = callable<[], PublicSettings>("get_settings");
export const saveSettings = callable<[patch: SettingsPatch], PublicSettings>("save_settings");
export const listConversations = callable<[], ConversationSummary[]>("list_conversations");
export const getConversation = callable<[id: string], Conversation | null>("get_conversation");
export const openForGame = callable<[game: Game | null], Conversation>("open_for_game");
export const newConversation = callable<[game: Game | null], Conversation>("new_conversation");
export const deleteConversation = callable<[id: string], void>("delete_conversation");
export const clearHistory = callable<[], void>("clear_history");
export const sendMessage = callable<
  [convId: string, text: string, attachScreenshot: boolean, game: Game | null],
  string
>("send_message");
export const cancelRequest = callable<[requestId: string], void>("cancel");
export interface PairingSession {
  url: string;
  qr_url: string;
  code: string;
  expires_at: number;
}
export const startPairing = callable<[], PairingSession | { error: string }>("start_pairing");
export const stopPairing = callable<[], void>("stop_pairing");

export const testScreenshot = callable<
  [game: Game | null],
  { ok: boolean; source?: string; bytes?: number; width?: number | null; height?: number | null; error?: string }
>("test_screenshot");
