# Contributing

Keep the installed skill self-contained in `.github/skills/make-video/`. Ship `SKILL.md` and its required `references/`, `scripts/` and `renderer/` directories together.
Examples and release checks may use optional tools but must not become production
dependencies. Keep generic examples independent of any cloud provider or account.
Document the source and redistribution rights of all new fixtures.

## Before opening a pull request

For project documentation alone, skip the render matrix, version bump, and changelog entry. For README and `docs/` edits, run `python -m unittest test_documentation.ShippedDocumentation.test_getting_started_links` from `tests/`. The installed skill and its references are shipped behavior, not project documentation.

These existing contributor tests run natively on the test host; their dependencies
are not video-job prerequisites or a production renderer fallback. From the
repository root, with Node 22+, FFmpeg with libass, ffprobe and a font supporting
Arabic, run the following for changes that affect video production:

```text
node tests/fixtures/printing/render.mjs en
node --test tests/handoff.test.mjs
```

Both runners use the same bundled English narration without network access.
Each creates a new run, verifies full audio/video decode, dimensions, fps, frame
count, runtime, SRT text and measured timings, burned vs clean subtitle bands,
and decodable JPEG thumbnails. The handoff test runs the Arabic render and
checks the real output links, the separate spoken/caption languages, and that
editing the handoff does not change its as-delivered baseline. For a persistent
Arabic run to inspect, use `node tests/fixtures/printing/render.mjs ar`. Open one
of the Arabic burned frames and confirm
the glyphs are joined, legible and not clipped. Pixel checks alone do not prove
correct translation or shaping.

With Python 3.11+, run `python -m unittest discover -s tests -v` for the
voice helpers and gallery, installed skill links, and the README’s animated
Moonshift preview and linked audio/video export. Run
`python -m unittest discover -s scripts -p test_prereqs.py -v` for the readiness helper.

The GitHub Actions matrix repeats the fixture on Windows, macOS and Ubuntu for
PRs that change skill runtime files, rendering or narration setup, or related
tests and fixtures. Documentation and delivery-workflow checks run on a single
Linux runner without installing media tools. Neither check runs on pushes,
including merges to `main`. Newer runs on the same PR cancel older runs of the
same check. Shipped skill Markdown still gets the Claude package check; project
docs and generated video-delivery bundles don't. The delivery publisher runs
separately for staged bundles. It uses `pull_request_target`, which GitHub's
default policy blocks in public repositories. A repository owner or admin must
add an Actions event policy for `.github/workflows/video-delivery.yml` only.
Use **Settings → Actions → Policies**, or run this command:

```sh
gh api -X POST repos/OWNER/REPO/actions/policies --input - <<'JSON'
{"name": "Allow video delivery publisher", "enforcement": "active",
 "conditions": {"workflow_path": {"include": [".github/workflows/video-delivery.yml"], "exclude": []}},
 "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target"]}}]}
JSON
```

These contributor CI jobs provision test runners independently of video jobs.
Runner provisioning needs network access; the fixture render itself does not. A manual
workflow dispatch can explicitly enable the **real Piper synthesis** check,
which downloads packages and the pinned model to the CI runner, and/or the
**real Kokoro synthesis** check on Linux and Intel macOS, which installs the
bundled hash lock and downloads and verifies its two pinned assets on each.
A separate Intel macOS job checks
the locked runtime without model downloads. A configured job is not evidence
that a specific platform passed: use the result for the commit you are releasing.

## Onboarding interview smoke test

Run the deterministic policy contract without network, package, service, credential or cloud access:

```text
python .github/skills/make-video/scripts/onboarding_policy.py --check
```

It checks first-use and returning-user paths, Copilot cloud-worker routing without task-time provisioning for direct tasks and assigned issues, declined setup, defaults, explicit per-video precedence, selected route retention, and separate per-project consent. The checker rejects unauthorized protected actions. It is a local policy smoke test, not a host UI proof, live provider check or substitute for operator setup.

Use a fresh private workspace containing the skill, not your personal defaults. Run each returning-user prompt in a new session in that same workspace.

| Action | Expected evidence |
| --- | --- |
| Start `/make-video onboarding` with no profile | Offer this session or an eligible GitHub Copilot cloud worker; verify prerequisites on the chosen host. Recommend viable Foundry, require opt-in for local, and don't synthesize when voice setup is deferred. |
| Select local narration and English | Inspect the local model; after authorized setup, decode the five-second proof. Record the chosen voice and actual verification result. |
| Select Foundry instead; decline remote setup/synthesis | No local model install, Azure resource changes or billed sample. The remote route remains unverified. |
| `onboarding save defaults: Foundry narration, portrait`; then `onboarding show defaults` | The new session reports the provider and format from the private profile, without doing a proof. A provider preference alone does not grant access. |
| Override portrait for one landscape video, then show defaults again | The brief uses landscape; the profile still says portrait. |
| Call YOLO with a URL or request a video in natural language from a fresh workspace outside a Copilot cloud worker | First ask where to run and which narration route to use, skipping confirmed answers. No article fetch, draft, speech or render before setup; blockers are reported and the original request retained. |
| Run YOLO as a direct task or assigned issue on a confirmed GitHub Copilot cloud worker | No where-to-run question, onboarding prompts or saved speech defaults. Without completed Entra onboarding and a verified Azure login, the worker uses local Kokoro: it sets up only missing reviewed prerequisites (OS FFmpeg and font, Python 3.13, hash-locked runtime, hash-verified model files), rechecks them and runs the local proof. A failed setup step blocks production without a remote fallback. |
| Clear defaults or save a format only, then choose **Use this time only** during onboarding | Neither a defaults-only edit nor clearing defaults unlocks first-use. Completing onboarding in chat resumes the original request but doesn't write a workspace profile. |

Test a live hosted renderer or billed provider separately with explicit access. Passing the local proof or persisting a remote preference does not qualify either integration.

## Reporting an issue

Include OS/architecture, coding agent and version, how you loaded the skill, FFmpeg/ffprobe versions,
the mode and language pair, expected result, actual error and a **public or
synthetic** repro source. Do not upload `.env`, credentials, signed media URLs,
private narration, private briefs or logs with identifying data. Report sensitive
issues privately to the maintainers, not by opening a public issue with details.

## Releasing after a repository move

1. Review the reachable Git history and the exact files to publish, not just
   `.gitignore`. Exclude private projects, renders, secrets and downloaded models.
   Verify `LICENSE`, the fixture NOTICE and external dependency license links.
2. Verify both the README's direct-file prompt in a clean checkout and native
   discovery in the host(s) being tested. On a host with selection controls, a bare invocation must
   show Full interview and YOLO as selectable options without requiring typing. Try selecting each
   by keyboard or pointer; cancelling must not start either mode.
   In a fresh workspace, either mode must onboard before intake except on a confirmed Copilot cloud worker. After the applicable checks, interview asks for an idea and YOLO asks for a URL and optional details if no URL was supplied. In the demo delivery folder, say "I updated the
   handoff" before editing it (expect no new render), then add "Hold the closing
   credit one second longer." Repeat the prompt: expect 16 seconds, unchanged
   words and caption timings, a new handoff, and the original 15-second cut
   intact. Record the host/version and distinguish discovery, a host-driven
   revision, and the standalone demo.
3. Run the offline matrix and manually opted-in neural audition/full-take check.
   Record real platform results, outstanding limitations and whether audio was
   listened to. Do not mark an unrun integration or unsupported host as tested.
4. Have the authorized owner confirm release scope and destination. After checks
   pass and the intended files are committed, tag that commit with the agreed
   `vX.Y.Z` version, publish release notes and link to that immutable skill file.
   Do not tag a dirty checkout or old commit, or change repo visibility as part
   of rendering/testing.
