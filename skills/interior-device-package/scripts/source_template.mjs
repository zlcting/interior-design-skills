import assert from 'node:assert/strict';
import {resolveTemplateReference,validateTemplateReference,assertPinnedTemplateReference} from './resolve_template.mjs';
import {TEMPLATE_REFERENCE_NS,TEMPLATE_SOURCE_NS} from './business_templates.mjs';
export {TEMPLATE_SOURCE_NS};
export function sourceTemplate(meta){
  const reference=meta.extensions?.[TEMPLATE_REFERENCE_NS],source=meta.extensions?.[TEMPLATE_SOURCE_NS];
  if(reference===undefined&&source===undefined)return null;
  validateTemplateReference(reference);
  assert(source&&Object.keys(source).sort().join(',')==='environment,schema'&&source.schema==='houzzkit.device-template-source.v1','Missing business template source environment');
  assert(typeof source.environment==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(source.environment),'Invalid source template environment');
  if(meta.requirementRef?.templateKey)assert.equal(meta.requirementRef.templateKey,reference.templateKey,'Source template differs from requirementRef.templateKey');
  return {reference,environment:source.environment};
}
/** Freeze the device ZIP metadata first; project instances inherit these exact bytes/values. */
export async function prepareSourceTemplate(asset,config,resolve=resolveTemplateReference){
  const pinned=sourceTemplate(asset.meta);
  if(config){
    assert(typeof config==='object'&&!Array.isArray(config)&&Object.keys(config).every(k=>['env','templateKey','templateId'].includes(k)),'businessTemplate accepts only env and templateKey or templateId');
    if(pinned){
      assert.equal(config.env,pinned.environment,'Target environment differs from frozen device source; explicitly create a new device asset version');
      if(config.templateKey)assert.equal(config.templateKey,pinned.reference.templateKey,'Requested template key differs from frozen device source');
      if(config.templateId)assert.equal(config.templateId,pinned.reference.templateId,'Requested template UUID differs from frozen device source');
      assert(!(config.templateId&&config.templateKey),'Provide exactly one templateKey or templateId');
    }
    const query={...config};
    if(!query.templateKey&&!query.templateId)query.templateKey=pinned?.reference.templateKey||asset.meta.requirementRef?.templateKey;
    const reference=await resolve(query);validateTemplateReference(reference);
    if(asset.meta.requirementRef?.templateKey)assert.equal(reference.templateKey,asset.meta.requirementRef.templateKey,'Business template differs from the asset requirementRef.templateKey');
    if(pinned){assertPinnedTemplateReference(pinned.reference,reference,asset.meta.id);return asset;}
    const meta=structuredClone(asset.meta);
    meta.extensions={...meta.extensions,[TEMPLATE_REFERENCE_NS]:reference,[TEMPLATE_SOURCE_NS]:{schema:'houzzkit.device-template-source.v1',environment:config.env}};
    // Old sources may only declare scopeStatus. Persist the resolved semantic key for reuse.
    meta.requirementRef={...meta.requirementRef,templateKey:reference.templateKey};
    const raw=Buffer.from(JSON.stringify(meta,null,2)+'\n');
    return {...asset,meta,raw,files:new Map(asset.files).set('device-asset.json',raw)};
  }
  return asset;
}
