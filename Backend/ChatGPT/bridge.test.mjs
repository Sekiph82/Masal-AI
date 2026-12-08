import test from "node:test";
import assert from "node:assert/strict";
import {browserURL,requestData,safeErrorSummary} from "./bridge.mjs";
test("Only official OAuth origin can open",()=>{
  assert.match(browserURL("https://auth.openai.com/example"),/^https:\/\/auth\.openai\.com/);
  for(const url of ["https://auth.openai.com.example.test","http://auth.openai.com","https://other@auth.openai.com/"])
    assert.throws(()=>browserURL(url),/unexpected_auth_origin/);
});
test("Only a bounded transcript and conversation history leave this bridge",()=>{
  const result=requestData({user:"Merhaba", history:Array.from({length:12},()=>({role:"system",text:"A"})),
    audio_wav:"binary", api_key:"secret", contacts:["x"], project_snapshot:"not forwarded"});
  assert.equal(result.history.length,8);
  assert.equal(result.history[0].role,"user");
  assert.deepEqual(Object.keys(result),["user","history"]);
  assert.throws(()=>requestData({user:"x".repeat(1601),history:[]}),/invalid_input/);
});

test("Diagnostic errors allow exact categories and never echo raw provider details",()=>{
  assert.deepEqual(safeErrorSummary({code:"subscription_sharing_usage_limit_exceeded",status:200,message:"secret"}),{code:"subscription_sharing_usage_limit_exceeded",status:200});
  assert.deepEqual(safeErrorSummary({code:"private-token",status:"secret",message:"provider body"}),{code:"chatgpt_connection_failed",status:null});
});
