"""Portable authoring defaults and actual volumetric geometry, without Blender or a live service."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'skills/interior-device-package/scripts/visual_feedback.mjs'
SDK = ROOT / 'skills/interior-home3d/scripts/vendor/home3d-package.cjs'
NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'Node required')
class DeviceVisualTests(unittest.TestCase):
    def js(self, source):
        prelude = f"import assert from 'node:assert/strict';import * as v from {json.dumps(TOOL.as_uri())};\n"
        result = subprocess.run([NODE, '--input-type=module', '-e', prelude + source], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_native_feedback_defaults_and_explicit_user_overrides(self):
        self.js("""
          for (const kind of ['light','air-conditioner','television','robot-vacuum','curtain'])
            assert.equal(v.resolveVisualFeedback(kind).outline,false);
          assert.equal(v.resolveVisualFeedback('robot-vacuum').primaryFeedback,'native-motion');
          assert.equal(v.resolveVisualFeedback('curtain').primaryFeedback,'native-motion');
          assert.equal(v.resolveVisualFeedback('status-device').outline,true);
          assert.equal(v.resolveVisualFeedback('unknown-device').requiresDecision,true);
          assert.equal(v.resolveVisualFeedback('unknown-device').outline,false);
          assert.equal(v.resolveVisualFeedback('curtain',{outline:true}).outline,true);
          assert.equal(v.resolveVisualFeedback('status-device',{outline:false}).outline,false);
          assert.equal(v.resolveVisualFeedback('status-device',{outline:false}).primaryFeedback,'state-indicator');
          assert.equal(v.resolveVisualFeedback('curtain',{outline:undefined}).outline,false);
          assert.throws(()=>{v.VISUAL_PROFILE.categories.curtain.outline=true;});
          assert.equal(v.resolveVisualFeedback('curtain').outline,false,'Override does not mutate defaults');
          assert.throws(()=>v.resolveVisualFeedback('curtain',{outline:'false'}));
          assert.throws(()=>v.resolveVisualFeedback('curtain',{deviceId:'hard-coded'}));
        """)

    def test_closed_non_degenerate_volume_with_unit_normals_and_fading_alpha(self):
        self.js("""
          const options={lengthM:.9,dropM:.4},before=JSON.stringify(options),g=v.createAirflowPlume(options);
          assert.equal(JSON.stringify(options),before);
          assert.deepEqual(g,v.createAirflowPlume(options),'Deterministic geometry');
          const edges=new Map();let signedVolume=0;
          for(let i=0;i<g.indices.length;i+=3){
            const ids=g.indices.slice(i,i+3),p=ids.map(j=>g.positions.slice(j*3,j*3+3));
            const a=p[1].map((x,k)=>x-p[0][k]),b=p[2].map((x,k)=>x-p[0][k]);
            const cross=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
            assert(Math.hypot(...cross)>1e-10,'Nondegenerate triangles');
            signedVolume+=(p[0][0]*(p[1][1]*p[2][2]-p[1][2]*p[2][1])+p[0][1]*(p[1][2]*p[2][0]-p[1][0]*p[2][2])+p[0][2]*(p[1][0]*p[2][1]-p[1][1]*p[2][0]))/6;
            for(let j=0;j<3;j++){const x=ids[j],y=ids[(j+1)%3],key=[Math.min(x,y),Math.max(x,y)].join(':');const row=edges.get(key)||{count:0,balance:0};row.count++;row.balance+=x<y?1:-1;edges.set(key,row);}
          }
          assert(signedVolume>.02,'Outward, genuinely 3D volume');
          assert([...edges.values()].every(e=>e.count===2&&e.balance===0),'Watertight, consistent winding');
          for(let i=0;i<g.normals.length;i+=3)assert(Math.abs(Math.hypot(...g.normals.slice(i,i+3))-1)<1e-10);
          assert(g.positions.every(Number.isFinite));assert(g.colors.every(x=>x>=0&&x<=1));
          assert(g.bounds.max[0]-g.bounds.min[0]>.8);
          assert.equal(g.colors[3],.85);assert.equal(g.colors.at(-1),0,'No sharp opaque far cap');
        """)

    def test_side_and_top_views_keep_volume_and_flat_geometry_is_detected(self):
        self.js("""
          const report=v.measureAirflowViews(v.createAirflowPlume());
          assert.equal(report.status,'passed');assert.equal(report.views.length,21);
          assert(report.views.every(row=>row.relativeToFront>=.2));
          const flat={positions:[-.32,0,0,.32,0,0,-.43,-.48,-.86,.43,-.48,-.86],indices:[0,2,1,1,2,3]};
          const rejected=v.measureAirflowViews(flat);
          assert.equal(rejected.status,'needs-review');
          assert(rejected.views.filter(v=>Math.abs(v.yawDeg)===90&&v.pitchDeg===0).every(v=>v.relativeToFront<.001));
          assert.throws(()=>v.measureAirflowViews(flat,{minimumRelativeArea:0}));
          assert.throws(()=>v.measureAirflowViews(flat,{pitchDegs:[90]}));
        """)

    def test_invalid_inputs_and_resource_budgets_are_rejected(self):
        self.js("""
          for(const options of [null,[],{lengthM:0},{dropM:-1},{startWidthM:Infinity},
            {radialSegments:100000},{lengthSegments:1},{alpha:2},{alpha:false},
            {startThicknessM:.5,maxThicknessM:.1},{fadeExponent:NaN},{deviceId:'x'}])
              assert.throws(()=>v.createAirflowPlume(options),JSON.stringify(options));
        """)

    def test_cli_generates_geometry_and_refuses_to_overwrite_an_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root/'params.json', root/'mesh.json'
            source.write_text('{}')
            command = [NODE, str(TOOL), 'geometry', str(source), str(output)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(output.read_text())['multiAngle']['status'], 'passed')
            before = output.read_bytes()
            retry = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(output.read_bytes(), before)

    def test_generated_colored_mesh_is_accepted_by_the_official_sdk(self):
        geometry = json.loads(self.js('console.log(JSON.stringify(v.createAirflowPlume()));'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary, views, accessors = bytearray(), [], []
            def accessor(values, width, kind, component):
                chunk = struct.pack('<' + kind*len(values), *values)
                views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(chunk)})
                binary.extend(chunk)
                item = {'bufferView': len(views)-1, 'componentType': component,
                        'count': len(values)//width, 'type': {1:'SCALAR',3:'VEC3',4:'VEC4'}[width]}
                if not accessors:
                    item.update(min=geometry['bounds']['min'], max=geometry['bounds']['max'])
                accessors.append(item)
                return len(accessors)-1
            attributes = {'POSITION': accessor(geometry['positions'],3,'f',5126),
                          'NORMAL': accessor(geometry['normals'],3,'f',5126),
                          'COLOR_0': accessor(geometry['colors'],4,'f',5126)}
            indices = accessor(geometry['indices'],1,'I',5125)
            document = {'asset': {'version':'2.0'}, 'scene':0, 'scenes':[{'nodes':[0]}],
                        'nodes':[{'name':'AirVolume','mesh':0}], 'buffers':[{'byteLength':len(binary)}],
                        'bufferViews':views, 'accessors':accessors,
                        'materials':[{'name':'CoolAir','alphaMode':'BLEND','doubleSided':True,
                          'pbrMetallicRoughness':{'baseColorFactor':[.01,.35,1,.24],'metallicFactor':0,'roughnessFactor':.8},'emissiveFactor':[.01,.35,1]}],
                        'meshes':[{'primitives':[{'attributes':attributes,'indices':indices,'material':0}]}]}
            text = json.dumps(document).encode(); text += b' '*(-len(text)%4)
            binary += b'\0'*(-len(binary)%4)
            glb = struct.pack('<III',0x46546c67,2,28+len(text)+len(binary))+struct.pack('<II',len(text),0x4e4f534a)+text+struct.pack('<II',len(binary),0x004e4942)+binary
            file = root/'airflow.glb'; file.write_bytes(glb)
            script = f"const fs=require('node:fs'),sdk=require({json.dumps(str(SDK))});sdk.inspectModel(fs.readFileSync({json.dumps(str(file))}),'airflow.glb').then(m=>{{require('node:assert/strict').equal(m.document.accessors[2].type,'VEC4');console.log('SDK_GEOMETRY_PASSED')}});"
            result = subprocess.run([NODE,'-e',script],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('SDK_GEOMETRY_PASSED',result.stdout)
