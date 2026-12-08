import test from "node:test";
import assert from "node:assert/strict";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { createServer } from "node:net";
import { once } from "node:events";
import { fileURLToPath } from "node:url";
import { z } from "zod";

test("Official MCP stdio transport receives a channel notification and can return a job update",async()=>{
  const probe=createServer();
  probe.listen(0,"127.0.0.1");
  await once(probe,"listening");
  const p=probe.address().port;
  await new Promise(r=>probe.close(r));
  const secret="test-secret-".repeat(4),job="d".repeat(32);
  const client=new Client({name:"masal-test",version:"1.0.0"});
  let notify;
  const notice=new Promise(resolve=>{notify=resolve});
  client.setNotificationHandler(z.object({
    method:z.literal("notifications/claude/channel"),
    params:z.object({content:z.string(),meta:z.record(z.string(),z.string())})
  }),notify);
  const tr=new StdioClientTransport({command:process.execPath,args:[fileURLToPath(new URL("./channel.mjs",import.meta.url))],
    env:{...process.env,MASAL_CLAUDE_CHANNEL_PORT:String(p),MASAL_CLAUDE_CHANNEL_TOKEN:secret}});
  const headers={Authorization:"Bearer "+secret,"Content-Type":"application/json"};
  try{
    await client.connect(tr);
    assert.deepEqual(client.getServerCapabilities().experimental["claude/channel"],{});
    const r=await fetch("http://127.0.0.1:"+p+"/jobs",{method:"POST",headers,
      body:JSON.stringify({id:job,text:"Read issue https://github.com/example/PackLab/issues/17"})});
    assert.equal(r.status,202);
    const event=await Promise.race([notice,new Promise((_,reject)=>setTimeout(()=>reject(Error("no notification")),2000).unref())]);
    assert.equal(event.params.meta.job_id,job);
    const ack=await client.callTool({name:"report_masal",arguments:{job_id:job,text:"Kontrol bitti.",state:"done"}});
    assert.notEqual(ack.isError,true);
    const status=await fetch("http://127.0.0.1:"+p+"/jobs/"+job,{headers});
    assert.deepEqual(await status.json(),{state:"done",text:"Kontrol bitti."});
  }finally{await client.close()}
});
