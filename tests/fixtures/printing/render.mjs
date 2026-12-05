// Optional zero-package example and release check. The installed skill does not import it.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { writePrintingHandoff } from './handoff.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const corpusPath = path.resolve(here, '..', 'security', 'render-boundaries.json');
const corpus = JSON.parse(readFileSync(corpusPath, 'utf8'));
const safety = JSON.parse(execFileSync(process.env.MAKE_VIDEO_PYTHON ?? 'python',
  [path.resolve(here, '..', '..', '..', '.github', 'skills', 'make-video', 'scripts', 'render_safety.py'),
    corpusPath], { encoding: 'utf8' }));
assert.deepEqual(safety.escaped, corpus.texts.map(case_ => case_.expected));
assert.deepEqual(safety.ass_filters, Object.fromEntries(
  corpus.safe_ass_filenames.map(name => [name, `ass=filename=${name}`])));
const args = process.argv.slice(2);
const language = args[0] ?? 'en';
if (args.length > 1 || !['en', 'ar'].includes(language)) {
  throw new Error('Usage: node tests/fixtures/printing/render.mjs [en|ar]');
}
const project = path.resolve('.local', 'printing');
const output = path.join(project, 'completed');
mkdirSync(output, { recursive: true });
let version = 1;
for (;;) {
  try { mkdirSync(path.join(output, `v${version}`)); break; }
  catch (error) { if (error.code !== 'EEXIST') throw error; version++; }
}
const delivery = path.join(output, `v${version}`);
const cwd = path.join(project, 'assets', `v${version}`);
mkdirSync(path.dirname(cwd), { recursive: true });
mkdirSync(cwd);
const picture = path.join(delivery, 'landscape');
mkdirSync(picture);
const run = (tool, args) => execFileSync(tool, args, { cwd, encoding: 'utf8' }).trim();
const ff = (...args) => run('ffmpeg', ['-nostdin', '-hide_banner', '-v', 'error', '-xerror', ...args]);
const probe = (...args) => JSON.parse(run('ffprobe', ['-v', 'error', '-of', 'json', ...args]));
const srt = readFileSync(path.join(here, `${language}.srt`), 'utf8');
for (const name of ['scenes.ass', 'narration.wav', 'NOTICE.md']) {
  copyFileSync(path.join(here, name), path.join(cwd, name));
}
copyFileSync(path.join(here, `${language}.srt`), path.join(cwd, 'source.srt'));
const wav = path.join(cwd, 'narration.wav');
const [audio] = probe('-show_streams', wav).streams;
assert.equal(Number(audio.duration_ts), 116125 + 154781);
assert.equal(Number(audio.sample_rate), 22050);
const subtitleFilter = "subtitles=source.srt:original_size=1280x720:force_style='FontName=sans-serif,FontSize=14,Outline=1,MarginV=18'";
for (const variant of ['clean', 'burned']) {
  mkdirSync(path.join(picture, variant));
  const mp4 = path.join(picture, variant, 'video.mp4');
  const jpg = path.join(picture, variant, 'thumbnail.jpg');
  ff('-n', '-f', 'lavfi', '-i', 'color=c=0x152634:s=1280x720:r=30',
    '-i', wav, '-map', '0:v:0', '-map', '1:a:0', '-vf',
    variant === 'clean' ? safety.ass_filters['scenes.ass'] : `${safety.ass_filters['scenes.ass']},${subtitleFilter}`,
    '-af', 'apad', '-t', '15', '-c:v', 'libx264', '-preset', 'veryfast',
    '-threads', '2', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', mp4);
  ff('-n', '-ss', '7', '-i', mp4, '-frames:v', '1', '-q:v', '2', jpg);
  const sub = path.join(picture, variant, 'captions.srt');
  copyFileSync(path.join(cwd, 'source.srt'), sub);
  const vtt = path.join(picture, variant, 'captions.vtt');
  ff('-n', '-i', sub, '-c:s', 'webvtt', vtt);
  ff('-i', mp4, '-f', 'null', '-');
  ff('-i', jpg, '-f', 'null', '-');
  const media = probe('-count_frames', '-show_streams', '-show_format', mp4);
  const video = media.streams.find(s => s.codec_type === 'video');
  assert.deepEqual([video.codec_name, video.width, video.height, video.avg_frame_rate,
    Number(video.nb_read_frames)], ['h264', 1280, 720, '30/1', 450]);
  assert.ok(media.streams.some(s => s.codec_name === 'aac'));
  assert.ok(Math.abs(Number(media.format.duration) - 15) <= 1 / 30);
  assert.equal(probe('-show_streams', jpg).streams[0].codec_name, 'mjpeg');
  const packets = probe('-show_packets', sub).packets;
  assert.deepEqual(packets.map(p => [Number(p.pts), Number(p.duration)]), [[0, 5266], [5266, 7020]]);
  assert.equal(readFileSync(sub, 'utf8'), srt);
  assert.deepEqual(probe('-show_packets', vtt).packets.map(p => [p.pts, p.duration]),
    packets.map(p => [p.pts, p.duration]));
}

// Inspect the subtitle band, not the whole scene: only burned should contain text there.
function brightPixels(variant, time) {
  const band = execFileSync('ffmpeg', ['-nostdin', '-v', 'error', '-ss', String(time),
    '-i', path.join(picture, variant, 'video.mp4'), '-vf', 'crop=1280:220:0:500,format=gray',
    '-frames:v', '1', '-f', 'rawvideo', '-'], { cwd });
  let count = 0;
  for (const luma of band) if (luma > 185) count++;
  return count;
}
for (const t of [2, 8]) {
  assert.ok(brightPixels('clean', t) < 20, `Unexpected overlay in clean cut at ${t}s`);
  assert.ok(brightPixels('burned', t) > 400, `Subtitle missing at ${t}s`);
}
const handoff = writePrintingHandoff(delivery, language);
console.log(`Verified ${language} captions, 15 s, 450 frames, H.264/AAC.\nAssets: ${cwd}`);
for (const variant of ['clean', 'burned']) {
  console.log(['video.mp4', 'captions.srt', 'captions.vtt', 'thumbnail.jpg'].map(f => path.join(picture, variant, f)).join('\n'));
}
console.log(`Editable handoff: ${handoff}`);
