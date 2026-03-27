import { spawn as nodeSpawn, SpawnOptions } from 'child_process';

export interface SpawnResult {
  exitCode: number;
  stdout: string;
  stderr: string;
}

export function spawn(command: string, args: string[], options?: SpawnOptions): Promise<SpawnResult> {
  return new Promise((resolve, reject) => {
    const defaultOptions: SpawnOptions = {
      cwd: process.cwd(),
      env: process.env,
      shell: true,
    };

    const mergedOptions = { ...defaultOptions, ...options };

    const child = nodeSpawn(command, args, mergedOptions);

    let stdout = '';
    let stderr = '';

    child.stdout?.on('data', (data: Buffer) => {
      stdout += data.toString();
    });

    child.stderr?.on('data', (data: Buffer) => {
      stderr += data.toString();
    });

    child.on('error', (error) => {
      reject(error);
    });

    child.on('close', (code) => {
      resolve({
        exitCode: code ?? 0,
        stdout,
        stderr,
      });
    });
  });
}

export function spawnWithProgress(
  command: string,
  args: string[],
  onProgress?: (progress: number) => void,
  options?: SpawnOptions
): Promise<SpawnResult> {
  return new Promise((resolve, reject) => {
    const defaultOptions: SpawnOptions = {
      cwd: process.cwd(),
      env: process.env,
      shell: true,
    };

    const mergedOptions = { ...defaultOptions, ...options };

    const child = nodeSpawn(command, args, mergedOptions);

    let stdout = '';
    let stderr = '';

    child.stdout?.on('data', (data: Buffer) => {
      stdout += data.toString();
      if (onProgress) {
        const output = stdout.trim();
        const match = output.match(/(\d+)%/);
        if (match) {
          onProgress(parseInt(match[1], 10));
        }
      }
    });

    child.stderr?.on('data', (data: Buffer) => {
      stderr += data.toString();
    });

    child.on('error', (error) => {
      reject(error);
    });

    child.on('close', (code) => {
      resolve({
        exitCode: code ?? 0,
        stdout,
        stderr,
      });
    });
  });
}
