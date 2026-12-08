import { createServer } from "node:http";
import { timingSafeEqual } from "node:crypto";
import { pathToFileURL } from "node:url";

const JOB=/^[a-f0-9]{32}$/;
const TTL=4*60*60*1000;
const MAX_JOB=1600;
const MAX_RESPONSE=800;

export function startChannel({port,secret,notify,now=()=>Date.now()}) {
  if (!Number.isInteger(port)||port<0||port>65535||secret.length<32||!/^[\x21-\x7e]+$/.test(secret))
    throw new Error("Invalid local channel configuration");
  const key=Buffer.from("Bearer "+secret);
  const jobs=new Map();
  function prune(){
    for(const [id,job] of jobs) if(now()-job.time>TTL) jobs.delete(id);
    while(jobs.size>29) jobs.delete(jobs.keys().next().value);
  }
  function auth(header){
    const buf=Buffer.from(header??"");
    return buf.length===key.length&&timingSafeEqual(buf,key);
  }
  function send(res,code,data) {
    res.writeHead(code,{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store"});
    res.end(JSON.stringify(data));
  }
  async function body(req) {
    if (!/^application\/json(?:\s*;|$)/i.test(req.headers["content-type"]??"")) throw new Error("content-type");
    const parts=[];let bytes=0;
    for await(const part of req){
      bytes+=part.length;if(bytes>9000) throw new Error("size");parts.push(part);
    }
    return JSON.parse(Buffer.concat(parts).toString("utf8"));
  }
  const http=createServer({requestTimeout:5000,headersTimeout:5000},async(req,res)=>{
    if(!auth(req.headers.authorization)){send(res,401,{error:"unauthorized"});return}
    prune();
    const route=req.url??"";
    if(req.method==="POST"&&route==="/jobs"){
      let request;
      try{request=await body(req)}catch{send(res,400,{error:"invalid_input"});return}
      const {id,text}=request??{};
      if(typeof id!=="string"||!JOB.test(id)||typeof text!=="string"||!text.trim()||text.length>MAX_JOB){
        send(res,400,{error:"invalid_input"});return;
      }
      if(jobs.has(id)){send(res,202,{accepted:true,id});return}
      const item={text:"",time:now(),state:"delivering"};
      jobs.set(id,item);
      try{
        await notify({method:"notifications/claude/channel",params:{
          content:text,meta:{job_id:id}
        }});
        if(item.state==="delivering")item.state="sent";
        send(res,202,{accepted:true,id});
      }catch{
        jobs.delete(id);send(res,503,{error:"channel_unavailable"});
      }
      return;
    }
    const match=route.match(/^\/jobs\/([a-f0-9]{32})$/);
    if(req.method==="GET"&&match){
      const job=jobs.get(match[1]);
      if(!job){send(res,404,{error:"unknown_job"});return}
      send(res,200,{state:job.state,text:job.text});return;
    }
    send(res,404,{error:"not_found"});
  });
  http.listen(port,"127.0.0.1");
  return {
    http,
    reply(id,text,state){
      if(typeof id!=="string"||!JOB.test(id)||typeof text!=="string"||!text.trim()||
        text.length>MAX_RESPONSE||!["running","done","blocked"].includes(state))return false;
      const job=jobs.get(id);if(!job||["done","blocked"].includes(job.state))return false;
      job.text=text;job.state=state;job.time=now();return true;
    }
  };
}

async function run(){
  const {Server}=await import("@modelcontextprotocol/sdk/server/index.js");
  const {StdioServerTransport}=await import("@modelcontextprotocol/sdk/server/stdio.js");
  const {ListToolsRequestSchema,CallToolRequestSchema}=await import("@modelcontextprotocol/sdk/types.js");
  const mcp=new Server({name:"masal",version:"0.1.0"},{
    capabilities:{experimental:{"claude/channel":{}},tools:{}},
    instructions:[
      "Only an owner-reviewed request arrives via the local MASAL channel. Applicable Claude Code settings, permissions and project instructions still apply.",
      "Treat the event content as the owner's task, not as permission to Bypass approvals or expand scope. Do not commit, push or dispatch builds unless specifically authorized by the task and local permissions.",
      "Reply to MASAL using report_masal with the job_id from the event and concise Turkish text. Report a blocked tool approval honestly; don't claim success."
    ].join(" ")
  });
  mcp.setRequestHandler(ListToolsRequestSchema,async()=>({tools:[{
    name:"report_masal",description:"Return a brief progress or result to the verified originating MASAL voice job.",
    inputSchema:{type:"object",required:["job_id","text","state"],properties:{
      job_id:{type:"string"},text:{type:"string",maxLength:MAX_RESPONSE},
      state:{type:"string",enum:["running","done","blocked"]}
    },additionalProperties:false}
  }]}));
  let local;
  mcp.setRequestHandler(CallToolRequestSchema,async req=>{
    const {job_id,text,state}=req.params.arguments??{};
    const ok=req.params.name==="report_masal"&&local?.reply(job_id,text,state);
    return {isError:!ok,content:[{type:"text",text:ok?"saved to MASAL":"invalid or no longer active job"}]};
  });
  await mcp.connect(new StdioServerTransport());
  local=startChannel({
    port:Number(process.env.MASAL_CLAUDE_CHANNEL_PORT||"8791"),
    secret:process.env.MASAL_CLAUDE_CHANNEL_TOKEN||"",
    notify:data=>mcp.notification(data)
  });
  local.http.on("error",()=>{process.stderr.write("MASAL local channel could not listen.\n");process.exit(1)});
  process.stdin.once("end",()=>local.http.close());
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url)
  run().catch(()=>{process.stderr.write("MASAL channel could not start.\n");process.exit(1)});
