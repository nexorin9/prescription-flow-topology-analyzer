"""
测试数据模拟器
"""

import pytest
import sys
import os
from datetime import datetime, timedelta

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from prescription_flow.data_simulator import (
    PrescriptionSimulator,
    PrescriptionFlowEvent,
    ActionType,
    DEPT_NAMES,
    DEPT_CONFIGS,
)


class TestPrescriptionSimulator:
    """测试 PrescriptionSimulator 类"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.simulator = PrescriptionSimulator(seed=42)

    def test_generate_prescription_id(self):
        """测试处方ID生成"""
        pid1 = self.simulator._generate_prescription_id()
        pid2 = self.simulator._generate_prescription_id()

        assert pid1.startswith("RX-")
        assert pid2.startswith("RX-")
        assert pid1 != pid2  # 应该生成不同的ID

    def test_generate_patient_id(self):
        """测试患者ID生成"""
        pid = self.simulator._generate_patient_id()

        assert pid.startswith("P-")
        assert len(pid) == 8  # P- + 6位数字

    def test_add_time_variance(self):
        """测试时间波动添加"""
        base_ms = 60000  # 1分钟
        result = self.simulator._add_time_variance(base_ms, variance_ratio=0.3)

        # 应该在 base ± 30% 范围内
        assert base_ms * 0.7 <= result <= base_ms * 1.3

    def test_generate_timestamp(self):
        """测试时间戳生成"""
        base_time = datetime(2026, 3, 20, 8, 0, 0)
        offset_ms = 60000  # 1分钟

        ts = self.simulator._generate_timestamp(base_time, offset_ms)

        # 验证格式
        assert "2026-03-20" in ts
        assert "08:01:00" in ts

    def test_generate_normal_flow(self):
        """测试正常流转生成"""
        prescription_id = "RX-TEST-001"
        patient_id = "P-123456"
        dept = "内科"
        base_time = datetime(2026, 3, 20, 8, 0, 0)

        events = self.simulator.generate_normal_flow(
            prescription_id, patient_id, dept, base_time
        )

        # 应该有5个事件
        assert len(events) == 5

        # 验证事件顺序
        assert events[0].action_type == ActionType.PRESCRIBED.value
        assert events[1].action_type == ActionType.CHARGED.value
        assert events[2].action_type == ActionType.PHARMACY_RECEIVED.value
        assert events[3].action_type == ActionType.DISPENSED.value
        assert events[4].action_type == ActionType.SIGNED.value

        # 验证字段完整性
        for event in events:
            assert event.prescription_id == prescription_id
            assert event.patient_id == patient_id
            assert event.dept == dept
            assert event.timestamp is not None

    def test_generate_normal_flow_all_depts(self):
        """测试各科室正常流转生成"""
        for dept in DEPT_NAMES:
            events = self.simulator.generate_normal_flow(
                "RX-TEST",
                "P-123456",
                dept,
                datetime(2026, 3, 20, 8, 0, 0),
            )
            assert len(events) == 5
            assert events[0].dept == dept

    def test_generate_anomaly_skip(self):
        """测试跳步异常生成"""
        prescription_id = "RX-TEST-002"
        patient_id = "P-123456"
        dept = "内科"
        base_time = datetime(2026, 3, 20, 8, 0, 0)

        events = self.simulator.generate_anomaly_skip(
            prescription_id, patient_id, dept, base_time,
            skip_step="PHARMACY_RECEIVED"
        )

        # 跳步后应该有4个事件
        assert len(events) == 4

        # 验证跳过了 PHARMACY_RECEIVED
        action_types = [e.action_type for e in events]
        assert ActionType.PHARMACY_RECEIVED.value not in action_types
        assert ActionType.PRESCRIBED.value in action_types
        assert ActionType.DISPENSED.value in action_types

    def test_generate_anomaly_delay(self):
        """测试延迟异常生成"""
        prescription_id = "RX-TEST-003"
        patient_id = "P-123456"
        dept = "内科"
        base_time = datetime(2026, 3, 20, 8, 0, 0)

        events = self.simulator.generate_anomaly_delay(
            prescription_id, patient_id, dept, base_time,
            delay_step="PHARMACY_RECEIVED",
            delay_multiplier=10.0
        )

        # 应该有5个事件
        assert len(events) == 5

        # 找到药房接收事件
        pharmacy_event = events[2]
        assert pharmacy_event.action_type == ActionType.PHARMACY_RECEIVED.value

        # 延迟后耗时应该显著增加
        config = DEPT_CONFIGS[dept]
        normal_duration = config["avg_pharmacy_duration"]
        assert pharmacy_event.duration_ms > normal_duration * 5  # 至少5倍

    def test_generate_anomaly_backflow(self):
        """测试逆流异常生成"""
        prescription_id = "RX-TEST-004"
        patient_id = "P-123456"
        dept = "内科"
        base_time = datetime(2026, 3, 20, 8, 0, 0)

        events = self.simulator.generate_anomaly_backflow(
            prescription_id, patient_id, dept, base_time
        )

        # 应该有5个事件
        assert len(events) == 5

        # 验证生成了事件
        action_types = [e.action_type for e in events]
        assert ActionType.PRESCRIBED.value in action_types
        assert ActionType.DISPENSED.value in action_types

    def test_generate_flows_basic(self):
        """测试批量生成基本功能"""
        flows = self.simulator.generate_flows(count=100, anomaly_rate=0.12)

        # 应该生成指定数量的处方
        assert len(flows) == 100

        # 每条处方应该有事件
        for flow in flows:
            assert len(flow) > 0
            assert flow[0].prescription_id is not None

    def test_generate_flows_anomaly_rate(self):
        """测试异常比例"""
        count = 500
        anomaly_rate = 0.12
        flows = self.simulator.generate_flows(count=count, anomaly_rate=anomaly_rate)

        # 统计跳步、逆流、延迟异常的数量
        skip_count = 0
        backflow_count = 0
        delay_count = 0

        for events in flows:
            action_types = [e.action_type for e in events]

            # 跳步：缺少环节
            if len(events) < 5:
                skip_count += 1
            elif ActionType.PHARMACY_RECEIVED.value not in action_types:
                skip_count += 1

            # 逆流：检查时间顺序
            for i in range(len(events) - 1):
                t1 = datetime.strptime(events[i].timestamp, "%Y-%m-%d %H:%M:%S.%f")
                t2 = datetime.strptime(events[i + 1].timestamp, "%Y-%m-%d %H:%M:%S.%f")
                if t2 < t1:
                    backflow_count += 1
                    break

            # 延迟：某个环节耗时异常长
            for event in events[1:]:
                if event.duration_ms > 600000:  # 超过10分钟
                    delay_count += 1
                    break

        anomaly_actual = skip_count + backflow_count + delay_count
        # 允许一定误差
        assert anomaly_actual >= count * (anomaly_rate - 0.1)

    def test_save_to_csv(self, tmp_path):
        """测试CSV保存"""
        flows = self.simulator.generate_flows(count=10, anomaly_rate=0.1)
        output_file = tmp_path / "test_flows.csv"

        self.simulator.save_to_csv(flows, str(output_file))

        # 验证文件存在
        assert output_file.exists()

        # 验证文件内容
        import csv
        with open(output_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

            # 应该有 10 * 5 = 50 行事件（每条处方5个事件）
            assert len(rows) == 50

            # 验证列
            assert "prescription_id" in rows[0]
            assert "patient_id" in rows[0]
            assert "dept" in rows[0]
            assert "action_type" in rows[0]
            assert "timestamp" in rows[0]
            assert "duration_ms" in rows[0]


class TestPrescriptionFlowEvent:
    """测试 PrescriptionFlowEvent 数据类"""

    def test_to_dict(self):
        """测试转换为字典"""
        event = PrescriptionFlowEvent(
            prescription_id="RX-001",
            patient_id="P-123456",
            dept="内科",
            action_type=ActionType.PRESCRIBED.value,
            timestamp="2026-03-20 08:00:00.000",
            duration_ms=0,
        )

        d = event.to_dict()

        assert d["prescription_id"] == "RX-001"
        assert d["patient_id"] == "P-123456"
        assert d["dept"] == "内科"
        assert d["action_type"] == "PRESCRIBED"
        assert d["timestamp"] == "2026-03-20 08:00:00.000"
        assert d["duration_ms"] == 0


class TestDeptConfigs:
    """测试科室配置"""

    def test_dept_names_not_empty(self):
        """验证科室配置非空"""
        assert len(DEPT_NAMES) > 0
        assert "内科" in DEPT_NAMES
        assert "急诊" in DEPT_NAMES

    def test_all_depts_have_config(self):
        """验证每个科室都有配置"""
        for dept in DEPT_NAMES:
            assert dept in DEPT_CONFIGS
            config = DEPT_CONFIGS[dept]
            assert "avg_charge_duration" in config
            assert "avg_pharmacy_duration" in config
            assert "avg_dispense_duration" in config
            assert "skip_probability" in config

    def test_config_values_positive(self):
        """验证配置值为正数"""
        for dept, config in DEPT_CONFIGS.items():
            assert config["avg_charge_duration"] > 0
            assert config["avg_pharmacy_duration"] > 0
            assert config["avg_dispense_duration"] > 0
            assert 0 <= config["skip_probability"] <= 1
