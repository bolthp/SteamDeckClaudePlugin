# TODO

## No API key needed
- [ ] Bigger text input: focusing the chat field opens a full-screen dialog with a multi-line input and Send / Send with screenshot / Cancel. The QAM field is one line, and long text scrolls out of view. Check on a Deck that the on-screen keyboard works with it.
- [ ] Demo mode (dev-only switch): a canned reply streamed in place of Claude, to test the chat UI (streaming, Stop, history, screenshot) without an API key.
- [ ] Shrink screenshots: scale down and encode as JPEG in GStreamer. A full-size PNG from an external 4K display can exceed the 5 MB API limit, and smaller images cost fewer tokens.
- [ ] Copy diagnostics button in Settings: Decky, Python and plugin versions, screenshot test result, recent errors.
- [ ] Fix `plugin.json` metadata: `image` points at Decky Loader's own repo, `author` is a placeholder.
- [ ] Select and copy text from replies, paste into the input.
- [ ] Quote: pick a reply (or a paragraph of it) and insert it into the input as a quote, to ask a follow-up about it.

## Needs an API key (platform.claude.com)
- [ ] Test the full chat path on a Deck: replies, screenshot attach, refusal and error messages.
