import chalk from 'chalk';

export class Logger {
  private verbose = false;
  private quiet = false;

  setVerbose(value: boolean): void {
    this.verbose = value;
  }

  setQuiet(value: boolean): void {
    this.quiet = value;
  }

  info(message: string): void {
    if (!this.quiet) {
      console.log(chalk.blue('ℹ'), message);
    }
  }

  success(message: string): void {
    if (!this.quiet) {
      console.log(chalk.green('✓'), message);
    }
  }

  warn(message: string): void {
    if (!this.quiet) {
      console.log(chalk.yellow('⚠'), message);
    }
  }

  error(message: string, suggestions?: string[]): void {
    console.log(chalk.red('✗'), message);
    if (suggestions && suggestions.length > 0) {
      console.log(chalk.gray('  提示:'), suggestions.join('; '));
    }
  }

  // User-friendly error with common error patterns
  friendlyError(error: Error | string, context?: string): void {
    const errorMsg = typeof error === 'string' ? error : error.message;
    const contextStr = context ? `${context}: ` : '';

    if (errorMsg.includes('ENOENT') || errorMsg.includes('not exist') || errorMsg.includes('不存在')) {
      this.error(`${contextStr}文件不存在，请检查路径是否正确`);
      console.log(chalk.gray('  提示: 使用 --dry-run 检查参数是否正确'));
      console.log(chalk.gray('  示例: prescription-flow simulate --count 100 --dry-run'));
    } else if (errorMsg.includes('JSON') || errorMsg.includes('SyntaxError') || errorMsg.includes('json')) {
      this.error(`${contextStr}JSON 格式错误，请检查文件内容`);
      console.log(chalk.gray('  提示: 请使用 analyze 命令生成正确的 JSON 文件'));
      console.log(chalk.gray('  示例: prescription-flow analyze --input data/flows.csv --output data/report.json'));
    } else if (errorMsg.includes('Python') || errorMsg.includes('python')) {
      this.error(`${contextStr}Python 执行出错`);
      console.log(chalk.gray('  请确保已安装 Python 依赖: pip install -r requirements.txt'));
      console.log(chalk.gray('  并确保 Python 在系统 PATH 中'));
    } else if (errorMsg.includes('spawn') || errorMsg.includes('ENOENT') || errorMsg.includes('not found')) {
      this.error(`${contextStr}无法启动 Python 进程`);
      console.log(chalk.gray('  请确保 Python 环境已正确配置'));
      console.log(chalk.gray('  检查: python --version 可以正常执行'));
    } else if (errorMsg.includes('CSV') || errorMsg.includes('csv')) {
      this.error(`${contextStr}CSV 格式错误`);
      console.log(chalk.gray('  提示: 请使用 simulate 命令生成正确的 CSV 文件'));
      console.log(chalk.gray('  示例: prescription-flow simulate --count 100 --output data/flows.csv'));
    } else if (errorMsg.includes('API') || errorMsg.includes('api') || errorMsg.includes('key')) {
      this.error(`${contextStr}API 配置错误`);
      console.log(chalk.gray('  提示: 请在 .env 文件中设置 OPENAI_API_KEY 或 ANTHROPIC_API_KEY'));
      console.log(chalk.gray('  查看配置: prescription-flow config'));
    } else {
      this.error(`${contextStr}${errorMsg}`);
      console.log(chalk.gray('  使用 --verbose 查看详细错误信息'));
      console.log(chalk.gray('  示例: prescription-flow -v analyze --input data/flows.csv'));
    }
  }

  debug(message: string): void {
    if (this.verbose && !this.quiet) {
      console.log(chalk.gray('▸'), message);
    }
  }

  progress(current: number, total: number, label?: string): void {
    if (!this.quiet) {
      const percentage = Math.round((current / total) * 100);
      const bar = this.makeProgressBar(percentage);
      const labelStr = label ? ` ${label}` : '';
      console.log(chalk.cyan(`▸ ${bar} ${percentage}%${labelStr}`));
    }
  }

  private makeProgressBar(percentage: number, width = 30): string {
    const filled = Math.round((percentage / 100) * width);
    const empty = width - filled;
    return `[${chalk.green('█').repeat(filled)}${chalk.gray('░').repeat(empty)}]`;
  }
}

export const logger = new Logger();
