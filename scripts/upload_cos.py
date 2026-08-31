#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把本地 PDF 上传到腾讯云 COS（ima 知识库入库流程的第 3 步）。

用法:
    python upload_cos.py --file <local.pdf> --cred <cred.json>
    # 或从 stdin 传入凭据 JSON
    cat cred.json | python upload_cos.py --file <local.pdf> --cred -

cred.json 就是 mcp__ima-mcp__create_media 的完整返回值（原样存成 JSON 即可）。
脚本会递归探测其中的 region / bucket / key / 临时密钥字段，不依赖固定层级。

依赖: pip install cos-python-sdk-v5
"""

import argparse
import json
import pathlib
import re
import sys


def walk(obj):
    """递归产出 (key, value) 对，key 已小写并去掉下划线/连字符。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            nk = re.sub(r"[_\-]", "", str(k)).lower()
            yield nk, v
            yield from walk(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from walk(item)


def pick(cred, candidates, exclude=()):
    """按候选 key 名（忽略大小写与分隔符）在凭据里递归找第一个非空值。"""
    for k, v in walk(cred):
        if not isinstance(v, (str, int, float)):
            continue
        s = str(v).strip()
        if not s:
            continue
        if any(x in k for x in exclude):
            continue
        for c in candidates:
            if k == c or k.endswith(c):
                return s
    return None


def main():
    ap = argparse.ArgumentParser(description="上传文件到腾讯云 COS")
    ap.add_argument("--file", required=True, help="本地文件路径")
    ap.add_argument("--cred", required=True,
                    help="create_media 返回值的 JSON 文件路径，'-' 表示从 stdin 读取")
    args = ap.parse_args()

    local = pathlib.Path(args.file)
    if not local.exists():
        sys.exit(f"找不到文件: {local}")

    raw = sys.stdin.read() if args.cred == "-" else pathlib.Path(args.cred).read_text(encoding="utf-8")
    try:
        cred = json.loads(raw)
    except json.JSONDecodeError as e:
        sys.exit(f"凭据 JSON 解析失败: {e}")

    region = pick(cred, ["region", "cosregion"])
    bucket = pick(cred, ["bucket", "cosbucket"])
    key = pick(cred, ["key", "coskey", "object", "objectkey", "filekey", "filepath"],
               exclude=["secret", "token", "signature"])
    secret_id = pick(cred, ["secretid", "tmpsecretid", "accesskeyid"])
    secret_key = pick(cred, ["secretkey", "tmpsecretkey", "accesskeysecret"])
    token = pick(cred, ["token", "sessiontoken"], exclude=["requestid", "clienttoken"])
    appid = pick(cred, ["appid"])

    missing = [n for n, v in
               (("region", region), ("bucket", bucket), ("key", key),
                ("secretId", secret_id), ("secretKey", secret_key)) if not v]
    if missing:
        sys.exit(f"凭据缺少字段: {missing}\n原始返回:\n{json.dumps(cred, ensure_ascii=False, indent=2)[:2000]}")

    # bucket 规范化: 可能是 "name-125xxxx"、纯 name，或完整域名
    if "cos." in bucket or ".myqcloud.com" in bucket:
        bucket = re.sub(r"\.cos\..*$", "", bucket)
        bucket = re.sub(r"\.myqcloud\.com.*$", "", bucket)
    elif appid and not re.search(r"-\d{6,}$", bucket):
        bucket = f"{bucket}-{appid}"

    key = key.lstrip("/") or local.name

    print(f"→ region={region} bucket={bucket} key={key} size={local.stat().st_size}")

    try:
        from qcloud_cos import CosConfig, CosS3Client
    except ImportError:
        sys.exit("缺少依赖，请先安装: pip install cos-python-sdk-v5")

    config = CosConfig(Region=region, SecretId=secret_id, SecretKey=secret_key,
                       Token=token or "", Scheme="https")
    client = CosS3Client(config)

    # 大文件走分块，PDF 一般单块即可
    size_mb = local.stat().st_size / 1024 / 1024
    if size_mb > 20:
        import qcloud_cos
        part_size = 10
        parts = []
        offset = 0
        part_number = 1
        with open(local, "rb") as fp:
            upload_id = client.create_multipart_upload(
                Bucket=bucket, Key=key)["UploadId"]
            while True:
                chunk = fp.read(part_size * 1024 * 1024)
                if not chunk:
                    break
                etag = client.upload_part(Bucket=bucket, Key=key, Body=chunk,
                                          PartNumber=part_number,
                                          UploadId=upload_id)["ETag"]
                parts.append({"ETag": etag, "PartNumber": part_number})
                part_number += 1
                offset += len(chunk)
                print(f"  已上传 {offset/1024/1024:.1f} MB")
        client.complete_multipart_upload(
            Bucket=bucket, Key=key, UploadId=upload_id,
            MultipartUpload={"Part": parts})
    else:
        client.upload_file(
            Bucket=bucket, Key=key, LocalFilePath=str(local),
            PartSize=10, MAXThread=5, EnableMD5=False,
        )

    print(f"上传完成: {local.name} ({local.stat().st_size} bytes) → cos://{bucket}/{key}")


if __name__ == "__main__":
    main()
