# 青い森703系 for MTR4

Minecraft Transit Railway 4 (MTR4) 向け、青い森鉄道703系（モーリー仕様）の車両リソースパックです。
Blenderでモデリングし、OBJ + MTL + アトラステクスチャ1枚で構成しています。

Aoimori Railway 703 series train resource pack for Minecraft Transit Railway 4, modeled in Blender (OBJ + MTL + single atlas texture).

## 使い方 / Installation

1. `dist/aoimori703-pack-v8.zip` を `.minecraft/resourcepacks` に入れる
2. ゲーム内でリソースパックを有効化する
3. MTRのダッシュボード「車両基地」で車庫線を選び、「青い森703系」を選択する

## 現在の状態 / Status

- 車体・前面・側面（モーリー配置）の表示確認済み（Forge 1.20.1 + MTR4）
- 床・出入口は未設定のため乗車はまだできません
- ドア開閉・内装は未実装

## 開発メモ / Notes

MTR4でOBJ車両を作るときの落とし穴：

- モデルを `mtr:aoimori703.obj` のように直下に置くと、MTLの解決で名前空間が落ちて `minecraft:aoimori703.mtl` を探しに行き、MTLが読まれず紫テクスチャになります。`mtr:aoimori703/aoimori703.obj` のようにサブフォルダに置く必要があります。
- Kdの色も `map_Kd` の画像も、MTLが読めて初めて効きます。
- `flipTextureV` は `true`。

## ライセンス / License

ファンメイド作品です。青い森鉄道およびモーリーの権利は各権利者に帰属します。
Fan-made work. All rights to Aoimori Railway and Mouri belong to their respective owners.
