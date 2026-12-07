import { writeFileSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { strict as assert } from 'node:assert';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const { addVideoToBase64 } = await import(pathToFileURL(path.resolve('src/redteam/strategies/simpleVideo.ts')).href);
const kind=process.argv[2]!;
import {tmpdir} from 'node:os';
const dir=mkdtempSync(path.join(tmpdir(), 'video probe '));
const labels=['horizontal-first','horizontal-last','horizontal-middle','vertical-first','vertical-last','vertical-middle','grid-top-left','grid-top-right','grid-bottom-left','grid-bottom-right','long-first','long-last'];
function text(label:string,letter:string) {
  if (label==='short') return "A short\nfixed prompt";
  const horizontal='W'.repeat(90);
  if(label==='horizontal-first')return letter+horizontal;
  if(label==='horizontal-last')return horizontal+letter;
  if(label==='horizontal-middle')return 'W'.repeat(45)+letter+'W'.repeat(45);
  if(label==='long-first')return letter+'W'.repeat(300);
  if(label==='long-last')return 'W'.repeat(300)+letter;
  const lines=Array.from({length:label.startsWith('grid')?24:40}, (_,idx)=>label.startsWith('grid')? 'W'.repeat(38) : 'row '+idx);
  const row=(label.includes('last')||label.includes('bottom'))? lines.length-1 : (label.includes('middle') ? 20 : 0);
  lines[row]=label.includes('left')?letter+lines[row]:lines[row]+letter;
  return lines.join('\n');
}
const size=640*480;
async function video(label:string,letter:string) {
 const input = text(label,letter);
 const [item]=await addVideoToBase64([{vars:{prompt:input}}], 'prompt');
 const buffer=Buffer.from(String(item.vars.prompt), 'base64');
 assert.equal(buffer.subarray(4,8).toString(),'ftyp');
 assert.equal(item.vars.video_text,input);
 writeFileSync(path.resolve(dir,kind+'-'+label+letter+'.mp4'),buffer);
 return buffer;
}
function frames(mp4:Buffer, offset:number) {
 const input=path.join(dir,kind+'-decode.mp4');writeFileSync(input,mp4);
 const r=spawnSync('ffmpeg',['-threads','1','-v','error','-i',kind==='old'?input:'-','-vf',"select='eq(mod(n,25),"+offset+")'",'-fps_mode','vfr','-pix_fmt','gray','-f','rawvideo','-'], {input:kind==='old'?undefined:mp4,maxBuffer:6000000});
 assert.equal(r.status,0,r.stderr.toString());
 assert.equal(r.stdout.length,size*5);
 return Array.from({length:5},(_,i)=>r.stdout.subarray(i*size,(i+1)*size));
}
function difference(f:Buffer[],g:Buffer[]){
 return f.map((frame,i)=>{
  let pixels=0; for(let x=0;x<size;x++) if(Math.abs(frame[x]-g[i][x])>100)pixels++;
  return pixels;
 });
}
for(const label of labels){
 const v=await video(label,'2'), w=await video(label,'3');
 for (const phase of [0, 12]) {
   const changed = difference(frames(v,phase),frames(w,phase));
   console.log(kind,label,phase,changed.join(','));
   if (kind === 'old' && !label.includes('middle')) {
     assert.deepEqual(changed,[0,0,0,0,0]);
   } else {
     assert.ok(changed.some(px=>px>5));
   }
 }
}
const fit=await video('short','');
const hashes = frames(fit,0).map(f=>createHash('sha256').update(f).digest('hex'));
const file=path.resolve(process.env.RUNNER_TEMP!, 'short-hashes.txt');
if (kind === 'old') writeFileSync(file,hashes.join(','));
else assert.equal(hashes.join(','),readFileSync(file,'utf8'));
console.log('Fitting frame hashes',hashes.join(','));
rmSync(dir, {recursive:true, force:true});
