// Parse only literal KubeJS recipe call arguments. Never execute pack JS.
import fs from "node:fs";
import path from "node:path";
import {parse} from "acorn";
const root=process.argv[2], files=JSON.parse(fs.readFileSync(0,"utf8"));
const methods=new Set(["shaped","shapeless","smelting","blasting","smoking","campfireCooking","custom"]);
const stats={scripts:files.length,parse_failed:0,recipe_calls:0,unsupported_calls:0,literal_calls:0};
const rows=[];
function walk(node,fn){
  if(!node||typeof node!=="object")return;
  if(Array.isArray(node)){for(const x of node)walk(x,fn);return}
  if(typeof node.type==="string")fn(node);
  for(const [k,v] of Object.entries(node))if(!["loc","start","end"].includes(k)&&v&&typeof v==="object")walk(v,fn)
}
function prop(node){return node?.type==="MemberExpression"&&!node.computed?node.property.name:null}
function value(n,depth=0){
  if(depth>32)throw Error("literal depth");
  if(n?.type==="Literal"&&(n.value===null||["string","boolean","number"].includes(typeof n.value))&&
      (typeof n.value!=="number"||Number.isFinite(n.value)))return n.value;
  if(n?.type==="ArrayExpression")return n.elements.map(x=>value(x,depth+1));
  if(n?.type==="ObjectExpression"){
    const o=Object.create(null);
    for(const p of n.properties){
      if(p.type!=="Property"||p.computed||p.method||p.shorthand||p.kind!=="init")throw Error("nonliteral property");
      const k=p.key.type==="Identifier"?p.key.name:p.key.value;
      if(typeof k!=="string"||Object.hasOwn(o,k))throw Error("bad literal key");
      o[k]=value(p.value,depth+1)
    }
    return o
  }
  // A literal string/count wrapped by these APIs is still only a source
  // declaration. Preserve wrapper meaning instead of evaluating it.
  if(n?.type==="CallExpression"&&n.callee.type==="MemberExpression"&&!n.callee.computed&&
      ["Item","Ingredient"].includes(n.callee.object?.name)&&n.callee.property.name==="of")
    return {$literal_wrapper:n.callee.object.name+".of",args:n.arguments.map(x=>value(x,depth+1))};
  if(n?.type==="CallExpression"&&prop(n.callee)==="toJson"&&!n.arguments.length)
    return {$literal_wrapper:"toJson",args:[value(n.callee.object,depth+1)]};
  throw Error("dynamic expression")
}
for(const file of files){
  let source,ast;
  try{
    const p=path.join(root,file);
    if(!fs.lstatSync(p).isFile()||fs.lstatSync(p).size>4*1024*1024)throw Error("file limit");
    source=fs.readFileSync(p,"utf8");ast=parse(source,{ecmaVersion:"latest",sourceType:"script",locations:true,allowHashBang:true});
  }catch{stats.parse_failed++;continue}
  const seen=new Set();
  walk(ast,n=>{
    if(n.type!=="CallExpression")return;
    let cb=null;
    if(n.callee.type==="Identifier"&&n.callee.name==="onEvent"&&n.arguments[0]?.type==="Literal"&&n.arguments[0].value==="recipes")cb=n.arguments[1];
    if(prop(n.callee)==="recipes"&&n.callee.object?.name==="ServerEvents")cb=n.arguments[0];
    if(!cb||!["ArrowFunctionExpression","FunctionExpression"].includes(cb.type)||cb.params[0]?.type!=="Identifier")return;
    const receiver=cb.params[0].name;
    walk(cb.body,c=>{
      if(c.type!=="CallExpression"||c.callee.type!=="MemberExpression"||c.callee.object?.name!==receiver||!methods.has(prop(c.callee))||seen.has(c.start))return;
      seen.add(c.start);stats.recipe_calls++;
      try{
        const args=c.arguments.map(x=>value(x));
        const raw=source.slice(c.start,c.end);
        if(raw.length>65536)throw Error("declaration budget");
        rows.push({path:file,line:c.loc.start.line,offset:c.start,method:prop(c.callee),args,raw});
        stats.literal_calls++;
      }catch{stats.unsupported_calls++}
    })
  })
}
process.stdout.write(JSON.stringify({stats,rows}));
