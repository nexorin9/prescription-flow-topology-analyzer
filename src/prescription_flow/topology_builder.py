"""
拓扑构建器：用 NetworkX 构建处方流转拓扑图
"""

import networkx as nx
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict

from .data_simulator import PrescriptionFlowEvent, ActionType


@dataclass
class PrescriptionFlowGraph:
    """单张处方完整流转拓扑"""
    prescription_id: str
    events: List[PrescriptionFlowEvent]
    hops: int = 0
    total_duration_ms: int = 0
    dept_path: List[str] = field(default_factory=list)
    graph: Optional[nx.DiGraph] = None


@dataclass
class HopStats:
    """单跳统计"""
    from_action: str
    to_action: str
    avg_duration_ms: float
    std_duration_ms: float
    count: int


class PrescriptionTopologyBuilder:
    """处方流转拓扑构建器"""

    def __init__(self):
        self.global_hop_stats: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        self.global_stats_computed = False
        self._global_stats: Dict[str, any] = {}

    def build_flow_graph(self, events: List[PrescriptionFlowEvent]) -> nx.DiGraph:
        """为单张处方构建有向图"""
        graph = nx.DiGraph()
        prescription_id = events[0].prescription_id if events else None

        # 按时间排序
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # 添加节点
        for i, event in enumerate(sorted_events):
            graph.add_node(
                i,
                action_type=event.action_type,
                timestamp=event.timestamp,
                duration_ms=event.duration_ms,
                dept=event.dept,
            )

        # 添加边（按时间顺序）
        for i in range(len(sorted_events) - 1):
            current = sorted_events[i]
            next_event = sorted_events[i + 1]

            # 解析时间戳
            t1 = self._parse_timestamp(current.timestamp)
            t2 = self._parse_timestamp(next_event.timestamp)
            duration = max(0, int((t2 - t1).total_seconds() * 1000))

            graph.add_edge(
                i, i + 1,
                duration_ms=duration,
                from_action=current.action_type,
                to_action=next_event.action_type,
            )

            # 收集跳间耗时统计
            self.global_hop_stats[(current.action_type, next_event.action_type)].append(duration)

        return graph

    def _parse_timestamp(self, ts: str) -> any:
        """解析时间戳"""
        from datetime import datetime
        try:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")
        except ValueError:
            try:
                return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                from datetime import datetime
                return datetime.now()

    def graph_to_features(self, graph: nx.DiGraph, events: List[PrescriptionFlowEvent]) -> Dict:
        """提取拓扑特征"""
        sorted_events = sorted(events, key=lambda e: e.timestamp)
        edges = list(graph.edges(data=True))

        # hop数量
        hop_count = len(edges)

        # 路径长度（边数）
        path_length = graph.number_of_edges()

        # 检测跳步：正常应该有5个事件（5个动作）
        expected_actions = [
            ActionType.PRESCRIBED.value,
            ActionType.CHARGED.value,
            ActionType.PHARMACY_RECEIVED.value,
            ActionType.DISPENSED.value,
            ActionType.SIGNED.value,
        ]

        actual_actions = [graph.nodes[n]["action_type"] for n in graph.nodes()]
        has_skip = len(actual_actions) < len(expected_actions) or any(
            expected_actions[i] not in actual_actions
            for i in range(len(expected_actions))
            if i > 0 and expected_actions[i-1] in actual_actions
        )

        # 检测逆流：检查时间戳顺序
        has_backflow = False
        for i in range(len(sorted_events) - 1):
            t1 = self._parse_timestamp(sorted_events[i].timestamp)
            t2 = self._parse_timestamp(sorted_events[i + 1].timestamp)
            if t2 < t1:
                has_backflow = True
                break

        # 科室路径
        dept_path = [graph.nodes[n]["dept"] for n in graph.nodes()]

        # 各环节耗时
        action_durations = {}
        for n in graph.nodes():
            action = graph.nodes[n]["action_type"]
            duration = graph.nodes[n].get("duration_ms", 0)
            if action not in action_durations:
                action_durations[action] = []
            action_durations[action].append(duration)

        return {
            "prescription_id": events[0].prescription_id if events else None,
            "hop_count": hop_count,
            "path_length": path_length,
            "has_skip": has_skip,
            "has_backflow": has_backflow,
            "dept_path": dept_path,
            "action_durations": action_durations,
            "node_count": graph.number_of_nodes(),
        }

    def compute_global_stats(self, flows: List[Tuple[List[PrescriptionFlowEvent], nx.DiGraph]]) -> Dict:
        """计算全局统计"""
        if not flows:
            return {}

        # 各环节平均耗时
        action_totals = defaultdict(lambda: {"total_ms": 0, "count": 0})
        dept_path_lengths = defaultdict(list)

        for events, graph in flows:
            sorted_events = sorted(events, key=lambda e: e.timestamp)

            # 统计各环节耗时
            for n in graph.nodes():
                action = graph.nodes[n]["action_type"]
                duration = graph.nodes[n].get("duration_ms", 0)
                if duration > 0:  # 排除第一个环节（开方，duration=0）
                    action_totals[action]["total_ms"] += duration
                    action_totals[action]["count"] += 1

            # 统计各科室路径长度
            depts = set(e.dept for e in events)
            for dept in depts:
                dept_events = [e for e in sorted_events if e.dept == dept]
                dept_path_lengths[dept].append(len(dept_events))

        # 计算平均
        action_avgs = {}
        for action, data in action_totals.items():
            if data["count"] > 0:
                action_avgs[action] = data["total_ms"] / data["count"]

        dept_path_avgs = {}
        for dept, lengths in dept_path_lengths.items():
            if lengths:
                dept_path_avgs[dept] = sum(lengths) / len(lengths)

        self._global_stats = {
            "action_avgs": action_avgs,
            "dept_path_avgs": dept_path_avgs,
            "total_flows": len(flows),
        }
        self.global_stats_computed = True

        return self._global_stats

    def detect_topology_anomalies(
        self,
        flows: List[Tuple[List[PrescriptionFlowEvent], nx.DiGraph]],
        features_list: List[Dict],
    ) -> List[Dict]:
        """检测拓扑异常"""
        anomalies = []

        for i, (events, graph) in enumerate(flows):
            features = features_list[i]

            # 跳步检测
            if features.get("has_skip", False):
                anomalies.append({
                    "prescription_id": features["prescription_id"],
                    "anomaly_type": "SKIP",
                    "description": f"检测到跳步异常：期望5个环节，实际{features['node_count']}个",
                    "features": features,
                })

            # 逆流检测
            if features.get("has_backflow", False):
                anomalies.append({
                    "prescription_id": features["prescription_id"],
                    "anomaly_type": "BACKFLOW",
                    "description": "检测到时间逆流：事件时间戳顺序违反正常流转",
                    "features": features,
                })

            # 路径过长检测
            if features["hop_count"] > 7:  # 正常应该是4跳（5个节点之间）
                anomalies.append({
                    "prescription_id": features["prescription_id"],
                    "anomaly_type": "PATH_TOO_LONG",
                    "description": f"路径过长：{features['hop_count']}跳",
                    "features": features,
                })

        return anomalies

    def get_hop_duration_stats(self) -> List[HopStats]:
        """计算每跳的平均耗时分布"""
        stats = []
        for (from_action, to_action), durations in self.global_hop_stats.items():
            if durations:
                avg_dur = sum(durations) / len(durations)
                variance = sum((d - avg_dur) ** 2 for d in durations) / len(durations)
                std_dur = variance ** 0.5
                stats.append(HopStats(
                    from_action=from_action,
                    to_action=to_action,
                    avg_duration_ms=avg_dur,
                    std_duration_ms=std_dur,
                    count=len(durations),
                ))
        return stats


def build_flows_from_csv(csv_path: str) -> List[List[PrescriptionFlowEvent]]:
    """从CSV加载处方流转数据"""
    import csv
    from collections import defaultdict

    flows_dict = defaultdict(list)

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            event = PrescriptionFlowEvent(
                prescription_id=row["prescription_id"],
                patient_id=row["patient_id"],
                dept=row["dept"],
                action_type=row["action_type"],
                timestamp=row["timestamp"],
                duration_ms=int(row["duration_ms"]) if row["duration_ms"] else 0,
            )
            flows_dict[row["prescription_id"]].append(event)

    return [events for events in flows_dict.values()]
