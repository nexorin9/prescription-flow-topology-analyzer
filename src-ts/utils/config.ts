import * as fs from 'fs-extra';
import * as path from 'path';
import * as dotenv from 'dotenv';

export interface Config {
  pythonPath: string;
  dataDir: string;
  outputDir: string;
  openaiApiKey?: string;
  anthropicApiKey?: string;
  modelName: string;
  maxRetries: number;
  timeout: number;
}

let cachedConfig: Config | null = null;

export function loadConfig(): Config {
  if (cachedConfig) {
    return cachedConfig;
  }

  dotenv.config();

  const config: Config = {
    pythonPath: process.env.PYTHON_PATH || 'python',
    dataDir: process.env.DATA_DIR || 'data',
    outputDir: process.env.OUTPUT_DIR || 'output',
    openaiApiKey: process.env.OPENAI_API_KEY,
    anthropicApiKey: process.env.ANTHROPIC_API_KEY,
    modelName: process.env.MODEL_NAME || 'gpt-4',
    maxRetries: parseInt(process.env.MAX_RETRIES || '3', 10),
    timeout: parseInt(process.env.TIMEOUT || '30000', 10),
  };

  cachedConfig = config;
  return config;
}

export function getConfigPath(): string {
  return path.join(process.cwd(), '.env');
}

export function isConfigured(): boolean {
  const config = loadConfig();
  return !!(config.openaiApiKey || config.anthropicApiKey);
}

export function resetConfig(): void {
  cachedConfig = null;
}
