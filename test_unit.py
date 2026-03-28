"""
单元测试模块
测试 Task 类和 DataManager 类的核心方法
"""
import os
import json
import pytest
import tempfile
from datetime import datetime
from unittest.mock import patch, MagicMock

from core_task import Task, create_task
from data_manager import DataManager
from utils.config import (
    STATUS_PENDING,
    STATUS_COMPLETED,
    DEFAULT_CATEGORY,
    PRIORITY_MIN,
    PRIORITY_MAX,
    VALID_CATEGORIES,
)


class TestTask:
    """Task 类测试"""
    
    def test_task_creation_basic(self):
        """测试基本任务创建"""
        task = Task(task_id=1, description="测试任务")
        
        assert task.id == 1
        assert task.description == "测试任务"
        assert task.priority == 3
        assert task.due_date == ""
        assert task.category == DEFAULT_CATEGORY
        assert task.status == STATUS_PENDING
        assert task.created_at is not None
    
    def test_task_creation_full(self):
        """测试完整参数任务创建"""
        created_at = "2024-01-01 10:00:00"
        task = Task(
            task_id=2,
            description="完整任务",
            priority=5,
            due_date="2024-12-31",
            category="工作",
            status=STATUS_COMPLETED,
            created_at=created_at,
        )
        
        assert task.id == 2
        assert task.description == "完整任务"
        assert task.priority == 5
        assert task.due_date == "2024-12-31"
        assert task.category == "工作"
        assert task.status == STATUS_COMPLETED
        assert task.created_at == created_at
    
    def test_task_to_dict(self):
        """测试任务转字典"""
        task = Task(
            task_id=3,
            description="字典测试",
            priority=2,
            due_date="2024-06-15",
            category="学习",
        )
        task_dict = task.to_dict()
        
        assert isinstance(task_dict, dict)
        assert task_dict["id"] == 3
        assert task_dict["description"] == "字典测试"
        assert task_dict["priority"] == 2
        assert task_dict["due_date"] == "2024-06-15"
        assert task_dict["category"] == "学习"
        assert task_dict["status"] == STATUS_PENDING
    
    def test_task_from_dict(self):
        """测试从字典创建任务"""
        data = {
            "id": 4,
            "description": "反向创建",
            "priority": 4,
            "due_date": "2024-03-20",
            "category": "生活",
            "status": STATUS_COMPLETED,
            "created_at": "2024-01-15 08:30:00",
        }
        task = Task.from_dict(data)
        
        assert task.id == 4
        assert task.description == "反向创建"
        assert task.priority == 4
        assert task.due_date == "2024-03-20"
        assert task.category == "生活"
        assert task.status == STATUS_COMPLETED
        assert task.created_at == "2024-01-15 08:30:00"
    
    def test_task_update(self):
        """测试任务更新"""
        task = Task(task_id=5, description="原始描述")
        
        task.update(description="新描述", priority=1)
        assert task.description == "新描述"
        assert task.priority == 1
        
        task.update(due_date="2024-05-01", category="其他")
        assert task.due_date == "2024-05-01"
        assert task.category == "其他"
    
    def test_task_mark_completed(self):
        """测试标记任务完成"""
        task = Task(task_id=6, description="待完成任务")
        assert task.status == STATUS_PENDING
        
        task.mark_completed()
        assert task.status == STATUS_COMPLETED
        assert task.is_completed() is True
    
    def test_task_mark_pending(self):
        """测试标记任务为待办"""
        task = Task(task_id=7, description="已完成任务", status=STATUS_COMPLETED)
        assert task.status == STATUS_COMPLETED
        
        task.mark_pending()
        assert task.status == STATUS_PENDING
        assert task.is_completed() is False
    
    def test_task_repr(self):
        """测试任务字符串表示"""
        task = Task(task_id=8, description="表示测试", priority=2)
        repr_str = repr(task)
        
        assert "Task" in repr_str
        assert "id=8" in repr_str
        assert "表示测试" in repr_str
        assert "priority=2" in repr_str


class TestCreateTask:
    """create_task 函数测试"""
    
    def test_create_task_valid(self):
        """测试创建有效任务"""
        success, task, error = create_task(
            task_id=1,
            description="有效任务",
            priority=3,
            due_date="2024-12-31",
            category="工作",
        )
        
        assert success is True
        assert task is not None
        assert error == ""
        assert task.id == 1
        assert task.description == "有效任务"
    
    def test_create_task_empty_description(self):
        """测试空描述创建任务"""
        success, task, error = create_task(
            task_id=2,
            description="",
            priority=3,
        )
        
        assert success is False
        assert task is None
        assert "空" in error
    
    def test_create_task_whitespace_description(self):
        """测试纯空白描述创建任务"""
        success, task, error = create_task(
            task_id=3,
            description="   ",
            priority=3,
        )
        
        assert success is False
        assert task is None
    
    def test_create_task_invalid_priority_low(self):
        """测试低于最小优先级"""
        success, task, error = create_task(
            task_id=4,
            description="低优先级任务",
            priority=0,
        )
        
        assert success is False
        assert task is None
        assert "优先级" in error
    
    def test_create_task_invalid_priority_high(self):
        """测试高于最大优先级"""
        success, task, error = create_task(
            task_id=5,
            description="高优先级任务",
            priority=6,
        )
        
        assert success is False
        assert task is None
        assert "优先级" in error
    
    def test_create_task_invalid_date_format(self):
        """测试无效日期格式"""
        success, task, error = create_task(
            task_id=6,
            description="日期格式测试",
            due_date="2024/12/31",
        )
        
        assert success is False
        assert task is None
        assert "日期" in error
    
    def test_create_task_invalid_date_value(self):
        """测试无效日期值"""
        success, task, error = create_task(
            task_id=7,
            description="无效日期测试",
            due_date="2024-13-45",
        )
        
        assert success is False
        assert task is None


class TestDataManager:
    """DataManager 类测试"""
    
    @pytest.fixture
    def temp_data_dir(self, tmp_path):
        """创建临时数据目录"""
        temp_dir = tmp_path / "test_data"
        temp_dir.mkdir()
        return temp_dir
    
    @pytest.fixture
    def data_manager(self, temp_data_dir, monkeypatch):
        """创建使用临时目录的 DataManager"""
        with patch("data_manager.SOURCE_DATA_DIR", str(temp_data_dir)):
            with patch("data_manager.OUTPUT_BUILD_DIR", str(temp_data_dir)):
                with patch("data_manager.DATA_FILE", str(temp_data_dir / "test_todos.json")):
                    dm = DataManager()
                    dm.tasks = []
                    dm._next_id = 1
                    dm._save_data()
                    yield dm
    
    def test_add_task_success(self, data_manager):
        """测试成功添加任务"""
        success, task_id, error = data_manager.add_task(
            description="新任务",
            priority=2,
            due_date="2024-06-01",
            category="工作",
        )
        
        assert success is True
        assert task_id == 1
        assert error == ""
    
    def test_add_task_auto_increment_id(self, data_manager):
        """测试任务ID自动递增"""
        success1, id1, _ = data_manager.add_task(description="任务1")
        success2, id2, _ = data_manager.add_task(description="任务2")
        success3, id3, _ = data_manager.add_task(description="任务3")
        
        assert id2 == id1 + 1
        assert id3 == id2 + 1
    
    def test_add_task_invalid_description(self, data_manager):
        """测试添加无效描述的任务"""
        success, task_id, error = data_manager.add_task(description="")
        
        assert success is False
        assert task_id is None
        assert "空" in error
    
    def test_get_task_by_id_exists(self, data_manager):
        """测试获取存在的任务"""
        success, task_id, _ = data_manager.add_task(description="查找任务")
        task = data_manager.get_task_by_id(task_id)
        
        assert task is not None
        assert task.id == task_id
        assert task.description == "查找任务"
    
    def test_get_task_by_id_not_exists(self, data_manager):
        """测试获取不存在的任务"""
        task = data_manager.get_task_by_id(999)
        assert task is None
    
    def test_get_all_tasks(self, data_manager):
        """测试获取所有任务"""
        data_manager.add_task(description="任务A")
        data_manager.add_task(description="任务B")
        data_manager.add_task(description="任务C")
        
        tasks = data_manager.get_all_tasks()
        assert len(tasks) == 3
    
    def test_get_tasks_as_dicts(self, data_manager):
        """测试获取任务字典列表"""
        data_manager.add_task(description="字典任务")
        tasks = data_manager.get_tasks_as_dicts()
        
        assert len(tasks) == 1
        assert isinstance(tasks[0], dict)
        assert tasks[0]["description"] == "字典任务"
    
    def test_delete_task_success(self, data_manager):
        """测试成功删除任务"""
        success, task_id, _ = data_manager.add_task(description="待删除任务")
        
        delete_success, error = data_manager.delete_task(task_id)
        assert delete_success is True
        assert error == ""
        
        task = data_manager.get_task_by_id(task_id)
        assert task is None
    
    def test_delete_task_not_exists(self, data_manager):
        """测试删除不存在的任务"""
        success, error = data_manager.delete_task(999)
        
        assert success is False
        assert "不存在" in error
    
    def test_update_task_success(self, data_manager):
        """测试成功更新任务"""
        success, task_id, _ = data_manager.add_task(description="原始任务")
        
        update_success, error = data_manager.update_task(
            task_id=task_id,
            description="更新后的任务",
            priority=5,
        )
        
        assert update_success is True
        assert error == ""
        
        task = data_manager.get_task_by_id(task_id)
        assert task.description == "更新后的任务"
        assert task.priority == 5
    
    def test_update_task_not_exists(self, data_manager):
        """测试更新不存在的任务"""
        success, error = data_manager.update_task(task_id=999, description="更新")
        
        assert success is False
        assert "不存在" in error
    
    def test_update_task_empty_description(self, data_manager):
        """测试更新为空描述"""
        success, task_id, _ = data_manager.add_task(description="原始任务")
        
        update_success, error = data_manager.update_task(task_id=task_id, description="")
        
        assert update_success is False
        assert "空" in error
    
    def test_mark_completed_success(self, data_manager):
        """测试成功标记完成"""
        success, task_id, _ = data_manager.add_task(description="待完成任务")
        
        mark_success, error = data_manager.mark_completed(task_id)
        assert mark_success is True
        
        task = data_manager.get_task_by_id(task_id)
        assert task.status == STATUS_COMPLETED
    
    def test_mark_completed_not_exists(self, data_manager):
        """测试标记不存在任务为完成"""
        success, error = data_manager.mark_completed(999)
        
        assert success is False
        assert "不存在" in error
    
    def test_mark_pending_success(self, data_manager):
        """测试成功标记为待办"""
        success, task_id, _ = data_manager.add_task(description="已完成任务")
        data_manager.mark_completed(task_id)
        
        mark_success, error = data_manager.mark_pending(task_id)
        assert mark_success is True
        
        task = data_manager.get_task_by_id(task_id)
        assert task.status == STATUS_PENDING
    
    def test_task_exists(self, data_manager):
        """测试任务存在检查"""
        success, task_id, _ = data_manager.add_task(description="存在检查")
        
        assert data_manager.task_exists(task_id) is True
        assert data_manager.task_exists(999) is False


class TestPriorityBoundaries:
    """优先级边界测试"""
    
    def test_priority_min_value(self):
        """测试最小优先级值"""
        success, task, error = create_task(
            task_id=1,
            description="最小优先级",
            priority=PRIORITY_MIN,
        )
        assert success is True
        assert task.priority == PRIORITY_MIN
    
    def test_priority_max_value(self):
        """测试最大优先级值"""
        success, task, error = create_task(
            task_id=2,
            description="最大优先级",
            priority=PRIORITY_MAX,
        )
        assert success is True
        assert task.priority == PRIORITY_MAX
    
    def test_priority_below_min(self):
        """测试低于最小优先级"""
        success, task, error = create_task(
            task_id=3,
            description="低于最小",
            priority=PRIORITY_MIN - 1,
        )
        assert success is False
    
    def test_priority_above_max(self):
        """测试高于最大优先级"""
        success, task, error = create_task(
            task_id=4,
            description="高于最大",
            priority=PRIORITY_MAX + 1,
        )
        assert success is False


class TestCategoryValidation:
    """类别验证测试"""
    
    def test_valid_categories(self):
        """测试所有有效类别"""
        for category in VALID_CATEGORIES:
            success, task, error = create_task(
                task_id=1,
                description=f"类别测试-{category}",
                category=category,
            )
            assert success is True
            assert task.category == category
    
    def test_empty_category_uses_default(self):
        """测试空类别使用默认值"""
        success, task, error = create_task(
            task_id=2,
            description="空类别测试",
            category="",
        )
        assert success is True
        assert task.category == DEFAULT_CATEGORY


class TestDateValidation:
    """日期验证测试"""
    
    def test_valid_date_format(self):
        """测试有效日期格式"""
        success, task, error = create_task(
            task_id=1,
            description="日期测试",
            due_date="2024-12-31",
        )
        assert success is True
        assert task.due_date == "2024-12-31"
    
    def test_empty_date(self):
        """测试空日期"""
        success, task, error = create_task(
            task_id=2,
            description="空日期测试",
            due_date="",
        )
        assert success is True
        assert task.due_date == ""
    
    def test_invalid_date_format_slash(self):
        """测试斜杠日期格式"""
        success, task, error = create_task(
            task_id=3,
            description="斜杠日期",
            due_date="2024/12/31",
        )
        assert success is False
    
    def test_invalid_date_format_dot(self):
        """测试点分隔日期格式"""
        success, task, error = create_task(
            task_id=4,
            description="点分隔日期",
            due_date="2024.12.31",
        )
        assert success is False
    
    def test_invalid_date_value(self):
        """测试无效日期值"""
        success, task, error = create_task(
            task_id=5,
            description="无效日期值",
            due_date="2024-13-45",
        )
        assert success is False
