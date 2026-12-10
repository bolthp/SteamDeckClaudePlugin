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
- Commit straight to `master`, no branches or PRs. Push `master` and push tags only with the user's OK.
- Every change to backend logic comes with tests. Before committing run `pnpm typecheck` and `python3 -m pytest -q`.
- Work and test locally first, push after: run the tests, build the zip locally (`scripts/vendor_deps.sh`, then `pnpm build` and `scripts/package.sh`), and the user installs `out/deck-assistant-for-claude.zip` on the Deck. Push only once the tests and the user's checks pass. Record the user's manual checks in `TODO.md` (commit `TODO: <what> checked`).
- Debugging on the Deck: an agent there can read the plugin log (`~/homebrew/logs/deck-assistant-for-claude/`) and run check scripts. Scripts for it collect data only, and never send the plugin's `settings.json` (it holds the API key).
- To release: one commit `Release X.Y.Z` that bumps `version` in `package.json` and replaces the changes section of `RELEASE_NOTES.md` with this release's user-facing changes (a bold first sentence, then what changed for the user). Tag `vX.Y.Z` on that commit, then push `master` and the tag. CI checks the tag against `package.json`, publishes the release and appends GitHub's Full Changelog link. Don't mark releases as pre-releases: `releases/latest` feeds *Install Plugin from URL*.
