# JARVIS Creative Studio — polished turbofan engine
# Run in Blender 3.6+ / 4.x: Blender > Scripting > Open > Run Script.
# Creates a detailed, presentation-ready turbofan assembly and saves a .blend file
# beside this script (or to the output path configured below).

import bpy
import math
import os
from mathutils import Vector

# ---------- scene reset / output ----------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    # Keep Blender's built-in datablocks safe; unused generated blocks are harmless.
    pass

OUTPUT_BLEND = os.path.join(os.path.expanduser("~"), "Desktop", "JARVIS_Turbofan_Engine.blend")

scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE_NEXT' if bpy.app.version >= (4, 2, 0) else 'BLENDER_EEVEE'
scene.render.resolution_x = 1600
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(os.path.dirname(OUTPUT_BLEND), "JARVIS_Turbofan_Engine.png")
scene.render.film_transparent = False
scene.view_settings.view_transform = 'AgX'

# ---------- materials ----------
def material(name, color, metallic=0.0, roughness=0.35):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Metallic"].default_value = metallic
    bs.inputs["Roughness"].default_value = roughness
    return m

titanium = material("Titanium | satin machined", (0.31, 0.38, 0.46), 0.86, 0.25)
dark_titanium = material("Titanium | dark heat-treated", (0.075, 0.095, 0.12), 0.82, 0.29)
alloy = material("Fan blades | brushed nickel", (0.58, 0.66, 0.72), 0.9, 0.2)
ceramic = material("Ceramic thermal coating", (0.19, 0.22, 0.25), 0.42, 0.32)
copper = material("Combustor | nickel superalloy", (0.48, 0.22, 0.09), 0.78, 0.28)
gold = material("Warning gold", (0.85, 0.48, 0.09), 0.72, 0.24)
black = material("Intake shadow", (0.012, 0.018, 0.024), 0.25, 0.32)
floor_mat = material("Studio floor", (0.025, 0.035, 0.05), 0.28, 0.38)

# ---------- helpers ----------
def smooth(obj):
    if obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj

def assign(obj, mat):
    obj.data.materials.append(mat)
    return obj

def bevel(obj, width=0.035, segments=3):
    mod = obj.modifiers.new("Precision edge radii", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod2 = obj.modifiers.new("Weighted corner normals", 'WEIGHTED_NORMAL')
    return obj

def cylinder_x(name, x, radius, depth, mat, vertices=96, bevel_width=0.025):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
        location=(x, 0, 0), rotation=(0, math.pi/2, 0))
    o = bpy.context.object
    o.name = name
    assign(o, mat)
    smooth(o)
    if bevel_width:
        bevel(o, bevel_width, 3)
    return o

def torus_x(name, x, major, minor, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
        major_segments=96, minor_segments=16, location=(x,0,0),
        rotation=(0, math.pi/2, 0))
    o = bpy.context.object
    o.name = name
    assign(o, mat)
    smooth(o)
    return o

def lathe_x(name, profile, mat, segments=128):
    # profile is [(x, radius), ...], axis is X
    verts, faces = [], []
    for x, r in profile:
        for j in range(segments):
            a = 2*math.pi*j/segments
            verts.append((x, r*math.cos(a), r*math.sin(a)))
    for i in range(len(profile)-1):
        for j in range(segments):
            a = i*segments+j
            b = i*segments+(j+1)%segments
            faces.append((a,b,b+segments,a+segments))
    mesh = bpy.data.meshes.new(name+" mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    assign(obj, mat)
    smooth(obj)
    return obj

def radial_cylinder(name, x, angle, radius, depth, rdepth, mat):
    # small bolt aligned radially
    y, z = radius*math.cos(angle), radius*math.sin(angle)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=rdepth, depth=depth,
        location=(x,y,z))
    o=bpy.context.object
    o.name=name
    # cylinder local Z to radial direction
    o.rotation_euler[0] = math.atan2(-y, z)
    assign(o,mat)
    bevel(o,0.008,2)
    return o

def blade_mesh(name, x_center, angle, r_inner, r_outer, chord_root, chord_tip, sweep, mat, thickness=0.075):
    # Twisted swept airfoil-like blade. Axis X; radial direction lies in YZ.
    verts=[]
    sections=7
    for i in range(sections):
        t=i/(sections-1)
        r=r_inner+(r_outer-r_inner)*t
        chord=chord_root+(chord_tip-chord_root)*t
        x=x_center+sweep*t
        twist=angle+0.22*t
        radial=Vector((0, math.cos(twist), math.sin(twist)))
        tangent=Vector((0, -math.sin(twist), math.cos(twist)))
        center=radial*r
        # airfoil outline: leading edge, upper surface, trailing edge, lower surface
        for k in range(8):
            u=k/7
            camber=0.11*math.sin(math.pi*u)
            xx=x + (u-0.5)*chord
            offset=(camber + (0.018 if k not in (0,7) else 0))*chord
            p=Vector((xx,0,0))+center+tangent*offset
            verts.append(tuple(p))
        # duplicate section with thickness offset along X for solid shell
        for k in range(8):
            u=k/7
            camber=0.11*math.sin(math.pi*u)
            xx=x + (u-0.5)*chord
            offset=(camber - (0.018 if k not in (0,7) else 0))*chord
            p=Vector((xx,0,0))+center+tangent*offset
            verts.append(tuple(p))
    faces=[]
    per=16
    for i in range(sections-1):
        for k in range(per):
            a=i*per+k
            b=i*per+(k+1)%per
            faces.append((a,b,b+per,a+per))
    faces.append(tuple(range(per-1,-1,-1)))
    faces.append(tuple((sections-1)*per+k for k in range(per)))
    mesh=bpy.data.meshes.new(name+" mesh")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    assign(obj,mat)
    smooth(obj)
    bevel(obj,0.012,2)
    return obj

# ---------- primary engine casing ----------
# Main fan case, bypass duct, core and exhaust casing
lathe_x("01 | Fan containment casing", [
    (-3.35,2.34),(-3.22,2.42),(-2.95,2.43),(-2.72,2.38),
    (-1.85,2.28),(-1.55,2.18),(-0.95,2.05),(-0.65,1.92),
    (0.75,1.84),(1.25,1.82),(1.55,1.78),(1.7,1.72)
], titanium)
lathe_x("02 | Core engine casing", [
    (-2.75,1.22),(-2.48,1.26),(-2.1,1.22),(-1.75,1.16),
    (-1.35,1.10),(-0.85,1.04),(0.1,1.02),(0.85,1.06),
    (1.55,1.12),(2.2,1.18),(2.72,1.24),(3.08,1.18)
], dark_titanium)
lathe_x("03 | Exhaust nozzle petal shell", [
    (2.5,1.18),(2.78,1.28),(3.05,1.34),(3.35,1.43),(3.7,1.52),(4.0,1.57)
], titanium)
lathe_x("04 | Exhaust inner liner", [
    (2.55,0.98),(2.9,1.02),(3.25,1.12),(3.65,1.25),(4.0,1.32)
], ceramic)

# casing rings and flanges
for x,r in [(-3.24,2.40),(-2.92,2.42),(-1.65,2.22),(-0.7,1.95),(1.48,1.78),(2.72,1.28),(3.08,1.36),(3.72,1.53)]:
    torus_x("Machined casing flange",x,r,0.045,alloy)

# ---------- intake and fan stage ----------
cylinder_x("Fan rotor disk",-2.92,1.72,0.28,dark_titanium)
cylinder_x("Fan hub",-3.16,0.58,0.55,titanium)
lathe_x("Spinner cone", [(-3.78,0.05),(-3.55,0.24),(-3.25,0.49),(-3.02,0.60)], alloy)
torus_x("Spinner retaining ring",-3.04,0.58,0.035,gold)

# 22 swept fan blades
for i in range(22):
    a=2*math.pi*i/22
    blade_mesh("Fan blade %02d"%(i+1),-2.98,a,0.57,1.72,0.72,0.34,0.18,alloy,0.085)

# intake stator guide vanes behind the fan
for i in range(28):
    a=2*math.pi*(i+0.5)/28
    blade_mesh("Inlet guide vane %02d"%(i+1),-2.38,a,0.78,1.78,0.40,0.23,-0.08,titanium,0.055)

# Outer intake lip
torus_x("Intake rolled leading lip",-3.34,2.36,0.095,alloy)
# Inner acoustic liner
for x in [-2.15,-1.98,-1.81,-1.64,-1.47]:
    torus_x("Acoustic liner rib",x,1.32,0.018,ceramic)

# ---------- compressor stages ----------
for stage, x in enumerate([-1.78,-1.38,-0.98,-0.58,-0.18],1):
    cylinder_x("Compressor rotor %02d"%stage,x,0.92,0.13,dark_titanium,64)
    for i in range(26):
        a=2*math.pi*i/26
        blade_mesh("Compressor blade %02d-%02d"%(stage,i+1),x,a,0.40,0.91,0.31,0.17,0.045,alloy,0.045)
    torus_x("Compressor stage rim",x,0.94,0.026,titanium)

# ---------- combustor and turbine ----------
lathe_x("Annular combustor liner",[
    (0.10,0.68),(0.34,0.76),(0.95,0.79),(1.25,0.74),(1.48,0.68)
],copper)
for i in range(24):
    a=2*math.pi*i/24
    y,z=0.79*math.cos(a),0.79*math.sin(a)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.075, location=(0.72,y,z))
    o=bpy.context.object
    o.name="Combustor dilution port %02d"%(i+1)
    o.scale=(1.25,1,1)
    assign(o,gold)
    smooth(o)

for stage,x in enumerate([1.62,2.05,2.42],1):
    cylinder_x("Turbine disk %02d"%stage,x,0.91,0.16,dark_titanium,64)
    for i in range(32):
        a=2*math.pi*i/32
        blade_mesh("Turbine blade %02d-%02d"%(stage,i+1),x,a,0.36,0.94,0.24,0.13,-0.035,copper,0.05)
    torus_x("Turbine shroud %02d"%stage,x,0.97,0.035,alloy)

# Exhaust centerbody and nozzle petals
lathe_x("Exhaust centerbody",[(2.55,0.46),(2.9,0.49),(3.35,0.55),(3.9,0.62),(4.25,0.66)],dark_titanium)
for i in range(18):
    a=2*math.pi*i/18
    # narrow external petal rib, radially aligned
    y,z=1.50*math.cos(a),1.50*math.sin(a)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(3.42,y,z))
    o=bpy.context.object
    o.name="Exhaust nozzle petal seam %02d"%(i+1)
    o.dimensions=(0.62,0.035,0.035)
    o.rotation_euler[0]=a
    assign(o,dark_titanium)
    bevel(o,0.012,2)

# ---------- precision hardware ----------
for i in range(32):
    a=2*math.pi*i/32
    radial_cylinder("Fan case fastener %02d"%(i+1),-3.05,a,2.425,0.045,0.035,gold,0.027)
for i in range(24):
    a=2*math.pi*i/24
    radial_cylinder("Rear flange fastener %02d"%(i+1),2.72,a,1.285,0.04,0.028,alloy,0.022)

# Access panels on visible upper side
for j,x in enumerate([-1.2,-0.3,0.6,1.3]):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x,-1.72,0.78))
    p=bpy.context.object
    p.name="Service access panel %02d"%(j+1)
    p.dimensions=(0.48,0.055,0.25)
    p.rotation_euler[0]=0.25
    assign(p,dark_titanium)
    bevel(p,0.045,4)

# ---------- typography / studio presentation ----------
def text_object(body, location, size, mat, rotation=(math.pi/2,0,0)):
    curve=bpy.data.curves.new("Engraving "+body,'FONT')
    curve.body=body
    curve.size=size
    curve.extrude=0.0015
    obj=bpy.data.objects.new("Engraving | "+body,curve)
    bpy.context.collection.objects.link(obj)
    obj.location=location
    obj.rotation_euler=rotation
    assign(obj,mat)
    return obj

# Small branding plaque on the side of the casing
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0,-1.86,0.62))
plaque=bpy.context.object
plaque.name="JARVIS identification plaque"
plaque.dimensions=(0.95,0.06,0.34)
assign(plaque,dark_titanium)
bevel(plaque,0.055,4)
text_object("JARVIS  |  TF-01",(-0.43,-1.897,0.61),0.105,alloy)
text_object("TURBOFAN  /  ENGINEERING STUDY",(-0.43,-1.899,0.49),0.043,gold)

# Studio floor
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-2.62))
floor=bpy.context.object
floor.name="Studio ground"
assign(floor,floor_mat)

# ---------- camera and lighting ----------
def point_at(obj, target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.object.camera_add(location=(6.8,-10.5,7.0))
camera=bpy.context.object
camera.name="Hero camera | front three-quarter"
point_at(camera,(0.0,0.0,0.0))
camera.data.lens=58
scene.camera=camera

def area_light(name, loc, power, color, size, target=(0,0,0)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    l=bpy.context.object
    l.name=name
    l.data.energy=power
    l.data.color=color
    l.data.shape='DISK'
    l.data.size=size
    point_at(l,target)
    return l

area_light("Key | large softbox",(0,-7,8),1900,(0.78,0.87,1.0),7)
area_light("Rim | cool strip",(1,5,5),2400,(0.32,0.58,1.0),5)
area_light("Warm fill | intake",(-5,-2,3),1300,(1.0,0.62,0.34),4)
area_light("Top highlight",(3,1,8),1700,(1.0,1.0,1.0),4)

# World / camera / render polish
world=bpy.data.worlds.new("JARVIS dark studio") if not bpy.data.worlds else bpy.data.worlds[0]
scene.world=world
world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(0.018,0.025,0.04,1)
world.node_tree.nodes["Background"].inputs[1].default_value=0.35

scene.render.image_settings.file_format='PNG'
scene.render.filepath=os.path.join(os.path.dirname(OUTPUT_BLEND),"JARVIS_Turbofan_Engine.png")
scene.render.resolution_percentage=100
scene.render.image_settings.color_mode='RGBA'
scene.render.resolution_x=1600
scene.render.resolution_y=1200

# Camera depth of field off for a crisp engineering presentation.
camera.data.dof.use_dof=False

# Organize objects into collections by name prefix
for obj in list(scene.objects):
    if obj.name.startswith(("Fan blade","Inlet guide","Compressor blade","Turbine blade")):
        collection_name="ENGINE | Airfoils"
    elif obj.name.startswith(("Turbine","Compressor","Combustor","Annular","Exhaust")):
        collection_name="ENGINE | Hot section"
    elif obj.name.startswith(("Key","Rim","Warm","Top","Hero camera")):
        collection_name="STUDIO | Camera & Lighting"
    else:
        collection_name="ENGINE | Structure & Details"
    col=bpy.data.collections.get(collection_name)
    if col is None:
        col=bpy.data.collections.new(collection_name)
        scene.collection.children.link(col)
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    col.objects.link(obj)

# Select the fan casing as the model's primary object.
bpy.ops.object.select_all(action='DESELECT')
primary=bpy.data.objects.get("01 | Fan containment casing")
if primary:
    primary.select_set(True)
    bpy.context.view_layer.objects.active=primary

# Save editable project and render a hero still.
os.makedirs(os.path.dirname(OUTPUT_BLEND),exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
bpy.ops.render.render(write_still=True)
print("JARVIS turbofan complete:", OUTPUT_BLEND)
print("Hero render:", scene.render.filepath)
