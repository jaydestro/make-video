# NoSQL OS integration

These overrides apply only under NoSQL OS. Its skill copy originated from `jaydestro/make-video` at `67d8fba421d9810c4d0c845273aa4035ece3ad94`. Preserve the bundled MIT license and notices when updating it.

## Prerequisites and approvals

Read the relevant stage references. Planning needs no media runtime. Production needs a verified encoder, accessible inputs and an approved delivery mechanism, plus an authorized exportable narration route when narration is requested. Kokoro and Foundry have separate prerequisites and approvals. No other NoSQL OS skill is required; external design aids are optional and require operator setup.

Follow host instructions and `AGENTS.md`, including the supported question mechanism and NoSQL OS delegation rules. Work directly by default; delegate only when those rules call for it, with bounded inputs, permissions, outputs and verification. Neither YOLO nor a cloud preference grants delegation or approval for external actions. Loading the skill does not authorize installation, model downloads, cloud dispatch, synthesis, spending, uploads, publishing or stakeholder contact. Keep private sources and assets local unless transfer to a named provider or cloud worker is explicitly approved.

## Private projects and state

- Read `.local/` state first. There are no tracked make-video preference seeds; missing settings mean unconfigured, not approved defaults.
- Keep briefs, inputs, snapshots, work files and completed versions in ignored, untracked [`projects/<video-name>/`](projects.md#where-files-go). On resume, read the existing brief and versioned handoff. Never write user materials into the installed skill or tracked examples.
- Store only approved settings in `.local/state/make-video/`: [defaults and onboarding](readiness.md#nosql-os-storage-override), and [confirmed themes](theme-packs.md#choose-or-create-a-pack). Never store credentials or spending consent there.
- Record task evidence in `.local/state/activity-log.jsonl`. Record durable workstream changes in the existing `.local/state/backlog.json` item and tactical changes in `.local/state/task-board.json`; do not introduce a second task hierarchy.
- Do not write to `kernel/` or tracked prompts, publish automatically, or change global accounts or defaults.

## Output and verification

Resolve the requested mode first, check first-use readiness for a new job, and record the approved brief and job-specific permissions before production. Produce only the requested stages. Verify persisted outputs against the [quality contract](quality.md) and [final gate](../SKILL.md#final-gate), preserve previous cuts, and report failed or unavailable checks honestly.

For a completed local cut, lead with absolute native paths to each selected MP4, applicable captions, thumbnails, and the editable `HANDOFF.md` in the versioned project. Hosted cuts need an explicitly approved, accessible download route. A script, proof or partial package is not a finished video.
