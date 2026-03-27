import { spawn } from '../utils/spawn';
import { logger } from '../utils/logger';
import * as fs from 'fs-extra';
import * as path from 'path';

interface AnalyzeOptions {
  input: string;
  output: string;
  llm: boolean;
  noStatistical?: boolean;
  dryRun?: boolean;
}

export async function analyze(options: AnalyzeOptions): Promise<void> {
  const inputExists = await fs.pathExists(options.input);

  if (options.dryRun) {
    logger.info(`[DRY-RUN] 即将分析数据`);
    logger.info(`[DRY-RUN] 参数: input=${options.input}, output=${options.output}`);
    logger.info(`[DRY-RUN] LLM 报告: ${options.llm ? '启用' : '禁用'}`);
    logger.info(`[DRY-RUN] 统计异常检测: ${options.noStatistical ? '禁用' : '启用'}`);
    if (!inputExists) {
      logger.error(`[DRY-RUN] 输入文件不存在: ${options.input}`);
      process.exit(1);
    }
    return;
  }

  logger.info(`开始分析处方流转数据...`);
  logger.info(`输入: ${options.input}`);
  logger.info(`输出: ${options.output}`);
  logger.info(`LLM 报告: ${options.llm ? '启用' : '禁用'}`);

  if (!inputExists) {
    logger.error(`输入文件不存在: ${options.input}`);
    console.log('  提示: 请先运行 simulate 命令生成数据');
    console.log(`  示例: prescription-flow simulate --output ${options.input}`);
    process.exit(1);
  }

  // 验证文件格式
  if (!options.input.endsWith('.csv')) {
    logger.warn(`输入文件似乎不是 CSV 格式: ${options.input}`);
    console.log('  提示: 期望格式为 CSV 文件（由 simulate 命令生成）');
  }

  await fs.ensureDir(path.dirname(options.output));

  const llmFlag = options.llm ? '--llm' : '--no-llm';
  const statFlag = options.noStatistical ? '--no-statistical' : '';

  try {
    const result = await spawn('python', [
      '-m', 'prescription_flow',
      'analyze',
      '--input', options.input,
      '--output', options.output,
      llmFlag,
      statFlag
    ].filter(Boolean));

    if (result.exitCode === 0) {
      logger.success(`分析完成: ${options.output}`);
      console.log(result.stdout);
    } else {
      logger.error(`分析失败: ${result.stderr}`);
      console.log('  提示: 请检查 CSV 文件格式是否正确');
      process.exit(1);
    }
  } catch (error) {
    logger.error(`执行错误: ${error}`);
    console.log('  提示: 请确保 Python 环境已正确配置');
    process.exit(1);
  }
}
