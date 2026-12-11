# Production quality contract

Use this contract for every video and revision. It supplements the mode-specific consent, rights, creative and delivery rules; it does not authorize spending or change a locked input.

## Apply the approved narration choice

For an explicitly approved no-narration video (`speechRoute: "none"`), mark speech synthesis, voice audition/listening, spoken-script coverage, word alignment and speech-caption gates **not applicable**, with the brief's reason. Plan visual actions, on-screen wording and reading/hold times instead. Do not fabricate narration, speech timings or empty subtitle files to pass a gate. Keep factual evidence, rights, visual accessibility, reduced motion, legibility, thumbnails, stream/frame checks, the final hold and the editable handoff mandatory. Deliver a text alternative describing the actual on-screen wording and visual sequence, plus poster/embed alt text.

No narration is not necessarily silence. For `music-only`, inspect and measure the actual decoded audio against the approved non-speech mix targets, including clipping and meaningful-sound accessibility; do not apply narration loudness or word-timing targets. Caption sounds needed to understand the video using their actual intervals. When captions are supplied, verify both nonempty SRT and WebVTT files and compare their cues, text and timing against the cut. For `silent`, verify there is no audio stream and record audio measurements and listening checks as not applicable. These are scoped exceptions for an explicit choice, never permission to replace unavailable requested narration with silence.

## Establish evidence before recording

In `work/vN/accuracy-notes.txt`, map each substantive spoken or visible claim, command, output and number to its scene and either an observed run or a version-matched citation. For runs, record tool, version, non-secret run ID (or local capture filename), and the relevant output. For documentation, record source URL, version and section or passage for **every** claim. Check the version actually shown; remove unavailable commands, fields and options. Never invent plausible output. Keep secrets and personal data out of captures and notes.

Distinguish **real**, **condensed**, and **illustrative** material. A reconstruction can illustrate a real command and evidenced result; it is not evidence itself. Mark omitted terminal or code output in place with `…`, preserving order and meaning; never make omissions look like executable syntax. Record what was omitted or illustrated in the notes, not a production overlay.

## Lock words, then plan the shots

User-supplied narration is verbatim, not raw material for a rewrite. If wording, facts, brand spelling or runtime are a concern, identify the passage and ask before changing it. Keep official names exactly as supplied in narration, titles, captions and metadata; clarify inconsistent or uncertain names once. Keep pronunciation respellings or supported SSML in the synthesis input only. These writing constraints apply **only to agent-written copy**: short sentences for the ear; no parenthetical asides or negative parallelism ("not X, but Y").

For demos, follow one scenario from problem to resolution and end with visible proof. Explain why the steps matter; cut detours. Preserve the source's form for other stories. Include a short opening roadmap only when it helps. Give each step its own segment, time slot and single point. Review a storyboard or contact sheet **before** the full render; record the decision and keep the preview in `work/vN/`.

## Build stages

Support `speech`, `music`, `previews`, `render`, `mux`, `validate`, and `all` as named stages of the project's build. `all` orchestrates the applicable stages in dependency order; it is not permission to bypass guided approvals. Record inapplicable stages explicitly, such as `speech` for the approved no-narration branch. Reuse unchanged verified artifacts on revision.

| Stage | Required outcome |
| --- | --- |
| `speech` | Synthesize connected sentences **per segment**, saving each take and timing so one can be retaken. Do not splice a supplied human recording; mark its segment bounds instead. Test-listen to every segment, especially symbols, acronyms, joins and names. When viewers need orientation, start speech 0.40–0.55 s after the visual cut; otherwise use the material's natural pacing. Leave room for a breath or pause when needed. Do not clip or speed up speech to fit. |
| `music` | Honor the user's choice; otherwise [select a music style](music.md#select-a-style) from the subject. Record the style, rights and decision, including narration alone. Before composing or editing a track, write the [music brief](music.md#write-the-music-brief-first), then audition and review it as described there. Under speech, keep music at least 20 dB below voice, comparing isolated stems over the same voiced interval after gain/ducking. Lower the bed about another 4 dB under dense text. Avoid vocals under speech; suitable percussion is fine. |
| `previews` | Check the storyboard, hardest shot and real take before final rendering. Highlight the active caption word in yellow without underlining or changing its layout. For informative graphics and UI states, pair color with a non-color cue, e.g. outline an active control. Add a label only when it clarifies meaning. Where useful, start dissolves around 180 ms and ease scrolls over about 350 ms. No flashing; honor reduced motion. |
| `render` / `mux` | Compose each orientation, then combine picture and any approved audio. Deliver clean and burned cuts by default when captions apply; do not duplicate a caption-free silent cut. Keep burned phrases high contrast and at most two lines. Warn in the handoff that turning on player subtitles over burned words will double the captions. |
| `validate` | For narrated cuts, measure narration alone **and** the decoded final mix for every distinct encode. For no-narration cuts, apply the audio and caption applicability rules above. Verify segment bounds, accessibility artifacts, and the final gate. Retake or recompose failed segments, realign dependent captions and repeat affected checks. |

## Measure audio and segment fit

| Signal | Integrated loudness | Maximum true peak |
| --- | --- | --- |
| Narration alone, after processing | −16 LUFS ±1 (−17 to −15 inclusive) | −3 dBTP |
| Final mix, decoded from each delivered MP4 | −16 LUFS ±1 | −5 dBTP |

For narrated cuts, measure the whole signal against the targets above. With FFmpeg, run `ffmpeg -hide_banner -i INPUT -map 0:a:0 -af loudnorm=I=-16:TP=-5:LRA=11:print_format=json -f null -`. Read `input_i` and `input_tp` (the measured input, **not** the filter's predicted output). Use the narration ceiling for the stem. `ebur128=peak=true` or a native meter reporting equivalent integrated LUFS and true peak also works. Ordinary waveform peaks, a requested normalization target, and stream metadata are not measurements. Fix and remeasure any out-of-range result.

In `work/vN/qa-report.json` record build status, evidence/notes and, per output, path, measured duration, fps, audio codec, integrated LUFS and true peak; include the corresponding narration measurements when narration exists. Per narrated segment, record name, visual slot `[start,end)` in seconds, measured speech start/end on the same timeline, lead-in, and `overrun = max(0, speechEnd - slotEnd)`. Fail if speech starts before its slot or if **any** overrun is positive; check before rounding for display. For no-narration segments, verify visual reading/hold bounds and mark speech fields not applicable, without calculating a fictitious overrun. Record applicable listening, provenance, storyboard and accessibility results. Write the report even for failed/incomplete builds: mark unavailable measurements null with a reason, distinguishing required-but-unavailable from not applicable. Do not claim a pass. If required listening or measurements are unavailable, return review material as **Needs review**, not Ready.

## Package the viewer's files

Each narrated cut has its MP4, matched WebVTT and SRT, and poster thumbnail. In `completed/vN/` also deliver `transcript.txt` (the complete actual narration), poster and embed alt text (e.g. `alt-text.txt`, keyed by asset and orientation), and the editable handoff with relative links. For no-narration cuts, deliver the MP4, thumbnail, text alternative and alt text/handoff; include sound captions only when applicable and record speech sidecars as not applicable. Do not label the text alternative as spoken narration. Poster text describes the actual image; embed text identifies the video and what the viewer learns. Share files across cuts only when the content is identical. For narrated cuts, verify transcript and same-language caption coverage against the take; verify translated captions against the intended meaning and intervals.

Keep the reviewed storyboard preview, `accuracy-notes.txt` and `qa-report.json` in `work/vN/`, not duplicated beside every MP4. Retain the existing hash snapshots and verification records. The handoff can point to the working evidence for maintainers.
