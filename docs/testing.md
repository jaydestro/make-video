# Tested environments and limitations

Discovery, rendering, delivery, and editorial quality are separate checks. Passing one doesn't establish the others.

| Environment | Evidence |
| --- | --- |
| Copilot CLI on Windows | The CLI discovered the repository skill; a mock interview exercised guided choices. The installed English Kokoro voice produced a five-second H.264/AAC proof with 150 frames, timed captions, and a decodable thumbnail. |
| Foundry through Azure CLI on Windows | The bundled helper passed tool/session and account/deployment preflight, then used Microsoft Entra authentication against an account with local key authentication disabled. `gpt-4o-mini-tts` version `2025-12-15`, voice `alloy`, generated the authorized "Hello, world!" WAV (1.450 seconds). The external-WAV route produced a 5-second 1280x720 H.264/AAC video with 150 frames; caption and measured encoded-speech bounds both ran from 580 to 1780 ms. Full MP4/JPEG decode and non-clipping checks passed; sampled frames showed motion. Human listening and subjective delivery remain unverified. |
| GitHub Actions | Windows, macOS, and Ubuntu ran the offline printing fixture. The handoff test renders English audio with Arabic captions and checks that an edited handoff leaves its baseline intact. This is not a test of Arabic speech. |
| GitHub Copilot cloud agent | The [cloud trial](https://github.com/jaydestro/make-video/pull/3) fetched a pinned URL and produced a 15-second portrait cut using supplied narration. The downloaded clean and captioned MP4s matched the reported hashes and decoded locally. Word-level timing, listening, and normal-speed playback remained unverified. |
| ChatGPT | An operator tested installation by repository URL and reload. Rendering tools and persistence depend on the session. |
| Copilot Code (Microsoft 365 Copilot) | An operator installed the skill by asking in chat and following its prompts. Rendering tools and persistence depend on the session. |
| Claude Code | A clean profile registered the marketplace plugin and listed its `make-video` skill. That's an installation check, not a Claude web render. |
| Other integrations | Codex/Cursor installation and live Foundry synthesis on macOS, Linux, and hosted workers were not qualified in this test pass. The offline helper tests mock Azure and do not establish live Azure access on those hosts. |

See [Contributing](../CONTRIBUTING.md) for the offline commands, onboarding smoke test, and opt-in neural synthesis job. To compare hosts, reuse the same public input: try a paragraph with an attachment, a URL with duration and CTA overrides, an unverified language, two channels sharing one size, and a handoff edit. Record prompts, elapsed time, verified outputs, and blockers separately.

The Foundry helper's offline checks run with `python -m unittest discover -s tests -p test_foundry.py -v`. They cover missing tools/session, read-only preflight, permission gating, exact-text bearer and API-key requests, key handling without disclosure, trusted endpoints, redirect refusal, failed authentication/HTTP responses, WAV validation, and preservation of existing outputs. They make no paid requests; API-key mode has not been tested against a live account. The existing OS matrix runs these alongside the rendering checks when the shipped skill changes; documentation-only edits outside the skill do not trigger that matrix.
