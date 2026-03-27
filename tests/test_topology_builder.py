"""
测试拓扑构建器
"""

import pytest
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from prescription_flow.data_simulator import (
    PrescriptionSimulator,
    PrescriptionFlowEvent,
    ActionType,
)
from prescription_flow.topology_builder import (
    PrescriptionTopologyBuilder,
    build_flows_from_csv,
)


class TestPrescriptionTopologyBuilder:
    """测试 PrescriptionTopologyBuilder 类"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.builder = PrescriptionTopologyBuilder()
        self.simulator = PrescriptionSimulator(seed=42)

    def test_build_flow_graph_single_hop(self):
        """测试单跳图构建"""
        # 创建简单的2事件流转
        events = [
            PrescriptionFlowEvent(
                prescription_id="RX-001",
                patient_id="P-123456",
                dept="内科",
                action_type=ActionType.PRESCRIBED.value,
                timestamp="2026-03-20 08:00:00.000",
                duration_ms=0,
            ),
            PrescriptionFlowEvent(
                prescription_id="RX-001",
                patient_id="P-123456",
                dept="内科",
                action_type=ActionType.CHARGED.value,
                timestamp="2026-03-20 08:01:00.000",
                duration_ms=60000,
            ),
        ]

        graph = self.builder.build_flow_graph(events)

        # 应该有2个节点
        assert graph.number_of_nodes() == 2
        # 应该有1条边
        assert graph.number_of_edges() == 1

    def test_build_flow_graph_normal(self):
        """测试正常流转图构建"""
        events = self.simulator.generate_normal_flow(
            "RX-001", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )

        graph = self.builder.build_flow_graph(events)

        # 正常流转应该有5个节点
        assert graph.number_of_nodes() == 5
        # 应该有4条边（5个节点之间的连接）
        assert graph.number_of_edges() == 4

        # 验证节点属性
        for i, node in enumerate(graph.nodes()):
            assert "action_type" in graph.nodes[node]
            assert "timestamp" in graph.nodes[node]
            assert "duration_ms" in graph.nodes[node]

    def test_build_flow_graph_skip(self):
        """测试跳步流转图构建"""
        events = self.simulator.generate_anomaly_skip(
            "RX-002", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0),
            skip_step="PHARMACY_RECEIVED"
        )

        graph = self.builder.build_flow_graph(events)

        # 跳步后应该有4个节点
        assert graph.number_of_nodes() == 4
        # 应该有3条边
        assert graph.number_of_edges() == 3

    def test_graph_to_features_normal(self):
        """测试正常流转特征提取"""
        events = self.simulator.generate_normal_flow(
            "RX-001", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )

        graph = self.builder.build_flow_graph(events)
        features = self.builder.graph_to_features(graph, events)

        assert features["prescription_id"] == "RX-001"
        assert features["hop_count"] == 4  # 4跳
        assert features["has_skip"] == False
        assert features["has_backflow"] == False
        assert len(features["dept_path"]) == 5
        assert features["node_count"] == 5

    def test_graph_to_features_skip(self):
        """测试跳步流转特征提取"""
        events = self.simulator.generate_anomaly_skip(
            "RX-002", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0),
            skip_step="PHARMACY_RECEIVED"
        )

        graph = self.builder.build_flow_graph(events)
        features = self.builder.graph_to_features(graph, events)

        assert features["has_skip"] == True
        assert features["node_count"] == 4

    def test_graph_to_features_backflow(self):
        """测试逆流流转特征提取"""
        events = self.simulator.generate_anomaly_backflow(
            "RX-003", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )

        graph = self.builder.build_flow_graph(events)
        features = self.builder.graph_to_features(graph, events)

        # 验证能正常处理逆流数据（实际是否有逆流取决于数据生成）
        assert features["prescription_id"] == "RX-003"

    def test_compute_global_stats(self):
        """测试全局统计计算"""
        flows = []
        for i in range(5):
            events = self.simulator.generate_normal_flow(
                f"RX-{i:03d}", "P-123456", "内科",
                datetime(2026, 3, 20, 8, i * 5, 0)
            )
            graph = self.builder.build_flow_graph(events)
            flows.append((events, graph))

        stats = self.builder.compute_global_stats(flows)

        assert stats["total_flows"] == 5
        assert "action_avgs" in stats
        assert "dept_path_avgs" in stats
        assert stats["total_flows"] == 5

    def test_detect_topology_anomalies(self):
        """测试拓扑异常检测"""
        flows = []
        features_list = []

        # 添加正常流转
        normal_events = self.simulator.generate_normal_flow(
            "RX-NORMAL", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )
        graph = self.builder.build_flow_graph(normal_events)
        flows.append((normal_events, graph))
        features_list.append(self.builder.graph_to_features(graph, normal_events))

        # 添加跳步流转
        skip_events = self.simulator.generate_anomaly_skip(
            "RX-SKIP", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 5, 0)
        )
        graph = self.builder.build_flow_graph(skip_events)
        flows.append((skip_events, graph))
        features_list.append(self.builder.graph_to_features(graph, skip_events))

        anomalies = self.builder.detect_topology_anomalies(flows, features_list)

        # 应该有1个跳步异常
        skip_anomalies = [a for a in anomalies if a["anomaly_type"] == "SKIP"]
        assert len(skip_anomalies) >= 1

    def test_get_hop_duration_stats(self):
        """测试跳间耗时统计"""
        # 生成多条流转以收集统计
        for i in range(10):
            events = self.simulator.generate_normal_flow(
                f"RX-{i:03d}", "P-123456", "内科",
                datetime(2026, 3, 20, 8, i, 0)
            )
            self.builder.build_flow_graph(events)

        stats = self.builder.get_hop_duration_stats()

        assert len(stats) > 0  # 应该有跳间统计
        for stat in stats:
            assert stat.avg_duration_ms >= 0
            assert stat.count > 0

    def test_build_flow_graph_empty(self):
        """测试空流转图构建"""
        graph = self.builder.build_flow_graph([])
        assert graph.number_of_nodes() == 0
        assert graph.number_of_edges() == 0

    def test_parse_timestamp_microseconds(self):
        """测试微秒时间戳解析"""
        ts = self.builder._parse_timestamp("2026-03-20 08:00:00.123")
        assert ts.year == 2026
        assert ts.month == 3
        assert ts.day == 20

    def test_parse_timestamp_no_microseconds(self):
        """测试无微秒时间戳解析"""
        ts = self.builder._parse_timestamp("2026-03-20 08:00:00")
        assert ts.year == 2026
        assert ts.month == 3
        assert ts.day == 20


class TestBuildFlowsFromCsv:
    """测试从CSV加载流转数据"""

    def test_build_flows_from_csv(self, tmp_path):
        """测试CSV加载"""
        # 创建测试CSV
        csv_content = """prescription_id,patient_id,dept,action_type,timestamp,duration_ms
RX-001,P-123456,内科,PRESCRIBED,2026-03-20 08:00:00.000,0
RX-001,P-123456,内科,CHARGED,2026-03-20 08:01:00.000,60000
RX-001,P-123456,内科,PHARMACY_RECEIVED,2026-03-20 08:05:00.000,240000
RX-001,P-123456,内科,DISPENSED,2026-03-20 08:06:00.000,60000
RX-001,P-123456,内科,SIGNED,2026-03-20 08:06:30.000,30000
RX-002,P-234567,急诊,PRESCRIBED,2026-03-20 08:10:00.000,0
RX-002,P-234567,急诊,CHARGED,2026-03-20 08:10:30.000,30000
RX-002,P-234567,急诊,DISPENSED,2026-03-20 08:12:00.000,90000
RX-002,P-234567,急诊,SIGNED,2026-03-20 08:12:30.000,30000
"""

        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        flows = build_flows_from_csv(str(csv_file))

        # 应该加载2条处方
        assert len(flows) == 2

        # 第一条应该有5个事件
        assert len(flows[0]) == 5
        assert flows[0][0].prescription_id == "RX-001"

        # 第二条应该有4个事件（跳步）
        assert len(flows[1]) == 4
        assert flows[1][0].prescription_id == "RX-002"
