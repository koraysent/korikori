import bpy, math, sys, time
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
def mat(n,c,rough=.6,bump=.12,scale=18):
    m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; b=t.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value=rough
    nz=t.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value=scale; nz.inputs["Detail"].default_value=6
    co=t.nodes.new("ShaderNodeTexCoord"); t.links.new(co.outputs["Object"],nz.inputs["Vector"])
    r=t.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position=.3; r.color_ramp.elements[1].position=.7
    r.color_ramp.elements[0].color=(*[x*.8 for x in c],1); r.color_ramp.elements[1].color=(*c,1)
    t.links.new(nz.outputs["Fac"],r.inputs["Fac"]); t.links.new(r.outputs["Color"],b.inputs["Base Color"])
    bp=t.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value=bump; bp.inputs["Distance"].default_value=.05
    t.links.new(nz.outputs["Fac"],bp.inputs["Height"]); t.links.new(bp.outputs["Normal"],b.inputs["Normal"])
    return m
CREAM=mat("cream",(.90,.56,.24)); CORAL=mat("coral",(.80,.09,.06)); CORAL2=mat("coral2",(.95,.50,.22))
DARK=mat("dark",(.03,.02,.02),.35,0); WHITE=mat("white",(.9,.87,.8)); BLUSH=mat("blush",(.9,.3,.22))
GREEN=mat("green",(.22,.36,.10)); STONE=mat("stone",(.55,.47,.37),.9,.5,6); BG=mat("bg",(.45,.72,.74),.9,.05,3)
root=bpy.data.objects.new("root",None); S.collection.objects.link(root)
def tube(n,pts,rad,m,parent=root,closed=False):
    c=bpy.data.curves.new(n,"CURVE"); c.dimensions="3D"; c.bevel_depth=1; c.bevel_resolution=8; c.use_fill_caps=True; c.resolution_u=8
    s=c.splines.new("NURBS"); s.points.add(len(pts)-1); s.use_endpoint_u=True; s.order_u=4
    for p,q,r in zip(s.points,pts,rad): p.co=(*q,1); p.radius=r
    o=bpy.data.objects.new(n,c); S.collection.objects.link(o); o.data.materials.append(m); o.parent=parent; return o
def ball(n,l,s,m,parent=root):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,location=l); o=bpy.context.object; o.name=n
    o.scale=s if hasattr(s,'__len__') else (s,)*3; bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent=parent; return o
# body
tube("body",[(-1.9,0,.05),(-1.5,0,.13),(-.8,0,.24),(0,0,.3),(.7,0,.34),(1.15,0,.6),(1.3,0,1.05),(1.33,0,1.35)],[.02,.13,.25,.32,.34,.33,.34,.34],CREAM)
head=bpy.data.objects.new("head",None); S.collection.objects.link(head); head.parent=root; head.location=(1.33,0,1.3)
ball("skull",(.04,0,.15),(.47,.44,.43),CREAM,head)
# shell: shrinking spiral tube
sh=bpy.data.objects.new("shell",None); S.collection.objects.link(sh); sh.parent=root; sh.location=(-.3,0,1.12)
N=110; pts=[];rad=[]
for i in range(N):
    t=i/(N-1); a=-1.35+t*2*math.pi*2.6; R=.70*math.exp(-1.9*t)
    pts.append((R*math.cos(a),-.28*t,R*math.sin(a))); rad.append(.40*math.exp(-1.6*t))
tube("spiral",pts,rad,CORAL,sh); 
ball("lip",pts[0],rad[0]*1.0,CORAL,sh); ball("hub",(0,-.27,0),(.15,.12,.15),CORAL2,sh)
p2=[(x*1.0,y-r*.93,z) for (x,y,z),r in zip(pts,rad)]
tube("stripe",p2,[r*.13 for r in rad],CORAL2,sh)
# face, turned to camera
fc=bpy.data.objects.new("face",None); S.collection.objects.link(fc); fc.parent=head; fc.rotation_euler=(0,0,math.radians(-66))
lids=[]
for k,y in enumerate((-.2,.2)):
    tube("stalk",[(.05,y*.7,.4),(.05,y*.9,.62),(.08,y*1.15,.84)],[.075,.06,.06],CREAM,fc)
    ball("eye",(.09,y*1.2,.93),.165,WHITE,fc); ball("pupil",(.225,y*1.17,.905),(.04,.07,.08),DARK,fc)
    l=ball("lid",(.09,y*1.2,.93),.182,CREAM,fc)
    bm=l.data; import bmesh; b=bmesh.new(); b.from_mesh(bm)
    bmesh.ops.delete(b,geom=[v for v in b.verts if v.co.z<-.01],context="VERTS"); b.to_mesh(bm); b.free(); lids.append(l)
    ball("cheek",(.36,y*1.35,.08),(.05,.085,.06),BLUSH,fc)
tube("smile",[(.44,-.13,.07),(.50,-.06,.0),(.51,0,-.02),(.50,.06,.0),(.44,.13,.07)],[.018,.022,.024,.022,.018],DARK,fc)
# set
for i in range(9):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(-5.2+i*1.3,0,-.33)); o=bpy.context.object
    o.scale=(1.26,1.9,.6+.03*math.sin(i*5)); o.rotation_euler=(0,.012*math.sin(i*7),.02*math.cos(i*3)); o.data.materials.append(STONE)
    md=o.modifiers.new("b","BEVEL"); md.width=.09; md.segments=4
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,9,0),rotation=(math.pi/2,0,0)); bpy.context.object.data.materials.append(BG)
for x,y,z,s in((-4,5,-.6,1.7),(-1.7,6,-1,1.6),(2.6,5.5,-.8,1.9),(5,6,-.6,1.5)): ball("bush",(x,y,z),s,GREEN,None)
S.world=bpy.data.worlds.new("w"); S.world.use_nodes=True; S.world.node_tree.nodes["Background"].inputs[0].default_value=(.75,.85,1,1); S.world.node_tree.nodes["Background"].inputs[1].default_value=.55
def area(l,e,s,c):
    d=bpy.data.lights.new("a","AREA"); d.energy=e; d.size=s; d.color=c; o=bpy.data.objects.new("a",d); S.collection.objects.link(o); o.location=l
    o.rotation_euler=(Vector((0,0,.8))-o.location).to_track_quat("-Z","Y").to_euler()
area((-4,-5,6),620,2.5,(1,.86,.68)); area((5,-4,3),130,4,(.75,.87,1))
cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); S.collection.objects.link(cam); S.camera=cam; cd.lens=58
cam.location=(.2,-8.6,1.9); cam.rotation_euler=(Vector((.05,0,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
cd.dof.use_dof=True; cd.dof.focus_distance=8.3; cd.dof.aperture_fstop=1.2
S.render.engine="CYCLES"; S.cycles.device="CPU"; S.cycles.use_denoising=True; S.view_settings.view_transform="AgX"
S.view_settings.look="AgX - High Contrast"
def pose(f,n):
    t=f/n; w=2*math.pi*t
    st=1+.05*math.sin(w*3); root.scale=(st,1,1/st**.5); root.location.x=-.55+1.1*t
    sh.rotation_euler=(0,.07*math.sin(w*3+.8),0); head.rotation_euler=(.05*math.sin(w*2),-.07*math.sin(w*3),.18*math.sin(w))
    bl=max(0,1-abs(t-.55)/.05)
    for l in lids: l.rotation_euler=(0,math.radians(8+62*bl),0)
if sys.argv[1]=="still":
    S.render.resolution_x,S.render.resolution_y=1280,720; S.cycles.samples=16; pose(6,48); S.render.filepath="kori/still.png"
    t=time.time(); bpy.ops.render.render(write_still=True); print("SEC",time.time()-t)
else:
    S.render.resolution_x,S.render.resolution_y=768,432; S.cycles.samples=8; S.cycles.max_bounces=3; S.render.use_persistent_data=True
    t=time.time()
    for f in range(int(sys.argv[2]),int(sys.argv[3])): pose(f,36); S.render.filepath=f"kori/f{f:03d}.png"; bpy.ops.render.render(write_still=True)
    print("SEC/FRAME",(time.time()-t)/(int(sys.argv[3])-int(sys.argv[2])))
