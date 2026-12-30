[English](README.md) | [日本語](README.ja.md)

# Aoimori Railway 703 Series for MTR4

A vehicle resource pack of the Aoimori Railway 703 series (Mouri livery) for Minecraft Transit Railway 4 (MTR4).
Modeled in Blender, consisting of an OBJ model, an MTL file, and a single atlas texture.

## Installation

1. Put `dist/aoimori703-pack-v8.zip` into `.minecraft/resourcepacks`.
2. Enable the resource pack in game.
3. In the MTR dashboard (Depots tab), select a siding and choose "青い森703系" (Aoimori 703 series).

## Status

- Body, front, and sides (with Mouri characters) verified in game (Forge 1.20.1 + MTR4).
- No floor or doorways yet, so boarding is not possible for now.
- Doors and interior are not implemented yet.

## Development Notes

A pitfall when making OBJ vehicles for MTR4:

- If the model is placed at the root like `mtr:aoimori703.obj`, the namespace is dropped when resolving the MTL file, so MTR looks for `minecraft:aoimori703.mtl`. The MTL is then never loaded and the vehicle renders with missing (purple) textures. Put the model in a subfolder, e.g. `mtr:aoimori703/aoimori703.obj`.
- Both the Kd colors and the `map_Kd` texture only take effect once the MTL is loaded.
- `flipTextureV` must be `true`.

## License

This is a fan-made work. All rights to Aoimori Railway and Mouri belong to their respective owners.
