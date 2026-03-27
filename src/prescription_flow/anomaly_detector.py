"""
异常检测引擎：规则检测 + 统计检测
"""

import numpy as np
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict

from .data_simulator import PrescriptionFlowEvent, ActionType
from .topology_builder import PrescriptionTopologyBuilder, build_flows_from_csv
from .feature_extractor import FeatureExtractor


@dataclass
class AnomalyResult:
    """异常检测结果"""
    prescription_id: str
    anomaly_type: str  # SKIP, BACKFLOW, TIMEOUT, TOTAL_TIMEOUT, ORPHAN, STATISTICAL
    severity: float     # 0.0 - 1.0
    description: str
    details: Dict
    hop_index: Optional[int] = None
    dept: Optional[str] = None


class RuleBasedDetector:
    """基于规则的异常检测"""

    def __init__(self):
        self.action_sequence = [
            ActionType.PRESCRIBED.value,
            ActionType.CHARGED.value,
            ActionType.PHARMACY_RECEIVED.value,
            ActionType.DISPENSED.value,
            ActionType.SIGNED.value,
        ]

    def detect_skip_anomaly(self, events: List[PrescriptionFlowEvent]) -> Optional[AnomalyResult]:
        """检测跳步异常"""
        if not events:
            return None

        sorted_events = sorted(events, key=lambda e: e.timestamp)
        actual_actions = [e.action_type for e in sorted_events]

        # 检查必需环节
        required_actions = [
            ActionType.PRESCRIBED.value,
            ActionType.CHARGED.value,
            ActionType.DISPENSED.value,
            ActionType.SIGNED.value,
        ]

        missing = []
        for required in required_actions:
            if required not in actual_actions:
                missing.append(required)

        if missing:
            return AnomalyResult(
                prescription_id=sorted_events[0].prescription_id,
                anomaly_type="SKIP",
                severity=0.8,
                description=f"缺少必需环节: {', '.join(missing)}",
                details={"missing_actions": missing, "actual_actions": actual_actions},
                dept=sorted_events[0].dept,
            )

        # 检查顺序是否正确
        for i in range(len(sorted_events) - 1):
            curr_action = sorted_events[i].action_type
            next_action = sorted_events[i + 1].action_type

            # 不应该有 SKIP -> DISPENSED (跳过中间环节)
            if curr_action == ActionType.PRESCRIBED.value and next_action == ActionType.DISPENSED.value:
                return AnomalyResult(
                    prescription_id=sorted_events[0].prescription_id,
                    anomaly_type="SKIP",
                    severity=0.9,
                    description="检测到跳步：从开方直接到发药",
                    details={"from": curr_action, "to": next_action},
                    hop_index=i,
                    dept=sorted_events[0].dept,
                )

        return None

    def detect_backflow_anomaly(self, events: List[PrescriptionFlowEvent]) -> Optional[AnomalyResult]:
        """检测逆流异常"""
        if not events:
            return None

        sorted_events = sorted(events, key=lambda e: e.timestamp)

        for i in range(len(sorted_events) - 1):
            t1 = self._parse_timestamp(sorted_events[i].timestamp)
            t2 = self._parse_timestamp(sorted_events[i + 1].timestamp)

            if t2 < t1:
                return AnomalyResult(
                    prescription_id=sorted_events[0].prescription_id,
                    anomaly_type="BACKFLOW",
                    severity=1.0,
                    description=f"时间逆流：{sorted_events[i].action_type} 发生在 {sorted_events[i+1].action_type} 之后",
                    details={
                        "backflow_index": i,
                        "earlier_action": sorted_events[i].action_type,
                        "later_action": sorted_events[i + 1].action_type,
                        "earlier_time": sorted_events[i].timestamp,
                        "later_time": sorted_events[i + 1].timestamp,
                    },
                    hop_index=i,
                    dept=sorted_events[0].dept,
                )

        return None

    def detect_timeout_anomaly(
        self,
        events: List[PrescriptionFlowEvent],
        threshold_ms: int = 300000,  # 5分钟
    ) -> Optional[AnomalyResult]:
        """检测单环节超时"""
        if not events:
            return None

        sorted_events = sorted(events, key=lambda e: e.timestamp)

        for i, event in enumerate(sorted_events[1:], 1):  # 跳过第一个（开方）
            if event.duration_ms > threshold_ms:
                return AnomalyResult(
                    prescription_id=event.prescription_id,
                    anomaly_type="TIMEOUT",
                    severity=min(1.0, event.duration_ms / 1000000),  # 归一化
                    description=f"环节超时：{event.action_type} 耗时 {event.duration_ms/1000:.1f}秒（阈值 {threshold_ms/1000}秒）",
                    details={
                        "action": event.action_type,
                        "duration_ms": event.duration_ms,
                        "threshold_ms": threshold_ms,
                    },
                    hop_index=i,
                    dept=event.dept,
                )

        return None

    def detect_total_timeout_anomaly(
        self,
        events: List[PrescriptionFlowEvent],
        threshold_ms: int = 600000,  # 10分钟
    ) -> Optional[AnomalyResult]:
        """检测总流转超时"""
        if not events:
            return None

        sorted_events = sorted(events, key=lambda e: e.timestamp)
        t_first = self._parse_timestamp(sorted_events[0].timestamp)
        t_last = self._parse_timestamp(sorted_events[-1].timestamp)
        total_ms = max(0, int((t_last - t_first).total_seconds() * 1000))

        if total_ms > threshold_ms:
            return AnomalyResult(
                prescription_id=sorted_events[0].prescription_id,
                anomaly_type="TOTAL_TIMEOUT",
                severity=min(1.0, total_ms / 1800000),  # 归一化到30分钟
                description=f"总流转超时：总耗时 {total_ms/60000:.1f}分钟（阈值 {threshold_ms/60000}分钟）",
                details={
                    "total_duration_ms": total_ms,
                    "threshold_ms": threshold_ms,
                    "event_count": len(sorted_events),
                },
                dept=sorted_events[0].dept,
            )

        return None

    def detect_orphan_events(self, events: List[PrescriptionFlowEvent]) -> Optional[AnomalyResult]:
        """检测孤立事件"""
        if not events or len(events) < 2:
            return None

        # 如果只有1-2个事件，认为是孤立的
        if len(events) <= 2:
            return AnomalyResult(
                prescription_id=events[0].prescription_id,
                anomaly_type="ORPHAN",
                severity=0.7,
                description=f"孤立事件：只有 {len(events)} 个事件记录",
                details={"event_count": len(events)},
                dept=events[0].dept,
            )

        return None

    def aggregate_rule_results(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> List[AnomalyResult]:
        """汇总所有规则检测结果"""
        all_anomalies = []

        for events in flows:
            # 跳步检测
            skip_result = self.detect_skip_anomaly(events)
            if skip_result:
                all_anomalies.append(skip_result)

            # 逆流检测
            backflow_result = self.detect_backflow_anomaly(events)
            if backflow_result:
                all_anomalies.append(backflow_result)

            # 超时检测
            timeout_result = self.detect_timeout_anomaly(events)
            if timeout_result:
                all_anomalies.append(timeout_result)

            # 总超时检测
            total_timeout_result = self.detect_total_timeout_anomaly(events)
            if total_timeout_result:
                all_anomalies.append(total_timeout_result)

            # 孤立事件检测
            orphan_result = self.detect_orphan_events(events)
            if orphan_result:
                all_anomalies.append(orphan_result)

        return all_anomalies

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


class StatisticalAnomalyDetector:
    """统计异常检测器（Isolation Forest + Z-score）"""

    def __init__(self, contamination: float = 0.1):
        self.contamination = contamination
        self.isolation_forest = None
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None
        self._is_fitted = False

    def fit(self, features_matrix: np.ndarray):
        """训练 Isolation Forest"""
        if features_matrix.shape[0] == 0:
            return

        from sklearn.ensemble import IsolationForest

        n_samples = features_matrix.shape[0]
        effective_contamination = min(self.contamination, 0.5) if n_samples > 10 else 0.0

        self.isolation_forest = IsolationForest(
            contamination=effective_contamination,
            random_state=42,
            n_estimators=100,
            max_samples=min(256, n_samples),
        )
        self.isolation_forest.fit(features_matrix)

        # 计算 Z-score 参数
        self.feature_mean = np.mean(features_matrix, axis=0)
        self.feature_std = np.std(features_matrix, axis=0)
        self.feature_std[self.feature_std == 0] = 1.0  # 避免除零

        self._is_fitted = True

    def predict(self, features_matrix: np.ndarray) -> np.ndarray:
        """预测异常标签"""
        if not self._is_fitted or features_matrix.shape[0] == 0:
            return np.array([])

        predictions = self.isolation_forest.predict(features_matrix)
        # Isolation Forest: -1 表示异常，1 表示正常
        # 转换为: 1 表示异常，0 表示正常
        return (predictions == -1).astype(int)

    def compute_zscore_anomalies(
        self,
        features_matrix: np.ndarray,
        threshold: float = 3.0,
    ) -> np.ndarray:
        """Z-score 异常检测"""
        if not self._is_fitted or features_matrix.shape[0] == 0:
            return np.zeros(features_matrix.shape[0], dtype=int)

        z_scores = np.abs((features_matrix - self.feature_mean) / self.feature_std)
        # 任何特征超过阈值即为异常
        return (z_scores.max(axis=1) > threshold).astype(int)

    def get_anomaly_scores(self, features_matrix: np.ndarray) -> np.ndarray:
        """返回异常分数"""
        if not self._is_fitted or features_matrix.shape[0] == 0:
            return np.zeros(features_matrix.shape[0])

        # Isolation Forest 的决策函数分数
        scores = self.isolation_forest.decision_function(features_matrix)
        # 转换为：分数越高越异常
        return -scores

    def combine_rule_and_statistical(
        self,
        rule_results: List[AnomalyResult],
        statistical_labels: np.ndarray,
        prescription_ids: List[str],
    ) -> List[AnomalyResult]:
        """融合规则和统计结果"""
        combined = list(rule_results)

        # 统计异常转 AnomalyResult
        for i, is_anomaly in enumerate(statistical_labels):
            if is_anomaly:
                pid = prescription_ids[i] if i < len(prescription_ids) else None
                combined.append(AnomalyResult(
                    prescription_id=pid,
                    anomaly_type="STATISTICAL",
                    severity=0.6,
                    description="统计异常：多维特征偏离正常分布",
                    details={"feature_index": i},
                ))

        return combined

    def rank_anomalies(
        self,
        results: List[AnomalyResult],
        top_n: int = 20,
    ) -> List[AnomalyResult]:
        """按严重程度排序，返回 Top N"""
        sorted_results = sorted(results, key=lambda x: x.severity, reverse=True)
        return sorted_results[:top_n]


class AnomalyDetector:
    """综合异常检测器"""

    def __init__(self):
        self.rule_detector = RuleBasedDetector()
        self.statistical_detector = StatisticalAnomalyDetector(contamination=0.1)
        self.feature_extractor = FeatureExtractor()

    def detect(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        use_statistical: bool = True,
    ) -> List[AnomalyResult]:
        """综合异常检测"""
        # 规则检测
        rule_results = self.rule_detector.aggregate_rule_results(flows)

        # 统计检测
        if use_statistical:
            features_matrix, prescription_ids = self.feature_extractor.build_feature_matrix(flows)
            if features_matrix.shape[0] > 10:
                self.statistical_detector.fit(features_matrix)
                statistical_labels = self.statistical_detector.predict(features_matrix)
                combined = self.statistical_detector.combine_rule_and_statistical(
                    rule_results, statistical_labels, prescription_ids
                )
            else:
                combined = rule_results
        else:
            combined = rule_results

        # 排序
        ranked = self.statistical_detector.rank_anomalies(combined, top_n=50)
        return ranked
