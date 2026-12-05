import { ButtonItem, PanelSectionRow } from "@decky/ui";
import { addEventListener, removeEventListener, toaster } from "@decky/api";
import { useEffect, useState } from "react";
import * as api from "../backend";
import { QrCode } from "./QrCode";

const REASONS: Record<string, string> = {
  timeout: "Time ran out. Start again to get a new code.",
  locked: "Too many wrong codes. Start again to get a new code.",
};

/** "Enter key from phone": shows a QR code while the backend serves the key-entry page. */
export function PhoneKeyEntry({ onSaved }: { onSaved: (s: api.PublicSettings) => void }) {
  const [session, setSession] = useState<api.PairingSession | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [now, setNow] = useState(Date.now() / 1000);

  useEffect(() => {
    const listener = addEventListener<[string, api.PublicSettings]>("pairing_done", (reason, settings) => {
      setSession(null);
      if (reason === "saved") {
        onSaved(settings);
        setMessage(null);
        toaster.toast({ title: "Deck Assistant", body: "API key saved" });
      } else {
        setMessage(REASONS[reason] ?? null);
      }
    });
    return () => {
      removeEventListener("pairing_done", listener);
    };
  }, []);

  // Stop serving the page when the settings view closes.
  useEffect(() => () => void api.stopPairing(), []);

  useEffect(() => {
    if (!session) return;
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, [session]);

  const start = async () => {
    setMessage(null);
    const r = await api.startPairing();
    if ("error" in r) setMessage(r.error);
    else setSession(r);
  };

  if (!session) {
    return (
      <>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            description="Scan a QR code with your phone and paste the key there"
            onClick={start}
          >
            📱 Enter key from phone
          </ButtonItem>
        </PanelSectionRow>
        {message && (
          <PanelSectionRow>
            <div style={{ color: "#ff8a80", fontSize: 13 }}>{message}</div>
          </PanelSectionRow>
        )}
      </>
    );
  }

  const left = Math.max(0, Math.round(session.expires_at - now));
  return (
    <>
      <PanelSectionRow>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, fontSize: 13 }}>
          <div>Scan with a phone on the same Wi-Fi:</div>
          <QrCode text={session.qr_url} />
          <div>
            or open <b>{session.url}</b>
          </div>
          <div>
            Code: <b style={{ fontSize: 18, letterSpacing: 2 }}>{session.code}</b>
          </div>
          <div style={{ opacity: 0.7 }}>
            Expires in {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
          </div>
        </div>
      </PanelSectionRow>
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={() => api.stopPairing()}>
          Cancel
        </ButtonItem>
      </PanelSectionRow>
    </>
  );
}
