// Exercise the real native-client transport against the same running API as Web.
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
globalThis.__DEV__ = true;
process.env.EXPO_PUBLIC_GROWTHEVO_API = "http://127.0.0.1:8765";
const mobile = await import("../apps/mobile/src/api.ts");
const id = "mobile_sync_" + randomUUID().replaceAll("-", "").slice(0,16);
const base = mobile.getApiBase();
async function web(path, body) {
  const response = await fetch(base + path, body === undefined ? {} : {
    method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify(body),
  });
  assert.equal(response.ok,true,await response.clone().text());
  return response.json();
}
await mobile.createCustomer(id,{display_name:"Mobile sync fixture",plan:"basic"},false);
const path = "/api/growth/customers/" + id;
const desktop = await web(path);
assert.equal(desktop.customer.attributes.display_name,"Mobile sync fixture");
assert.equal(desktop.customer.synthetic,false);
const mobileBefore = await mobile.getCustomerProfile(id);
assert.equal(mobileBefore.revision,desktop.revision);
assert.deepEqual(mobileBefore.activity_series,desktop.activity_series);
await web(path+"/update",{attributes:{plan:"plus"},consent:false,expected_revision:desktop.revision});
await assert.rejects(mobile.updateCustomer(id,{plan:"pro"},false,mobileBefore.revision),/409/);
const mobileAfter = await mobile.getCustomerProfile(id);
assert.equal(mobileAfter.customer.attributes.plan,"plus");
assert.notEqual(mobileAfter.revision,mobileBefore.revision);
await mobile.updateCustomer(id,{display_name:"Mobile updated fixture"},false,mobileAfter.revision);
const final = await web(path);
assert.equal(final.customer.attributes.display_name,"Mobile updated fixture");
assert.equal(final.customer.attributes.plan,"plus");
assert.equal(final.customer.consent,false);
const directory = await mobile.getCustomerDirectory({q:id,origin:"observed",consent:false,offset:0,limit:12});
assert.equal(directory.matched,1);
assert.equal(directory.items[0].customer_id,id);
console.log("MOBILE_CUSTOMER_SHARED_API_PASS");
