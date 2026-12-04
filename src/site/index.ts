const project = Deno.env.get('SUPABASE_URL')!;
const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
const upstream = {apikey:key, Authorization:'Bearer '+key, 'Content-Type':'application/json'};
const origin = 'https://tony-august.github.io';
const cors = {'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Headers':'authorization,content-type','Access-Control-Allow-Methods':'POST,OPTIONS',Vary:'Origin','Cache-Control':'no-store'};
const allowed = new Set(['request','verify','me','grant','logout','course','mail-claim','mail-ack','upload']);
const messages: Record<number,string> = {400:'Проверьте введённые данные.',401:'Код или сеанс недействителен. Запросите новый код.',403:'Недостаточно прав.',429:'Слишком много попыток. Попробуйте позже.',503:'Сервис временно недоступен.'};
function send(data:unknown,status=200){return Response.json(data,{status,headers:cors});}
Deno.serve(async req=>{
  if(req.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
  if(req.headers.has('Origin') && req.headers.get('Origin')!==origin)return send({message:messages[403]},403);
  const op=new URL(req.url).pathname.split('/').pop() || '';
  if(req.method!=='POST'||!allowed.has(op))return send({},404);
  try{
    const reader=req.body?.getReader();
    if(!reader)return send({},400);
    const decoder=new TextDecoder();let raw='',size=0;
    while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>4096){await reader.cancel();return send({},413);}raw+=decoder.decode(value,{stream:true});}
    let body;
    try{body=JSON.parse(raw+decoder.decode());if(!body||typeof body!=='object'||Array.isArray(body))throw 0;}catch{return send({message:messages[400]},400);}
    const token=(req.headers.get('authorization')||'').replace(/^Bearer /i,'');
    const ip=req.headers.get('cf-connecting-ip') || req.headers.get('x-real-ip') || (req.headers.get('x-forwarded-for')||'unknown').split(',').pop()?.trim();
    const res=await fetch(project+'/rest/v1/rpc/august_gateway',{method:'POST',headers:upstream,body:JSON.stringify({op,p:{...body,token,ip}})});
    if(!res.ok)return send({message:messages[503]},503);
    const data=await res.json();
    if(data.error)return send({message:messages[data.error]},data.error);
    if(op==='upload'||op==='course'){
      const upload=op==='upload';
      const pathname=upload?'upload/sign':'sign';
      const signed=await fetch(project+'/storage/v1/object/'+pathname+'/august-course-site/course.json',{method:'POST',headers:upstream,body:JSON.stringify(upload?{}:{expiresIn:90})});
      if(!signed.ok)return send({message:messages[503]},503);
      const obj=await signed.json(); const path=obj.signedURL||obj.url;
      if(typeof path!=='string')return send({message:messages[503]},503);
      return send({url:project+'/storage/v1'+path});
    }
    return send(data);
  }catch{return send({message:messages[503]},503);}
});
