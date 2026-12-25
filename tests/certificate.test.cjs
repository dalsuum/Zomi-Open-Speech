const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const context={};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../site/certificate.js"),"utf-8"),context);
test("certificate progress counts own active uploads, independent of community quotas",()=>{
 const progress=context.recordingProgress([{id:1,approved:1,waiting:0,goal:1},
   {id:2,approved:0,waiting:1,goal:5},{id:3,approved:1,waiting:0,goal:2}],
   [{prompt:2,status:"waiting"},{prompt:3,status:"retry"},{prompt:4,status:"both"}]);
 assert.equal(progress.total,3);assert.equal(progress.count,1);assert.equal(progress.blocked,true)
});
