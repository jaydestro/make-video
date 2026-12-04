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

Once the skill is loaded, say **“Turn this article into a narrated video: `<URL>`. Pick the shots and voice for me.”** Or use `/make-video yolo <URL>`. Replace `<URL>` with a public HTTPS article link.

For **YOLO**, a URL is enough. Add `portrait, 45 seconds, CTA: none` to override the defaults for one cut. For **interview**, describe the idea in a paragraph: the agent asks one question at a time and shows the script, storyboard, and preview before the final render. Attach files in a hosted chat or use the local folder the agent gives you.

**Hear a local voice:** [Heart](examples/voices/af_heart.wav?raw=true), [Bella](examples/voices/af_bella.wav?raw=true), [Nicole](examples/voices/af_nicole.wav?raw=true), [Michael](examples/voices/am_michael.wav?raw=true), [Fenrir](examples/voices/am_fenrir.wav?raw=true), or [George](examples/voices/bm_george.wav?raw=true).

## Commands and natural-language alternatives

Use either column in **agent chat** after loading the skill. In Claude Code, replace `/make-video` with `/video:make-video`. The words in angle brackets are values you supply.

| Command or keyword | Natural-language alternative |
| --- | --- |
| `/make-video` | “Use the Make Video skill.” Opens the Full interview / YOLO chooser. |
| `/make-video help` | “Show me all the Make Video commands.” |
| `/make-video interview <idea>` | “Interview me about a video for new pantry volunteers. I want to show them how to pack a food box.” |
| `/make-video yolo` | “Let's make a video from an article. Ask me for the URL.” |
| `/make-video yolo <URL>` | “Turn this article into a narrated video: `<URL>`. Choose the shots and voice.” |
| `/make-video <URL>` | “Make a video from this URL: `<URL>`.” A bare public HTTPS URL also starts YOLO. |
| `/make-video yolo <URL> show setup` | “Make a video from `<URL>`, but let me choose the settings first.” |
| `/make-video yolo <URL> CTA: <action or link>` | “Turn `<URL>` into a video and end by asking viewers to `<action>`.” |
| `/make-video onboarding` | “Check whether this workspace is ready to make narrated videos.” |
| `/make-video onboarding show defaults` | “Show my saved Make Video preferences for this workspace.” |
| `/make-video onboarding save defaults: <preferences>` | “Save Foundry narration and portrait format as my preferences for future videos here.” |
| `/make-video onboarding clear defaults` | “Clear my saved Make Video preferences for this workspace.” |
| `/make-video voices` | “Which narration voices can I choose from?” |
| `/make-video voices more` | “Show me more voices for my selected narration provider.” |
| `/make-video voices <name or ID>` | “Show me the Heart voice.” |
| `Set up Foundry for narration` | “Configure Microsoft Foundry as my narration provider.” |
| `/make-video resume <project>` | “Continue my unfinished `<project>` video.” |
| `/make-video update [path to HANDOFF.md]` | “I updated the handoff.” Or: “Revise the video using this edited handoff: `<path>`.” |

For Foundry, setup approval and permission to send narration are separate decisions. Browsing voices or changing saved preferences leaves existing videos unchanged.

## Revise a video

Open the MP4 in the delivery message. To request a change, edit **Changes for the next cut** in `HANDOFF.md`, save it, and say **“I updated the handoff”** or type `/make-video update`. Attach the edited file if the chat can't see it. You'll get a new version; the original stays intact. For a guided cut, keep `BRIEF.md` with the versioned source files so you can rebuild it later.

## Documentation contents

- [Manual setup, voices, and workspace preferences](docs/setup.md) · [Local Kokoro setup](examples/voices/README.md) · [Microsoft Foundry setup](providers/foundry.md)
- [Interview and URL-mode options](.github/skills/make-video/references/intake.md) · [Script and storyboard template](.github/skills/make-video/references/script-storyboard-template.md) · [Rendering, QA, and handoffs](.github/skills/make-video/references/delivery.md)
- [Contributing and CI](CONTRIBUTING.md) · [Plugin packaging and releases](docs/releases.md) · [Changelog](CHANGELOG.md)

The [offline video render test](https://github.com/jaydestro/make-video/actions/workflows/smoke.yml) passed on Windows, macOS, and Ubuntu in GitHub Actions.

[MIT license](LICENSE). Third-party media and models retain their own terms; see the credits in each example.
