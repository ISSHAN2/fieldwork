const {test}=require('node:test'),assert=require('node:assert/strict');
const {feedFor,discussion,investigate}=require('../lib/signals');
const buffer=require('../api/buffer');
const {operation}=buffer;
test('Medium root, authors and publications use different feeds',()=>{
 const feed=x=>feedFor(new URL('https://'+x));
 assert.equal(feed('medium.com'),'https://medium.com/feed/blog');
 assert.equal(feed('medium.com/@writer'),'https://medium.com/feed/@writer');
 assert.equal(feed('medium.com/feed/design'),'https://medium.com/feed/design');
 assert.equal(feed('example.medium.com'),'https://example.medium.com/feed');
 assert.equal(feed('medium.com.example.org'),null)
});
test('only links on the target domain count as public discussion',async t=>{
 const urls=['https://blog.example.org/a','https://example.org/b','https://fakeexample.org','https://example.org.other.org','javascript:void(0)'];
 t.mock.method(global,'fetch',async()=>({ok:true,json:async()=>({hits:urls.map((url,i)=>({url,objectID:String(i),points:i+1,num_comments:3}))})}));
 const rows=await discussion('example.org');assert.equal(rows.length,2);assert.equal(rows[0].comments,3);assert.match(rows[0].thread,/item\?id=0$/);
 const report=await investigate(new URL('https://example.org'),async()=>{throw Error()});
 assert.equal(report.pages.length,0);assert.equal(report.discussions.length,2);assert.equal(report.articles.length,0)
});
test('unavailable discussion does not erase a website',async t=>{
 t.mock.method(global,'fetch',async()=>{throw Error()});
 const report=await investigate(new URL('https://example.org'),async()=>({pages:[{title:'Home'}]}));
 assert.equal(report.discussionStatus,'rejected');assert.equal(report.pages.length,1)
});
test('Buffer requests require explicit confirmation and a future schedule',()=>{
 const input={channel:'one',text:'Hello "reader"\nSecond line',action:'schedule',time:new Date(Date.now()+3600000).toISOString()};
 assert.throws(()=>operation(input));
 input.confirmed=true;
 assert.match(operation(input),/customScheduled,dueAt:/);
 assert.throws(()=>operation({...input,time:'2001-01-01'}));
 assert.throws(()=>operation({...input,channel:''}));
 assert.throws(()=>operation({...input,text:'  '}));
 assert.match(operation({...input,action:'now'}),/mode:shareNow/);
 assert.doesNotMatch(operation({...input,action:'now'}),/dueAt:/);
 assert.throws(()=>operation({...input,action:'other'}))
});
test('session key forwarded only to Buffer, missing and rejected credentials handled',async t=>{
 const key='Bearer test-only-placeholder',req={method:'POST',headers:{'content-type':'application/json'},body:{action:'channels',organization:'one'}};
 const res={statusCode:200,setHeader(){},status(v){this.statusCode=v;return this},json(v){this.value=v}};
 const mock=t.mock.method(global,'fetch',async(url,o)=>{
 assert.equal(url,'https://api.buffer.com');assert.equal(o.headers.Authorization,key);
 assert.equal(o.redirect,'error');assert.ok(!o.body.includes(key));return {status:401}
 });
 await buffer(req,res);assert.equal(res.statusCode,401);assert.equal(mock.mock.calls.length,0);
 req.headers.authorization=key;await buffer(req,res);assert.equal(res.statusCode,401);
 mock.mock.mockImplementation(async()=>({ok:true,json:async()=>({data:{channels:[{name:'Profile'}]}})}));
 await buffer(req,res);assert.equal(res.value.channels[0].name,'Profile')
});
test('a mutation error cannot be treated as a receipt',async t=>{
 const req={method:'POST',headers:{'content-type':'application/json',authorization:'Bearer dummy-key-only'},body:{action:'now',channel:'c1',confirmed:true,text:'Test'}};
 const res={setHeader(){},status(v){this.statusCode=v;return this},json(v){this.value=v}};
 const mock=t.mock.method(global,'fetch',async()=>({ok:true,json:async()=>({data:{createPost:{message:'Missing permission'}}})}));
 await buffer(req,res);assert.equal(res.statusCode,422);assert.equal(res.value.error,'Missing permission');
 mock.mock.mockImplementation(async()=>({ok:true,json:async()=>({data:{createPost:{post:{id:'mock',status:'sent'}}}})}));
 await buffer(req,res);assert.equal(res.value.createPost.post.status,'sent')
});
