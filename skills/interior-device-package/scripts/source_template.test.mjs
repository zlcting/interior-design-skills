import {test} from 'node:test';
import assert from 'node:assert/strict';
import {prepareSourceTemplate,sourceTemplate,TEMPLATE_SOURCE_NS} from './source_template.mjs';
import {TEMPLATE_REFERENCE_NS} from './business_templates.mjs';
const reference={schema:'houzzkit.device-template-reference.v1',templateId:'3a30d06a-6f9a-513b-9b29-fed46b1147ae',templateKey:'openings-shading.curtain.curtain',publicationId:'sha256:'+'a'.repeat(64),purpose:'experienceSimulation'};
const fixture=()=>({meta:{id:'curtain',version:'1.0.0',requirementRef:{templateKey:reference.templateKey},extensions:{author:{keep:true}}},raw:Buffer.from('original'),files:new Map([['model.glb',Buffer.from('geometry')]])});
test('resolves the device source once without editing input payloads or existing metadata',async()=>{
 const asset=fixture(),before=structuredClone(asset),queries=[];
 const result=await prepareSourceTemplate(asset,{env:'fixture'},async q=>{queries.push(q);return reference;});
 assert.deepEqual(structuredClone(asset),before);assert.deepEqual(queries,[{env:'fixture',templateKey:reference.templateKey}]);
 assert.deepEqual(sourceTemplate(result.meta),{reference,environment:'fixture'});
 assert.deepEqual(result.files.get('model.glb'),asset.files.get('model.glb'));
 assert.deepEqual(result.meta.extensions.author,{keep:true});
 assert.deepEqual(JSON.parse(result.raw).extensions[TEMPLATE_REFERENCE_NS],reference);
});
test('offline reassembly preserves a complete frozen reference without a directory lookup',async()=>{
 const bound=await prepareSourceTemplate(fixture(),{env:'fixture'},async()=>reference);
 const result=await prepareSourceTemplate(bound,undefined,async()=>{throw Error('Must not query');});
 assert.equal(result,bound);assert.deepEqual(sourceTemplate(result.meta).reference,reference);
});
test('validates pinned identity and refuses environment, UUID, key or publication changes',async()=>{
 const bound=await prepareSourceTemplate(fixture(),{env:'fixture'},async()=>reference);
 assert.equal(await prepareSourceTemplate(bound,{env:'fixture'},async()=>reference),bound);
 await assert.rejects(prepareSourceTemplate(bound,{env:'other'},async()=>reference),/Target environment differs/);
 await assert.rejects(prepareSourceTemplate(bound,{env:'fixture',templateKey:'other'},async()=>reference),/Requested template key/);
 await assert.rejects(prepareSourceTemplate(bound,{env:'fixture',templateId:'different'},async()=>reference),/Requested template UUID/);
 await assert.rejects(prepareSourceTemplate(bound,{env:'fixture'},async()=>({...reference,publicationId:'sha256:'+'b'.repeat(64)})),/Frozen template identity\/publication differs/);
});
test('rejects incomplete source references and conflicting author declarations',async()=>{
 const bound=await prepareSourceTemplate(fixture(),{env:'fixture'},async()=>reference);
 for(const key of ['templateId','templateKey','publicationId']){
  const meta=structuredClone(bound.meta);delete meta.extensions[TEMPLATE_REFERENCE_NS][key];
  assert.throws(()=>sourceTemplate(meta),/Incomplete/);
 }
 const meta=structuredClone(bound.meta);delete meta.extensions[TEMPLATE_SOURCE_NS];assert.throws(()=>sourceTemplate(meta),/source environment/);
 await assert.rejects(prepareSourceTemplate(fixture(),{env:'fixture'},async()=>({...reference,templateKey:'other'})),/requirementRef/);
 await assert.rejects(prepareSourceTemplate(fixture(),{env:'fixture'},async()=>{throw Error('offline');}),/offline/);
});
