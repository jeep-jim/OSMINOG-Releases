'use strict';

function createMouse65ReviewDecoder(options) {
  "use strict";
  const LIMIT = 16 * 1024 * 1024, CHUNK = 4096, LOG_LIMIT = 64 * 1024 * 1024;
  // The hosted Node collector passes node:zlib.inflateSync. Plain records
  // remain readable when this factory is loaded without Node in a V8 isolate.
  const inflateSync = options?.inflateSync;
  need(inflateSync === undefined || typeof inflateSync === "function", "Invalid zlib dependency");
  const HEX = /^[a-f0-9]{64}$/, NAME = /^[A-Za-z0-9-]+\.json$/;
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  function need(ok, message) { if (!ok) throw new Error("Mouse65 transport: " + message); }
  function bytes(input) {
    need(input instanceof Uint8Array, "Uint8Array required");
    return input;
  }
  function utf8Encode(text) {
    need(typeof text === "string", "UTF-8 input must be text");
    let size = 0;
    for (let i = 0; i < text.length; i++) {
      let cp = text.charCodeAt(i);
      if (cp >= 0xd800 && cp <= 0xdbff) {
        const lo = text.charCodeAt(++i);
        need(lo >= 0xdc00 && lo <= 0xdfff, "Unpaired high surrogate");
        cp = 0x10000 + ((cp - 0xd800) << 10) + lo - 0xdc00;
      } else need(cp < 0xdc00 || cp > 0xdfff, "Unpaired low surrogate");
      size += cp < 0x80 ? 1 : cp < 0x800 ? 2 : cp < 0x10000 ? 3 : 4;
    }
    const out = new Uint8Array(size);
    let at = 0;
    for (let i = 0; i < text.length; i++) {
      let cp = text.charCodeAt(i);
      if (cp >= 0xd800 && cp <= 0xdbff) cp = 0x10000 + ((cp - 0xd800) << 10) + text.charCodeAt(++i) - 0xdc00;
      if (cp < 0x80) out[at++] = cp;
      else if (cp < 0x800) { out[at++] = 0xc0 | (cp >> 6); out[at++] = 0x80 | (cp & 63); }
      else if (cp < 0x10000) { out[at++] = 0xe0 | (cp >> 12); out[at++] = 0x80 | ((cp >> 6) & 63); out[at++] = 0x80 | (cp & 63); }
      else { out[at++] = 0xf0 | (cp >> 18); out[at++] = 0x80 | ((cp >> 12) & 63); out[at++] = 0x80 | ((cp >> 6) & 63); out[at++] = 0x80 | (cp & 63); }
    }
    return out;
  }
  function utf8Decode(input) {
    const data = bytes(input), pieces = [];
    let part = "";
    for (let i = 0; i < data.length;) {
      const first = data[i++]; let cp, count, minimum;
      if (first <= 0x7f) { cp = first; count = 0; minimum = 0; }
      else if (first >= 0xc2 && first <= 0xdf) { cp = first & 31; count = 1; minimum = 0x80; }
      else if (first >= 0xe0 && first <= 0xef) { cp = first & 15; count = 2; minimum = 0x800; }
      else if (first >= 0xf0 && first <= 0xf4) { cp = first & 7; count = 3; minimum = 0x10000; }
      else throw new Error("Mouse65 transport: Invalid UTF-8 leading byte");
      need(i + count <= data.length, "Truncated UTF-8 sequence");
      for (let j = 0; j < count; j++) {
        const next = data[i++]; need((next & 0xc0) === 0x80, "Invalid UTF-8 continuation");
        cp = (cp << 6) | (next & 63);
      }
      need(cp >= minimum && cp <= 0x10ffff && !(cp >= 0xd800 && cp <= 0xdfff), "Noncanonical UTF-8 scalar");
      part += cp <= 0xffff ? String.fromCharCode(cp) :
        String.fromCharCode(0xd800 + ((cp - 0x10000) >> 10), 0xdc00 + ((cp - 0x10000) & 1023));
      if (part.length >= 8192) { pieces.push(part); part = ""; }
    }
    if (part) pieces.push(part);
    const text = pieces.join(""), round = utf8Encode(text);
    need(round.length === data.length && round.every((v, i) => v === data[i]), "UTF-8 round trip differs");
    return text;
  }
  function sha256(input) {
    const data = bytes(input);
    const K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
      0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
      0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
      0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
      0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
      0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
      0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
      0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
    const h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
    const size = Math.ceil((data.length + 9) / 64) * 64, padded = new Uint8Array(size);
    padded.set(data); padded[data.length] = 0x80;
    const bits = data.length * 8, high = Math.floor(bits / 4294967296), low = bits >>> 0;
    for (let i = 0; i < 4; i++) { padded[size-8+i] = (high >>> (24-8*i)) & 255; padded[size-4+i] = (low >>> (24-8*i)) & 255; }
    const w = new Int32Array(64), r = (x, n) => (x >>> n) | (x << (32-n));
    for (let offset = 0; offset < size; offset += 64) {
      for (let i = 0; i < 16; i++) { const p = offset + i*4; w[i] = (padded[p]<<24)|(padded[p+1]<<16)|(padded[p+2]<<8)|padded[p+3]; }
      for (let i = 16; i < 64; i++) {
        const a = w[i-15], b = w[i-2];
        w[i] = (w[i-16] + (r(a,7)^r(a,18)^(a>>>3)) + w[i-7] + (r(b,17)^r(b,19)^(b>>>10))) | 0;
      }
      let [a,b,c,d,e,f,g,k] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (k + (r(e,6)^r(e,11)^r(e,25)) + ((e&f)^(~e&g)) + K[i] + w[i]) | 0;
        const t2 = ((r(a,2)^r(a,13)^r(a,22)) + ((a&b)^(a&c)^(b&c))) | 0;
        k=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
      }
      [a,b,c,d,e,f,g,k].forEach((v,i)=>{h[i]=(h[i]+v)|0;});
    }
    return h.map(v => (v>>>0).toString(16).padStart(8,"0")).join("");
  }
  function base64Decode(text, expectedSize) {
    need(typeof text === "string" && text.length % 4 === 0 &&
      /^[A-Za-z0-9+/]*={0,2}$/.test(text), "Invalid canonical base64");
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const padding = text.endsWith("==") ? 2 : text.endsWith("=") ? 1 : 0;
    need(text.length === 0 || text.length >= 4, "Invalid base64 quartet");
    const size = text.length / 4 * 3 - padding;
    need(size <= LIMIT && (expectedSize === undefined || size === expectedSize), "Base64 decoded size differs");
    if (padding === 2) need((alphabet.indexOf(text[text.length-3]) & 15) === 0, "Nonzero base64 pad bits");
    if (padding === 1) need((alphabet.indexOf(text[text.length-2]) & 3) === 0, "Nonzero base64 pad bits");
    const out = new Uint8Array(size); let at = 0;
    for (let i = 0; i < text.length; i += 4) {
      const n = (alphabet.indexOf(text[i])<<18) | (alphabet.indexOf(text[i+1])<<12) |
        (text[i+2] === "=" ? 0 : alphabet.indexOf(text[i+2])<<6) | (text[i+3] === "=" ? 0 : alphabet.indexOf(text[i+3]));
      if (at < size) out[at++] = (n>>>16)&255;
      if (at < size) out[at++] = (n>>>8)&255;
      if (at < size) out[at++] = n&255;
    }
    return out;
  }
  function base64Encode(input) {
    const data = bytes(input), alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", parts = [];
    let text = "";
    for (let i = 0; i < data.length; i += 3) {
      const n = (data[i]<<16)|((data[i+1]||0)<<8)|(data[i+2]||0);
      text += alphabet[(n>>>18)&63]+alphabet[(n>>>12)&63]+(i+1<data.length?alphabet[(n>>>6)&63]:"=")+(i+2<data.length?alphabet[n&63]:"=");
      if (text.length >= 8192) { parts.push(text); text = ""; }
    }
    if (text) parts.push(text);
    return parts.join("");
  }
  function asciiString(value) {
    let out = '"';
    for (let i = 0; i < value.length; i++) {
      const c = value.charCodeAt(i);
      if (c === 34) out += '\\"';
      else if (c === 92) out += "\\\\";
      else if (c === 8) out += "\\b";
      else if (c === 9) out += "\\t";
      else if (c === 10) out += "\\n";
      else if (c === 12) out += "\\f";
      else if (c === 13) out += "\\r";
      else if (c < 32 || c >= 127) out += "\\u" + c.toString(16).padStart(4,"0");
      else out += value[i];
    }
    return out + '"';
  }
  function scalarCompare(a, b) {
    const x = Array.from(a), y = Array.from(b);
    for (let i=0;i<Math.min(x.length,y.length);i++) {
      const delta=x[i].codePointAt(0)-y[i].codePointAt(0); if(delta) return delta;
    }
    return x.length-y.length;
  }
  class LosslessInteger {
    constructor(lexeme) { this.lexeme = lexeme; Object.freeze(this); }
  }
  function parseStrictJson(text, options = {}) {
    need(typeof text === "string" && text.length > 0 && text.length <= LIMIT, "Bounded nonempty JSON text required");
    const canonical = options.canonical === true, sorted = options.sorted === true;
    const trailingLF = options.trailingLF === true, integersOnly = options.integersOnly === true;
    if (canonical) need(/^[\x00-\x7f]*$/.test(text), "Canonical JSON must be ASCII");
    const end = trailingLF ? text.length-1 : text.length;
    if (trailingLF) need(text[text.length-1] === "\n", "Canonical JSON trailing LF missing");
    let i = 0, nodes = 0, losslessIntegers = 0;
    function white() {
      if (canonical) return;
      while (i < end && (text[i]===" "||text[i]==="\n"||text[i]==="\r"||text[i]==="\t")) i++;
    }
    function string() {
      const start = i; need(text[i++] === '"', "Expected JSON string"); let value = "";
      while (i < end) {
        const c = text[i++], code = c.charCodeAt(0);
        if (c === '"') {
          utf8Encode(value);
          if (canonical) need(text.slice(start,i) === asciiString(value), "Noncanonical JSON string escape");
          return value;
        }
        need(code >= 32, "Unescaped JSON control");
        if (c !== "\\") { value += c; continue; }
        need(i < end, "Truncated JSON escape");
        const e = text[i++], shortcuts = {'"':'"',"\\":"\\","/":"/","b":"\b","f":"\f","n":"\n","r":"\r","t":"\t"};
        if (own(shortcuts,e)) value += shortcuts[e];
        else if (e === "u") {
          const h = text.slice(i,i+4); need(/^[0-9a-fA-F]{4}$/.test(h) && i+4 <= end, "Invalid JSON Unicode escape");
          value += String.fromCharCode(parseInt(h,16)); i += 4;
        } else throw new Error("Mouse65 transport: Invalid JSON escape");
      }
      throw new Error("Mouse65 transport: Unterminated JSON string");
    }
    function value(depth) {
      need(depth <= 128 && ++nodes <= 1000000, "JSON structural bound exceeded"); white();
      const c = text[i];
      if (c === '"') return string();
      if (c === "{") {
        i++; white(); const object = Object.create(null), seen = new Set(); let previous;
        if (text[i] === "}") {i++;return object;}
        for (;;) {
          white(); const key = string();
          need(!seen.has(key), "Duplicate JSON key: " + key); seen.add(key);
          if (sorted && previous !== undefined) need(scalarCompare(previous,key)<0, "Canonical JSON keys are not sorted");
          previous=key; white(); need(text[i++]===":", "JSON object colon missing");
          object[key]=value(depth+1); white();
          if (text[i] === "}") {i++;return object;}
          need(text[i++]===",", "JSON object comma missing");
        }
      }
      if (c === "[") {
        i++;white();const array=[];
        if(text[i]==="]"){i++;return array;}
        for(;;){array.push(value(depth+1));white();if(text[i]==="]"){i++;return array;}need(text[i++]===",","JSON array comma missing");}
      }
      for(const [token,result]of[["true",true],["false",false],["null",null]]) if(text.slice(i,i+token.length)===token){i+=token.length;return result;}
      const match=/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(text.slice(i,end));
      need(match!==null,"Invalid or nonfinite JSON token");
      const token=match[0];i+=token.length;
      if(integersOnly)need(/^-?(?:0|[1-9][0-9]*)$/.test(token)&&token!=="-0","Protocol numbers must be canonical integers");
      const number=Number(token);need(Number.isFinite(number),"Nonfinite JSON number");
      if(number===0 && /[1-9]/.test(token.split(/[eE]/)[0])) throw new Error("Mouse65 transport: JSON number underflows to zero");
      if(Number.isInteger(number)&&!Number.isSafeInteger(number)){losslessIntegers++;return new LosslessInteger(token);}
      return number;
    }
    const parsed=value(0);white();need(i===end,"Trailing, noncompact or invalid JSON material");
    return {value:parsed,losslessIntegers,originalText:text,numberLexemesPreservedInOriginalText:true};
  }
  function object(value) { return value !== null && typeof value === "object" && !Array.isArray(value) && !(value instanceof LosslessInteger); }
  function keys(value, expected, label) {
    need(object(value) && Object.keys(value).length === expected.length && expected.every(k=>own(value,k)), "Unexpected " + label + " keys");
  }
  function positive(value) {return typeof value==="number"&&Number.isSafeInteger(value)&&value>0;}
  function identity(value,label) {
    need(object(value)&&positive(value.size)&&value.size<=LIMIT&&typeof value.sha256==="string"&&HEX.test(value.sha256),"Invalid "+label+" identity");
  }
  function binding(value) {
    keys(value,["sha","runId","attempt"],"source binding");
    need(typeof value.sha==="string"&&/^[a-f0-9]{40}$/.test(value.sha)&&typeof value.runId==="string"&&/^[1-9][0-9]*$/.test(value.runId)&&
      typeof value.attempt==="string"&&/^[1-9][0-9]*$/.test(value.attempt),"Invalid source binding");
  }
  function safePath(path) {
    need(typeof path==="string" && path.length>0 && path.length<=4096 && !/[\x00-\x1f\x7f\\:]/.test(path) && !path.startsWith("/") &&
      path.split("/").every(part=>part!==""&&part!=="."&&part!==".."&&!/[ .]$/.test(part)),"Unsafe raw export path");
    utf8Encode(path);
  }
  function canonicalMetadata(value) {
    if(value===null)return"null";
    if(typeof value==="string")return asciiString(value);
    if(typeof value==="boolean")return value?"true":"false";
    if(typeof value==="number"){need(Number.isSafeInteger(value)&&!Object.is(value,-0),"Metadata integer required");return String(value);}
    if(Array.isArray(value))return"["+value.map(canonicalMetadata).join(",")+"]";
    need(object(value),"Unsupported metadata value");
    return"{"+Object.keys(value).sort(scalarCompare).map(k=>asciiString(k)+":"+canonicalMetadata(value[k])).join(",")+"}";
  }
  function decodeRawRecord(item, path, hash = sha256) {
    keys(item,["size","sha256","encoding","data"],"raw file");
    identity(item,"raw file");
    const packed=item.encoding==="zlib+base64";
    need((packed||item.encoding==="base64")&&typeof item.data==="string"&&item.data.length>0,
         "Byte-preserving base64 raw file required");
    let raw=base64Decode(item.data,packed?undefined:item.size);
    if(packed){
      need(item.size>=1024&&raw.length>0&&raw.length<item.size,"Non-beneficial or undersized zlib record");
      need(typeof inflateSync==="function","Node zlib inflater required for compressed originals");
      // Require exactly one RFC 1950 stream. Node also accepts a valid prefix
      // followed by trailing bytes unless the actual consumed count is checked.
      const result=inflateSync(raw,{info:true,maxOutputLength:Math.min(item.size,LIMIT)});
      need(result?.engine?.bytesWritten===raw.length,"Trailing or unconsumed zlib input");
      raw=bytes(result.buffer);
    }
    need(raw.length===item.size,"Raw member decoded size differs: "+path);
    need(hash(raw)===item.sha256,"Raw member SHA256 differs: "+path);
    return raw;
  }
  function decodeRawBundle(name, value, hash = sha256) {
    need(name==="source-readback-files.json"||name==="publication-readback-files.json","Unexpected raw bundle name");
    const source=name==="source-readback-files.json";
    keys(value,source?["schema","kind","source","files"]:["schema","kind","source","publisher","publisherRun","publisherAttempt","files"],"raw bundle");
    need(value.schema===1&&value.kind===(source?"source-readback-files":"publication-readback-files"),"Unexpected raw bundle schema/kind");
    binding(value.source);
    if(!source)need(typeof value.publisher==="string"&&/^[a-f0-9]{40}$/.test(value.publisher)&&positive(value.publisherRun)&&positive(value.publisherAttempt),"Invalid publisher raw binding");
    need(object(value.files)&&Object.keys(value.files).length>0&&Object.keys(value.files).length<=10000,"Bounded nonempty raw file mapping required");
    // Closed machine partitions, never caller-chosen buckets. Every other
    // path shares the same 16MiB allowance for common records in this bundle.
    // The complete wire transport is separately bounded before this point.
    const parts={primary:0,modern:0,fresh:0,common:0};
    for(const [path,item]of Object.entries(value.files)){
      safePath(path);keys(item,["size","sha256","encoding","data"],"raw file");identity(item,"raw file");
      const part=source&&path.startsWith("proofs/windows/")?"primary":
        source&&path.startsWith("proofs/windows-modern/")?"modern":
        !source&&path.startsWith("fresh-windows/")?"fresh":"common";
      parts[part]+=item.size;need(parts[part]<=LIMIT,"Raw bundle partition exceeds bound: "+part);
    }
    const result=Object.create(null);let total=0;
    for(const [path,item]of Object.entries(value.files)){
      const raw=decodeRawRecord(item,path,hash);
      total+=raw.length;
      const text=utf8Decode(raw), row={size:raw.length,sha256:item.sha256,text,encoding:"utf-8"};
      if(path.endsWith(".json")){
        const parsed=parseStrictJson(text);
        row.value=parsed.value;row.losslessIntegers=parsed.losslessIntegers;
      }
      result[path]=row;
    }
    return{kind:value.kind,source:value.source,files:result,totalBytes:total,originalBase64PreservedInTransport:true};
  }
  function decoderHash(callback) {
    const hash=callback===undefined?sha256:callback;need(typeof hash==="function","SHA256 callback must be a function");
    const cases=[[new Uint8Array(0),"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"],
      [utf8Encode("abc"),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"],
      [Uint8Array.from({length:256},(_,i)=>i),"40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880"]];
    for(const [raw,expected]of cases)need(hash(raw)===expected,"SHA256 byte callback known-vector refusal");
    return data=>{const result=hash(data);need(typeof result==="string"&&HEX.test(result),"SHA256 callback output must be lowercase hex");return result;};
  }
  function decodeMouse65ReviewLog(rawLog, options) {
    need(typeof rawLog==="string"&&object(options),"Raw log and explicit options required");
    need(rawLog.length<=LOG_LIMIT,"Terminal log exceeds 64MiB character bound");
    need(Object.keys(options).every(k=>["expectedNames","expectedFileIdentities","maxOutputBytes","sha256"].includes(k)),"Unknown decoder option");
    const expected=options.expectedNames;
    need(Array.isArray(expected)&&expected.length>0&&expected.length<=64&&expected.every(n=>typeof n==="string"&&NAME.test(n)&&n!=="result-manifest.json")&&
      new Set(expected).size===expected.length,"Closed independent expected file list required");
    const maximum=options.maxOutputBytes===undefined?LIMIT:options.maxOutputBytes;
    need(positive(maximum)&&maximum<=LIMIT,"Output limit may only narrow the fixed 16MiB bound");
    const hash=decoderHash(options.sha256), logBytes=utf8Encode(rawLog);
    need(logBytes.length<=LOG_LIMIT,"Terminal log exceeds 64MiB bound");
    const expectedSet=new Set(expected), files=Object.create(null), rawBundles=Object.create(null);
    const pinned=options.expectedFileIdentities;
    if(pinned!==undefined){
      keys(pinned,expected.concat("result-manifest.json"),"external artifact member map");
      for(const name of Object.keys(pinned)){keys(pinned[name],["size","sha256"],"external member");identity(pinned[name],"external member");}
    }
    let active=null, started=false, manifest=null, total=0, frameCount=0;
    const lines=rawLog.split("\n");
    for(let lineNumber=0;lineNumber<lines.length;lineNumber++){
      const terminated=lineNumber<lines.length-1;let line=lines[lineNumber];
      if(terminated&&line.endsWith("\r"))line=line.slice(0,-1);
      line=line.replace(/^(?:\ufeff)?\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z /,"");
      const prefix=/^(MOUSE65_REVIEW_(BEGIN|PART|END|MANIFEST)) (.*)$/.exec(line);
      if(!prefix){
        need(!/MOUSE65_(?:PUBLICATION_)?REVIEW_REFUSED(?: |$)/.test(line),"Review refused marker present");
        const telemetry=/^MOUSE65_(?:PUBLICATION_)?REVIEW_(STAGE|ARCHIVE) (.+)$/.exec(line);
        if(telemetry){need(terminated&&!started,"Telemetry interleaves or follows result frames");continue;}
        need(!line.includes("MOUSE65_REVIEW_")&&!line.includes("MOUSE65_PUBLICATION_REVIEW_"),"Unknown or malformed review marker");
        need(!started||manifest!==null||(!terminated&&line===""),"Noncontiguous result frame block");
        continue;
      }
      need(terminated,"Unterminated protocol line");
      need(manifest===null,"Protocol frame after final manifest");
      const type=prefix[2], parsed=parseStrictJson(prefix[3],{canonical:true,sorted:type==="MANIFEST",integersOnly:true}).value;
      frameCount++;need(frameCount<=Math.ceil(maximum/CHUNK)+3*expected.length+1,"Protocol frame count exceeds bound");
      started=true;
      if(type==="BEGIN"){
        need(active===null,"Nested/overlapping file BEGIN");keys(parsed,["name","size","sha256","parts","encoding"],"BEGIN");
        need(expectedSet.has(parsed.name)&&!own(files,parsed.name),"Unexpected or duplicate BEGIN name");
        identity(parsed,"BEGIN");need(parsed.size<=maximum&&parsed.encoding==="canonical-ascii-json"&&positive(parsed.parts)&&parsed.parts===Math.ceil(parsed.size/CHUNK),"Invalid BEGIN parts/encoding");
        need(total+parsed.size<=maximum,"Complete result exceeds output bound");
        active={name:parsed.name,size:parsed.size,sha256:parsed.sha256,parts:parsed.parts,chunks:[],received:0};
      }else if(type==="PART"){
        keys(parsed,["name","index","data"],"PART");need(active!==null&&parsed.name===active.name,"PART without matching BEGIN");
        need(typeof parsed.index==="number"&&Number.isSafeInteger(parsed.index)&&parsed.index===active.chunks.length&&parsed.index<active.parts,"Noncontiguous or duplicate PART index");
        need(typeof parsed.data==="string"&&/^[\x00-\x7f]*$/.test(parsed.data),"PART content must be ASCII text");
        const count=parsed.index===active.parts-1?active.size-CHUNK*(active.parts-1):CHUNK;
        need(parsed.data.length===count,"PART size differs from fixed 4096 split");
        active.chunks.push(parsed.data);active.received+=parsed.data.length;
      }else if(type==="END"){
        keys(parsed,["name","size","sha256"],"END");
        need(active!==null&&parsed.name===active.name&&parsed.size===active.size&&parsed.sha256===active.sha256,"END differs from BEGIN");
        need(active.chunks.length===active.parts&&active.received===active.size,"Missing PART before END");
        const text=active.chunks.join(""), raw=utf8Encode(text);need(hash(raw)===active.sha256,"Reconstructed file SHA256 differs");
        const data=parseStrictJson(text,{canonical:true,sorted:true,trailingLF:true});
        files[active.name]={size:active.size,sha256:active.sha256,parts:active.parts,encoding:"canonical-ascii-json",
          text,value:data.value,losslessIntegers:data.losslessIntegers};
        if(pinned)need(pinned[active.name].size===active.size&&pinned[active.name].sha256===active.sha256,"External artifact member binding differs: "+active.name);
        total+=active.size;active=null;
      }else{
        need(active===null,"Manifest before current END");keys(parsed,expected,"MANIFEST");
        need(Object.keys(files).length===expected.length&&expected.every(name=>own(files,name)),"Manifest before complete expected file set");
        for(const name of expected){
          keys(parsed[name],["size","sha256","parts","encoding"],"manifest member");
          const row=files[name];need(["size","sha256","parts","encoding"].every(key=>parsed[name][key]===row[key]),"Manifest member differs: "+name);
        }
        manifest=parsed;
      }
    }
    need(started&&active===null&&manifest!==null,"Incomplete result protocol");
    const manifestText=canonicalMetadata(manifest)+"\n",manifestRaw=utf8Encode(manifestText);
    const manifestFile={size:manifestRaw.length,sha256:hash(manifestRaw),text:manifestText};
    if(pinned)need(pinned["result-manifest.json"].size===manifestFile.size&&pinned["result-manifest.json"].sha256===manifestFile.sha256,"External result manifest artifact binding differs");
    for(const name of ["source-readback-files.json","publication-readback-files.json"])if(own(files,name))rawBundles[name]=decodeRawBundle(name,files[name].value,hash);
    return{schema:1,kind:"mouse65-review-transport",transportVerified:true,acceptanceVerified:false,
      externalArtifactMembersVerified:pinned!==undefined,log:{size:logBytes.length,sha256:hash(logBytes)},files,manifest,manifestFile,rawBundles,
      totalBytes:total,originalTextPreserved:true,numberPolicy:"Finite JSON; unsafe integral values retain a LosslessInteger lexeme; original bytes are authoritative."};
  }
  return Object.freeze({decodeMouse65ReviewLog,decodeRawRecord:(item,path)=>decodeRawRecord(item,path),
    decodeRawBundle:(name,value)=>decodeRawBundle(name,value),
    parseStrictJson,utf8Encode,utf8Decode,base64Encode,base64Decode,sha256,canonicalMetadata,
    isLosslessInteger:value=>value instanceof LosslessInteger,limits:Object.freeze({outputBytes:LIMIT,chunkCharacters:CHUNK,logBytes:LOG_LIMIT})});
}

if (typeof module !== 'undefined' && module.exports) module.exports = createMouse65ReviewDecoder(
  typeof require === "function" ? {inflateSync:require("node:zlib").inflateSync} : undefined);
