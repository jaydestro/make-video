# Make Video

Turn a public article, script, or idea into a narrated video. Give the agent a URL to let it choose the shots and voice, or use the interview to direct the video yourself.

[![Moonshift animated preview: Biscuit the aviator corgi flies over a sunset skyline](examples/moonshift/preview.gif)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)

**[Watch Moonshift with sound (16 seconds)](examples/moonshift/v2/landscape/burned/video.mp4?raw=true)** · [See how the animation, narration, and music were made](examples/moonshift/README.md)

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

**Claude Code plugin:** Run these shell commands to register the repository marketplace and install `video` for your user. Use either the plugin or the standalone skill, not both.

```sh
claude plugin marketplace add jaydestro/make-video
claude plugin install video@jaydestro-video
claude plugin details video
```

In a new Claude Code session, type `/video:make-video help`, or `/video:make-video yolo <public HTTPS URL>`. To register a local checkout instead, replace `jaydestro/make-video` with `./` in the first command. To update, run `claude plugin marketplace update jaydestro-video`, then `claude plugin update video@jaydestro-video`. The plugin loads the same skill and references as Copilot; it doesn't install FFmpeg or a voice model.

**Claude on the web:** Download `video-X.Y.Z.zip` from the [Claude plugin releases](https://github.com/jaydestro/make-video/releases), then open [Your plugins](https://claude.ai/customize/plugins/yours) and choose **Add → Upload plugin**. Select the ZIP, enable the plugin, and start a fresh chat. This personal install doesn't require a public directory submission.

**ChatGPT:** In the tested chat, the setup prompt was: `Install the make-video skill from https://github.com/jaydestro/make-video and reload it.` Then ask for `make-video help`. Rendering still depends on the tools available in that session.

**Using a hosted chat without a skill picker?** Provide the [whole skill folder](.github/skills/make-video), including `references/`, and say `Follow this skill to make a narrated video.` The session needs exportable speech, a renderer, and a way to return files to deliver an MP4. A text-only session can still prepare a script and storyboard.

**Claude plugin releases:** The first stable version is **1.0.0**. The version lives in [plugin.json](.github/skills/.claude-plugin/plugin.json). When a PR changes the shipped skill, manifest or license, its author bumps the version according to the **highest-impact** change:

| Change | Next version from 1.0.0 |
| --- | --- |
| Fix or clarification that preserves existing usage | Patch: `1.0.1` |
| Backward-compatible capability or new option | Minor: `1.1.0` |
| Breaking change, such as removing a command or changing an existing delivery contract incompatibly | Major: `2.0.0` |

CI checks the increment and builds the ZIP on the PR. A push to `main` containing package changes builds and publishes `video-X.Y.Z.zip` under `claude-video-vX.Y.Z` on [GitHub Releases](https://github.com/jaydestro/make-video/releases). README-only edits don't cut a release. To build locally from a checkout, run `python scripts/package_plugin.py --out dist` with Python 3.9+ and a fresh output directory.

## 2. Check narration and rendering

Type `/make-video onboarding` **in agent chat**, not in your terminal. In a first guided video, the agent offers onboarding when it needs a reusable setup choice, not before you describe your idea. **Set up this workspace** lets you save your provider, languages and optional video preferences for next time. **Just this video** writes nothing: ordinary defaults apply, and the agent asks directly for details it still needs. Returning users aren't interviewed again about saved choices. A specific video request overrides a saved preference without changing it. URL-only YOLO stays no-prompt.

Onboarding uses the current workspace. Choose **where narration comes from**: a local voice model or a remote provider such as Microsoft Foundry, or skip voice setup for now. You can render locally with remote speech. Local setup asks before installing missing tools or models, then checks them with a five-second narrated proof. Foundry checks deployment and Entra access instead. Saving a preference doesn't authorize setup or spending. On hosts without private persistent storage, preferences last only for the chat.

**Optional design skills.** Leave visual decisions to the agent, or direct the details you care about. During onboarding it checks for existing skills and can recommend [Impeccable](https://github.com/pbakaus/impeccable) for improving an existing preview or [Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) for designing new HTML-based scenes. It explains the benefit before offering an install. Neither is required to make a video.

| Narration | What you need |
| --- | --- |
| **Local** | No Azure account or per-request fee. For Kokoro, install the runtime, model and voice bank on the rendering machine. See the [local setup guide](voices/README.md). |
| **Microsoft Foundry** | An Azure subscription, a supported TTS deployment (normally `gpt-4o-mini-tts`), and a caller with Microsoft Entra inference access. See the [keyless setup guide](providers/foundry.md), or ask `/make-video Set up Foundry for narration`. Provisioning and billed synthesis require permission. |
| **Other available audio** | Use a permitted narration recording or an authorized host speech tool that can export audio. Chat read-aloud alone is not enough. |

`/make-video voices` follows the provider you chose in `onboarding` or saved for this workspace. If neither is known, it asks. Foundry choices depend on your model. **If you choose local Kokoro**, its prerecorded previews are: [Heart](voices/af_heart.wav?raw=true), [Bella](voices/af_bella.wav?raw=true), [Nicole](voices/af_nicole.wav?raw=true), [Michael](voices/am_michael.wav?raw=true), [Fenrir](voices/am_fenrir.wav?raw=true), or [George](voices/bm_george.wav?raw=true). `voices Heart` looks up one voice; `voices more` explores other options. Listening does not install a model.

## 3. Make your first video

Type `/make-video help` in agent chat for a list of the keywords and what each does. It does not start a video.

**Interview: create from your own idea.** For example: `/make-video interview I want to show new volunteers how to pack a food box. I have photos from our pantry.` The agent helps shape your idea into a story and narration, one question at a time. Your words are enough; photos, clips, logos, and recordings are optional. Typing `/make-video` by itself first asks **“Full interview or YOLO?”**

### What the full interview asks

| Decision | What you can provide or choose |
| --- | --- |
| Starting material | A paragraph, a finished script, a storyboard, both, or **Other** for a mix of notes, links and files. Try the optional [copy-and-paste script and storyboard prompt](.github/skills/make-video/references/script-storyboard-template.md). The agent drafts what's missing, preserves exact wording you supply as a script, and asks for themes or references only if needed. |
| Audience and purpose | Who is watching and what they should learn or be able to do. The closing call to action is separate and optional. |
| Narration and languages | Choose a generated voice, your own recording, or no narrator. English is the default. “English, Spanish, Dutch” requests three versions with matching narration and captions, the same visuals timed to each take, not three subtitle tracks over English speech. Each generated voice needs to work on the chosen provider. Translated captions are a separate option; without a narrator, skip casting and plan for on-screen text instead. |
| Files | Choose **Add files** to get the full local `drop-assets` path. In a hosted chat, attach the files or paste their contents instead. |
| Format | Choose **Portrait**, **Landscape**, or **Choose by social channel**. Select multiple placements: TikTok, Reels, Shorts or LinkedIn vertical (1080×1920); standard YouTube or LinkedIn landscape (1920×1080); LinkedIn square (1080×1080); Instagram feed (1080×1350); or custom dimensions. Matching placements share one cut and directory, not duplicate exports. |
| Look and sound | Choose a visual approach such as a screen walkthrough, animated explainer or footage montage. Pick any details you want to direct: pacing, branding, caption styling or music. Only selected topics need follow-ups. For generated speech you can choose a delivery style and request a voice audition. |
| Review | Review script and storyboard together, then a short rendered preview and the exact render plan before approving production. Choosing “you decide” for creative details does not authorize spending. |

### Automatic URL mode

**YOLO: turn a public article into a video.** Choose YOLO and paste the article URL when prompted. Include any optional directions in the same reply, or send just the URL to use defaults. To skip the prompt, supply the URL up front. A bare URL after `/make-video` also selects YOLO:

```text
/make-video yolo https://www.seriouseats.com/new-york-style-pizza
```

YOLO starts without asking for setup. Add options after the URL to override individual defaults, or add `show setup` if you want to choose first. English is the tested narration default. For another spoken language, `onboarding` checks your selected provider: it can offer to install a compatible local voice model or set up a supported Foundry voice with your approval. A target-language preview needs verification before production. Translated captions alone do not require another voice model. Unless you saved different preferences, it targets 90–120 seconds and makes both landscape and portrait versions, each with a captioned MP4 and a clean MP4. Each video has an SRT, WebVTT, and JPEG thumbnail beside it. The delivery also includes the full transcript and poster/embed alt text. The storyboard preview, accuracy notes and detailed QA report stay in the versioned work folder.

| If you want to… | Type in chat |
| --- | --- |
| Direct the story, look, or voice | `/make-video interview` — get a recommended [video template](.github/skills/make-video/references/intake.md#interview-templates), choose another, or say “choose the rest.” You can also start with a type: `/make-video interview: how-to walkthrough`. |
| Change just this cut | Add `portrait, 45 seconds, CTA: none` after the URL. |
| Remember a choice for new videos in this workspace | `/make-video onboarding save defaults: Foundry narration, choose the voice per article` |
| Inspect or reset those choices | `/make-video onboarding show defaults` or `/make-video onboarding clear defaults` |

A saved provider preference does not authorize sending a script or incurring charges. Outside Copilot, use your agent's skill invocation (for example `$make-video` in Codex), or point it directly to `SKILL.md` and give the same request.

**Voice catalogs are provider-specific.** The [voice guide](.github/skills/make-video/references/voice.md) links six Microsoft Dragon HD examples and the larger Azure Speech gallery. These are not voice IDs for `gpt-4o-mini-tts`. A gallery preview doesn't prove your deployment supports a voice. For another spoken language, `onboarding` can identify a compatible local model (including Hugging Face releases) or check the selected Foundry region, model and Entra access. Installs, Azure changes and paid synthesis need permission; verify the target-language sample before producing the full take.

## Find or revise a video

Open the MP4 links in the delivery message. In a local checkout, the first cut is in `.local/<video-name>/completed/v1/`. Use `resume <project>` for unfinished work. For a delivered cut:

- **Edit `completed/vN/HANDOFF.md` to request changes.** Under **Changes for the next cut**, write what should change, save it and say **“I updated the handoff.”** Attach the edited file if the chat can't see it. Use `/make-video update <path>` to identify a specific handoff. Revisions get a new version; earlier cuts stay intact.
- **Keep `assets/vN/BRIEF.md` to rebuild a guided cut.** Frozen at plan approval, it records the decisions, links to the version's source files and contains the rebuild steps. Keep the whole versioned source snapshot, not just the Markdown file. The project-root `brief.json` is working state, not the frozen record.

## Where it has been tested

| Environment / variable | Evidence from the initial local test pass |
| --- | --- |
| Windows, Copilot CLI, repository skill | `copilot skill list` discovered `make-video`. The guided menus were exercised in a mock interview; no end-to-end interview render was approved in that exercise. |
| Windows, installed Kokoro, English | `python scripts/prereqs.py` synthesized a fresh take and verified a 5-second H.264/AAC MP4 (150 frames), caption timing and JPEG decode. These are technical checks, not a listening review. |
| Windows, supplied English audio + Arabic captions | `node --test tests/handoff.test.mjs` rendered the fixed fixture, checked the clean and captioned files and preserved the original handoff baseline after editing. This tests translated subtitles, not Arabic speech or agent-driven revisions. |
| Python helper coverage | `python -m unittest discover -s tests -v` and `python -m unittest discover -s scripts -p test_prereqs.py -v` covered six shipped WAV previews, sentence timing, silence/clipping rejection and version reservation. |
| ChatGPT | Operator-tested installation by repository URL and reload. This is setup evidence, not a guarantee of rendering or persistence across chats. |
| Claude Code | The `video` plugin registered in an isolated CLI profile; its inventory exposed the `make-video` skill. This checks registration, not a Claude web render. |
| Other hosts and providers | Linux and macOS CI exercise the render fixtures. Codex/Cursor and live Entra-backed Foundry synthesis have not been qualified in this pass. |

**Next host trials:** Use the same public or synthetic inputs on each host. Try a paragraph interview with an attachment; a URL-only YOLO run with a duration and CTA override; English plus one unverified language; two channels sharing one size plus a distinct size; and a handoff edit followed by a rebuild from the frozen brief. Record host/version, prompt count, elapsed time, verified output count and any blocker. Score discovery, intake, synthesis, encoding and delivery separately: a working interview does not establish that the host can return an MP4. See [release checks](CONTRIBUTING.md) for the offline fixtures.

**Examples:** [Moonshift animated short](examples/moonshift/README.md) · [Slice Shop recipe walkthrough](examples/slice-shop/README.md) · [Printing exhibit and editable handoff](examples/printing/sample/HANDOFF.md).

[Contributing and offline release checks](CONTRIBUTING.md) · [MIT license](LICENSE). Third-party media, models and recordings retain their own [credits](examples/slice-shop/recipe-media/CREDITS.md) and [terms](examples/printing/NOTICE.md).
