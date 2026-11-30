// Node hashing adapter over the portable strict parser.
import canonicalize from "canonicalize";
import { createHash } from "node:crypto";
import { checkTree, ProtocolError } from "./json.mjs";
export { loads, checkTree, ProtocolError } from "./json.mjs";
export function canonical(value){
  checkTree(value);
  const result=Buffer.from(canonicalize(value),"utf8");
  if(result.length>16*1024*1024)throw new ProtocolError("canonical byte budget");
  return result;
}
export function sha256(raw){return "sha256:"+createHash("sha256").update(raw).digest("hex")}
export function digest(domain,value){return sha256(canonical({format:"mpks/"+domain+"/1",value}))}
