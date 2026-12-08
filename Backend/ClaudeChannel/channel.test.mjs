import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { startChannel } from "./channel.mjs";
test("Loopback authenticates, delivers the owner request once, and gates reply by job",async()=>{
  let n=0;
  const id="a".repeat(32), secret="test-".repeat(7);
  const channel=startChannel({port:0,secret,notify:async event=>{
    n++; assert.equal(event.method,"notifications/claude/channel"); assert.equal(event.params.meta.job_id,id)
  }});
  await once(channel.http,"listening");
  assert.equal(channel.http.address().address,"127.0.0.1");
  const url="http://127.0.0.1:"+channel.http.address().port;
  const body=JSON.stringify({id,text:"PackLab test"});
  const opt={method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+secret},body};
  try{
    assert.equal((await fetch(url+"/jobs",{method:"POST",body})).status,401);
    assert.equal((await fetch(url+"/jobs",opt)).status,202);
    assert.equal((await fetch(url+"/jobs",opt)).status,202);
    assert.equal(n,1);
    assert.equal(channel.reply("b".repeat(32),"sahte","done"),false);
    assert.equal(channel.reply(id,"Bitirdim","done"),true);
    const status=await (await fetch(url+"/jobs/"+id,{headers:opt.headers})).json();
    assert.deepEqual(status,{state:"done",text:"Bitirdim"});
  }finally{await new Promise(resolve=>channel.http.close(resolve))}
});
