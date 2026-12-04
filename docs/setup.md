# Setup, voices, and workspace preferences

Start with the [local installation and onboarding steps](../README.md#on-my-computer). The installers provide instructions, not a speech model or encoder. Skills CLI uses `skills-lock.json`; APM uses `apm.yml` and `apm.lock.yaml`. Updating with APM reviews all dependencies in the project. Use one manager per copy.

For a manual install, copy the complete `make-video` folder into `.github/skills/` for Copilot, `.claude/skills/` for Claude Code, or `.agents/skills/` for Codex or Cursor. Reload skills or start a new chat. Update by replacing the whole folder. If your host has no skill picker, attach the folder and say `Follow this skill to make a narrated video.` To deliver an MP4 the session needs exportable speech (or a supplied recording), an encoder, and a way to return files. A text-only session can still prepare a script and storyboard.

## What onboarding checks

`/make-video onboarding` inspects the workspace that will render the video. Choose a local voice, a remote provider, or skip speech setup. A first guided video offers onboarding when a reusable choice is needed; **Just this video** leaves no saved preference. URL-only YOLO doesn't interrupt for onboarding.

In a hosted chat or on a cloud worker, onboarding checks that session, not your personal computer. Attach assets in chat or include them in the task repository, and request a download rather than a worker-local path. For operating systems, render results, and what was not verified, see [environment test details](testing.md).

| Narration route | Setup and verification |
| --- | --- |
| Local Kokoro | Requires a compatible runtime, model, and shared voice bank. The agent reports missing downloads and asks before installing. The five-second proof tests synthesis and encoding. See the [local setup and model checksums](../examples/voices/README.md). |
| Microsoft Foundry | Requires a compatible deployment, region, and Entra inference access. Provisioning and billed synthesis need separate permission. See the [keyless setup guide](../providers/foundry.md). |
| Existing recording or host speech | Supply a permitted audio file or use a tool that exports speech. Chat read-aloud alone isn't renderable audio. |

`/make-video voices` browses the selected provider. Use `voices more` for its wider catalog or `voices Heart` for a named voice. The [voice guide](../.github/skills/make-video/references/voice.md) includes six Azure Speech Dragon HD examples; those IDs aren't interchangeable with `gpt-4o-mini-tts` voices. A preview is not proof of installation or availability.

English is the tested default. Requesting multiple video languages means separate narrated versions with matching captions; translated subtitles alone don't need another speech model. For other spoken languages, verify a sample on the chosen route before production. See the [language check and optional design skills](../.github/skills/make-video/references/readiness.md).

## Reuse choices

Use `/make-video onboarding save defaults: Foundry narration, choose the voice per article` to save a preference. `onboarding show defaults` displays preferences; `onboarding clear defaults` removes them without changing delivered videos. Explicit directions for a video override defaults without rewriting them. A provider preference isn't permission to send a script or incur charges. Without private persistent storage, preferences apply only to the current chat.
