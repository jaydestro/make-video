# Setup, voices, and workspace preferences

Start with the [installation and onboarding steps](../README.md#install-for-your-agent-and-onboard). The installers provide the skill and its optional helpers, not a speech model or encoder. Skills CLI uses `skills-lock.json`; APM uses `apm.yml` and `apm.lock.yaml`. Updating with APM reviews all dependencies in the project. Use one manager per copy.

For a manual install, copy the complete `make-video` folder into `.github/skills/` for Copilot, `.claude/skills/` for Claude Code, or `.agents/skills/` for Codex or Cursor. Reload skills or start a new chat. Update by replacing the whole folder. If your host has no skill picker, attach the folder and say `Follow this skill to make a narrated video.` To deliver an MP4 the session needs exportable speech (or a supplied recording), an encoder, and a way to return files. A text-only session can still prepare a script and storyboard.

For an existing Skills CLI installation, use `npx skills update make-video`. As an alternative for Copilot, [Microsoft APM](https://github.com/microsoft/apm) installs with `apm install jaydestro/make-video/.github/skills/make-video --target copilot` and updates with `apm update --target copilot`. Run `/skills reload` in Copilot chat afterward. Do not install a second copy with another manager.

## Requirements by route

Use only what your selected route needs. Onboarding discovery is read-only. Missing tools, downloads, authentication or resources are handed to an authorized operator as a separate task, not performed by the video agent. Permission for billable narration is separate from setup.

| Route or operation | Requirements |
| --- | --- |
| Load and use the skill | An agent that can read the entire skill folder, including `references/` and `scripts/`. No Azure or GitHub account is required by the skill itself. Your chosen agent may have its own sign-in requirements. |
| Install with Skills CLI | Node.js/npm with `npx`. This is an installer dependency, not a requirement for every renderer. A manual folder copy avoids this installer. |
| Install with APM or Claude plugin commands | The selected package manager or Claude Code CLI. Git is needed if you choose to clone the repository; GitHub CLI is not required. |
| Produce a video | Access to the source/assets, writable space for media and versioned outputs, exportable speech or a permitted recording, encoding tools, and a way to inspect and return files. The standard local route uses FFmpeg/ffprobe with libass, H.264/AAC support, and a font covering the captions. Native host media tools can replace this route if actually verified. |
| Local Kokoro narration | Compatible 64-bit Python, `kokoro-onnx`, ONNX Runtime CPU support, the model and matching shared voice bank. The documented recipe uses Python 3.13 in a private environment. Initial downloads need network access and consent; no Azure account, CLI login, or GPU is required. |
| Foundry through the bundled helper | Python 3.10+, an accessible Azure subscription/account and compatible TTS deployment, plus either Azure CLI with `az login` using the intended Microsoft Entra identity and account-scoped inference permission (the default), or, if you specify key authentication and the account allows it, an API key in an environment variable. No Python packages, local voice weights, GitHub CLI, Bicep, or `azd` are needed. See [install and sign in](../providers/foundry.md#install-and-sign-in). |
| Foundry through another authenticated host tool | A working Azure connection (Entra recommended) and a tool that can export the exact speech take. An authenticated Azure MCP connection may provide read-only checks; it does not authorize provisioning. Verify speech export separately. The CLI helper still requires Azure CLI for Entra even if MCP is signed in. |

Azure CLI, Bicep, and `azd` are different tools. This workflow uses `az` for the local Azure route; it does not require infrastructure templates or an agent-hosting project. Python is required by the bundled helpers, not by the skill's instructions on every host.

Hosted workers cannot borrow your laptop's `az login` session. Use an explicitly configured workload/managed identity or a supported authenticated tool, or have the operator complete the host's supported sign-in flow. Do not copy tokens or CLI credential caches into a repository, upload them in chat, or assume a GitHub login grants Azure access.

## What onboarding checks

`/make-video onboarding` inspects the workspace that will render the video. Choose a local voice, a remote provider, or skip speech setup. A first guided video offers onboarding when a reusable choice is needed; **Just this video** leaves no saved preference. URL-only YOLO doesn't interrupt for onboarding.

In a hosted chat or on a cloud worker, onboarding checks that session, not your personal computer. Attach assets in chat or include them in the task repository, and request a download rather than a worker-local path. For operating systems, render results, and what was not verified, see [environment test details](testing.md).

| Narration route | Setup and verification |
| --- | --- |
| Local Kokoro | Requires a compatible runtime, model, and shared voice bank. The agent reports missing components and hands any approved setup to the operator. The five-second proof tests synthesis and encoding. See the [local setup and model checksums](../examples/voices/README.md). |
| Microsoft Foundry | Checks the cached Entra context through Azure CLI, or the API-key variable if you specified key authentication. The helper can read the selected account and deployment, but does not prove quota, network reachability or inference permission. Provisioning and billed synthesis need separate permission. See the [Foundry setup guide](../providers/foundry.md). |
| Existing recording or host speech | Supply a permitted audio file or use a tool that exports speech. Chat read-aloud alone isn't renderable audio. |

`/make-video voices` browses the selected provider. Use `voices more` for its wider catalog or `voices Heart` for a named voice. The [voice guide](../.github/skills/make-video/references/voice.md) includes six Azure Speech Dragon HD examples; those IDs aren't interchangeable with `gpt-4o-mini-tts` voices. A preview is not proof of installation or availability.

English is the tested default. Requesting multiple video languages means separate narrated versions with matching captions; translated subtitles alone don't need another speech model. For other spoken languages, verify a sample on the chosen route before production. See the [language check and optional design skills](../.github/skills/make-video/references/readiness.md).

## Foundry onboarding from an Azure account

Say **"Use Make Video onboarding with Microsoft Foundry. Tell me what setup is needed."** An Azure account alone is not a ready narration service.

For provider setup alone, use **`/make-video foundry`** or **"Set up Foundry for narration."** The video agent presents the separate operator handoff and returns to the checkpoint after setup; onboarding adds workspace readiness and a separately authorized proof.

The agent checks existing accessible targets and asks one unanswered question at a time: tenant/subscription, account, calling identity and spend limit. If setup is missing, it presents the exact scope, resources or roles, tags and expected cost for the operator. Consent to setup, the sample text and a full take remain separate. It discovers available endpoints and IDs after operator sign-in rather than asking you to know deployment syntax.

Regardless of the caller's privileges, onboarding does not create resources or assign roles; the authorized operator receives the precise requested change. Creating a deployment and using it are separate permissions: the caller needs `Cognitive Services OpenAI User` at the account, while provisioning needs resource-management permission. Signing into Azure or GitHub does not grant these roles.

The bundled `scripts/foundry.py` inside the installed skill provides `doctor` (tool and current CLI-session checks), `check` (read-only account/deployment inspection), and `synthesize` (an explicitly approved text-to-WAV call). It never installs software, logs in, provisions resources, assigns roles, or prints keys; it uses an API key only with `--auth key`. Read the [helper examples](../providers/foundry.md#cross-platform-helper) before running it. A successful preflight is not a successful speech or video proof.

## Reuse choices

Use `/make-video onboarding save defaults: Foundry narration, choose the voice per article` to save a preference. `onboarding show defaults` displays preferences; `onboarding clear defaults` removes them without changing delivered videos. Explicit directions for a video override defaults without rewriting them. A provider preference isn't permission to send a script or incur charges. Without private persistent storage, preferences apply only to the current chat.
