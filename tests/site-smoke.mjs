import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import { chromium } from 'playwright';

const port=8766, root='http://127.0.0.1:'+port, base=root+'/web/';
const server=spawn('python3',['-m','http.server',String(port),'--bind','127.0.0.1','--directory','dist'],{stdio:'ignore'});
let browser;
try {
  for(let i=0;i<40;i++){
    try {if((await fetch(base+'health.json')).ok)break;}catch{}
    await sleep(250);
  }
  for(const path of ['','search.html','guide/overview.html','guide/ai.html','llms.txt','llms-full.txt','catalog.json','storage-map.json','health.json']){
    assert.ok((await fetch(base+path)).ok,'Missing asset: '+path);
  }
  const html=await (await fetch(base)).text();
  assert.ok(html.includes('MPKB')&&html.includes('按版本查询整合包知识'));
  assert.ok((await (await fetch(base+'llms.txt')).text()).includes('Versioned MPKB knowledge'));
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base);
  await page.getByRole('link',{name:'开始查询',exact:true}).click();
  const result=page.getByRole('button',{name:/钢锭（演示）/});
  await result.first().waitFor({timeout:20000});
  await result.first().click();
  await page.getByTestId('output-recipe').filter({hasText:'1 item|demo:carbon'}).waitFor();
  await page.getByLabel('版本',{exact:true}).selectOption('1.0');
  await result.first().waitFor();
  await result.first().click();
  await page.getByTestId('output-recipe').filter({hasText:'2 item|demo:carbon'}).waitFor();
  await page.getByLabel('整合包',{exact:true}).selectOption('demo-tech');
  await result.first().waitFor();
  await result.first().click();
  await page.getByTestId('output-recipe').filter({hasText:'2 item|demo:carbon'}).waitFor();
  await page.getByRole('button',{name:'复制 AI 上下文'}).waitFor();
  const link=await page.getByRole('link',{name:/查看静态知识正文/}).getAttribute('href');
  assert.ok((await fetch(link)).ok);
  assert.deepEqual(errors,[]);
  console.log('PASS: Rspress static HTML, navigation, browser search, pack/version switch, recipe relations, LLM link');
} finally {if(browser)await browser.close();server.kill();}
