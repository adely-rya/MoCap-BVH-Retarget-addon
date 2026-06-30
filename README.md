# MoCap BVH Retarget

Blender 4.x用の試作アドオンです。

## インストール

1. Blenderの `Edit > Preferences > Add-ons` を開く
2. `Install from Disk...` で `mocap_bvh_retarget_addon.zip` を選択
3. `MoCap BVH Retarget` を有効化
4. 3D Viewのサイドバー（Nキー）から `MoCap Retarget` を開く

## 操作

1. FreeMoCapのNPYファイルがあるフォルダーを指定
   - 開始フレームは0始まり
   - 終了フレームは指定値を含み、`-1` なら最後まで
2. `ソースアーマー出力`
3. 3DビューまたはOutlinerでArmatureを選び、
   `選択中をターゲットに設定` を押す
4. リターゲットする部位を選択
5. 首・腕・足の感度を調整
6. `リターゲット`

`リセット` を押すと、Action、ポーズ、NLA、Constraintをリターゲット実行前の状態へ戻します。

入力フォルダー配下の `bvh_retarget_work` にBVHとログを保存します。
BVHは `Forward=-Z`、`Up=-Y` で読み込みます。
