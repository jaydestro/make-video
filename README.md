# Make Video

Turn a public article, script, or idea into a narrated video. Give the agent a URL to let it choose the shots and voice, or use the interview to direct the video yourself. [Watch a 16-second example: Moonshift](examples/moonshift/v2/landscape/burned/video.mp4?raw=true).

## 1. Install the skill

**Already have a workspace?** Run **one** of these installers from that project's root. The repository is public: you don't need a GitHub account or collaborator access to install or update the skill. Both commands install it for GitHub Copilot in the current project; don't use both managers for the same copy.

| Manager | Install | Update |
| --- | --- | --- |
| [Skills CLI](https://github.com/vercel-labs/skills) (requires Node.js and npx) | `npx skills add jaydestro/make-video --skill make-video --agent github-copilot` | `npx skills update make-video` |
| [Microsoft APM](https://github.com/microsoft/apm) (requires the `apm` CLI) | `apm install jaydestro/make-video/.github/skills/make-video --target copilot` | `apm update --target copilot` |

Skills CLI records the source in `skills-lock.json`. APM creates or updates `apm.yml` and `apm.lock.yaml`; its update command reviews **all** dependencies in that project before applying changes. In an open Copilot CLI session, run `/skills reload` after installing or updating. These commands install the skill instructions, not the voice models or encoder.

**Working in this repository instead?** No installer is needed. Clone it and start Copilot:

```sh
git clone https://github.com/jaydestro/make-video.git
cd make-video
copilot
```

**Prefer a manual install?** Copy the [make-video folder](.github/skills/make-video) into `.github/skills/` for Copilot, `.claude/skills/` for Claude Code, or `.agents/skills/` for Codex or Cursor. Reload skills or start a new chat. Update a manual copy by replacing the whole folder.

**Using a hosted chat without a skill picker?** Provide the [whole skill folder](.github/skills/make-video), including `references/`, and say `Follow this skill to make a narrated video.` The session needs exportable speech, a renderer, and a way to return files to deliver an MP4. A text-only session can still prepare a script and storyboard.

## 2. Check narration and rendering

Type `/make-video prereqs` **in agent chat**, not in your terminal. It checks the current host, offers usable speech routes, and can render a five-second narrated proof. The standard renderer uses FFmpeg with libass, H.264 and AAC, plus ffprobe and a font covering your caption language.

| Narration | What you need |
| --- | --- |
| **Local** | No Azure account or per-request fee. For Kokoro, install the runtime, model and voice bank on the rendering machine. See the [local setup guide](voices/README.md). |
| **Microsoft Foundry** | An Azure subscription, a supported TTS deployment (normally `gpt-4o-mini-tts`), and a caller with Microsoft Entra inference access. See the [keyless setup guide](providers/foundry.md), or ask `/make-video Set up Foundry for narration`. Provisioning and billed synthesis require permission. |
| **Other available audio** | Use a permitted narration recording or an authorized host speech tool that can export audio. Chat read-aloud alone is not enough. |

Try `/make-video voices` to hear the prerecorded gallery: [Heart](voices/af_heart.wav?raw=true), [Bella](voices/af_bella.wav?raw=true), [Nicole](voices/af_nicole.wav?raw=true), [Michael](voices/am_michael.wav?raw=true), [Fenrir](voices/am_fenrir.wav?raw=true), or [George](voices/bm_george.wav?raw=true). `voices Heart` looks up one voice; `voices more` explores other options. Listening does not install a model.

## 3. Make your first video

Paste this into agent chat, substituting your public article URL:

```text
/make-video yolo https://www.seriouseats.com/new-york-style-pizza
```

YOLO starts without asking for setup. Add options after the URL to override individual defaults, or add `show setup` if you want to choose first. The agent follows the article's subject and language. Unless you saved different preferences, it targets 90–120 seconds and makes both landscape and portrait versions, each with a captioned MP4 and a clean MP4. Each video has an SRT, WebVTT, and JPEG thumbnail beside it. The delivery also includes the full transcript and poster/embed alt text. The storyboard preview, accuracy notes and detailed QA report stay in the versioned work folder.

| If you want to… | Type in chat |
| --- | --- |
| Direct the story, look, or voice | `/make-video interview` — get a recommended [video template](.github/skills/make-video/references/intake.md#interview-templates), choose another, or say “choose the rest.” You can also start with a type: `/make-video interview: how-to walkthrough`. |
| Change just this cut | Add `portrait, 45 seconds, CTA: none` after the URL. |
| Remember a choice for new videos in this workspace | `/make-video prereqs save defaults: Foundry narration, choose the voice per article` |
| Inspect or reset those choices | `/make-video prereqs show defaults` or `/make-video prereqs clear defaults` |

A saved provider preference does not authorize sending a script or incurring charges. Outside Copilot, use your agent's skill invocation (for example `$make-video` in Codex), or point it directly to `SKILL.md` and give the same request.

## Find or revise a video

Open the MP4 links in the delivery message. In a local checkout, the first cut is in `.local/<video-name>/completed/v1/`. To request changes, edit that version's `HANDOFF.md` and tell the agent **“I updated the handoff.”** Put any media you have permission to use in the project's `drop-assets` folder. Revisions get a new version; earlier cuts stay intact.

**Examples:** [Moonshift animated short](examples/moonshift/README.md) · [Slice Shop recipe walkthrough](examples/slice-shop/README.md) · [Printing exhibit and editable handoff](examples/printing/sample/HANDOFF.md).

[Contributing and offline release checks](CONTRIBUTING.md) · [MIT license](LICENSE). Third-party media, models and recordings retain their own [credits](examples/slice-shop/recipe-media/CREDITS.md) and [terms](examples/printing/NOTICE.md).
