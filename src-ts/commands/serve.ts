import { logger } from '../utils/logger';

interface ServeOptions {
  port: string;
}

export async function serve(options: ServeOptions): Promise<void> {
  const port = parseInt(options.port, 10);

  if (isNaN(port) || port <= 0 || port > 65535) {
    logger.error('无效的端口号');
    process.exit(1);
  }

  logger.info(`Web API 服务功能开发中...`);
  logger.info(`目标端口: ${options.port}`);
  console.log(`
  ┌─────────────────────────────────────────┐
  │   门诊处方流转拓扑异常检测器 - API      │
  │   功能开发中，敬请期待                  │
  └─────────────────────────────────────────┘
  `);
}
