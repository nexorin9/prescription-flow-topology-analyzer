/**
 * 门诊处方流转拓扑异常检测器
 * TypeScript 类型定义
 */

// ============== 枚举类型 ==============

export enum ActionType {
  PRESCRIBED = "PRESCRIBED",           // 诊间开方
  CHARGED = "CHARGED",                 // 收费
  PHARMACY_RECEIVED = "PHARMACY_RECEIVED",  // 药房接收
  DISPENSED = "DISPENSED",             // 发药
  SIGNED = "SIGNED",                   // 签收
}

export enum NodeType {
  DOCTOR_STATION = "DOCTOR_STATION",   // 诊间
  CHARGE_WINDOW = "CHARGE_WINDOW",     // 收费窗口
  PHARMACY = "PHARMACY",               // 药房
  PATIENT = "PATIENT",                 // 患者
}

export enum AnomalyType {
  SKIP = "SKIP",                       // 跳步异常
  BACKFLOW = "BACKFLOW",               // 逆流异常
  TIMEOUT = "TIMEOUT",                 // 单环节超时
  TOTAL_TIMEOUT = "TOTAL_TIMEOUT",     // 总流转超时
  ORPHAN = "ORPHAN",                   // 孤立事件
}

// ============== 数据模型 ==============

export interface PrescriptionFlowEvent {
  prescription_id: string;
  patient_id: string;
  dept: string;
  action_type: ActionType | string;
  timestamp: string;  // ISO 8601 format
  duration_ms?: number;
}

export interface PrescriptionFlowGraph {
  prescription_id: string;
  events: PrescriptionFlowEvent[];
  hops: number;
  total_duration_ms: number;
  dept_path: string[];
}

// ============== 异常检测结果 ==============

export interface AnomalyResult {
  prescription_id: string;
  anomaly_type: AnomalyType | string;
  severity: number;  // 1-5, 5最严重
  description: string;
  affected_step?: string;
  contribution_score: number;
  recommended_action?: string;
}

// ============== 分析报告 ==============

export interface ReportMetadata {
  generated_at: string;
  data_source?: string;
  analysis_version?: string;
}

export interface ReportSummary {
  total_prescriptions: number;
  anomaly_count: number;
  anomaly_rate: number;
  avg_hop_count: number;
  avg_duration_ms: number;
  dept_anomaly_ranking?: DeptAnomalyRanking[];
}

export interface DeptAnomalyRanking {
  dept: string;
  anomaly_count: number;
  anomaly_rate: number;
}

export interface Report {
  metadata: ReportMetadata;
  summary: ReportSummary;
  anomalies: AnomalyResult[];
  dept_analysis?: DeptAnalysis[];
}

export interface DeptAnalysis {
  dept: string;
  normal_hop_count: number;
  avg_duration_ms: number;
  path_pattern: string[];
  anomaly_count: number;
}

// ============== CLI 配置 ==============

export interface CLIConfig {
  verbose: boolean;
  quiet: boolean;
  outputFormat: "table" | "json" | "markdown";
  topN: number;
  useLLM: boolean;
  apiKey?: string;
}

// ============== 工具类型 ==============

export type FlowSequence = ActionType[];

// 标准的处方流转顺序（正常流程）
export const STANDARD_FLOW_SEQUENCE: FlowSequence = [
  ActionType.PRESCRIBED,
  ActionType.CHARGED,
  ActionType.PHARMACY_RECEIVED,
  ActionType.DISPENSED,
  ActionType.SIGNED,
];

// 默认超时阈值（毫秒）
export const DEFAULT_HOP_TIMEOUT_MS = 30 * 60 * 1000;  // 单环节30分钟
export const DEFAULT_TOTAL_TIMEOUT_MS = 2 * 60 * 60 * 1000;  // 总流转2小时
