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

def _scan_dir(args):
    """递归扫描目录下的 .json 文件, 修复损坏的。返回退出码。"""
    import fnmatch
    root = args.path
    match_pat = args.match
    engine = ("json_repair" if _has_json_repair() else "native") \
        if args.engine == "auto" else args.engine

    # 收集候选 json 文件
    candidates = []
    for dirpath, dirnames, filenames in os.walk(root):
        # 跳过重型/无关目录
        dirnames[:] = [d for d in dirnames
                       if d not in ("node_modules", ".git", "build", "dist",
                                    "__pycache__", ".venv", "venv", "target",
                                    ".next", "dist-newstyle")]
        # 只在 depth 足够时跳过 node_modules(已在上面处理)
        for fn in filenames:
            if not fnmatch.fnmatch(fn, match_pat):
                continue
            if fn.endswith(".bak") or fn.endswith(".fixed.json") or fn.endswith(".orig"):
                continue
            candidates.append(os.path.join(dirpath, fn))

    total = len(candidates)
    valid = broken = fixed = failed = 0
    print("=" * 60)
    print("jsonfix 扫描模式: %s" % os.path.abspath(root))
    print("匹配 %s, 共 %d 个文件" % (match_pat, total))
    print("=" * 60)

    for f in candidates:
        # 读文件
        raw = None
        for enc in ("utf-8", "utf-8-sig", "gbk", "latin-1"):
            try:
                with open(f, "r", encoding=enc) as fh:
                    raw = fh.read()
                break
            except Exception:
                continue
        if raw is None:
            print("  ⚠ 跳过(编码不识别): %s" % f)
            continue
        # 用标准解析判断是否损坏
        is_broken = True
        try:
            _jsonmod.loads(raw)
            is_broken = False
        except Exception:
            is_broken = True
        if not is_broken:
            valid += 1
            continue

        broken += 1
        # 修复
        out, ok, err = repair_text(raw, engine)
        if ok:
            # 备份原文件
            if not args.skip_backup:
                bak = f + ".bak"
                try:
                    if not os.path.exists(bak):
                        with open(bak, "w", encoding="utf-8") as fh:
                            fh.write(raw)
                except Exception:
                    pass
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(out)
            fixed += 1
            print("  ✓ 修复: %s" % f)
        else:
            failed += 1
            print("  ✗ 无法修复: %s (%s)" % (f, err))

    print("-" * 60)
    print("完成: 共 %d 文件 | 有效 %d | 损坏 %d | 已修复 %d | 失败 %d"
          % (total, valid, broken - fixed, fixed, failed))
    if fixed > 0:
        print("未做预判的 .json 也已被扫描; 若 DeepSeek Harness 还报错, "
              "请重启应用后查看 %s 下修复记录的 .bak 备份。" % os.path.abspath(root))
    return 0 if failed == 0 else 1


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
    ap.add_argument("--scan", action="store_true",
                    help="扫描模式: path 为目录时递归查找并修复损坏的 .json 文件")
    ap.add_argument("--match", default="*.json",
                    help="扫描时的文件名匹配(默认 *.json; 也可写 package.json 等)")
    ap.add_argument("--skip-backup", action="store_true",
                    help="修复前不生成 .orig 备份(默认会备份原文件为 .json.bak)")
    args = ap.parse_args()

    # 目录 + 扫描模式: 自动递归修复
    if args.path and os.path.isdir(args.path) and (args.scan or not args.output):
        raise SystemExit(_scan_dir(args))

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
        # 无参数(双击/拖放)+ 无管道输入: 显示引导说明, 并尝试扫描常见目录
        if sys.stdin is not None and not sys.stdin.isatty():
            try:
                text = sys.stdin.read()
            except Exception:
                text = ""
            if text and text.strip():
                out, ok, err = repair_text(text, "json_repair" if _has_json_repair() else "native")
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

        print("jsonfix - 通用 JSON 修复工具")
        print("用法:")
        print("  1) 把要修的 .json 文件直接拖到本程序图标上 -> 修复单个文件")
        print("  2) 把整个文件夹拖到本程序图标上     -> 自动递归扫描修复该目录下所有损坏的 .json")
        print("  3) 命令行: jsonfix.exe <文件或目录> [--scan] [--match=package.json]")
        print("  4) jsonfix.exe <目录>               -> 等同于递归扫描修复")
        print()
        print("修复前会自动把原文件备份为 .json.bak, 确认没问题后可删除。")
        # 尝试扫描常见的 DeepSeek Harness home 目录
        home_scan = os.path.expanduser("~/.dsh")
        if os.path.isdir(home_scan):
            print()
            print("检测到 DeepSeek Harness 目录: %s, 自动扫描..." % home_scan)
            args.path = home_scan
            args.scan = True
            args.match = "*"
            raise SystemExit(_scan_dir(args))
        try:
            input("\n按回车退出...")
        except Exception:
            pass
        sys.exit(0)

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
