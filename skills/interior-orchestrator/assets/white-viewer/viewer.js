(async()=>{
'use strict';
const c=JSON.parse(document.getElementById('white-config').textContent),E=window.JDSF_ENGINE,canvas=document.querySelector('canvas'),stage=document.getElementById('stage');
const renderer=new E.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true}),scene=new E.Scene(),camera=new E.OrthographicCamera(-5,5,4,-4,.05,Math.max(160,c.shadows.frustum.far*2)),controls=new E.OrbitControls(camera,canvas),studio=WhiteStudio.create(E,renderer,scene,c);controls.enableDamping=true;controls.maxPolarAngle=Math.PI*.49;controls.minZoom=.5;controls.maxZoom=4;
if(c.studio.backgroundHighlight){
 const backdrop=document.createElement('canvas');backdrop.width=backdrop.height=512;
 const ctx=backdrop.getContext('2d'),gradient=ctx.createLinearGradient(320,408,512,0);
 gradient.addColorStop(0,c.studio.background);gradient.addColorStop(1,c.studio.backgroundHighlight);
 ctx.fillStyle=gradient;ctx.fillRect(0,0,512,512);
 scene.background=new E.Texture(backdrop);scene.background.colorSpace=E.SRGBColorSpace;scene.background.needsUpdate=true;
}else{
const ground=new E.Mesh(new E.PlaneGeometry(Math.max(...c.boundsM.slice(2))*10,Math.max(...c.boundsM.slice(2))*10),new E.MeshStandardMaterial({color:c.studio.ground,roughness:1}));ground.rotation.x=-Math.PI/2;ground.position.set(...c.studio.groundPosition);ground.receiveShadow=true;scene.add(ground);
}
let active=c.defaultView;function resize(){const w=stage.clientWidth,h=stage.clientHeight,ref=c.views[active].width,v=Math.max(ref/c.camera.aspectReference,ref*.8/(w/h));renderer.setSize(w,h,false);camera.left=-v*w/h/2;camera.right=-camera.left;camera.top=v/2;camera.bottom=-v/2;camera.updateProjectionMatrix();}
function focus(id){active=id;const v=c.views[id];controls.enableDamping=false;controls.update();camera.position.set(...v.position);controls.target.set(...v.target);camera.zoom=1;resize();controls.update();controls.enableDamping=true;document.getElementById('view').textContent=v.name;document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===id)));}
for(const [id,v]of Object.entries(c.views)){const b=document.createElement('button');b.textContent=v.name;b.dataset.view=id;b.onclick=()=>focus(id);document.getElementById('views').appendChild(b);}
let model;try{const bytes=Uint8Array.from(atob(document.getElementById('white-model').textContent.trim()),v=>v.charCodeAt(0)).buffer;model=await new Promise((resolve,reject)=>new E.GLTFLoader().parse(bytes,'',g=>resolve(g.scene),reject));studio.prepareModel(model);scene.add(model);document.getElementById('loading').hidden=true;document.body.dataset.ready='true';document.body.dataset.profile=c.profileId;document.body.dataset.renderConfig=JSON.stringify(c);}catch(error){document.getElementById('loading').textContent='模型载入失败：'+error.message;throw error;}
const luminous=[];model.traverse(o=>{if(!o.isMesh||!c.fixtures.some(f=>f.id===o.userData.object_id))return;const mats=Array.isArray(o.material)?o.material:[o.material];o.material=Array.isArray(o.material)?mats.map(m=>m.clone()):mats[0].clone();for(const m of Array.isArray(o.material)?o.material:[o.material])if(m.emissiveIntensity>0)luminous.push([m,m.emissiveIntensity]);});
document.getElementById('lamp').disabled=!c.fixtures.length;document.getElementById('lamp').onclick=e=>{const on=e.currentTarget.getAttribute('aria-pressed')!=='true';studio.setFixturePower(on);luminous.forEach(([m,value])=>m.emissiveIntensity=on?value:0);e.currentTarget.setAttribute('aria-pressed',String(on));e.currentTarget.textContent=on?'局部灯光：开':'局部灯光：关';};
document.getElementById('reset').onclick=()=>focus(active);new ResizeObserver(resize).observe(stage);focus(active);renderer.setAnimationLoop(()=>{controls.update();renderer.render(scene,camera);});
})();
