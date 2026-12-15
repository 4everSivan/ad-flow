#!/bin/sh
# ad-flow 源仓库统一检查入口（维护者资产，不安装到目标项目）。
# 用法：tools/check.sh
# 覆盖 Hotfix 补票、实测与收口基准、确认轮次、交付提交证据、并发写入恢复重验、安装完整性、只读无字节码、卡号扩展、基准自检、Python 3.7 兼容、版本锚点与 wrapper。
set -eu
cd "$(dirname "$0")/.."
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools -v
python3 tools/bump_version.py --check
python3 tools/check_package.py
sh -n scripts/adflow-verify
scripts/adflow-verify --json --compact
scripts/adflow-verify --board --json
