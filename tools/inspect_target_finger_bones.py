"""BlenderのScripting画面で実行し、ターゲットの指ボーン名を採取します。"""

import bpy


obj = bpy.context.active_object
if obj is None or obj.type != "ARMATURE":
    raise RuntimeError("調査するターゲットArmatureを選択してから実行してください")

keywords = ("hand", "finger", "thumb", "index", "middle", "ring", "pinky")
finger_bones = [
    bone
    for bone in obj.data.bones
    if any(keyword in bone.name.lower() for keyword in keywords)
]

lines = [
    "TARGET FINGER BONE REPORT",
    f"Object: {obj.name}",
    f"All bones: {len(obj.data.bones)}",
    f"Hand/finger candidates: {len(finger_bones)}",
    "",
]
for bone in finger_bones:
    parent = bone.parent.name if bone.parent else "(none)"
    lines.append(f"{bone.name} | parent={parent}")

text_name = "target_finger_bones.txt"
text = bpy.data.texts.get(text_name) or bpy.data.texts.new(text_name)
text.clear()
text.write("\n".join(lines) + "\n")

print("\n".join(lines))
print(f"\nText Editorにも保存しました: {text_name}")

