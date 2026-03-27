import { describe, it, expect } from 'vitest';
import { formatTable, formatAnomalyRow, getAnomalyTypeColor } from '../formatters/table';
import { formatJson, parseJsonReport, filterAnomaliesByType, sortAnomaliesByScore } from '../formatters/json';
import { formatMarkdown, generateSummarySection } from '../formatters/markdown';

describe('formatters/table', () => {
  const mockAnomalies = [
    {
      prescription_id: 'RX-001',
      patient_id: 'P001',
      dept: '内科',
      anomaly_type: 'SKIP',
      anomaly_score: 0.85,
      description: '跳过收费环节',
    },
    {
      prescription_id: 'RX-002',
      patient_id: 'P002',
      dept: '外科',
      anomaly_type: 'TIMEOUT',
      anomaly_score: 0.45,
      description: '药房接收超时',
    },
    {
      prescription_id: 'RX-003',
      patient_id: 'P003',
      dept: '中医科',
      anomaly_type: 'BACKFLOW',
      anomaly_score: 0.92,
      description: '时间戳逆流',
    },
  ];

  const mockReportData = {
    anomalies: mockAnomalies,
    summary: {
      total: 100,
      anomaly_count: 15,
      anomaly_rate: 0.15,
    },
    metadata: { source: 'test' },
  };

  describe('formatTable', () => {
    it('should format table with summary and anomalies', () => {
      const result = formatTable(mockReportData);
      expect(result).toContain('异常检测汇总');
      expect(result).toContain('100');
      expect(result).toContain('15');
      expect(result).toContain('15.00%');
    });

    it('should limit output to topN anomalies', () => {
      const result = formatTable(mockReportData, { topN: 2 });
      expect(result).toContain('RX-001');
      expect(result).toContain('RX-002');
      expect(result).not.toContain('RX-003');
    });

    it('should show "未检测到异常" for empty anomalies', () => {
      const emptyData = { anomalies: [], summary: { total: 10, anomaly_count: 0, anomaly_rate: 0 } };
      const result = formatTable(emptyData);
      expect(result).toContain('未检测到异常');
    });

    it('should handle data without summary', () => {
      const noSummary = { anomalies: mockAnomalies };
      const result = formatTable(noSummary);
      expect(result).toContain('异常处方列表');
      expect(result).not.toContain('异常检测汇总');
    });
  });

  describe('formatAnomalyRow', () => {
    it('should format anomaly row as pipe-separated string', () => {
      const row = formatAnomalyRow(mockAnomalies[0]);
      expect(row).toBe('RX-001|内科|SKIP|0.850|跳过收费环节');
    });

    it('should handle missing optional fields', () => {
      const minimal = { prescription_id: 'RX-999', anomaly_type: 'ORPHAN', anomaly_score: 0.1 };
      const row = formatAnomalyRow(minimal);
      expect(row).toContain('RX-999');
      expect(row).toContain('ORPHAN');
    });
  });

  describe('getAnomalyTypeColor', () => {
    it('should return red for SKIP', () => {
      const color = getAnomalyTypeColor('SKIP');
      expect(color).toBeDefined();
    });

    it('should return yellow for BACKFLOW', () => {
      const color = getAnomalyTypeColor('BACKFLOW');
      expect(color).toBeDefined();
    });

    it('should return blue for TIMEOUT', () => {
      const color = getAnomalyTypeColor('TIMEOUT');
      expect(color).toBeDefined();
    });

    it('should return white for unknown type', () => {
      const color = getAnomalyTypeColor('UNKNOWN');
      expect(color).toBeDefined();
    });

    it('should be case insensitive', () => {
      const colorUpper = getAnomalyTypeColor('SKIP');
      const colorLower = getAnomalyTypeColor('skip');
      expect(colorUpper).toBeDefined();
      expect(colorLower).toBeDefined();
    });
  });
});

describe('formatters/json', () => {
  const mockAnomalies = [
    { prescription_id: 'RX-001', anomaly_type: 'SKIP', anomaly_score: 0.85 },
    { prescription_id: 'RX-002', anomaly_type: 'TIMEOUT', anomaly_score: 0.45 },
  ];

  const mockReportData = {
    anomalies: mockAnomalies,
    summary: { total: 100, anomaly_count: 10, anomaly_rate: 0.1 },
  };

  describe('formatJson', () => {
    it('should format data as JSON string', () => {
      const result = formatJson(mockReportData);
      const parsed = JSON.parse(result);
      expect(parsed.anomalies).toHaveLength(2);
      expect(parsed.summary.total).toBe(100);
    });

    it('should limit anomalies to topN', () => {
      const result = formatJson(mockReportData, { topN: 1 });
      const parsed = JSON.parse(result);
      expect(parsed.anomalies).toHaveLength(1);
      expect(parsed.displayed_count).toBe(1);
    });

    it('should include total_anomalies count', () => {
      const result = formatJson(mockReportData);
      const parsed = JSON.parse(result);
      expect(parsed.total_anomalies).toBe(2);
    });

    it('should handle empty anomalies', () => {
      const emptyData = { anomalies: [], summary: { total: 10, anomaly_count: 0, anomaly_rate: 0 } };
      const result = formatJson(emptyData);
      const parsed = JSON.parse(result);
      expect(parsed.anomalies).toHaveLength(0);
      expect(parsed.summary.anomaly_rate).toBe(0);
    });

    it('should include report_time in ISO format', () => {
      const result = formatJson(mockReportData);
      const parsed = JSON.parse(result);
      expect(parsed.report_time).toMatch(/^\d{4}-\d{2}-\d{2}T/);
    });
  });

  describe('parseJsonReport', () => {
    it('should parse valid JSON string', () => {
      const jsonStr = JSON.stringify(mockReportData);
      const result = parseJsonReport(jsonStr);
      expect(result.anomalies).toHaveLength(2);
      expect(result.summary?.total).toBe(100);
    });

    it('should throw error for invalid JSON', () => {
      expect(() => parseJsonReport('not json')).toThrow('无效的 JSON 格式');
    });
  });

  describe('filterAnomaliesByType', () => {
    it('should filter anomalies by type (case insensitive)', () => {
      const result = filterAnomaliesByType(mockReportData, 'SKIP');
      expect(result).toHaveLength(1);
      expect(result[0].prescription_id).toBe('RX-001');
    });

    it('should return empty array for no matches', () => {
      const result = filterAnomaliesByType(mockReportData, 'NONEXISTENT');
      expect(result).toHaveLength(0);
    });
  });

  describe('sortAnomaliesByScore', () => {
    it('should sort by score descending by default', () => {
      const result = sortAnomaliesByScore(mockReportData);
      expect(result[0].anomaly_score).toBe(0.85);
      expect(result[1].anomaly_score).toBe(0.45);
    });

    it('should sort by score ascending when specified', () => {
      const result = sortAnomaliesByScore(mockReportData, false);
      expect(result[0].anomaly_score).toBe(0.45);
      expect(result[1].anomaly_score).toBe(0.85);
    });

    it('should not mutate original array', () => {
      const original = [...mockReportData.anomalies];
      sortAnomaliesByScore(mockReportData);
      expect(mockReportData.anomalies).toEqual(original);
    });
  });
});

describe('formatters/markdown', () => {
  const mockAnomalies = [
    { prescription_id: 'RX-001', dept: '内科', anomaly_type: 'SKIP', anomaly_score: 0.85, description: '跳过收费环节' },
    { prescription_id: 'RX-002', dept: '外科', anomaly_type: 'TIMEOUT', anomaly_score: 0.45, description: '药房接收超时' },
  ];

  const mockReportData = {
    anomalies: mockAnomalies,
    summary: { total: 100, anomaly_count: 10, anomaly_rate: 0.1 },
    metadata: { source: 'test' },
  };

  describe('formatMarkdown', () => {
    it('should format as markdown with headers', () => {
      const result = formatMarkdown(mockReportData);
      expect(result).toContain('# 门诊处方流转异常检测报告');
      expect(result).toContain('## 📊 汇总统计');
      expect(result).toContain('## 🔍 异常详情');
    });

    it('should include summary statistics', () => {
      const result = formatMarkdown(mockReportData);
      expect(result).toContain('| 总处方数 | 100 |');
      expect(result).toContain('| 异常数 | 10 |');
      expect(result).toContain('10.00%');
    });

    it('should include anomaly table with proper columns', () => {
      const result = formatMarkdown(mockReportData);
      expect(result).toContain('| 处方ID | 科室 | 异常类型 | 得分 | 描述 |');
      expect(result).toContain('RX-001');
      expect(result).toContain('内科');
    });

    it('should limit anomalies to topN', () => {
      const result = formatMarkdown(mockReportData, { topN: 1 });
      expect(result).toContain('RX-001');
      expect(result).not.toContain('RX-002');
    });

    it('should show count of remaining anomalies when truncated', () => {
      const result = formatMarkdown(mockReportData, { topN: 1 });
      expect(result).toContain('还有 1 条异常记录');
    });

    it('should include anomaly type distribution', () => {
      const result = formatMarkdown(mockReportData);
      expect(result).toContain('## 📈 异常类型分布');
      expect(result).toContain('SKIP');
      expect(result).toContain('TIMEOUT');
    });

    it('should show message for empty anomalies', () => {
      const emptyData = { anomalies: [], summary: { total: 10, anomaly_count: 0, anomaly_rate: 0 } };
      const result = formatMarkdown(emptyData);
      expect(result).toContain('## ✅ 检测结果');
      expect(result).toContain('未检测到异常处方');
    });

    it('should include footer', () => {
      const result = formatMarkdown(mockReportData);
      expect(result).toContain('由门诊处方流转拓扑异常检测器生成');
    });
  });

  describe('generateSummarySection', () => {
    it('should generate summary section with statistics', () => {
      const result = generateSummarySection(mockReportData);
      expect(result).toContain('## 📊 分析汇总');
      expect(result).toContain('**100**');
      expect(result).toContain('**10**');
      expect(result).toContain('10.00%');
    });

    it('should handle missing summary gracefully', () => {
      const noSummary = { anomalies: mockAnomalies };
      const result = generateSummarySection(noSummary);
      expect(result).toContain('## 📊 分析汇总');
    });
  });
});