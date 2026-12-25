import json, math, pathlib, sys
p = pathlib.Path(sys.argv[1]); p.mkdir(parents=True, exist_ok=True)
for name,x,n,kind,block,shadow in [
 ('seam_open',3.95,[.6,.8,0],'point',False,True),('seam_blocked',3.95,[.6,.8,0],'point',True,True),('seam_unshadowed',3.95,[.6,.8,0],'point',True,False),
 ('away_open',3.2,[.6,.8,0],'point',False,True),('away_blocked',3.2,[.6,.8,0],'point',True,True),
 ('floor_open',3.95,[0,1,0],'point',False,True),('floor_blocked',3.95,[0,1,0],'point',True,True),
 ('spot_open',3.95,[.6,.8,0],'spot',False,True),('spot_blocked',3.95,[.6,.8,0],'spot',True,True)]:
    pos=[x,0,0]; eye=[pos[k]+3*n[k] for k in range(3)]; rot=[-n[1]*math.sqrt(.5),n[0]*math.sqrt(.5),0,math.sqrt(.5)]
    light={'position':[0,4,0],'color':[1,1,1],'intensity':800,'range':30}
    if shadow:light['cast_shadow']={'near':.1,'bias':0}
    if kind=='spot':light.update(direction=[x,-4,0],inner_angle=.5,outer_angle=.7)
    doc={'camera':{'eye':eye,'target':pos,'up':[0,0,1], 'fov_y':.4,'near':.1,'far':40},'clear':[0,0,0,1],'ambient':[0,0,0],'sun':{'direction':[0,1,0],'color':[0,0,0]},'csm':{'resolution':64,'max_distance':20},'materials':[{'base_color':[1,1,1,1],'roughness':1}], 'nodes':[{'name':'receiver','primitive':'plane','material':0,'rotation':rot,'scale':[.8,.8,1],'translation':pos,'cast_shadow':False,'receive_shadow':True}]}
    doc['points' if kind=='point' else 'spots']=[light]
    if block:doc['nodes'].append({'name':'blocker','primitive':'box','material':0,'scale':[1.5,1.5,1.5],'translation':[2,2,0],'cast_shadow':True,'receive_shadow':False})
    (p/f'{name}.json').write_text(json.dumps(doc)+'\n')
