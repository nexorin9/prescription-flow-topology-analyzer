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

export function formatJson(data: ReportData, options: FormatOptions = {}): string {
  const topN = options.topN ?? data.anomalies?.length;
  const displayAnomalies = topN ? (data.anomalies || []).slice(0, topN) : (data.anomalies || []);

  const output = {
    report_time: new Date().toISOString(),
    summary: data.summary || {
      total: displayAnomalies.length || 0,
      anomaly_count: displayAnomalies.length || 0,
      anomaly_rate: displayAnomalies.length ? 1 : 0,
    },
    anomalies: displayAnomalies,
    total_anomalies: data.anomalies?.length || 0,
    displayed_count: displayAnomalies.length,
    metadata: data.metadata || {},
  };

  return JSON.stringify(output, null, 2);
}

export function parseJsonReport(jsonString: string): ReportData {
  try {
    const parsed = JSON.parse(jsonString);
    return {
      anomalies: parsed.anomalies || [],
      summary: parsed.summary,
      metadata: parsed.metadata,
    };
  } catch {
    throw new Error('无效的 JSON 格式');
  }
}

export function filterAnomaliesByType(data: ReportData, type: string): AnomalyRecord[] {
  return (data.anomalies || []).filter(a =>
    a.anomaly_type.toLowerCase() === type.toLowerCase()
  );
}

export function sortAnomaliesByScore(data: ReportData, descending = true): AnomalyRecord[] {
  return [...(data.anomalies || [])].sort((a, b) =>
    descending ? b.anomaly_score - a.anomaly_score : a.anomaly_score - b.anomaly_score
  );
}
