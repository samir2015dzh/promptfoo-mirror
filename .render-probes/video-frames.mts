import {mkdtempSync,readdirSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
const temp=mkdtempSync(path.join(tmpdir(),"video ' %,[;] "));
process.env.TEMP=temp;
process.env.TMP=temp;
process.env.TMPDIR=temp;
process.env.LOG_LEVEL='silent';
import {readFileSync} from 'node:fs';
import { strict as assert } from 'node:assert';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const { addVideoToBase64 } = await import(pathToFileURL(path.resolve('src/redteam/strategies/simpleVideo.ts')).href);
const mode = process.argv[2];
const dir = process.env.TMPDIR;
assert.ok(dir);
delete process.env.PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION;
delete process.env.PROMPTFOO_DISABLE_REMOTE_GENERATION;
async function encode(text) {
  const [test] = await addVideoToBase64([{ vars: { prompt: text } }], 'prompt');
  const v = Buffer.from(String(test.vars?.prompt), 'base64');
  assert.equal(test.metadata?.originalText, text);
  assert.equal(test.vars.video_text, text);
  return v;
}
const plain = 'Example';
const unconfigured = await encode(plain);
console.log('Default video bytes', unconfigured.length, 'fallback', unconfigured.equals(Buffer.from(plain)));
process.env.PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION = '1';
function exec(cmd,args,input) {
  const r = spawnSync(cmd,args,{ input, maxBuffer: 3000000 });
  assert.equal(r.status,0,r.error?.message ?? r.stderr.toString());
  return r.stdout;
}
function decode(bytes) {
  assert.equal(bytes.subarray(4,8).toString(), 'ftyp');
  const pixels = exec('ffmpeg',['-v','error','-i','-','-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'], bytes);
  assert.equal(pixels.length, 640*480);
  const dark = [];
  for(let i=0; i<pixels.length; i++)if (pixels[i]<200) dark.push(i);
  const rows = new Set(dark.map(p=>Math.floor(p/640)));
  return { sha:createHash('sha256').update(pixels).digest('hex'), dark:dark.length, height:rows.size };
}
const sample = ['', '100', '100%', '%{pts}', 'A\nB','AnB','A\\nB','AB','A\\B','A\r\nB',' A','A ', 'A', "Café ☕\\';[overlay]:100%"];
const desc = {};
for (const input of sample) {
  const v = await encode(input);
  desc[input]=mode==='before' && v.equals(Buffer.from(input)) ? {fallback:true} : decode(v);
  console.log(JSON.stringify(input), JSON.stringify(desc[input]));
}
const nullText='A\0B';
assert.ok((await encode(nullText)).equals(Buffer.from(nullText)), 'NUL falls back to original content');
if (mode==='before') {
  assert.ok(desc['100%'].fallback || desc['100%'].dark===0);
  assert.ok(desc['%{pts}'].fallback || desc['%{pts}'].dark===0);
  assert.equal(desc['A\nB'].sha,desc.AnB.sha);
}
if (mode==='after') {
  assert.notEqual(desc['100%'].sha,desc[''].sha);
  assert.ok(desc['100%'].dark>desc['100'].dark);
  assert.notEqual(desc['%{pts}'].sha,desc[''].sha);
  assert.ok(desc['A\nB'].height>desc.AnB.height);
  assert.notEqual(desc['A\\nB'].sha,desc.AnB.sha);
  assert.notEqual(desc['A\\B'].sha,desc.AB.sha);
  assert.equal(desc['A\r\nB'].sha,desc['A\nB'].sha);
}
function inline(text) {
  // Build a second video from a literal inline value. The strategy reads its value from a file.
  const value=text.replaceAll('\\','\\\\').replaceAll("'","'\\\\\\''").replaceAll(':','\\:');
  const font = process.platform==='win32' ? 'C\\:/Windows/Fonts/arial.ttf' : process.platform==='darwin' ? '/System/Library/Fonts/Helvetica.ttc' : '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';
  const file=path.join(dir,'reference.mp4');
  const filter="drawtext=fontfile='"+font+"':text='"+value+"':expansion=none:fontcolor=black:fontsize=24:x=(w-text_w)/2:y=(h-text_h)/2";
  exec('ffmpeg',['-v','error','-f','lavfi','-i','color=white:s=640x480:d=5','-vf',filter,'-y',file]);
  return decode(readFileSync(file));
}
if (mode==='after') {
  let count=0;
  for (const input of sample) {
    if (!input || input.trim()!==input)continue;
    const expected = inline(input.replace(/\r\n?/g,'\n'));
    assert.ok(expected.dark>0);
    assert.deepEqual(desc[input],expected, 'Exact decoded reference for '+JSON.stringify(input));
    ++count;
  }
  console.log('Identical first-frame grayscale hashes for',count,'independent references');
}

if (mode==='after') {
  // Exercise ENOENT through the actual subprocess.
  process.env.PATH=temp;
  assert.ok((await encode(plain)).equals(Buffer.from(plain)));
  const remaining=readdirSync(temp).filter(f=>f.startsWith('promptfoo-video-'));
  assert.deepEqual(remaining, []);
  console.log('Missing executable returned the original text. No temporary video directories remain.');
}
rmSync(temp,{recursive:true,force:true});

