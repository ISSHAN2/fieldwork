const {test}=require('node:test'),assert=require('node:assert/strict');
const {parseLink,research}=require('../api/research');
test('network routing and private link rejection',()=>{
for(const [url,name] of [['bsky.app/profile/bsky.app','Bluesky'],['mastodon.social/@Mastodon','Mastodon'],['youtu.be/dQw4w9WgXcQ','YouTube'],['www.tiktok.com/@abc/video/123','TikTok'],['x.com/name/status/123','X'],['vimeo.com/123','Vimeo']])assert.equal(parseLink(url)[0],name);
for(const url of ['bsky.app.fake.com/profile/a','https://127.0.0.1','https://x.com@localhost/a/status/1','x.com/name','https://www.youtube.com/watch?v=x'])assert.equal(parseLink(url),undefined)
});
test('exclude replies and reposts, preserve absent views',async t=>{
const post={author:{handle:'org.test'},record:{text:'A useful test'},uri:'at://test/app.bsky.feed.post/xx',likeCount:7};
t.mock.method(global,'fetch',async()=>({ok:true,json:async()=>({feed:[{post},{post,reason:{}},{post:{...post,record:{reply:{},text:'reply'}}}]})}));
const rows=await research(['Bluesky','org.test']);assert.equal(rows.length,1);assert.equal(rows[0].likes,7);assert.equal(rows[0].views,null)
});
