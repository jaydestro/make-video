# Tested environments and limitations

Discovery, rendering, delivery, and editorial quality are separate checks. Passing one doesn't establish the others.

| Environment | Evidence |
| --- | --- |
| Copilot CLI on Windows | The CLI discovered the repository skill; a mock interview exercised guided choices. The installed English Kokoro voice produced a five-second H.264/AAC proof with 150 frames, timed captions, and a decodable thumbnail. |
| GitHub Actions | Windows, macOS, and Ubuntu ran the offline printing fixture. The handoff test renders English audio with Arabic captions and checks that an edited handoff leaves its baseline intact. This is not a test of Arabic speech. |
| GitHub Copilot cloud agent | The [cloud trial](https://github.com/jaydestro/make-video/pull/3) fetched a pinned URL and produced a 15-second portrait cut using supplied narration. The downloaded clean and captioned MP4s matched the reported hashes and decoded locally. Word-level timing, listening, and normal-speed playback remained unverified. |
| ChatGPT | An operator tested installation by repository URL and reload. Rendering tools and persistence depend on the session. |
| Claude Code | A clean profile registered the marketplace plugin and listed its `make-video` skill. That's an installation check, not a Claude web render. |
| Other integrations | Codex/Cursor and live Entra-backed Foundry synthesis were not qualified in this test pass. |

See [Contributing](../CONTRIBUTING.md) for the offline commands, onboarding smoke test, and opt-in neural synthesis job. To compare hosts, reuse the same public input: try a paragraph with an attachment, a URL with duration and CTA overrides, an unverified language, two channels sharing one size, and a handoff edit. Record prompts, elapsed time, verified outputs, and blockers separately.
