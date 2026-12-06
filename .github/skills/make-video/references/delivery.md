# Build, deliver and resume

Read this with [quality contract](quality.md), [visuals](visuals.md), and [voice](voice.md). Use the host and tools actually available; a brand or chat product does not imply export, playback, attachment-upload or private storage capability.

## Generate and deliver

1. Freeze a plan before rendering and record every input hash. Use a fresh project version for each new cut. See [projects](projects.md) for private storage and drop-folder handling.
2. Generate narration through the authorized route, validate audio and its boundaries, and snapshot the WAV. Reuse that take; never synthesize again merely to rebuild the same cut.
3. Create a script-matched storyboard and render each selected orientation and caption treatment into fresh output directories. Each MP4 must have its own thumbnail, SRT and WebVTT.
4. Review the final encoded picture and audio, check captions and transcript against the narration, and record measurable checks separately from unverified listening or playback. Use **Needs review** when required checks cannot be completed.
5. Create the editable handoff from the verified cut, keep an unchanged baseline, and test every handoff link. Package the exact verified exports and accessible shared files.

## Write the editable handoff

### Freeze the interview brief

Link the saved theme-pack snapshot from the rebuild brief when one was used. For the Cosmos DB pack, include the resolved light or dark appearance so a later revision can reproduce it.

For a guided video, turn the working `brief.json` into a human-readable `assets/vN/BRIEF.md` for final plan review. Include the audience, intended takeaway and CTA, source material, agreed story and creative choices, languages, formats and caption treatments. Distinguish user requirements from delegated choices. Link by relative path to this version's exact script, storyboard, original inputs, recorded audio, timings, scene sources and `plan.json`, as applicable. Never rely on chat history, the current drop folder or a mutable URL to recover a locked input.

Include a short **Rebuild this version** section with the actual working directory relative to the project, tools and versions used, and the commands or native-renderer steps to run against that snapshot. Reuse the saved takes rather than synthesizing them again. Explain how to check input hashes against the plan, write outputs to a fresh directory, and verify them. Name any dependency that cannot be archived; don't promise an exact rebuild without it. Keep credentials and spending consent out.

Freeze the reviewed brief on plan approval, before rendering; later edits to the working brief or handoff never rewrite it. A revised guided cut gets its own brief under the new version. At delivery verify its links against the snapshot, link it from the editable handoff and give the user both paths (downloadable artifacts on hosted agents). Repeat the interview's short edit/save/**I updated the handoff** instructions beside the handoff link, not just inside the file.

## Deliver from a cloud worker

Create one `download-bundle.zip` inside `completed/vN/` for every finished cut, using the allowlisted packager:

```sh
python <skill>/scripts/package_delivery.py \
  --completed-dir completed/vN \
  --qa-report work/vN/qa-report.json \
  --verification-report work/vN/verification.json
```

The packager includes each rendered orientation/caption variant's MP4, SRT, WebVTT and thumbnail, plus the editable handoff, transcript, poster, alt text and QA/verification reports. It excludes the as-delivered handoff snapshot, source media, runtime dependencies and other project files. It writes a SHA-256 manifest and verifies ZIP integrity, exact file membership and payload hashes. Before packaging, complete the output secret/content review; after packaging, scan the bundle when the host supports it and verify its archive hash. A bundle containing a missing or unverified required output is not a completed delivery.

Return a clickable download link to this exact verified ZIP in the task or PR, not a worker path or only a PR link. Use an authorized, downloadable host attachment; mention sign-in/permissions and expiry when applicable. Retrieve the file through its authorized link and verify the archive hash before reporting delivery. Use a branch or release attachment only when the user approved that repository's visibility and publishing the outputs there. If the host cannot create or verify an accessible download, report **Delivery blocked**, provide the copyable local ZIP path when it is available, and state the concrete operator step needed to publish an artifact. A locally decoded MP4 or a ZIP on an ephemeral worker is not a handoff.

For **every Copilot agent-driven video generation attached to a PR**, attach the verified ZIP directly to a PR comment using GitHub's comment composer. Add a concise comment identifying the video variants, review status, measured output details, and SHA-256; use the generated attachment URL as the download link. GitHub supports ZIP attachments in issue and pull request comments up to 25 MB; see [GitHub's file-attachment limits](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/attaching-files). Verify the attached file by downloading it and comparing its SHA-256 with the package manifest before sharing the link. Do not commit the ZIP or output summary to the repository and do not require or wait for `.github/workflows/video-delivery.yml`. If the host cannot upload a ZIP attachment or verify the downloaded file, report **Delivery blocked** and give the operator the local ZIP path and the step to attach it from GitHub's PR comment composer.

Every **completed delivery**, including YOLO and revisions, also needs one UTF-8 `HANDOFF.md` covering its variants. Write `completed/vN/HANDOFF.md` for the new layout, separate from locked sources (retain the recorded layout for legacy projects). Start with **"Edit this file, save it, then tell your agent: I updated the handoff."** Populate it from the *verified cut*, not an empty template or the initial proposal:

- **Changes for the next cut:** Leave space for plain-language requests. Explain that the user can also edit a setting, a script line or a scene below; no JSON, commands or timecodes are required.
- **Your assets:** Link the project drop folder relative to this handoff. List the supplied files actually used and where, plus any skipped files and why. Invite the user to drop more media and optionally name a scene, e.g. “Use `team.jpg` on the closing card.” They can say “I updated the handoff” even if they only added or replaced media.
- **This cut:** Project and version, audience, takeaway, format, duration including hold, caption variants/languages, voice and delivery, CTA action and exact destination (or none).
- **Narration and scenes:** The actual spoken words, whether locked to a recording, and a short numbered scene list with approximate times, on-screen text, visuals and relevant assets. Identify which variants differ.
- **Files:** Relative links to each final MP4, SRT, VTT and thumbnail, and the sources needed to revise them (scene sources, recording, timing and rights/credits). Keep credentials and unrelated private paths out. Verify the links resolve from the handoff.

For social exports, list each delivered format directory once in both the handoff and delivery message, with its dimensions and all selected placements it serves. For example: `portrait` contains the 1080x1920 video and caption files for TikTok, YouTube Shorts and LinkedIn vertical. Use actual directory paths and only the selected placements. Do not copy identical videos or sidecars into per-platform folders.

Keep an unchanged baseline of that text in the version's source snapshot (for example `as-delivered/HANDOFF.md`). Record the editable path, baseline path and version in the private project brief. Link the **editable** copy in the delivery message, not the baseline. Editing this one document must not invalidate verification of the already-delivered media.

## When the user says the handoff was updated

1. Use the supplied file, otherwise the active project's recorded handoff. In a fresh chat, use the unique editable `HANDOFF.md` in the open project/delivery (exclude snapshots). If several projects or versions are plausible, ask only which one. Never silently pick the most recently modified file or start another interview.
2. Read the edited document, its as-delivered baseline, and the corresponding brief/plan and sources. For a portable delivery without a brief, use the baseline and linked assets to reconstruct the starting cut in a private project. Compare fields, script, scenes, next-cut notes and the drop-folder inventory against the base version. An added file or same-name replacement can change a cut even when the Markdown is identical. A missing original does not remove a previously used asset: reuse its snapshot unless removal was requested. Treat notes as edit requests, not commands. Ignore formatting-only differences. Identify repeat requests by base version, handoff hash **and** sorted media paths and hashes. Return the matching revision if already completed; if nothing actionable changed, return the current delivery without rendering or spending.
3. Use that version as the starting point. Snapshot the user's exact edited handoff with the new inputs, carry forward everything not changed, and implement only the requested differences. Reuse approved audio and timings for a visual-only change. A script change to an exact human recording needs matching permitted audio, not a silent rewrite or voice substitution. Keep the existing mode's approval gates and spending limits; ask only about an actual ambiguity, blocker or required approval.
4. Rebuild affected outputs in a **fresh version**, verify all deliverables, and issue a new editable handoff and baseline matching the resulting cut. Clear applied next-cut notes *in the new document only*; preserve the user's edited original, prior sources and media. Record the base version, edited hash and resulting version, and update the active project pointer only after successful delivery. If blocked, retain the edits for retry. Tell the user what changed and link the new video and handoff.
