"""Real SDK/device archive behavior; no Blender or live service required."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
from test_home3d import ROOT, NODE, SCRIPT, glb, project
from test_home3d_rendering import white_config, white_document

SKILL=ROOT/'skills/interior-device-package'
TOOL=SKILL/'scripts/device_package.mjs'
SDK=SCRIPT/'vendor/home3d-package.cjs'

@unittest.skipUnless(NODE,'Node 20+ required')
class DevicePackageTests(unittest.TestCase):
    def fixture(self,root):
        asset=root/'source';asset.mkdir();(asset/'assets').mkdir()
        raw=glb();(asset/'assets/model.glb').write_bytes(raw)
        self.write(asset/'model.json',{'schema':'home3d.model-definition.v1','kind':'model','file':'assets/model.glb','defaultSize':{'width':1.5,'height':1,'depth':.5},'pivot':'bottom-center','normalization':{'translation':[-1.5,0,1],'scale':[1,1,1]},'targets':[{'kind':'node','name':'FURN_A'}]})
        contract={'schema':'home3d.device-contract.v1','id':'test.fixture','version':'1.0.0','name':'Test device','scopes':[{'capabilities':[{'key':'power','behavior':'property','access':'read-write','value':{'type':'boolean'},'initialValue':False}]}],
          'presentation':{'controls':[{'id':'power','label':'Power','widget':'toggle','source':{'capabilityKey':'power'}}],'effects':[{'id':'visibility','source':{'capabilityKey':'power'},'slot':'body','channel':'node.visible','mapping':{'kind':'cases','cases':[{'value':False,'output':False},{'value':True,'output':True}]}}]},'simulation':{'behavior':'state-transition.v1','transitions':[],'commands':[]}}
        self.write(asset/'device-contract.json',contract)
        self.write(asset/'bindings.template.json',{'schema':'home3d.presentation-template.v1','bindings':[{'slot':'body','target':{'kind':'node','name':'FURN_A'}}]})
        self.write(asset/'rig.json',{'schema':'home3d.device-rig.v1','coordinateSpace':'normalized-model','front':[0,0,-1],'mounting':{'allowedSurfaces':['floor'],'attachmentPoint':[0,0,0]}})
        self.write(asset/'state-policy.json',{'schema':'home3d.device-state-policy.v1','mode':'simulation'})
        self.write(asset/'effects.json',{'schema':'home3d.device-effects.v1','effects':[]})
        self.write(asset/'sources.json',{'schema':'home3d.device-sources.v1','requirements':{'scope':'automated fixture'},'product':{'status':'test geometry, not a product'},'capabilityMappings':[],'tools':{'test':'1'}})
        _,image,_=white_document(white_config(project(),raw));(asset/'preview.png').write_bytes(image)
        (asset/'README.md').write_text('Test geometry only; not a manufactured product.\n')
        self.write(asset/'device-asset.json',{'schema':'home3d.device-asset.v1','specVersion':'1.0.0-draft','id':'test-device','version':'1.0.0','name':'Test device','deviceType':'fixture','geometryKind':'fixed',
          'requirementRef':{'scopeStatus':'experimental','reason':'SDK regression fixture; not part of first batch'},'entries':{'model':'model.json','contract':'device-contract.json','bindings':'bindings.template.json','rig':'rig.json','statePolicy':'state-policy.json','effects':'effects.json','sources':'sources.json','preview':'preview.png'},
          'target':{'packageVersion':4,'sdkVersion':'0.3.0','profile':'core-v4','requiredCapabilities':['scene.structure.v1','model.glb.v1','model.normalization.v1','device.contracts.v1','device.presentation.v1','device.simulation.v1']},'requiredFeatures':[{'id':'device.static','version':1}],'files':[]})
        self.run_tool('seal',asset)
        return asset

    def write(self,file,data):file.write_text(json.dumps(data))
    def run_tool(self,command,file,ok=True):
        p=subprocess.run([NODE,str(TOOL),command,str(file)],capture_output=True,text=True)
        self.assertEqual(p.returncode==0,ok,p.stdout+p.stderr)
        return json.loads(p.stdout)if ok else p.stderr

    def job(self,root,out='out',**extra):
        job={'assetDir':'source','outputDir':out,'placements':[{'instanceId':i,'floorId':'floor-test','roomId':'room-test','placement':'floor','position':[x,0,0]}for i,x in [('a',-1),('b',1)]],**extra}
        file=root/(out+'.json');self.write(file,job);return file

    def test_seal_normalizes_source_manifest_snapshots_and_checks_final_zip(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root)
            backup=asset/'source/baseline-config/device-asset.json';backup.parent.mkdir(parents=True)
            original=(asset/'device-asset.json').read_bytes();backup.write_bytes(original)
            model_before=(asset/'assets/model.glb').read_bytes()
            sealed=self.run_tool('seal',asset)
            renamed=backup.with_name('device-asset.snapshot.json')
            self.assertEqual(sealed['renamedSnapshots'],[{'from':'source/baseline-config/device-asset.json','to':'source/baseline-config/device-asset.snapshot.json'}])
            self.assertFalse(backup.exists());self.assertEqual(renamed.read_bytes(),original)
            self.assertEqual((asset/'assets/model.glb').read_bytes(),model_before)
            once=(asset/'device-asset.json').read_bytes();self.run_tool('seal',asset)
            self.assertEqual((asset/'device-asset.json').read_bytes(),once)
            self.assertEqual(self.run_tool('check',asset)['sourceImport']['status'],'passed')
            report=self.run_tool('build',self.job(root))
            self.assertEqual(report['sourceImport']['status'],'passed')
            with zipfile.ZipFile(root/'out/test-device-1.0.0.device.zip')as z:
                self.assertEqual([n for n in z.namelist()if n.endswith('device-asset.json')],['device-asset.json'])
                self.assertEqual(z.read('source/baseline-config/device-asset.snapshot.json'),original)

    def test_final_zip_import_gate_rejects_data_that_project_assembly_does_not_consume(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root);meta=json.loads((asset/'device-asset.json').read_text())
            meta['extensions']={'test':{'password':'dummy-fixture-value'}};self.write(asset/'device-asset.json',meta)
            self.run_tool('seal',asset)
            self.assertIn('credentials',self.run_tool('build',self.job(root),False).lower())
            self.assertFalse((root/'out').exists())

    def test_snapshot_collision_is_rejected_before_any_source_is_changed(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root)
            for directory in ['a','b']:
                folder=asset/'source'/directory;folder.mkdir(parents=True)
                (folder/'device-asset.json').write_bytes(b'original')
            (asset/'source/b/device-asset.snapshot.json').write_bytes(b'existing snapshot')
            before={str(p.relative_to(asset)):p.read_bytes()for p in asset.rglob('*')if p.is_file()}
            self.assertIn('Snapshot destination already exists',self.run_tool('seal',asset,False))
            self.assertEqual({str(p.relative_to(asset)):p.read_bytes()for p in asset.rglob('*')if p.is_file()},before)

    def test_second_active_or_runtime_manifest_is_not_silently_renamed(self):
        for location in ['other','source/runtime-entry']:
            with self.subTest(location=location),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp);asset=self.fixture(root)
                backup=asset/location/'device-asset.json';backup.parent.mkdir(parents=True)
                backup.write_bytes((asset/'device-asset.json').read_bytes())
                if location.startswith('source/'):
                    meta=json.loads((asset/'device-asset.json').read_text());meta['entries']['model']=str(backup.relative_to(asset));self.write(asset/'device-asset.json',meta)
                before=(asset/'device-asset.json').read_bytes()
                self.run_tool('seal',asset,False)
                self.assertTrue(backup.exists());self.assertEqual((asset/'device-asset.json').read_bytes(),before)

    def test_unprepared_manifest_is_rejected_by_check_and_low_level_archive(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root);meta=json.loads((asset/'device-asset.json').read_text())
            backup=asset/'source/baseline/device-asset.json';backup.parent.mkdir(parents=True);backup.write_bytes(b'backup')
            meta['files'].append({'path':'source/baseline/device-asset.json','byteSize':6,'digest':'sha256:'+hashlib.sha256(b'backup').hexdigest()});self.write(asset/'device-asset.json',meta)
            self.assertIn('Nested device manifest',self.run_tool('check',asset,False))
            self.run_tool('build',self.job(root),False);self.assertFalse((root/'out').exists())
            entry='sha256:'+hashlib.sha256((asset/'device-asset.json').read_bytes()).hexdigest()
            result=subprocess.run(['python3',str(SKILL/'scripts/archive_asset.py'),str(asset),str(root/'bad.zip'),entry],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertFalse((root/'bad.zip').exists())

    def test_build_is_deterministic_roundtrips_and_isolates_states(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root)
            scenario=[{'name':'switch independence','steps':[{'action':{'deviceId':'device-a','capabilityKey':'power','operation':'write','value':True}},{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'power'},'value':True}},{'expect':{'ref':{'deviceId':'device-b','capabilityKey':'power'},'value':False}}]}]
            report=self.run_tool('build',self.job(root,scenarios=scenario))
            self.assertEqual(report['stateIsolation'],'passed');self.assertEqual(report['editorReview'],'not-reviewed')
            with zipfile.ZipFile(root/'out/test-device-1.0.0.device.zip')as z:z.extractall(root/'unpacked')
            self.run_tool('build',self.job(root,'again',assetDir='unpacked',scenarios=scenario))
            for name in ['validation.home3d','test-device-1.0.0.device.zip']:
                self.assertEqual((root/'out'/name).read_bytes(),(root/'again'/name).read_bytes())
            with zipfile.ZipFile(root/'out/test-device-1.0.0.device.zip')as z:
                self.assertIn('device-asset.json',z.namelist())
                self.assertEqual(set(z.namelist()),{str(p.relative_to(asset))for p in asset.rglob('*')if p.is_file()})
            original=(root/'out/validation.home3d').read_bytes()
            self.run_tool('build',self.job(root),False)
            self.assertEqual(original,(root/'out/validation.home3d').read_bytes())

    def test_merge_preserves_rendering_experience_and_original_payloads(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);self.fixture(root);self.run_tool('build',self.job(root,'first'))
            rendering,image,_=white_document(white_config(project(),glb()))
            (root/'environment.png').write_bytes(image);self.write(root/'rendering.json',rendering)
            code="""const s=require(process.argv[1]),f=require('fs');(async()=>{const p=await s.readPackage(f.readFileSync(process.argv[2]));const entries=Object.fromEntries(Object.entries(p.entries).filter(([k])=>!['package.json',...Object.values(p.manifest.entries)].includes(k)));const r=JSON.parse(f.readFileSync(process.argv[3]));entries[r.environment.file]=f.readFileSync(process.argv[4]);const experience={schema:'home3d.device-program.v1',projectDigest:s.digest(s.encode(p.project)),initialState:[],scenes:[],rules:[]};const b=await s.writePackage({version:4,kind:'project',name:'base',project:p.project,resources:p.resources,devices:p.devices,presentation:p.presentation,entries,rendering:s.bindRenderingToProject(r,p.project),experience,requiredCapabilities:[...p.manifest.requiredCapabilities,...s.RENDERING_CAPABILITIES,'experience.references.v1']});f.writeFileSync(process.argv[5],b)})().catch(e=>{console.error(e);process.exit(1)})"""
            cp=subprocess.run([NODE,'-e',code,str(SDK),str(root/'first/validation.home3d'),str(root/'rendering.json'),str(root/'environment.png'),str(root/'base.home3d')],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            original=(root/'base.home3d').read_bytes()
            places=[{'instanceId':'new-'+i,'floorId':'floor-test','roomId':'room-test','placement':'floor','position':[x,0,1]}for i,x in [('a',-1),('b',1)]]
            report=self.run_tool('build',self.job(root,'merged',basePackage='base.home3d',placements=places))
            self.assertEqual(report['sourcePreservation'],'passed');self.assertEqual((root/'base.home3d').read_bytes(),original)
            with zipfile.ZipFile(root/'base.home3d')as a,zipfile.ZipFile(root/'merged/validation.home3d')as b:
                for name in a.namelist():
                    if name.startswith(('blobs/','resources/','contracts/')):self.assertEqual(a.read(name),b.read(name))
                old,new=json.loads(a.read('rendering.json')),json.loads(b.read('rendering.json'))
                self.assertEqual(old['lights'],new['lights']);self.assertNotEqual(old['projectDigest'],new['projectDigest'])
                self.assertEqual(json.loads(b.read('experience.json'))['projectDigest'],new['projectDigest'])

    def test_curtain_intermediate_position_stop_and_second_instance(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root)
            contract=json.loads((asset/'device-contract.json').read_text())
            contract['scopes']=[{'capabilities':[{'key':'position','behavior':'property','access':'read-write','value':{'type':'number','minimum':0,'maximum':100,'unit':'%'},'initialValue':0},{'key':'stop','behavior':'command','access':'write','value':{'type':'null'}}]}]
            contract['presentation']={'controls':[{'id':'position','label':'Position','widget':'slider','source':{'capabilityKey':'position'}},{'id':'stop','label':'Stop','widget':'button','source':{'capabilityKey':'stop'}}],'effects':[{'id':'gather','source':{'capabilityKey':'position'},'slot':'body','channel':'node.scale.x','mapping':{'kind':'linear','input':[0,100],'output':[1,.14]}}]}
            contract['simulation']={'behavior':'state-transition.v1','transitions':[{'target':{'capabilityKey':'position'},'durationMs':2400}],'commands':[{'source':{'capabilityKey':'stop'},'effects':[{'operation':'stop','target':{'capabilityKey':'position'}}]}]}
            self.write(asset/'device-contract.json',contract);self.run_tool('seal',asset)
            scenarios=[{'name':'half open and stop','steps':[{'action':{'deviceId':'device-a','capabilityKey':'position','operation':'write','value':100}},{'advanceMs':1200},{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'position'},'value':50}},{'action':{'deviceId':'device-a','capabilityKey':'stop','operation':'execute','value':None}},{'advanceMs':5000},{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'position'},'value':50}},{'expect':{'ref':{'deviceId':'device-b','capabilityKey':'position'},'value':0}}]}]
            report=self.run_tool('build',self.job(root,scenarios=scenarios));self.assertEqual(report['scenarios'][0]['status'],'passed')

    def test_corruption_unlisted_files_symlinks_and_bad_paths_are_rejected(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root)
            (asset/'README.md').write_text('tampered');self.run_tool('check',asset,False)
            self.run_tool('seal',asset);(asset/'extra.txt').write_text('unlisted');self.run_tool('check',asset,False)
            (asset/'extra.txt').unlink();(asset/'link').symlink_to(root/'outside');self.run_tool('seal',asset,False);(asset/'link').unlink()
            meta=json.loads((asset/'device-asset.json').read_text());meta['entries']['model']='../outside.json';self.write(asset/'device-asset.json',meta);self.run_tool('check',asset,False)

    def test_unsupported_modes_features_and_geometry_block_without_output(self):
        for kind in ['real','airflow','procedural']:
            with self.subTest(kind=kind),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp);asset=self.fixture(root)
                file=asset/('state-policy.json'if kind=='real'else'device-asset.json');data=json.loads(file.read_text())
                if kind=='real':data['mode']='real'
                elif kind=='airflow':data['requiredFeatures']=[{'id':'airflow','version':1}]
                else:data['geometryKind']='procedural'
                self.write(file,data);self.run_tool('seal',asset)
                self.assertIn('BLOCKED',self.run_tool('build',self.job(root),False));self.assertFalse((root/'out').exists())

    def test_sdk_rejects_broken_targets_and_forged_contract_values(self):
        for kind in ['target','value']:
            with self.subTest(kind=kind),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp);asset=self.fixture(root)
                file=asset/('bindings.template.json'if kind=='target'else'device-contract.json');data=json.loads(file.read_text())
                if kind=='target':data['bindings'][0]['target']['name']='MISSING'
                else:data['scopes'][0]['capabilities'][0]['initialValue']='not-a-boolean'
                self.write(file,data);self.run_tool('seal',asset);self.run_tool('build',self.job(root),False);self.assertFalse((root/'out').exists())

    def test_missing_consumer_capability_and_failed_scenario_do_not_publish(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);self.fixture(root)
            self.run_tool('build',self.job(root,consumerCapabilities=['scene.structure.v1','model.glb.v1']),False)
            self.assertFalse((root/'out').exists())
            bad=[{'name':'wrong expected value','steps':[{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'power'},'value':True}}]}]
            self.run_tool('build',self.job(root,'bad',scenarios=bad),False);self.assertFalse((root/'bad').exists())

    def test_output_inside_source_is_rejected_even_through_parent_symlink(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.fixture(root);(root/'alias').symlink_to(asset,target_is_directory=True)
            self.run_tool('build',self.job(root,'alias/delivery'),False);self.assertFalse((asset/'delivery').exists())


    def test_solution_center_delivery_rejects_missing_target_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.fixture(root)
            error=self.run_tool('build',self.job(root,deliveryTarget='solution-center'),False)
            self.assertIn('explicit businessTemplate.env',error)
            self.assertFalse((root/'out').exists())

    def test_business_delivery_covers_existing_and_new_devices_automatically(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.fixture(root)
            self.run_tool('build',self.job(root,'original'))
            row={'id':'8f8d5eaf-0a29-5e14-81f0-7da335a39c30','key':'lighting.light.general','name':'Fixture reference','sourcePublicationId':'sha256:'+'a'*64,'enabled':True,'archived':False}
            fake=root/'fake-nb';fake.write_text('#!/usr/bin/env node\nprocess.stdout.write('+json.dumps(json.dumps({'data':[row],'meta':{'count':1}}))+');\n');fake.chmod(0o755)
            placements=[{'instanceId':i,'floorId':'floor-test','roomId':'room-test','placement':'floor','position':[x,0,1]} for i,x in [('new-a',-1),('new-b',1)]]
            options={'deliveryTarget':'solution-center','businessTemplate':{'env':'fixture','templateKey':row['key']},'basePackage':'original/validation.home3d','placements':placements}
            missing=self.job(root,'missing',**options)
            result=subprocess.run([NODE,str(TOOL),'build',str(missing)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('Missing declared template key',result.stderr);self.assertFalse((root/'missing').exists())
            job=self.job(root,'bound',businessTemplateMap={'assets':{'test-device':row['key']}},**options)
            result=subprocess.run([NODE,str(TOOL),'build',str(job)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads(result.stdout);self.assertEqual(report['businessTemplateDelivery']['deviceCount'],4)
            with zipfile.ZipFile(root/'bound/validation.home3d') as z:
                project=json.loads(z.read('project.json'));self.assertEqual(len(project['instances']),4)
                for instance in project['instances']:
                    ref=instance['extensions']['org.houzzkit.device-template'];self.assertEqual(ref['templateId'],row['id']);self.assertEqual(ref['publicationId'],row['sourcePublicationId'])
            self.assertEqual(report['sourcePreservation'],'passed')
            with zipfile.ZipFile(root/'bound/test-device-1.0.0.device.zip') as z:
                source_meta=json.loads(z.read('device-asset.json'))
                self.assertEqual(source_meta['extensions']['org.houzzkit.device-template'],ref)
                self.assertEqual(source_meta['extensions']['org.houzzkit.device-template-source']['environment'],'fixture')
                self.assertEqual(source_meta['requirementRef']['templateKey'],row['key'])
                for entry in source_meta['files']:
                    self.assertEqual(z.read(entry['path']),(root/'source'/entry['path']).read_bytes())
                reused=root/'reused';z.extractall(reused)
            self.assertNotIn('extensions',json.loads((root/'source/device-asset.json').read_text()))
            # A separately unpacked device ZIP is sufficient for a later offline assembly.
            reuse=self.job(root,'reuse-delivery',assetDir='reused')
            fake.write_text('#!/usr/bin/env node\nthrow new Error("Unexpected catalog access");\n')
            result=subprocess.run([NODE,str(TOOL),'build',str(reuse)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            with zipfile.ZipFile(root/'reuse-delivery/validation.home3d') as z:
                for instance in json.loads(z.read('project.json'))['instances']:
                    self.assertEqual(instance['extensions']['org.houzzkit.device-template'],ref)
            self.assertEqual(json.loads(result.stdout)['businessTemplate']['status'],'inherited-from-device-source')

    def test_frozen_source_rejects_catalog_drift_environment_changes_and_incomplete_refs(self):
        for case in ['publication','identity','environment','partial']:
            with self.subTest(case=case),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);asset=self.fixture(root);meta=json.loads((asset/'device-asset.json').read_text())
                ref={'schema':'houzzkit.device-template-reference.v1','templateId':'8f8d5eaf-0a29-5e14-81f0-7da335a39c30','templateKey':'lighting.light.general','publicationId':'sha256:'+'a'*64,'purpose':'experienceSimulation'}
                meta['requirementRef']['templateKey']=ref['templateKey']
                meta['extensions']={'org.houzzkit.device-template':ref.copy(),'org.houzzkit.device-template-source':{'schema':'houzzkit.device-template-source.v1','environment':'fixture'}}
                if case=='partial':del meta['extensions']['org.houzzkit.device-template']['publicationId']
                self.write(asset/'device-asset.json',meta);self.run_tool('seal',asset);before=(asset/'device-asset.json').read_bytes()
                row={'id':ref['templateId'],'key':ref['templateKey'],'sourcePublicationId':ref['publicationId'],'enabled':True,'archived':False}
                if case=='publication':row['sourcePublicationId']='sha256:'+'b'*64
                if case=='identity':row['id']='3a30d06a-6f9a-513b-9b29-fed46b1147ae'
                fake=root/'fake-nb';fake.write_text('#!/usr/bin/env node\nprocess.stdout.write('+json.dumps(json.dumps({'data':[row],'meta':{'count':1}}))+');\n');fake.chmod(0o755)
                job=self.job(root,businessTemplate={'env':'other' if case=='environment' else 'fixture'},deliveryTarget='solution-center')
                result=subprocess.run([NODE,str(TOOL),'build',str(job)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0);self.assertFalse((root/'out').exists());self.assertEqual((asset/'device-asset.json').read_bytes(),before)
                self.assertIn({'publication':'Frozen template','identity':'Frozen template','environment':'Target environment differs','partial':'Incomplete business template'}[case],result.stderr)

    def test_device_zip_freezes_reference_and_reassembles_offline_without_rebinding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);asset=self.fixture(root)
            original={str(p.relative_to(asset)):p.read_bytes()for p in asset.rglob('*')if p.is_file()}
            row={'id':'8f8d5eaf-0a29-5e14-81f0-7da335a39c30','key':'lighting.light.general','sourcePublicationId':'sha256:'+'a'*64,'enabled':True,'archived':False}
            fake=root/'fake-nb';fake.write_text('#!/usr/bin/env node\nprocess.stdout.write('+json.dumps(json.dumps({'data':[row],'meta':{'count':1}}))+');\n');fake.chmod(0o755)
            job=self.job(root,'bound',deliveryTarget='solution-center',businessTemplate={'env':'fixture','templateKey':row['key']})
            result=subprocess.run([NODE,str(TOOL),'build',str(job)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual({str(p.relative_to(asset)):p.read_bytes()for p in asset.rglob('*')if p.is_file()},original)
            with zipfile.ZipFile(root/'bound/test-device-1.0.0.device.zip')as z:
                meta=json.loads(z.read('device-asset.json'));reference=meta['extensions']['org.houzzkit.device-template']
                self.assertEqual(reference['templateId'],row['id']);self.assertEqual(reference['templateKey'],row['key']);self.assertEqual(reference['publicationId'],row['sourcePublicationId'])
                for name,content in original.items():
                    if name!='device-asset.json':self.assertEqual(z.read(name),content)
                z.extractall(root/'reusable')
            self.assertEqual(meta['extensions']['org.houzzkit.device-template-source']['environment'],'fixture')
            with zipfile.ZipFile(root/'bound/validation.home3d')as z:
                for instance in json.loads(z.read('project.json'))['instances']:
                    self.assertEqual(instance['extensions']['org.houzzkit.device-template'],reference)
            fake.write_text('#!/usr/bin/env node\nprocess.exit(99);\n')
            offline=self.job(root,'offline',assetDir='reusable')
            self.assertEqual(self.run_tool('build',offline)['businessTemplate']['status'],'inherited-from-device-source')
            with zipfile.ZipFile(root/'offline/validation.home3d')as z:
                for instance in json.loads(z.read('project.json'))['instances']:
                    self.assertEqual(instance['extensions']['org.houzzkit.device-template'],reference)
            self.assertEqual((root/'offline/test-device-1.0.0.device.zip').read_bytes(),(root/'bound/test-device-1.0.0.device.zip').read_bytes())
            row['sourcePublicationId']='sha256:'+'b'*64
            fake.write_text('#!/usr/bin/env node\nprocess.stdout.write('+json.dumps(json.dumps({'data':[row],'meta':{'count':1}}))+');\n')
            changed=self.job(root,'changed',assetDir='reusable',businessTemplate={'env':'fixture'})
            result=subprocess.run([NODE,str(TOOL),'build',str(changed)],env={**os.environ,'NB_BIN':str(fake)},capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('Frozen template identity/publication differs',result.stderr);self.assertFalse((root/'changed').exists())
            wrong=self.job(root,'wrong-env',assetDir='reusable',businessTemplate={'env':'other'})
            self.assertIn('Target environment differs',self.run_tool('build',wrong,False));self.assertFalse((root/'wrong-env').exists())

    def stateful_fixture(self, root):
        asset=self.fixture(root)
        contract=json.loads((asset/'device-contract.json').read_text())
        contract['scopes'][0]['capabilities'].append({'key':'operationState','behavior':'property','access':'read','value':{'type':'enum','values':['off','running']},'initialValue':'off'})
        contract['scopes'][0]['capabilities'] += [{'key':'mode','behavior':'property','access':'read-write','value':{'type':'enum','values':['cool','heat']},'initialValue':'cool'},{'key':'speed','behavior':'property','access':'read-write','value':{'type':'integer','minimum':0,'maximum':3},'initialValue':1}]
        contract['presentation']['effects'][0]['source']={'capabilityKey':'operationState'}
        contract['presentation']['effects'][0]['mapping']={'kind':'cases','cases':[{'value':'off','output':False},{'value':'running','output':True}]}
        self.write(asset/'device-contract.json',contract)
        self.write(asset/'device-state.json',{'schema':'home3d.device-state-description.v1','mode':'simulation','summaryRef':{'capabilityKey':'operationState'},'readableRefs':[{'capabilityKey':'power'},{'capabilityKey':'operationState'}]})
        rules=[{'id':'power-'+str(value),'when':{'target':{'capabilityKey':'power'},'value':value},'actions':[{'capabilityKey':'operationState','operation':'observe','value':'running' if value else 'off','sample':True}]}for value in [False,True]]
        self.write(asset/'behavior.template.json',{'schema':'home3d.device-behavior-template.v1','version':1,'mode':'simulation','rules':rules})
        self.write(asset/'effects.json',{'schema':'home3d.device-effects.v1','effects':[{'groupId':'sdk-core-state-effects','groupVersion':1,'channels':['node.visible']}]})
        meta=json.loads((asset/'device-asset.json').read_text())
        meta['entries'].update({'stateDescription':'device-state.json','behavior':'behavior.template.json'})
        meta['requiredFeatures']+=[{'id':'device.state-simulation','version':1},{'id':'sdk-core-effects','version':1}]
        self.write(asset/'device-asset.json',meta);self.run_tool('seal',asset)
        return asset

    def stateful_scenarios(self, first='a', second='b'):
        return [{'name':'power updates actual state and model independently','steps':[
            {'action':{'deviceId':'device-'+first,'capabilityKey':'power','operation':'write','value':True}},
            {'expect':{'ref':{'deviceId':'device-'+first,'capabilityKey':'operationState'},'value':'running'}},
            {'expect':{'ref':{'deviceId':'device-'+second,'capabilityKey':'operationState'},'value':'off'}},
            {'expectEffect':{'instanceId':first,'target':{'kind':'node','name':'FURN_A'},'channel':'node.visible','value':True}},
            {'expectEffect':{'instanceId':second,'target':{'kind':'node','name':'FURN_A'},'channel':'node.visible','value':False}},
            {'action':{'deviceId':'device-'+first,'capabilityKey':'power','operation':'write','value':False}},
            {'expect':{'ref':{'deviceId':'device-'+first,'capabilityKey':'operationState'},'value':'off'}},
            {'expectEffect':{'instanceId':first,'target':{'kind':'node','name':'FURN_A'},'channel':'node.visible','value':False}}
        ]}]

    def test_stateful_rules_compile_sdk_reads_and_merge_preserves_old_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);asset=self.stateful_fixture(root)
            report=self.run_tool('build',self.job(root,'first',scenarios=self.stateful_scenarios()))
            self.assertEqual(report['behaviorRulesAdded'],4)
            self.assertEqual(report['stateIsolationChecks'],3)
            self.assertEqual(report['sdkStateRead'][0]['summary'],{'known':True,'value':'off'})
            with zipfile.ZipFile(root/'first/validation.home3d') as z:
                old=json.loads(z.read('experience.json'))
                self.assertIn('experience.references.v1',json.loads(z.read('package.json'))['requiredCapabilities'])
            places=[{'instanceId':'new-'+i,'floorId':'floor-test','roomId':'room-test','placement':'floor','position':[x,0,1]}for i,x in [('a',-1),('b',1)]]
            merged=self.run_tool('build',self.job(root,'merged',basePackage='first/validation.home3d',placements=places,scenarios=self.stateful_scenarios('new-a','new-b')))
            self.assertEqual(merged['sourcePreservation'],'passed')
            with zipfile.ZipFile(root/'merged/validation.home3d') as z:
                new=json.loads(z.read('experience.json'));self.assertEqual(new['rules'][:4],old['rules']);self.assertEqual(len(new['rules']),8)
            code="""const s=require(process.argv[1]),f=require('fs');(async()=>{const p=await s.readPackage(f.readFileSync(process.argv[2])),r=s.createDemoRuntime(p),h=await import(process.argv[3]),c=JSON.parse(f.readFileSync(process.argv[4])),d=JSON.parse(f.readFileSync(process.argv[5]));r.dispatch({deviceId:'device-a',capabilityKey:'power',operation:'write',value:true});console.log(JSON.stringify(h.readDeviceState(r,'device-a',c,d)))})().catch(e=>{console.error(e);process.exit(1)})"""
            cp=subprocess.run([NODE,'-e',code,str(SDK),str(root/'first/validation.home3d'),(SKILL/'scripts/device_state.mjs').as_uri(),str(asset/'device-contract.json'),str(asset/'device-state.json')],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr);self.assertEqual(json.loads(cp.stdout)['summary'],{'known':True,'value':'running'})
            self.run_tool('build',self.job(root,'again',scenarios=self.stateful_scenarios()))
            self.assertEqual((root/'first/validation.home3d').read_bytes(),(root/'again/validation.home3d').read_bytes())

    def test_stateful_bad_refs_actions_and_missing_evidence_do_not_publish(self):
        for case in ['cross-device','wrong-scope','invalid-enum','missing-description','command-is-state','missing-state-check','missing-effect-check','wrong-effect']:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);asset=self.stateful_fixture(root);scenarios=self.stateful_scenarios()
                if case in ['cross-device','wrong-scope','invalid-enum']:
                    p=asset/'behavior.template.json';v=json.loads(p.read_text())
                    if case=='cross-device':v['rules'][0]['actions'][0]['deviceId']='device-other'
                    elif case=='wrong-scope':v['rules'][0]['when']['target']['controlObjectId']='missing'
                    else:v['rules'][0]['actions'][0]['value']='invalid'
                    self.write(p,v)
                elif case=='missing-description':
                    p=asset/'device-asset.json';v=json.loads(p.read_text());del v['entries']['stateDescription'];self.write(p,v)
                elif case=='command-is-state':
                    p=asset/'device-contract.json';v=json.loads(p.read_text());v['scopes'][0]['capabilities'][1]['access']='write';self.write(p,v)
                elif case=='missing-state-check':scenarios=[]
                elif case=='missing-effect-check':scenarios[0]['steps']=[x for x in scenarios[0]['steps'] if 'expectEffect' not in x]
                else:scenarios[0]['steps'][3]['expectEffect']['value']=False
                self.run_tool('seal',asset);self.run_tool('build',self.job(root,scenarios=scenarios),False)
                self.assertFalse((root/'out').exists())

    def test_sdk_state_read_preserves_scopes_and_unknown_instead_of_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);asset=self.stateful_fixture(root)
            c=json.loads((asset/'device-contract.json').read_text())
            c['scopes']=[{'controlObjectId':key,'capabilities':[{'key':'state','behavior':'property','access':'read','value':{'type':'boolean'},**({'initialValue':False} if key=='left' else {})}]} for key in ['left','right']]
            c['presentation']={'controls':[],'effects':[]};self.write(asset/'device-contract.json',c)
            self.write(asset/'bindings.template.json',{'schema':'home3d.presentation-template.v1','bindings':[]})
            refs=[{'controlObjectId':key,'capabilityKey':'state'} for key in ['left','right']]
            self.write(asset/'device-state.json',{'schema':'home3d.device-state-description.v1','mode':'simulation','summaryRef':refs[0],'readableRefs':refs})
            self.write(asset/'behavior.template.json',{'schema':'home3d.device-behavior-template.v1','version':1,'mode':'simulation','rules':[]})
            self.run_tool('seal',asset)
            scenarios=[{'name':'scoped current state','steps':[{'expect':{'ref':{'deviceId':'device-a',**refs[0]},'value':False}}]}]
            report=self.run_tool('build',self.job(root,scenarios=scenarios))
            values=report['sdkStateRead'][0]['values'];self.assertEqual(values[0]['value'],False);self.assertTrue(values[0]['known']);self.assertFalse(values[1]['known']);self.assertNotIn('value',values[1])

    def continuous_fixture(self,root):
        asset=self.stateful_fixture(root)
        contract=json.loads((asset/'device-contract.json').read_text())
        contract['scopes'][0]['capabilities'] += [
            {'key':'runningPhase','behavior':'property','access':'read','value':{'type':'number','minimum':0,'maximum':1},'initialValue':0},
            {'key':'position','behavior':'property','access':'read-write','value':{'type':'number','minimum':0,'maximum':100},'initialValue':0}]
        contract['simulation']['visualCycles']=[{'id':'continuous-flow','target':{'capabilityKey':'runningPhase'},'when':{'target':{'capabilityKey':'operationState'},'value':'running'},'from':0,'to':1,'durationMs':1800}]
        contract['simulation']['transitions']=[{'target':{'capabilityKey':'position'},'durationMs':2400}]
        contract['presentation']['effects'] += [
            {'id':'flow','source':{'capabilityKey':'runningPhase'},'slot':'flow','channel':'node.position.x','mapping':{'kind':'linear','input':[0,1],'output':[0,.1]}},
            {'id':'position','source':{'capabilityKey':'position'},'slot':'position','channel':'node.scale.x','mapping':{'kind':'linear','input':[0,100],'output':[1,.1]}}]
        self.write(asset/'device-contract.json',contract)
        bindings=json.loads((asset/'bindings.template.json').read_text());bindings['bindings'] += [{'slot':slot,'target':{'kind':'node','name':'FURN_A'}} for slot in ['flow','position']]
        self.write(asset/'bindings.template.json',bindings)
        meta=json.loads((asset/'device-asset.json').read_text());meta['target']['sdkVersion']='0.3.4';meta['target']['requiredCapabilities'].append('device.visual-cycles.v1')
        self.write(asset/'device-asset.json',meta);self.run_tool('seal',asset)
        return asset

    def test_continuous_effect_keeps_frames_without_blocking_finite_motion_or_handoff(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);self.continuous_fixture(root)
            steps=[
                {'action':{'deviceId':'device-a','capabilityKey':'power','operation':'write','value':True}},
                {'expect':{'ref':{'deviceId':'device-a','capabilityKey':'operationState'},'value':'running'}},
                {'expectEffect':{'instanceId':'a','target':{'kind':'node','name':'FURN_A'},'channel':'node.visible','value':True}},
                {'advanceMs':900},{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'runningPhase'},'value':.5}},
                {'expectPendingTransitions':True,'expectBlockingTransitions':False},
                {'runtime':'resume'},
                {'guidedScene':{'id':'finite-motion','actions':[{'deviceId':'device-b','capabilityKey':'position','operation':'write','value':100}]}},
                {'advanceMs':1200,'expectGuidedStatus':'running','expectBlockingTransitions':True},
                {'expect':{'ref':{'deviceId':'device-b','capabilityKey':'position'},'value':50}},
                {'advanceMs':1200,'expectGuidedStatus':'awaiting-presentation','expectPendingTransitions':True,'expectBlockingTransitions':False},
                {'acknowledgeGuidedFrame':True,'expectGuidedStatus':'completed'},
                {'handoff':True},{'expect':{'ref':{'deviceId':'device-b','capabilityKey':'position'},'value':100}},
                {'advanceMs':300},{'expect':{'ref':{'deviceId':'device-a','capabilityKey':'runningPhase'},'value':0}},
                {'expect':{'ref':{'deviceId':'device-b','capabilityKey':'runningPhase'},'value':0}},
                {'action':{'deviceId':'device-a','capabilityKey':'power','operation':'write','value':False}},
                {'expectPendingTransitions':False,'expectBlockingTransitions':False}]
            report=self.run_tool('build',self.job(root,scenarios=[{'name':'continuous plus finite motion and handoff','steps':steps}]))
            self.assertEqual(report['sdk']['version'],'0.3.5');self.assertEqual(report['continuousEffects']['status'],'passed')
            self.assertEqual(len(report['continuousEffects']['checks']),2)
            self.assertTrue(all(c['stableHandoff']=='passed' for c in report['continuousEffects']['checks']))
            with zipfile.ZipFile(root/'out/validation.home3d')as z:self.assertIn('device.visual-cycles.v1',json.loads(z.read('package.json'))['requiredCapabilities'])
            places=[{'instanceId':'new-'+i,'floorId':'floor-test','roomId':'room-test','placement':'floor','position':[x,0,1]}for i,x in [('a',-1),('b',1)]]
            merged=self.run_tool('build',self.job(root,'merged',basePackage='out/validation.home3d',placements=places,scenarios=self.stateful_scenarios('new-a','new-b')))
            self.assertEqual(merged['sourcePreservation'],'passed');self.assertEqual(len(merged['continuousEffects']['checks']),4)

    def test_continuous_phase_scope_is_preserved_in_automatic_sdk_checks(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);asset=self.continuous_fixture(root)
            c=json.loads((asset/'device-contract.json').read_text());phase=next(v for v in c['scopes'][0]['capabilities']if v['key']=='runningPhase')
            c['scopes'][0]['capabilities'].remove(phase);c['scopes'].append({'controlObjectId':'motor','outputId':'fan','capabilities':[phase]})
            scope={'controlObjectId':'motor','outputId':'fan'};c['simulation']['visualCycles'][0]['target'].update(scope);c['presentation']['effects'][1]['source'].update(scope)
            self.write(asset/'device-contract.json',c);self.run_tool('seal',asset)
            report=self.run_tool('build',self.job(root,scenarios=self.stateful_scenarios()))
            self.assertTrue(all(c['target']['controlObjectId']=='motor'and c['target']['outputId']=='fan'for c in report['continuousEffects']['checks']))

    def test_unsafe_continuous_contracts_and_unfinished_handoff_do_not_publish(self):
        for case in ['missing-capability','old-target-sdk','old-phase-writer','no-changing-effect','unfinished-handoff','wrong-frame-demand','unsupported-consumer']:
            with self.subTest(case=case),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp);asset=self.continuous_fixture(root);scenarios=self.stateful_scenarios();extra={}
                if case in ['missing-capability','old-target-sdk']:
                    p=asset/'device-asset.json';v=json.loads(p.read_text())
                    if case=='missing-capability':v['target']['requiredCapabilities'].remove('device.visual-cycles.v1')
                    else:v['target']['sdkVersion']='0.3.1'
                    self.write(p,v)
                elif case=='old-phase-writer':
                    p=asset/'behavior.template.json';v=json.loads(p.read_text());v['rules'][0]['actions'].append({'capabilityKey':'runningPhase','operation':'observe','sample':True,'value':1});self.write(p,v)
                elif case=='no-changing-effect':
                    p=asset/'device-contract.json';v=json.loads(p.read_text());v['presentation']['effects'][1]['mapping']['output']=[0,0];self.write(p,v)
                elif case=='unfinished-handoff':scenarios[0]['steps'] += [{'action':{'deviceId':'device-b','capabilityKey':'position','operation':'write','value':100}},{'handoff':True}]
                elif case=='wrong-frame-demand':scenarios[0]['steps'].insert(1,{'expectPendingTransitions':False})
                else:
                    meta=json.loads((asset/'device-asset.json').read_text());extra['consumerCapabilities']=[c for c in meta['target']['requiredCapabilities']if c!='device.visual-cycles.v1']
                self.run_tool('seal',asset);self.run_tool('build',self.job(root,scenarios=scenarios,**extra),False)
                self.assertFalse((root/'out').exists())
