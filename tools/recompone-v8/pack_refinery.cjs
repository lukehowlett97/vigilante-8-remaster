// Pack one authored Oil Fields panorama into a fresh copy of the 2026 pack.
// Run with Node 22 and sharp. No game process is involved.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const sharp = require('sharp');

function atlasSize(files, root) {
  const sizes = files.map(file => {
    const header = fs.readFileSync(path.join(root, file));
    return [header.readUInt32LE(16)+4, header.readUInt32LE(12)+4];
  }).sort(([w,h],[a,b]) => b-h || a-w);
  for (let size=1024; size<=16384; size=size<8192 ? size*2 : size+1024) {
    let x=0, y=0, row=0;
    for (const [w,h] of sizes) {
      if (x+w>size) { x=0; y+=row; row=0; }
      if (w>size || y+h>size) { y=Infinity; break; }
      x+=w;
      row=Math.max(h,row);
    }
    if (Number.isFinite(y)) return size;
  }
  throw Error('Atlas exceeds the runtime limit');
}

async function main(source, art, out) {
  const key='e7c3e31e3ca1395a', file='images/sky/'+key+'.dds';
  const read = name => JSON.parse(fs.readFileSync(path.join(source,name+'.json')));
  const manifest=read('manifest'), report=read('report');
  const matches=manifest.entries.filter(e => e.image===file);
  assert.equal(matches.length,1);
  assert.deepEqual(matches[0],{key,image:file,x:0,y:0,width:1024,height:368});
  assert.deepEqual(manifest.sources[key],['TERRAIN/OILFIELD.EXP/XBGM']);
  const original=fs.readFileSync(path.join(source,file));
  assert.equal(original.length,128+1024*368*4);
  for(let i=131;i<original.length;i+=4) assert.equal(original[i],255);
  const w=2048,h=736;
  const rgb=await sharp(art).resize(w,h,{fit:'cover'}).removeAlpha().toColourspace('srgb').raw().toBuffer();
  assert.equal(rgb.length,w*h*3);
  // Ease the wrapping boundary to a shared value within the quiet margins.
  for(let y=0;y<h;y++) for(let x=0;x<64;x++) {
    const t=x/64, mix=.5*(1-t*t*(3-2*t));
    for(let c=0;c<3;c++) {
      const i=(y*w+x)*3+c, j=(y*w+w-1-x)*3+c;
      const delta=(rgb[j]-rgb[i])*mix;
      rgb[i]=Math.round(rgb[i]+delta);
      rgb[j]=Math.round(rgb[j]-delta);
    }
  }
  const dds=Buffer.alloc(128+w*h*4,255);
  original.copy(dds,0,0,128);
  dds.writeUInt32LE(h,12); dds.writeUInt32LE(w,16); dds.writeUInt32LE(w*4,20);
  for(let i=0;i<w*h;i++) for(let c=0;c<3;c++) dds[128+4*i+c]=rgb[i*3+2-c];
  Object.assign(matches[0],{width:w,height:h});
  report.methods[file]='authored';
  (report.scales??={})[file]=8;
  if(report.materials2026) {
    report.materials2026.sky--;
    report.materials2026.authored=(report.materials2026.authored||0)+1;
  }
  fs.mkdirSync(out);
  fs.cpSync(path.join(source,'images'),path.join(out,'images'),{recursive:true});
  fs.writeFileSync(path.join(out,file),dds);
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report));
  const size=atlasSize(Object.keys(report.methods),out);
  console.log('Atlas side',size);
  fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify(manifest));
}
main(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
