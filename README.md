# Deck Assistant for Claude

A [Decky Loader](https://decky.xyz) plugin to ask Claude questions without leaving your game:
open the Quick Access Menu (`…` button), type a question, and optionally attach a screenshot of the
current frame.

> [!WARNING]
> **Alpha: early development.** Features are incomplete and mostly untested on real Steam Decks.
> Expect bugs, breaking changes between versions and lost chat history.
> Install it only if you want to help test and develop it, and please [report issues](https://github.com/bolthp/SteamDeckClaudePlugin/issues).

> Unofficial community plugin. It is not made or endorsed by Anthropic or Valve.

## Project status: alpha

This is the very start of development. The code passes its automated tests, but answers from Claude,
screenshot capture in games and key entry from a phone still need testing on real Steam Decks.
Settings and the way history is stored may change between versions.

### How to help

- Install it and turn on **Demo mode** (⚙): it tries out the chat with canned replies, no API key needed.
- In a game, run ⚙ → **Test screenshot** and note what it says.
- If you have a Claude API key, ask it real questions.
- Tell us what works and what doesn't in [Issues](https://github.com/bolthp/SteamDeckClaudePlugin/issues):
  your Decky Loader version, what you did, and the plugin log from `~/homebrew/logs/deck-assistant-for-claude/`
  (look through it for anything private before posting).

## Features

- **Chat in the Quick Access Menu.** The answer streams in as it is written, and you can stop it.
- **Screenshot in the request.** "📷 Send with screenshot" attaches the current game frame, for questions like "what should I do here?"
- **Game context.** Claude is told which game is running, so you don't have to name it.
- **History.** Chats are saved per game and survive reboots. You can browse, switch and delete them (X button).
- **Settings:** API key, model (Claude Opus 5.5 / Sonnet 5.5 / Haiku 5.5), reasoning effort, game context on/off, and Demo mode.

## Requirements

- Steam Deck (SteamOS, Game Mode) with [Decky Loader](https://decky.xyz) installed.
- A Claude API key (see [Setup](#1-get-a-claude-api-key)). API usage is billed to your Claude Console account.
  To only try the plugin, Demo mode works without one.

## Setup

### 1. Get a Claude API key

The plugin talks to the Claude API directly, so it needs an API key from the Claude Console.
A claude.ai subscription (Pro/Max) does **not** include API access. The API is billed separately, per use.

1. Go to [platform.claude.com](https://platform.claude.com) and sign in or create an account.
   This is a separate Console account, even if you already use claude.ai.
2. Add billing: in the Console's billing settings, add a payment method and buy some credits.
   A few dollars lasts a long time for occasional questions.
3. **Recommended:** set a monthly spend limit in the Console's limits settings,
   so a lost Deck or leaked key can't cost you much.
4. Open **API Keys** → **Create Key**. Name it something like `steam-deck`.
5. Copy the key. It starts with `sk-ant-` and is shown **only once**. If you lose it, delete it and create a new one.

Use a key for this Deck only. You can revoke it in the Console at any time without affecting other apps.

### 2. Install the plugin

The plugin is not in the Decky store yet, so install it manually:

1. In Game Mode, open Decky (`…` button → plug icon) → ⚙ **Settings** → **General** → enable **Developer mode**.
2. Go to **Developer** → **Install Plugin from URL** and enter:
   ```
   https://github.com/bolthp/SteamDeckClaudePlugin/releases/latest/download/deck-assistant-for-claude.zip
   ```
   This link always points to the newest release.
3. Or download `deck-assistant-for-claude.zip` from [Releases](https://github.com/bolthp/SteamDeckClaudePlugin/releases),
   copy it to the Deck, and use **Install Plugin from ZIP File**.

### 3. Enter the key from your phone

You don't have to type the key on the Deck. You send it from your phone instead:

1. On the Deck, press `…` and open **Deck Assistant for Claude** in the Decky tab, then tap ⚙ in the plugin header.
2. Press **📱 Enter key from phone**. The Deck shows a QR code, an address and a 6-digit code.
3. On your phone (on the **same Wi-Fi** as the Deck), scan the QR code.
   No camera? Type the address shown, then enter the 6-digit code.
4. Paste your API key into the page and press **Send to Steam Deck**.
   The Deck checks the key with the Claude API and saves it. The settings then show it masked, like `sk-ant-…a1b2`.

The page is available for 5 minutes, and only until a key is saved. Five wrong codes close it.

**Paste key manually** in the settings is an alternative only if you can paste the key on the Deck.
Typing it on the on-screen keyboard isn't realistic.

### 4. Optional settings

| Setting | What it does |
|---|---|
| **Model** | *Claude Opus 5.5* (default): best answers. *Sonnet 5.5*: cheaper, still strong. *Haiku 5.5*: fastest and cheapest. |
| **Reasoning effort** | *Low* (default) answers fastest. *Medium*/*High* think longer and cost more: use them for puzzles and builds. |
| **Tell Claude which game I'm playing** | Adds the running game's name to each request, so "how do I beat this boss?" just works. |
| **Test screenshot** | Checks that screenshots can be captured on your Deck (see below). |
| **Demo mode** | Canned replies instead of Claude, with no API calls. For trying out the plugin without an API key. |
| **Clear history** | Deletes all saved chats. |

### 5. Use it

In a game, press `…` → **Deck Assistant for Claude**, type a question and press **Send**, or
**📷 Send with screenshot** to include the current frame. The clock icon in the header lists past chats
(X deletes the selected one).

### Troubleshooting

| Message | Fix |
|---|---|
| *Add your Claude API key…* | No key is saved: do step 3. |
| The phone can't open the page | The phone must be on the same Wi-Fi as the Deck (not mobile data, not a guest network). Some routers isolate devices ("AP/client isolation"): turn that off, or use a phone hotspot for both devices. |
| *Connect your Deck to Wi-Fi first* | The Deck has no network connection. |
| *The API key was rejected* | Typo, or the key was revoked. Create a new one in the Console. |
| *This API key has no access to the selected model* | Pick another model in ⚙, or check your Console workspace. |
| *Rate limit reached* / errors about credits | Wait a minute, or add credits in the Console's billing settings. |
| *Can't reach the API* | Check the Deck's Wi-Fi. |
| *Couldn't take a screenshot* | Press **Steam + R1** to take a Steam screenshot, then send again. |

## Privacy and security

- The API key is stored **in plain text** in `~/homebrew/settings/deck-assistant-for-claude/settings.json` (mode 600) on the Deck.
  Use a key dedicated to this device, and consider setting a spend limit in the Console.
- **Entering the key from your phone** runs a small web page on the Deck for up to 5 minutes.
  The key travels over your local network as plain HTTP (not HTTPS), protected by the one-time 6-digit code.
  That is fine on your home Wi-Fi. Don't use it on public or shared networks (hotels, cafés, events).
- Your questions, recent chat history, game name and (if you choose) a screenshot are sent to the Claude API.
  Screenshots are not saved to disk by the plugin, and history contains only text.

## How screenshots work

1. The plugin first tries to capture one frame from gamescope's PipeWire stream (`gst-launch-1.0 pipewiresrc …`).
2. If that fails, it uses the newest Steam screenshot for the running game (press **Steam + R1**), if taken in the last 15 minutes.

Either way the image is sent as a JPEG of at most 1280 pixels on its long side, the size of the Deck's own screen.
Frames from a larger external display are scaled down, which keeps them under the API's 5 MB limit and uses fewer tokens.

⚙ → *Test screenshot* shows which method works on your Deck.

## Development

```bash
pnpm install
pnpm build                    # frontend → dist/index.js
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q          # backend tests (API is mocked, no real calls)
./scripts/vendor_deps.sh      # vendor the `anthropic` SDK into py_modules/ for the Deck
./scripts/package.sh          # → out/deck-assistant-for-claude.zip
```

Layout:

| Path | What |
|---|---|
| `src/` | React/TypeScript frontend (`@decky/ui`, `@decky/api`) |
| `main.py` | Backend entry point: the `Plugin` class whose methods the frontend calls |
| `py_modules/claude_deck/` | Backend logic: settings, history, prompt building, screenshot, Claude client |
| `py_modules/*` (others) | Vendored dependencies, generated, not committed |
| `tests/` | pytest tests for the backend |

## License

BSD-3-Clause. Based on the [decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template).
