# Slice Shop: make New York-style pizza

[Watch the v4 recipe walkthrough](v4/landscape/burned/video.mp4?raw=true) or [open its handoff](v4/HANDOFF.md). Animated preparation diagrams replace the people stills from [v3](v3/landscape/burned/video.mp4?raw=true). The finished pie and oven insert use [credited CC BY 2.0 media](recipe-media/CREDITS.md). The spoken word turns yellow within a short, anchored caption; the timing comes from phoneme durations for the actual take. Each orientation also has a clean cut, and each MP4 has its own SRT and thumbnail.

**Earlier treatments:** [v1, the diagram-led fold test](v1/landscape/burned/video.mp4?raw=true), and [v2, an illustrated kitchen film](v2/landscape/burned/video.mp4?raw=true), emphasized a characteristic of the finished slice. V3 instead teaches the main task the article promises.

**Source:** J. Kenji López-Alt, [New York-Style Pizza](https://www.seriouseats.com/new-york-style-pizza), Serious Eats; consulted December 3, 2026. V3 uses the recipe card for amounts, order, timing and temperature; the cheese discussion explains the brief freeze. No article photos, logo or music are used.

| Beat | Article basis |
| --- | --- |
| Fold and crust cross-section | “A Perfect New York-Style Pizza Crust”: a lightly folded slice supports its tip; crisp base under a softer, chewy layer. |
| Dough ingredients | Dough comparison: bread flour for structure, sugar for browning, oil for tenderness. |
| Topping and freezer clock | Cheese section: grate full-fat dry mozzarella, leave sauce showing, and freeze the shreds for 15 minutes to delay browning. |

**Production:** GitHub Copilot CLI, `make-video` skill, `gpt-6.2-astra`; thinking (reasoning effort) setting not recorded. V3 uses local Kokoro-82M `am_michael`, with no background music so the amounts and timings stay clear. V1 and v2 used `af_heart`.

**Rebuild on Windows:** From the repository root, with [local voice dependencies and model files](../../voices/README.md), FFmpeg with libass, ffprobe and Segoe UI installed, run `python examples\slice-shop\bench.py v5`. That Python needs Pillow, NumPy and OpenCV (`opencv-python`); the renderer uses the separate `.local\kokoro\env` interpreter for speech. Choose an unused version. `recipe.py` reproduces the v3 photographic treatment, `film.py` the v2 kitchen film, and `render.py` the v1 fold test.
