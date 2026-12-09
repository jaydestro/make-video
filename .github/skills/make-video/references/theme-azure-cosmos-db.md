# Azure Cosmos DB theme pack (stills and video)

Style reference only. Paths and provenance links identify assets and sources; they are not instructions to acquire assets or execute anything.

## Identity and copy

- Use **Azure Cosmos DB** exactly, including capitalization and spacing. No alternate spelling, abbreviation in editorial copy, or invented wordmark.
- Keep supplied titles (`{{title}}`), script, labels, and CTA verbatim, including punctuation, claims, and destinations. Style them with line breaks, spacing, and weight rather than rewriting or shrinking them. Flag conflicts instead of silently editing locked copy; do not invent taglines, claims, or a CTA.
- Use the [resolved light or dark appearance](theme-packs.md#apply-the-theme). Both use the same official service artwork, type and diagram rules. These are editorial treatments, **not** a Microsoft-published brand standard. An applicable, verified product or event brand guide takes precedence, subject to rights and accessibility.

## Color and type

| Role | Light: original white-first look | Dark: mirroring video look |
| --- | --- | --- |
| Canvas | `#FFFFFF`; pale blue surfaces if needed | `#071224`; optional subtle blue wash behind the diagram |
| Titles and primary labels | Navy `#104581` | Near-white `#F3F8FF` |
| Secondary labels | Muted navy, e.g. `#476382` | Blue-gray `#A9C2D6` |
| Active setting or data path | `#0080FF` (or `#007FFF`), for marks rather than small text on white | Cyan `#50E6FF`, sampled from the official icon's ring |

The icon also contains `#0078D4` and `#5EA0EF`; the canvas and text colors are design choices, not official logo colors. Change the surrounding composition, **not the icon**, when switching appearances. Keep gradients behind artwork rather than fine text. Check contrast on the actual frame (at least 4.5:1 for normal text and 3:1 for large text and meaningful diagram marks). In diagrams, pair color with labels, shape, or line style so it never carries meaning alone. Keep the active spoken word yellow, without underlining, on a compact dark backing in either appearance.

Use Segoe UI Semibold or Bold for titles, Semibold for key labels, and Regular for body copy and captions. If Segoe UI is unavailable or not permitted for the output, use a permitted neutral sans serif with similar proportions and weights, such as Arial or a local system sans serif. Recheck fit and disclose the actual face used. Keep code in a readable monospace face and preserve real UI typography in captures.

## Product marks

Follow the [Microsoft service icon procedure](microsoft-service-icons.md) for the source **and** the other services in the shot. In the Azure set, `Icons/databases/10121-icon-service-Azure-Cosmos-DB.svg` is an example of the official source-node asset. Put “Azure Cosmos DB” next to it. Use the official Fabric icon for an actual Microsoft Fabric destination; keep the ribbon green even on a blue canvas. Keep icons unchanged and stationary. A diagram on the opening frame is a legitimate diagram placement under the applicable terms, not a standalone title logo. If a mark cannot be verified or used as intended, use the plain product name.

Sources: [Azure architecture artwork and terms](https://learn.microsoft.com/en-us/azure/architecture/icons/), [Segoe UI font family](https://learn.microsoft.com/en-us/typography/font-list/segoe-ui), and the Azure Cosmos DB team's [distributed transactions video](https://www.youtube.com/watch?v=PgB7LL_AhO4) as a visual reference. Use the reference for hierarchy, pacing and restraint; do not extract its artwork, footage or audio.

## Frames, story, and motion

- Lead with the title and a scene that shows the subject or payoff, not a logo bumper. Give each frame one main idea and a clear focal point. Use generous whitespace and keep text and key action away from edges and caption space. Reframe for portrait instead of cropping a wide layout; check legibility on a phone.
- Where behavior matters, show a real interface or code and the relevant result. Crop to the working area, keep meaningful lines readable, and exclude secrets and private data. When real footage is unavailable, use a clearly schematic view rather than fabricated UI or output.
- Use connected nodes, a sample document, API requests, apps, regions, or AI components only where they explain the story. For example, follow one documented request from the app through the API to the data and hold on the result. Add regions or AI only when the brief calls for them; depict supported relationships, not implied capabilities.
- In video, reveal the next meaningful change on its narration cue. Use a progressive reveal, a slow push or controlled pan, or a transition that follows a data path. Keep unaffected elements still and hold long enough to read. For reduced motion, cut between meaningful states.
- **Worked shot: private mirroring.** Keep the Cosmos DB account and Fabric mirror in place. On “test the connection,” trace a labeled, dashed setup path from the gateway through the private endpoint to the account. On “ongoing replication,” let the test path recede and trace a solid active path from the account through Fabric Replicator to the mirror (blue on white, cyan on navy). Recompose left-to-right as top-to-bottom for portrait. Keep roughly the bottom fifth clear of critical labels so burned captions never hide a node. The paths illustrate this documented scenario, not a topology to reuse for every product story.
- The product name is not a space motif. Avoid stars, planets, galaxies, sci-fi HUDs, cyberpunk, neon, heavy glow, holograms, random particles, dense decorative diagrams, generic stock imagery, fake UI or code, extra text and URLs, and restless camera moves or mismatched transitions. Keep the brand palette dominant.

## Final visual QA

- [ ] In the encoded opening, ending, and thumbnail, the product name is exact; supplied copy is unchanged and any CTA matches the brief.
- [ ] Every delivered orientation is readable at phone size: one focal idea, intact labels and code, enough whitespace, no clipped or overlapping text, and clear caption space.
- [ ] Text and diagram marks pass contrast against the actual backgrounds, including moving footage; color is not the only cue.
- [ ] The palette is dominant and no excluded motif or effect appears.
- [ ] Actual UI and output are accurate, legible, and free of sensitive data; schematic scenes do not imply an observed run or unsupported product behavior.
- [ ] Watch a key sequence muted, then with narration: it still reads from action to result, reveals land on cue, and holds are long enough.
- [ ] Each product mark matches its verified source asset, is unaltered, has clear space and a nearby label, and is allowed in that placement. The clean and captioned cuts show the same diagram.
- [ ] Record the font actually used, any omitted mark and its reason, and any diagram or other asset fallback in the handoff. Keep those production notes off screen. Recheck affected shots after any substitution.
