"""Explicitly replace an unused demo roster. Never creates or deletes complaints.

Run in Docker with --apply --admin-id ID. Credentials are printed once as JSON;
save the output outside version control and share with the intended testers.
"""
import argparse
import json
import secrets

from geoalchemy2 import WKTElement
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core.categories import CATEGORIES
from app.core.security import hash_secret
from app.db.session import get_engine
from app.models import Admin, ComplaintAssignment, Department, Resolution, Worker, Zone

ROSTER = [
    ("Rahul G", "Zone A", "Sanitation", (75.870, 17.675)),
    ("Amit P", "Zone A", "Public Works Department", (75.885, 17.685)),
    ("Sneha K", "Zone A", "Electrical Department", (75.898, 17.672)),
    ("Pooja M", "Zone B", "Sanitation", (75.925, 17.675)),
    ("Vishal S", "Zone B", "Encroachments Department", (75.942, 17.685)),
    ("Neha J", "Zone B", "Public Health & Veterinary", (75.955, 17.672)),
    ("Sagar D", "Zone C", "Public Works Department", (75.875, 17.640)),
    ("Priya B", "Zone C", "Electrical Department", (75.895, 17.648)),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--admin-id", required=True, type=int)
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps([(n, z, d) for n, z, d, _ in ROSTER], indent=2))
        return
    credentials = []
    with Session(get_engine()) as db, db.begin():
        db.execute(text("LOCK TABLE worker, complaint_assignment, resolution IN EXCLUSIVE MODE"))
        if db.scalar(select(func.count()).select_from(ComplaintAssignment)) or db.scalar(
            select(func.count()).select_from(Resolution)
        ):
            raise RuntimeError("Worker history exists. Refusing to delete referenced workers.")
        admin = db.get(Admin, args.admin_id)
        if not admin:
            raise RuntimeError("Admin not found")
        departments = {d.name: d.id for d in db.scalars(select(Department))}
        zones = {z.name: z.id for z in db.scalars(select(Zone))}
        required = {c.department_name for c in CATEGORIES.values()}
        assert required == {row[2] for row in ROSTER}
        assert required <= departments.keys()
        assert {"Zone A", "Zone B", "Zone C"} <= zones.keys()
        current = {(w.name, w.zone_id, w.department_id) for w in db.scalars(select(Worker))}
        expected = {(name, zones[zone], departments[dept]) for name, zone, dept, _ in ROSTER}
        if current == expected:
            admin.is_central = True
            admin.full_name = "Central Admin"
            print(json.dumps({"status": "Roster already installed; PINs unchanged"}))
            return
        db.execute(delete(Worker))
        for index, (name, zone, department, (lon, lat)) in enumerate(ROSTER, start=1):
            phone = f"+9190000101{index:02d}"
            pin = f"{secrets.randbelow(10000):04d}"
            db.add(Worker(name=name, phone=phone, pin_hash=hash_secret(pin),
                          department_id=departments[department], zone_id=zones[zone],
                          base_location=WKTElement(f"POINT({lon} {lat})", srid=4326),
                          is_active=True))
            credentials.append(dict(name=name, phone=phone, pin=pin, zone=zone,
                                    department=department))
        admin.is_central = True
        admin.full_name = "Central Admin"
        db.flush()
        assert db.scalar(select(func.count()).select_from(Worker)) == 8
        assert db.scalar(select(func.count()).select_from(Worker).where(
            Worker.zone_id == zones.get("Zone D")
        )) == 0
    print(json.dumps(credentials, indent=2))


if __name__ == "__main__":
    main()
