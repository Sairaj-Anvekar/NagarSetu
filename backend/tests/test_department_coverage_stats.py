from unittest.mock import Mock

from app.services.admin_stats_service import get_unassigned_department_zones


def test_coverage_groups_unassigned_open_complaints_by_department_and_zone():
    db = Mock()
    db.execute.return_value.all.return_value = [('Zone C', 'Sanitation', 5)]
    result = get_unassigned_department_zones(db, 2)
    assert [item.model_dump() for item in result] == [
        {'zone': 'Zone C', 'department': 'Sanitation', 'count': 5}
    ]
    sql = str(db.execute.call_args.args[0].compile(compile_kwargs={'literal_binds': True}))
    assert 'complaint.department_id = 2' in sql
    assert "complaint.status != 'Completed'" in sql
    assert 'NOT (EXISTS' in sql
    assert 'complaint_assignment.is_active IS true' in sql
    assert 'GROUP BY zone.name, department.name' in sql


def test_central_coverage_does_not_restrict_to_admin_department():
    db = Mock()
    db.execute.return_value.all.return_value = []
    assert get_unassigned_department_zones(db, None) == []
    sql = str(db.execute.call_args.args[0])
    assert 'complaint.department_id =' not in sql
