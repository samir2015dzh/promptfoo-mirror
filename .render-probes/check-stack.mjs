import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = path.dirname(fileURLToPath(import.meta.url));
const read = (name) => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
const refs = read('refs.json');
const source = 'src/redteam/strategies/simpleVideo.ts';
const tests = 'test/redteam/strategies/';
const video = ['simpleVideo.test.ts', 'simpleVideo.frames.test.ts'];
const image = ['simpleImage.test.ts', 'simpleImage.layout.test.ts'];
const git = (...args) => execFileSync('git', args, { encoding: 'utf8' }).trim();
const blob = (ref, name) => git('rev-parse', refs[ref] + ':' + name);
const run = (...args) => execFileSync(process.execPath, args, { stdio: 'inherit' });
const probe = (filename, mode) => run('--import', 'tsx', path.join(dir, filename), mode);
const cli = (mode) => run(path.join(dir, 'video-cli.mjs'), mode);
const lines = [
  '# Native rendering across the video PRs',
  '',
  'Each row checks out the indicated commit and runs its committed image and video test files. The lockfile is identical across all revisions. FFmpeg exposes the drawtext filter. Every selected case ran.',
  '',
  '| Revision | Commit | Suites | Cases |',
  '| --- | --- | ---: | ---: |',
];
function measure(ref) {
  git('switch', '--quiet', '--detach', refs[ref]);
  assert.equal(git('rev-parse', 'HEAD'), refs[ref]);
  assert.equal(blob(ref, 'package-lock.json'), blob('combined', 'package-lock.json'));
  const paths = [...video, ...image].map(name => tests+name).filter(name => fs.existsSync(name));
  const report = ref+'.json';
  run('node_modules/vitest/vitest.mjs', 'run', '--maxWorkers=1', '--bail=0', '--reporter=default', '--reporter=json', '--outputFile='+path.join(dir,report), ...paths);
  const results = read(report);
  assert.ok(results.success);
  assert.equal(results.numPassedTests, results.numTotalTests);
  lines.push('| '+(ref==='combined'?'Combined':'#'+ref)+' | `'+refs[ref]+'` | '+paths.length+' | '+results.numPassedTests+' |');
}
assert.ok(execFileSync('ffmpeg', ['-filters'], {encoding:'utf8'}).includes('drawtext'));
assert.equal(blob('12970',source),blob('12901',source));
for (const name of [source, ...video.map(n=>tests+n)]) {
  assert.equal(blob('12959',name),blob('combined',name));
}
measure('12970');
measure('12901');
probe('video-frames.mts','before');
cli('before');
measure('12947');
probe('video-frames.mts','after');
cli('after');
probe('video-pages.mts','old');
measure('12959');
probe('video-pages.mts','fixed');
measure('combined');
probe('video-pages.mts','fixed');
probe('video-frames.mts','after');
cli('after');
probe('image-inspect.mts','after');

lines.push('',
  'Git verified that #12970 and #12901 use the same video renderer. The original CLI generated the input bytes for the sample. Under local generation, the original renderer lost percent expressions and treated a newline like the letter n.',
  '',
  'On #12947 and the combined revision the default CLI emitted a 640 × 480, five-second MP4 with 125 frames. Eleven first frames matched the SHA-256 of an independently rendered FFmpeg reference, including backslashes, percent signs and line breaks. The actual missing-executable path returned the original text and cleaned the temporary directory.',
  '',
  '#12947 clipped the ends of oversized prompts. Changing an endpoint digit left every sampled image identical. On #12959 and the combined revision, all twelve variants differed at both sampling offsets. The probes compare horizontal and vertical endpoints and centers, four grid corners and both ends of a 300-character word. Short prompts retained identical decoded frames. The committed tests also verify that each end stays visible for one second. Git verified the same renderer and both video test files at #12959 and the combined revision.',
  '',
  'The combined PNG checks covered 62 wide word endings, emoji, literal markup, multiline input, expanding the canvas and the fallback for a NUL. The per-platform logs include the distinct pixel counts.',
);
fs.writeFileSync(process.env.GITHUB_STEP_SUMMARY, lines.join('\n')+'\n');
