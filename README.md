# cjk-font-fill — CJK 字体补字工具

给字形不全的 CJK 字体补字，让补进来的字尽量看不出是补的。所有处理都从字体自身几何（字面框、
x 高、笔画粗细、附标框）或参考字体实测得出，换字体只需写一份新配置。

## 目录

| 目录 | 内容 |
|---|---|
| `vf_family/` | **第一部分：同系可变字体补入**。按来源顺序逐级补字合成单个 VF（avar 校正、字面自动对齐、引号 calt、IVS 保留、emoji 码位去除、UCS 重複漢字 remap/alias）。`configs/` 放各字体的配置。 |
| `western/` | 扩展拉丁 / IPA / 希腊（多调）/ 西里尔：借形、拼合、几何生成，缺的从外部可变字体和谐化补入；越南语与希腊附标定位；随字重变化的 kerning 与带角字母防撞。 |
| `common/` | 各部分共用：Unicode 数据（`data/`）、未编码字形比对（含兼容表意字）、UCS 重複漢字判定、删未用字形。 |

后续部分（不同设计字库的多层补字、几何调整等）各自新开目录，复用 `common/` 和 `western/`。

## 流程（第一部分）

```sh
pip install fonttools uharfbuzz freetype-py numpy pillow opentype-sanitizer
python3 vf_family/cjk_merge.py vf_family/configs/xianghe_jp.json        # 合成
python3 common/find_unencoded.py cfg.json merged.ttf refdir outdir        # 未编码字形候选（人工确认后写 encode_map）
python3 common/find_compat.py    cfg.json merged.ttf refdir outdir        # 兼容表意字候选
python3 common/fix_duplicates.py cfg.json refdir out.json merged.ttf      # UCS 重複漢字（remap 人工确认，alias 自动）
python3 western/build_western.py stage1.ttf out.ttf NotoSans-VF.ttf report.json
python3 common/prune_unused.py out.ttf pruned.ttf                         # 只删用不到的字形，未编码但被 GSUB/IVS/部件引用的保留
python3 common/time_colon.py pruned.ttf final.ttf                         # 时间写法：数字间冒号上下居中（calt，各字重实测）
```

配置里的字体路径相对于运行时的当前目录。

## 配置（`rules`）

`never_from` · `skip_narrow_han` · `force` · `range_order` · `remap` · `alias` · `drop_emoji`；
每个 `layers[]` 可加 `"fit": "auto"`。另有 `encode_map`、`ivs`、`quotes`、`names`、`out`。

## 数据

`common/data/`：UnicodeData 17.0、emoji-data 17.0（unicodetools）、Adobe-Japan1 IVS、
cjkvi duplicate-chars、`ucs-duplicates.tsv`（cjkvi + Unihan kZVariant/kSpoofingVariant，取自 mojidata 的 Unicode 18 草案 Unihan）。
参考字形字体不随仓库提供：`npm pack fontpkg-jigmo @free-fonts/plangothic`（Plangothic 为 woff2 分片，需转 TTF）。

## 交付前检查

OTS 通过；HarfBuzz 检查引号 calt、IVS、几个字重下的 kerning；用 Pillow RAQM 在 100/400/1000 出样张，
重点看补字层汉字大小、越南语（phở người Ước Đường ấ ầ ẩ）、希腊多调、外来字母间距。
