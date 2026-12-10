import {
  ButtonItem,
  ConfirmModal,
  Dropdown,
  PanelSection,
  PanelSectionRow,
  TextField,
  ToggleField,
  showModal,
} from "@decky/ui";
import { toaster } from "@decky/api";
import { useEffect, useState } from "react";
import * as api from "../backend";
import { currentGame, forget } from "../store";
import { PhoneKeyEntry } from "./PhoneKeyEntry";

const MODEL_LABELS: Record<string, string> = {
  "claude-opus-5-5": "Claude Opus 5.5 (smartest)",
  "claude-sonnet-5-5": "Claude Sonnet 5.5 (balanced)",
  "claude-haiku-5-5": "Claude Haiku 5.5 (fastest, cheapest)",
};
const EFFORT_LABELS: Record<string, string> = {
  low: "Low: quick answers",
  medium: "Medium",
  high: "High: more thorough, slower",
};

export function SettingsPanel({ onClose }: { onClose: () => void }) {
  const [settings, setSettings] = useState<api.PublicSettings | null>(null);
  const [keyInput, setKeyInput] = useState("");
  const [showManual, setShowManual] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then(setSettings)
      .catch((e) => setLoadError(String(e)));
  }, []);

  const save = async (patch: api.SettingsPatch) => {
    try {
      setSettings(await api.saveSettings(patch));
    } catch (e) {
      toaster.toast({ title: "Deck Assistant", body: `Couldn't save: ${e}` });
    }
  };

  if (!settings) {
    return (
      <PanelSection title="Settings">
        <PanelSectionRow>
          <div style={{ fontSize: 13, color: loadError ? "#ff8a80" : undefined, opacity: loadError ? 1 : 0.7 }}>
            {loadError ? `Plugin backend error: ${loadError}` : "Loading…"}
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={onClose}>
            ← Back to chat
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    );
  }

  return (
    <PanelSection title="Settings">
      <PanelSectionRow>
        <div style={{ fontSize: 13 }}>
          API key:{" "}
          {settings.has_api_key ? (
            <b>{settings.api_key_masked}</b>
          ) : (
            <span style={{ color: "#ff8a80" }}>not set. Create one at platform.claude.com → API Keys</span>
          )}
        </div>
      </PanelSectionRow>
      <PhoneKeyEntry onSaved={setSettings} />
      {/* Manual entry is only useful for pasting; typing a ~100 character key is not realistic. */}
      <PanelSectionRow>
        <ToggleField label="Paste key manually" checked={showManual} onChange={setShowManual} />
      </PanelSectionRow>
      {showManual && (
        <>
          <PanelSectionRow>
            <TextField
              label="Claude API key"
              bIsPassword
              value={keyInput}
              onChange={(e) => setKeyInput(e.target.value)}
            />
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem
              layout="below"
              disabled={!keyInput.trim().startsWith("sk-ant-")}
              onClick={async () => {
                await save({ api_key: keyInput });
                setKeyInput("");
                setShowManual(false);
                toaster.toast({ title: "Deck Assistant", body: "API key saved" });
              }}
            >
              Save key
            </ButtonItem>
          </PanelSectionRow>
        </>
      )}
      <PanelSectionRow>
        <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 4 }}>Model</div>
        <Dropdown
          rgOptions={settings.models.map((m) => ({ data: m, label: MODEL_LABELS[m] ?? m }))}
          selectedOption={settings.model}
          onChange={(o) => save({ model: o.data })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 4 }}>Reasoning effort</div>
        <Dropdown
          rgOptions={settings.efforts.map((e) => ({ data: e, label: EFFORT_LABELS[e] ?? e }))}
          selectedOption={settings.effort}
          onChange={(o) => save({ effort: o.data })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Tell Claude which game I'm playing"
          checked={settings.attach_game_context}
          onChange={(v) => save({ attach_game_context: v })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          onClick={async () => {
            const r = await api.testScreenshot(currentGame());
            const size = r.width && r.height ? `${r.width}×${r.height}, ` : "";
            toaster.toast({
              title: "Screenshot test",
              body: r.ok ? `Works (${r.source}, ${size}${Math.round((r.bytes ?? 0) / 1024)} KB)` : `Failed: ${r.error}`,
            });
          }}
        >
          Test screenshot
        </ButtonItem>
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Demo mode"
          description="Canned replies, no API calls. For testing."
          checked={settings.demo_mode}
          onChange={(v) => save({ demo_mode: v })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          onClick={() =>
            showModal(
              <ConfirmModal
                strTitle="Delete all history?"
                strDescription="All chats will be permanently deleted."
                strOKButtonText="Delete"
                onOK={async () => {
                  await api.clearHistory();
                  await forget();
                  toaster.toast({ title: "Deck Assistant", body: "History cleared" });
                }}
              />,
            )
          }
        >
          Clear history
        </ButtonItem>
      </PanelSectionRow>
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onClose}>
          ← Back to chat
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}
