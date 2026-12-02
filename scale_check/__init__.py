# Scale Check - see real-world size in the viewport and drop a human reference
# SPDX-License-Identifier: GPL-3.0-or-later

import bmesh
import bpy
import mathutils
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty
from bpy.types import Operator, Panel, PropertyGroup

bl_info = {
    "name": "Scale Check",
    "author": "Jinsol",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar (N) > Scale",
    "description": "Show real-world dimensions in the viewport and add a human scale reference",
    "category": "3D View",
}

REF_COLLECTION = "Scale_Refs"

# ---------------------------------------------------------------------------
# Measuring
# ---------------------------------------------------------------------------

def world_corners(obj):
    mw = obj.matrix_world
    return [mw @ mathutils.Vector(c) for c in obj.bound_box]


def bbox_of(objs):
    """World-space axis-aligned bounding box of objects -> (min, max) or None."""
    pts = []
    for o in objs:
        if o.type in {"MESH", "CURVE", "SURFACE", "FONT", "META", "ARMATURE", "LATTICE",
                      "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "GPENCIL"}:
            pts.extend(world_corners(o))
        else:
            pts.append(o.matrix_world.translation.copy())
    if not pts:
        return None
    lo = mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def to_meters(scene, bu):
    return bu * scene.unit_settings.scale_length


def fmt(scene, bu):
    """Format a Blender-unit length using the scene's unit settings."""
    us = scene.unit_settings
    if us.system == "NONE":
        return f"{bu:.3g}"
    try:
        return bpy.utils.units.to_string(us.system, "LENGTH", to_meters(scene, bu), precision=3,
                                         split_unit=False, compatible_unit=False)
    except Exception:
        return f"{to_meters(scene, bu):.3g} m"


def size_text(scene, lo, hi):
    d = hi - lo
    return f"W {fmt(scene, d.x)}  D {fmt(scene, d.y)}  H {fmt(scene, d.z)}"


# ---------------------------------------------------------------------------
# Human reference mesh (origin at the feet, facing -Y)
# ---------------------------------------------------------------------------

# (center x, center z, size x, size y, size z) for a 1.70 m person, in meters
BODY_BOXES = [
    (-0.10, 0.41, 0.14, 0.16, 0.82),   # left leg
    (0.10, 0.41, 0.14, 0.16, 0.82),    # right leg
    (0.0, 1.12, 0.38, 0.22, 0.60),     # torso
    (-0.245, 1.09, 0.09, 0.10, 0.62),  # left arm
    (0.245, 1.09, 0.09, 0.10, 0.62),   # right arm
    (0.0, 1.46, 0.10, 0.10, 0.08),     # neck
]
HEAD = (1.59, 0.11)  # center z, radius -> top at 1.70


def build_human_mesh(name, height_bu):
    s = height_bu / 1.70
    bm = bmesh.new()
    for cx, cz, sx, sy, sz in BODY_BOXES:
        m = (mathutils.Matrix.Translation((cx * s, 0, cz * s))
             @ mathutils.Matrix.Diagonal((sx * s, sy * s, sz * s, 1)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    hz, hr = HEAD
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=hr * s,
                              matrix=mathutils.Matrix.Translation((0, 0, hz * s)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def ref_collection(scene):
    col = bpy.data.collections.get(REF_COLLECTION)
    if col is None or col.library is not None:
        col = bpy.data.collections.new(REF_COLLECTION)
    if col.name not in scene.collection.children.keys():
        scene.collection.children.link(col)
    return col


# ---------------------------------------------------------------------------
# Viewport overlay
# ---------------------------------------------------------------------------

_handles = []


def _draw_boxes():
    import gpu
    from gpu_extras.batch import batch_for_shader

    ctx = bpy.context
    st = ctx.window_manager.scale_check
    objs = list(ctx.selected_objects)
    if not st.show_overlay or not objs:
        return
    boxes = []
    if st.overlay_mode == "COMBINED":
        bb = bbox_of(objs)
        if bb:
            boxes.append(bb)
    else:
        boxes = [b for b in (bbox_of([o]) for o in objs[:50]) if b]

    coords = []
    for lo, hi in boxes:
        c = [mathutils.Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        for a, b in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7),
                     (0, 4), (1, 5), (2, 6), (3, 7)):
            coords += [c[a], c[b]]
    if not coords:
        return
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    batch = batch_for_shader(shader, "LINES", {"pos": coords})
    gpu.state.blend_set("ALPHA")
    shader.uniform_float("color", (1.0, 0.75, 0.2, 0.9))
    batch.draw(shader)
    gpu.state.blend_set("NONE")


def _draw_labels():
    import blf
    from bpy_extras.view3d_utils import location_3d_to_region_2d

    ctx = bpy.context
    st = ctx.window_manager.scale_check
    objs = list(ctx.selected_objects)
    if not st.show_overlay or not objs:
        return
    scene = ctx.scene
    region, rv3d = ctx.region, ctx.region_data
    if region is None or rv3d is None:
        return

    items = []
    if st.overlay_mode == "COMBINED":
        bb = bbox_of(objs)
        if bb:
            items.append(("Selection", bb))
    else:
        items = [(o.name, b) for o in objs[:50] for b in [bbox_of([o])] if b]

    ui = ctx.preferences.system.ui_scale
    font = 0
    blf.size(font, 13 * ui)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 3, 0, 0, 0, 0.8)
    for label, (lo, hi) in items:
        top = mathutils.Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z))
        p = location_3d_to_region_2d(region, rv3d, top)
        if p is None:
            continue
        lines = [size_text(scene, lo, hi)]
        if st.show_human_ratio and st.human_height > 0:
            ratio = to_meters(scene, hi.z - lo.z) / st.human_height
            lines.append(f"≈ {ratio:.1f}× person ({st.human_height * 100:.0f} cm)")
        if st.overlay_mode == "EACH":
            lines.insert(0, label)
        y = p.y + 12 * ui + (len(lines) - 1) * 16 * ui
        for line in lines:
            w, _ = blf.dimensions(font, line)
            blf.position(font, p.x - w / 2, y, 0)
            blf.color(font, 1.0, 0.85, 0.35, 1.0)
            blf.draw(font, line)
            y -= 16 * ui
    blf.disable(font, blf.SHADOW)


def _safe(fn):
    def wrapper():
        try:
            fn()
        except Exception:
            pass
    return wrapper


def add_handlers():
    if _handles:
        return
    sv = bpy.types.SpaceView3D
    _handles.append((sv.draw_handler_add(_safe(_draw_boxes), (), "WINDOW", "POST_VIEW"), "WINDOW"))
    _handles.append((sv.draw_handler_add(_safe(_draw_labels), (), "WINDOW", "POST_PIXEL"), "WINDOW"))


def remove_handlers():
    for h, region in _handles:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(h, region)
        except Exception:
            pass
    _handles.clear()


def tag_redraw(context):
    wm = context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _overlay_update(self, context):
    if self.show_overlay:
        add_handlers()
    else:
        remove_handlers()
    tag_redraw(context)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

HEIGHT_PRESETS = [
    ("1.70", "Adult 170 cm", ""),
    ("1.80", "Adult 180 cm", ""),
    ("1.60", "Adult 160 cm", ""),
    ("1.20", "Child 120 cm", ""),
    ("CUSTOM", "Custom", ""),
]


def _preset_update(self, context):
    if self.height_preset != "CUSTOM":
        self["human_height"] = float(self.height_preset)


class SCALECHECK_Settings(PropertyGroup):
    show_overlay: BoolProperty(name="Show in Viewport", default=False, update=_overlay_update)
    overlay_mode: EnumProperty(
        name="Mode",
        items=[("COMBINED", "Whole Selection", "One box around everything selected"),
               ("EACH", "Each Object", "A box and label per object (max 50)")],
        default="COMBINED",
        update=lambda s, c: tag_redraw(c),
    )
    show_human_ratio: BoolProperty(name="Compare to Person", default=True,
                                   update=lambda s, c: tag_redraw(c))
    height_preset: EnumProperty(name="Reference", items=HEIGHT_PRESETS, default="1.70",
                                update=_preset_update)
    human_height: FloatProperty(name="Height (m)", min=0.1, max=3.0, default=1.70, precision=2,
                                update=lambda s, c: tag_redraw(c))


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class SCALECHECK_OT_add_human(Operator):
    bl_idname = "scale_check.add_human"
    bl_label = "Add Human Reference"
    bl_description = "Add a simple person mesh at the 3D cursor (not rendered)"
    bl_options = {"REGISTER", "UNDO"}

    height: FloatProperty(name="Height (m)", min=0.1, max=3.0, default=1.70)
    at_selection: BoolProperty(
        name="Next to Selection",
        description="Stand beside the selection instead of at the 3D cursor",
        default=True,
    )

    def invoke(self, context, event):
        self.height = context.window_manager.scale_check.human_height
        return self.execute(context)

    def execute(self, context):
        scene = context.scene
        height_bu = self.height / scene.unit_settings.scale_length
        name = f"REF_Human_{self.height * 100:.0f}cm"
        obj = bpy.data.objects.new(name, build_human_mesh(name, height_bu))

        loc = scene.cursor.location.copy()
        sel = [o for o in context.selected_objects if o.name not in ref_collection(scene).objects]
        if self.at_selection and sel:
            bb = bbox_of(sel)
            if bb:
                lo, hi = bb
                gap = 0.3 / scene.unit_settings.scale_length
                loc = mathutils.Vector((hi.x + gap + 0.3 * height_bu / 1.7, (lo.y + hi.y) / 2, lo.z))
        obj.location = loc

        ref_collection(scene).objects.link(obj)
        obj.hide_render = True
        obj.color = (0.3, 0.7, 1.0, 1.0)
        obj.show_in_front = False
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class SCALECHECK_OT_clear_refs(Operator):
    bl_idname = "scale_check.clear_refs"
    bl_label = "Remove References"
    bl_description = "Delete every object in the Scale_Refs collection"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        col = bpy.data.collections.get(REF_COLLECTION)
        n = 0
        if col:
            for o in list(col.objects):
                me = o.data
                bpy.data.objects.remove(o)
                if me and me.users == 0:
                    bpy.data.meshes.remove(me)
                n += 1
            bpy.data.collections.remove(col)
        self.report({"INFO"}, f"Removed {n} reference(s)")
        return {"FINISHED"}


class SCALECHECK_OT_fix_units(Operator):
    bl_idname = "scale_check.fix_units"
    bl_label = "Set Metric, 1 unit = 1 m"
    bl_description = "Metric units, unit scale 1.0, lengths in meters"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        us = context.scene.unit_settings
        us.system = "METRIC"
        us.scale_length = 1.0
        us.length_unit = "METERS"
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class SCALECHECK_PT_main(Panel):
    bl_label = "Scale Check"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Scale"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        st = context.window_manager.scale_check
        us = scene.unit_settings

        # unit warning
        if us.system != "METRIC" or abs(us.scale_length - 1.0) > 1e-6:
            box = layout.box()
            box.label(text=f"Units: {us.system.title()}, scale {us.scale_length:g}", icon="ERROR")
            box.operator("scale_check.fix_units", icon="CHECKMARK")

        # selection size
        box = layout.box()
        sel = list(context.selected_objects)
        bb = bbox_of(sel) if sel else None
        if bb:
            lo, hi = bb
            d = hi - lo
            col = box.column(align=True)
            col.label(text=f"{len(sel)} selected", icon="RESTRICT_SELECT_OFF")
            col.label(text=f"Width  (X): {fmt(scene, d.x)}")
            col.label(text=f"Depth  (Y): {fmt(scene, d.y)}")
            col.label(text=f"Height (Z): {fmt(scene, d.z)}")
            if st.human_height > 0:
                col.label(text=f"≈ {to_meters(scene, d.z) / st.human_height:.1f}× person tall")
        else:
            box.label(text="Select something to measure", icon="INFO")

        col = layout.column()
        col.prop(st, "show_overlay", toggle=True, icon="HIDE_OFF" if st.show_overlay else "HIDE_ON")
        sub = col.column()
        sub.active = st.show_overlay
        sub.prop(st, "overlay_mode", text="")
        sub.prop(st, "show_human_ratio")

        layout.separator()
        col = layout.column()
        col.prop(st, "height_preset")
        if st.height_preset == "CUSTOM":
            col.prop(st, "human_height")
        row = col.row()
        row.scale_y = 1.4
        row.operator("scale_check.add_human", icon="OUTLINER_OB_ARMATURE")
        col.operator("scale_check.clear_refs", icon="TRASH")


classes = (
    SCALECHECK_Settings,
    SCALECHECK_OT_add_human,
    SCALECHECK_OT_clear_refs,
    SCALECHECK_OT_fix_units,
    SCALECHECK_PT_main,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.scale_check = PointerProperty(type=SCALECHECK_Settings)


def unregister():
    remove_handlers()
    del bpy.types.WindowManager.scale_check
    for c in reversed(classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
