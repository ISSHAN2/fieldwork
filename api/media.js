// Proxy small tus chunks only to Buffer's fixed upload origin. Never store keys or media.
const origin='https://uploads.buffer.com';
const enc=value=>Buffer.from(value).toString('base64');
function target(path){
 const u=new URL(path,origin);
 if(u.origin!==origin||u.username||u.password||!/^\/uploads\/[A-Za-z0-9_.~-]+$/.test(u.pathname)||u.search||u.hash)throw Error();
 return u.href
}
module.exports=async(req,res)=>{
 res.setHeader('Cache-Control','no-store');
 const auth=req.headers.authorization,body=req.body;
 if(req.method!=='POST'||!/^application\/json/i.test(req.headers['content-type']||'')||!/^Bearer \S{10,4096}$/.test(auth||'')||body?.confirmed!==true)return res.status(400).json({error:'Confirm delivery before uploading.'});
 try{
 const headers={Authorization:auth,'Tus-Resumable':'1.0.0'};
 const options={headers,redirect:'error',signal:AbortSignal.timeout(26000)};
 let response;
 if(body.start===true){
 if(!Number.isInteger(body.size)||body.size<1||body.size>41943040||!/^[-\w:]{1,120}$/.test(body.organization||'')||!/^(jpeg|png|webp|mp4|webm|mov)$/.test(body.ext))throw Error();
 headers['Upload-Length']=String(body.size);
 headers['Upload-Metadata']='filename '+enc('post.'+body.ext)+',organizationId '+enc(body.organization);
 response=await fetch(origin+'/uploads',{...options,method:'POST'});
 if(response.status!==201||!response.headers.get('location'))throw Error();
 return res.json({upload:target(response.headers.get('location'))})
 }
 if(!Number.isInteger(body.offset)||body.offset<0||body.offset>=41943040||typeof body.data!=='string'||body.data.length>3000000)throw Error();
 const bytes=Buffer.from(body.data,'base64');
 if(!bytes.length||body.offset+bytes.length>41943040)throw Error();
 headers['Content-Type']='application/offset+octet-stream';
 headers['Upload-Offset']=String(body.offset);
 response=await fetch(target(body.upload),{...options,method:'PATCH',body:bytes});
 if(response.status===204)return res.json({offset:Number(response.headers.get('upload-offset'))});
 if(response.status!==200)throw Error();
 const asset=await response.json();
 if(asset.status!=='ready'||!asset.id||!['image','video'].includes(asset.type))throw Error();
 return res.json({asset:{id:asset.id,type:asset.type}})
 }catch{return res.status(422).json({error:'Buffer did not accept the file. Check the format, account and assets:write permission.'})}
};
module.exports.target=target;
