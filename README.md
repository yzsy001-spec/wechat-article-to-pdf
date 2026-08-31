# 公众号文章转PDF（wechat-article-to-pdf）

把微信公众号文章（mp.weixin.qq.com）一键抓取、排版成精美中文 PDF 的 Agent 技能，可选直接存入 ima 知识库。适用于 WorkBuddy 及兼容 Agent Skills 规范的环境。

## 特性

- **A4 精美排版**：黑底白字分节带、灰底蓝边模板块、黄底提示框、蓝色小标签、自动分页与页码页眉
- **中文开箱即用**：使用 PyMuPDF 内置 `china-s` 字体，无需安装任何外部字体
- **离线渲染**：不依赖浏览器无头打印（避免 Chrome/Edge 被占用导致静默失败），PyMuPDF 直接生成
- **ima 知识库集成**：四步流程（create_media → COS 上传 → add_knowledge），凭据字段递归探测
- **失败即停**：内容缺失直接报错，拒绝交付残次品

## 安装

把本仓库整个目录复制到 Agent 的用户级技能目录：

```bash
# WorkBuddy 用户级技能目录（Windows 示例）
cp -r wechat-article-to-pdf ~/.workbuddy/skills/
```

安装 Python 依赖：

```bash
pip install pymupdf            # 必需：PDF 渲染
pip install cos-python-sdk-v5  # 可选：仅存入 ima 知识库时需要
```

## 使用

对 Agent 说：

> 把这条公众号链接转成 PDF：https://mp.weixin.qq.com/s/xxxx
> 把这篇文章转 PDF 并存到我的 ima

Agent 会按 `SKILL.md` 的六步流程执行：抓取正文 → 标记化 → 渲染 PDF → 校验 → 交付（→ 可选入库 ima）。

也可以手动调用渲染脚本：

```bash
python3 scripts/build_pdf.py content.txt 输出.pdf --title "标题" --org "公众号名" --header "页眉文字"
```

`content.txt` 的标记语法见 [references/content-markup.md](references/content-markup.md)。

## 目录结构

```
├── SKILL.md                     # 技能定义：六步工作流、样式表、故障排查
├── scripts/
│   ├── build_pdf.py             # 标记文本 → A4 中文排版 PDF
│   └── upload_cos.py            # PDF → 腾讯云 COS（ima 入库第 3 步）
└── references/
    ├── content-markup.md        # content.txt 标记语法速查
    └── ima-workflow.md          # ima 知识库入库四步流程
```

## License

MIT
