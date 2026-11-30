import React, { useEffect, useState } from 'react';
import { openKnowledge } from './client.mjs';
import './knowledge.css';

const errorText = e => e instanceof Error ? e.message : String(e);
const amountLine = xs => (xs || []).map(x => x.amount + ' ' + x.key).join(' + ');

export function KnowledgeDocsLink() {
  const [url, setUrl] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    openKnowledge().then(({kb}) => {
      if (active) setUrl(new URL('llms.txt', kb.bases.docs).href);
    }).catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, []);
  if (import.meta.env.SSG_MD) return <p>独立知识文档的入口由 storage-map.json 中的 docs 地址与 llms.txt 路径组成。</p>;
  return <p>{url ? <a href={url}>打开独立 LLM 知识索引</a> : '独立知识索引位于文档节点的 llms.txt。'} {error && <span role="alert">{error}</span>}</p>;
}

export function KnowledgeSearch() {
  if (import.meta.env.SSG_MD) return <p>在浏览器中使用 MPKB 专用分片查询；机器可读入口为 catalog.json、storage-map.json 与独立 LLM 文档节点。</p>;
  return <SearchPanel />;
}

function SearchPanel() {
  const [kb, setKb] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [pack, setPack] = useState('');
  const [versions, setVersions] = useState([]);
  const [version, setVersion] = useState('');
  const [view, setView] = useState(null);
  const [query, setQuery] = useState('钢锭');
  const [submitted, setSubmitted] = useState('钢锭');
  const [hits, setHits] = useState([]);
  const [selected, setSelected] = useState('');
  const [detail, setDetail] = useState(null);
  const [status, setStatus] = useState('正在加载知识目录……');
  const [error, setError] = useState('');
  const [copyText, setCopyText] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let active = true;
    openKnowledge().then(({kb, catalog}) => {
      if (!active) return;
      setKb(kb); setCatalog(catalog); setPack(catalog.packs[0]?.id || '');
    }).catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!kb || !pack) return;
    let active = true;
    setStatus('正在读取整合包版本……'); setError('');
    kb.versions(pack).then(list => {
      if (!active) return;
      setVersions(list.versions); setVersion(list.latest);
    }).catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, [kb, pack]);

  useEffect(() => {
    if (!kb || !pack || !version) return;
    let active = true;
    setStatus('正在读取版本快照……'); setError('');
    kb.open(pack, version).then(v => { if (active) setView(v); })
      .catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, [kb, pack, version]);

  useEffect(() => {
    if (!kb || !view) return;
    let active = true;
    setHits([]); setSelected(''); setDetail(null); setError('');
    if (!submitted.trim()) { setStatus('输入关键词开始查询。'); return; }
    setStatus('正在检索静态索引……');
    kb.search(view, submitted).then(result => {
      if (!active) return;
      setHits(result); setStatus('找到 ' + result.length + ' 条结果（最多展示 30 条）');
    }).catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, [kb, view, submitted]);

  useEffect(() => {
    if (!kb || !view || !selected) return;
    let active = true;
    setDetail(null); setCopied(false); setCopyText('');
    Promise.all([kb.get(view, selected), kb.recipes(view, selected, 'output'), kb.recipes(view, selected, 'input')])
      .then(([data, outputs, inputs]) => {
        if (active && data) setDetail({data, outputs: outputs.filter(Boolean), inputs: inputs.filter(Boolean)});
      }).catch(e => { if (active) setError(errorText(e)); });
    return () => { active = false; };
  }, [kb, view, selected]);

  function resetSelection() {
    setView(null); setHits([]); setSelected(''); setDetail(null); setError('');
  }
  async function copyContext() {
    const {data, outputs, inputs} = detail;
    const records = [...new Map([data,...outputs,...inputs].map(x => [x.record.key,x])).values()];
    const text = [
      '请基于以下知识回答。当前内容为虚构演示数据，不能当作真实游戏事实。',
      '整合包：' + view.snapshot.pack + ' / ' + view.snapshot.pack_version + ' / r' + view.snapshot.knowledge_revision,
      catalog.notice,
      ...records.map(x => JSON.stringify({record:x.record,source:x.source,url:x.url},null,2)),
    ].join('\n');
    try { await navigator.clipboard.writeText(text); setCopied(true); }
    catch { setCopyText(text); }
  }

  return <div className="mpkb-query rp-not-doc">
    {catalog && <p className="mpkb-muted">{catalog.packs.length} 个演示整合包 · {catalog.stats.snapshots} 个快照 · {catalog.stats.logical_records} 条逻辑记录 / {catalog.stats.unique_records} 条唯一记录</p>}
    <div className="mpkb-fields">
      <label>整合包<select aria-label="整合包" value={pack} disabled={!catalog} onChange={e => { resetSelection(); setVersions([]); setVersion(''); setPack(e.target.value); }}>
        {catalog?.packs.map(p => <option key={p.id} value={p.id}>{p.title}</option>)}
      </select></label>
      <label>版本<select aria-label="版本" value={version} disabled={!versions.length} onChange={e => { resetSelection(); setVersion(e.target.value); }}>
        {versions.map(v => <option key={v.id} value={v.id}>{v.id} · r{v.revision}</option>)}
      </select></label>
      {view && <a href={kb.docs(view)} target="_blank" rel="noreferrer">阅读当前版本 LLM 文档 ↗</a>}
    </div>
    <form className="mpkb-fields" onSubmit={e => { e.preventDefault(); setSubmitted(query.trim()); }}>
      <label className="mpkb-grow">搜索知识<input aria-label="搜索知识" value={query} placeholder="钢锭、加工机、steel 或注册 ID" onChange={e => setQuery(e.target.value)} /></label>
      <button className="mpkb-primary" type="submit" disabled={!view}>查询知识</button>
    </form>
    <p role="status" className="mpkb-muted">{status}</p>
    {error && <p role="alert" className="mpkb-error">查询失败：{error}</p>}
    <div className="mpkb-columns">
      <section aria-label="搜索结果"><h2>搜索结果</h2>
        {hits.map(hit => <button type="button" className="mpkb-result" key={hit.key} aria-pressed={selected===hit.key} onClick={() => setSelected(hit.key)}>
          <strong>{hit.title}</strong><span className="mpkb-muted">{hit.kind} · {hit.key}</span>
        </button>)}
      </section>
      <section aria-label="知识详情" className="mpkb-detail"><h2>知识详情</h2>
        {!detail ? <p className="mpkb-muted">{selected ? '正在读取记录……' : '选择一条搜索结果。'}</p> : <>
          <h3>{detail.data.record.data.title}</h3>
          <code>{detail.data.record.key}</code>
          <p>{detail.data.record.data.text}</p>
          {detail.outputs.length>0 && <><h3>获取配方</h3>{detail.outputs.map(x => <div key={x.record.key} className="mpkb-recipe" data-testid="output-recipe">{amountLine(x.record.data.inputs)} → {amountLine(x.record.data.outputs)}</div>)}</>}
          {detail.inputs.length>0 && <><h3>相关用途</h3>{detail.inputs.map(x => <div key={x.record.key} className="mpkb-recipe">{amountLine(x.record.data.inputs)} → {amountLine(x.record.data.outputs)}</div>)}</>}
          <details><summary>结构化知识</summary><pre>{JSON.stringify(detail.data.record.data,null,2)}</pre></details>
          <p className="mpkb-muted">来源：{detail.data.source?.title || '未知'} · {detail.data.binding.status}</p>
          {detail.data.url && <p><a href={detail.data.url} target="_blank" rel="noreferrer">查看静态知识正文 ↗</a></p>}
          <button className="mpkb-primary" type="button" onClick={copyContext}>{copied ? '已复制' : '复制 AI 上下文'}</button>
          {copyText && <label>请手动复制<textarea readOnly value={copyText} onFocus={e => e.target.select()} /></label>}
        </>}
      </section>
    </div>
  </div>;
}
