"""Verify the shipped GLB variants in place, without touching Blender, level data or Git."""
import csv, json, struct, sys
from pathlib import Path
import numpy as np
from verify import check
from contextlib import redirect_stdout
from io import StringIO
root=Path(__file__).resolve().parents[1]
def read(path):
 raw=(root/path).read_bytes()
 end=20+struct.unpack_from('<I',raw,12)[0]
 doc=json.loads(raw[20:end])
 for mat in doc['materials']:
  assert all(0<=v<=1 for v in mat.get('emissiveFactor',[]))
  p=mat['pbrMetallicRoughness']
  assert all(0<=v<=1 for v in p['baseColorFactor']+[p['metallicFactor'],p['roughnessFactor']])
 for pic in doc.get('images',[]):assert 'bufferView' in pic
 def val(i):
  a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']]
  return np.frombuffer(raw,dtype='<f4',count=v['byteLength']//4,offset=end+8+v.get('byteOffset',0)).reshape(a['count'],-1)
 return doc,val
items=json.loads((root/'Manifest.json').read_text(encoding='utf-8'))
models={m['id']:m for m in items}
assert len(models)==len(items)==62
with (root/'Models.tsv').open(encoding='utf-8-sig') as file:
 assert [r['GLB'] for r in csv.DictReader(file,delimiter='\t')]==[m['path'] for m in items]
for m in items:
 assert (root/m['preview']).is_file()
 for path in filter(None,[m['path'],m['sk']]):
  d,ac=read(path)
  assert {x['name'].replace('A_SK_', 'A_', 1) for x in d.get('animations',[])}==set(m['clips'])
  assert sum(d['accessors'][q['indices']]['count']//3 for g in d['meshes'] for q in g['primitives'])==m['triangles']
  tbl={n['name']:n for n in d['nodes']}
  parents={d['nodes'][c]['name']:n['name'] for n in d['nodes'] for c in n.get('children',[])}
  for node in m['nodes']+([] if path==m['sk'] else m['sockets']):
   x,y,z=tbl[node['id']]['translation']
   delta=np.max(np.abs(np.array([x,z,y])*100-node['xyz_cm']))
   assert delta<.001 and parents.get(node['id'])==node['parent'],(path,node,delta)
  if path==m['sk']:assert len(d['skins'])==1 and len(d['skins'][0]['joints'])==len(m['nodes'])
files=sorted((root/'FT95').glob('*/*.glb'))+sorted((root/'Skeletal').glob('*.glb'))+sorted(root.glob('[01]*/*.glb'))
assert len(files)==119
for f in files:
 buf=StringIO()
 with redirect_stdout(buf):check(f)
 result=buf.getvalue()
 assert all(s not in result for s in ['bad ','reverse','zero geo','UV0zero','not ortho']),(f,result)
 for line in result.splitlines():
  if line.startswith('ib error'):assert float(line.split()[-1])<.00001
def hook(id,key):
 return np.array(next(q['xyz_cm'] for q in models[id]['sockets'] if q['id']=='FX_'+key))
def at(id,key,t):
 doc,value=read(models[id]['path'])
 a=doc['animations'][0];p=hook(id,key)/100
 for c in a['channels']:
  assert c['target']['node']==0
  s=a['samplers'][c['sampler']]
  ts=value(s['input']).ravel();vs=value(s['output'])
  j=max(0,min(np.searchsorted(ts,t,side='right')-1,len(ts)-2))
  f=np.clip((t-ts[j])/(ts[j+1]-ts[j]),0,1)
  if c['target']['path']=='translation':tr=((1-f)*vs[j]+f*vs[j+1])[[0,2,1]]
  else:
   v,w=vs[j:j+2]
   if np.dot(v,w)<0:w=-w
   a0=np.arccos(np.clip(np.dot(v,w),-1,1))
   q=(np.sin((1-f)*a0)*v+np.sin(f*a0)*w)/np.sin(a0) if a0>1e-5 else v
   u=-q[:3][[0,2,1]]
   p=p+2*np.cross(u,np.cross(u,p)+q[3]*p)
 return (tr+p)*100
tip=hook('Table','Plate')+hook('Plate','Pasta')+at('Pasta','Tip',.8)
catch=hook('Table','Fork')+at('ForkTool','Catch',.8)
assert np.linalg.norm(tip-catch)<.02,(tip,catch)
for side,sign in [('R',1),('L',-1)]:
 offset=hook('LightSled','TinyHand_'+side)-hook('LightSled','Pilot')
 assert np.linalg.norm(offset-[1.1,sign*2.3,1.6])<.1
print('GLB',len(files),'Models',len(items),'Skins',sum(bool(m['sk']) for m in items),'Clips',sum(len(m['clips']) for m in items),'Sockets',sum(len(m['sockets']) for m in items))
print('QTE at 0.8 s (cm)',tip.round(4),'error (mm)',round(np.linalg.norm(tip-catch)*10,6))
# Revision 02. Confirm that the new maps and effects survived both export paths.
for key in ('Duck','Jar','MiniJar','Radio','Ember1001','EmberGold','EmberViolet','BotRed'):
 model=models[key]
 for path in filter(None,(model['path'],model['sk'])):
  d,_=read(path)
  table={m['name']:m for m in d['materials']}
  assert set(table)==set(model['slots'])
  if key=='Duck':
   for name in ['M_Wool_Knit','M_Wool_Fleece','M_Plume_Indigo','M_Plume_Mallard']:
    slot=table[name]
    assert slot['normalTexture']['scale']>0 and 'metallicRoughnessTexture' in slot['pbrMetallicRoughness']
    assert max(slot['extensions']['KHR_materials_sheen']['sheenColorFactor'])>0
  elif key.endswith('Jar'):
   ex=table['M_Jar_SodaLime']['extensions']
   assert ex['KHR_materials_transmission']['transmissionFactor']==.97 and ex['KHR_materials_ior']['ior']==1.51
  elif key=='Radio':
   assert 'normalTexture' in table['M_Radio_Shell'] and 'baseColorTexture' in table['M_Radio_Display']['pbrMetallicRoughness']
  else:
   assert 2<model['size_cm'][2]<3.5 and 'KHR_materials_emissive_strength' in d['extensionsUsed']
  for slot in d['materials']:
   for sub in [slot,slot['pbrMetallicRoughness']]:
    for name,tex in sub.items():
     if name.endswith('Texture'):
      pic=d['images'][d['textures'][tex['index']]['source']]
      assert d['bufferViews'][pic['bufferView']]['byteLength']>0
for suffix,xyz in [('L',[1.1,-2.3,1.65]),('R',[1.1,2.3,1.65])]:
 assert np.allclose(hook('LightSled','Pilot')+xyz+hook('Ember1001','Contact_'+suffix),hook('LightSled','TinyHand_'+suffix))
print('8 updated models, embedded PBR maps and steering offsets OK')

# 03. Keep the glow gradient connected in both representations and audit far meshes.
for key in ('Ember1001','EmberGold','EmberViolet','BotRed'):
 for path in (models[key]['path'],models[key]['sk']):
  d,_=read(path)
  ids={n['name'] for n in d['nodes']}
  assert 'Head' in ids
  assert 'Crown' in ids and 'Lid_L' in ids
  assert ('Lid_R' in ids) == (key != 'BotRed')
  for side in ('L','R'):
   for node in ('Eye','Flare','Arm','Forearm','Hand','Fin','Thigh','Shin'):
    assert node+'_'+side in ids
  if key=='Ember1001':
   for side in ('L','R'):
    assert 'Spark_'+side in ids
    assert any(q['id']=='FX_Contact_'+side and q['parent']=='Spark_'+side for q in models[key]['sockets'])
  for suffix in ('_Face','_Heart','_Veil','_Iris'):
   ma=next(m for m in d['materials'] if m['name'].endswith(suffix))
   if suffix=='_Veil':
    assert ma['doubleSided'] and ma['alphaMode']=='BLEND'
   assert ma['emissiveTexture']==ma['pbrMetallicRoughness']['baseColorTexture']
 path='Swarm/SM_'+key+'_Far.glb'
 d,_=read(path)
 assert len(d['materials'])==len(d['meshes'])==len(d['meshes'][0]['primitives'])==1
 assert d['accessors'][d['meshes'][0]['primitives'][0]['indices']]['count']==116*3
 buf=StringIO()
 with redirect_stdout(buf):check(root/path)
 assert all(s not in buf.getvalue() for s in ['bad ','reverse','zero geo','UV0zero','not ortho'])
print('Four pixie rigs, faces, transparent wings and four far meshes OK')

d,_=read('Previews/WLG_Pixies_04.glb')
assert len(d['scenes'][0]['nodes'])==4 and len(d['animations'])==1
assert all(abs(d['accessors'][s['input']]['max'][0]-8)<1e-5 for s in d['animations'][0]['samplers'])
assert sum(d['accessors'][v['indices']]['count']//3 for g in d['meshes'] for v in g['primitives'])==sum(models[k]['triangles'] for k in ('Ember1001','EmberGold','EmberViolet','BotRed'))
print('04: winks, eyelids and the 8 s lineup OK')
