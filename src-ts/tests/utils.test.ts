import { describe, it, expect, beforeEach, vi } from 'vitest';
import { loadConfig, getConfigPath, isConfigured, resetConfig } from '../utils/config';
import { Logger, logger } from '../utils/logger';

// Mock dotenv to avoid side effects
vi.mock('dotenv', () => ({
  config: vi.fn(),
}));

describe('utils/config', () => {
  beforeEach(() => {
    resetConfig();
    // Clear environment variables
    delete process.env.PYTHON_PATH;
    delete process.env.DATA_DIR;
    delete process.env.OUTPUT_DIR;
    delete process.env.OPENAI_API_KEY;
    delete process.env.ANTHROPIC_API_KEY;
    delete process.env.MODEL_NAME;
    delete process.env.MAX_RETRIES;
    delete process.env.TIMEOUT;
  });

  describe('loadConfig', () => {
    it('should return default config values', () => {
      const config = loadConfig();
      expect(config.pythonPath).toBe('python');
      expect(config.dataDir).toBe('data');
      expect(config.outputDir).toBe('output');
      expect(config.modelName).toBe('gpt-4');
      expect(config.maxRetries).toBe(3);
      expect(config.timeout).toBe(30000);
    });

    it('should read from environment variables when set', () => {
      process.env.PYTHON_PATH = '/usr/bin/python3';
      process.env.DATA_DIR = '/custom/data';
      process.env.OUTPUT_DIR = '/custom/output';
      process.env.MODEL_NAME = 'gpt-3.5-turbo';
      process.env.MAX_RETRIES = '5';
      process.env.TIMEOUT = '60000';

      const config = loadConfig();
      expect(config.pythonPath).toBe('/usr/bin/python3');
      expect(config.dataDir).toBe('/custom/data');
      expect(config.outputDir).toBe('/custom/output');
      expect(config.modelName).toBe('gpt-3.5-turbo');
      expect(config.maxRetries).toBe(5);
      expect(config.timeout).toBe(60000);
    });

    it('should read API keys from environment', () => {
      process.env.OPENAI_API_KEY = 'sk-test-openai';
      process.env.ANTHROPIC_API_KEY = 'sk-ant-test-anthropic';

      const config = loadConfig();
      expect(config.openaiApiKey).toBe('sk-test-openai');
      expect(config.anthropicApiKey).toBe('sk-ant-test-anthropic');
    });

    it('should cache config on subsequent calls', () => {
      const config1 = loadConfig();
      const config2 = loadConfig();
      expect(config1).toBe(config2);
    });
  });

  describe('getConfigPath', () => {
    it('should return path to .env file in current directory', () => {
      const configPath = getConfigPath();
      expect(configPath).toContain('.env');
    });
  });

  describe('isConfigured', () => {
    it('should return false when no API keys are set', () => {
      const configured = isConfigured();
      expect(configured).toBe(false);
    });

    it('should return true when OpenAI API key is set', () => {
      process.env.OPENAI_API_KEY = 'sk-test';
      resetConfig();
      const configured = isConfigured();
      expect(configured).toBe(true);
    });

    it('should return true when Anthropic API key is set', () => {
      process.env.ANTHROPIC_API_KEY = 'sk-ant-test';
      resetConfig();
      const configured = isConfigured();
      expect(configured).toBe(true);
    });
  });

  describe('resetConfig', () => {
    it('should clear cached config', () => {
      const config1 = loadConfig();
      resetConfig();
      const config2 = loadConfig();
      // After reset, loadConfig returns a new object
      expect(config1).not.toBe(config2);
    });
  });
});

describe('utils/logger', () => {
  let testLogger: Logger;

  beforeEach(() => {
    testLogger = new Logger();
    // Spy on console.log to capture output
  });

  describe('setVerbose/setQuiet', () => {
    it('should toggle verbose mode', () => {
      testLogger.setVerbose(true);
      testLogger.setVerbose(false);
      // No error means success
      expect(true).toBe(true);
    });

    it('should toggle quiet mode', () => {
      testLogger.setQuiet(true);
      testLogger.setQuiet(false);
      expect(true).toBe(true);
    });
  });

  describe('info', () => {
    it('should log info message', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.info('Test info message');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should not log when quiet mode is enabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setQuiet(true);
      testLogger.info('This should not appear');
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('success', () => {
    it('should log success message', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.success('Operation successful');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should not log when quiet mode is enabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setQuiet(true);
      testLogger.success('This should not appear');
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('warn', () => {
    it('should log warning message', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.warn('Warning message');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should not log when quiet mode is enabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setQuiet(true);
      testLogger.warn('This should not appear');
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('error', () => {
    it('should log error message', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.error('Error occurred');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should display suggestions when provided', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.error('Error occurred', ['Suggestion 1', 'Suggestion 2']);
      expect(consoleSpy).toHaveBeenCalledTimes(2); // error + suggestions
      consoleSpy.mockRestore();
    });
  });

  describe('debug', () => {
    it('should not log when verbose is disabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.debug('Debug message');
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should log when verbose is enabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setVerbose(true);
      testLogger.debug('Debug message');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should not log when quiet mode is enabled even with verbose', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setVerbose(true);
      testLogger.setQuiet(true);
      testLogger.debug('This should not appear');
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('progress', () => {
    it('should display progress bar', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.progress(50, 100, 'Processing');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should calculate correct percentage', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.progress(75, 100);
      expect(consoleSpy).toHaveBeenCalledWith(expect.stringContaining('75%'));
      consoleSpy.mockRestore();
    });

    it('should not log when quiet mode is enabled', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.setQuiet(true);
      testLogger.progress(50, 100);
      expect(consoleSpy).not.toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('friendlyError', () => {
    it('should show friendly error for file not found', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.friendlyError('ENOENT: file not found', 'test context');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should show friendly error for JSON format errors', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.friendlyError('JSON parse error');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should show friendly error for Python errors', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.friendlyError('Python execution failed');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should show friendly error for spawn errors', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      testLogger.friendlyError('spawn failed');
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });

    it('should handle Error objects', () => {
      const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
      const error = new Error('Some error');
      testLogger.friendlyError(error);
      expect(consoleSpy).toHaveBeenCalled();
      consoleSpy.mockRestore();
    });
  });

  describe('logger singleton', () => {
    it('should export a logger instance', () => {
      expect(logger).toBeDefined();
      expect(logger).toBeInstanceOf(Logger);
    });
  });
});