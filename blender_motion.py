"""Actual Blender animation curves, sampled at 30fps for deterministic HTML playback."""

import bpy, json, sys, math

timeline, output, blend = sys.argv[sys.argv.index("--") + 1 :]
z = json.load(open(timeline))
shots = z["shots"]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
sc.frame_start = 0
sc.frame_end = round(z["segments"][-1]["end"] * 30)


def rig(name):
    o = bpy.data.objects.new(name, None)
    sc.collection.objects.link(o)
    o.rotation_mode = "XYZ"
    return o


cam = rig("Camera_Dolly")
actor = rig("Actor_Motion")
fx = rig("Practical_Light")


def key(o, f, loc, rot, scale):
    o.location = loc
    o.rotation_euler = rot
    o.scale = scale
    for prop in ["location", "rotation_euler", "scale"]:
        o.keyframe_insert(prop, frame=f)


for s in shots:
    a = round(s["start"] * 30)
    b = round(s["end"] * 30) - 1
    if b < a:
        continue
    d = b - a
    k = s["kind"]
    i = s["index"]
    sign = 1 if i % 2 else -1
    for f in sorted(set([a, a + round(d * 0.25), a + round(d * 0.60), b])):
        p = (f - a) / max(1, d)
        push = 1.015 + 0.09 * p if i % 3 else 1.10 - 0.07 * p
        key(
            cam,
            f,
            (sign * 12 * math.sin(p * math.pi), -7 * math.sin(p * math.pi), 0),
            (0, 0, 0),
            (push, push, 1),
        )
        move = lift = rot = 0
        size = 1
        if k in ["woman", "door", "village", "stairs"]:
            move = sign * 62 * (p - 0.5)
            lift = 3 * math.sin(p * math.pi)
            rot = 0.025 * sign * math.sin(p * math.pi)
        if k in ["creature", "count", "eyes"]:
            move = 18 * math.sin(p * math.pi)
            lift = -12 * math.sin(p * math.pi)
            size = 1 + 0.12 * p
            rot = 0.09 * math.sin(2 * p * math.pi)
        if k == "key":
            move = 18 * math.sin(p * math.pi)
            rot = 0.28 * math.sin(p * math.pi)
            lift = -21 * math.sin(p * math.pi)
        if k == "jar":
            rot = 0.05 * math.sin(p * math.pi)
            lift = -3 * math.sin(p * math.pi)
        key(actor, f, (move, lift, 0), (0, 0, rot), (size, size, 1))
        key(fx, f, (0.8 + 0.2 * math.sin(p * math.pi), p, 0), (0, 0, 0), (1, 1, 1))
motion = {}
for s in shots:
    a = round(s["start"] * 30)
    b = round(s["end"] * 30)
    arr = []
    for f in range(a, b):
        sc.frame_set(f)
        arr.append(
            [
                round(cam.location.x, 4),
                round(cam.location.y, 4),
                round(cam.scale.x, 5),
                round(actor.location.x, 4),
                round(actor.location.y, 4),
                round(actor.rotation_euler.z, 5),
                round(actor.scale.x, 5),
                round(fx.location.x, 5),
            ]
        )
    motion[str(s["index"])] = arr
bpy.ops.wm.save_as_mainfile(filepath=blend)
json.dump(motion, open(output, "w"), separators=(",", ":"))
print("Blender rig exported", len(shots), "shots", sc.frame_end, "frames")
