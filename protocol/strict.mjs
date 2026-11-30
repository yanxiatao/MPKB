// Strict UTF-8 JSON tokenizer/parser before JCS; safe-integer subset.
import canonicalize from "canonicalize";
import { createHash } from "node:crypto";
const MAX_BYTES=16*1024*1024, MAX_DEPTH=64, MAX_NODES=1_000_000;
export class ProtocolError extends Error {}
const fail=msg=>{throw new ProtocolError(msg)};
function checkString(s) {
  for(let i=0;i<s.length;i++){
    const a=s.charCodeAt(i);
    if(a>=0xD800&&a<=0xDBFF){const b=s.charCodeAt(++i);if(!(b>=0xDC00&&b<=0xDFFF))fail("lone surrogate");}
    else if(a>=0xDC00&&a<=0xDFFF)fail("lone surrogate");
  }
}
export function checkTree(value){
  let count=0,stack=[[value,0]];
  while(stack.length){
    const [v,d]=stack.pop();
    if(++count>MAX_NODES||d>MAX_DEPTH)fail("JSON tree budget");
    if(typeof v==="string")checkString(v);
    else if(v===null||typeof v==="boolean"){}
    else if(typeof v==="number"){if(!Number.isSafeInteger(v)||Object.is(v,-0))fail("unsafe integer");}
    else if(Array.isArray(v)){for(let i=0;i<v.length;i++){if(!Object.hasOwn(v,i))fail("sparse array");stack.push([v[i],d+1]);}}
    else if(typeof v==="object"&&[Object.prototype,null].includes(Object.getPrototypeOf(v))){
      for(const k of Object.keys(v)){stack.push([k,d+1],[v[k],d+1]);}
    }else fail("not a safe JSON value");
  }
  return value;
}
export function loads(raw){
  let s;
  if(typeof raw==="string"){checkString(raw);s=raw;if(Buffer.byteLength(s)>MAX_BYTES)fail("JSON byte budget");}
  else if(raw instanceof Uint8Array){
    if(raw.length>MAX_BYTES)fail("JSON byte budget");
    if(raw[0]===0xef&&raw[1]===0xbb&&raw[2]===0xbf)fail("BOM forbidden");
    try{s=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(raw)}catch{fail("invalid UTF-8")}
  }else fail("expected UTF-8 JSON");
  if(s.charCodeAt(0)===0xfeff)fail("BOM forbidden");
  let i=0,n=0;
  function ws(){while(i<s.length&&" \t\r\n".includes(s[i]))i++;}
  function string(){
    const start=i++;let escaped=false;
    while(i<s.length){
      const c=s[i++];
      if(escaped){escaped=false;continue;}
      if(c==="\\"){escaped=true;continue;}
      if(c==='"'){let v;try{v=JSON.parse(s.slice(start,i))}catch{fail("invalid string")}checkString(v);return v;}
    }
    fail("unterminated string");
  }
  function value(d){
    ws();if(++n>MAX_NODES||d>MAX_DEPTH)fail("JSON tree budget");
    const c=s[i];
    if(c==='"')return string();
    if(c==="{"){
      i++;ws();const v=Object.create(null);
      if(s[i]==="}"){i++;return v;}
      while(true){
        ws();if(s[i]!=='"')fail("expected key");
        const k=string();if(Object.hasOwn(v,k))fail("duplicate object key");
        ws();if(s[i++]!==":")fail("expected colon");
        v[k]=value(d+1);ws();const end=s[i++];if(end==="}")return v;if(end!==",")fail("expected comma");
      }
    }
    if(c==="["){
      i++;ws();const v=[];
      if(s[i]==="]"){i++;return v;}
      while(true){v.push(value(d+1));ws();const end=s[i++];if(end==="]")return v;if(end!==",")fail("expected comma");}
    }
    for(const [token,v] of [["true",true],["false",false],["null",null]]){
      if(s.startsWith(token,i)){i+=token.length;return v;}
    }
    const m=/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(s.slice(i));
    if(!m)fail("invalid token");
    i+=m[0].length;
    if(!/^-?(?:0|[1-9][0-9]*)$/.test(m[0])||m[0]==="-0"||m[0].length>17)fail("invalid integer token");
    const v=Number(m[0]);if(!Number.isSafeInteger(v))fail("unsafe integer");return v;
  }
  const v=value(0);ws();if(i!==s.length)fail("trailing bytes");return checkTree(v);
}
export function canonical(value){
  checkTree(value);
  const result=Buffer.from(canonicalize(value),"utf8");
  if(result.length>MAX_BYTES)fail("canonical byte budget");
  return result;
}
export function sha256(raw){return "sha256:"+createHash("sha256").update(raw).digest("hex")}
export function digest(domain,value){return sha256(canonical({format:"mpks/"+domain+"/1",value}))}
