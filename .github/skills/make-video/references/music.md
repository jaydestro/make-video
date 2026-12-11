# Music direction and scoring

Read this whenever a video may use music. Music must carry the video's tone: every scored video starts from one of the named [music styles](#music-styles), chosen by the user or [selected from the subject](#select-a-style). A generic loop, test-tone melody or stock-sounding groove is worse than narration alone, so narration alone stays available on request and as the fallback when the music fails review. These rules sit under the [music rights rules](intake.md#yolo-one-url-then-take-over) and the [mix targets](quality.md#build-stages); they never authorize downloading a track or removing requested narration.

## Choose the source

1. **A track the user supplies.** This is how to use a royalty-free or library track: the user licenses it themselves and supplies the file with its license terms, receipt or a statement that the license covers this use, including edits and the intended channels. Record the title, source, license and any required attribution in the plan and handoff. Edit it to picture: trim and join at phrase or bar boundaries, fade only over the final hold, and loop or rearrange only when the license allows edits. A file in `drop-assets`, a streaming link or the word "free" is still not proof; without permission, ask or omit it.
2. **A verified public-domain work**, with public-domain status for both the composition and the recording.
3. **An original score composed in the project's build** (the default). Generate it from code in `assets/vN/` with no borrowed melodies, samples or loops. Name a genre, instrument or era to describe a sound; never imitate a specific song, a melody or an artist's signature hook.

The agent never searches for, downloads or selects third-party tracks itself, including royalty-free and Creative Commons music.

## Music styles

Each style is a starting recipe for an original score, not a track. The recipes follow how production-music libraries build cues for these kinds of video. Offer the **Sounds like** words to users; never ask them for tempo, keys or instruments.

| ID | Style | Best for | Sounds like |
| --- | --- | --- | --- |
| `focus` | Focus | Long tutorials, developer walkthroughs, deep dives, demos with dense narration, code or compliance detail | Soft electric-piano chords and a lazy, muffled beat, or just warm pads; calm enough to concentrate over. |
| `tech` | Tech pulse | Cloud, AI, data, security and developer-tool overviews; product screencasts | A ticking synth arpeggio over deep bass and a wide pad: modern, precise and moving forward. |
| `curious` | Curious | Concept explainers, animated diagrams, "how it works" and educational overviews | Light marimba and plucked strings that tick along with each new idea. |
| `launch` | Launch | Announcements, new features, product demos, milestones and recaps | Bright muted-guitar and piano pulse with claps that lift on each reveal and lands on a clean final chord. |
| `turnaround` | Turnaround | Troubleshooting, incidents, migrations, investigations and before-and-after fixes | A low, ticking piano pulse over a held bass note that opens into warm, hopeful chords when the fix lands. |
| `story` | Storyteller | Case studies, customer, founder and community stories, people-centered news | Fingerpicked guitar and felt piano with a soft string pad; warm, sincere and quietly hopeful. |
| `playful` | Playful | Consumer tips, apps, food and lifestyle, light-hearted subjects | Bouncy pizzicato, marimba and ukulele with a wink, ending on a little button. |
| `reflective` | Reflective | Executive briefings, serious news, retrospectives, sensitive or difficult subjects | Slow felt piano and a low cello-like line with plenty of space, almost no beat. |

| ID | Tempo and groove | Harmony | Palette (job) | Energy arc | Avoid |
| --- | --- | --- | --- | --- | --- |
| `focus` | 75–88 BPM; snare on 2 and 4 nudged 10–20 ms late, hats swung 55–60%; or no pulse at 60–75 for the densest material | Rhodes-style maj7, min7 and 9th chords voice-led by step, for example ii7–V9–Imaj7–vi7; sus2 for a floating, neutral bed | Electric piano (harmony), round sub bass (bass), soft kick and brushed snare (pulse), pad (texture); low-pass the bed near 9 kHz | Level 1–2 throughout; no melody under speech, short motif only in gaps and the ending | Vinyl crackle, radio-filter sweeps, hard kicks, and low-mid drones at 250–500 Hz that muffle the voice |
| `tech` | 100–124 BPM; sixteenth-note arpeggio through the chord tones, light electronic drums, half-time drums for scale | Lydian or major with sus2 and add9 over a tonic pedal; occasional chord planing; avoid busy changes | Analogue-style arpeggio (pulse), sub bass on the tonic (bass), warm pad (harmony), soft bell or glassy shimmer (colour) | 2 rising to 3; open the arpeggio filter on reveals, drop to pad and bass under dense lines | Harsh resonant leads and bright hats that collide with sibilants, glitch effects, alarm-like tones |
| `curious` | 95–110 BPM; straight, staccato eighths | Major with add9 and sus4, simple I–vi–IV–V or I–IV movement; a borrowed minor iv for a "hmm" moment | Marimba or kalimba (pulse and motif), pizzicato-style plucks (counter-rhythm), woodblock or shaker (percussion), soft pad (glue) | Steady 2–3; add a colour layer the second time a section plays | Nursery-rhyme melodies, toy sounds for professional subjects, sustained mid-range chords |
| `launch` | 100–128 BPM, starting near 116; straight eighths, light kick, claps on 2 and 4, no swing | Bright major key; I–V–vi–IV with add9 and sus voicings, inverted bass such as V/3 for a stepwise line; no dominant sevenths | Muted plucked-guitar or synth eighths on the root (pulse), electric bass locked to the kick (bass), felt piano hook (melody), string pad (harmony), glockenspiel (colour) | Intro hook, groove, lift, main section; grows 2 to 4 by adding small bright parts, not by getting louder; thins under the CTA; write the final-chord ending first | Drops, constant risers, big cymbal crashes, a wall of sound before the reveal |
| `turnaround` | 90–110 BPM ticking eighths for investigation; 85–100 with a gentle build after the fix | Minor key over a tonic pedal with semitone motion, for example i–♭II/i–i–iv/i; at the fix, move to the relative or parallel major and a sus4 that resolves | Muted piano or pluck ostinato of two or three notes including a semitone (pulse), low drone (bass), filtered noise (texture); then warm pad, piano and light percussion (release) | 2 with steady tension, releasing to 3 at the proof | Horror clusters, booming hits, slow dread without a pulse, sounds resembling real UI alerts |
| `story` | 85–110 BPM with a gentle build; 70–85 with little pulse for personal moments | Two-chord loops sharing common tones, such as IVmaj7–vi7; open voicings and no strong V–I cadence until the outcome | Karplus-Strong fingerpicked guitar (pulse), felt piano (motif), soft string pad (harmony), shaker (percussion) | 1 rising to 3 at the documented outcome | Whistling-ukulele clichés, bright synthetic edges, relentless pulse, telling the viewer how to feel |
| `playful` | 100–120 BPM with a light bounce or swing; above about 125 starts to sound like slapstick | Bright major with chromatic passing chords and borrowed minor turns, for example I–iii–IV–iv | Pizzicato strings and marimba (pulse), ukulele or nylon pluck (off-beat chords), upright bass (bass), glockenspiel and snaps (colour) | Steady 3, dropping to 2 under dense lines; a short pause, then a final "button" hit | Cartoon effects under serious information; this style for security, legal or incident topics |
| `reflective` | 70–85 BPM with little or no pulse | Start the loop on vi, for example vi–IV–I–V, with melody notes that lean and resolve late; or a drifting Imaj7–iii7 pair | Felt piano broken chords (pulse), cello-like legato line (melody in gaps), string pad (harmony), long reverb (space) | 1–2, one gentle swell at most | Melodrama, brass swells, taiko or trailer drums, ticking clocks |

A user description that matches no style becomes a custom music brief built with the same fields; record it as `custom`.

## Select a style

Resolve music in this order: the user's explicit per-video request (a style name or ID, a description, `none` for narration alone, or a [supplied track](#choose-the-source)), then the theme pack's **Sound** line, then selection from the subject. Selection applies to YOLO and briefs with a blank Music field, and picks the recommended style in a guided interview. In YOLO, select without asking; music never removes narration.

1. **Match the kind of video.** Use the viewer promise and article kind locked in the YOLO plan, or the interview template. Pick the style whose **Best for** fits what the viewer is doing: following a task step by step (`focus`), seeing a technical product (`tech`), understanding a concept (`curious`), hearing news (`launch`), fixing a problem (`turnaround`), following people (`story`), being entertained (`playful`) or weighing a serious change (`reflective`).
2. **Check the emotional register.** Read the source's own tone and the audience, not the product name, publisher or marketing adjectives. A register that contradicts the kind wins: an announcement of an outage or layoff is `reflective` or `turnaround`, not `launch`; a playful consumer how-to may be `playful` rather than `focus`; a security feature launch is usually `tech`, not `playful`.
3. **Account for density.** When narration is nearly continuous or the screen carries code, commands or dense diagrams, prefer `focus` or strip the chosen style to pad and bass under speech. Use the low end of the style's tempo range for long videos and the high end for short social cuts.
4. **Record the choice.** In `brief.json`, save `music` with the style ID, its source (`request`, `theme` or `agent`), the cues behind it (kind, register, density) and the runner-up with why it lost. Build the music brief from the style's recipe, then fit the tempo to the cuts.

Revisions keep the version's frozen style unless the handoff asks for a different style or description.

## Write the music brief first

Before writing any audio code, save `work/vN/music-brief.json` and summarize it in the plan. Start from the [selected style](#select-a-style)'s recipe and fold in any user or theme description. Fill every field with concrete words, not "upbeat background music":

| Field | What to write |
| --- | --- |
| `style` | The selected style ID or `custom`, its source and the runner-up, as recorded in `brief.json`. |
| `role` | Bed under narration, featured music for the opening, gaps and ending, a short sting, or the full `music-only` soundtrack. |
| `tone` | Three adjectives drawn from the source and viewer promise, plus one thing it must not feel like. Example: "steady, curious, quietly confident; not an ad jingle." |
| `description` | One plain sentence a musician could play from: genre, lead instruments and feel. Example: "Unhurried felt-piano arpeggios over a warm pad and round sub bass, no drums." |
| `tempo`, `meter` | BPM and meter, fitted to the picture as described below. |
| `key`, `harmony` | Key and mode, plus the chord progression or harmonic vocabulary. |
| `palette` | Three to five instruments, each with its register and job (bass, harmony, motif, pulse, texture). |
| `form` | Sections mapped to storyboard beats with start/end times and a 1–5 energy level each. |
| `hits` | Cuts, reveals or the proof moment that the music should mark, with times. |
| `ending` | How it resolves on the final hold. |
| `avoid` | Specific traps for this video, such as busy hi-hats under dense narration. |

## Score to the picture

- **Fit the tempo to the cuts.** Measure the intervals between key storyboard boundaries and choose a BPM within the tone's range so they fall on bar or beat lines: `BPM = 60 × beats / seconds`. If a cut misses the grid by more than about 40 ms, adjust the tempo or the flexible visual slot, never the speech.
- **Change texture at section boundaries**, not mid-sentence: add or remove a layer, change the chord or open a filter where the storyboard changes beat.
- **Leave room for the voice.** While someone is speaking, keep melody out of the 1–4 kHz intelligibility range and away from the voice's pitch range; carry the bed with pad, bass and soft rhythm. Write the score so it still works with the melody muted, and render that bed as its own stem for voiced passages. Scoop the bed by about 3 dB around 1.5–3.5 kHz, keep the 250–500 Hz region uncluttered, and pan mid-range plucks or guitars off center. Let the motif come forward in the opening, gaps of a second or more, and the ending. Then apply the ducking and level targets in the [quality contract](quality.md#build-stages).
- **Follow the story's arc.** In a problem-to-solution video, keep the problem sparse and slightly unresolved, add momentum when the solution appears, and resolve fully for the result or CTA.
- **Open and close deliberately.** Plan the ending first: a clean final chord or the motif's last notes on the final hold, then make the arrangement reach it. State the motif before or under the first line. Do not stop mid-phrase or fade an arbitrary loop.

## Compose like a musician

- Write a two- to four-bar motif and develop it: vary its rhythm, transpose it, fragment it, then restate it at the end.
- Use four- and eight-bar phrases. Do not repeat an identical bar more than four times without changing a layer, voicing, register or filter.
- Voice-lead the chords: keep common tones, move other voices by step and use inversions. Spread voicings around C3–C5 above the bass; avoid parallel root-position block triads.
- Keep the bass on roots for strong beats with fifths or approach notes between; keep fundamentals above about 40 Hz.
- Humanize: vary non-drum timing by 3–12 ms and velocity by about 10–15%, and add swing where the tone allows. Seed every random generator for reproducibility.
- Follow the energy map in the brief. Build energy by adding small parts (a colour layer, a doubled motif, a fuller drum pattern) rather than raising the level, and save the biggest section for the end. Flat density from start to finish sounds like a loop.
- Start every section on a downbeat so sections can be lengthened, shortened or repeated cleanly on revision.

## Make synthesized instruments sound finished

- Never use a bare sine, square or sawtooth as a finished instrument. Layer two or three oscillators detuned by 3–8 cents, shape them with a low-pass filter and envelope, and give every note an attack and release of at least 5 ms to prevent clicks.
- **Pads:** detuned saws low-passed around 1–3 kHz with a slow attack. **Plucks:** Karplus-Strong. **Keys:** FM or additive partials, with upper partials decaying faster. **Mallets:** a fundamental plus quickly decaying inharmonic partials. Add gentle vibrato only to sustained leads.
- Put the instruments in one shared space: for example, convolve with a 1–2.5 s exponentially decaying stereo-noise impulse with 10–20 ms pre-delay, mixed at about 10–25% wet. Keep kick and bass mono; widen pads and texture modestly.
- High-pass the score at 35–40 Hz, tame harsh highs above about 10 kHz, and use light `tanh` saturation for warmth. Render at 48 kHz in floating point.
- Keep the generator, `score.wav`, `voice.wav` and `mix.wav` in `assets/vN/` so a revision can change one section without recomposing everything.

## Audition and review

1. Before the full render, make two contrasting 15–20 s sketches of the hardest section, mixed with the real narration take. When the agent selected the style, sketch the selected style and the runner-up. When the user chose a style or description, sketch two variations of it that differ in palette or tempo, not only in level.
2. In a guided interview, play both with the preview, plus narration alone, and let the user pick. When music is delegated or in YOLO, choose the better sketch and record why; if the runner-up wins, update the recorded style.
3. Listen to the actual mix and record the answers:
   - Describe the music in three words without rereading the brief. Do they match its tone?
   - Does any melody, hit or texture compete with a word?
   - Does anything sound like a test tone, ringtone, demo patch or an obvious loop?
   - Do the changes land on the intended cuts, and does the music end rather than stop?
   - Are there clicks, harsh highs, boomy lows or a lopsided stereo image?

   Back the listening notes with measurements: the score's 1–4 kHz energy during voiced intervals, onset times against the `hits`, and a check that no identical bar repeats more than four times.
4. If a sketch fails, revise the brief or palette once. If the second attempt still fails, deliver narration alone and record the reason. Metering cannot judge tone: when listening is unavailable, report the music as unreviewed and the cut as **Needs review**.

Record the brief, source and rights, both sketches, the choice and reason, and the generator seed in the plan and handoff.
