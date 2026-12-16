# 皮卡丘 · Pikachu

中文 Agent Skills 合集。每个目录都能单独使用，附带可运行的示例和可核对的结果。

## 技能目录

| Skill | 适合的任务 | 入口 |
| --- | --- | --- |
| 马赛克文字还原与核验 | 测量中文截图的网格、比较残留笔画、验证整句与跨行人名 | [使用说明](skills/recover-mosaic-text/SKILL.md) · [参数手册](skills/recover-mosaic-text/references/workflow.md) |

## 第一次使用

把 [recover-mosaic-text](skills/recover-mosaic-text) 整个目录放入支持 `SKILL.md` 的客户端技能目录，保留其中的脚本和参考资料。也可直接在仓库根目录使用命令行。

> 用 $recover-mosaic-text 检查这张截图。我可能来回涂了几遍。请先判断网格是否错位，再按原图换行核对候选句。不确定的字保留空位。

### 离线演示

需要 Python 3.10 或更高版本，以及一款中文字体。以下命令使用 Linux 的 Noto Sans CJK SC，其他平台请修改路径和字面编号。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export CJK_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
export CJK_FACE=2
S=skills/recover-mosaic-text/scripts
python "$S/demo.py" demo --font "$CJK_FONT" --face "$CJK_FACE"
python "$S/mosaic.py" grid demo/sample.png
python "$S/mosaic.py" rank demo/sample.png demo/glyph.json --font "$CJK_FONT" --face "$CJK_FACE" --chars 周用月日
python "$S/mosaic.py" verify demo/sample.png demo/layout.json --font "$CJK_FONT" --face "$CJK_FACE"
python -m unittest discover -s tests -v
```

演示会在空目录中生成一张合成图和两份配置。预期网格为 `[12, 0, 0]`，首字为“周”，整句候选中“周六”在前。用其他字体时细节可能不同。

### 如何看结果

- **网格**　分区比较边界位置，区分重复涂抹、露出的笔画和周期约数。网格相同的重复涂抹可能不留下额外线索。
- **单字**　把实测色块和真正露出的笔画分开计分。默认可比较 6763 个汉字，也可限定候选集。
- **整句**　锁定换行与字体，比较竞争读法。优先检查留出样本上的差异。相关性不代表原文正确率。

脚本仅在本地运行，无需 API 密钥。请只使用有权处理的图片。不要将私人截图、识别出的隐私或本地配置提交到公开仓库。彻底覆盖或信息不足时，可能有多个同样合理的读法。

## 扩展合集

在 `skills/<英文短名>/` 下放置 `SKILL.md`，按需补充 `scripts/`、`references/` 和 `agents/openai.yaml`。新增一个能复现的示例和相应测试，并更新目录。示例只使用合成或获准公开的材料。
