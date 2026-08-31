#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把结构化标记文本渲染成中文排版 PDF（A4）。

用法:
    python build_pdf.py <content.txt> <output.pdf> [--header "页眉文字"]
                        [--margin 52] [--size a4] [--fontsize 10]

输入文件语法见 ../references/content-markup.md
依赖: pymupdf (>= 1.24)
中文字体使用 PyMuPDF 内置 "china-s"，无需外部字体文件。
"""

import argparse
import html
import os
import pathlib
import shutil
import sys
import tempfile

try:
    import pymupdf
except ImportError:
    sys.exit("缺少依赖，请先安装: pip install pymupdf")


# ---------------------------------------------------------------- 标记解析

def esc(t):
    """转义 HTML，但保留 <b> 标签用于加粗。"""
    t = t.replace("<b>", "\x01").replace("</b>", "\x02")
    t = html.escape(t, quote=False)
    return t.replace("\x01", "<b>").replace("\x02", "</b>")


def esc_raw(t):
    return html.escape(t, quote=False)


def parse(src):
    """把标记文本行列表转成 HTML 片段。"""
    body = []
    i = 0
    while i < len(src):
        line = src[i]
        if not line.strip():
            i += 1
            continue
        if not line.startswith("@@"):
            i += 1
            continue
        tag, _, text = line.partition(" ")
        tag = tag[2:]

        if tag == "H1":
            body.append(f'<h1>{esc(text)}</h1>')
        elif tag == "META":
            body.append(f'<p class="meta">{esc(text)}</p>')
        elif tag == "SEC":
            body.append(f'<div class="band">{esc(text)}</div>')
        elif tag == "H2":
            body.append(f'<h2>{esc(text)}</h2>')
        elif tag == "H3":
            body.append(f'<h3>{esc(text)}</h3>')
        elif tag in ("H4", "H5"):
            body.append(f'<h4>{esc(text)}</h4>')
        elif tag == "LABEL":
            body.append(f'<div class="label">{esc(text)}</div>')
        elif tag == "P":
            body.append(f'<p>{esc(text)}</p>')
        elif tag == "NOTE":
            body.append(f'<div class="note">{esc(text)}</div>')
        elif tag == "LI":
            items = []
            while i < len(src) and src[i].startswith("@@LI"):
                items.append(src[i][5:])
                i += 1
            lis = "".join(f"<li>{esc(x)}</li>" for x in items)
            body.append(f"<ul>{lis}</ul>")
            continue
        elif tag == "PRE":
            # 模板块: 首行来自 @@PRE，后续连续的 @@PRE 行同属一块。
            # 关键: 遇到空行时向后看 —— 若空行之后仍是非 "@@" 起首的行或
            # 新的 @@PRE 行，则空行属于块内分隔，不能据此判定块结束。
            # （见过的 bug: 简单"见空行即断块"会只保留模板第一行）
            buf = [text]
            i += 1
            while i < len(src):
                ln = src[i]
                if ln.startswith("@@PRE"):
                    buf.append(ln[5:].lstrip())
                    i += 1
                    continue
                if ln.strip() == "":
                    j = i
                    while j < len(src) and src[j].strip() == "":
                        j += 1
                    if j < len(src) and not src[j].startswith("@@"):
                        buf.append("")
                        i = j
                        continue
                    break
                if ln.startswith("@@"):
                    break
                buf.append(ln)
                i += 1
            while buf and buf[-1].strip() == "":
                buf.pop()
            inner = "".join(
                '<p class="t">' + (esc_raw(b) if b.strip() else "&nbsp;") + "</p>"
                for b in buf
            )
            body.append(f'<div class="tpl">{inner}</div>')
            continue
        elif tag == "END":
            body.append('<p class="end">END OF GUIDE</p>')
        i += 1

    return "\n".join(body)


# ---------------------------------------------------------------- 样式

def build_css(base_size=10.0):
    return f"""
body {{ font-family: "china-s", sans-serif; font-size: {base_size}pt;
       line-height: 1.7; color: #1c1f24; text-align: justify; margin: 0; }}
h1 {{ font-size: 19pt; line-height: 1.35; color: #101418; margin: 0 0 6pt 0; }}
p.meta {{ font-size: 8.5pt; color: #6b7280; margin: 0 0 10pt 0;
         border-bottom: 1.5pt solid #101418; padding-bottom: 8pt; }}
div.band {{ background: #101418; color: #ffffff; font-size: 8.5pt;
           padding: 4pt 9pt; margin: 20pt 0 2pt 0; }}
h2 {{ font-size: 15pt; line-height: 1.4; color: #101418; margin: 8pt 0 8pt 0;
     border-bottom: 0.8pt solid #d8dce1; padding-bottom: 5pt; }}
h3 {{ font-size: 12pt; color: #14364b; margin: 16pt 0 7pt 0;
     border-left: 3.5pt solid #2f6f9f; padding-left: 8pt; }}
h4 {{ font-size: 10.6pt; color: #1f2937; margin: 12pt 0 5pt 0; }}
p {{ margin: 0 0 7pt 0; }}
div.label {{ color: #2f6f9f; font-size: 8.2pt; background: #eef5fa;
            padding: 2pt 7pt; margin: 11pt 0 5pt 0; }}
div.tpl {{ background: #f5f7f9; border-left: 3pt solid #2f6f9f;
          padding: 7pt 10pt; margin: 0 0 10pt 0; }}
p.t {{ font-family: "china-s", monospace; font-size: 9pt; line-height: 1.62;
      margin: 0 0 2pt 0; color: #22303c; }}
div.note {{ background: #fff8ec; border-left: 3pt solid #d99a2b; color: #5c4715;
           font-size: 9.2pt; padding: 6pt 9pt; margin: 0 0 9pt 0; }}
ul {{ margin: 0 0 10pt 0; padding-left: 14pt; }}
li {{ margin: 0 0 4pt 0; font-size: 9.6pt; }}
p.end {{ text-align: center; color: #9aa3ad; font-size: 8.5pt;
        margin: 22pt 0 0 0; border-top: 0.8pt solid #e3e7eb; padding-top: 10pt; }}
"""


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="结构化标记文本 → 中文排版 PDF")
    ap.add_argument("content", help="输入标记文本文件 (.txt, UTF-8)")
    ap.add_argument("output", help="输出 PDF 路径")
    ap.add_argument("--header", default="", help="页眉文字（印在每页左下角）")
    ap.add_argument("--margin", type=float, default=52.0, help="页边距(pt)，默认 52")
    ap.add_argument("--size", default="a4", help="纸张尺寸，默认 a4")
    ap.add_argument("--fontsize", type=float, default=10.0, help="正文字号(pt)，默认 10")
    args = ap.parse_args()

    src_path = pathlib.Path(args.content)
    if not src_path.exists():
        sys.exit(f"找不到输入文件: {src_path}")

    src = src_path.read_text(encoding="utf-8").splitlines()
    content = parse(src)
    if not content.strip():
        sys.exit("解析结果为空 —— 请检查 content.txt 是否使用了 @@ 标记")

    CSS = build_css(args.fontsize)
    HTML = f"<body>{content}</body>"

    out_pdf = pathlib.Path(args.output)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    # 中间文件放进系统临时目录：某些沙箱环境会拦截 Path.unlink()，
    # 放在临时目录里既能避免污染输出目录，也无需主动删除。
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="w2p_"))
    stage1 = tmp_dir / "stage1.pdf"
    stage2 = tmp_dir / "stage2.pdf"

    # 第一遍: Story 流式排版，自动分页
    story = pymupdf.Story(html=HTML, user_css=CSS)
    writer = pymupdf.DocumentWriter(str(stage1))
    mediabox = pymupdf.paper_rect(args.size)
    pageno = 0
    more = True
    while more:
        page = writer.begin_page(mediabox)
        rect = mediabox + (args.margin, args.margin, -args.margin, -args.margin - 14)
        more, _ = story.place(rect)
        story.draw(page)
        pageno += 1
        writer.end_page()
    writer.close()

    # 第二遍: 补页眉页码后压缩输出
    doc = pymupdf.open(str(stage1))
    for idx, page in enumerate(doc, start=1):
        w, h = page.rect.width, page.rect.height
        page.insert_text(
            pymupdf.Point(w / 2 - 4, h - 34), f"{idx}",
            fontname="helv", fontsize=8.5, color=(0.55, 0.57, 0.61),
        )
        if args.header:
            page.insert_text(
                pymupdf.Point(args.margin, h - 34), args.header,
                fontname="china-s", fontsize=8.5, color=(0.70, 0.72, 0.75),
            )
    doc.save(str(stage2), garbage=3, deflate=True)
    doc.close()

    os.replace(str(stage2), str(out_pdf))
    # 清理临时目录，失败也无所谓（系统会回收）
    try:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception:
        pass
    print(f"PDF OK: {out_pdf} | {out_pdf.stat().st_size} bytes | {pageno} pages")


if __name__ == "__main__":
    main()
