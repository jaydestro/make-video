# Make Video

Turn a public article, a script, or an idea into a narrated video. Give your agent a URL to let it choose the shots and voice, or use the interview to direct the story yourself.

[![Moonshift animated preview: Biscuit the aviator corgi flies over a sunset skyline](examples/moonshift/preview.gif)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)

**[Watch Moonshift with sound (16 seconds)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)** · [See how it was made](examples/moonshift/README.md)

For a technical walkthrough, [watch Azure Cosmos DB with Python](examples/cosmos-db-python/README.md) in landscape or portrait.

## Install for your agent

Choose one row for your agent, then run [first-time setup](#first-time-setup). Already set up? [Make your first video](#make-your-first-video).

| Agent | Install | Activate |
| --- | --- | --- |
| GitHub Copilot CLI | In the project terminal: `npx skills add jaydestro/make-video --skill make-video --agent github-copilot` | In Copilot chat: `/skills reload` |
| Claude Code | In the terminal, run `claude plugin marketplace add jaydestro/make-video`, then `claude plugin install video@jaydestro-video` | Start a new Claude Code session. |
| Codex or Cursor | Copy the complete [skill folder](.github/skills/make-video) to `.agents/skills/make-video/` in the project. | Reload skills or start a new chat. |
| ChatGPT | In chat: `Install the make-video skill from https://github.com/jaydestro/make-video and reload it.` | Continue in the same chat. |
| Claude web | Download `video-X.Y.Z.zip` from [Releases](https://github.com/jaydestro/make-video/releases). In [Your plugins](https://claude.ai/customize/plugins/yours), choose **Add → Upload plugin** and select the ZIP. | Enable the plugin and start a new chat. |
| GitHub Copilot cloud agent | Check the complete [skill folder](.github/skills/make-video) into the task repository at `.github/skills/make-video/` and enable Copilot cloud agent. | Assign an issue to Copilot whose task says `Use the make-video skill`. |

The `npx` installer needs Node.js/npm. In a clone of this repository, start Copilot CLI to load the checked-in skill. See [manual installation, APM, and updates](docs/setup.md) for alternatives. Always include the skill's `references/` and `scripts/` folders.

For hosted chats, attach source files in the chat. For hosted chats and cloud workers, request downloadable outputs rather than paths on the worker.

## First-time setup

Open the agent in the project folder or hosted session where the work will run. In **agent chat**, say **“Use Make Video to check whether this workspace is ready to make a narrated video.”** Or use `/make-video onboarding` (`/video:make-video onboarding` in Claude Code).

The agent checks what's installed and asks where narration should come from: **local** speech generation, **Microsoft Foundry** billed remote speech, or **skip** to decide later. It asks before installing missing tools or using paid speech. Choose **Save for this workspace** to reuse preferences or **Use this time only** to leave them unsaved.

**For the Foundry CLI route:** install [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli), run `az login`, and complete Microsoft Entra sign-in in the environment running narration. You need an Azure subscription; the bundled helper also needs Python 3.10+. Onboarding checks access and helps create a speech deployment with approval. [Full requirements](docs/setup.md#requirements-by-route) · [Foundry setup](providers/foundry.md#install-and-sign-in).

With narration authorized, the agent makes a five-second “Hello, world!” proof or reports what's missing. Hosted onboarding checks the hosted environment.

## Make your first video

Use either column in **agent chat**. Prefix keywords with `/make-video` (`/video:make-video` in Claude Code). For example: `/make-video yolo <URL>`. Replace angle-bracketed values with your own; square brackets mark optional values.

| Keyword | Natural-language alternative |
| --- | --- |
| *(none)* | “Use Make Video.” |
| `help` | “Show the Make Video commands.” |
| `interview <idea>` | “Help me plan a video about packing pantry food boxes.” |
| `yolo [<URL>]` or just `<URL>` | “Turn this article into a video: `<URL>`.” |
| `show setup` *(after the URL)* | “Let me choose the video settings first.” |
| `CTA: <action or link>` *(after the URL)* | “End by asking viewers to visit `<link>`.” |
| `onboarding` | “Check whether this workspace is ready to make videos.” |
| `onboarding show defaults` | “Show my saved video preferences.” |
| `onboarding save defaults: <preferences>` | “Save portrait format as my preference for future videos here.” |
| `onboarding clear defaults` | “Clear my saved video preferences.” |
| `voices` | “Which narration voices can I choose?” |
| `voices more` | “Show more voices.” |
| `voices <name or ID>` | “Show me the Heart voice.” |
| `foundry` | “Set up Foundry for narration.” |
| `resume <project>` | “Continue my unfinished `<project>` video.” |
| `update [<handoff-path>]` | “I updated the handoff.” |

Use a public HTTPS article URL for **YOLO**; the agent makes the creative choices. Use **interview** to shape the story one question at a time. Add directions such as `portrait, 45 seconds, CTA: none` to either mode.

**Hear a local voice:** [Heart](examples/voices/af_heart.wav?raw=true), [Bella](examples/voices/af_bella.wav?raw=true), [Nicole](examples/voices/af_nicole.wav?raw=true), [Michael](examples/voices/am_michael.wav?raw=true), [Fenrir](examples/voices/am_fenrir.wav?raw=true), or [George](examples/voices/bm_george.wav?raw=true).

## Revise a video

Edit **Changes for the next cut** in the delivered `HANDOFF.md`, then use `update` from the table above. Attach the edited file if the chat can't see it. You'll get a new version; the original stays intact. For a guided cut, keep `BRIEF.md` with the versioned source files so you can rebuild it later.

## Documentation contents

- [Manual setup, voices, and workspace preferences](docs/setup.md) · [Local Kokoro setup](examples/voices/README.md) · [Microsoft Foundry setup](providers/foundry.md)
- [Interview and URL-mode options](.github/skills/make-video/references/intake.md) · [Script and storyboard template](.github/skills/make-video/references/script-storyboard-template.md) · [Rendering, QA, and handoffs](.github/skills/make-video/references/delivery.md)
- [Contributing and CI](CONTRIBUTING.md) · [Plugin packaging and releases](docs/releases.md) · [Changelog](CHANGELOG.md)

The [offline video render test](https://github.com/jaydestro/make-video/actions/workflows/smoke.yml) passed on Windows, macOS, and Ubuntu in GitHub Actions.

[MIT license](LICENSE). Third-party media and models retain their own terms; see the credits in each example.
