const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const state={document:{addEventListener(){}},crypto:require('node:crypto').webcrypto,URL,sessionStorage:{setItem(){}},localStorage:{setItem(){}},orgs:[],org:null,persistOrgs:()=>true,formMemory:{}};
vm.createContext(state);vm.runInContext(fs.readFileSync('studio-web/flow.js','utf8'),state);
const report={name:'example.org',pages:[{title:'Example: Payments',url:'https://example.org/',description:'Send payments.',actions:['Contact us','Download App ->']},{title:'About',url:'https://example.org/about-us',headline:'About the company'}]};
test('repeat search keeps identity, drafts and existing copy',()=>{
 state.recordResearch(report);const id=state.org.id,data={drafts:[]};
 const d=state.prepareDay(state.org,data,'2026-12-18');assert.equal(d.channel,'LinkedIn');assert.match(d.caption,/Download App →/);assert.equal(d.research_basis.sources[0],report.pages[0].url);
 d.caption='Kept edit';state.recordResearch(report);assert.equal(state.org.id,id);assert.equal(state.prepareDay(state.org,data,'2026-12-18').caption,'Kept edit');
 assert.equal(state.prepareDay(state.org,data,'2026-12-19').research_basis.sources[0],report.pages[1].url);
 assert.equal(state.prepareDay(state.org,data,'2026-12-20'),undefined);assert.equal(data.drafts.length,2)
});
test('different companies have separate source lists',()=>{
 state.recordResearch({name:'Other',pages:[{url:'https://other.org/',title:'Other'}]});assert.equal(state.sourceCards(state.org).length,1);assert.equal(state.orgs.length,2)
});
