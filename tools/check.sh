#!/bin/sh
# ad-flow 源仓库统一检查入口（维护者资产，不安装到目标项目）。
# 用法：tools/check.sh
# 覆盖 Hotfix 补票期、实测与收口基准、确认轮次、交付提交证据、合入方式与重新关联、终态封记、已知缺口、取消与轻量卡、补入已发布批次、并发写入恢复重验、
# 已发布版本（v1.4.0 起）的项目升级到当前工作树、必读篇幅、诊断码与参数数量上限、
# M9 讨论依据、规则覆盖、执行隔离、依赖与组合证据。由 run_tests 自动发现双工作树联调、恢复和两轮讨论判分器自检。
# C/T 卡片字段与建卡提示、初始化快照步骤、可选 CI 模板、文档链接与单一来源、评测判分器、安装完整性、只读无字节码、卡号扩展、基准自检、Python 3.7 兼容、版本锚点与 wrapper。
set -eu
# 全量回归保持离线；版本、受保护清理与升级专项在隔离缓存及临时项目内显式注入发布数据。
export ADFLOW_NO_UPDATE_CHECK=1
cd "$(dirname "$0")/.."
# 防止整组文件遗漏时自动发现和实际运行同时少算。
for suite in tools/test_workflow.py tools/test_workflow_parallel.py tools/test_lane_lifecycle.py tools/test_evals.py; do
    test -s "$suite" || { echo "Missing workflow suite: $suite" >&2; exit 1; }
done
# 并行运行；实际运行数与发现数不一致时失败，避免漏跑。
PYTHONDONTWRITEBYTECODE=1 python3 tools/run_tests.py
python3 tools/bump_version.py --check
python3 tools/check_package.py
sh -n scripts/adflow-verify
scripts/adflow-verify --list-checks --check-code UPDATE_AVAILABLE --json
scripts/adflow-verify --check-update --json
scripts/adflow-verify --json --compact
scripts/adflow-verify --ready --json --compact >/dev/null
scripts/adflow-verify --board --json
