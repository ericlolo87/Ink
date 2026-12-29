# Ink

![Ink — Joy-Con 2 as a Bluetooth mouse for Linux](https://cdn1.qwenlm.ai/artifacts/d18205e071522604bae7a9c69a48254a/45c2e01e-3046-50a8-9738-4fbf4e1c0516/1fbca24b-9400-4a0e-a62c-c860e5d0c2f5?key=b1dffb92a15e7cd8fe81c657fe35f343.2a35e5df8f1c9733bc6fa2218a5739c3acc16a835b80eaacf6b5499b8361501d)

**讓 Nintendo Switch 2 的 Joy-Con 2 在 Ubuntu 上當藍芽滑鼠。**

把 Joy-Con 2（左、右皆可）底部的**光學感測器**變成 Linux 桌面滑鼠：游標移動、左右中鍵、搖桿捲動。單一 Python 檔案（`ns2mouse.py`）+ 安裝腳本，專為 Ubuntu 設計。

> 為什麼需要這支程式？Joy-Con 2 改用 **Bluetooth LE + Nintendo 自訂 GATT 協定**，不是標準藍芽 HID 滑鼠。Ubuntu 內建的藍芽設定看得到它、但永遠配對失敗，也不能當滑鼠。ns2mouse 直接說它的協定：**免配對**連線，透過 Nintendo 的「Feature Select」命令打開光學感測器，再把座標增量注入 `/dev/uinput` 虛擬滑鼠。

## 需求

- Ubuntu 22.04 / 24.04 以上（其他 Linux 發行版理論上也可）
- Python 3.10+
- BlueZ（`bluez` 套件，內建）
- 任何支援 BLE 的藍芽介面卡
- Joy-Con 2 左手把或右手把（兩隻都有光學感測器；右手把按鍵對應較順手）

## 安裝

```bash
git clone https://github.com/ericlolo87/Ink.git
cd Ink
./install.sh
```

安裝腳本會：裝 `python3-venv`/`bluez`、建立 venv 並安裝 `bleak` + `evdev`、安裝 udev 規則讓你**不用 sudo** 就能建立虛擬滑鼠（把你加進 `input` 群組，需登出再登入生效）。

## 使用

1. 把 Joy-Con 2 從主機上拔下來。
2. **長按手把內側滑軌上的 SYNC 小按鈕**，直到 LED 來回掃描（進入配對廣播模式）。
3. 執行：

```bash
.venv/bin/python ns2mouse.py scan    # 先掃描，確認有找到（可省略）
.venv/bin/python ns2mouse.py         # 自動連線並開始當滑鼠
```

連線成功後把 Joy-Con 2 側放、感測器貼在桌面（或滑鼠墊）上滑動即可。程式會自動重連；`Ctrl+C` 結束。

### 按鍵對應

| 功能 | 右手把 | 左手把 |
| --- | --- | --- |
| 滑鼠左鍵 | ZR 或 A | ZL |
| 滑鼠右鍵 | R 或 B | L |
| 滑鼠中鍵 | 按下搖桿 | 按下搖桿 |
| 捲動（垂直/水平） | 搖桿 | 搖桿 |
| 切換靈敏度（0.5x / 1x / 2x） | C 鍵 | 擷取鍵 |

### 常用選項

```bash
ns2mouse.py --side left          # 指定左手把
ns2mouse.py --mac XX:XX:XX:XX:XX:XX  # 指定位置，跳過掃描
ns2mouse.py --sensitivity 1.5    # 全域靈敏度倍率
ns2mouse.py --invert-y           # 反轉 Y 軸
ns2mouse.py --no-scroll          # 關閉搖桿捲動
ns2mouse.py --dry-run            # 只印出事件，不建立虛擬滑鼠（除錯用）
ns2mouse.py -v                   # 詳細日誌
```

### 開機自動啟動（選用）

```bash
mkdir -p ~/.config/systemd/user
sed "s|@INSTALL_DIR@|$PWD|g" systemd/ns2mouse.service > ~/.config/systemd/user/ns2mouse.service
systemctl --user daemon-reload
systemctl --user enable --now ns2mouse
```

之後按 SYNC 喚醒手把，服務會自動掃描並接上。

## 疑難排解

- **GNOME 藍芽設定裡配對失敗／殘留裝置**：不要用系統設定配對 Joy-Con 2（它不支援標準 SMP 配對，手把會直接斷線）。若之前試過，先移除舊紀錄：`bluetoothctl remove XX:XX:XX:XX:XX:XX`。
- **掃描不到**：確定長按的是滑軌內側的 SYNC 鈕（不是 SL/SR）；手把電量不足或剛斷線有冷卻時間，等個幾分鐘再試。掃描時關掉 GNOME 的「新增裝置」視窗，避免無線電被掃描佔用。若手把已連到這台電腦（不會再廣播），按任一鍵喚醒或按 SYNC 讓它重新廣播。
- **游標卡頓、更新率低**：BlueZ 預設連線間隔 30–50ms（約 20–30Hz）。想更滑順可編輯 `/etc/bluetooth/main.conf`，在 `[LE]` 區段加入（單位 1.25ms，6 = 7.5ms）：

  ```ini
  [LE]
  MinConnectionInterval=6
  MaxConnectionInterval=6
  ConnectionLatency=0
  ```

  然後 `sudo systemctl restart bluetooth`（會短暫斷開其他藍芽裝置）。並非所有網卡都支援 7.5ms。
- **Permission denied（/dev/uinput）**：安裝腳本的群組變更需要登出再登入；過渡期可先 `sudo .venv/bin/python ns2mouse.py`。
- **接上後游標不動**：光學感測器需要有紋理的表面；完全靜止或懸空時增量為 0 是正常的。`--dry-run -v` 可觀察原始增量。
- **接回 Switch 2**：直接裝回主機即可重新配對，本工具不會改動手把內的主機配對資料（我們不做 `0x15` 配對命令）。

## 技術概要

```
Joy-Con 2 ──BLE──► ns2mouse (BlueZ D-Bus via bleak) ──/dev/uinput──► 桌面游標
```

- 識別：廣播 Manufacturer Data，Company ID `0x0553`（Nintendo），Product ID `0x2066`（右）/`0x2067`（左）。
- 連線：`Device1.Connect`，**不配對**（配對是選用的，且會蓋掉主機配對）。
- 啟用：對命令特徵 `649d4ac9-…-f005` 寫入 `0x0C` Feature Select（set mask + enable，bit 4 = 光學滑鼠），並訂閱通用輸入報告 `ab7de9be-…-7fd2`（report 0x05）。
- 解析：report 0x05 的 `0x10/0x12` 是會 wrap 的 u16 絕對座標，取環狀差分為相對移動；`0x04` 起 4 bytes 為按鍵；搖桿為 3-byte packed 12-bit。

協定來源（致謝）：
- [ndeadly/switch2_controller_research](https://github.com/ndeadly/switch2_controller_research) — 協定逆向文件
- [coffincolors/jc2mouse](https://github.com/coffincolors/jc2mouse) — Linux 實作參考（本專案為獨立重寫，僅參考協定流程）
- [jacc/joy2con](https://github.com/jacc/joy2con)、[Misaka10571/joycon2-connector](https://github.com/Misaka10571/joycon2-connector) — 社群實作

## 其他平台規劃

| 平台 | 可行性 | 做法 |
| --- | --- | --- |
| **Windows**（規劃中） | 可行 | WinRT `BluetoothLEDevice` GATT（同樣免配對）+ `SendInput` 注入。注意 Windows 預設連線間隔較大（Win10 約 60ms → ~16Hz），延遲會比 Linux 高。 |
| **Android**（規劃中） | 部分可行 | Android BLE GATT API 可連線；但注入系統游標需要無障礙服務（AccessibilityService）或 root（uinput），一般 App 只能在自己視窗內畫游標。 |
| **macOS** | 技術上可行 | CoreBluetooth 可講同樣協定；注入游標可用 CGEvent（需輔助使用權限）。尚未實作。 |
| **iOS** | 不可行（系統級） | iOS 不允許第三方 App 注入全系統游標；輔助觸控只吃標準 HID 滑鼠，Joy-Con 2 不是。只能做 App 內游標。 |

## 免責聲明

Nintendo Switch、Joy-Con 為任天堂商標。本專案與任天堂無關，協定來自社群公開逆向研究。請自行評估風險；本工具不寫入手把韌體或配對區。

## 授權

MIT
