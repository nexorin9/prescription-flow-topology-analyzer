"""
科室流转指纹分析器：分析各科室的处方流转特征，构建科室流转指纹
"""

import numpy as np
from typing import List, Dict, Tuple, Optional
from collections import defaultdict, Counter
from dataclasses import dataclass

from .data_simulator import PrescriptionFlowEvent, ActionType


@dataclass
class DeptFingerprint:
    """科室流转指纹"""
    dept: str
    total_prescriptions: int
    normal_hop_count: float
    hop_count_std: float
    hop_count_distribution: Dict[int, int]
    normal_duration_avg_ms: float
    normal_duration_std_ms: float
    duration_distribution: Dict[int, int]  # bucket -> count
    anomaly_rate: float
    typical_path: List[str]
    path_variations: Dict[str, int]


class DeptFingerprintAnalyzer:
    """科室流转指纹分析器"""

    # 标准流转环节序列
    STANDARD_ACTIONS = [
        ActionType.PRESCRIBED.value,
        ActionType.CHARGED.value,
        ActionType.PHARMACY_RECEIVED.value,
        ActionType.DISPENSED.value,
        ActionType.SIGNED.value,
    ]

    def __init__(self):
        self.fingerprints: Dict[str, DeptFingerprint] = {}
        self._dept_flows: Dict[str, List[List[PrescriptionFlowEvent]]] = {}

    def _parse_timestamp(self, ts: str):
        """解析时间戳"""
        from datetime import datetime
        try:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")
        except ValueError:
            try:
                return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return datetime.now()

    def _is_normal_flow(self, events: List[PrescriptionFlowEvent]) -> bool:
        """判断是否为正常流转（无跳步、无逆流）"""
        if len(events) < 5:
            return False
        sorted_events = sorted(events, key=lambda e: e.timestamp)
        # 检查逆流
        for i in range(len(sorted_events) - 1):
            t1 = self._parse_timestamp(sorted_events[i].timestamp)
            t2 = self._parse_timestamp(sorted_events[i + 1].timestamp)
            if t2 < t1:
                return False
        return True

    def _compute_hop_count(self, events: List[PrescriptionFlowEvent]) -> int:
        """计算 hop count（环节数 = 事件数 - 1）"""
        return max(0, len(events) - 1)

    def _compute_total_duration(self, events: List[PrescriptionFlowEvent]) -> int:
        """计算总流转时长（毫秒）"""
        if not events:
            return 0
        sorted_events = sorted(events, key=lambda e: e.timestamp)
        t_first = self._parse_timestamp(sorted_events[0].timestamp)
        t_last = self._parse_timestamp(sorted_events[-1].timestamp)
        return max(0, int((t_last - t_first).total_seconds() * 1000))

    def _extract_action_sequence(self, events: List[PrescriptionFlowEvent]) -> List[str]:
        """提取动作序列"""
        sorted_events = sorted(events, key=lambda e: e.timestamp)
        return [e.action_type for e in sorted_events]

    def _bucket_duration(self, duration_ms: int) -> int:
        """将时长分桶（每30秒一个桶）"""
        return (duration_ms // 30000) * 30000

    def compute_dept_normal_hop_count(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> Dict[str, any]:
        """
        计算各科室正常 hop count 分布

        Returns:
            dict: {
                "mean": float,
                "std": float,
                "min": int,
                "max": int,
                "distribution": {hop_count: count}
            }
        """
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return {"mean": 0.0, "std": 0.0, "min": 0, "max": 0, "distribution": {}}

        hop_counts = []
        distribution = defaultdict(int)

        for events in dept_flows:
            hop_count = self._compute_hop_count(events)
            hop_counts.append(hop_count)
            distribution[hop_count] += 1

        return {
            "mean": float(np.mean(hop_counts)) if hop_counts else 0.0,
            "std": float(np.std(hop_counts)) if hop_counts else 0.0,
            "min": int(min(hop_counts)) if hop_counts else 0,
            "max": int(max(hop_counts)) if hop_counts else 0,
            "distribution": dict(distribution),
        }

    def compute_dept_normal_duration(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> Dict[str, any]:
        """
        计算各科室正常流转时长分布

        Returns:
            dict: {
                "mean_ms": float,
                "std_ms": float,
                "min_ms": int,
                "max_ms": int,
                "p25_ms": float,
                "p50_ms": float,
                "p75_ms": float,
                "p90_ms": float,
                "distribution": {bucket_ms: count}
            }
        """
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return {
                "mean_ms": 0.0, "std_ms": 0.0, "min_ms": 0, "max_ms": 0,
                "p25_ms": 0.0, "p50_ms": 0.0, "p75_ms": 0.0, "p90_ms": 0.0,
                "distribution": {}
            }

        durations = []
        distribution = defaultdict(int)

        for events in dept_flows:
            if self._is_normal_flow(events):
                duration = self._compute_total_duration(events)
                durations.append(duration)
                bucket = self._bucket_duration(duration)
                distribution[bucket] += 1

        if not durations:
            return {
                "mean_ms": 0.0, "std_ms": 0.0, "min_ms": 0, "max_ms": 0,
                "p25_ms": 0.0, "p50_ms": 0.0, "p75_ms": 0.0, "p90_ms": 0.0,
                "distribution": {}
            }

        durations_sorted = sorted(durations)
        n = len(durations_sorted)

        return {
            "mean_ms": float(np.mean(durations)),
            "std_ms": float(np.std(durations)),
            "min_ms": int(min(durations)),
            "max_ms": int(max(durations)),
            "p25_ms": float(durations_sorted[int(n * 0.25)]),
            "p50_ms": float(durations_sorted[int(n * 0.50)]),
            "p75_ms": float(durations_sorted[int(n * 0.75)]),
            "p90_ms": float(durations_sorted[int(n * 0.90)]),
            "distribution": dict(distribution),
        }

    def compute_dept_path_pattern(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> List[Dict[str, any]]:
        """
        计算各科室典型路径模式

        Returns:
            list: 按频率排序的路径模式列表 [{
                "path": List[str],  # 动作类型序列
                "count": int,
                "percentage": float,
                "is_standard": bool
            }]
        """
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return []

        path_counter = Counter()
        for events in dept_flows:
            sorted_events = sorted(events, key=lambda e: e.timestamp)
            action_seq = tuple(e.action_type for e in sorted_events)
            path_counter[action_seq] += 1

        total = sum(path_counter.values())
        patterns = []
        for path, count in path_counter.most_common():
            is_standard = list(path) == self.STANDARD_ACTIONS[:len(path)]
            patterns.append({
                "path": list(path),
                "count": count,
                "percentage": round(count / total * 100, 2) if total > 0 else 0.0,
                "is_standard": is_standard,
            })

        return patterns

    def compute_dept_anomaly_rate(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> float:
        """计算科室异常率"""
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return 0.0

        anomaly_count = 0
        for events in dept_flows:
            if not self._is_normal_flow(events):
                anomaly_count += 1

        return anomaly_count / len(dept_flows)

    def detect_dept_drift(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
        historical_stats: Dict[str, any],
    ) -> bool:
        """
        检测科室流转特征漂移

        Args:
            flows: 当前期数据
            dept: 科室名
            historical_stats: 历史统计数据，格式：
                {
                    "dept": str,
                    "mean_hop_count": float,
                    "mean_duration_ms": float,
                    "anomaly_rate": float,
                    "std_hop_count": float,
                    "std_duration_ms": float
                }

        Returns:
            bool: True 表示检测到显著漂移
        """
        current_hop = self.compute_dept_normal_hop_count(flows, dept)
        current_duration = self.compute_dept_normal_duration(flows, dept)
        current_anomaly_rate = self.compute_dept_anomaly_rate(flows, dept)

        # 如果没有历史数据，无法检测漂移
        if not historical_stats or historical_stats.get("dept") != dept:
            return False

        drift_detected = False
        drift_threshold = 2.0  # 漂移阈值：超过2个标准差

        # 检测 hop count 漂移
        hist_hop = historical_stats.get("mean_hop_count", 0)
        hist_hop_std = historical_stats.get("std_hop_count", 1)
        curr_hop_mean = current_hop.get("mean", 0)

        if hist_hop_std > 0:
            hop_z_score = abs(curr_hop_mean - hist_hop) / hist_hop_std
            if hop_z_score > drift_threshold:
                drift_detected = True

        # 检测 duration 漂移
        hist_dur = historical_stats.get("mean_duration_ms", 0)
        hist_dur_std = historical_stats.get("std_duration_ms", 1)
        curr_dur_mean = current_duration.get("mean_ms", 0)

        if hist_dur_std > 0:
            dur_z_score = abs(curr_dur_mean - hist_dur) / hist_dur_std
            if dur_z_score > drift_threshold:
                drift_detected = True

        # 检测异常率漂移
        hist_anomaly = historical_stats.get("anomaly_rate", 0)
        anomaly_diff = abs(current_anomaly_rate - hist_anomaly)
        # 异常率差异超过20%视为漂移
        if anomaly_diff > 0.2:
            drift_detected = True

        return drift_detected

    def rank_depts_by_anomaly_rate(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> List[Dict[str, any]]:
        """
        各科室异常率排行

        Returns:
            list: 按异常率降序排列的科室列表 [{
                "dept": str,
                "total_prescriptions": int,
                "anomaly_count": int,
                "anomaly_rate": float,
                "normal_hop_count_mean": float,
                "normal_duration_mean_ms": float
            }]
        """
        # 按科室分组
        dept_flows: Dict[str, List[List[PrescriptionFlowEvent]]] = defaultdict(list)
        for events in flows:
            if events:
                dept = events[0].dept
                dept_flows[dept].append(events)

        rankings = []
        for dept, dept_events in dept_flows.items():
            anomaly_count = sum(1 for e in dept_events if not self._is_normal_flow(e))
            anomaly_rate = anomaly_count / len(dept_events) if dept_events else 0.0

            # 计算正常流转的平均 hop count 和 duration
            normal_flows = [e for e in dept_events if self._is_normal_flow(e)]
            hop_counts = [self._compute_hop_count(e) for e in normal_flows]
            durations = [self._compute_total_duration(e) for e in normal_flows]

            rankings.append({
                "dept": dept,
                "total_prescriptions": len(dept_events),
                "anomaly_count": anomaly_count,
                "anomaly_rate": round(anomaly_rate, 4),
                "normal_hop_count_mean": round(float(np.mean(hop_counts)), 2) if hop_counts else 0.0,
                "normal_duration_mean_ms": round(float(np.mean(durations)), 2) if durations else 0.0,
            })

        # 按异常率降序排列
        rankings.sort(key=lambda x: x["anomaly_rate"], reverse=True)
        return rankings

    def generate_dept_comparison_table(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> str:
        """
        生成科室对比表

        Returns:
            str: Markdown 格式的科室对比表
        """
        rankings = self.rank_depts_by_anomaly_rate(flows)

        if not rankings:
            return "无可用数据"

        # 构建表格
        lines = []
        lines.append("| 科室 | 总处方数 | 异常数 | 异常率 | 平均跳数 | 平均时长(秒) |")
        lines.append("|------|----------|--------|--------|----------|------------|")

        for r in rankings:
            avg_dur_s = r["normal_duration_mean_ms"] / 1000.0
            lines.append(
                f"| {r['dept']} | {r['total_prescriptions']} | "
                f"{r['anomaly_count']} | {r['anomaly_rate']:.2%} | "
                f"{r['normal_hop_count_mean']:.1f} | {avg_dur_s:.1f} |"
            )

        return "\n".join(lines)

    def build_fingerprint(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> DeptFingerprint:
        """
        为指定科室构建完整的流转指纹

        Returns:
            DeptFingerprint: 科室流转指纹对象
        """
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return DeptFingerprint(
                dept=dept,
                total_prescriptions=0,
                normal_hop_count=0.0,
                hop_count_std=0.0,
                hop_count_distribution={},
                normal_duration_avg_ms=0.0,
                normal_duration_std_ms=0.0,
                duration_distribution={},
                anomaly_rate=0.0,
                typical_path=[],
                path_variations={},
            )

        # 正常流转
        normal_flows = [f for f in dept_flows if self._is_normal_flow(f)]

        # Hop count 统计
        hop_counts = [self._compute_hop_count(e) for e in dept_flows]
        hop_distribution = dict(Counter(hop_counts))

        # Duration 统计
        durations = [self._compute_total_duration(e) for e in normal_flows]
        dur_distribution = defaultdict(int)
        for d in durations:
            dur_distribution[self._bucket_duration(d)] += 1

        # 路径模式
        path_patterns = self.compute_dept_path_pattern(flows, dept)
        typical_path = path_patterns[0]["path"] if path_patterns else []
        path_variations = {str(p["path"]): p["count"] for p in path_patterns}

        # 异常率
        anomaly_count = len(dept_flows) - len(normal_flows)

        fingerprint = DeptFingerprint(
            dept=dept,
            total_prescriptions=len(dept_flows),
            normal_hop_count=float(np.mean(hop_counts)) if hop_counts else 0.0,
            hop_count_std=float(np.std(hop_counts)) if hop_counts else 0.0,
            hop_count_distribution=hop_distribution,
            normal_duration_avg_ms=float(np.mean(durations)) if durations else 0.0,
            normal_duration_std_ms=float(np.std(durations)) if durations else 0.0,
            duration_distribution=dict(dur_distribution),
            anomaly_rate=anomaly_count / len(dept_flows) if dept_flows else 0.0,
            typical_path=typical_path,
            path_variations=path_variations,
        )

        self.fingerprints[dept] = fingerprint
        return fingerprint

    def build_all_fingerprints(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Dict[str, DeptFingerprint]:
        """
        为所有科室构建流转指纹

        Returns:
            Dict[str, DeptFingerprint]: 科室名 -> 指纹对象
        """
        dept_set = set()
        for events in flows:
            if events:
                dept_set.add(events[0].dept)

        for dept in dept_set:
            self.build_fingerprint(flows, dept)

        return self.fingerprints

    def to_dict(self, fingerprint: DeptFingerprint) -> dict:
        """将指纹对象转换为字典"""
        return {
            "dept": fingerprint.dept,
            "total_prescriptions": fingerprint.total_prescriptions,
            "normal_hop_count": fingerprint.normal_hop_count,
            "hop_count_std": fingerprint.hop_count_std,
            "hop_count_distribution": fingerprint.hop_count_distribution,
            "normal_duration_avg_ms": fingerprint.normal_duration_avg_ms,
            "normal_duration_std_ms": fingerprint.normal_duration_std_ms,
            "duration_distribution": fingerprint.duration_distribution,
            "anomaly_rate": fingerprint.anomaly_rate,
            "typical_path": fingerprint.typical_path,
            "path_variations": fingerprint.path_variations,
        }
