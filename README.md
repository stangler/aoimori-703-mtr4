[English](README.md) | [日本語](README.ja.md)

# Aoimori Railway 703 Series for MTR4

A vehicle resource pack of the Aoimori Railway 703 series (Mouri livery) for Minecraft Transit Railway 4 (MTR4).
Modeled in Blender, consisting of an OBJ model, an MTL file, and a single atlas texture.

## Installation

1. Put `dist/aoimori703-pack-v59.zip` into `.minecraft/resourcepacks`.
2. Enable the resource pack in game.
- Boarding verified at platform tracks (red). Depot tracks (yellow) do not open doors, so boarding is not possible there

## Status

- Display verified: front, rear, and both sides (Forge 1.20.1 + MTR4)
- Interior: box seats, long seats, priority seats, hanging straps, door panels
- Two-car formation verified in v59: select "青い森703系（1両目）" then "青い森703系（2両目）" for the siding. Walking between cars and to the car ends verified without falling.
- Door opening/closing animation is not implemented yet.

## Development Notes

A pitfall when making OBJ vehicles for MTR4:

- If the model is placed at the root like `mtr:aoimori703.obj`, the namespace is dropped when resolving the MTL file, so MTR looks for `minecraft:aoimori703.mtl`. The MTL is then never loaded and the vehicle renders with missing (purple) textures. Put the model in a subfolder, e.g. `mtr:aoimori703/aoimori703.obj`.
- Both the Kd colors and the `map_Kd` texture only take effect once the MTL is loaded.
- `flipTextureV` must be `true`.

## License

This is a fan-made work. All rights to Aoimori Railway and Mouri belong to their respective owners.
