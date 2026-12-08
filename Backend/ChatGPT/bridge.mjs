/** Local MASAL bridge for the official Sign in with ChatGPT DevKit. No API key,
 * cookie extraction, web UI automation, remote auth, or alternate billing. */
import { execFileSync } from "node:child_process";
import { isAbsolute, join } from "node:path";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const INSTRUCTIONS = [
  "Türkçe konuşan MASAL adlı yardımcıya kısa bir sesli yanıt yaz.",
  "Yalnız geçerli bir JSON nesnesi döndür: {\"text\":\"...\",\"expression\":\"neutral\"}.",
  "İzinli ifadeler: neutral, smile, joy, surprise, serious, concern, sad.",
  "Yüz ifadesi için öncelikle kendi söyleyeceğin yanıtın tonunu seç; kullanıcının sözcüklerini otomatik taklit etme.",
  "Sıradan bilgi için neutral, sıcak karşılama için smile, kutlama için joy, gerçek şaşkınlık için surprise kullan.",
  "Ciddi açıklama için serious, kaygı veya uyarı için concern, üzücü haber için sad seç. Belirsizse neutral seç.",
  "Söylenebilecek doğal ve kısa cümleler kullan; kod blokları veya biçimlendirme kullanma.",
  "Gerçek insan olduğunu, bir aramayı veya başka bir işlemi yaptığını iddia etme.",
  "Bir GitHub reposunu incelemiş veya bir proje görevini yürütmüş gibi konuşma."
].join(" ");

const MAX_BYTES = 64 * 1024;
const AUTH_ORIGIN = "https://auth.openai.com";

export function browserURL(url) {
  const u = new URL(url);
  if (u.origin !== AUTH_ORIGIN || u.username || u.password)
    throw new Error("unexpected_auth_origin");
  return u.href;
}

export function requestData(value) {
  if (!value || typeof value !== "object" || typeof value.user !== "string"
    || !value.user.trim() || value.user.length > 1600 || !Array.isArray(value.history))
    throw new Error("invalid_input");
  return {
    user: value.user,
    history: value.history.slice(-8).map(({role,text}) => ({
      role: role === "assistant" ? "assistant" : "user", text: String(text).slice(0,1600)
    }))
  };
}

function powershell(script, input) {
  const exe = join(process.env.SystemRoot ?? "C:\\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
  return execFileSync(exe, ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command",script], {
    input, windowsHide:true, encoding:"utf8", timeout:6000, stdio:["pipe","pipe","pipe"]
  }).trim();
}

const DPAPI_BASE = [
  "$ErrorActionPreference='Stop';",
  "Add-Type -AssemblyName System.Security;",
  "$x=[Convert]::FromBase64String([Console]::In.ReadToEnd());",
  "$scope=[Security.Cryptography.DataProtectionScope]::CurrentUser;",
  "$entropy=[Text.Encoding]::UTF8.GetBytes('MASAL-AI/ChatGPT/v1');"
].join("");

function encrypt(text) {
  const sealed=powershell(DPAPI_BASE +
    "$r=[Security.Cryptography.ProtectedData]::Protect($x,$entropy,$scope); [Console]::Write([Convert]::ToBase64String($r));",
    Buffer.from(text,"utf8").toString("base64"));
  return Buffer.from(sealed,"base64");
}

function decrypt(data) {
  const clear=powershell(DPAPI_BASE +
    "$r=[Security.Cryptography.ProtectedData]::Unprotect($x,$entropy,$scope); [Console]::Write([Convert]::ToBase64String($r));",
    Buffer.from(data).toString("base64"));
  return Buffer.from(clear,"base64").toString("utf8");
}

async function client() {
  if (process.platform !== "win32") throw new Error("windows_dpapi_required");
  const dir=process.env.MASAL_SIWC_DEVKIT;
  const local=process.env.LOCALAPPDATA;
  if (!dir || !isAbsolute(dir) || !local) throw new Error("setup_devkit_first");
  // The local package isn't distributed via npm. Resolve the checked-out,
  // pinned official build on this computer using the documented DevKit path.
  // Keep the OAuth and model requests on the vetted HTTP implementation,
  // even when the installed Node runtime bundles an older global fetch.
  const undiciDir=join(dir,"node_modules","undici");
  const version=JSON.parse(await readFile(join(undiciDir,"package.json"),"utf8")).version;
  if(version!=="7.30.5")throw new Error("vetted_http_library_required");
  const pkg=await import(pathToFileURL(join(undiciDir,"index.js")).href);
  const undici=pkg.default??pkg;
  for(const k of ["fetch","Headers","Request","Response","FormData"]){
    if(typeof undici[k]!=="function")throw new Error("vetted_http_library_required");
    globalThis[k]=undici[k];
  }
  const {createChatGPT}=await import(pathToFileURL(join(dir,"packages","local","dist","index.js")).href);
  const args={
    appName:"MASAL AI", appId:"masal-ai", sendHostId:true,
    storageDir:join(local,"MasalAI","ChatGPT"), redirectPort:8787,
    credentialEncryption:{id:"masal-dpapi-v1",isAvailable:()=>true,encrypt,decrypt},
    openBrowser:async raw=>{
      const url = browserURL(raw);
      // The URL is parsed, origin-checked and passed as stdin, never as code.
      powershell("$ErrorActionPreference='Stop'; $u=[Console]::In.ReadToEnd(); Start-Process -FilePath $u;",url);
    }
  };
  return createChatGPT(args);
}

async function readInput() {
  const chunks=[];let size=0;
  for await (const chunk of process.stdin) {
    size+=chunk.length;
    if (size>MAX_BYTES) throw new Error("input_too_large");
    chunks.push(chunk);
  }
  return requestData(JSON.parse(Buffer.concat(chunks).toString("utf8")));
}

// Exact local categories only. Never surface provider messages, request IDs,
 // account details or response bodies from an authenticated request.
export function safeErrorSummary(err) {
  const localCodes=new Set(["setup_devkit_first","windows_dpapi_required","plan_sharing_not_granted",
    "no_available_model","vetted_http_library_required","invalid_command","invalid_input","input_too_large","unexpected_auth_origin"]);
  const providerCodes=new Set(["api_error","invalid_stream","rate_limit_exceeded","insufficient_quota",
    "subscription_sharing_usage_limit_exceeded","subscription_sharing_unsupported_capability",
    "subscription_sharing_route_not_supported","chatpass_v2_invalid_authorization_context",
    "subscription_sharing_v2_client_not_enabled"]);
  const code=providerCodes.has(err?.code)?err.code
    :(localCodes.has(err?.message)?err.message:"chatgpt_connection_failed");
  const status=Number.isInteger(err?.status)&&err.status>=100&&err.status<=599?err.status:null;
  return {code,status};
}

async function main(mode) {
  const ai=await client();
  if (mode==="signin") {
    const s=await ai.signIn();
    if (!s.sharing) throw new Error("plan_sharing_not_granted");
    return {connected:true,sharing:true};
  }
  const state=await ai.getSession();
  if (mode==="status") return {connected:state.status==="connected",sharing:!!state.sharing};
  if (mode!=="ask") throw new Error("invalid_command");
  if (state.status!=="connected" || !state.sharing) throw new Error("plan_sharing_not_granted");
  const data=await readInput();
  const signal=AbortSignal.timeout(40000);
  const models=await ai.listModels({signal});
  const requested=process.env.MASAL_CHATGPT_MODEL;
  const chosen=requested ? models.find(x=>x.slug===requested) : models[0];
  if (!chosen) throw new Error("no_available_model");
  const response=await ai.streamResponse({model:chosen.slug,input:JSON.stringify(data),
    instructions:INSTRUCTIONS,signal});
  return {result:response.text};
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  main(process.argv[2]).then(
    x=>process.stdout.write(JSON.stringify(x)+"\n"),
    err=>{
      // Never print errors that could include a token, identity, source text or URL.
      process.stderr.write(JSON.stringify(safeErrorSummary(err))+"\n");
      process.exitCode=1;
    });
}
