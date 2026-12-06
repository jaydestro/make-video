# Making a video in this checkout

When the user asks to make, resume, or revise a narrated video, or says "I
updated the handoff" about a video, read and follow
[the make-video skill](.github/skills/make-video/SKILL.md) in this session.
Use the user's request as the input; no slash command is necessary. Assign
subagents as directed by the skill, without asking the user to start them.
The example renderer is a fixed demo, not a substitute for producing the requested
video.

## Claude plugin release check

Before finishing a change to the shipped skill (including its Markdown), the
plugin manifest, or `LICENSE`, check the full diff against the current PR base.
Apply one appropriate version increment per PR and record user-visible changes
in `CHANGELOG.md`. Run the [local release check](docs/releases.md#cut-a-release)
before pushing; project documentation outside the package does not need a bump.
