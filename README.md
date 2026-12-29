# Lutista+ SpektraFilm Expansion Pack (`s1-mod-lutista-film-pack`)

为 **Panasonic Lumix DC-S1 V2.40 + Lutista+ (`LUT.S1P`)** 打造的物理胶片模拟扩展包构建仓库，上游色彩与乳剂物理模型直接拉取自 **[andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm)**。

每支胶片同时包含：
1. **真实光谱 33³ 3D-LUT**（基于 `spektrafilm` 的 `lumix_realtime_vlog` 管线，Panasonic V-Log 输入 → sRGB/Rec.709 输出，自动联动机内 V-Log 照片格调）；
2. **真实物理测量的 9 点颗粒亮度分布曲线 `grain_luma[9]`**（直接运行 `spektrafilm` 的 3 子层 Poisson-Binomial 乳剂模型 + 相纸印放曲线，在 `Y ∈ {0, 32, 64, 96, 128, 160, 192, 224, 255}` 实测每支胶片独特的暗部/中灰/高光颗粒分布）；
3. **分胶片标定的光学辉光 / 电影光晕参数**（如 Vision3 500T / 200T 经典电影红橙光晕、Portra / Gold 柔光氛围、Velvia / Provia 反转片清澈暗部）。

同时导出 **两种格式**（均兼容 `LUT.S1P` 的「胶片模拟」模式）：
- **单文件二进制扩展包（`out/s1f/*.S1F`）**：单文件即插即用（内含 9³ AVIO 实时监看表 + 33³ 直出表 + 辉光 + 9 点颗粒曲线，CRC32 校验）；
- **开放文本配方（`out/ini/SPEKTRA.INI` + 同目录 `*.S1L`）**：可直接用记事本微调每支胶片的辉光、颗粒与强度。

---

## 收录胶片清单（15 支）

| 分包文件 | 胶片名称 | 上游光谱档案 (`spektrafilm`) | 配套印放相纸 | 默认光学风格 |
| :--- | :--- | :--- | :--- | :--- |
| `SPK_KODK.S1F` | `Portra 160` | `kodak_portra_160` | `kodak_portra_endura` | 细腻负片颗粒 |
| `SPK_KODK.S1F` | `Portra 400` | `kodak_portra_400` | `kodak_portra_endura` | 柔和黑柔 + 中等负片颗粒 |
| `SPK_KODK.S1F` | `Portra 800` | `kodak_portra_800` | `kodak_portra_endura` | 轻微光晕 + 偏粗负片颗粒 |
| `SPK_KODK.S1F` | `Portra 800 +2` | `kodak_portra_800_push2` | `kodak_portra_endura` | 电影光晕 + 迫冲粗犷颗粒 |
| `SPK_KODK.S1F` | `Kodak Gold 200` | `kodak_gold_200` | `kodak_endura_premier` | 暖调黑柔 + 经典消费负片颗粒 |
| `SPK_KODK.S1F` | `Kodak Ektar 100` | `kodak_ektar_100` | `kodak_ultra_endura` | 超细颗粒 |
| `SPK_CINE.S1F` | `Vision3 50D 2383` | `kodak_vision3_50d` | `kodak_2383` | 轻微光晕 + 细腻电影颗粒 |
| `SPK_CINE.S1F` | `Vision3 250D 2383` | `kodak_vision3_250d` | `kodak_2383` | 电影光晕 + 中等电影颗粒 |
| `SPK_CINE.S1F` | `Vision3 200T 2383` | `kodak_vision3_200t` | `kodak_2383` | 灯光片电影光晕 + 中等颗粒 |
| `SPK_CINE.S1F` | `Vision3 500T 2383` | `kodak_vision3_500t` | `kodak_2383` | 标志性 500T 黑柔+光晕 + 粗犷颗粒 |
| `SPK_FUJI.S1F` | `Fuji Pro 400H` | `fujifilm_pro_400h` | `fujifilm_crystal_archive_typeii` | 柔和黑柔 + 中等颗粒 |
| `SPK_FUJI.S1F` | `Fuji C200` | `fujifilm_c200` | `fujifilm_crystal_archive_typeii` | 轻微黑柔 + 中等颗粒 |
| `SPK_FUJI.S1F` | `Fuji Velvia 100` | `fujifilm_velvia_100` | *(反转片直扫)* | 极细反转片暗部颗粒 |
| `SPK_FUJI.S1F` | `Fuji Provia 100F` | `fujifilm_provia_100f` | *(反转片直扫)* | 细腻反转片暗部颗粒 |
| `SPK_FUJI.S1F` | `Kodak Ektachrome 100` | `kodak_ektachrome_100` | *(反转片直扫)* | 细腻反转片暗部颗粒 |

> 另同时生成全合集单文件 **`SPEKTRA.S1F`**（15 支合一，约 2.2 MiB）。

---

## 相机装卡使用步骤

1. 在存储卡的 `LUTISTA\` 下新建 `FILM\` 目录（即 `A:\LUTISTA\FILM\` 或 `B:\LUTISTA\FILM\`）。
2. 二选一拷入（不要同时放全合集与分包，以免重复出现）：
   - **极简单文件**：拷入 `out/s1f/SPEKTRA.S1F`（或按需拷入 `SPK_KODK.S1F` / `SPK_CINE.S1F` / `SPK_FUJI.S1F`）；
   - **可编辑配方**：将 `out/ini/` 内的 `SPEKTRA.INI` 与全部 `*.S1L` 拷入 `LUTISTA\FILM\`。
3. 开机进入 Lutista+ → `LUT` → **工作模式** 切至 **`胶片模拟`** → 选择任意胶片，即可同时享受 V-Log 格调自动联动、AVIO 硬件实时监看，以及直出 `辉光/光晕 → 3D-LUT → 9点物理颗粒`；还可在菜单或快捷浮窗中随时微调强度、辉光与颗粒。

---

## 本地拉取上游并重新构建

```bash
python3 -m venv .venv
.venv/bin/pip install numpy scipy colour-science opt-einsum scikit-image numba

# 拉取/更新 andreavolpato/spektrafilm 并构建全部 15 支 33^3 胶片扩展包（同时导出 .S1F 与 .INI+.S1L）
.venv/bin/python build_spektrafilm_packs.py --pull --grid 33

# 若追求更小体积（~350 KiB 全合集），可指定 --grid 17
.venv/bin/python build_spektrafilm_packs.py --grid 17
```

---

## 许可协议与致谢

- 本仓库构建脚本采用 **GNU GPL-3.0** 协议（见 [`LICENSE`](LICENSE)），与上游 **[andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm)** 保持一致。
- 胶片光谱档案及由此派生的 `.S1F` / `.S1L` / `.cube` 色彩与颗粒数据依据上游 **CC BY-SA 4.0** 协议分发（见 [`SPEKTRAFILM_LICENSE.txt`](SPEKTRAFILM_LICENSE.txt)），原作者为 **Andrea Volpato**，本仓库对其进行 Panasonic Lumix DC-S1 Lutista+ 嵌入式定点数格式转换与 9 点亮度颗粒曲线抽取。
