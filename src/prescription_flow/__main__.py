"""
门诊处方流转拓扑异常检测器 - Python CLI 入口
prescription-flow-analyzer [command] [options]
"""

import argparse
import logging
import sys
import os
from typing import Optional

# 添加 src 目录到路径（因为 pyproject.toml 配置 package-dir = {"" = "src"}）
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from prescription_flow.data_simulator import PrescriptionSimulator
from prescription_flow.topology_builder import build_flows_from_csv, PrescriptionTopologyBuilder
from prescription_flow.anomaly_detector import AnomalyDetector
from prescription_flow.report_generator import LLMReportGenerator
from prescription_flow.feature_extractor import FeatureExtractor


def setup_logging(verbose: bool = False, quiet: bool = False):
    """设置日志级别"""
    if quiet:
        level = logging.WARNING
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger(__name__)


def cmd_simulate(args, logger):
    """simulate 子命令：生成模拟处方流转数据"""
    if args.dry_run:
        logger.info(f"[DRY-RUN] 即将生成 {args.count} 条处方流转数据")
        logger.info(f"[DRY-RUN] 参数: count={args.count}, anomaly_rate={args.anomaly_rate}, output={args.output}")
        logger.info(f"[DRY-RUN] 异常率 {args.anomaly_rate*100:.1f}% 意味着约 {int(args.count * args.anomaly_rate)} 条异常处方")
        return 0

    logger.info(f"正在生成 {args.count} 条处方流转数据...")

    simulator = PrescriptionSimulator(seed=args.seed)
    flows = simulator.generate_flows(count=args.count, anomaly_rate=args.anomaly_rate)

    # 确保输出目录存在
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    simulator.save_to_csv(flows, args.output)

    anomaly_count = int(len(flows) * args.anomaly_rate)
    logger.info(f"已生成 {len(flows)} 条处方流转记录（含 {anomaly_count} 条异常）")
    logger.info(f"数据已保存到: {args.output}")

    return 0


def cmd_analyze(args, logger):
    """analyze 子命令：分析处方流转数据，检测异常"""
    if args.dry_run:
        logger.info(f"[DRY-RUN] 即将分析数据")
        logger.info(f"[DRY-RUN] 参数: input={args.input}, output={args.output}, use_statistical={not args.no_statistical}")
        logger.info(f"[DRY-RUN] LLM 报告: {'启用' if args.llm else '禁用'}")
        if not os.path.exists(args.input):
            logger.error(f"[DRY-RUN] 输入文件不存在: {args.input}")
            return 1
        return 0

    logger.info(f"正在分析数据: {args.input}")

    if not os.path.exists(args.input):
        logger.error(f"输入文件不存在: {args.input}")
        return 1

    # 验证文件格式
    if not args.input.endswith('.csv'):
        logger.warn(f"输入文件似乎不是 CSV 格式: {args.input}")
        logger.info("期望格式: CSV 文件（由 simulate 命令生成）")

    # 加载数据
    logger.info("加载处方流转数据...")
    flows = build_flows_from_csv(args.input)
    logger.info(f"已加载 {len(flows)} 条处方记录")

    # 异常检测
    logger.info("执行异常检测...")
    detector = AnomalyDetector()
    use_statistical = not args.no_statistical
    anomalies = detector.detect(flows, use_statistical=use_statistical)

    logger.info(f"检测到 {len(anomalies)} 个异常")

    # 生成全局统计
    topology_builder = PrescriptionTopologyBuilder()
    flows_with_graphs = []
    for flow in flows:
        graph = topology_builder.build_flow_graph(flow)
        flows_with_graphs.append((flow, graph))
    global_stats = topology_builder.compute_global_stats(flows_with_graphs)

    # 准备输出数据
    result = {
        "total_prescriptions": len(flows),
        "total_anomalies": len(anomalies),
        "anomaly_rate": len(anomalies) / len(flows) if flows else 0,
        "anomalies": [
            {
                "prescription_id": a.prescription_id,
                "anomaly_type": a.anomaly_type,
                "severity": a.severity,
                "description": a.description,
                "details": a.details,
                "hop_index": a.hop_index,
                "dept": a.dept,
            }
            for a in anomalies
        ],
        "global_stats": {
            "action_avgs": global_stats.get("action_avgs", {}),
            "dept_path_avgs": global_stats.get("dept_path_avgs", {}),
            "total_flows": global_stats.get("total_flows", 0),
        },
    }

    # 保存结果
    import json

    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    logger.info(f"分析结果已保存到: {args.output}")

    # 打印摘要
    if not args.quiet:
        print(f"\n=== 分析摘要 ===")
        print(f"总处方数: {result['total_prescriptions']}")
        print(f"异常数: {result['total_anomalies']}")
        print(f"异常率: {result['anomaly_rate']:.2%}")

        # 异常类型统计
        type_counts = {}
        for a in anomalies:
            type_counts[a.anomaly_type] = type_counts.get(a.anomaly_type, 0) + 1

        if type_counts:
            print("\n异常类型分布:")
            for t, c in sorted(type_counts.items(), key=lambda x: -x[1]):
                print(f"  {t}: {c}")

    return 0


def cmd_report(args, logger):
    """report 子命令：生成异常分析报告"""
    if args.dry_run:
        logger.info(f"[DRY-RUN] 即将生成报告")
        logger.info(f"[DRY-RUN] 参数: input={args.input}, format={args.format}, output={args.output}")
        logger.info(f"[DRY-RUN] LLM 报告: {'启用' if args.llm and not args.no_llm else '禁用'}")
        if not os.path.exists(args.input):
            logger.error(f"[DRY-RUN] 输入文件不存在: {args.input}")
            return 1
        return 0

    logger.info(f"正在生成报告: {args.input}")

    if not os.path.exists(args.input):
        logger.error(f"输入文件不存在: {args.input}")
        return 1

    # 验证文件格式
    if not args.input.endswith('.json'):
        logger.warn(f"输入文件似乎不是 JSON 格式: {args.input}")
        logger.info("期望格式: JSON 文件（由 analyze 命令生成）")

    # 加载分析结果
    import json

    try:
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"JSON 格式解析失败: {e}")
        logger.info("请检查文件内容是否为有效的 JSON 格式")
        return 1

    anomalies_data = data.get("anomalies", [])
    global_stats = data.get("global_stats", {})

    # 转换为 AnomalyResult 对象
    from prescription_flow.anomaly_detector import AnomalyResult

    anomalies = [
        AnomalyResult(
            prescription_id=a["prescription_id"],
            anomaly_type=a["anomaly_type"],
            severity=a["severity"],
            description=a["description"],
            details=a.get("details", {}),
            hop_index=a.get("hop_index"),
            dept=a.get("dept"),
        )
        for a in anomalies_data
    ]

    # 生成报告
    report_gen = LLMReportGenerator()

    if args.format == "markdown":
        # 生成 Markdown 报告
        report_content = report_gen.generate_summary_report(anomalies, global_stats)

        # 添加详细异常分析
        report_content += "\n\n## 异常详细列表\n\n"
        for i, anomaly in enumerate(anomalies[:20], 1):  # 最多显示20条
            report_content += f"### {i}. {anomaly.prescription_id}\n"
            report_content += f"- **类型**: {anomaly.anomaly_type}\n"
            report_content += f"- **科室**: {anomaly.dept}\n"
            report_content += f"- **严重程度**: {anomaly.severity:.2f}\n"
            report_content += f"- **描述**: {anomaly.description}\n\n"

            # 生成 LLM 分析（如果启用且有 API key）
            if args.llm and not args.no_llm:
                narrative = report_gen.generate_narrative(anomaly, None, global_stats)
                report_content += f"{narrative}\n"
                report_content += "---\n\n"

        output_dir = os.path.dirname(args.output)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report_content)

        logger.info(f"Markdown 报告已保存到: {args.output}")

    elif args.format == "json":
        # JSON 格式报告
        output_data = {
            "summary": report_gen.generate_summary_report(anomalies, global_stats),
            "anomalies": [
                {
                    **a.__dict__,
                    "narrative": report_gen.generate_narrative(a, None, global_stats) if args.llm and not args.no_llm else None,
                }
                for a in anomalies
            ],
        }

        output_dir = os.path.dirname(args.output)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)

        logger.info(f"JSON 报告已保存到: {args.output}")

    elif args.format == "csv":
        # CSV 格式报告
        import csv

        output_dir = os.path.dirname(args.output)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(args.output, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "prescription_id", "anomaly_type", "severity",
                "description", "dept", "hop_index"
            ])
            for a in anomalies:
                writer.writerow([
                    a.prescription_id,
                    a.anomaly_type,
                    f"{a.severity:.2f}",
                    a.description,
                    a.dept or "",
                    a.hop_index or "",
                ])

        logger.info(f"CSV 报告已保存到: {args.output}")

    return 0


def cmd_config(args, logger):
    """config 子命令：显示或设置配置"""
    from dotenv import load_dotenv

    # 尝试加载 .env 文件
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
        logger.info(f"已加载 .env 配置: {env_path}")

    if args.set:
        # 设置配置
        key, value = args.set.split("=", 1)
        env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")

        # 读取现有配置
        env_vars = {}
        if os.path.exists(env_file):
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_vars[k] = v

        # 更新配置
        env_vars[key] = value

        # 写入配置
        with open(env_file, "w", encoding="utf-8") as f:
            for k, v in env_vars.items():
                f.write(f"{k}={v}\n")

        logger.info(f"已设置 {key}={value}")
        return 0

    # 显示配置
    print("\n=== 当前配置 ===")

    openai_key = os.getenv("OPENAI_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")

    print(f"OPENAI_API_KEY: {'已设置' if openai_key else '未设置'}")
    if openai_key:
        print(f"  (前缀: {openai_key[:7]}...)")

    print(f"ANTHROPIC_API_KEY: {'已设置' if anthropic_key else '未设置'}")
    if anthropic_key:
        print(f"  (前缀: {anthropic_key[:7]}...)")

    # 显示路径配置
    print(f"\n项目路径:")
    print(f"  源码目录: {os.path.dirname(__file__)}")
    print(f"  工作目录: {os.getcwd()}")

    return 0


def create_parser() -> argparse.ArgumentParser:
    """创建 CLI 参数解析器"""
    parser = argparse.ArgumentParser(
        prog="prescription-flow-analyzer",
        description="门诊处方流转拓扑异常检测器 - 追踪处方从开方到签收的全流程，检测异常流转路径",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 生成模拟数据
  %(prog)s simulate --count 100 --output data/flows.csv

  # 分析处方流转数据
  %(prog)s analyze --input data/flows.csv --output data/report.json

  # 生成 Markdown 报告
  %(prog)s report --input data/report.json --format markdown --output report.md

  # 使用 LLM 生成详细分析
  %(prog)s report --input data/report.json --format markdown --llm --output report.md

  # 显示当前配置
  %(prog)s config

  # 设置 API key
  %(prog)s config --set OPENAI_API_KEY=sk-xxx
        """,
    )

    # 全局选项
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细日志（DEBUG级别）"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="仅显示警告和错误"
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )
    parser.add_argument(
        "--examples",
        action="store_true",
        help="显示使用示例"
    )

    # 子命令
    subparsers = parser.add_subparsers(dest="command", help="可用子命令")

    # simulate 子命令
    simulate_parser = subparsers.add_parser(
        "simulate",
        help="生成模拟处方流转数据",
        description="生成符合真实HIS格式的门诊处方流转CSV数据",
    )
    simulate_parser.add_argument(
        "-o", "--output",
        default="data/sample_flows.csv",
        help="输出文件路径 (默认: data/sample_flows.csv)"
    )
    simulate_parser.add_argument(
        "-c", "--count",
        type=int,
        default=500,
        help="生成处方数量 (默认: 500)"
    )
    simulate_parser.add_argument(
        "-r", "--anomaly-rate",
        type=float,
        default=0.12,
        help="异常比例 (默认: 0.12，即12%%)"
    )
    simulate_parser.add_argument(
        "-s", "--seed",
        type=int,
        default=42,
        help="随机种子 (默认: 42)"
    )
    simulate_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只显示将要执行的操作，不实际生成数据"
    )
    simulate_parser.set_defaults(func=cmd_simulate)

    # analyze 子命令
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="分析处方流转数据",
        description="从CSV文件加载处方流转数据，执行异常检测",
    )
    analyze_parser.add_argument(
        "-i", "--input",
        required=True,
        help="输入CSV文件路径"
    )
    analyze_parser.add_argument(
        "-o", "--output",
        default="data/report.json",
        help="输出JSON文件路径 (默认: data/report.json)"
    )
    analyze_parser.add_argument(
        "--llm",
        action="store_true",
        help="启用LLM生成详细分析 (需要API key)"
    )
    analyze_parser.add_argument(
        "--no-statistical",
        action="store_true",
        help="禁用统计异常检测（仅使用规则检测）"
    )
    analyze_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只显示将要执行的操作，不实际分析数据"
    )
    analyze_parser.set_defaults(func=cmd_analyze)

    # report 子命令
    report_parser = subparsers.add_parser(
        "report",
        help="生成异常分析报告",
        description="从分析结果生成人类可读的报告",
    )
    report_parser.add_argument(
        "-i", "--input",
        required=True,
        help="输入JSON文件路径 (analyze命令的输出)"
    )
    report_parser.add_argument(
        "-o", "--output",
        default="data/report.md",
        help="输出文件路径 (默认: data/report.md)"
    )
    report_parser.add_argument(
        "-f", "--format",
        choices=["markdown", "json", "csv"],
        default="markdown",
        help="输出格式 (默认: markdown)"
    )
    report_parser.add_argument(
        "--llm",
        action="store_true",
        help="启用LLM生成详细分析 (需要API key)"
    )
    report_parser.add_argument(
        "--no-llm",
        action="store_true",
        help="禁用LLM，使用模板生成报告"
    )
    report_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只显示将要执行的操作，不实际生成报告"
    )
    report_parser.set_defaults(func=cmd_report)

    # config 子命令
    config_parser = subparsers.add_parser(
        "config",
        help="显示或设置配置",
        description="管理 API key 等配置",
    )
    config_parser.add_argument(
        "-s", "--set",
        help="设置配置项，格式: KEY=VALUE (例如: OPENAI_API_KEY=sk-xxx)"
    )
    config_parser.set_defaults(func=cmd_config)

    return parser


def main():
    """CLI 主入口"""
    parser = create_parser()
    args = parser.parse_args()

    # 设置日志
    logger = setup_logging(verbose=args.verbose, quiet=args.quiet)

    # 处理 --examples 选项
    if getattr(args, 'examples', False):
        print("""
=== 门诊处方流转拓扑异常检测器 使用示例 ===

【快速开始】
# 1. 生成模拟数据
prescription-flow-analyzer simulate --count 100 --output data/flows.csv

# 2. 分析数据，检测异常
prescription-flow-analyzer analyze --input data/flows.csv --output data/report.json

# 3. 生成异常报告
prescription-flow-analyzer report --input data/report.json --format markdown --output report.md

【常用命令】
# 生成 200 条处方数据，异常率 15%
prescription-flow-analyzer simulate --count 200 --anomaly-rate 0.15 -o data/flows.csv

# 分析数据（仅规则检测，不使用统计模型）
prescription-flow-analyzer analyze --input data/flows.csv --output data/report.json --no-statistical

# 生成 JSON 格式报告
prescription-flow-analyzer report --input data/report.json --format json -o data/report.json

# 生成 CSV 格式报告（表格）
prescription-flow-analyzer report --input data/report.json --format csv -o data/report.csv

# 使用 LLM 生成详细分析（需配置 API key）
prescription-flow-analyzer report --input data/report.json --format markdown --llm -o report.md

【查看帮助】
# 查看主命令帮助
prescription-flow-analyzer --help

# 查看子命令帮助
prescription-flow-analyzer simulate --help
prescription-flow-analyzer analyze --help
prescription-flow-analyzer report --help

【dry-run 模式】
# 先预览将要执行的操作，不实际执行
prescription-flow-analyzer simulate --count 100 --dry-run
prescription-flow-analyzer analyze --input data/flows.csv --dry-run
prescription-flow-analyzer report --input data/report.json --dry-run

【配置管理】
# 显示当前配置
prescription-flow-analyzer config

# 设置 API key
prescription-flow-analyzer config --set OPENAI_API_KEY=sk-xxx

【详细日志】
# 显示详细执行日志
prescription-flow-analyzer -v analyze --input data/flows.csv --output data/report.json

# 静默模式（只显示警告和错误）
prescription-flow-analyzer -q analyze --input data/flows.csv --output data/report.json
""")
        return 0

    # 如果没有子命令，显示帮助
    if not args.command:
        parser.print_help()
        return 0

    # 执行子命令
    try:
        return args.func(args, logger)
    except Exception as e:
        logger.error(f"执行失败: {str(e)}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())