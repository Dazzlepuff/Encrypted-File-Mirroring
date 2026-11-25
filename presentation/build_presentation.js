const pptxgen = require('pptxgenjs');
const sharp = require('sharp');
const fs = require('fs');
const path = require('path');
const narration = require('./narration');

const OUT = __dirname;
const pptx = new pptxgen();
pptx.layout = 'LAYOUT_WIDE';
pptx.author = 'Owen Chilson; Artyom Megega';
pptx.subject = 'Encrypted file mirroring with RSA, AES, Truffle, and Ganache';
pptx.title = 'Encrypted File Mirroring | CSCI 312';
pptx.company = 'CSCI 312';
pptx.lang = 'en-US';
pptx.theme = { headFontFace: 'Arial', bodyFontFace: 'Arial', lang: 'en-US' };
const C = { bg:'F4F2EC', ink:'102B38', muted:'526772', teal:'007F79', mint:'CBECE3', orange:'D96238', pale:'FBE7DB', line:'D5DDD9', white:'FFFFFF', dark:'0D2531', soft:'E9EEEB' };
const W = 13.333333, H = 7.5;
let slide, scene, number = 0;
const scenes = [], notes = [], bounds = [];
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

function rect(x,y,w,h,fill,stroke=fill,r=0) {
  slide.addShape(r ? pptx.ShapeType.roundRect : pptx.ShapeType.rect, {x,y,w,h,rectRadius:r, radius:r,fill:{color:fill},line:{color:stroke,width:0.7},radius:r});
  scene.push(`<rect x="${x*120}" y="${y*120}" width="${w*120}" height="${h*120}" rx="${r*120}" fill="#${fill}" stroke="#${stroke}"/>`);
}
function text(s,x,y,w,h,size=20,color=C.ink,bold=false,opts={}) {
  const lines=String(s).split('\n');
  slide.addText(s,{x,y,w,h,fontFace:opts.mono?'Consolas':'Arial',fontSize:size,color,bold,margin:0,breakLine:false,valign:'top',paraSpaceAfter:0,lineSpacingMultiple:1.08,...opts});
  let anchor=opts.align==='center'?'middle':opts.align==='right'?'end':'start';
  let tx=(x+(anchor==='middle'?w/2:anchor==='end'?w:0))*120;
  scene.push(`<text x="${tx}" y="${y*120+size*1.42}" fill="#${color}" font-family="${opts.mono?'Consolas':'Arial'}" font-size="${size*120/72}" font-weight="${bold?700:400}" text-anchor="${anchor}">${lines.map((l,i)=>`<tspan x="${tx}" dy="${i?size*1.08*120/72:0}">${esc(l)}</tspan>`).join('')}</text>`);
  bounds.push({slide:number,text:s,x,y,w,h,size});
}
function line(x1,y1,x2,y2,color=C.teal,arrow=false,width=2) {
  // PowerPoint line extents must be nonnegative. Put reverse arrows at the start.
  const reverse = x2 < x1 || (x1 === x2 && y2 < y1);
  slide.addShape(pptx.ShapeType.line,{x:Math.min(x1,x2),y:Math.min(y1,y2),w:Math.abs(x2-x1),h:Math.abs(y2-y1),line:{color,width,beginArrowType:arrow&&reverse?'triangle':undefined,endArrowType:arrow&&!reverse?'triangle':undefined}});
  scene.push(`<line x1="${x1*120}" y1="${y1*120}" x2="${x2*120}" y2="${y2*120}" stroke="#${color}" stroke-width="${width*1.6}" ${arrow?`marker-end="url(#arrow-${color})"`:''}/>`);
}
function start(kicker,title,subtitle='',dark=false) {
  number++; slide=pptx.addSlide(); slide.background={color:dark?C.dark:C.bg};
  scene=[`<rect width="1600" height="900" fill="#${dark?C.dark:C.bg}"/>`]; scenes.push(scene);
  rect(.48,.43,.1,.3,C.orange);
  text(kicker.toUpperCase(),.75,.44,11,.25,11,dark?C.mint:C.teal,true,{charSpacing:1.7});
  text(title,.72,.98,12,1.1,34,dark?C.white:C.ink,true);
  if(subtitle) text(subtitle,.75,1.88,11.9,.65,17,dark?'B9CBCF':C.muted);
  line(.75,6.99,12.58,6.99,dark?'38505A':C.line,false,.7);
  text('CSCI 312  /  ENCRYPTED FILE MIRRORING',.75,7.13,10,.18,9,dark?'B9CBCF':C.muted);
  text(String(number).padStart(2,'0')+' / 12',11.5,7.1,1.08,.22,10,dark?C.mint:C.teal,true,{align:'right'});
}
function note(time,source) {
  const script = narration[number-1];
  if (!script) throw new Error('Missing narration for slide '+number);
  slide.addNotes(script); notes.push({slide:number,time,source,text:script});
}
function card(x,y,w,h,label,title,body,fill=C.white) {
  rect(x,y,w,h,fill,fill,.12);
  text(label,x+.22,y+.2,w-.44,.3,11,C.teal,true);
  text(title,x+.22,y+.67,w-.44,.75,23,C.ink,true);
  text(body,x+.22,y+1.55,w-.44,h-1.7,17,C.muted);
}
function band(s,y=6.22,fill=C.mint) {
  rect(.75,y,11.83,.48,fill);
  text(s,.97,y+.1,11.4,.3,15,C.ink,true);
}

start('Final project · Distributed systems','Encrypted file\nmirroring','',true);
text('RSA + AES protection. Automatic updates.\nBlockchain records of confirmed transfers.',.78,3.02,7.2,1.0,25,'CBECE3');
text('Presented by Owen Chilson',.8,5.65,7,.42,18,C.white,true);
text('Project team: Owen Chilson · Artyom Megega',.8,6.1,8,.3,15,'CBECE3');
text('CSCI 312 · Fundamentals of Distributed Systems',.8,6.53,8,.25,12,'B9CBCF');
[['MAIN',3.0],['MIRROR',4.1],['REGISTRY',5.2]].forEach(([t,y],i)=>{rect(9.1,y,3.1,.72,i===1?C.teal:'23414D');text(t,9.35,y+.19,2.6,.3,17,C.white,true);if(i<2)line(10.65,y+.74,10.65,y+1.06,C.mint,true);});
note('1:00','19.pdf, page 19; README.md');

start('01 · Project requirements','Five requirements shape the implementation','The blockchain option is a 10-point project: five requirements worth 2 points each.');
const req=[['01','Remote MAIN server','Authenticated upload service reached over SSH'],['02','Truffle + Ganache','Deploy FileRegistry and connect through Web3'],['03','RSA encrypted transfer','RSA-wrapped AES key protects file delivery'],['04','15–20 minute presentation','Explain implementation methods and approach'],['05','Working demo + deliverables','Continuous updates, source, and setup documentation']];
req.forEach((r,i)=>{let y=2.62+i*.63;rect(.75,y,.48,.42,i<3?C.teal:C.orange);text(r[0],.84,y+.08,.3,.25,12,C.white,true);text(r[1],1.43,y+.03,4.1,.4,19,C.ink,true);text(r[2],5.7,y+.04,6.8,.4,17,C.muted);});
band('Success means proving that remote changes become verified mirror copies.');
note('1:15','19.pdf, page 19');

start('02 · Architecture','Two machines, one confirmed transfer','The desktop runs the client and MIRROR; the Azure VM runs MAIN and Ganache.');
rect(.75,2.65,5.3,2.72,C.white,C.line,.12);rect(7.25,2.65,5.33,2.72,C.white,C.line,.12);
text('WINDOWS DESKTOP',1,2.88,4.8,.3,12,C.teal,true);text('AZURE · csci312-lamp',7.5,2.88,4.8,.3,12,C.teal,true);
text('Upload client',1,3.45,3.9,.4,23,C.ink,true);text('MAIN upload + watcher',7.5,3.45,4.8,.4,23,C.ink,true);
line(6.12,3.72,7.14,3.72,C.orange,true);text('upload',6.14,3.27,1.1,.3,11,C.muted,true);
text('MIRROR receiver',1,4.48,4.4,.4,23,C.ink,true);text('Encrypted snapshot',7.5,4.48,4.7,.4,23,C.ink,true);
line(7.14,4.75,6.12,4.75,C.teal,true);
rect(7.25,5.72,5.33,.65,C.dark);text('Ganache → FileRegistry',7.49,5.9,4.8,.35,19,C.white,true);
text('Verified acknowledgment returns to MAIN.\nMAIN then submits the blockchain transaction.',.97,5.8,5.6,.75,17,C.muted);
line(9.95,5.4,9.95,5.68,C.teal,true);
note('1:45','docs/AZURE.md; main/sender.py; shared/chain_client.py');

start('03 · Deployment','Bring up the system in a repeatable order','Python services + a Truffle-deployed Solidity contract + an SSH connection.');
card(.75,2.65,2.8,3.05,'01 / INSTALL','Dependencies','Python packages\nNode.js packages\nSSH access');
card(3.76,2.65,2.8,3.05,'02 / DEPLOY','Blockchain','Start Ganache\nRun migration\nKeep the artifact');
card(6.77,2.65,2.8,3.05,'03 / PREPARE','Keys + receiver','RSA key pair\nShared ACK key\nStart MIRROR');
card(9.78,2.65,2.8,3.05,'04 / CONNECT','MAIN services','Open SSH tunnel\nStart watcher\nStart upload service');
text('UPLOAD  desktop :18085 → VM :8085     TRANSFER  VM :5050 → desktop :5050',.95,6.04,11.6,.4,16,C.teal,true);
text('Ganache RPC stays on the VM at 127.0.0.1:8545.',.95,6.52,11.6,.3,15,C.muted);
note('1:30','README.md; docs/AZURE.md; requirements.txt; package.json; migrations/2_deploy_registry.js');

start('04 · Automatic synchronization','An upload becomes a stable file snapshot','The watcher reacts to changes and assigns the next confirmed version.');
const steps=[['Upload','Bearer token +\nfilename validation'],['Atomic save','MAIN replaces the\ndestination file'],['Observe','Watchdog events +\n0.6 s debounce'],['Snapshot','Read stable bytes +\ncompute SHA-256']];
steps.forEach((a,i)=>{let x=.75+i*3.02;rect(x,2.9,2.75,1.82,C.white,C.line,.1);text(String(i+1).padStart(2,'0'),x+.2,3.08,.6,.35,14,C.teal,true);text(a[0],x+.2,3.53,2.35,.4,23,C.ink,true);text(a[1],x+.2,4.1,2.4,.62,14,C.muted);if(i<3)line(x+2.78,3.7,x+2.98,3.7,C.teal,true);});
rect(.75,5.2,5.65,.75,C.mint);text('Same hash → skip the transfer',.97,5.43,5.2,.4,20,C.ink,true);
rect(6.65,5.2,5.93,.75,C.pale);text('Changed hash → checkpoint version n + 1',6.87,5.43,5.5,.4,19,C.ink,true);
text('Pending contents are stored in SQLite before sending.',.97,6.35,11,.4,19,C.muted);
note('1:30','main/upload.py; main/watcher.py; shared/files.py');

start('05 · Encryption','AES protects the bytes. RSA protects the key.','A fresh AES-256 key and 12-byte nonce are generated for each encrypted snapshot.');
card(.75,2.7,5.6,2.85,'FILE DATA','AES-256-GCM','Encrypt file contents and authenticate\nthe filename, file ID, version, and digest.',C.white);
card(6.63,2.7,5.95,2.85,'KEY DELIVERY','RSA-3072 + OAEP','Wrap the AES key with MIRROR’s public key.\nMIRROR unwraps it using its private key.',C.white);
rect(.75,5.91,11.83,.72,C.dark);text('TRANSFER  =  metadata  +  wrapped key  +  nonce  +  ciphertext / GCM tag',.98,6.14,11.4,.4,18,C.white,true);
note('1:45','shared/crypto_utils.py; shared/protocol.py');

start('06 · Receiver verification','MIRROR acknowledges only after saving','MAIN validates the acknowledgment before it submits the blockchain transaction.');
[['1','Decrypt','Unwrap AES key; verify GCM tag'],['2','Verify','Compare plaintext SHA-256; check version'],['3','Save','Atomically replace the mirrored file'],['4','Acknowledge','Return HMAC-SHA256 tied to this transfer']].forEach((r,i)=>{let y=2.72+i*.77;rect(.78,y,.52,.52,C.teal);text(r[0],.95,y+.11,.2,.3,17,C.white,true);text(r[1],1.57,y+.07,2.7,.4,23,C.ink,true);text(r[2],4.45,y+.11,7.8,.4,18,C.muted);});
band('ACK fields: status · file ID · version · digest · transfer nonce');
note('1:30','mirror/receiver.py; shared/protocol.py; main/sender.py');

start('07 · Blockchain integration','FileRegistry records the confirmed version','Truffle deploys the contract; Python Web3 submits transactions to Ganache.');
rect(.75,2.7,5.8,3.3,C.dark);
text('FILE REGISTRY',1.02,2.94,5.1,.3,12,C.mint,true);
text('file ID → { digest, version }',1.02,3.57,5.15,.6,20,C.white,true,{mono:true});
text('file ID = SHA-256(filename)\ndigest = SHA-256(file bytes)',1.02,4.43,5.15,.8,18,'CBECE3',false,{mono:true});
text('Only the deploying owner can record updates.',1.02,5.43,5.15,.35,15,'B9CBCF');
text('01   Verify MIRROR’s acknowledgment',6.94,2.98,5.6,.4,20,C.ink,true);
text('02   Call record(fileId, digest)',6.94,3.72,5.6,.4,20,C.ink,true);
text('03   Contract increments version',6.94,4.46,5.6,.4,20,C.ink,true);
text('04   Confirm receipt + read back record',6.94,5.2,5.6,.4,19,C.ink,true);
band('The mapping holds the latest record; Updated events capture each contract update.');
note('1:45','contracts/FileRegistry.sol; shared/chain_client.py; migrations/2_deploy_registry.js');

start('08 · Versions and failure handling','A pending version survives a failed transfer','One immutable snapshot per filename is retained until the chain confirms completion.');
card(.75,2.74,3.76,2.83,'NORMAL UPDATE','v1 → v2','Changed bytes produce a new hash.\nThe next version is checkpointed.');
card(4.79,2.74,3.76,2.83,'MIRROR OFFLINE','Keep pending','Retry the saved snapshot.\nThe chain stays at the last\nconfirmed version.');
card(8.83,2.74,3.75,2.83,'MIRROR RETURNS','Resume + confirm','Receive a valid ACK, record v2,\nthen recheck MAIN for changes.');
band('Unchanged bytes do not create another watcher-driven version.');
note('1:30','main/watcher.py; main/sender.py; shared/chain_client.py');

start('09 · Demonstration evidence','Two versions delivered; version 2 confirmed','Observed on November 24, 2026 · Azure MAIN → desktop MIRROR → FileRegistry');
text('File: desktop-demo-20261124-214222.txt',.97,2.55,11.5,.4,18,C.ink,true,{mono:true});
[['MAIN','Remote uploads','Accepted: 30 bytes → 49 bytes\nMAIN SHA-256 matches version 2.'],['MIRROR','Automatic updates','Saved version 1, then version 2.\nLocal copy hash independently checked.'],['GANACHE','FileRegistry v2','Contract readback reports version 2.\nIts SHA-256 matches MAIN + MIRROR.']].forEach((r,i)=>{let x=.75+i*4.02;rect(x,3.18,3.79,2.05,C.white,C.line,.1);text(r[0],x+.22,3.4,3.35,.3,12,C.teal,true);text(r[1],x+.22,3.9,3.35,.5,22,C.ink,true);text(r[2],x+.22,4.55,3.35,.6,14,C.muted);});
rect(.75,5.58,11.83,.96,C.dark);
text('VERSION 2 · MATCHING SHA-256',.98,5.73,11.3,.25,11,C.mint,true);
text('2295a976d123f7a5c782acca251fb088c33046f6629b6140c7565c73eb8d3504',.98,6.07,11.3,.3,16,C.white,false,{mono:true});
text('Evidence: supplied terminal output + independent desktop file hash checks.',.97,6.7,11.5,.23,11,C.muted);
note('2:00','User-supplied upload, MIRROR, Azure sha256sum, and FileRegistry output; independent Get-FileHash checks of desktop source and mirror files');

start('10 · Scope and limitations','A focused prototype with clear boundaries','The design demonstrates encrypted mirroring and blockchain integration.');
card(.75,2.7,5.77,3.0,'CURRENT SCOPE','One-way file updates','Top-level eligible filenames only\nFiles up to 16 MiB\nNo deletion or subdirectory mirroring\nMIRROR version history is in memory');
card(6.8,2.7,5.78,3.0,'NEXT IMPROVEMENTS','Stronger recovery + proof','Persist MIRROR version history\nAdd automated integration tests\nDefine deletion and rename behavior\nPeriodically recheck mirror contents');
band('Ganache is a local development chain; the application is responsible for verification.');
note('1:15','shared/protocol.py; shared/files.py; main/watcher.py; mirror/receiver.py; test/; package.json');

start('11 · Conclusion','From remote change to confirmed copy','A single workflow connects file events, encryption, receiver verification, and blockchain state.',true);
[['AUTOMATE','Detect stable changes\nand queue versions.'],['PROTECT','Encrypt files; verify\nthe receiver ACK.'],['RECORD','Record the hash\nand confirmed version.']].forEach((r,i)=>{let x=.78+i*4.02;rect(x,2.85,3.76,1.85,'23414D');text(r[0],x+.25,3.1,3.25,.35,14,C.mint,true);text(r[1],x+.25,3.72,3.25,.8,21,C.white,true);});
text('Project team: Owen Chilson · Artyom Megega',.8,5.05,11.8,.35,16,C.mint,true);
text('Final deliverables',.8,5.55,4,.4,23,C.white,true);
text('Source + setup documentation  ·  PowerPoint + narrated recording\nSeparate video of continuous MAIN / MIRROR synchronization',.8,6.08,11.8,.8,19,'CBECE3');
note('1:15','19.pdf, page 19; README.md; project source');

async function main(){
  fs.mkdirSync(path.join(OUT,'previews'),{recursive:true});
  for(const b of bounds) {
    if(b.x<0||b.y<0||b.x+b.w>W+.02||b.y+b.h>H+.02)throw new Error('Out of bounds: '+JSON.stringify(b));
  }
  await pptx.writeFile({fileName:path.join(OUT,'CSCI312_Encrypted_File_Mirroring.pptx')});
  const previews=[];
  for(let i=0;i<scenes.length;i++){
    const markers=[...new Set(Object.values(C))].map(color=>`<marker id="arrow-${color}" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><polygon points="0 0, 7 3.5, 0 7" fill="#${color}"/></marker>`).join('');
    const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900"><defs>${markers}</defs>${scenes[i].join('')}</svg>`;
    const png=await sharp(Buffer.from(svg)).png().toBuffer();
    fs.writeFileSync(path.join(OUT,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),png);
    previews.push({input:await sharp(png).resize(480,270).toBuffer(),left:(i%3)*480,top:Math.floor(i/3)*270});
  }
  await sharp({create:{width:1440,height:1080,channels:3,background:'#ffffff'}}).composite(previews).png().toFile(path.join(OUT,'Slide_Overview.png'));
  fs.writeFileSync(path.join(OUT,'Speaker_Notes.txt'),notes.map(n=>`SLIDE ${n.slide}\n${n.text}`).join('\n\n'+'='.repeat(72)+'\n\n'));
  fs.writeFileSync(path.join(OUT,'Presentation_References.txt'),notes.map(n=>`Slide ${n.slide}: ${n.source}`).join('\n'));
  const words=notes.reduce((a,n)=>a+n.text.split(/\s+/).length,0);
  fs.writeFileSync(path.join(OUT,'presentation_manifest.json'),JSON.stringify({slides:scenes.length,notes:notes.length,presenter:'Owen Chilson',team:['Owen Chilson','Artyom Megega'],notesWords:words,estimatedMinutesAt135WordsPerMinute:Number((words/135).toFixed(1)),notesFormat:'Full spoken narration only; sources stored separately.',pending:[],evidence:'Slide 10: user-supplied terminal output and independent desktop hash checks; not screenshots. Version 2 confirmed by FileRegistry readback.',previewNote:'Previews are generated from the same layout model; they are not a PowerPoint application render.'},null,2));
  console.log('Created 12-slide PowerPoint, embedded notes, text notes, and slide previews.');
}
main().catch(e=>{console.error(e);process.exit(1)});
