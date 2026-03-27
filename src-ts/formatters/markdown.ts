import chalk from 'chalk';

export interface AnomalyRecord {
  prescription_id: string;
  patient_id?: string;
  dept?: string;
  anomaly_type: string;
  anomaly_score: number;
  description?: string;
  details?: Record<string, unknown>;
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

export function formatMarkdown(data: ReportData, options: FormatOptions = {}): string {
  const topN = options.topN ?? data.anomalies?.length ?? 100;
  const lines: string[] = [];

  lines.push('# 门诊处方流转异常检测报告');
  lines.push('');
  lines.push(`**生成时间**: ${new Date().toLocaleString('zh-CN')}`);
  lines.push('');

  if (data.summary) {
    lines.push('## 📊 汇总统计');
    lines.push('');
    lines.push('| 指标 | 数值 |');
    lines.push('|------|------|');
    lines.push(`| 总处方数 | ${data.summary.total} |`);
    lines.push(`| 异常数 | ${data.summary.anomaly_count} |`);
    lines.push(`| 异常率 | ${(data.summary.anomaly_rate * 100).toFixed(2)}% |`);
    lines.push('');
  }

  if (data.anomalies && data.anomalies.length > 0) {
    lines.push('## 🔍 异常详情');
    lines.push('');
    lines.push('| 处方ID | 科室 | 异常类型 | 得分 | 描述 |');
    lines.push('|--------|------|----------|------|------|');

    const displayAnomalies = data.anomalies.slice(0, topN);
    for (const anomaly of displayAnomalies) {
      const typeEmoji = getTypeEmoji(anomaly.anomaly_type);
      const scoreColor = anomaly.anomaly_score > 0.8 ? '🔴' :
                         anomaly.anomaly_score > 0.5 ? '🟡' : '🟢';
      lines.push(
        `| ${anomaly.prescription_id} | ${anomaly.dept || '-'} | ${typeEmoji} ${anomaly.anomaly_type} | ${scoreColor} ${anomaly.anomaly_score.toFixed(3)} | ${anomaly.description || '-'} |`
      );
    }

    if (data.anomalies.length > topN) {
      lines.push('');
      lines.push(`*... 还有 ${data.anomalies.length - topN} 条异常记录（使用 --top N 显示更多）*`);
    }

    lines.push('');
    lines.push('## 📈 异常类型分布');
    lines.push('');
    const typeCounts = countByType(data.anomalies);
    for (const [type, count] of Object.entries(typeCounts)) {
      const percentage = ((count / data.anomalies.length) * 100).toFixed(1);
      lines.push(`- **${type}**: ${count} (${percentage}%)`);
    }
  } else {
    lines.push('## ✅ 检测结果');
    lines.push('');
    lines.push('未检测到异常处方，流转流程正常。');
  }

  lines.push('');
  lines.push('---');
  lines.push('*由门诊处方流转拓扑异常检测器生成*');

  return lines.join('\n');
}

function getTypeEmoji(type: string): string {
  const typeEmojis: Record<string, string> = {
    'SKIP': '⏭️',
    'BACKFLOW': '🔙',
    'TIMEOUT': '⏰',
    'TOTAL_TIMEOUT': '⏳',
    'ORPHAN': '❓',
    'ANOMALY': '⚠️',
  };
  return typeEmojis[type.toUpperCase()] || '❗';
}

function countByType(anomalies: AnomalyRecord[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const anomaly of anomalies) {
    const type = anomaly.anomaly_type || 'UNKNOWN';
    counts[type] = (counts[type] || 0) + 1;
  }
  return counts;
}

export function generateSummarySection(data: ReportData): string {
  const lines: string[] = [];
  lines.push('## 📊 分析汇总');
  lines.push('');

  if (data.summary) {
    lines.push(`- 分析处方总数: **${data.summary.total}**`);
    lines.push(`- 检测到异常: **${data.summary.anomaly_count}**`);
    lines.push(`- 异常率: **${(data.summary.anomaly_rate * 100).toFixed(2)}%**`);
  }

  return lines.join('\n');
}
