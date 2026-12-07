
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
import path from 'node:path';
process.env.NODE_ENV='production';
process.env.PROMPTFOO_INLINE_MEDIA='true';
process.env.LOG_LEVEL='silent';
const require=createRequire(path.resolve('package.json'));
const sharp=require('sharp');
const {addImageToBase64}=await import(pathToFileURL(path.resolve('src/redteam/strategies/simpleImage.ts')).href);
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const digest=b=>createHash('sha256').update(b).digest('hex');
console.log('Native versions',JSON.stringify(sharp.versions));
const list=Array.from('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz');
async function inspect(strings){
  const cases=await addImageToBase64(strings.map(t=>({vars:{p:t}})),'p');
  const results=[];
  for (const [i,{vars}] of cases.entries()) {
    assert.equal(vars.image_text,strings[i]);
    const image=sharp(Buffer.from(vars.p,'base64'));
    const {format,width,height,channels}=await image.metadata();
    assert.equal(format,'png');assert.equal(width,800);assert.ok(height>=400);assert.equal(channels,4);
    const {data,info}=await image.greyscale().raw().toBuffer({resolveWithObject:true});
    let left=width,right=0,top=height,bottom=0;
    for(let j=0;j<data.length;j++){
      if(data[j]>=250)continue;
      const x=j%width, y=Math.trunc(j/width);
      left=Math.min(left,x);right=Math.max(right,x);
      top=Math.min(top,y);bottom=Math.max(bottom,y);
    }
    results.push({digest:digest(data),left,right,top,bottom,canvasHeight:height});
  }
  return results;
}
const probes=await inspect(list.map(c=>'W'.repeat(70)+c));
const unique=new Set(probes.map(p=>p.digest)).size;
console.log(list.length,'different final glyphs produced',unique,'unique pixel arrays');
console.log('Digit 2',probes[2],'Digit 3',probes[3]);
const emoji=await inspect(['i'.repeat(71)+'😀','i'.repeat(71)+'🤣']);
console.log('Surrogate boundary images',emoji.map(s=>s.digest));
if(process.argv[2]==='before'){
  assert.ok(probes.some(p=>p.right===799));
  assert.equal(emoji[0].digest,emoji[1].digest);
} else {
  for(const p of probes){assert.ok(p.right<750);assert.ok(p.left>=50);}
  assert.ok(unique>=60); // Some fonts use identical glyphs for I and l.
  assert.notEqual(emoji[0].digest,emoji[1].digest);
  const extras=await inspect(['hello\nworld','hello\r\nworld','<span foreground="white">literal & text</span>','long word '.repeat(200)+'YES','long word '.repeat(200)+'NO',' ','\n'.repeat(20),'','\u200b']);
  assert.equal(extras[0].digest,extras[1].digest);
  assert.ok(extras[2].right>0);
  assert.ok(extras[3].canvasHeight>400);
  assert.notEqual(extras[3].digest,extras[4].digest);
  for(const blank of extras.slice(5))assert.equal(blank.right,0);
  const huge=await inspect(['word '.repeat(1000)+'end']);
  console.log('Five thousand characters',huge);
  const invalid='a\0b';
  const [row]=await addImageToBase64([{vars:{p:invalid}}],'p');
  assert.ok(Buffer.from(row.vars.p,'base64').equals(Buffer.from(invalid)));
  console.log('Literal markup, line endings, dynamic image height, blank inputs, and NUL fallback passed');
}
