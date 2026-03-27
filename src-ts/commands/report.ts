import { spawn } from '../utils/spawn';
import { logger } from '../utils/logger';
import * as fs from 'fs-extra';
import * as path from 'path';
import { formatTable } from '../formatters/table';
import { formatJson } from '../formatters/json';
import { formatMarkdown } from '../formatters/markdown';

interface ReportOptions {
  input: string;
  format: string;
  output: string;
  top?: number;
  llm?: boolean;
  noLlm?: boolean;
  dryRun?: boolean;
}

export async function report(options: ReportOptions): Promise<void> {
  const inputExists = await fs.pathExists(options.input);

  if (options.dryRun) {
    logger.info(`[DRY-RUN] 即将生成报告`);
    logger.info(`[DRY-RUN] 参数: input=${options.input}, format=${options.format}, output=${options.output}`);
    logger.info(`[DRY-RUN] LLM 报告: ${options.llm && !options.noLlm ? '启用' : '禁用'}`);
    if (!inputExists) {
      logger.error(`[DRY-RUN] 输入文件不存在: ${options.input}`);
      process.exit(1);
    }
    return;
  }

  logger.info(`生成异常报告...`);
  logger.info(`输入: ${options.input}`);
  logger.info(`格式: ${options.format}`);
  if (options.top !== undefined) {
    logger.info(`显示前: ${options.top} 条`);
  }

  if (!inputExists) {
    logger.error(`输入文件不存在: ${options.input}`);
    console.log('  提示: 请先运行 analyze 命令分析数据');
    console.log(`  示例: prescription-flow analyze --input data/flows.csv --output ${options.input}`);
    process.exit(1);
  }

  // 验证文件格式
  if (!options.input.endsWith('.json')) {
    logger.warn(`输入文件似乎不是 JSON 格式: ${options.input}`);
    console.log('  提示: 期望格式为 JSON 文件（由 analyze 命令生成）');
  }

  try {
    const reportData = await fs.readJson(options.input);
    const formatOptions = { topN: options.top };

    let formattedOutput: string;

    switch (options.format.toLowerCase()) {
      case 'json':
        formattedOutput = formatJson(reportData, formatOptions);
        break;
      case 'csv':
        formattedOutput = formatTable(reportData, formatOptions);
        break;
      case 'markdown':
      default:
        formattedOutput = formatMarkdown(reportData, formatOptions);
        break;
    }

    if (options.output) {
      await fs.ensureDir(path.dirname(options.output));
      await fs.writeFile(options.output, formattedOutput, 'utf-8');
      logger.success(`报告已生成: ${options.output}`);
    } else {
      console.log(formattedOutput);
    }
  } catch (error: any) {
    if (error.code === 'ENOENT' || error.message?.includes('ENOENT')) {
      logger.error(`输入文件不存在: ${options.input}`);
    } else if (error.message?.includes('JSON') || error.name === 'SyntaxError') {
      logger.error(`JSON 格式解析失败: ${error.message}`);
      console.log('  提示: 请检查文件内容是否为有效的 JSON 格式');
      console.log('  示例: prescription-flow analyze --input data/flows.csv --output data/report.json');
    } else {
      logger.error(`生成报告失败: ${error}`);
    }
    process.exit(1);
  }
}
