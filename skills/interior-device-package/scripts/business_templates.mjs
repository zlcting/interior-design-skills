#!/usr/bin/env node
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {resolveTemplateReference,assertPinnedTemplateReference} from './resolve_template.mjs';

export const TEMPLATE_REFERENCE_NS='org.houzzkit.device-template';
export const TEMPLATE_SOURCE_NS='org.houzzkit.device-template-source';
const sourceNamespaces=['org.houzzkit.interior-device','org.houzzkit.interior'];
const plain=v=>v&&typeof v==='object'&&!Array.isArray(v);
function declared(instance,key){
  const values=sourceNamespaces.map(ns=>instance.extensions?.[ns]?.[key]).filter(Boolean);
  assert(new Set(values).size<=1,'Conflicting device source '+key+': '+instance.id);
  return values[0];
}
/** Exact source selectors only. Never infer a template from names or geometry. */
export async function resolveProjectTemplateReferences(pkg,config,resolve=resolveTemplateReference){
  assert(pkg.format==='v4','Business template delivery requires a standard v4 project');
  assert(plain(config)&&Object.keys(config).every(k=>['env','instances','assets','contracts'].includes(k)),'Use env and optional instances/assets/contracts selectors');
  assert(typeof config.env==='string'&&config.env,'An explicit target business environment is required');
  for(const k of ['instances','assets','contracts']){
    assert(config[k]===undefined||plain(config[k]),'Invalid '+k+' selector map');
    for(const value of Object.values(config[k]||{}))assert(typeof value==='string'&&value.trim()===value&&value,'Selector needs an explicit template key');
  }
  const project=structuredClone(pkg.project),byId=new Map(project.instances.map(i=>[i.id,i])),cache=new Map(),used={instances:new Set(),assets:new Set(),contracts:new Set()},records=[];
  for(const device of pkg.devices.instances){
    const instance=byId.get(device.instanceId);assert(instance,'Missing device instance '+device.instanceId);
    const contract=pkg.contracts[device.contractDigest];assert(contract,'Missing frozen device contract '+device.id);
    const assetId=declared(instance,'assetId'),previous=instance.extensions?.[TEMPLATE_REFERENCE_NS];
    const provenance=instance.extensions?.[TEMPLATE_SOURCE_NS];
    if(provenance)assert(previous&&provenance.schema==='houzzkit.device-template-source.v1'&&provenance.environment===config.env,'Target environment differs from frozen source for '+instance.id);
    const keys=[];
    for(const [group,id] of [['instances',instance.id],['assets',assetId],['contracts',contract.id]]){
      if(id&&Object.hasOwn(config[group]||{},id)){used[group].add(id);keys.push(config[group][id]);}
    }
    const authored=declared(instance,'templateKey');if(authored)keys.push(authored);
    if(previous?.templateKey)keys.push(previous.templateKey);
    assert(keys.length,'Missing declared template key for '+instance.id+'; supply an exact source selector');
    assert(new Set(keys).size===1,'Conflicting template keys for '+instance.id);
    const key=keys[0];
    if(!cache.has(key))cache.set(key,Promise.resolve(resolve({env:config.env,templateKey:key})));
    const reference=await cache.get(key);
    assert(reference.templateKey===key,'Resolved a different template key');
    if(previous)assertPinnedTemplateReference(previous,reference,instance.id);
    instance.extensions={...instance.extensions,[TEMPLATE_REFERENCE_NS]:reference};
    records.push({instanceId:instance.id,deviceId:device.id,assetId:assetId||null,contractId:contract.id,reference});
  }
  for(const group of Object.keys(used))for(const id of Object.keys(config[group]||{}))assert(used[group].has(id),'Unused '+group+' selector '+id);
  return {project,report:{schema:'home3d.business-template-delivery.v1',environment:config.env,deviceCount:records.length,templateCount:cache.size,status:'resolved-read-only',devices:records}};
}
export async function bindBusinessTemplates(bytes,config,sdk,resolve){
  const source=await sdk.readPackage(bytes),result=await resolveProjectTemplateReferences(source,config,resolve);
  const projectBytes=sdk.encode(result.project),entries={...source.entries,'project.json':projectBytes};
  for(const key of ['experience','rendering'])if(source[key])entries[source.manifest.entries[key]]=sdk.encode({...source[key],projectDigest:sdk.digest(projectBytes)});
  const manifest=structuredClone(source.manifest);
  manifest.files=manifest.files.map(row=>entries[row.path]?{...row,byteSize:entries[row.path].length,digest:sdk.digest(entries[row.path])}:row);
  entries['package.json']=sdk.encode(manifest);
  const output=await sdk.archivePackageEntries(entries),parsed=await sdk.readPackage(output);
  const allowed=new Set(['package.json','project.json',source.manifest.entries.experience,source.manifest.entries.rendering]);
  for(const [key,value]of Object.entries(source.entries))if(!allowed.has(key))assert.deepEqual(parsed.entries[key],value,'Original payload changed: '+key);
  // Both direct writer and archive paths must retain the same complete instance references.
  assert.deepEqual(sdk.encode(parsed.project),projectBytes,'Writer changed business template references');
  result.report.packageDigest=parsed.packageDigest;result.report.payloadPreservation='passed';
  return {bytes:output,parsed,report:result.report};
}
const invoked=process.argv[1]?await fs.realpath(path.resolve(process.argv[1])).catch(()=>null):null;
if(invoked===fileURLToPath(import.meta.url)){
  try{
    const args=process.argv.slice(2),options={};
    for(let i=0;i<args.length;i+=2){assert(['--input','--config','--output','--sdk-dir'].includes(args[i])&&args[i+1]&&!Object.hasOwn(options,args[i]),'Use --input original.home3d --config target.json --output new.home3d [--sdk-dir vendor]');options[args[i]]=args[i+1];}
    for(const key of ['--input','--config','--output'])assert(options[key],'Missing '+key);
    const destination=path.resolve(options['--output']);
    await fs.lstat(destination).then(()=>{throw new Error('Output already exists');},e=>{if(e.code!=='ENOENT')throw e;});
    const {loadSdk}=await import('./device_package.mjs'),{sdk}=await loadSdk(options['--sdk-dir']);
    const result=await bindBusinessTemplates(await fs.readFile(options['--input']),JSON.parse(await fs.readFile(options['--config'],'utf8')),sdk);
    await fs.writeFile(destination,result.bytes,{flag:'wx'});
    console.log(JSON.stringify(result.report,null,2));
  }catch(error){console.error(error.message||String(error));process.exitCode=1;}
}
