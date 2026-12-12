const {chromium}=require('playwright');const {spawn}=require('child_process');
(async()=>{const fps=+process.argv[2]||30, ate=+process.argv[3]||0, saida=process.argv[4]||'saida.mp4';
const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+require('path').resolve(process.argv[5]||'exemplo-corinthians.html'));await p.waitForTimeout(500);
const T=ate||await p.evaluate(()=>TOTAL); const N=Math.round(T*fps);
for(const f of [])await p.evaluate(f=>new Promise(r=>{const i=new Image();i.onload=r;i.src=f+'.png'}),f);
const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',String(fps),'-i','-','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',saida],{stdio:['pipe','inherit','inherit']});
for(let k=0;k<N;k++){await p.evaluate(t=>render(t),k/fps);const buf=await p.screenshot({type:'jpeg',quality:88});if(!ff.stdin.write(buf))await new Promise(r=>ff.stdin.once('drain',r));}
ff.stdin.end();await new Promise(r=>ff.on('close',r));await b.close();console.log('ok',N);})();
