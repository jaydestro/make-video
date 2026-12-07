# Claude plugin packaging and releases

The [marketplace](../.claude-plugin/marketplace.json) registers the `video` plugin. Its [manifest](../.github/skills/.claude-plugin/plugin.json) packages the same `make-video` agent skill that every other host installs. Neither the marketplace install nor the release ZIP installs rendering tools.

To try a checkout, run `claude plugin marketplace add ./` from the repository root, then `claude plugin install video@jaydestro-video`. Use `claude plugin details video` to inspect registration. For a one-session trial, use `claude --plugin-dir .github/skills`. To update an installed copy, run `claude plugin marketplace update jaydestro-video`, then `claude plugin update video@jaydestro-video`.

## Cut a release

Changes only to the project documentation (such as the README, host guides, or contributor notes) need no version bump or changelog entry. The Markdown under `.github/skills/make-video/` is different: it is the shipped agent behavior and follows the release rules below.

1. If a PR changes the shipped skill, manifest, or license, bump the manifest version once according to the highest-impact change: **patch** for a compatible fix, **minor** for a compatible new option, **major** for a breaking change. From `1.0.0`, those are `1.0.1`, `1.1.0`, and `2.0.0` respectively.
2. Record user-visible changes in the [changelog](../CHANGELOG.md). Before pushing, stage any new packaged files and run the same version check and ZIP build as CI (Python 3.9+, fresh output directory):

   ```sh
   git fetch origin main
   python scripts/package_plugin.py --base FETCH_HEAD --out dist
   ```

   Fetch the PR's target branch instead if it isn't `main`. Include the latest changes from that branch in your checkout to match CI's merge result. The check includes tracked local edits and only requires a bump when packaged files changed.
3. The [release workflow](../.github/workflows/claude-plugin.yml) checks the version and builds a ZIP on PRs that touch the package or its release tooling. Only pushes to `main` that change packaged files rebuild from the `main` commit and publish `video-X.Y.Z.zip` under `claude-video-vX.Y.Z` on [GitHub Releases](https://github.com/jaydestro/make-video/releases). Repository docs and release tooling changes alone do not cut a release.
