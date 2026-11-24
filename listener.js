const http=require('http');
const s=http.createServer((req,res)=>{let b='';req.on('data',c=>b+=c);req.on('end',()=>{console.log('RECEIVED',req.method,req.url,'body=',b);res.end('ok');s.close();process.exit(0);});});
s.listen(52999,'127.0.0.1',()=>console.log('listening 52999'));
setTimeout(()=>{console.log('TIMEOUT no delivery');process.exit(1);},8000);
