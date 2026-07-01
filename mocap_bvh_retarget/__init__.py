bl_info = {
    "name": "MoCap BVH Retarget",
    "author": "OpenAI",
    "version": (0, 4, 6),
    "blender": (4, 0, 0),
    "location": "3D Viewport > Sidebar > MoCap Retarget",
    "description": "Generate a BVH from FreeMoCap NPY files and retarget it",
    "category": "Animation",
}

import importlib
import sys
import traceback
from pathlib import Path

import bpy
from bpy.props import (
    BoolProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)


WORK_FOLDER_NAME = "bvh_retarget_work"
SOURCE_OBJECT_NAME = "MoCap_Source"
_TARGET_SNAPSHOTS = {}

RETARGET_GROUP_SUFFIXES = {
    "root": {"Hips", "Pelvis"},
    "head_neck": {"Neck", "Head"},
    "spine": {"Spine", "Spine1", "Spine2", "Chest"},
    "left_arm": {"LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand"},
    "right_arm": {"RightShoulder", "RightArm", "RightForeArm", "RightHand"},
    "left_leg": {"LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToe", "LeftToeBase"},
    "right_leg": {"RightUpLeg", "RightLeg", "RightFoot", "RightToe", "RightToeBase"},
    "fingers": {
        f"{side}Hand{finger}{index}"
        for side in ("Left", "Right")
        for finger in ("Thumb", "Index", "Middle", "Ring", "Pinky")
        for index in range(1, 5)
    },
}


class MOCAPRETARGET_Properties(bpy.types.PropertyGroup):
    input_folder: StringProperty(
        name="NPYフォルダー",
        description="FreeMoCapのNPYファイルが入ったフォルダー",
        subtype="DIR_PATH",
    )
    source_armature: PointerProperty(
        name="ソース",
        type=bpy.types.Object,
    )
    start_frame: IntProperty(
        name="開始フレーム",
        description="入力NPYの0始まりの開始フレーム",
        min=0,
        default=0,
    )
    end_frame: IntProperty(
        name="終了フレーム",
        description="入力NPYの終了フレーム（このフレームを含む、-1で最後まで）",
        min=-1,
        default=-1,
    )
    target_armature: PointerProperty(
        name="ターゲット",
        type=bpy.types.Object,
    )
    neck_sensitivity: FloatProperty(
        name="首・頭",
        description="低くすると首と頭の細かな振動を抑えます",
        subtype="PERCENTAGE",
        min=1.0,
        max=100.0,
        default=100.0,
    )
    arm_sensitivity: FloatProperty(
        name="腕",
        description="低くすると両腕の細かな振動を抑えます",
        subtype="PERCENTAGE",
        min=1.0,
        max=100.0,
        default=100.0,
    )
    leg_sensitivity: FloatProperty(
        name="足",
        description="低くすると両足の細かな振動を抑えます",
        subtype="PERCENTAGE",
        min=1.0,
        max=100.0,
        default=100.0,
    )
    retarget_root: BoolProperty(name="腰・ルート", default=True)
    retarget_head_neck: BoolProperty(name="頭・首", default=True)
    retarget_spine: BoolProperty(name="背骨", default=True)
    retarget_left_arm: BoolProperty(name="左腕", default=True)
    retarget_right_arm: BoolProperty(name="右腕", default=True)
    retarget_left_leg: BoolProperty(name="左足", default=True)
    retarget_right_leg: BoolProperty(name="右足", default=True)
    retarget_fingers: BoolProperty(
        name="指を生成・リターゲット",
        description="ソース生成時に指ボーンを追加し、リターゲット時に指の動きも転送します",
        default=False,
    )
    status: StringProperty(name="状態", default="入力フォルダーを選択してください")


def first_existing(folder, names):
    for name in names:
        path = folder / name
        if path.is_file():
            return path
    return None


def discover_inputs(folder):
    files = {
        "body": first_existing(folder, (
            "all_frame_name_xyz.npy",
            "body_frame_name_xyz.npy",
            "mediapipe_body_3d_xyz.npy",
        )),
        "left_hand": first_existing(folder, ("left_hand_frame_name_xyz.npy",)),
        "right_hand": first_existing(folder, ("right_hand_frame_name_xyz.npy",)),
        "face": first_existing(folder, ("face_frame_name_xyz.npy",)),
        "com": first_existing(folder, ("center_of_mass_frame_name_xyz.npy",)),
    }
    if files["body"] is None:
        npy_files = sorted(folder.glob("*.npy"))
        files["body"] = next(
            (path for path in npy_files
             if "hand" not in path.name.lower()
             and "face" not in path.name.lower()
             and "mass" not in path.name.lower()),
            None,
        )
    return files


def generate_bvh(files, output_path, start_frame=0, end_frame=-1, add_fingers=False):
    from . import converter
    # Blender keeps imported package modules alive when an add-on is updated.
    # Reload here so source generation never calls an older converter module.
    converter = importlib.reload(converter)

    argv = [
        "converter.py",
        "--body", str(files["body"]),
        "--output", str(output_path),
        "--rig-preset", "mixamo",
        "--mixamo-prefix", "mixamorig:",
        "--rest-pose", "data",
        "--start-frame", str(start_frame),
        "--end-frame", str(end_frame),
    ]
    if add_fingers:
        argv.append("--add-fingers")
    for option, key in (
        ("--left-hand", "left_hand"),
        ("--right-hand", "right_hand"),
        ("--face", "face"),
        ("--com", "com"),
    ):
        if files[key] is not None:
            argv.extend((option, str(files[key])))

    old_argv = sys.argv
    try:
        sys.argv = argv
        converter.main()
    finally:
        sys.argv = old_argv


def snapshot_target(target):
    animation_data = target.animation_data
    return {
        "action": animation_data.action if animation_data else None,
        "use_nla": animation_data.use_nla if animation_data else True,
        "pose_basis": {
            bone.name: bone.matrix_basis.copy() for bone in target.pose.bones
        },
        "constraint_mutes": {
            (bone.name, constraint.name): constraint.mute
            for bone in target.pose.bones
            for constraint in bone.constraints
        },
    }


def restore_target(target, snapshot):
    if target.animation_data is None:
        target.animation_data_create()
    target.animation_data.action = snapshot["action"]
    target.animation_data.use_nla = snapshot["use_nla"]
    for bone_name, matrix_basis in snapshot["pose_basis"].items():
        bone = target.pose.bones.get(bone_name)
        if bone is not None:
            bone.matrix_basis = matrix_basis
    for (bone_name, constraint_name), muted in snapshot[
        "constraint_mutes"
    ].items():
        bone = target.pose.bones.get(bone_name)
        if bone is not None:
            constraint = bone.constraints.get(constraint_name)
            if constraint is not None:
                constraint.mute = muted
    bpy.context.view_layer.update()


def enabled_retarget_suffixes(props):
    enabled = set()
    for prop_name, group_name in (
        ("retarget_root", "root"),
        ("retarget_head_neck", "head_neck"),
        ("retarget_spine", "spine"),
        ("retarget_left_arm", "left_arm"),
        ("retarget_right_arm", "right_arm"),
        ("retarget_left_leg", "left_leg"),
        ("retarget_right_leg", "right_leg"),
        ("retarget_fingers", "fingers"),
    ):
        if getattr(props, prop_name):
            enabled.update(RETARGET_GROUP_SUFFIXES[group_name])
    return enabled


class MOCAPRETARGET_OT_generate_source(bpy.types.Operator):
    bl_idname = "mocap_retarget.generate_source"
    bl_label = "ソースアーマー出力"
    bl_description = "NPYからBVHを生成し、棒人間アーマーを読み込みます"
    bl_options = {"REGISTER"}

    def execute(self, context):
        props = context.scene.mocap_retarget
        folder = Path(bpy.path.abspath(props.input_folder)).resolve()
        if not folder.is_dir():
            self.report({"ERROR"}, "入力フォルダーが存在しません")
            return {"CANCELLED"}

        files = discover_inputs(folder)
        if files["body"] is None:
            self.report({"ERROR"}, "身体のNPYファイルを検出できません")
            return {"CANCELLED"}

        work_folder = folder / WORK_FOLDER_NAME
        work_folder.mkdir(parents=True, exist_ok=True)
        output_path = work_folder / "source_motion.bvh"

        try:
            props.status = "BVHを生成中..."
            if props.end_frame >= 0 and props.end_frame < props.start_frame:
                raise ValueError(
                    "終了フレームは開始フレーム以上、または-1にしてください"
                )
            if props.retarget_fingers:
                missing_hands = [
                    label for label, key in (
                        ("左手", "left_hand"),
                        ("右手", "right_hand"),
                    )
                    if files[key] is None
                ]
                if missing_hands:
                    raise ValueError(
                        "指を含めるには左右の手NPYが必要です（不足: "
                        + "、".join(missing_hands) + "）"
                    )
            generate_bvh(
                files,
                output_path,
                start_frame=props.start_frame,
                end_frame=props.end_frame,
                add_fingers=props.retarget_fingers,
            )

            before = set(context.scene.objects)
            bpy.ops.import_anim.bvh(
                filepath=str(output_path),
                axis_forward="-Z",
                axis_up="-Y",
                frame_start=1,
                use_fps_scale=False,
                update_scene_fps=True,
            )
            imported = [
                obj for obj in context.scene.objects
                if obj not in before and obj.type == "ARMATURE"
            ]
            if not imported:
                raise RuntimeError("BVHアーマチュアが作成されませんでした")
            source = imported[0]
            source.name = SOURCE_OBJECT_NAME
            props.source_armature = source
            props.status = f"ソース作成完了: {output_path.name}"
            self.report({"INFO"}, "ソースアーマーを作成しました")
            return {"FINISHED"}
        except Exception as exc:
            props.status = f"失敗: {exc}"
            traceback.print_exc()
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


class MOCAPRETARGET_OT_set_source(bpy.types.Operator):
    bl_idname = "mocap_retarget.set_source"
    bl_label = "選択中をソースに設定"
    bl_options = {"REGISTER"}

    def execute(self, context):
        obj = context.active_object
        if (
            obj is None
            or obj.type != "ARMATURE"
            or context.scene.objects.get(obj.name) != obj
        ):
            self.report({"ERROR"}, "現在のシーンのArmatureを選択してください")
            return {"CANCELLED"}
        props = context.scene.mocap_retarget
        if props.target_armature == obj:
            self.report({"ERROR"}, "ターゲットと同じArmatureは選択できません")
            return {"CANCELLED"}
        props.source_armature = obj
        props.status = f"ソース: {obj.name}"
        return {"FINISHED"}


class MOCAPRETARGET_OT_set_target(bpy.types.Operator):
    bl_idname = "mocap_retarget.set_target"
    bl_label = "選択中をターゲットに設定"
    bl_options = {"REGISTER"}

    def execute(self, context):
        obj = context.active_object
        if (
            obj is None
            or obj.type != "ARMATURE"
            or context.scene.objects.get(obj.name) != obj
        ):
            self.report({"ERROR"}, "現在のシーンのArmatureを選択してください")
            return {"CANCELLED"}
        props = context.scene.mocap_retarget
        if props.source_armature == obj:
            self.report({"ERROR"}, "ソースと同じArmatureは選択できません")
            return {"CANCELLED"}
        props.target_armature = obj
        props.status = f"ターゲット: {obj.name}"
        return {"FINISHED"}


class MOCAPRETARGET_OT_retarget(bpy.types.Operator):
    bl_idname = "mocap_retarget.retarget"
    bl_label = "リターゲット"
    bl_description = "ソースの動きを選択したターゲットへベイクします"
    # A dedicated reset snapshot is maintained below. Avoid duplicating the
    # large baked action in Blender's generic Undo stack.
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        props = getattr(context.scene, "mocap_retarget", None)
        return (
            props is not None
            and props.source_armature is not None
            and props.target_armature is not None
            and props.source_armature != props.target_armature
        )

    def execute(self, context):
        from . import retarget_core
        # See generate_bvh(): use the files from the currently installed
        # add-on even when Blender has cached a previous module version.
        retarget_core = importlib.reload(retarget_core)

        props = context.scene.mocap_retarget
        folder = Path(bpy.path.abspath(props.input_folder)).resolve()
        work_folder = folder / WORK_FOLDER_NAME
        work_folder.mkdir(parents=True, exist_ok=True)

        retarget_core.SOURCE_ARMATURE_NAME = props.source_armature.name
        retarget_core.TARGET_ARMATURE_NAME = props.target_armature.name
        retarget_core.NECK_SENSITIVITY = props.neck_sensitivity / 100.0
        retarget_core.ARM_SENSITIVITY = props.arm_sensitivity / 100.0
        retarget_core.LEG_SENSITIVITY = props.leg_sensitivity / 100.0
        retarget_core.ACTION_NAME = "MoCap_Retargeted"
        retarget_core.ENABLED_BONE_SUFFIXES = enabled_retarget_suffixes(props)
        retarget_core.REQUIRE_FINGER_MAPPING = props.retarget_fingers
        if not retarget_core.ENABLED_BONE_SUFFIXES:
            self.report({"ERROR"}, "リターゲット対象を1つ以上選択してください")
            return {"CANCELLED"}

        log = []
        try:
            props.status = "リターゲット中..."
            snapshot_key = props.target_armature.as_pointer()
            if snapshot_key not in _TARGET_SNAPSHOTS:
                _TARGET_SNAPSHOTS[snapshot_key] = snapshot_target(
                    props.target_armature
                )
            retarget_core.main(log)
            log_path = work_folder / "retarget_result.txt"
            log_path.write_text("\n".join(log) + "\n", encoding="utf-8")
            props.status = "リターゲット完了"
            self.report({"INFO"}, "リターゲットが完了しました")
            return {"FINISHED"}
        except Exception as exc:
            log.extend(("", "STATUS: FAILED", traceback.format_exc()))
            (work_folder / "retarget_result.txt").write_text(
                "\n".join(log) + "\n", encoding="utf-8"
            )
            props.status = f"失敗: {exc}"
            traceback.print_exc()
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


class MOCAPRETARGET_OT_reset_target(bpy.types.Operator):
    bl_idname = "mocap_retarget.reset_target"
    bl_label = "リセット"
    bl_description = "ターゲットを直前のリターゲット前の状態へ戻します"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        props = getattr(context.scene, "mocap_retarget", None)
        return props is not None and props.target_armature is not None

    def execute(self, context):
        props = context.scene.mocap_retarget
        target = props.target_armature
        snapshot_key = target.as_pointer()
        snapshot = _TARGET_SNAPSHOTS.get(snapshot_key)
        if snapshot is None:
            self.report({"WARNING"}, "保存されたリターゲット前の状態がありません")
            return {"CANCELLED"}
        restore_target(target, snapshot)
        del _TARGET_SNAPSHOTS[snapshot_key]
        props.status = "リターゲット前の状態へ戻しました"
        self.report({"INFO"}, "ターゲットをリセットしました")
        return {"FINISHED"}


class MOCAPRETARGET_PT_panel(bpy.types.Panel):
    bl_label = "MoCap BVH Retarget"
    bl_idname = "MOCAPRETARGET_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "MoCap Retarget"

    def draw(self, context):
        layout = self.layout
        props = context.scene.mocap_retarget

        box = layout.box()
        box.label(text="1. NPY入力")
        box.prop(props, "input_folder")
        row = box.row(align=True)
        row.prop(props, "start_frame")
        row.prop(props, "end_frame")
        box.prop(props, "retarget_fingers")
        box.operator("mocap_retarget.generate_source", icon="ARMATURE_DATA")

        box = layout.box()
        box.label(text="2. アーマー")
        source_name = (
            props.source_armature.name
            if props.source_armature is not None else "未設定"
        )
        target_name = (
            props.target_armature.name
            if props.target_armature is not None else "未設定"
        )
        box.label(text=f"ソース: {source_name}", icon="ARMATURE_DATA")
        box.operator("mocap_retarget.set_source", icon="EYEDROPPER")
        box.label(text=f"ターゲット: {target_name}", icon="ARMATURE_DATA")
        box.operator("mocap_retarget.set_target", icon="EYEDROPPER")

        box = layout.box()
        box.label(text="3. リターゲット対象")
        grid = box.grid_flow(columns=2, align=True)
        grid.prop(props, "retarget_root")
        grid.prop(props, "retarget_head_neck")
        grid.prop(props, "retarget_spine")
        grid.prop(props, "retarget_left_arm")
        grid.prop(props, "retarget_right_arm")
        grid.prop(props, "retarget_left_leg")
        grid.prop(props, "retarget_right_leg")

        box = layout.box()
        box.label(text="4. 感度")
        box.prop(props, "neck_sensitivity", slider=True)
        box.prop(props, "arm_sensitivity", slider=True)
        box.prop(props, "leg_sensitivity", slider=True)

        layout.operator("mocap_retarget.retarget", icon="ACTION")
        layout.operator("mocap_retarget.reset_target", icon="LOOP_BACK")
        layout.separator()
        layout.label(text=props.status, icon="INFO")


CLASSES = (
    MOCAPRETARGET_Properties,
    MOCAPRETARGET_OT_generate_source,
    MOCAPRETARGET_OT_set_source,
    MOCAPRETARGET_OT_set_target,
    MOCAPRETARGET_OT_retarget,
    MOCAPRETARGET_OT_reset_target,
    MOCAPRETARGET_PT_panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mocap_retarget = PointerProperty(
        type=MOCAPRETARGET_Properties
    )


def unregister():
    del bpy.types.Scene.mocap_retarget
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
