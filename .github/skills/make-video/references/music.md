# Music direction and scoring

Read this whenever a video may use music. Music must carry the video's tone. A generic loop, test-tone melody or stock-sounding groove is worse than narration alone; choosing no music is a valid, often better, outcome. These rules sit under the [music rights rules](intake.md#yolo-one-url-then-take-over) and the [mix targets](quality.md#build-stages); they never authorize downloading a track or removing requested narration.

## Choose the source

1. **A track the user supplies.** This is how to use a royalty-free or library track: the user licenses it themselves and supplies the file with its license terms, receipt or a statement that the license covers this use, including edits and the intended channels. Record the title, source, license and any required attribution in the plan and handoff. Edit it to picture: trim and join at phrase or bar boundaries, fade only over the final hold, and loop or rearrange only when the license allows edits. A file in `drop-assets`, a streaming link or the word "free" is still not proof; without permission, ask or omit it.
2. **A verified public-domain work**, with public-domain status for both the composition and the recording.
3. **An original score composed in the project's build** (the default). Generate it from code in `assets/vN/` with no borrowed melodies, samples or loops. Name a genre, instrument or era to describe a sound; never imitate a specific song, a melody or an artist's signature hook.

The agent never searches for, downloads or selects third-party tracks itself, including royalty-free and Creative Commons music.

## Write the music brief first

Before writing any audio code, save `work/vN/music-brief.json` and summarize it in the plan. An explicit user description wins, then a theme pack's **Sound** line, then the source's tone and the table below. Fill every field with concrete words, not "upbeat background music":

| Field | What to write |
| --- | --- |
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

## Match the tone

Use these as starting points; adjust them to the brief rather than averaging rows.

| Tone | Tempo | Harmony | Palette and texture | Avoid |
| --- | --- | --- | --- | --- |
| Calm tutorial or walkthrough | 70–90 | Major or Lydian; one chord per bar or slower; add9 and maj7 voicings | Felt or electric piano, warm pad, round bass; sparse plucked eighths, soft shaker at most | Busy hats, hooks under speech, big builds |
| Confident launch or announcement | 100–120 | Major or Mixolydian with a ♭VII lift | Pulsing plucks or arpeggio, tight kick, wide pad; filter opens on reveals, thins to one held chord for the CTA | Drops, risers every four bars, stadium clichés |
| Technical deep dive or architecture | 85–100 | Dorian or suspended chords over a steady ostinato | Muted arpeggio, bass pulse, light ticks; evolve by adding and removing layers | Emotional swells, cheerful major-key bounce |
| Problem, incident or fix | 80–95 | Minor or Aeolian with a low drone, moving to the relative major at the fix | Low pulse and filtered noise, then a warmer pad and brighter keys on the proof | Horror tropes, alarm sounds that resemble UI alerts |
| Warm human or customer story | 70–95 | Major with IV, vi and suspensions | Plucked-string and piano tones, soft string pad, light swing | Bright synthetic edges, relentless pulse |
| Playful consumer or whimsical | 110–130 | Major with chromatic passing tones, staccato | Mallets, pizzicato-style plucks, bouncy bass; syncopated call and response | Cartoon effects under serious information |
| Reflective, serious or executive | 60–80 | Minor or modal, slow harmonic rhythm | Low string-like pad, sparse piano, long reverb | Melodrama, constant crescendos |
| Celebration, milestone or recap | 115–128 | Major, bright voicings; key lift only for the final section | Full groove with claps; end on a hit | Fade-outs that sound unfinished |

## Score to the picture

- **Fit the tempo to the cuts.** Measure the intervals between key storyboard boundaries and choose a BPM within the tone's range so they fall on bar or beat lines: `BPM = 60 × beats / seconds`. If a cut misses the grid by more than about 40 ms, adjust the tempo or the flexible visual slot, never the speech.
- **Change texture at section boundaries**, not mid-sentence: add or remove a layer, change the chord or open a filter where the storyboard changes beat.
- **Leave room for the voice.** While someone is speaking, keep melody out of the 1–4 kHz intelligibility range and away from the voice's pitch range; carry the bed with pad, bass and soft rhythm. Let the motif come forward in the opening, gaps of a second or more, and the ending. Then apply the ducking and level targets in the [quality contract](quality.md#build-stages).
- **Open and close deliberately.** State the motif before or under the first line. Land on the tonic at or just before the final hold and let the last chord ring out. Do not stop mid-phrase or fade an arbitrary loop.

## Compose like a musician

- Write a two- to four-bar motif and develop it: vary its rhythm, transpose it, fragment it, then restate it at the end.
- Use four- and eight-bar phrases. Do not repeat an identical bar more than four times without changing a layer, voicing, register or filter.
- Voice-lead the chords: keep common tones, move other voices by step and use inversions. Spread voicings around C3–C5 above the bass; avoid parallel root-position block triads.
- Keep the bass on roots for strong beats with fifths or approach notes between; keep fundamentals above about 40 Hz.
- Humanize: vary non-drum timing by 3–12 ms and velocity by about 10–15%, and add swing where the tone allows. Seed every random generator for reproducibility.
- Follow the energy map in the brief. Flat loudness from start to finish sounds like a loop.

## Make synthesized instruments sound finished

- Never use a bare sine, square or sawtooth as a finished instrument. Layer two or three oscillators detuned by 3–8 cents, shape them with a low-pass filter and envelope, and give every note an attack and release of at least 5 ms to prevent clicks.
- **Pads:** detuned saws low-passed around 1–3 kHz with a slow attack. **Plucks:** Karplus-Strong. **Keys:** FM or additive partials, with upper partials decaying faster. **Mallets:** a fundamental plus quickly decaying inharmonic partials. Add gentle vibrato only to sustained leads.
- Put the instruments in one shared space: for example, convolve with a 1–2.5 s exponentially decaying stereo-noise impulse with 10–20 ms pre-delay, mixed at about 10–25% wet. Keep kick and bass mono; widen pads and texture modestly.
- High-pass the score at 35–40 Hz, tame harsh highs above about 10 kHz, and use light `tanh` saturation for warmth. Render at 48 kHz in floating point.
- Keep the generator, `score.wav`, `voice.wav` and `mix.wav` in `assets/vN/` so a revision can change one section without recomposing everything.

## Audition and review

1. Before the full render, make two contrasting 15–20 s sketches of the hardest section from the brief, differing in palette or tempo rather than only in level. Mix each with the real narration take.
2. In a guided interview, offer both with the preview as a music choice, plus narration alone. When music is delegated or in YOLO, choose the better one and record why.
3. Listen to the actual mix and record the answers:
   - Describe the music in three words without rereading the brief. Do they match its tone?
   - Does any melody, hit or texture compete with a word?
   - Does anything sound like a test tone, ringtone, demo patch or an obvious loop?
   - Do the changes land on the intended cuts, and does the music end rather than stop?
   - Are there clicks, harsh highs, boomy lows or a lopsided stereo image?

   Back the listening notes with measurements: the score's 1–4 kHz energy during voiced intervals, onset times against the `hits`, and a check that no identical bar repeats more than four times.
4. If a sketch fails, revise the brief or palette once. If the second attempt still fails, deliver narration alone and record the reason. Metering cannot judge tone: when listening is unavailable, report the music as unreviewed and the cut as **Needs review**.

Record the brief, source and rights, both sketches, the choice and reason, and the generator seed in the plan and handoff.
