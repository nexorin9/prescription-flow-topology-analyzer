"""
特征提取器：提取处方流转的多维特征向量
"""

import numpy as np
from typing import List, Dict, Tuple
from collections import defaultdict

from .data_simulator import PrescriptionFlowEvent
from .topology_builder import PrescriptionTopologyBuilder, build_flows_from_csv


class FeatureExtractor:
    """处方流转特征提取器"""

    def __init__(self):
        self.dept_fingerprints: Dict[str, Dict] = {}
        self.global_stats: Dict = {}

    def extract_per_prescription_features(
        self,
        events: List[PrescriptionFlowEvent],
        graph=None,
    ) -> np.ndarray:
        """提取单张处方特征向量"""
        if not events:
            return np.zeros(12)

        # 排序
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # 基本统计
        hop_count = len(sorted_events) - 1

        # 总时长
        t_first = self._parse_timestamp(sorted_events[0].timestamp)
        t_last = self._parse_timestamp(sorted_events[-1].timestamp)
        total_duration_ms = max(0, int((t_last - t_first).total_seconds() * 1000))

        # 科室数
        dept_count = len(set(e.dept for e in sorted_events))

        # 各环节耗时
        action_durations = [e.duration_ms for e in sorted_events[1:]]  # 排除开方

        if action_durations:
            avg_hop_duration = np.mean(action_durations)
            max_hop_duration = np.max(action_durations)
            min_hop_duration = np.min(action_durations)
            duration_std = np.std(action_durations) if len(action_durations) > 1 else 0.0
        else:
            avg_hop_duration = 0.0
            max_hop_duration = 0.0
            min_hop_duration = 0.0
            duration_std = 0.0

        # 路径复杂度（不同科室数 / 总环节数）
        path_complexity = dept_count / hop_count if hop_count > 0 else 0.0

        # 检测跳步
        expected_actions = 5  # 正常应该是5个环节
        has_skip = len(sorted_events) < expected_actions

        # 检测逆流
        has_backflow = False
        for i in range(len(sorted_events) - 1):
            t1 = self._parse_timestamp(sorted_events[i].timestamp)
            t2 = self._parse_timestamp(sorted_events[i + 1].timestamp)
            if t2 < t1:
                has_backflow = True
                break

        # 特征向量
        features = np.array([
            hop_count,
            total_duration_ms / 1000.0,  # 转换为秒
            dept_count,
            avg_hop_duration / 1000.0,  # 转换为秒
            max_hop_duration / 1000.0,
            min_hop_duration / 1000.0,
            duration_std / 1000.0,
            path_complexity,
            1.0 if has_skip else 0.0,
            1.0 if has_backflow else 0.0,
            1.0 if total_duration_ms > 600000 else 0.0,  # 超过10分钟
            1.0 if hop_count > 5 else 0.0,
        ], dtype=np.float64)

        return features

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

    def extract_per_dept_features(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> np.ndarray:
        """提取科室级特征"""
        dept_flows = [f for f in flows if any(e.dept == dept for e in f)]
        if not dept_flows:
            return np.zeros(8)

        features = []
        hop_counts = []
        durations = []
        skip_counts = 0
        backflow_counts = 0

        for events in dept_flows:
            sorted_events = sorted(events, key=lambda e: e.timestamp)
            hop_counts.append(len(sorted_events) - 1)

            t_first = self._parse_timestamp(sorted_events[0].timestamp)
            t_last = self._parse_timestamp(sorted_events[-1].timestamp)
            durations.append(max(0, int((t_last - t_first).total_seconds() * 1000)))

            # 检测异常
            if len(sorted_events) < 5:
                skip_counts += 1
            for i in range(len(sorted_events) - 1):
                t1 = self._parse_timestamp(sorted_events[i].timestamp)
                t2 = self._parse_timestamp(sorted_events[i + 1].timestamp)
                if t2 < t1:
                    backflow_counts += 1
                    break

        features = np.array([
            len(dept_flows),
            np.mean(hop_counts) if hop_counts else 0,
            np.std(hop_counts) if hop_counts else 0,
            np.mean(durations) / 1000.0 if durations else 0,
            np.std(durations) / 1000.0 if durations else 0,
            skip_counts / len(dept_flows) if dept_flows else 0,
            backflow_counts / len(dept_flows) if dept_flows else 0,
            np.max(durations) / 1000.0 if durations else 0,
        ], dtype=np.float64)

        return features

    def build_feature_matrix(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Tuple[np.ndarray, List[str]]:
        """构建特征矩阵"""
        features_list = []
        prescription_ids = []

        for events in flows:
            features = self.extract_per_prescription_features(events)
            features_list.append(features)
            prescription_ids.append(events[0].prescription_id if events else None)

        feature_matrix = np.vstack(features_list) if features_list else np.array([])
        return feature_matrix, prescription_ids

    def normalize_features(self, matrix: np.ndarray) -> np.ndarray:
        """Z-score 标准化"""
        if matrix.shape[0] == 0:
            return matrix

        mean = np.mean(matrix, axis=0)
        std = np.std(matrix, axis=0)

        # 避免除零
        std[std == 0] = 1.0

        normalized = (matrix - mean) / std
        return normalized

    def get_dept_fingerprints(
        self,
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Dict[str, Dict]:
        """获取各科室流转特征指纹"""
        dept_flows = defaultdict(list)
        for events in flows:
            if events:
                dept = events[0].dept
                dept_flows[dept].append(events)

        fingerprints = {}
        for dept, dept_events in dept_flows.items():
            features, _ = self.build_feature_matrix(dept_events)
            if len(features) > 0:
                fingerprints[dept] = {
                    "count": len(dept_events),
                    "avg_hop_count": np.mean(features[:, 0]),
                    "avg_duration_s": np.mean(features[:, 1]),
                    "avg_dept_count": np.mean(features[:, 2]),
                    "skip_rate": np.mean(features[:, 8]),
                    "backflow_rate": np.mean(features[:, 9]),
                }

        self.dept_fingerprints = fingerprints
        return fingerprints
