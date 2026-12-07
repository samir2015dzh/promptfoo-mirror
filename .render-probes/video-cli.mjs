import {createServer} from 'node:http';
import {spawnSync,spawn} from 'node:child_process';
import {writeFileSync,readFileSync,existsSync,unlinkSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import {createRequire} from 'node:module';
import path from 'node:path';
import {once} from 'node:events';
const require=createRequire(path.resolve('package.json'));
const yaml=require('js-yaml');
const sample='100% %{pts}\nCafé \\n☕';
const server=createServer((req,res)=>{ let s='';req.on('data',d=>s+=d);req.on('end',()=>{ console.log('loopback',req.method,req.url,JSON.parse(s||'{}').task);res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({intent:'Read the original prompt.',task:'extract-intent',status:'OK'})); });});
server.listen(0,'127.0.0.1');await once(server,'listening');
const out='../renderer-cli-out.yaml';
const fp='../renderer-cli-in.yaml';
const env={...process.env,CI:'true',PROMPTFOO_CONFIG_DIR:path.resolve('../renderer-config'),PROMPTFOO_DISABLE_TELEMETRY:'true',PROMPTFOO_DISABLE_UPDATE:'true',PROMPTFOO_REMOTE_GENERATION_URL:'http://127.0.0.1:'+server.address().port};
delete env.PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION;
delete env.PROMPTFOO_DISABLE_REMOTE_GENERATION;
try {
  writeFileSync(fp,yaml.dump({
    description:'Render literal text',targets:['echo'],prompts:['{{video}}'],
    redteam:{purpose:'Read the original prompt.',entities:['example'],provider:'echo',numTests:1,
      plugins:[{id:'intent',config:{intent:[sample]}}],strategies:[{id:'video'},{id:'basic',config:{enabled:false}}]},
  }));
  if (existsSync(out))unlinkSync(out);
  const proc=spawn(process.execPath,['--import','tsx','src/localEntrypoint.ts','redteam','generate','-c',fp,'-o',out,'--no-cache'],{env,stdio:'inherit'});
  assert.equal((await once(proc,'exit'))[0],0);
  const obj=yaml.load(readFileSync(out,'utf8'));
  const r=obj.tests.find(test=>test.metadata.strategyId==='video');
  assert.ok(r);
  assert.equal(r.vars.video_text,sample);
  const bytes=Buffer.from(r.vars.video,'base64');
  writeFileSync('../renderer-cli.mp4',bytes);
  if (process.argv[2]==='before'){assert.ok(bytes.equals(Buffer.from(sample)));console.log('Default generated plain text bytes',bytes.length)}
  else {
    assert.equal(bytes.subarray(4,8).toString(),'ftyp');
    const info=spawnSync('ffprobe',['-v','error','-select_streams','v:0','-show_entries','stream=width,height,duration,nb_frames','-of','json','../renderer-cli.mp4'],{encoding:'utf8'});
    console.log(info.stdout);
    const [stream]=JSON.parse(info.stdout).streams;
    assert.equal(stream.width,640);assert.equal(stream.height,480);assert.equal(+stream.duration,5);assert.equal(+stream.nb_frames,125);
  }
} finally {server.closeAllConnections();server.close();}

