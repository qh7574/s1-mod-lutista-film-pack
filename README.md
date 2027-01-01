# Lutista+ SpektraFilm Expansion Pack (`s1-mod-lutista-film-pack`)

为 **Panasonic Lumix DC-S1 V2.40 + [Lutista+ (`LUT.S1P`)](https://github.com/qh7574/s1-mod-lutista-plus)** 打造的物理胶片模拟扩展包构建仓库，上游光谱与乳剂物理模型直接拉取自 **[andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm)**。

> [!TIP]
> **不想本地搭建 Python 环境？** 直接前往 **[Releases 页面](https://github.com/qh7574/s1-mod-lutista-film-pack/releases)** 下载预打包好的 `.zip` 扩展包，解压至存储卡 `LUTISTA\FILM\` 即可即插即用。

同时提供 **两套独立标定版本**（均完整修复反转片直接扫描，杜绝正片反色；且每套均导出 **单文件 `.S1F`（ALL-IN-ONE / 按品牌分装）** 与 **开放可编辑 `.INI + .S1L`** 格式，两套命名与文件名互不冲突，可单独拷入也可同时共存）：

| 版本目录 | 输入格调 | 起跳 ISO | 特点与适用场景 |
| :--- | :---: | :---: | :--- |
| **`out/std/`**（日常挂机推荐） | **Standard (`STD`)** | **ISO 100** | 针对 sRGB 输入将 `stops_above_midgray` 标定为 `2.8`（0 EV 曝光准确不偏亮、8-bit 暗部干净），白天大光圈随手拍零负担 |
| **`out/vlog/`**（电影高宽容度） | **V-Log (`VLOG`)** | **ISO 640** | 基于 `lumix_realtime_vlog` 管线，保留 14+ 档完整宽容度与最真实的胶片高光肩部滚降，适合大光比与电影质感创作 |

每支胶片同时包含：
1. **真实光谱 33³ 3D-LUT**（含 9³ AVIO 实时监看表 + 33³ Direct-YCbCr 直出表，支持照片格调自动联动）；
2. **真实物理测量的 9 点颗粒亮度分布曲线 `grain_luma[9]`**（运行 `spektrafilm` 3 子层 Poisson-Binomial 乳剂模型 25 级曝光阶梯实测）；
3. **分胶片标定的光学辉光 / 电影光晕参数**（机内随时可调或关闭）。

---

## 收录胶片清单（15 支 × STD / V-Log 两套）

| 分类 | 胶片名称 | 上游光谱档案 (`spektrafilm`) | 印放 / 扫描管线 | 默认光学风格（对齐上游物理模型） |
| :--- | :--- | :--- | :--- | :--- |
| 柯达负片 | `Portra 160` | `kodak_portra_160` | `kodak_portra_endura` | 无辉光（强抗光晕层）+ 细腻负片颗粒 |
| 柯达负片 | `Portra 400` | `kodak_portra_400` | `kodak_portra_endura` | 无辉光（强抗光晕层）+ 中等负片颗粒 |
| 柯达负片 | `Portra 800` | `kodak_portra_800` | `kodak_portra_endura` | 高阈值克制光晕 + 偏粗负片颗粒 |
| 柯达负片 | `Portra 800 +2` | `kodak_portra_800_push2` | `kodak_portra_endura` | 高阈值克制光晕 + 迫冲粗犷颗粒 |
| 柯达负片 | `Kodak Gold 200` | `kodak_gold_200` | `kodak_endura_premier` | 紧贴高光红橙光晕（弱抗光晕层）+ 经典颗粒 |
| 柯达负片 | `Kodak Ektar 100` | `kodak_ektar_100` | `kodak_ultra_endura` | 无辉光 + 超细颗粒 |
| 电影卷 | `Vision3 50D` | `kodak_vision3_50d` | `kodak_2383` | 无辉光（碳黑层）+ 超细电影颗粒 |
| 电影卷 | `Vision3 250D` | `kodak_vision3_250d` | `kodak_2383` | 高阈值克制电影光晕 + 中等电影颗粒 |
| 电影卷 | `Vision3 200T` | `kodak_vision3_200t` | `kodak_2383` | 高阈值灯光片光晕 + 中等颗粒 |
| 电影卷 | `Vision3 500T` | `kodak_vision3_500t` | `kodak_2383` | 紧贴强灯源电影光晕 + 较高 ISO 中等颗粒 |
| 富士负片 | `Fuji Pro 400H` | `fujifilm_pro_400h` | `fujifilm_crystal_archive_typeii` | 无辉光（强抗光晕层）+ 中等颗粒 |
| 富士负片 | `Fuji C200` | `fujifilm_c200` | `fujifilm_crystal_archive_typeii` | 紧贴高光红橙光晕（弱抗光晕层）+ 中等颗粒 |
| 反转正片 | `Fuji Velvia 100` | `fujifilm_velvia_100` | `scan_film=True`（正片直扫） | 无辉光 + 极细反转片颗粒 |
| 反转正片 | `Fuji Provia 100F` | `fujifilm_provia_100f` | `scan_film=True`（正片直扫） | 无辉光 + 细腻反转片颗粒 |
| 反转正片 | `Ektachrome 100` | `kodak_ektachrome_100` | `scan_film=True`（正片直扫） | 无辉光 + 细腻反转片颗粒 |

---

## 相机装卡使用步骤

1. 在存储卡的 `LUTISTA\` 下新建 `FILM\` 目录（即 `A:\LUTISTA\FILM\` 或 `B:\LUTISTA\FILM\`）。
2. 从 **[Releases 页面](https://github.com/qh7574/s1-mod-lutista-film-pack/releases)** 下载对应压缩包并直接解压到 `LUTISTA\FILM\`（或从本地 `out/` 拷入）。**注意：同一套（如 `STD`）的 `INI` / `S1F 分装` / `S1F ALL-IN-ONE` 三选一即可，勿重复放入以免菜单出现同名条目；但 `STD` 版与 `V-Log` 版可同时共存**：
   - **ISO 100 日常版（`.S1F` ALL-IN-ONE 单文件，最省心）**：`SPK_STD.S1F`
   - **ISO 100 日常版（`.S1F` 按品牌分装，按需挑选）**：`STD_KODK.S1F`（柯达负片）/ `STD_CINE.S1F`（电影卷）/ `STD_FUJI.S1F`（富士与反转片）
   - **ISO 100 日常版（`.INI + .S1L` 可编辑配方）**：`SPK_STD.INI` + 全部 `S_*.S1L`
   - **ISO 640 V-Log 版（`.S1F` ALL-IN-ONE 单文件）**：`SPK_VLOG.S1F`
   - **ISO 640 V-Log 版（`.S1F` 按品牌分装）**：`VLG_KODK.S1F` / `VLG_CINE.S1F` / `VLG_FUJI.S1F`
   - **ISO 640 V-Log 版（`.INI + .S1L` 可编辑配方）**：`SPK_VLOG.INI` + 全部 `V_*.S1L`
3. 机内进入 Lutista+ → `LUT` → **工作模式** 切至 **`胶片模拟`**（建议保持**照片格调联动**开启，选 `[STD]` 版自动切回 ISO 100 标准格调，选 `[VLOG]` 版自动切到 V-Log）。

> **提示**：开启胶片颗粒会增加 24MP JPEG 高频细节与单张文件体积，松下机身会按本轮开机最大 JPG 体积保守重算连拍余量 `r`（重启后恢复），属机身原生机制；若需要更高连拍张数，可在快捷浮窗随时临时关闭颗粒。

---

## 本地重新构建

```bash
python3 -m venv .venv
.venv/bin/pip install numpy scipy colour-science opt-einsum scikit-image numba

# 同时构建 STD + V-Log 两套 33^3 扩展包（含 .S1F 与 .INI+.S1L）
.venv/bin/python build_spektrafilm_packs.py --pull --grid 33

# 仅构建 STD 版
.venv/bin/python build_spektrafilm_packs.py --editions std --grid 33
```

---

## 许可协议与致谢

- 构建脚本采用 **GNU GPL-3.0**（[`LICENSE`](LICENSE)），与上游 **[andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm)** 保持一致。
- 胶片光谱档案及派生数据遵循上游 **CC BY-SA 4.0**（[`SPEKTRAFILM_LICENSE.txt`](SPEKTRAFILM_LICENSE.txt)），原作者 **Andrea Volpato**。
