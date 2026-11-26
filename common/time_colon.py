"""数字之间的冒号上下居中（时间写法 12:30）。

做法（对任何字体通用，参数全部从字体自身实测）：
- 新建 `<colon>.time`：引用原冒号的复合字形，只做纵向平移；
- 平移量 = 数字字身中心 − 冒号中心，在默认位置和每个 gvar 母版位置分别实测，
  写成复合字形部件偏移的 gvar 变化，所以各字重都居中；
- 在 calt 里加一条上下文替换：数字 冒号' 数字 → 冒号.time（默认生效，所有 script/语言）；
  “数字”包括 cmap 里的 0–9 以及它们经单替换（zero、tnum、pnum 等）能变成的字形。

用法：python3 common/time_colon.py in.ttf out.ttf [--colon colon] [--suffix .time]
"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
for _d in ("common", "western", "vf_family"):
    _p = _os.path.join(ROOT, _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)

import argparse
from statistics import median
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.pens.boundsPen import BoundsPen
from fontTools.otlLib import builder as otl


def digit_glyphs(font):
    cmap = font.getBestCmap()
    base = {cmap[c] for c in range(0x30, 0x3A) if c in cmap}
    out = set(base)
    gsub = font["GSUB"].table if "GSUB" in font else None
    if gsub:
        changed = True
        while changed:
            changed = False
            for lk in gsub.LookupList.Lookup:
                for st in lk.SubTable:
                    if lk.LookupType == 7:
                        st = st.ExtSubTable
                    if getattr(st, "mapping", None) is None or st.LookupType != 1:
                        continue
                    for a, b in st.mapping.items():
                        if a in out and b not in out:
                            out.add(b); changed = True
    return sorted(base), sorted(out)


def vbounds(gs, name):
    p = BoundsPen(gs)
    gs[name].draw(p)
    return p.bounds


def shift_at(font, loc, digits, colon):
    gs = font.getGlyphSet(location=loc, normalized=True) if loc else font.getGlyphSet()
    tops, bots = [], []
    for d in digits:
        b = vbounds(gs, d)
        if b:
            bots.append(b[1]); tops.append(b[3])
    dc = (median(bots) + median(tops)) / 2
    cb = vbounds(gs, colon)
    return dc - (cb[1] + cb[3]) / 2


def master_locations(font, glyphs):
    locs = set()
    for g in glyphs:
        for v in font["gvar"].variations.get(g, []):
            locs.add(tuple(sorted((ax, peak) for ax, (lo, peak, hi) in v.axes.items())))
    return [dict(l) for l in sorted(locs)]


def add_to_calt(gsub, lookup_index):
    tagged = False
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag == "calt":
            fr.Feature.LookupListIndex.append(lookup_index)
            fr.Feature.LookupCount = len(fr.Feature.LookupListIndex)
            tagged = True
    fv = getattr(gsub, "FeatureVariations", None)
    if fv:
        for rec in fv.FeatureVariationRecord:
            for sub in rec.FeatureTableSubstitution.SubstitutionRecord:
                if gsub.FeatureList.FeatureRecord[sub.FeatureIndex].FeatureTag == "calt":
                    sub.Feature.LookupListIndex.append(lookup_index)
                    sub.Feature.LookupCount = len(sub.Feature.LookupListIndex)
    if not tagged:
        idx = len(gsub.FeatureList.FeatureRecord)
        fr = ot.FeatureRecord(); fr.FeatureTag = "calt"
        fr.Feature = ot.Feature(); fr.Feature.FeatureParams = None
        fr.Feature.LookupListIndex = [lookup_index]; fr.Feature.LookupCount = 1
        gsub.FeatureList.FeatureRecord.append(fr)
        gsub.FeatureList.FeatureCount = idx + 1
        for sr in gsub.ScriptList.ScriptRecord:
            systems = [sr.Script.DefaultLangSys] + [l.LangSys for l in sr.Script.LangSysRecord]
            for ls in systems:
                if ls is not None:
                    ls.FeatureIndex.append(idx); ls.FeatureCount = len(ls.FeatureIndex)
        # 注意：FeatureRecord 本应按 tag 排序；追加在末尾 HarfBuzz/系统均可用


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--colon", default=None, help="冒号字形名，默认取 cmap U+003A")
    ap.add_argument("--suffix", default=".time")
    a = ap.parse_args()

    font = TTFont(a.inp)
    colon = a.colon or font.getBestCmap()[0x3A]
    new = colon + a.suffix
    base_digits, all_digits = digit_glyphs(font)
    assert new not in font.getGlyphOrder(), f"{new} 已存在"

    dy0 = round(shift_at(font, None, base_digits, colon))
    print(f"默认位置平移 {dy0}")

    # 复合字形：只引用冒号并纵向平移
    g = Glyph(); g.numberOfContours = -1
    c = GlyphComponent(); c.glyphName = colon; c.x = 0; c.y = dy0; c.flags = 0x4  # ROUND_XY_TO_GRID
    g.components = [c]
    order = font.getGlyphOrder() + [new]
    font.setGlyphOrder(order)
    font["glyf"].glyphs[new] = g
    font["glyf"].glyphOrder = order
    font["hmtx"].metrics[new] = font["hmtx"].metrics[colon]
    g.recalcBounds(font["glyf"])
    font["hmtx"].metrics[new] = (font["hmtx"].metrics[colon][0], g.xMin)
    if "vmtx" in font:
        font["vmtx"].metrics[new] = font["vmtx"].metrics[colon]

    # 每个母版位置实测平移量，写成部件偏移的 gvar
    if "gvar" in font:
        vs = []
        for loc in master_locations(font, base_digits + [colon]):
            dy = round(shift_at(font, loc, base_digits, colon))
            print(f"母版 {loc} 平移 {dy}")
            if dy != dy0:
                # 部件 1 个 + 4 个幻点
                coords = [(0, dy - dy0), (0, 0), (0, 0), (0, 0), (0, 0)]
                vs.append(TupleVariation({ax: (min(0, p), p, max(0, p)) for ax, p in loc.items()}, coords))
        # 区域与原母版一致（保持其 start/end）
        src = {}
        for gname in base_digits + [colon]:
            for v in font["gvar"].variations.get(gname, []):
                src[tuple(sorted((ax, pk) for ax, (lo, pk, hi) in v.axes.items()))] = v.axes
        for v in vs:
            key = tuple(sorted((ax, pk) for ax, (lo, pk, hi) in v.axes.items()))
            v.axes = dict(src.get(key, v.axes))
        font["gvar"].variations[new] = vs

    # GDEF 字形类：基础字形
    if "GDEF" in font and font["GDEF"].table.GlyphClassDef:
        font["GDEF"].table.GlyphClassDef.classDefs[new] = 1

    # calt：数字 冒号' 数字 → 冒号.time
    gsub = font["GSUB"].table
    lst = gsub.LookupList.Lookup
    single = otl.buildLookup([otl.buildSingleSubstSubtable({colon: new})])
    lst.append(single); single_idx = len(lst) - 1
    st = ot.ChainContextSubst(); st.Format = 3
    st.BacktrackGlyphCount = 1; st.BacktrackCoverage = [otl.buildCoverage(all_digits, font.getReverseGlyphMap())]
    st.InputGlyphCount = 1; st.InputCoverage = [otl.buildCoverage([colon], font.getReverseGlyphMap())]
    st.LookAheadGlyphCount = 1; st.LookAheadCoverage = [otl.buildCoverage(all_digits, font.getReverseGlyphMap())]
    rec = ot.SubstLookupRecord(); rec.SequenceIndex = 0; rec.LookupListIndex = single_idx
    st.SubstLookupRecord = [rec]; st.SubstCount = 1
    chain = ot.Lookup(); chain.LookupType = 6; chain.LookupFlag = 0
    chain.SubTable = [st]; chain.SubTableCount = 1
    lst.append(chain); gsub.LookupList.LookupCount = len(lst)
    add_to_calt(gsub, len(lst) - 1)

    if "post" in font and font["post"].formatType == 2:
        font["post"].extraNames = []
    font["maxp"].numGlyphs = len(order)
    font.save(a.out)
    print(f"已写入 {a.out}，数字类 {len(all_digits)} 个")


if __name__ == "__main__":
    main()
