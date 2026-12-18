// Fixed operations only. A user's bearer token is forwarded once and never persisted.
const literal=v=>JSON.stringify(v);
function operation(b){
 const id=x=>{if(typeof x!=='string'||!/^[-_a-zA-Z0-9:]{1,120}$/.test(x))throw Error();return literal(x)};
 if(b.action==='organizations')return '{account{organizations{id name}}}';
 if(b.action==='channels')return '{channels(input:{organizationId:'+id(b.organization)+'}){id name service}}';
 if(b.action==='performance')return '{posts(input:{organizationId:'+id(b.organization)+',filter:{status:[sent],channelIds:['+id(b.channel)+']},sort:[{field:createdAt,direction:desc}]}){edges{node{id text sentAt externalLink metricsUpdatedAt metrics{type value}}}}}';
 if(!['now','schedule'].includes(b.action)||b.confirmed!==true||typeof b.text!=='string'||!b.text.trim()||b.text.length>10000)throw Error();
 if(b.action==='schedule'&&!(Date.parse(b.time)>Date.now()+60000))throw Error();
 if(b.asset&&!['image','video'].includes(b.asset.type))throw Error();
 const media=b.asset?',assets:[{'+b.asset.type+':{id:'+id(b.asset.id)+'}}]':'';
 const mode=b.action==='now'?'shareNow':'customScheduled,dueAt:'+literal(new Date(b.time).toISOString());
 return 'mutation {createPost(input:{channelId:'+id(b.channel)+',text:'+literal(b.text)+',schedulingType:automatic,mode:'+mode+media+'}){... on PostActionSuccess{post{id status dueAt}} ... on MutationError{message}}}';
}
module.exports=async(req,res)=>{
 res.setHeader('Cache-Control','no-store');
 if(req.method!=='POST'||!/^application\/json/i.test(req.headers['content-type']||''))return res.status(405).json({error:'JSON POST required.'});
 const authorization=req.headers.authorization;
 if(!/^Bearer [^\s]{10,4096}$/.test(authorization||''))return res.status(401).json({error:'Enter a Buffer API key.'});
 let query;try{query=operation(req.body)}catch{return res.status(400).json({error:'Check the channel, caption and date. Choose a time at least two minutes ahead.'})}
 try{
 const response=await fetch('https://api.buffer.com',{method:'POST',headers:{Authorization:authorization,'Content-Type':'application/json'},body:JSON.stringify({query}),redirect:'error',signal:AbortSignal.timeout(12000)});
 if([401,403].includes(response.status))return res.status(401).json({error:'Buffer denied access. Check the key and its scopes.'});
 const result=await response.json();
 if(!response.ok||result.errors?.length||result.data?.createPost?.message)return res.status(422).json({error:result.data?.createPost?.message||'Buffer did not confirm this request. Check permissions and channel requirements in Buffer.'});
 return res.json(result.data)
 }catch{return res.status(502).json({error:'No confirmation from Buffer. Check your Buffer queue before trying again.'})}
};
module.exports.operation=operation;
