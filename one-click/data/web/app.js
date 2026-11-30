import { MPKB } from './sdk.mjs';
const $=id=>document.getElementById(id);
const kb=new MPKB(location.href);let view,request=0;
const element=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const status=t=>$('status').textContent=t;
const option=(label,value)=>{const o=element('option',label);o.value=value;return o;};
async function changePack(){
  const token=++request;view=null;$('results').replaceChildren();$('detail').replaceChildren(element('p','请选择知识条目。'));const id=$('pack').value;
  const list=await kb.versions(id);if(token!==request)return;
  $('version').replaceChildren(...list.versions.map(v=>option(v.id+' · r'+v.revision,v.id)));$('version').value=list.latest;await changeVersion();
}
async function changeVersion(){const token=++request;view=null;$('results').replaceChildren();$('detail').replaceChildren(element('p','正在切换版本……'));status('正在读取版本快照……');const next=await kb.open($('pack').value,$('version').value);if(token!==request)return;view=next;$('docs').href=kb.docs(view);$('detail').replaceChildren(element('p','请选择知识条目。'));await search();}
async function search(){if(!view)return;const current=view,token=++request;const q=$('query').value.trim();$('results').replaceChildren();if(!q){status('输入关键词开始查询，例如：钢锭、加工机、steel');return;}status('查询静态分片……');const hits=await kb.search(current,q);if(token!==request)return;status(`找到 ${hits.length} 条结果（最多展示 30 条）`);for(const hit of hits){const b=element('button',undefined,'result');b.type='button';b.append(element('strong',hit.title),element('span',hit.kind+' · '+hit.key,'small'));b.onclick=()=>detail(hit.key).catch(fail);$('results').append(b);}}
async function detail(key){if(!view)return;const current=view,token=++request;const data=await kb.get(current,key);if(token!==request||!data)return;const d=data.record.data,el=$('detail');el.replaceChildren(element('h3',d.title),element('p',key,'small'),element('p',d.text||''));const related=await kb.recipes(current,key);if(token!==request)return;
  if(related.length){el.append(element('h3','获取配方'));for(const r of related){const x=r.record.data;el.append(element('div',x.inputs.map(a=>a.amount+' '+a.key).join(' + ')+' → '+x.outputs.map(a=>a.amount+' '+a.key).join(' + '),'recipe'));}}
  const raw=element('details');raw.append(element('summary','结构化知识'),element('pre',JSON.stringify(d,null,2)));el.append(raw,element('p','来源：'+(data.source?.title||'未知')+' · '+data.binding.status,'small'));
  if(data.url){const a=element('a','查看静态知识正文');a.href=data.url;el.append(a,element('p',''));}
  const b=element('button','复制 AI 上下文','primary');b.type='button';b.onclick=async()=>{const text=`请基于以下知识回答，禁止把演示数据当作真实游戏事实。\n整合包：${current.snapshot.pack} / ${current.snapshot.pack_version} / r${current.snapshot.knowledge_revision}\n${kb.catalog.notice}\n${[data,...related].map(x=>JSON.stringify({record:x.record,source:x.source,url:x.url},null,2)).join('\n')}`;try{await navigator.clipboard.writeText(text);b.textContent='已复制';}catch{const t=element('textarea');t.value=text;el.append(t);t.focus();t.select();b.textContent='请手动复制选中文字';}};el.append(b);
}
function fail(e){console.error(e);status('操作失败：'+e.message);}
$('pack').onchange=()=>changePack().catch(fail);$('version').onchange=()=>changeVersion().catch(fail);$('searchform').onsubmit=e=>{e.preventDefault();search().catch(fail);};
try{const c=await kb.init();$('notice').textContent='演示数据，仅用于验证 MPKB。并非 E6E 真实知识。';$('stats').textContent=`${c.packs.length} 个演示整合包 · ${c.stats.snapshots} 个快照 · ${c.stats.logical_records} 条逻辑知识 / ${c.stats.unique_records} 条唯一记录`;$('pack').replaceChildren(...c.packs.map(p=>option(p.title,p.id)));$('query').value='钢锭';await changePack();}catch(e){fail(e);}
