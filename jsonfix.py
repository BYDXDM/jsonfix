#!/usr/bin/env python3
"""
jsonfix - 修复损坏的 JSON。
核心基于 json_repair，可修复：缺引号、尾随逗号、截断、单引号、注释、
拼接字符串、缺冒号/逗号、多余的括号等常见 JSON 问题。

用法:
  jsonfix <input.json> [output.json]     # 修复文件（默认输出到 input.fixed.json）
  jsonfix -s "<json字符串>"               # 修复字符串
  jsonfix --pretty                          # 输出时格式化(缩进美化)
  jsonfix --keep-lenient                    # 解析失败时保存错误但保留原文
"""
import sys
import os
import argparse
import json as _jsonmod

def _has_json_repair():
    try:
        import json_repair  # noqa
        return True
    except Exception:
        return False

def _prettify(text, pretty=False, minify=False):
    """对修复后的文本重新格式化, ensure_ascii=False 保证中文可读。
    返回 (格式化后的字符串, 是否成功)。"""
    try:
        obj = _jsonmod.loads(text)
    except Exception:
        return text, False
    kw = {"ensure_ascii": False}
    if minify:
        kw["separators"] = (",", ":")
    else:
        kw["indent"] = 2 if pretty else None
    try:
        return _jsonmod.dumps(obj, **kw), True
    except Exception:
        return text, False

def repair_text(text, engine=None):
    """返回 (修复后文本, 是否成功, 错误信息)"""
    if engine is None:
        engine = "json_repair" if _has_json_repair() else "native"
    error = ""
    if engine == "json_repair":
        from json_repair import repair_json
        out = repair_json(text)
        if out is None:
            return text, False, "json_repair 无法修复"
        # repair_json 可能返回 dict/list 或字符串
        if isinstance(out, (dict, list)):
            out = _jsonmod.dumps(out, ensure_ascii=False, indent=2)
        else:
            out = str(out)
        # 统一重新格式化, 解开 \uXXXX 转义, 保证中文可读
        fmt, _ = _prettify(out, pretty=True)
        return fmt, True, ""
    else:
        # 原生 fallback：仅尝试标准解析，失败则原样返回
        try:
            obj = _jsonmod.loads(text)
            return _jsonmod.dumps(obj, ensure_ascii=False, indent=2), True, ""
        except Exception as e:
            return text, False, "标准解析失败: %s" % e

def main():
    ap = argparse.ArgumentParser(
        prog="jsonfix",
        description="修复损坏的 JSON 文件/字符串",
    )
    ap.add_argument("path", nargs="?", help="输入 JSON 文件路径")
    ap.add_argument("output", nargs="?", help="输出文件(默认 input.fixed.json)")
    ap.add_argument("-s", "--string", help="直接传入 JSON 字符串并修复, 输出到 stdout")
    ap.add_argument("--pretty", action="store_true", help="输出时格式化(缩进美化)")
    ap.add_argument("--keep-lenient", action="store_true",
                    help="解析彻底失败时, 输出仍写入原文(.fixed.json)并记录错误")
    ap.add_argument("--minify", action="store_true", help="输出压缩为一行")
    ap.add_argument("--engine", choices=["auto", "json_repair", "native"],
                    default="auto", help="修复引擎(默认 json_repair 优先)")
    args = ap.parse_args()

    if args.engine == "auto":
        engine = "json_repair" if _has_json_repair() else "native"
    else:
        engine = args.engine

    if args.string is not None:
        out, ok, err = repair_text(args.string, engine)
        if ok:
            if args.minify:
                try:
                    out = _jsonmod.dumps(_jsonmod.loads(out), ensure_ascii=False,
                                         separators=(",", ":"))
                except Exception:
                    pass
            sys.stdout.write(out + "\n")
            sys.exit(0)
        else:
            sys.stderr.write("修复失败: %s\n" % err)
            sys.exit(1)

    if not args.path:
        # 无参数: 从 stdin 读取
        text = sys.stdin.read()
        out, ok, err = repair_text(text, engine)
        if args.pretty or args.minify:
            try:
                obj = _jsonmod.loads(out)
                kw = {"ensure_ascii": False}
                if args.minify:
                    kw["separators"] = (",", ":")
                else:
                    kw["indent"] = 2
                out = _jsonmod.dumps(obj, **kw)
            except Exception:
                pass
        sys.stdout.write(out + "\n")
        sys.exit(0 if ok else 1)

    path = args.path
    if not os.path.isfile(path):
        sys.stderr.write("文件不存在: %s\n" % path)
        sys.exit(2)

    # 尝试多种编码读取
    raw = None
    for enc in ("utf-8", "utf-8-sig", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                raw = f.read()
            break
        except Exception:
            continue
    if raw is None:
        sys.stderr.write("无法读取文件(编码不识别)。可先用 iconv 转成 UTF-8。\n")
        sys.exit(2)

    out, ok, err = repair_text(raw, engine)

    # 根据 --pretty/--minify 重新格式化(默认 pretty)
    fmt, _ = _prettify(out, pretty=args.pretty or (not args.minify),
                       minify=args.minify)
    if fmt != out:
        out = fmt

    output = args.output or (path + ".fixed.json")

    if ok:
        with open(output, "w", encoding="utf-8") as f:
            f.write(out)
        if out.strip() != raw.strip():
            print("✓ 修复成功: %s -> %s" % (path, output))
        else:
            print("✓ JSON 本身有效, 未做改动: %s" % path)
        sys.exit(0)
    else:
        if args.keep_lenient:
            with open(output, "w", encoding="utf-8") as f:
                f.write(raw)
            print("✗ 修复失败: %s (原样保存到 %s)" % (err, output))
            sys.exit(1)
        else:
            sys.stderr.write("✗ 修复失败: %s\n" % err)
            sys.exit(1)

if __name__ == "__main__":
    main()
