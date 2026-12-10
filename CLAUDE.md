# CLAUDE.md

Deck Assistant for Claude: an unofficial Decky Loader plugin for chatting with Claude from the Steam Deck Quick Access Menu.

## Commands
- `pnpm build` / `pnpm typecheck`: frontend
- `python3 -m pytest -q`: backend tests (needs `requirements-dev.txt`)
- `scripts/vendor_deps.sh`, then `scripts/package.sh`: installable zip in `out/`

## Architecture
- Frontend `src/`: `store.ts` holds chat state at module level, because the QAM panel unmounts when closed while a reply keeps streaming. `backend.ts` wraps `callable()`s.
- Backend `main.py`: `Plugin` methods are called from TS. Replies stream as `decky.emit` events: `claude_status`, `claude_delta`, `claude_done`, `claude_error`, each with a request id as the first arg.
- API key entry: `pairing.py` serves a one-shot LAN page (QR code + 6-digit code, 5 min, 5 bad codes max). The key is checked with `check_key` (Models API, free) before it is saved; the result arrives as the `pairing_done` event. Typing the key on the Deck is not a supported path.
- `py_modules/claude_deck/` must not import `decky`, so it stays unit-testable. Tests fake `decky` in `tests/conftest.py`.
- Claude calls use the official `anthropic` SDK (vendored into `py_modules/`, wheels for x86_64, native modules for Python 3.11 to 3.14 since Decky's bundled Python varies by release). `anthropic` is imported lazily, so a failed SDK load doesn't take down the whole backend. The SDK 2.x HTTP library is `httpx2`.

## Conventions
- English only for now (UI, errors, docs). Keep user-facing strings short: they show on a 7" screen.
- Never store screenshots or API keys anywhere except the settings file. History holds text only.
- Subprocesses must use `screenshot._clean_env`: Decky's bundled `LD_LIBRARY_PATH` breaks system binaries.

## Workflow and releases
- `master` holds released code only. Never push to `master` or push a tag without the user's OK.
- Each task gets a branch and a PR to `master`. CI builds `deck-assistant-for-claude.zip` for every push: the user installs that artifact on the Deck to test. Record the user's manual checks in the PR and in `TODO.md`.
- Debugging on the Deck: an agent there can read the plugin log (`~/homebrew/logs/deck-assistant-for-claude/`) and run check scripts. Scripts for it collect data only, and never send the plugin's `settings.json` (it holds the API key).
- To release, on the branch rebased onto `master`: one commit `Release X.Y.Z` that bumps `version` in `package.json` and replaces the changes section of `RELEASE_NOTES.md` with this release's user-facing changes (a bold first sentence, then what changed for the user; link the PR). Tag `vX.Y.Z` on that commit and push the tag: CI checks the tag against `package.json` and publishes the release (`releases/latest` feeds *Install Plugin from URL*, so don't mark releases as pre-releases).
- After the release, fast-forward `master` to the tag (`git push origin vX.Y.Z^{commit}:master`), so `master` points at the tagged commit; GitHub then marks the PR merged.
