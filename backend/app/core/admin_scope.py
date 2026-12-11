from sqlalchemy import true


def admin_department(admin):
    """None denotes the explicit central-admin scope, never a worker scope."""
    return None if getattr(admin, "is_central", False) is True else admin.department_id


def department_filter(column, department_id):
    return true() if department_id is None else column == department_id
