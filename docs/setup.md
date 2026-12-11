# Setup, voices, and workspace preferences

Start with the [installation and onboarding steps](../README.md#install-for-your-agent-and-onboard). For Microsoft 365 Copilot, use the [app package and personal skill ZIP](m365.md) instead of a chat install command. The installers provide the skill and its optional helpers, not a speech model or encoder. Skills CLI uses `skills-lock.json`; APM uses `apm.yml` and `apm.lock.yaml`. Updating with APM reviews all dependencies in the project. Use one manager per copy.

For a manual install, copy the complete `make-video` folder into `.github/skills/` for Copilot, `.claude/skills/` for Claude Code, or `.agents/skills/` for Codex or Cursor. Reload skills or start a new chat. Update by replacing the whole folder. If your host has no skill picker, attach the folder and say `Follow this skill to make a narrated video.` To deliver an MP4 the session needs exportable speech (or a supplied recording), an encoder, and a way to return files. A text-only session can still prepare a script and storyboard.

For an existing Skills CLI installation, use `npx skills update make-video`. As an alternative for Copilot, [Microsoft APM](https://github.com/microsoft/apm) installs with `apm install jaydestro/make-video/.github/skills/make-video --target copilot` and updates with `apm update --target copilot`. Run `/skills reload` in Copilot chat afterward. Do not install a second copy with another manager.

## Requirements by route

Use only what your selected route needs. Onboarding discovery is read-only. Missing tools, downloads, authentication or resources are handed to an authorized operator as a separate task, not performed by the video agent. Permission for billable narration is separate from setup.

For a YOLO video, the request itself authorizes one paid narration of the public-source script on your configured Entra-backed Foundry or Azure Speech target. The agent verifies that target on the machine making the video; it does not prompt again, buy a greeting, or change resources. Existing limits still apply.

If FFmpeg is required but missing on the chosen machine, the agent asks you or your runner administrator to install an approved build, including `ffprobe` and the required codecs, then tells you what to recheck. A verified native encoder is an alternative; neither is assumed from a different machine's setup.

| Route or operation | Requirements |
| --- | --- |
| Load and use the skill | An agent that can read the entire skill folder, including `references/` and `scripts/`. No Azure or GitHub account is required by the skill itself. Your chosen agent may have its own sign-in requirements. |
| Install with Skills CLI | Node.js/npm with `npx`. This is an installer dependency, not a requirement for every renderer. A manual folder copy avoids this installer. |
| Install with APM or Claude plugin commands | The selected package manager or Claude Code CLI. Git is needed if you choose to clone the repository; GitHub CLI is not required. |
| Produce a video | Access to the source/assets, writable space for media and versioned outputs, exportable speech or a permitted recording, encoding tools, and a way to inspect and return files. The standard local route uses FFmpeg/ffprobe with libass, H.264/AAC support, and a font covering the captions. Native host media tools can replace this route if actually verified. |
| Local Kokoro narration | Compatible 64-bit Python, `kokoro-onnx`, ONNX Runtime CPU support, the model and matching shared voice bank. The documented recipe uses Python 3.13 in a private environment. Initial downloads need network access and consent; no Azure account, CLI login, or GPU is required. |
| Foundry through the bundled helper | Python 3.10+, an accessible Azure subscription/account and compatible TTS deployment, plus either Azure CLI with `az login` using the intended Microsoft Entra identity and account-scoped inference permission (the default), or, if you specify key authentication and the account allows it, an API key in an environment variable. No Python packages, local voice weights, GitHub CLI, Bicep, or `azd` are needed. See [install and sign in](../providers/foundry.md#install-and-sign-in). |
| Foundry through another authenticated host tool | A working Azure connection (Entra recommended) and a tool that can export the exact speech take. An authenticated Azure MCP connection may provide read-only checks; it does not authorize provisioning. Verify speech export separately. The CLI helper still requires Azure CLI for Entra even if MCP is signed in. |
| Azure Speech (MAI-Voice or Dragon HD) | An existing supported Speech resource/endpoint in the intended subscription and region, correct Entra identity and inference access, and a compatible Speech SDK or authorized connector. Confirm the exact model and voice on that API. See the [Azure Speech route](../.github/skills/make-video/references/voice.md#azure-speech-mai-voice-and-dragon-hd). |

Azure CLI, Bicep, and `azd` are different tools. This workflow uses `az` for the local Azure route; it does not require infrastructure templates or an agent-hosting project. Python is required by the bundled helpers, not by the skill's instructions on every host.

Hosted workers cannot borrow your laptop's `az login` session. Use an explicitly configured workload/managed identity or a supported authenticated tool, or have the operator complete the host's supported sign-in flow. Do not copy tokens or CLI credential caches into a repository, upload them in chat, or assume a GitHub login grants Azure access.

For a GitHub Actions-backed Copilot worker, Microsoft documents [GitHub OIDC federation to a dedicated Entra managed identity](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/extensions/copilot-coding-agent-extension). An operator configures the trust and the default-branch Copilot setup workflow. The documented Reader grant is for discovery, not speech generation; grant only the selected service's inference permissions on the intended resource. Verify identity, target, and network access from the actual worker before authorizing a greeting. A successful sign-in or standalone Actions run is not proof that the Copilot worker can export audio.

## What onboarding checks

`/make-video onboarding` inspects the workspace that will render the video. First-time production requests need confirmed setup, except on a confirmed Copilot cloud worker, which follows the path below. Choose local or remote narration, or supply a permitted recording, for other flows. **Use this time only** leaves no saved preferences; skipping setup blocks production. A defaults-only edit is not onboarding.

In a hosted chat or on a cloud worker, onboarding checks that session, not your personal computer. Attach assets in chat or include them in the task repository, and request a download rather than a worker-local path. For operating systems, render results, and what was not verified, see [environment test details](testing.md).

### Run on a GitHub Copilot cloud worker

To request a video with a form, open an issue from the [**Make a video** template](../.github/ISSUE_TEMPLATE/make-video.md) and assign it to Copilot. The issue starts with `/make-video`; fill in a title and a public source article, and leave the remaining fields blank for Copilot to decide. Filled fields work like inline YOLO directions.

For YOLO, submit **“Use the make-video skill: yolo `<public HTTPS URL>`”** as a Copilot cloud task or in a GitHub issue assigned to Copilot. Optionally add `voice: af_bella` or another available local voice; otherwise Copilot casts one. The video is always made on that worker; Copilot doesn't ask where to run it or hand it off again. Narration uses local Kokoro on the worker, not your computer, unless this workspace completed Entra onboarding for Foundry or Azure Speech **and** the worker's Azure login is configured and verified for that identity, tenant and subscription (for example, the OIDC sign-in above, checked with `az account show`). It never falls back to API keys or silence. On the local route, the explicit request for a narrated video authorizes, on that worker only, the reviewed setup of anything missing, the five-second proof and the full take, with no first-use prompts. It does not authorize other packages, remote synthesis, Azure changes, spending, or publishing. For a guided interview, describe your idea in the cloud task or issue, or select **GitHub Copilot cloud worker** during onboarding elsewhere and copy the agreed brief into the issue. On the worker, Copilot skips the where-to-run and narration-route questions but still needs your consent before synthesizing narration. You need eligible Copilot access and a repository with the cloud agent enabled and the full skill installed. Confirm the target repository/branch, approved inputs, and where you can download the finished video.

On GitHub Actions, this repository's [Copilot setup workflow](../.github/workflows/copilot-setup-steps.yml) stages and tests FFmpeg, the required font, and the pinned Kokoro runtime and model files before the agent starts. The workflow must be on the repository's default branch. If you only copied the skill, have the repository owner configure equivalent setup. Some cloud-agent sessions start without this workflow; on the local route the worker then installs FFmpeg and a caption font from its OS package source, an approved Python 3.13, the hash-locked Kokoro runtime and the pinned, hash-verified model files, and rechecks them. A failed step stops the job without switching providers. The setup smoke test does not replace the job's speech and render checks.

Launch with **Actions**, not **Cloud**, to use the setup workflow. Actions caches the public Kokoro model and voice bank, plus pip downloads keyed to the dependency lock. A cache miss downloads the assets; every run builds a fresh virtual environment with hash-checked wheels and verifies the assets before its synthesis smoke test. If a restored model cache fails verification, remove that cache entry in Actions and retry; the setup does not use unverified assets.

Use your requested authoring model or the verified organization default in the [GitHub cloud model picker](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/changing-the-ai-model). If neither is set, choose an available general-purpose model with image input rather than a coding specialist. When a picker isn't available, GitHub uses Auto; it cannot guarantee a named model. This model directs the video, not the narration. Off a Copilot cloud worker, confirm the chosen narration route separately. Have the repository operator stage the agreed design skill (for example, Impeccable for critique or Frontend Design for HTML scenes) as a reviewed, revision-pinned copy before the worker starts. Verify the worker can load it; a link in the brief doesn't install it.

To prepare a worker in advance, or if the worker's own setup fails, give its owner these steps in order, omitting any already satisfied:

1. Verify the runner's writable workspace and encoder. The standard route needs FFmpeg/ffprobe with libass, H.264/AAC and a font that covers the captions. A verified native encoder is also valid.
2. For **local Kokoro**, stage 64-bit Python 3.13, the hash-locked runtime, and the two checksum-verified model/voice-bank files using the [local setup recipe](../examples/voices/README.md) in an approved runner image or [Copilot setup workflow](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/customize-the-agent-environment). Don't install Azure CLI, the Speech SDK, or other remote voice tools for this route. For **remote Foundry**, configure the worker's own authorized Entra identity or connector and verify the exact supported speech resource; never copy laptop credentials to the worker.
3. Re-run the same job after setup. For Copilot cloud YOLO on the local route, the video request authorizes a local five-second speech-and-render proof before the requested full take. Otherwise, use only a separately authorized proof for the selected narration route. Request downloadable video and caption artifacts; do not publish private inputs or outputs to a public repository.

| Narration route | Setup and verification |
| --- | --- |
| Local Kokoro | Requires a compatible runtime, model, and shared voice bank. The agent reports missing components and hands any approved setup to the operator. The five-second proof tests synthesis and encoding. See the [local setup and model checksums](../examples/voices/README.md). |
| Azure OpenAI speech | Verifies the intended Entra context or explicit key-auth configuration, and checks the selected account and deployment. Read-only discovery is not proof of inference. See the [Foundry setup guide](../providers/foundry.md). |
| Azure Speech | Checks Speech SDK/connector, existing endpoint, role, resource region and exact model/voice. A playground or an OpenAI deployment listing does not prove programmatic speech export. |
| Existing recording or host speech | Supply a permitted audio file or use a tool that exports speech. Chat read-aloud alone isn't renderable audio. |

`/make-video voices` browses the selected provider. Use `voices more` for its wider catalog or `voices Heart` for a named voice. The [voice guide](../.github/skills/make-video/references/voice.md) includes six Azure Speech Dragon HD examples; those IDs aren't interchangeable with `gpt-4o-mini-tts` voices. A preview is not proof of installation or availability.

English is the tested default. Requesting multiple video languages means separate narrated versions with matching captions; translated subtitles alone don't need another speech model. For other spoken languages, verify a sample on the chosen route before production. See the [language check and design skills](../.github/skills/make-video/references/readiness.md).

## Foundry onboarding from an Azure account

Say **"Use Make Video onboarding with Microsoft Foundry. Tell me what setup is needed."** An Azure account alone is not a ready narration service.

With Entra, confirm the intended identity, tenant, subscription and resource before the agent lists models or sends content. It must not reuse another user's cached account or project defaults on a shared machine. A cloud runner needs its own approved identity or connector at the right scope. If you explicitly choose API-key authentication for Azure OpenAI speech, confirm the exact trusted endpoint, deployment, model and credential environment variable instead; that route does not require an Entra session and is never an automatic fallback. See [Foundry visuals](../.github/skills/make-video/references/readiness.md#choose-foundry-for-visual-assets) if you also want to generate shots remotely. A selectable image or video model does not replace a verified final assembler, encoder or artifact host.

For provider setup alone, use **`/make-video foundry`** or **"Set up Foundry for narration."** The video agent presents the separate operator handoff and returns to the checkpoint after setup; onboarding adds workspace readiness and a separately authorized proof.

When you choose **Azure Speech** for local execution (for example, MAI-Voice or Dragon HD), onboarding walks you through [sign-in and Speech resource selection](../.github/skills/make-video/references/readiness.md#set-up-azure-narration-from-this-computer) even without a video waiting. Confirm the approved caller, tenant and subscription, then the exact Speech resource, endpoint and voice. If a prerequisite is missing, onboarding gives the next operator action and resumes from that checkpoint after you complete it. Setup confirmation does not authorize a greeting or full narration.

Onboarding helps the operator set up a missing **Azure OpenAI speech** deployment: it looks for an approved compatible deployment first, guides the operator to deploy the selected model on an approved Entra-only account when possible, and prepares the account setup only if needed. The video agent does not create resources, deploy models or assign roles. The caller needs `Cognitive Services OpenAI User` at the account, while provisioning needs resource-management permission. Signing into Azure or GitHub does not grant either role.

The bundled `scripts/foundry.py` inside the installed skill provides `doctor` (tool and current CLI-session checks), `check` (read-only account/deployment inspection), and `synthesize` (an explicitly approved text-to-WAV call). It never installs software, logs in, provisions resources, assigns roles, or prints keys; it uses an API key only with `--auth key`. Read the [helper examples](../providers/foundry.md#cross-platform-helper) before running it. A successful preflight is not a successful speech or video proof.

## Reuse choices

Use `/make-video onboarding save defaults: Foundry narration, choose the voice per article` to save a preference. `onboarding show defaults` displays preferences; `onboarding clear defaults` removes them without changing delivered videos. Explicit directions for a video override defaults without rewriting them. On a Copilot cloud worker, new videos use saved speech settings only for an onboarded Entra route with a verified Azure login; otherwise they narrate locally. A provider preference isn't permission to send a script or incur charges. Without private persistent storage, preferences apply only to the current chat.

## Optional design skills

During [onboarding](../.github/skills/make-video/references/readiness.md#choose-an-optional-design-skill), choose **Impeccable** for visual critique, **Frontend Design** for new HTML scenes, or **Neither**. Choose **Save for this workspace** to reuse the choice. Choosing a skill does not install it. These are separate projects with their own licenses; they do not render, narrate or replace reviewing the finished cut.

| Skill | Use it for | Install |
| --- | --- | --- |
| [Impeccable](https://github.com/pbakaus/impeccable) | Critiquing and polishing frames: hierarchy, readability, contrast, and generic or cluttered layouts | `npx impeccable install` detects your agents and asks for project or global scope. In Claude Code, use `/plugin marketplace add pbakaus/impeccable`, then install it from `/plugin`. |
| [Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) | Distinctive, intentional direction for new HTML-based scenes and type | `npx skills add anthropics/skills --skill frontend-design`. In Claude Code, use `/plugin marketplace add anthropics/skills`, then install `example-skills`. |

Review third-party skills before installing them, and use one manager per copy. For a Copilot cloud worker, agree on the design skill during onboarding and have the repository operator stage a reviewed, revision-pinned copy in the task repository before the worker starts; a link in the brief doesn't install it. See [design help during onboarding](../.github/skills/make-video/references/readiness.md).
