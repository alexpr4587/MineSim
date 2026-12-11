# MineSim v0.5.0 release checklist

- [ ] A clean clone runs with `uv sync && uv run minesim`
- [ ] CI is green on both `ubuntu-latest` and `windows-latest`
- [ ] The frozen Windows and Linux binaries pass `--selftest` (three miners
      on two layers), `--selftest-ui` and `--selftest-audio`; a machine with
      no audio device still starts silently
- [ ] Old saves load: a v0.3.0, v0.3.1, v0.4.0 (`tests/fixtures/save_v0.4.0.json`)
      and a v13 save migrate to save format v14 with the Journal, records and
      first-run guide added
- [ ] Manual playthrough: sound on and off, rain, the first-run guide, the
      Journal, a `.msreplay` export and a captured clip

## Manual playthrough notes

<!-- Add observations, screenshots or follow-up issues here. -->

- Sound on:
- Sound off:
- Rain:
- First-run guide:
- Journal:
- Replay export:
- Captured clip:
