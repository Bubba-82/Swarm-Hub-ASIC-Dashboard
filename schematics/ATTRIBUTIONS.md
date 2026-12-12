# Bundled open-source schematics

These PDFs are shown offline in Swarm Hub's **Board test points** tab (Details → Board test points → **View schematic**).
They are copies of files published by their authors, **unmodified** (byte-identical to the upstream git blobs; SHA-256
below, also checked by the program before a file is served). Each stays under its own licence. Swarm Hub's own licence
does not change them.

| File | Board | Pages | Size (bytes) | Upstream file (pinned commit) | Author | Licence | SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `bitaxe-gamma-601.pdf` | Bitaxe Gamma 601 | 5 | 521970 | [bitaxeorg/bitaxeGamma @ f04c421 `bitaxeGamma601-schematic.pdf`](https://github.com/bitaxeorg/bitaxeGamma/blob/f04c421e28d2c7b5b8db8a6ac4ae3801cae59384/bitaxeGamma601-schematic.pdf) | Skot / the Bitaxe project | CERN-OHL-S-2.0 | `565a16be9dc0354764ada7356593e85fe02c4d6cbf89952efcce7367a8c1aaf6` |
| `bitaxe-hex-300.pdf` | Bitaxe Hex v300 | 7 | 881858 | [bitaxeorg/ultraHex @ e590978 `bitaxeHex-300-schematic.pdf`](https://github.com/bitaxeorg/ultraHex/blob/e5909785f64ac11794c1a3ce7a91cc48778312b3/bitaxeHex-300-schematic.pdf) | Dennis Millard / the Bitaxe project | CERN-OHL-S-2.0 | `1f57c69e596f1a3142eb7394f81654beaa98aec6a8311528747eacc2124ee89c` |
| `bitaxe-hex-301.pdf` | Bitaxe Hex v301 | 7 | 889298 | [… `bitaxeHex-301-schematic.pdf`](https://github.com/bitaxeorg/ultraHex/blob/e5909785f64ac11794c1a3ce7a91cc48778312b3/bitaxeHex-301-schematic.pdf) | Dennis Millard / the Bitaxe project | CERN-OHL-S-2.0 | `44fbce9ebf67d9427b0c9ebf099c417fdf3e6b1ef1c9f6bae40a3fa61fded28a` |
| `bitaxe-hex-302.pdf` | Bitaxe Hex v302 (the repo's working version) | 7 | 900245 | [… `bitaxeHex-302-schematic.pdf`](https://github.com/bitaxeorg/ultraHex/blob/e5909785f64ac11794c1a3ce7a91cc48778312b3/bitaxeHex-302-schematic.pdf) | Dennis Millard / the Bitaxe project | CERN-OHL-S-2.0 | `293f40873b180c42ee73148a6eeee6528ad917e373dc18e99e38d7e3c0dd45d4` |
| `bitaxe-hex-303.pdf` | Bitaxe Hex v303 | 7 | 360119 | [… `bitaxeHex-303-schematic.pdf`](https://github.com/bitaxeorg/ultraHex/blob/e5909785f64ac11794c1a3ce7a91cc48778312b3/bitaxeHex-303-schematic.pdf) | Dennis Millard / the Bitaxe project | CERN-OHL-S-2.0 | `0a0e689193bf2ad769fcfbf9c062e3a9c7ba434899f671513a372b311b16b7ea` |
| `bitaxe-hex-304.pdf` | Bitaxe Hex v304 (the repo's newest layout) | 7 | 370241 | [… `bitaxeHex-304-schematic.pdf`](https://github.com/bitaxeorg/ultraHex/blob/e5909785f64ac11794c1a3ce7a91cc48778312b3/bitaxeHex-304-schematic.pdf) | Dennis Millard / the Bitaxe project | CERN-OHL-S-2.0 | `8dffd714ba72405c46b93b3e66add1c34dc57e8773621cf67125696f4c95c880` |
| `luckyminer-lv07.pdf` | Lucky Miner LV07 | 4 | 149639 | [Luckyminer888/LV07-Hardware @ 417e23d `Schematic/LV07.pdf`](https://github.com/Luckyminer888/LV07-Hardware/blob/417e23d3eea4d2b49913382bd0600dd41a6e21dd/Schematic/LV07.pdf) | Luckyminer888 | GPL-3.0 | `ba95ee531e2fa0e8442c966376c17d162daf0b378c3f8e6527fb1f4f39b645db` |

Licence texts (copied from the same upstream repositories): `LICENSE-CERN-OHL-S-2.0.txt` (CERN Open Hardware Licence
v2, Strongly Reciprocal; the source of the designs is the linked repository), `LICENSE-GPL-3.0.txt` (GNU GPL v3).

## Not bundled

- **Bitmain Antminer S19 / APW12:** Bitmain's guides are copyrighted. Swarm Hub only links to them; nothing from Bitmain is bundled.
- **Bitaxe Supra, Bitaxe Ultra, NerdQAxe+ / ++, NerdOCTAXE-γ:** the open-source repositories publish KiCad design files only
  (no schematic PDF), so there is nothing to copy unchanged. Open the `.kicad_sch` files from the repositories in KiCad:
  [bitaxeSupra](https://github.com/bitaxeorg/bitaxeSupra), [bitaxeUltra](https://github.com/bitaxeorg/bitaxeUltra),
  [shufps/qaxe](https://github.com/shufps/qaxe), [Patsch91/NerdOCTAXE-Gamma](https://github.com/Patsch91/NerdOCTAXE-Gamma).
  The NerdOCTAXE test points come from the Rev 3.0 / Rev 3.4 files (there is no published "Rev 3.1").

## Update zips

A live-update package can't carry PDFs (the 1.18.x updater only accepts program, plugin, coin and small UI files). After a
live update the Board test points tab shows the same schematic information with an online link instead of the offline
viewer; installing the full package adds the offline files.
