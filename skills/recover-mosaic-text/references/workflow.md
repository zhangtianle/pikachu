# 操作与参数

在 Skill 目录执行。Linux 示例采用 Noto Sans CJK 简体字面。其他系统应更换字体路径和字面编号，独立 TTF 常用编号 0。

```bash
python -m pip install 'numpy>=1.24' 'Pillow>=10'
FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
python scripts/demo.py demo --font "$FONT" --face 2
python scripts/mosaic.py grid demo/sample.png
python scripts/mosaic.py rank demo/sample.png demo/glyph.json --font "$FONT" --face 2 --chars 周月用日
python scripts/mosaic.py verify demo/sample.png demo/layout.json --font "$FONT" --face 2
```

示例使用虚构的图书馆约定。生成目录须为空。默认网格为 12 像素，左上角取样。把 `--chars` 去掉可枚举 GB2312 的 6763 个汉字。扩展字、繁体、标点和数字可直接传给 `--chars`。字体缺字时多个字会显示成相同方框，应换字体。

## 为实际截图设定参数

复制生成的 JSON 配置。以下为最小整句示例，各数字都要按图修改。

```json
{
  "grid": [12, 0, 0],
  "sample": "corner",
  "ink": 24,
  "paper": 255,
  "rows": [
    {"box":[12,0,444,72], "x":21, "baseline":54, "size":46, "step":52},
    {"box":[12,72,444,144], "x":21, "baseline":126, "size":46, "step":52}
  ],
  "skip": [],
  "reveal": [[18,40,67,60]],
  "reveal_weight": 0.5,
  "candidates": {
    "读法甲": ["周六下午去图书馆","记得带上借阅证"],
    "读法乙": ["周日下午去图书馆","记得带上借阅证"]
  }
}
```

- 全部坐标从原图左上角的零开始，矩形用左、上、右、下，右下界不含。按 EXIF 方向读入，透明处铺白。仅处理灰度。
- `grid` 依次为正方形边长、横向相位、纵向相位。网格边界满足坐标除以边长的余数等于相位。`grid` 子命令按连续边缘估计，默认对比度 16、最短长度 8、周期 4 至 80。用 `--contrast`、`--length`、`--limit` 调整。查看 `off_grid_peaks` 时注意它相对各轴首选峰计算。
- `sample` 支持左上角 `corner`、中心 `center`、块平均 `mean` 或格内偏移 `[dx,dy]`。分别检验可解释的模型。矩形块、旋转、缩放后不规则网格应分区另行建模。
- `box` 决定纳入哪些完整网格，允许扩到格边界。各行不要重叠。`x` 是首字起点，`baseline` 是字体基线，`size` 是像素字号。`step` 是相邻字起点间距，省略时按字体自然宽度排版。也可用 `positions` 数组指定每个字符的绝对横坐标。
- `skip` 忽略污染区域。`reveal` 标记真实可见笔画及其周围的背景，避免包含相邻字或色块。重叠时忽略优先。剩余面积至少一半的格子用灰度中位数，每格只计一次。`ink` 和 `paper` 为前景和背景的灰度值，支持反色。
- `rank` 只保留一个字位的一行配置，去掉 `candidates` 和其他字的露出区域。整句 `verify` 每个候选每行一个字符串。脚本只比较给定读法，无法自动生成任意原文。

## 读分数

默认在横纵各 ±1 像素内搜索共同偏移，`--shift 0` 可固定。按拟合格子的平均绝对误差与露出区域的平均绝对误差加权排序。仅有一种证据时权重归一。灰度归一化到 0 至 1，误差越小越吻合。

至少有 15 格时，固定随机种子 42，留出约三分之一的格子。拟合位移用其余格子和露出区域。比较 `fit_mae`、`check_mae`、`check_corr` 和 `tied_best`。`full_corr` 包含拟合格。数据不足或灰度恒定时相关系数为空。反复参考留出结果调参后，须换独立区域再验证。

## 一次公开报道核对的经验

曾遇到三行中文，连续竖边都落在 20 像素网格上，第二行右端却留有少量笔画。单靠色块难以区分“皮”和“发”。把露出的字脚单独评分，再检查相邻地名、职务和跨行人名，才找到可核验的公开报道。最终对照了其余两行及日期。这个例子说明应优先利用有区分力的区域，不能把历史案例的字号、词句和取样方式当作下一张图的默认答案。
