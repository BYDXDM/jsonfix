# jsonfix

修复损坏的 JSON。核心基于 [json-repair](https://github.com/mangiucugna/json_repair)，可修复：缺引号、尾随逗号、截断、单引号、注释、拼接字符串、缺冒号/逗号、多余的括号等常见 JSON 问题。中文不转义（`ensure_ascii=False`），修完保证可读。

没有装 json-repair 时自动退回原生引擎（仅标准解析，失败原样返回并报错）。

## 安装

```bash
pip install -r requirements.txt
```

依赖版本已锁定上界（`json-repair>=0.63.0,<0.65`，2026-12-13 核对 PyPI 最新稳定版为 0.64.10）；打包用的 PyInstaller 锁版 6.22.3，保证打包可复现。

## 用法

```bash
# 修复单个文件（默认输出到 input.fixed.json，修复前备份原文件为 .json.bak）
python jsonfix.py <input.json> [output.json]

# 修复字符串，输出到 stdout
python jsonfix.py -s "{'a': 1,}"

# 从管道读入
cat broken.json | python jsonfix.py

# 递归扫描目录，修复所有损坏的 .json（自动跳过 node_modules/.git/build 等）
python jsonfix.py <目录> --scan
python jsonfix.py <目录> --scan --match=package.json
```

也可以把 `.json` 文件或整个文件夹直接拖到打包后的程序图标上。

### 选项

| 选项 | 说明 |
|---|---|
| `-s, --string` | 直接传入 JSON 字符串并修复，输出到 stdout |
| `--pretty` | 输出时格式化（缩进美化） |
| `--minify` | 输出压缩为一行 |
| `--keep-lenient` | 解析彻底失败时仍写入原文并记录错误 |
| `--engine {auto,json_repair,native}` | 修复引擎，默认 auto（json_repair 优先） |
| `--scan` | 扫描模式：递归查找并修复目录下损坏的 .json |
| `--match` | 扫描时的文件名匹配，默认 `*.json` |
| `--skip-backup` | 修复前不生成备份（默认备份为 `.json.bak`） |

## 打包

```bash
pyinstaller --onefile jsonfix.py
```

## License

[MIT](LICENSE)
