const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const {target}=require('../api/media'),{candidates}=require('../api/peers'),{operation}=require('../api/buffer');
const {parseLink}=require('../api/research');
function tools(){
 const c=vm.createContext({org:{name:'Acme'},URL,document:{addEventListener(){}},setInterval(){}});
 vm.runInContext(fs.readFileSync('studio-web/insights.js','utf8'),c);
 return c
}
test('first visit is empty unless the user explicitly opens the sample',()=>{
 const c=tools();c.org=null;
 assert.equal(c.isNew(),true);vm.runInContext('sampleMode=true',c);assert.equal(c.isNew(),false)
});
test('deduplicate variants while preserving distinct handles',()=>{
 const c=tools(),links=['https://twitter.com/Corp','https://x.com/corp/','https://instagram.com/corp','https://www.instagram.com/corp/','https://www.youtube.com/Corp','https://youtube.com/c/corp','https://youtube.com/@another'];
 assert.equal(c.allProfiles({research:{profiles:links}}).length,4);
 assert.equal(parseLink('youtube.com/@channel')[0],'YouTube channel')
});
test('topic scoring ignores question words and brand names',()=>{
 const top=tools().terms([{title:'How to develop cold storage'},{title:'How Acme improves cold storage'}],'Acme');
 assert.equal(top[0].key,'cold storage');assert.equal(top[0].n,2);assert.ok(!top.some(t=>['how','the','acme'].includes(t.key)))
});
test('date-only items cannot imply a posting hour',()=>{
 const c=tools();const list=Array(6).fill({published_at:'2026-12-15'});
 assert.equal(c.rhythm(list).window,'');assert.ok(c.rhythm(Array(4).fill({published_at:'2026-12-01T12:10:00Z'})).window)
});
test('compare only similar records and keep missing metrics unknown',()=>{
 const c=tools(),posts=[10,20,30,100].map(views=>({views,platform:'Network',brand:'Example',published_at:new Date().toISOString()}));
 assert.equal(c.performanceLead(posts).ratio,5);posts[0].views=null;assert.equal(c.performanceLead(posts),undefined);
 posts[0].views=1000;posts[0].brand='Other';assert.equal(c.performanceLead(posts),undefined)
});
test('company identification requires domain and shared industry or product',()=>{
 const claim=value=>({mainsnak:{datavalue:{value}}});
 const entity=(id,hosts,industry)=>({id,labels:{en:{value:id}},claims:{P856:hosts.map(claim),P452:[claim({id:industry})]}});
 const records={a:entity('Q1',['https://a.org'],'Q100'),b:entity('Q2',['https://b.org','https://b.co'],'Q100'),c:entity('Q3',['https://c.org'],'Q111')};
 assert.equal(candidates(records,'a.org').length,1);assert.equal(candidates(records,'z.org').length,0)
});
test('upload cannot leave the provider or attach unrecognized assets',()=>{
 for(const u of ['https://invalid.org/uploads/asset','https://uploads.buffer.com/other','//wrong.com/uploads/x','/uploads/../other'])assert.throws(()=>target(u));
 assert.equal(target('/uploads/123'),'https://uploads.buffer.com/uploads/123');
 const req={action:'now',channel:'dest',text:'test',confirmed:true};
 for(const type of ['image','video'])assert.match(operation({...req,asset:{type,id:'123'}}),/assets:/);
 assert.throws(()=>operation({...req,asset:{type:'other',id:'123'}}))
});
test('tus upload contract covers creation, intermediate offset and final receipt',async t=>{
 const route=require('../api/media'),req={method:'POST',headers:{authorization:'Bearer test-only-key','content-type':'application/json'}},res={setHeader(){},status(x){this.code=x;return this},json(v){this.value=v}};
 const mock=t.mock.method(global,'fetch',async()=>({status:201,headers:new Headers({location:'/uploads/123'})}));
 await route({...req,body:{confirmed:true,start:true,organization:'id',ext:'mp4',size:8}},res);
 const upload=res.value.upload;assert.ok(upload);const part={confirmed:true,upload,offset:0,data:'dGVzdA=='};
 mock.mock.mockImplementation(async()=>({status:204,headers:new Headers({'upload-offset':'4'})}));
 await route({...req,body:part},res);assert.equal(res.value.offset,4);
 mock.mock.mockImplementation(async()=>({status:200,json:async()=>({status:'ready',type:'video',id:'asset'})}));
 await route({...req,body:{...part,offset:4}},res);assert.equal(res.value.asset.id,'asset')
});

test('a concrete product page outranks the homepage slogan',()=>{
 const c=tools(),result=c.briefEvidence({pages:[{url:'https://example.org/',description:'Welcome to our next generation platform'},{url:'https://example.org/products/',description:'We provide weather alerts, traffic forecasts and air quality data for city planners.'}],offers:['Products','Resources','Weather alerts','Traffic forecasts']},[],'Example');
 assert.match(result.text,/weather alerts/);assert.equal(result.offers.join(','),'Weather alerts,Traffic forecasts')
});
