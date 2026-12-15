# Swarm Hub v1.19.1 release notes

- **Built-in Repair library.** Search a model, symptom or fault code for repair and troubleshooting steps without leaving Swarm Hub: 57 machine / PSU families in 17 brand groups (Antminer, Whatsminer, IceRiver, ElphaPex, Avalon, Innosilicon, Goldshell, Auradine and more), 130 fault codes / log lines, with links to 1027 Zeus Mining pages and 343 Revolve Labs resources. Everything is written in Swarm Hub's own words; the full documents stay on the publishers' sites. Open it from the Troubleshoot drawer, Details → Board test points (opens the machine's family) or the AI helper.
- **S19-family temperature-sensor circuit** in the Repair library and Board test points (sensor type, how it is read, what to check), from public datasheets. Bitmain readings stay hidden and link-only.
- Live update `SwarmHub-update-v1.19.1-for-1.18.0.zip` works from 1.18.0 or newer (Miner Hearth 1.18.x and Swarm Hub 1.19.0).

## Included from v1.19.0

- **New name: Swarm Hub** (was Miner Hearth). Title, header, footer, AI helper, docs, installers and download names all say Swarm Hub. New installs use `SwarmHub.exe`; a live update from 1.18.x keeps the existing exe file name.
  - **Settings move automatically:** on first start, if `userdata/swarm_hub.json` is missing, Swarm Hub copies `userdata/miner_hearth.json` to it. The old file is kept as a fallback. Backups made by Miner Hearth restore fine; new backups are named `swarm-hub-backup-*`.
  - The Windows installer upgrades a Miner Hearth install in place (same uninstall entry); it removes the old `MinerHearth.exe`, its shortcuts and moves the sign-in entry to `SwarmHub`.
  - Kept on purpose for compatibility: module file names, the update package format id `miner-hearth-update`, export format ids, the Docker image path, the Umbrel app id, the systemd unit and the `MINER_HEARTH_*` environment variables.
- **Wallet balances panel.** Type a coin and an amount to see its live fiat value, the price, 24 h change and the total. No addresses: coin + amount (+ an optional short note) only, for personal tracking, not trading.
  - Coins: BTC, BCH, BSV, XEC, ZEC, LTC, DOGE, ETH, ETC, SOL, KAS, XMR, DGB, RVN, ERG, ALPH, XRP, ADA, BNB, USDT, USDC and more.
  - Prices come from the existing coin price feed (CoinGecko, every 10 minutes). The whole coin list is always asked for, so the request does not reveal which coins you hold.
  - Saved in `userdata/swarm_hub.json` (`wallet_balances`, default empty) and in backups. API: `GET/POST /api/nk/wallet`. LAN viewers can't see or change balances.
  - It's a normal layout panel: collapsible, movable, Full/Half width, hide/show in Edit layout; collapsed it shows the total and the coin count.
- **Minimal machine cards by default.** A new install shows only hashrate, best difficulty (session / all-time) with the share count, every temperature, last share, session time (uptime), and power with efficiency. Every other card field (fans, frequency, voltage, error rate, Wi-Fi, ASIC domains, sparklines, pool info, profit, block odds, boards, tuner, action log, chip health, firmware badge…) is off but can be turned on in Settings → Display fields or Edit layout → Fields. **Reset** restores the minimal set. Existing users keep their saved choices.
  - The fault badge, Details and Troubleshoot buttons and the safety guard line stay on.
  - The per-card profit and block-odds tiles have their own switches now (`card_profit`, `card_block_odds`), so the Profit and Block odds panels are not affected.
- **Help & support spot:** "Help & support: Discord **bubba_82**" with a Copy button in the dashboard header, a line in the footer, and in the README.
- **Installers for more systems:** Linux `.deb`, `.tar.gz` and `.AppImage` (`tools/build_linux.sh`), macOS `.app` + `.dmg` (`tools/build_macos.sh`, Apple Silicon and Intel), and a GitHub Actions release workflow (`.github/workflows/release.yml`) that builds Windows, Linux and macOS packages and makes a draft release. Update zip: `tools/build_v1190_update.py` (needs 1.18.0 or newer).
- **Open-source schematics, offline.** Board test points can show the board's schematic right in the page (**View schematic**, **Open schematic in new tab**): Bitaxe Gamma 601, Bitaxe Hex v300–v304 (CERN-OHL-S-2.0) and Lucky Miner LV07 (GPL-3.0). Unchanged copies with author, source and licence shown under the viewer; see `schematics/ATTRIBUTIONS.md`. Bitmain S19 guides stay link-only. NerdQAxe, NerdOCTAXE, Bitaxe Supra and Ultra publish KiCad files only, so no PDF is bundled for them.
- Sample screenshots made with synthetic demo miners in `docs/screenshots/`.

## Downloads
- Windows: `SwarmHub-Setup-v1.19.1.exe` (installer), `SwarmHub-v1.19.1-windows-portable.zip`, `SwarmHub-update-v1.19.1-for-1.18.0.zip` (Settings → Updates; needs 1.18.0 or newer).
- Linux: `swarm-hub_1.19.1_amd64.deb` / `_arm64.deb`, `SwarmHub-v1.19.1-linux-<arch>.tar.gz`, `SwarmHub-v1.19.1-<arch>.AppImage`.
- macOS: `SwarmHub-v1.19.1-macos-arm64.dmg` (Apple Silicon) and `SwarmHub-v1.19.1-macos-x86_64.dmg` (Intel). Unsigned: right-click → Open the first time.
- Docker / Umbrel: see README.

Questions or problems? Message **bubba_82** on Discord.
