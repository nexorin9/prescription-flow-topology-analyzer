import chalk, { Chalk } from 'chalk';

export interface AnomalyRecord {
  prescription_id: string;
  patient_id?: string;
  dept?: string;
  anomaly_type: string;
  anomaly_score: number;
  description?: string;
}

export interface ReportData {
  anomalies: AnomalyRecord[];
  summary?: {
    total: number;
    anomaly_count: number;
    anomaly_rate: number;
  };
  metadata?: Record<string, unknown>;
}

export interface FormatOptions {
  topN?: number;
}

export function formatTable(data: ReportData, options: FormatOptions = {}): string {
  const lines: string[] = [];
  const { anomalies, summary } = data;
  const topN = options.topN ?? anomalies?.length ?? 50;

  if (summary) {
    lines.push(chalk.bold('\n📊 异常检测汇总'));
    lines.push('─'.repeat(60));
    lines.push(`  总处方数:   ${summary.total}`);
    lines.push(`  异常数:    ${summary.anomaly_count}`);
    lines.push(`  异常率:    ${(summary.anomaly_rate * 100).toFixed(2)}%`);
    lines.push('');
  }

  if (anomalies && anomalies.length > 0) {
    lines.push(chalk.bold('📋 异常处方列表'));
    lines.push('─'.repeat(80));
    lines.push(
      chalk.gray('处方ID'.padEnd(20)) +
      chalk.gray('科室'.padEnd(12)) +
      chalk.gray('异常类型'.padEnd(16)) +
      chalk.gray('得分'.padEnd(8)) +
      '描述'
    );
    lines.push('─'.repeat(80));

    const displayAnomalies = anomalies.slice(0, topN);
    for (const anomaly of displayAnomalies) {
      const scoreColor = anomaly.anomaly_score > 0.8 ? chalk.red :
                         anomaly.anomaly_score > 0.5 ? chalk.yellow : chalk.green;
      lines.push(
        (anomaly.prescription_id || '').padEnd(20).substring(0, 20) +
        (anomaly.dept || '-').padEnd(12).substring(0, 12) +
        (anomaly.anomaly_type || '-').padEnd(16).substring(0, 16) +
        scoreColor((anomaly.anomaly_score || 0).toFixed(3).padEnd(8)) +
        (anomaly.description || '-').substring(0, 30)
      );
    }

    if (anomalies.length > topN) {
      lines.push(chalk.gray(`\n  ... 还有 ${anomalies.length - topN} 条异常记录（使用 --top N 显示更多）`));
    }
  } else {
    lines.push(chalk.green('\n✓ 未检测到异常处方'));
  }

  lines.push('');
  return lines.join('\n');
}

export function formatAnomalyRow(record: AnomalyRecord): string {
  return [
    record.prescription_id || '',
    record.dept || '-',
    record.anomaly_type || '-',
    (record.anomaly_score || 0).toFixed(3),
    record.description || '-',
  ].join('|');
}

export function getAnomalyTypeColor(type: string): Chalk {
  const typeColors: Record<string, Chalk> = {
    'SKIP': chalk.red,
    'BACKFLOW': chalk.yellow,
    'TIMEOUT': chalk.blue,
    'ORPHAN': chalk.cyan,
    'ANOMALY': chalk.magenta,
  };
  return typeColors[type.toUpperCase()] || chalk.white;
}
