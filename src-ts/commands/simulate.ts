import { spawn } from '../utils/spawn';
import { logger } from '../utils/logger';
import * as fs from 'fs-extra';
import * as path from 'path';

interface SimulateOptions {
  output: string;
  count: string;
  anomalyRate: string;
  dryRun?: boolean;
}

export async function simulate(options: SimulateOptions): Promise<void> {
  const count = parseInt(options.count, 10);
  const anomalyRate = parseFloat(options.anomalyRate);

  if (isNaN(count) || count <= 0) {
    logger.error('无效的数量参数');
    console.log('  提示: 数量必须为正整数，例如: prescription-flow simulate --count 100');
    process.exit(1);
  }

  if (isNaN(anomalyRate) || anomalyRate < 0 || anomalyRate > 1) {
    logger.error('无效的异常比例参数');
    console.log('  提示: 异常比例应在 0-1 之间，例如: 0.12 表示 12%');
    process.exit(1);
  }

  if (options.dryRun) {
    logger.info(`[DRY-RUN] 即将生成 ${count} 条处方流转数据`);
    logger.info(`[DRY-RUN] 参数: 数量=${count}, 异常率=${anomalyRate}, 输出=${options.output}`);
    logger.info(`[DRY-RUN] 异常率 ${(anomalyRate * 100).toFixed(1)}% 意味着约 ${Math.round(count * anomalyRate)} 条异常处方`);
    return;
  }

  logger.info(`开始生成模拟数据...`);
  logger.info(`参数: 数量=${options.count}, 异常率=${options.anomalyRate}, 输出=${options.output}`);

  await fs.ensureDir(path.dirname(options.output));

  try {
    const result = await spawn('python', [
      '-m', 'prescription_flow',
      'simulate',
      '--output', options.output,
      '--count', options.count,
      '--anomaly-rate', options.anomalyRate
    ]);

    if (result.exitCode === 0) {
      logger.success(`模拟数据已生成: ${options.output}`);
      console.log(result.stdout);
    } else {
      logger.error(`生成失败: ${result.stderr}`);
      console.log('  提示: 请确保已安装 Python 依赖: pip install -r requirements.txt');
      process.exit(1);
    }
  } catch (error) {
    logger.error(`执行错误: ${error}`);
    console.log('  提示: 请确保 Python 环境已正确配置');
    process.exit(1);
  }
}
