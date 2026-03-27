#!/usr/bin/env node

import { Command } from 'commander';
import { simulate } from './commands/simulate';
import { analyze } from './commands/analyze';
import { report } from './commands/report';
import { serve } from './commands/serve';
import { logger } from './utils/logger';
import { loadConfig } from './utils/config';

const EXAMPLES_TEXT = `
=== 门诊处方流转拓扑异常检测器 使用示例 ===

【快速开始】
# 1. 生成模拟数据
prescription-flow simulate --count 100 --output data/flows.csv

# 2. 分析数据，检测异常
prescription-flow analyze --input data/flows.csv --output data/report.json

# 3. 生成异常报告
prescription-flow report --input data/report.json --format markdown --output report.md

【常用命令】
# 生成 200 条处方数据，异常率 15%
prescription-flow simulate --count 200 --anomaly-rate 0.15 -o data/flows.csv

# 分析数据（仅规则检测，不使用统计模型）
prescription-flow analyze --input data/flows.csv --output data/report.json --no-statistical

# 生成 JSON 格式报告
prescription-flow report --input data/report.json --format json -o data/report.json

# 生成 CSV 格式报告（表格）
prescription-flow report --input data/report.json --format csv -o data/report.csv

# 使用 LLM 生成详细分析（需配置 API key）
prescription-flow report --input data/report.json --format markdown --llm -o report.md

【查看帮助】
# 查看主命令帮助
prescription-flow --help

# 查看子命令帮助
prescription-flow simulate --help
prescription-flow analyze --help
prescription-flow report --help

【dry-run 模式】
# 先预览将要执行的操作，不实际执行
prescription-flow simulate --count 100 --dry-run
prescription-flow analyze --input data/flows.csv --dry-run
prescription-flow report --input data/report.json --dry-run

【配置管理】
# 显示当前配置
prescription-flow config

# 设置 API key（在 .env 文件中设置 OPENAI_API_KEY）

【详细日志】
# 显示详细执行日志
prescription-flow -v analyze --input data/flows.csv --output data/report.json

# 静默模式（只显示警告和错误）
prescription-flow -q analyze --input data/flows.csv --output data/report.json
`;

// 在解析前检查 --examples 参数
const args = process.argv.slice(2);
if (args.includes('--examples') || args.includes('-e')) {
  console.log(EXAMPLES_TEXT);
  process.exit(0);
}

const program = new Command();

program
  .name('prescription-flow')
  .description('门诊处方流转拓扑异常检测器 CLI')
  .version('1.0.0')
  .addHelpText('after', `
示例:
  prescription-flow simulate --count 100 --output data/flows.csv
  prescription-flow analyze --input data/flows.csv --output data/report.json
  prescription-flow report --input data/report.json --format markdown --output report.md
  prescription-flow simulate --count 100 --dry-run
  prescription-flow --examples`);

// 全局选项必须在子命令之前定义
program
  .option('--verbose', '显示详细日志')
  .option('--quiet', '只显示警告和错误');

program
  .command('simulate')
  .description('生成模拟处方流转数据')
  .option('-o, --output <path>', '输出文件路径', 'data/sample_flows.csv')
  .option('-c, --count <number>', '生成处方数量', '500')
  .option('-a, --anomaly-rate <rate>', '异常比例', '0.12')
  .option('--dry-run', '只显示将要执行的操作，不实际生成数据')
  .action(simulate);

program
  .command('analyze')
  .description('分析处方流转数据')
  .option('-i, --input <path>', '输入文件路径', 'data/sample_flows.csv')
  .option('-o, --output <path>', '输出文件路径', 'data/report.json')
  .option('--llm', '启用 LLM 报告生成', true)
  .option('--no-llm', '禁用 LLM 报告生成')
  .option('--no-statistical', '禁用统计异常检测（仅使用规则检测）')
  .option('--dry-run', '只显示将要执行的操作，不实际分析数据')
  .action(analyze);

program
  .command('report')
  .description('生成异常报告')
  .option('-i, --input <path>', '输入文件路径', 'data/report.json')
  .option('-f, --format <format>', '输出格式: json|csv|markdown', 'markdown')
  .option('-o, --output <path>', '输出文件路径', 'data/report.md')
  .option('-t, --top <number>', '显示前 N 条异常', '20')
  .option('--llm', '启用 LLM 报告生成', true)
  .option('--no-llm', '禁用 LLM 报告生成')
  .option('--dry-run', '只显示将要执行的操作，不实际生成报告')
  .action(report);

program
  .command('serve')
  .description('启动 Web API 服务（可选）')
  .option('-p, --port <port>', '服务端口', '8080')
  .action(serve);

program
  .command('config')
  .description('显示当前配置')
  .action(() => {
    const config = loadConfig();
    logger.info('当前配置:');
    console.log(JSON.stringify(config, null, 2));
  });

program.parse(process.argv);

if (!process.argv.slice(2).length) {
  program.outputHelp();
}
