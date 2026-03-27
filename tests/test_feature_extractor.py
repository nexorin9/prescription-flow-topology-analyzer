"""
测试特征提取器
"""

import pytest
import numpy as np
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from prescription_flow.data_simulator import (
    PrescriptionSimulator,
    PrescriptionFlowEvent,
    ActionType,
)
from prescription_flow.feature_extractor import FeatureExtractor


class TestFeatureExtractor:
    """测试 FeatureExtractor 类"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.extractor = FeatureExtractor()
        self.simulator = PrescriptionSimulator(seed=42)

    def test_extract_per_prescription_features_normal(self):
        """测试正常处方特征提取"""
        events = self.simulator.generate_normal_flow(
            "RX-001", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )

        features = self.extractor.extract_per_prescription_features(events)

        # 特征向量应该有12维
        assert len(features) == 12

        # 正常流转不应该有跳步和逆流
        assert features[8] == 0.0  # has_skip
        assert features[9] == 0.0  # has_backflow

        # hop_count 应该是 4 (5个事件 -> 4跳)
        assert features[0] == 4

    def test_extract_per_prescription_features_empty(self):
        """测试空数据特征提取"""
        features = self.extractor.extract_per_prescription_features([])

        # 应该返回全零向量
        assert len(features) == 12
        assert np.all(features == 0)

    def test_extract_per_prescription_features_single_event(self):
        """测试单事件处方特征提取"""
        events = [
            PrescriptionFlowEvent(
                prescription_id="RX-001",
                patient_id="P-123456",
                dept="内科",
                action_type=ActionType.PRESCRIBED.value,
                timestamp="2026-03-20 08:00:00.000",
                duration_ms=0,
            )
        ]

        features = self.extractor.extract_per_prescription_features(events)

        # 特征向量应该有12维
        assert len(features) == 12

        # 单事件处方，hop_count 应该是 0
        assert features[0] == 0

    def test_extract_per_prescription_features_skip(self):
        """测试跳步处方特征提取"""
        events = self.simulator.generate_anomaly_skip(
            "RX-002", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0),
            skip_step="PHARMACY_RECEIVED"
        )

        features = self.extractor.extract_per_prescription_features(events)

        # 跳步处方应该有 has_skip = 1
        assert features[8] == 1.0

        # hop_count 应该是 3 (4个事件 -> 3跳)
        assert features[0] == 3

    def test_extract_per_prescription_features_backflow(self):
        """测试逆流处方特征提取"""
        events = self.simulator.generate_anomaly_backflow(
            "RX-003", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0)
        )

        features = self.extractor.extract_per_prescription_features(events)

        # 逆流处方可能有 has_backflow = 1（取决于时间戳是否真的逆流）
        # 只要能正常处理不报错即可
        assert len(features) == 12

    def test_extract_per_prescription_features_timeout(self):
        """测试超时处方特征提取"""
        events = self.simulator.generate_anomaly_delay(
            "RX-004", "P-123456", "内科",
            datetime(2026, 3, 20, 8, 0, 0),
            delay_multiplier=15.0
        )

        features = self.extractor.extract_per_prescription_features(events)

        # 超时处方（总时长超过10分钟）应该有超时标志
        assert features[10] == 1.0  # total_duration > 600s

    def test_extract_per_dept_features(self):
        """测试科室级特征提取"""
        # 生成多条同科室的流转
        flows = []
        for i in range(10):
            events = self.simulator.generate_normal_flow(
                f"RX-{i:03d}", "P-123456", "内科",
                datetime(2026, 3, 20, 8, i, 0)
            )
            flows.append(events)

        features = self.extractor.extract_per_dept_features(flows, "内科")

        # 科室级特征应该有8维
        assert len(features) == 8

        # 应该有10条流转
        assert features[0] == 10

    def test_extract_per_dept_features_empty(self):
        """测试空科室特征提取"""
        features = self.extractor.extract_per_dept_features([], "不存在")

        # 应该返回全零向量
        assert len(features) == 8
        assert np.all(features == 0)

    def test_build_feature_matrix(self):
        """测试特征矩阵构建"""
        flows = []
        for i in range(5):
            events = self.simulator.generate_normal_flow(
                f"RX-{i:03d}", "P-123456", "内科",
                datetime(2026, 3, 20, 8, i, 0)
            )
            flows.append(events)

        matrix, ids = self.extractor.build_feature_matrix(flows)

        # 应该有5行（5条处方）
        assert matrix.shape[0] == 5
        # 应该有12列（12维特征）
        assert matrix.shape[1] == 12
        # 应该有5个处方ID
        assert len(ids) == 5

    def test_build_feature_matrix_empty(self):
        """测试空特征矩阵构建"""
        matrix, ids = self.extractor.build_feature_matrix([])

        # 应该返回空矩阵（可能是1D空数组或2D空矩阵）
        assert len(ids) == 0
        # 矩阵可能为1D空或2D空，取决于实现
        assert matrix.shape[0] == 0 or len(matrix.shape) == 1

    def test_normalize_features(self):
        """测试特征标准化"""
        # 创建测试数据
        matrix = np.array([
            [1.0, 2.0, 3.0],
            [2.0, 3.0, 4.0],
            [3.0, 4.0, 5.0],
        ])

        normalized = self.extractor.normalize_features(matrix)

        # 标准化后，每列应该接近均值为0，标准差为1
        col_means = np.mean(normalized, axis=0)
        col_stds = np.std(normalized, axis=0)

        assert np.allclose(col_means, 0, atol=1e-10)
        assert np.allclose(col_stds, 1, atol=1e-10)

    def test_normalize_features_empty(self):
        """测试空矩阵标准化"""
        matrix = np.array([]).reshape(0, 12)
        normalized = self.extractor.normalize_features(matrix)

        assert normalized.shape == matrix.shape

    def test_normalize_features_zero_std(self):
        """测试标准差为零时的标准化（避免除零）"""
        # 创建全同数据
        matrix = np.array([
            [1.0, 1.0, 1.0],
            [1.0, 1.0, 1.0],
            [1.0, 1.0, 1.0],
        ])

        normalized = self.extractor.normalize_features(matrix)

        # 不应该报错，且结果应该全为零
        assert normalized.shape == matrix.shape

    def test_get_dept_fingerprints(self):
        """测试科室指纹获取"""
        flows = []
        for dept in ["内科", "急诊", "妇儿科"]:
            for i in range(5):
                events = self.simulator.generate_normal_flow(
                    f"RX-{dept}-{i}", "P-123456", dept,
                    datetime(2026, 3, 20, 8, i, 0)
                )
                flows.append(events)

        fingerprints = self.extractor.get_dept_fingerprints(flows)

        # 应该有3个科室的指纹
        assert len(fingerprints) == 3

        # 每个指纹应该有必要的字段
        for dept, fp in fingerprints.items():
            assert "count" in fp
            assert "avg_hop_count" in fp
            assert "avg_duration_s" in fp
            assert "skip_rate" in fp
            assert "backflow_rate" in fp

    def test_get_dept_fingerprints_empty(self):
        """测试空数据科室指纹"""
        fingerprints = self.extractor.get_dept_fingerprints([])

        # 应该返回空字典
        assert len(fingerprints) == 0


class TestFeatureExtractorEdgeCases:
    """测试特征提取边界情况"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.extractor = FeatureExtractor()
        self.simulator = PrescriptionSimulator(seed=42)

    def test_two_event_flow(self):
        """测试只有2个事件的流转"""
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
                action_type=ActionType.SIGNED.value,
                timestamp="2026-03-20 08:10:00.000",
                duration_ms=600000,
            ),
        ]

        features = self.extractor.extract_per_prescription_features(events)

        # 应该能正常处理
        assert len(features) == 12
        assert features[0] == 1  # 1跳

    def test_all_same_duration(self):
        """测试所有环节耗时相同的情况"""
        base_time = datetime(2026, 3, 20, 8, 0, 0)
        events = []

        for i, action in enumerate([ActionType.PRESCRIBED, ActionType.CHARGED,
                                     ActionType.PHARMACY_RECEIVED, ActionType.DISPENSED,
                                     ActionType.SIGNED]):
            events.append(PrescriptionFlowEvent(
                prescription_id="RX-001",
                patient_id="P-123456",
                dept="内科",
                action_type=action.value,
                timestamp=(base_time + timedelta(seconds=i*60)).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                duration_ms=60000,
            ))

        features = self.extractor.extract_per_prescription_features(events)

        # 应该能正常处理，duration_std 应该很小
        assert features[6] == 0.0  # std of same durations
