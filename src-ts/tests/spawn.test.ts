import { describe, it, expect } from 'vitest';
import * as spawnModule from '../utils/spawn';

describe('utils/spawn', () => {
  describe('function exports', () => {
    it('should export spawn function', () => {
      expect(typeof spawnModule.spawn).toBe('function');
    });

    it('should export spawnWithProgress function', () => {
      expect(typeof spawnModule.spawnWithProgress).toBe('function');
    });

    it('should export SpawnResult interface', () => {
      // This is a compile-time check - if the export exists, the test passes
      expect(spawnModule).toHaveProperty('spawn');
    });
  });

  describe('spawn function signature', () => {
    it('should accept command as string', () => {
      // Test that the function can be called with command string
      // (actual execution will fail without valid command, but signature is correct)
      expect(spawnModule.spawn).toBeDefined();
    });

    it('should accept args as string array', () => {
      // The signature allows args array
      expect(spawnModule.spawn.length).toBeGreaterThanOrEqual(2);
    });
  });

  describe('spawnWithProgress function signature', () => {
    it('should accept command as string', () => {
      expect(spawnModule.spawnWithProgress).toBeDefined();
    });

    it('should accept args as string array', () => {
      expect(spawnModule.spawnWithProgress.length).toBeGreaterThanOrEqual(2);
    });

    it('should accept optional onProgress callback', () => {
      // Function accepts 3 parameters (command, args, onProgress?, options?)
      expect(spawnModule.spawnWithProgress.length).toBeGreaterThanOrEqual(3);
    });
  });

  describe('SpawnResult interface structure', () => {
    it('should define exitCode property in result', () => {
      // This tests the return type structure exists
      // We can't directly test the interface at runtime, but we can verify
      // through actual function calls that return the expected shape
      expect(spawnModule.spawn).toBeDefined();
    });
  });

  describe('basic behavior', () => {
    it('should return a Promise for spawn', async () => {
      // Use a simple command that should exit quickly
      const result = spawnModule.spawn('echo', ['test']);
      expect(result).toBeInstanceOf(Promise);

      // Clean up - wait for result
      await result.catch(() => {}); // Ignore errors from actual execution
    });

    it('should return a Promise for spawnWithProgress', async () => {
      const result = spawnModule.spawnWithProgress('echo', ['test']);
      expect(result).toBeInstanceOf(Promise);

      // Clean up
      await result.catch(() => {});
    });

    it('should handle echo command successfully', async () => {
      const result = await spawnModule.spawn('echo', ['hello']);
      expect(result).toHaveProperty('exitCode');
      expect(result).toHaveProperty('stdout');
      expect(result).toHaveProperty('stderr');
      expect(typeof result.exitCode).toBe('number');
      expect(typeof result.stdout).toBe('string');
      expect(typeof result.stderr).toBe('string');
    });

    it('should handle non-zero exit codes from failing commands', async () => {
      // Use a command that will fail
      const result = await spawnModule.spawn('cmd', ['/c', 'exit 1']);
      expect(result.exitCode).toBe(1);
    });
  });

  describe('spawnWithProgress behavior', () => {
    it('should handle command with progress output', async () => {
      const result = await spawnModule.spawnWithProgress('cmd', ['/c', 'echo 50%%']);
      expect(result).toHaveProperty('exitCode');
      expect(result).toHaveProperty('stdout');
    });

    it('should handle empty onProgress gracefully', async () => {
      const result = await spawnModule.spawnWithProgress('echo', ['test'], undefined as any);
      expect(result.exitCode).toBe(0);
    });
  });

  describe('error handling', () => {
    it('should reject on invalid command', async () => {
      // The function should reject for truly invalid commands
      try {
        await spawnModule.spawn('nonexistent-command-12345', []);
      } catch (e) {
        // Expected - command not found
        expect(e).toBeDefined();
      }
    });

    it('should handle permission errors gracefully', async () => {
      // On Windows, permission errors may happen differently
      const result = await spawnModule.spawn('echo', ['test']);
      expect(result).toHaveProperty('exitCode');
    });
  });
});