> [!WARNING]
> **Alpha: early development.** Expect bugs and breaking changes. Install it only to help test and develop it.

Unofficial Decky Loader plugin: ask Claude about the game you're playing, right from the Steam Deck Quick Access Menu.

**Install:** Decky → Settings → Developer → *Install Plugin from URL*:
`https://github.com/bolthp/SteamDeckClaudePlugin/releases/latest/download/deck-assistant-for-claude.zip`
(or download the zip below and use *Install Plugin from ZIP File*). Setup guide: see the README.

### Changes in 0.1.3
- **Marked as alpha.** The README, these notes and the plugin's description now say it's an early alpha for testers, and the README explains how to help test it.
- **Demo mode.** A new setting answers with canned replies instead of Claude, with no API calls: try the plugin and test the chat, Stop and history without an API key.
- **Smaller screenshots.** Screenshots are sent as JPEG, at most 1280 pixels on the long side. A frame from a 4K external display used to be over the API's 5 MB limit; now it's scaled down, uploads faster and uses fewer tokens. *Test screenshot* also shows the image size.

### What's in this version
- Chat with Claude in the Quick Access Menu, with streamed answers and a Stop button
- 📷 Send with screenshot: attach the current game frame
- Claude is told which game is running
- Chat history per game, kept across reboots
- Enter your API key from your phone via QR code, with no typing on the Deck
- Settings: model (Opus 5.5 / Sonnet 5.5 / Haiku 5.5), reasoning effort, game context, Demo mode

### Known limitations
- Early release: not yet tested on many Decks. Please report issues.
- Screenshot capture depends on gamescope/PipeWire. Use *Test screenshot* in the settings, and Steam + R1 as a fallback.
- Entering the key from your phone sends it over your local network without HTTPS. Use it on your home Wi-Fi only.
- Requires a Claude API key from platform.claude.com (Demo mode works without one). API usage is billed separately from claude.ai subscriptions.
