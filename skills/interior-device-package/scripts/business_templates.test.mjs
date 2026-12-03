import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resolveProjectTemplateReferences,TEMPLATE_REFERENCE_NS} from './business_templates.mjs';
const reference={schema:'houzzkit.device-template-reference.v1',templateId:'3a30d06a-6f9a-513b-9b29-fed46b1147ae',templateKey:'openings-shading.curtain.curtain',publicationId:'sha256:'+'a'.repeat(64),purpose:'experienceSimulation'};
function fixture(){return {format:'v4',project:{instances:['a','b'].map(id=>({id,extensions:{'org.houzzkit.interior-device':{assetId:'curtain-asset',templateKey:reference.templateKey}}}))},devices:{instances:['a','b'].map(id=>({id:'device-'+id,instanceId:id,contractDigest:'digest'}))},contracts:{digest:{id:'curtain-contract'}}};}
test('resolves explicit source metadata once and covers every placed instance without changing source',async()=>{
 const pkg=fixture(),before=structuredClone(pkg),calls=[];
 const result=await resolveProjectTemplateReferences(pkg,{env:'target'},async q=>{calls.push(q);return reference;});
 assert.equal(calls.length,1);assert.deepEqual(calls[0],{env:'target',templateKey:reference.templateKey});
 assert.deepEqual(pkg,before);assert.equal(result.report.deviceCount,2);
 for(const instance of result.project.instances)assert.deepEqual(instance.extensions[TEMPLATE_REFERENCE_NS],reference);
});
test('upgrades an older package using exact asset or contract selectors',async()=>{
 for(const selector of [{assets:{'curtain-asset':reference.templateKey}},{contracts:{'curtain-contract':reference.templateKey}}]){
  const pkg=fixture();for(const i of pkg.project.instances)delete i.extensions['org.houzzkit.interior-device'].templateKey;
  const result=await resolveProjectTemplateReferences(pkg,{env:'target',...selector},async()=>reference);
  assert.equal(result.report.deviceCount,2);
 }
});
test('rejects incomplete, contradictory or unused mappings before any output',async()=>{
 const pkg=fixture();delete pkg.project.instances[0].extensions['org.houzzkit.interior-device'].templateKey;
 await assert.rejects(resolveProjectTemplateReferences(pkg,{env:'target'},async()=>reference),/Missing declared/);
 await assert.rejects(resolveProjectTemplateReferences(fixture(),{env:'target',instances:{a:'different'}},async()=>reference),/Conflicting/);
 await assert.rejects(resolveProjectTemplateReferences(fixture(),{env:'target',instances:{unknown:reference.templateKey}},async()=>reference),/Unused/);
 await assert.rejects(resolveProjectTemplateReferences(fixture(),{},async()=>reference),/explicit target/);
});
test('preserves a validated existing identity and rejects silent rebind or failed lookup',async()=>{
 const pkg=fixture();pkg.project.instances[0].extensions[TEMPLATE_REFERENCE_NS]=reference;
 const result=await resolveProjectTemplateReferences(pkg,{env:'target'},async()=>reference);
 assert.deepEqual(result.project.instances[0].extensions[TEMPLATE_REFERENCE_NS],reference);
 await assert.rejects(resolveProjectTemplateReferences(pkg,{env:'target'},async()=>({...reference,templateId:'8f8d5eaf-0a29-5e14-81f0-7da335a39c30'})),/identity\/publication differs/);
 await assert.rejects(resolveProjectTemplateReferences(fixture(),{env:'target'},async()=>{throw new Error('offline');}),/offline/);
});

test('never silently advances an existing publication or switches its source environment',async()=>{
 const pkg=fixture();pkg.project.instances[0].extensions[TEMPLATE_REFERENCE_NS]=reference;
 await assert.rejects(resolveProjectTemplateReferences(pkg,{env:'target'},async()=>({...reference,publicationId:'sha256:'+'b'.repeat(64)})),/Frozen template identity\/publication differs/);
 pkg.project.instances[0].extensions['org.houzzkit.device-template-source']={schema:'houzzkit.device-template-source.v1',environment:'original'};
 await assert.rejects(resolveProjectTemplateReferences(pkg,{env:'target'},async()=>reference),/Target environment differs/);
});
