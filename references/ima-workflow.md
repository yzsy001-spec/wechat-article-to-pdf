# PDF 存入 ima 知识库

四步走。需要 `ima 知识库` MCP 连接器已连接。

## 1. 确定目标知识库

```
mcp__ima-mcp__get_addable_knowledge_base_list   (limit: 20)
```

- 只有一个 → 直接用
- 多个 → 用 AskUserQuestion 让用户选，别自作主张
- 记录下 `knowledge_base_id`，后面两步都要用

## 2. 换取上传凭据

```
mcp__ima-mcp__create_media
  knowledge_base_id: <上一步的 id>
  file_name:         输出文件名.pdf          # 含扩展名，与最终 PDF 同名
  file_size:         <PDF 字节数，字符串>     # 用 ls -la 或 os.path.getsize 取
  content_type:      application/pdf
  file_ext:          pdf
```

返回里有两样东西要留着：

- `media_id` —— 第 4 步用
- 上传凭据（COS 临时密钥：`region` / `bucket` / `key` / `tmpSecretId` / `tmpSecretKey` / `token`） —— 第 3 步用

把**完整返回值原样存成 `cred.json`**，不要手工挑字段，`upload_cos.py` 会自己探测：

```python
# 用 python 把返回值写盘；若已经拿到返回内容，直接 Write 成 JSON 文件即可
```

## 3. 上传到 COS

```bash
"C:/Users/liebe/.workbuddy/binaries/python/envs/default/Scripts/python.exe" \
  "C:/Users/liebe/.workbuddy/skills/wechat-article-to-pdf/scripts/upload_cos.py" \
  --file "输出文件名.pdf" --cred cred.json
```

脚本会打印 `region / bucket / key / size` 再上传，便于核对。大文件（>20MB）自动走分块上传。

若报「凭据缺少字段」，把 `create_media` 的原始返回贴出来看一眼实际字段名，必要时给 `pick()` 补候选名。

## 4. 提交入库

```
mcp__ima-mcp__add_knowledge
  knowledge_base_id: <知识库 id>
  media_id:          <第 2 步的 media_id>
```

返回成功即入库完成。ima 侧会异步解析正文，通常几十秒后可被检索。

## 注意事项

- **`file_size` 必须与实际字节数一致**，否则第 4 步会校验失败。改过 PDF 就重新取一次。
- `media_id` 里通常已编码了知识库信息，第 4 步的 `knowledge_base_id` 要与第 2 步一致。
- 上传用的临时密钥有时效，三步之间别拖太久。
- 入库失败的常见原因：size 不匹配、media_id 用错、知识库 id 不一致。
