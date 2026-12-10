> [!WARNING]
> **Alpha: early development.** Expect bugs and breaking changes. Install it only to help test and develop it.

Unofficial Decky Loader plugin: ask Claude about the game you're playing, right from the Steam Deck Quick Access Menu.

**Install:** Decky → Settings → Developer → *Install Plugin from URL*:
`https://github.com/bolthp/SteamDeckClaudePlugin/releases/latest/download/deck-assistant-for-claude.zip`
(or download the zip below and use *Install Plugin from ZIP File*). Setup guide: see the README.

### Changed in 0.1.2
- `package.json` now declares the repository, so plugin managers such as DeckyHub can verify the install and offer updates.

### Fixed in 0.1.1
- The plugin did nothing on Decky Loader versions whose Python is not 3.14 (empty settings, messages not sent). Native modules now ship for Python 3.11 to 3.14.
- If the plugin backend fails, the settings and chat now show the error instead of an empty screen.
- Opening the Quick Access Menu always starts on the chat; the active History/Settings button is highlighted.

### What's in this version
- Chat with Claude in the Quick Access Menu, with streamed answers and a Stop button
- 📷 Send with screenshot: attach the current game frame
- Claude is told which game is running
- Chat history per game, kept across reboots
- Enter your API key from your phone via QR code, with no typing on the Deck
- Settings: model (Opus 5.5 / Sonnet 5.5 / Haiku 5.5), reasoning effort, game context

### Known limitations
- Early release: not yet tested on many Decks. Please report issues.
- Screenshot capture depends on gamescope/PipeWire. Use *Test screenshot* in the settings, and Steam + R1 as a fallback.
- Entering the key from your phone sends it over your local network without HTTPS. Use it on your home Wi-Fi only.
- Requires a Claude API key from platform.claude.com. API usage is billed separately from claude.ai subscriptions.
