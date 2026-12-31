[English](README.md) | [日本語](README.ja.md)

# 青い森703系 for MTR4

Minecraft Transit Railway 4 (MTR4) 向け、青い森鉄道703系（モーリー仕様）の車両リソースパックです。
Blenderでモデリングし、OBJ + MTL + アトラステクスチャ1枚で構成しています。

## 使い方

1. `dist/aoimori703-pack-v38.zip` を `.minecraft/resourcepacks` に入れる
2. ゲーム内でリソースパックを有効化する
3. MTRのダッシュボード「車両基地」で車庫線を選び、「青い森703系」を選択する

## 現在の状態

- 表示確認: 前面・後面・左右の側面を確認（Forge 1.20.1 + MTR4）
- 乗車: ホーム用の線路（赤）で乗り降りできることを確認。車庫線（黄）ではドアが開かないため乗れない
- ドア開閉・内装は未実装

## 開発メモ

MTR4でOBJ車両を作るときの落とし穴：

- モデルを `mtr:aoimori703.obj` のように直下に置くと、MTLの解決で名前空間が落ちて `minecraft:aoimori703.mtl` を探しに行き、MTLが読まれず紫テクスチャになります。`mtr:aoimori703/aoimori703.obj` のようにサブフォルダに置く必要があります。
- Kdの色も `map_Kd` の画像も、MTLが読めて初めて効きます。
- `flipTextureV` は `true`。

## ライセンス

ファンメイド作品です。青い森鉄道およびモーリーの権利は各権利者に帰属します。
