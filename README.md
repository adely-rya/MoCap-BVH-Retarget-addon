# MoCap BVH Retarget

FreeMoCapの3Dランドマーク（NPY）からBVHソースを生成し、Blender上の
アーマチュアへモーションを転送するBlender 4.x用アドオンです。

## 主な機能

- FreeMoCapのNPYからMixamo互換のBVHとソースアーマチュアを生成
- 頭・首、背骨、腕、脚など、部位ごとにリターゲット対象を選択
- 首・腕・脚の動きの感度を調整
- 左右の手ランドマークから指ボーンを生成してリターゲット
- 実行前のAction、ポーズ、NLA、Constraintへリセット

## 動作環境

- Blender 4.0以降
- FreeMoCapから出力された3DランドマークのNPYファイル

## インストール

1. このリポジトリにある `mocap_bvh_retarget_addon.zip` を用意します。
2. Blenderで `Edit > Preferences > Add-ons` を開きます。
3. 右上のメニューから `Install from Disk...` を選択します。
4. `mocap_bvh_retarget_addon.zip` を指定します。
5. `MoCap BVH Retarget` を有効にします。

アドオンのパネルは、3D Viewportで `N` キーを押し、
`MoCap Retarget` タブを選ぶと表示されます。

## 入力ファイル

NPYフォルダーから、次のファイルを自動検出します。

| データ | ファイル名 |
| --- | --- |
| 全身 | `all_frame_name_xyz.npy`、`body_frame_name_xyz.npy`、または `mediapipe_body_3d_xyz.npy` |
| 左手 | `left_hand_frame_name_xyz.npy` |
| 右手 | `right_hand_frame_name_xyz.npy` |
| 顔 | `face_frame_name_xyz.npy` |
| 重心 | `center_of_mass_frame_name_xyz.npy` |

全身ファイル名が上記と異なる場合は、フォルダー内にある手・顔・重心以外の
最初のNPYファイルを全身データとして使用します。

## 使い方

1. `NPYフォルダー` にFreeMoCapの出力フォルダーを指定します。
2. 必要に応じて開始・終了フレームを指定します。
3. 指も転送する場合は `指を生成・リターゲット` を有効にします。
4. `ソースアーマー出力` を押します。
5. 3D ViewportまたはOutlinerで転送先のアーマチュアを選択し、
   `選択中をターゲットに設定` を押します。
6. リターゲットする部位と感度を設定します。
7. `リターゲット` を押します。

開始フレームは0始まりです。終了フレームは指定したフレームを含み、
`-1` を指定すると最終フレームまで処理します。

`リセット` を押すと、ターゲットをリターゲット実行前の状態へ戻します。

## 指のリターゲット

指機能は初期状態では無効です。有効にする場合は、左右両方の手NPYが必要です。
生成される指ボーンはMixamo形式の名前を使用します。ターゲット側にも対応する
指ボーンが必要です。

対応エラーが出る場合は、ターゲットアーマチュアを選択してからBlenderの
Scripting画面で `tools/inspect_target_finger_bones.py` を実行してください。
検出結果はコンソールとText Editorの `target_finger_bones.txt` に出力されます。

## 出力

入力フォルダー内の `bvh_retarget_work` に次のファイルを保存します。

- 生成したBVH
- リターゲット処理ログ

BVHはBlenderへ `Forward=-Z`、`Up=-Y` で読み込みます。
