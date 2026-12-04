# Make Video

Turn a public article, a script, or an idea into a narrated video. Give your agent a URL to let it choose the shots and voice, or use the interview to direct the story yourself.

[![Moonshift animated preview: Biscuit the aviator corgi flies over a sunset skyline](examples/moonshift/preview.gif)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)

**[Watch Moonshift with sound (16 seconds)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)** · [See how it was made](examples/moonshift/README.md)

For a technical walkthrough, [watch Azure Cosmos DB with Python](examples/cosmos-db-python/README.md) in landscape or portrait.

## Install for your agent

| Tested agent | How the skill was installed |
| --- | --- |
| [GitHub Copilot CLI](#on-my-computer) | Started `copilot` in a clone of this repository; it loaded the checked-in skill. |
| [ChatGPT](#in-a-hosted-chat) | Asked ChatGPT to install the skill from the repository URL and reload it. |
| [Claude Code](#on-my-computer) | Added this repository as a plugin marketplace and installed `video@jaydestro-video`. |
| [GitHub Copilot cloud agent](#on-a-github-copilot-cloud-worker) | Used the skill checked into the task repository at `.github/skills/make-video/`. |

Already installed? On your computer, start with [first-time setup](#first-time-setup). If you're already set up, [make your first video](#make-your-first-video).

## On my computer

**1. Install for your agent.** For **GitHub Copilot CLI**, run **one** installer from your project root, then type `/skills reload` in Copilot chat. If you're already in a clone of this repository, just start `copilot`.

| Installer | Install | Update |
| --- | --- | --- |
| [Skills CLI](https://github.com/vercel-labs/skills) | `npx skills add jaydestro/make-video --skill make-video --agent github-copilot` | `npx skills update make-video` |
| [Microsoft APM](https://github.com/microsoft/apm) | `apm install jaydestro/make-video/.github/skills/make-video --target copilot` | `apm update --target copilot` |

**Claude Code:** Register the marketplace and install the plugin in your terminal:

```sh
claude plugin marketplace add jaydestro/make-video
claude plugin install video@jaydestro-video
```

### First-time setup

**2. Check that your computer can make a narrated video.** Open your agent in the project folder. In **agent chat**, say “Use Make Video to check whether this computer is ready to make a narrated video.” Or type the command for your agent:

| GitHub Copilot CLI | Claude Code (new session after install) |
| --- | --- |
| `/make-video onboarding` | `/video:make-video onboarding` |

The agent checks what's already installed, then asks where the voice should come from. Choose **local** to generate speech on this computer, **Microsoft Foundry** to use a billed remote voice, or **skip** to decide later. It asks before downloading missing tools or using paid speech. Choose **Save for this workspace** to reuse your preferences or **Use this time only** to leave them unsaved.

If you set up narration, the agent makes a five-second “Hello, world!” video or tells you what's missing. This is a setup check, not your first project. If you skip voice setup, there's no test video. [Technical onboarding details](docs/setup.md#what-onboarding-checks).

**3. [Make your first video](#make-your-first-video).** In Claude Code, use `/video:make-video` instead of `/make-video`.

## In a hosted chat

**ChatGPT:** Start a chat and say: `Install the make-video skill from https://github.com/jaydestro/make-video and reload it.` Then say `Use make-video in YOLO mode with this public article: <URL>. Return the video as a download.`

**Claude on the web:** Download `video-X.Y.Z.zip` from [GitHub Releases](https://github.com/jaydestro/make-video/releases). In [Your plugins](https://claude.ai/customize/plugins/yours), choose **Add → Upload plugin**, select the ZIP, enable it, and start a fresh chat.

Attach any photos, clips, or recordings directly in the chat.

## On a GitHub Copilot cloud worker

In a repository with the [skill folder](.github/skills/make-video) checked in and Copilot cloud agent enabled, create an issue, paste a task like this, and assign it to **Copilot**:

```text
Use the make-video skill in YOLO mode with this public article: <URL>.
Make a portrait video. Return a downloadable ZIP with the MP4, captions,
thumbnail, and editable handoff. Put the download link in the task PR.
```

Replace `<URL>` with the article link. When Copilot finishes, open its pull request and download the ZIP.

## Make your first video

Once the skill is loaded, you can ask in plain language. Say “Use the Make Video skill” or type `/make-video` to choose **Full interview** or **YOLO**. To start directly, try either column below. Replace `<URL>` with a public HTTPS article link.

| Say it in chat | Or use the command |
| --- | --- |
| “Turn this article into a narrated video: `<URL>`. Pick the shots and voice for me.” | `/make-video yolo <URL>` |
| “Interview me about a video for new pantry volunteers. I want to show them how to pack a food box.” | `/make-video interview Show new pantry volunteers how to pack a food box.` |
| “Which voices can I choose for the narration?” | `/make-video voices` |
| “Show me the Make Video commands.” | `/make-video help` |

For **YOLO**, a public HTTPS URL is enough. Add `portrait, 45 seconds, CTA: none` to override the defaults for one cut. For **interview**, a paragraph is enough: the agent asks one question at a time and shows the script, storyboard, and preview before the final render. Attach files in a hosted chat or use the local folder the agent gives you.

**Hear a local voice:** [Heart](examples/voices/af_heart.wav?raw=true), [Bella](examples/voices/af_bella.wav?raw=true), [Nicole](examples/voices/af_nicole.wav?raw=true), [Michael](examples/voices/am_michael.wav?raw=true), [Fenrir](examples/voices/am_fenrir.wav?raw=true), or [George](examples/voices/bm_george.wav?raw=true). Listening doesn't install a model.

## Revise a video

Open the MP4 in the delivery message. To request a change, edit **Changes for the next cut** in `HANDOFF.md`, save it, and say **“I updated the handoff”** or type `/make-video update`. Attach the edited file if the chat can't see it. You'll get a new version; the original stays intact. For a guided cut, keep `BRIEF.md` with the versioned source files so you can rebuild it later.

## Documentation contents

- [Manual setup, voices, and workspace preferences](docs/setup.md) · [Local Kokoro setup](examples/voices/README.md) · [Microsoft Foundry setup](providers/foundry.md)
- [Interview and URL-mode options](.github/skills/make-video/references/intake.md) · [Script and storyboard template](.github/skills/make-video/references/script-storyboard-template.md) · [Rendering, QA, and handoffs](.github/skills/make-video/references/delivery.md)
- [Contributing and CI](CONTRIBUTING.md) · [Plugin packaging and releases](docs/releases.md) · [Changelog](CHANGELOG.md)

The [offline video render test](https://github.com/jaydestro/make-video/actions/workflows/smoke.yml) passed on Windows, macOS, and Ubuntu in GitHub Actions.

[MIT license](LICENSE). Third-party media and models retain their own terms; see the credits in each example.
