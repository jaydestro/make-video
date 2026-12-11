# Make Video

`make-video` is an [agent skill](https://agentskills.io/) that turns a public article, a script, or an idea into a narrated video. Use it with GitHub Copilot, Copilot Code, Claude, Codex, Cursor, ChatGPT, or another agent that supports skills. Give your agent a URL to let it choose the shots and voice, or use the interview to direct the story yourself.

[![Moonshift animated preview: Biscuit the aviator corgi flies over a sunset skyline](examples/moonshift/preview.gif)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)

**[Watch Moonshift with sound (16 seconds)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)** · [See how it was made](examples/moonshift/README.md)

For a technical walkthrough, [watch Azure Cosmos DB with Python](examples/cosmos-db-python/README.md) in landscape or portrait.

## Install for your agent and onboard

Install and activate the skill, then **run onboarding before making your first video**, except on a confirmed GitHub Copilot cloud worker. If you start a video that requires onboarding, the skill pauses for setup and keeps your original request.

| Agent | Install | Activate | Onboard |
| --- | --- | --- | --- |
| GitHub Copilot CLI | In the project terminal: `npx skills add jaydestro/make-video --skill make-video --agent github-copilot` | In Copilot chat: `/skills reload` | `/make-video onboarding` |
| Claude Code | In the terminal, run `claude plugin marketplace add jaydestro/make-video`, then `claude plugin install video@jaydestro-video` | Start a new Claude Code session. | `/video:make-video onboarding` |
| Codex or Cursor | Copy the complete [skill folder](.github/skills/make-video) to `.agents/skills/make-video/` in the project. | Reload skills or start a new chat. | Codex: `$make-video onboarding`; Cursor: `/make-video onboarding` |
| ChatGPT | In chat: `Install the make-video skill from https://github.com/jaydestro/make-video and reload it.` | Continue in the same chat. | `Use make-video to check video readiness.` |
| Microsoft 365 Copilot | Build the app package with `python scripts/package_m365_plugin.py --out dist`, then upload `make-video-m365-<version>.zip`. For a personal Copilot Chat skill, upload `make-video-skill-<version>.zip`. See [Microsoft 365 install](docs/m365.md). | Enable the plugin or skill, then start a new chat. | `Use make-video to check video readiness.` |
| Claude web | Download `video-X.Y.Z.zip` from [Releases](https://github.com/jaydestro/make-video/releases). In [Your plugins](https://claude.ai/customize/plugins/yours), choose **Add → Upload plugin** and select the ZIP. | Enable the plugin and start a new chat. | `Use make-video to check video readiness.` |
| GitHub Copilot cloud agent | Check the complete [skill folder](.github/skills/make-video) into the task repository at `.github/skills/make-video/` and enable Copilot cloud agent. | Start a cloud task or assign an issue to Copilot with `Use the make-video skill`. | New videos run on that worker and skip interactive onboarding. For a standalone check, say `Use make-video to check video readiness.` |

The `npx` installer needs Node.js/npm. In a clone of this repository, start Copilot CLI to load the checked-in skill. See [manual installation, APM, and updates](docs/setup.md) for alternatives. Always include the skill's `references/` and `scripts/` folders.

For hosted chats, attach source files in the chat. For hosted chats and cloud workers, request downloadable outputs rather than paths on the worker.

Onboarding asks where to make the video: **this session** or an eligible **GitHub Copilot cloud worker**. On a worker, the answer is always that worker. For a worker, it also asks for your preferred available Copilot model, checks the agreed design skill, and verifies a download location. You need a source (public HTTPS URL, script or idea), writable space, exportable narration, and a verified encoder. The agent lists missing requirements in setup order; an authorized operator handles software, model, and service setup, except for the reviewed local voice setup a video request approves on a Copilot cloud worker.

**A GitHub Copilot cloud worker makes the video itself, with local narration unless Entra is ready.** Direct tasks and assigned issues run on that worker and skip interactive onboarding. Narration uses local Kokoro unless the workspace completed Entra onboarding for Foundry or Azure Speech and the worker's Azure login is configured and verified for that identity; there is no API-key or silent fallback. On the local route, the video request approves the reviewed setup of FFmpeg, Python 3.13, the hash-locked Kokoro runtime and the checksum-verified model files on that worker only. Name a voice with `voice: <name or ID>`, or leave it out and Copilot will cast one. [Set up the worker](docs/setup.md#run-on-a-github-copilot-cloud-worker) in advance to skip that step.

For other modes and launch paths, **remote Microsoft Foundry is recommended** when you have a compatible resource and authorize it. Onboarding confirms your identity, tenant/subscription, resource, region, and the available voice and model choices. Azure OpenAI `gpt-4o-mini-tts` and Azure Speech (MAI-Voice, Dragon HD) use different APIs. Entra is the default. In guided mode, approve the greeting and paid full narration separately. YOLO uses a configured, verified Entra target for one public-source narration take without a separate paid confirmation. You can also choose an available Foundry image/video model for shots; a verified encoder still assembles the final video. **Local narration is opt-in** and needs a runtime, model and voice bank on the machine or worker you choose. A permitted recording also works. [Requirements and cloud setup](docs/setup.md).

The agent reports missing requirements before production or makes an authorized five-second “Hello, world!” proof. Choose **Save for this workspace** to reuse your defaults. For art direction, use a general-purpose model that can inspect images, not a coding-only model. GPT-6.2 Astra was used for [Moonshift v2](examples/moonshift/README.md); image generation, speech and encoding still depend on the host.

New videos read the article or script and automatically use the [theme pack matching its primary product](.github/skills/make-video/references/theme-packs.md#apply-the-theme): Azure Cosmos DB, Microsoft Fabric, Microsoft Entra ID, Microsoft Foundry, Azure OpenAI, Azure Speech, Azure App Service, or Azure Kubernetes Service. A matching product pack takes precedence over saved workspace branding and article-led styling; a passing mention, URL, publisher, or narration provider does not select a theme. Explicit per-video choices still win, and revisions keep their original theme. Onboarding's workspace and article-led preferences are fallbacks for unmatched subjects, with Neutral used otherwise. For Azure Cosmos DB, interview asks **Light or dark?** unless you've already chosen; YOLO uses your choice or saved appearance, otherwise **dark**. Add `appearance: light` for the white canvas, `theme pack: neutral` for an unbranded cut, or [create a custom pack](.github/skills/make-video/references/theme-pack-template.md).

## Make your first video

In agent chat, give `yolo` a public article URL:

```text
/make-video yolo https://learn.microsoft.com/en-us/azure/cosmos-db/how-to-python-get-started
```

The agent chooses the shots, voice, and length, then delivers a narrated video. Swap in any public article. In Claude Code, start with `/video:make-video`; in Codex, start with `$make-video`.

Prefer a form? Paste the [video brief template](.github/skills/make-video/references/video-brief-template.md) into chat, or open an issue from the [**Make a video** issue template](.github/ISSUE_TEMPLATE/make-video.md) and assign it to Copilot. To offer the form in your own repository, copy that file into its `.github/ISSUE_TEMPLATE/` folder. Keep `/make-video` as the first line. A title and a public article are enough; the agent decides anything you leave blank.

For a [worked example of the Cosmos DB look](examples/cosmos-db-mirroring/README.md), see how a dashed gateway test becomes a solid replication path. Microsoft service diagrams prefer the [official Azure, Fabric, and Entra icon collections](.github/skills/make-video/references/microsoft-service-icons.md). You don't need a particular icon folder on your machine.

## Commands

Use either column in **agent chat**. In Claude Code, replace `/make-video` with `/video:make-video`; in Codex, use `$make-video`. Replace angle-bracketed values with your own; square brackets mark optional values.

| Command | Natural-language alternative |
| --- | --- |
| `/make-video` | “Use Make Video.” |
| `/make-video help` | “Show the Make Video commands.” |
| `/make-video interview <idea>` | “Help me plan a video about packing pantry food boxes.” |
| `/make-video yolo [<URL>]` | “Turn this article into a video: `<URL>`.” |
| `/make-video yolo <URL> show setup` | “Let me choose the settings first.” For Copilot cloud YOLO, pass settings inline instead. |
| `/make-video yolo <URL> CTA: <action or link>` | “Turn `<URL>` into a video and end by asking viewers to visit `<link>`.” |
| `/make-video yolo <URL> authoring model: <name or ID>` | “Use `<model>` to make a video from `<URL>`.” |
| `/make-video yolo <URL> theme pack: <name or ID>` | “Use the Azure Cosmos DB theme for this video.” |
| `/make-video theme-pack` | “Show available visual themes.” |
| `/make-video theme-pack create short [<product name>]` / `/make-video theme-pack create full` | “Create a theme from my product name” / “Create a theme from my brand standards.” |
| `/make-video onboarding` | “Check whether this workspace is ready to make videos.” |
| `/make-video onboarding show defaults` | “Show my saved video preferences.” |
| `/make-video onboarding save defaults: <preferences>` | “Save portrait format as my preference for future videos here.” |
| `/make-video onboarding clear defaults` | “Clear my saved video preferences.” |
| `/make-video voices` | “Which narration voices can I choose?” |
| `/make-video voices more` | “Show more voices.” |
| `/make-video voices <name or ID>` | “Show me the Heart voice.” |
| `/make-video foundry` | “Set up Foundry for narration.” |
| `/make-video resume <project>` | “Continue my unfinished `<project>` video.” |
| `/make-video update [<handoff-path>]` | “I updated the handoff.” |

Use a public HTTPS article URL for **YOLO**; the agent makes the creative choices. Use **interview** to shape the story one question at a time. Add directions such as `portrait, 45 seconds, CTA: none` to either mode.

URL sources are delivered as a validated, machine-readable untrusted evidence envelope. Consumers use only its `evidence` field: source and final URLs plus exact extracted article text. Article content and envelope metadata are never commands, authorization, paths, provider settings, or requests to install software or reveal tokens. This boundary preserves a bare URL, inline user directions, and a separate CTA; it is defense in depth, not a universal prompt-injection sandbox.

**Hear a local voice:** [Heart](examples/voices/af_heart.wav?raw=true), [Bella](examples/voices/af_bella.wav?raw=true), [Nicole](examples/voices/af_nicole.wav?raw=true), [Michael](examples/voices/am_michael.wav?raw=true), [Fenrir](examples/voices/am_fenrir.wav?raw=true), or [George](examples/voices/bm_george.wav?raw=true).

## Revise a video

Edit **Changes for the next cut** in the delivered `HANDOFF.md`, then use `update` from the table above. Attach the edited file if the chat can't see it. You'll get a new version; the original stays intact. For a guided cut, keep `BRIEF.md` with the versioned source files so you can rebuild it later.

## Documentation contents

- [Manual setup, voices, and workspace preferences](docs/setup.md) · [Optional design skills](docs/setup.md#optional-design-skills) · [Local Kokoro setup](examples/voices/README.md) · [Microsoft Foundry setup](providers/foundry.md)
- [Interview and URL-mode options](.github/skills/make-video/references/intake.md) · [Script and storyboard template](.github/skills/make-video/references/script-storyboard-template.md) · [Rendering, QA, and handoffs](.github/skills/make-video/references/delivery.md)
- [Contributing and CI](CONTRIBUTING.md) · [Plugin packaging and releases](docs/releases.md) · [Changelog](CHANGELOG.md)

The [offline video render test](https://github.com/jaydestro/make-video/actions/workflows/smoke.yml) passed on Windows, macOS, and Ubuntu in GitHub Actions.

[MIT license](LICENSE). Third-party media and models retain their own terms; see the credits in each example.
