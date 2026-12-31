# Changelog

Version numbers below refer to published Claude Code plugin releases unless marked unreleased. Earlier skill changes are grouped by date rather than assigned retroactive versions.

## Unreleased (host packaging)

- Add a Microsoft 365 Copilot app package and a personal Copilot Chat skill ZIP. Build both with `python scripts/package_m365_plugin.py --out dist`. See [Install in Microsoft 365 Copilot](docs/m365.md). The package does not add speech or encoding inside the Copilot Chat sandbox, and the full skill is over Copilot Cowork's 20-file companion cap.

## 1.11.1 (unreleased)

- Document the tested native Windows ARM64 setup for local Kokoro narration and the five-second FFmpeg proof. No dependency pins changed.

## 1.11.0 (unreleased)

- Add [music direction and scoring](.github/skills/make-video/references/music.md). Before composing, the agent writes a music brief (role, tone words, a plain-language description, tempo, harmony, instruments, sections and hit points), scores to the storyboard's cuts, keeps melody out of the narration's way and ends on the final hold.
- Original scores follow composition and synthesis craft rules instead of bare oscillators and repeated bars. Two contrasting sketches are auditioned against the real narration; guided interviews offer them as a choice, and a failed second attempt falls back to narration alone.
- To use a royalty-free or library track, license it yourself and supply the file with its terms; the agent edits it to picture. The agent still never sources third-party music itself.
- Add eight named music styles based on how production-music libraries score these kinds of video: **Focus**, **Tech pulse**, **Curious**, **Launch**, **Turnaround**, **Storyteller**, **Playful** and **Reflective**. Each has plain-language "sounds like" words, the subjects it suits, and a recipe covering tempo and groove, harmony, instrument roles, energy arc and what to avoid.
- Scores leave room for the voice: a melody-free bed stem under speech, an EQ pocket at 1.5–3.5 kHz, energy built by adding parts rather than level, and an ending planned before the arrangement.
- Guided interviews ask a dedicated music question that recommends the best-fitting style, offers the next two and **Narration only**. YOLO selects the style that best fits the subject without asking, records why and the runner-up, and accepts `music: <style>` or `music: none`.
- The video brief and **Make a video** issue template add an optional **Music** field that accepts a style, a mood, `none` or a licensed track, and theme packs can name a style in an optional **Sound** line.

## 1.10.2 (unreleased)

- Yellow spoken-word caption highlights no longer use underlining. Delivery checks, quality guidance and product themes keep the moving yellow focus and stable neutral phrase without the extra decoration.

## 1.10.1 (unreleased)

- URL videos inspect the supplied source type before declaring it blocked. Page shells, images and public repositories require bounded, relevant source gathering rather than an immediate request for a script or replacement URL.
- The constrained fetcher automatically tries same-site directory/root `llms.txt` for empty or title/navigation-only HTML, preserving original and recovered URLs, the untrusted evidence envelope, and existing network limits.

## 1.10.0 (unreleased)

- YOLO now uses a configured, verified Entra-backed Foundry or Azure Speech target for one public-source narration take without a separate paid confirmation. Existing spending limits still apply; guided sessions, API-key routes and setup permissions are unchanged.
- Onboarding now offers Impeccable for visual critique, Frontend Design for HTML scenes, or neither. You can save the choice without installing anything.
- Local Kokoro narration keeps the voice's own pauses, carries context across long passages, and handles dotted initials and British vowels in words like *square* and *near*. Speech SDK setup now checks the exporter's Entra credential before the paid request.

## 1.9.0 (unreleased)

- Local Kokoro narration now uses the phoneme alphabet the model was trained on. The bundled helper converts English to misaki tokens instead of passing raw espeak-ng IPA, whose long vowels, diphthongs and flaps Kokoro v1.0 never saw in training. The voice gallery samples were regenerated with the corrected path.
- `scripts/kokoro.py` adds `--show-phonemes` to review the conversion without synthesis, `--lexicon` for per-word phoneme overrides, and `--speed`.
- Add local Kokoro pronunciation guidance: review sentence-level phonemes for every flagged term, alias abbreviations and numerals, prefer one-word phoneme overrides to respellings, and audition shortlisted voices on the hardest passage at the intended speed.

## 1.8.0 (unreleased)

- Read the article or script to identify its primary product and automatically apply the matching shipped theme before workspace branding or article-led styling. Azure Cosmos DB videos use its theme without an extra choice; explicit per-video themes still win and revisions keep their original look.
- Add editorial theme packs for Microsoft Fabric, Microsoft Entra ID, Microsoft Foundry, Azure OpenAI, Azure Speech, Azure App Service, and Azure Kubernetes Service, with subject-specific motion, naming, accessibility, and asset-rights guidance. Match the viewer's task, not passing mentions, the publisher, or the narration provider.

## 1.7.0 (unreleased)

- YOLO runs unattended: no onboarding prompt, and choices follow the explicit request, then saved workspace preferences, then skill defaults. With no narration route specified or saved, reuse an unambiguous, verified existing Entra Foundry deployment. A separate, narrowly scoped standing authorization (`.local/make-video-yolo-approval.json`) can approve one YOLO narration send and spend within an integer cost ceiling.
- YOLO is always narrated. A music-only or silent cut is made only when the user's own directions for that video explicitly say no narration; a music request, short length, article content, saved profile, missing route or blocker never removes narration.
- Add the built-in **Neutral** design pack (`references/theme-neutral.md`) as the real default: source-led shots, readable type, one restrained accent, purposeful motion and no invented branding.
- Delivery ZIPs require speech captions and a transcript only for narrated cuts. An explicitly approved `music-only` or `silent` cut, recorded as `audio_mode` in `qa-report.json`, carries `text-alternative.txt` instead and may include non-speech captions as a complete SRT/WebVTT pair. The PR publisher cross-checks the mode against the bundled QA report.
- Add NoSQL OS host overrides for approvals, delegation, private project storage and state, and include the MIT license notice in the skill.

## 1.6.0 (unreleased)

- On a confirmed GitHub Copilot cloud worker, make every new video there without asking where to run it or handing it off again. Recognize direct tasks by the cloud-agent runtime's environment as well as issue assignments.
- On a cloud worker, narrate with local Kokoro unless Entra onboarding is complete and the worker's Azure login is verified for that identity. The video request approves setting up the reviewed FFmpeg, Python 3.13, hash-locked Kokoro runtime and hash-verified model files on that worker only; a failed step stops the job without switching providers.
- Add a **Make a video** issue template and a matching empty video brief that starts with `/make-video`. When only a title and source article are filled in, the agent decides the rest as in YOLO.
- When a firewall blocks a URL the video requires, stop and tell the operator the exact URL and the narrowest allowlist rule. Only the repository owner can approve the change; the agent never changes firewall settings itself. Optional assets fall back without asking.
- Explain what happens when GitHub's default policy blocks the `pull_request_target` delivery publisher in a public repository. The run ends in a startup failure. The agent reports **Delivery blocked** and asks a repository owner to allow that event for `video-delivery.yml` only.

## 1.5.0 (unreleased)

- Skip interactive onboarding for YOLO videos on confirmed GitHub Copilot cloud workers, including requests launched directly without an issue. Use staged local Kokoro by default and still verify the worker before production.

## 1.4.2 (unreleased)

- Run the focused issue-video publisher with `pull_request_target` so delivery does not wait for full CI or first-time PR approval. Treat generated bundles as temporary delivery-branch data and never merge them into `main`.
- Automatically mark a draft issue-video delivery PR ready for review after verified upload and the delivery comment succeed.

## 1.4.1 (unreleased)

- Upload verified Copilot video ZIPs as PR delivery artifacts; post a comment with the download link, checksum and exact paths to bundled outputs. Keep artifacts on the delivery branch for the requester to download; the PR need not be merged.

## 1.4.0 (unreleased)

- Package every completed video delivery as a verified ZIP and return a PR comment download link for Copilot deliveries.
- Verify large ZIP members in bounded memory.

## 1.3.1 (unreleased)

- Let YOLO video jobs assigned to GitHub Copilot from an issue complete the local narration proof and full take without an interactive consent prompt. Other flows still require separate authorization.

## 1.3.0

- New videos primarily about Azure Cosmos DB use its theme when no theme is chosen. Interview offers light or dark; YOLO honors per-video and workspace choices, otherwise uses dark without asking. Existing cuts keep their appearance.
- Microsoft service diagrams prefer exact, permitted Azure, Fabric and Entra icons from verified local copies or official collections. No icon kit or font installation is required.

## 1.2.16

- Use local Kokoro narration for YOLO jobs assigned to GitHub Copilot from an issue. Honor a requested local voice or let Copilot cast one without falling back to hosted speech.

## 1.2.15

- Guide local Azure OpenAI onboarding through reusing an approved deployment or setting up the exact model and an Entra-only account when needed, without passing keys.

## 1.2.14

- Guide local Azure Speech onboarding through approved Entra sign-in, Speech resource selection, and a separately authorized export proof.

## 1.2.13

- Add theme packs for onboarding defaults and per-video visual direction, with an opt-in Azure Cosmos DB sample and short or full custom-pack creation.

## 1.2.12

- Require host-specific onboarding before the first interview or YOLO video and keep the original request when setup is blocked.
- Check Azure OpenAI and Azure Speech separately, preserve the selected speech model, and verify the renderer instead of assuming FFmpeg is installed.
- Offer GitHub Copilot cloud execution separately from narration. Recommend a verified remote Foundry route and require an explicit choice for local synthesis.
- Make constrained article output safe for non-UTF-8 consoles and document tested authoring, narration and renderer options.

## 1.2.11

- Added a deterministic onboarding/defaults policy smoke contract that proves declined setup, defaults commands, overrides, route retention, revision preservation, protected-action blocking and URL-only YOLO boundaries without external effects.

## 1.2.10

- Added a versioned, strictly validated untrusted evidence envelope for public article extraction. Consumers preserve exact source text and provenance, use only the envelope's evidence field, and reject fallback ingestion unless the host can enforce the network boundary and construct the exact schema.

## 1.2.8

- Prevented the Foundry helper from emitting or saving known active credentials reflected in raw or common encoded forms.
- Restricted reported management metadata to expected scalar fields, refusing nested objects or arrays.
- Made argument-parser failures generic, and added a stdin-only curl fallback for management checks when HTTPS or SOCKS proxy dependencies are unavailable.
- Blocked credential-bearing executable lookup from the current directory; Windows requires absolute PATH entries, while POSIX retains explicitly configured non-current directories.
- Restored safe POSIX default executable lookup when PATH is unset; an explicitly empty PATH still disables it.
- Removed raw account endpoints and key-variable names from diagnostic JSON; reports use endpoint-validation/public-cloud status and default/custom key selection instead. Custom-key failures use generic guidance.
- Documented read-only preflight proxy dependencies and TLS differences. Entra remains the default; API-key authentication remains opt-in.

## 1.2.9

- Confined dropped-media decoding to stdin with only the `pipe` protocol: FFmpeg/ffprobe never receive the source path, and production uses a self-contained normalized image, WAV, or Matroska file instead of the archived original.

## 1.2.7

- Made the standalone Kokoro dependency lock inspectable and retained its lock-export command. The setup now requires hash-verified wheels and documents the asset review process.
- Restored Intel macOS Kokoro support with a separately pinned ONNX Runtime and transitive dependencies.
- Added opt-in Linux and Intel macOS Kokoro synthesis smoke tests and an Intel macOS locked-runtime check.
- Isolated Kokoro loads from later replacement of the original assets using private verified staging.

## 1.2.1

- Made Foundry API-key authentication strictly opt-in: the agent uses Microsoft Entra ID unless the user specifies a key, and never offers, infers or falls back to one.

## 1.2.0

- Allowed API-key authentication for Foundry narration when the account permits it and the user chooses it. Microsoft Entra ID remains recommended. Keys stay in an environment variable and are never requested in chat, printed, or saved.
- Added `--auth key` to the Foundry helper's `doctor` and `synthesize` commands.

## 1.1.0

- Added an optional cross-platform Entra-only Foundry helper for dependency/session checks, deployment preflight, and explicitly approved text-to-WAV synthesis.
- Made route-specific requirements and Azure CLI sign-in part of Foundry onboarding, including standalone skill installs.
- Added the `foundry` keyword as an alias for "Set up Foundry for narration".
- Encouraged proactive subagent use for substantial independent work, with scoped permissions and main-agent verification.

## [Claude plugin 1.0.1](https://github.com/jaydestro/make-video/releases/tag/claude-video-v1.0.1)

- Updated the skill's voice preview links and local setup commands to use `examples/voices/`.

## [Claude plugin 1.0.0](https://github.com/jaydestro/make-video/releases/tag/claude-video-v1.0.0) — 2026-12-04

- Packaged the existing skill as `video@jaydestro-video`, available in Claude Code as `/video:make-video`.
- Added a versioned plugin ZIP for installation on Claude web, plus CI checks for package contents and semantic version increments.

## Earlier skill changes

- **2026-12-04:** Added public installation instructions, workspace onboarding, provider-specific voice browsing, guided format choices, and a frozen rebuild brief alongside the editable handoff.
- **2026-12-03:** Added a local voice gallery, a five-second narration and render proof, versioned multi-format delivery, and checks for narration timing and follow-along captions.
- **2026-11-20:** Added portable video production instructions and editable revision handoffs.
