# -*- coding: utf-8 -*-
"""时间线管理模块。"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from service import db


class TimelineManager:
    """处理时间线条目的增删查。"""

    def create(self, case_id: str, content: str, date: Optional[str] = None) -> Dict[str, Any]:
        if not db.db_get_case(case_id):
            raise ValueError(f"案例不存在: {case_id}")

        now = datetime.now().isoformat()
        entry = {
            "id": str(uuid.uuid4()),
            "case_id": case_id,
            "content": content,
            "date": date or now[:10],
            "created_at": now,
        }
        db.db_create_timeline_entry(entry)
        return entry

    def list_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        if not db.db_get_case(case_id):
            raise ValueError(f"案例不存在: {case_id}")
        return db.db_list_timeline(case_id)

    def delete(self, entry_id: str) -> bool:
        if not db.db_get_timeline_entry(entry_id):
            raise ValueError(f"时间线条目不存在: {entry_id}")
        return db.db_delete_timeline_entry(entry_id)
