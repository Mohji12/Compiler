#!/usr/bin/env python3
"""Seed approved Python package catalogue + default runtimes."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.session import SessionLocal
from app.db.models import Package, PackageApprovalStatus, PackageVersion
from app.services.package_service import ensure_default_runtimes, normalize_package_name
from sqlalchemy import select

# Curated catalogue: metadata aligned with PyPI project pages.
# Versions chosen for Python 3.8 compatibility. Wheels are NOT downloaded here.
CATALOGUE = [
    {
        "name": "numpy",
        "summary": "Fundamental package for array computing in Python",
        "description": "NumPy is the fundamental package for scientific computing with Python.",
        "home_page": "https://numpy.org/",
        "versions": [
            {"version": "1.24.4", "requires_python": ">=3.8", "deps": []},
            {"version": "1.23.5", "requires_python": ">=3.8", "deps": []},
        ],
    },
    {
        "name": "pandas",
        "summary": "Powerful data structures for data analysis",
        "description": "pandas is a fast, powerful, flexible and easy to use open source data analysis tool.",
        "home_page": "https://pandas.pydata.org/",
        "versions": [
            {
                "version": "2.0.3",
                "requires_python": ">=3.8",
                "deps": ["numpy>=1.20.3", "python-dateutil>=2.8.2", "pytz>=2020.1"],
            },
            {
                "version": "1.5.3",
                "requires_python": ">=3.8",
                "deps": ["numpy>=1.20.3", "python-dateutil>=2.8.1", "pytz>=2020.1"],
            },
        ],
    },
    {
        "name": "matplotlib",
        "summary": "Python plotting package",
        "description": "Matplotlib is a comprehensive library for creating static, animated, and interactive visualizations.",
        "home_page": "https://matplotlib.org/",
        "versions": [
            {"version": "3.7.5", "requires_python": ">=3.8", "deps": ["numpy>=1.20"]},
        ],
    },
    {
        "name": "scipy",
        "summary": "Fundamental algorithms for scientific computing",
        "description": "SciPy provides algorithms for optimization, integration, interpolation, eigenvalue problems, and more.",
        "home_page": "https://scipy.org/",
        "versions": [
            {"version": "1.10.1", "requires_python": ">=3.8,<3.12", "deps": ["numpy>=1.19.5"]},
        ],
    },
    {
        "name": "scikit-learn",
        "summary": "A set of python modules for machine learning",
        "description": "Simple and efficient tools for predictive data analysis.",
        "home_page": "https://scikit-learn.org/",
        "versions": [
            {
                "version": "1.3.2",
                "requires_python": ">=3.8",
                "deps": ["numpy>=1.17.3", "scipy>=1.5.0", "joblib>=1.1.1", "threadpoolctl>=2.0.0"],
            },
        ],
    },
    {
        "name": "seaborn",
        "summary": "Statistical data visualization",
        "description": "Seaborn is a Python visualization library based on matplotlib.",
        "home_page": "https://seaborn.pydata.org/",
        "versions": [
            {
                "version": "0.13.2",
                "requires_python": ">=3.8",
                "deps": ["numpy>=1.20", "pandas>=1.2", "matplotlib>=3.4"],
            },
        ],
    },
    {
        "name": "biopython",
        "summary": "Freely available tools for biological computation",
        "description": "Biopython is a set of freely available tools for biological computation written in Python.",
        "home_page": "https://biopython.org/",
        "versions": [
            {"version": "1.83", "requires_python": ">=3.8", "deps": []},
        ],
    },
    {
        "name": "requests",
        "summary": "Python HTTP for Humans",
        "description": "Requests is an elegant and simple HTTP library for Python.",
        "home_page": "https://requests.readthedocs.io/",
        "versions": [
            {
                "version": "2.31.0",
                "requires_python": ">=3.7",
                "deps": [
                    "charset-normalizer>=2,<4",
                    "idna>=2.5,<4",
                    "urllib3>=1.21.1,<3",
                    "certifi>=2017.4.17",
                ],
            },
        ],
    },
    {
        "name": "sympy",
        "summary": "Computer algebra system (CAS) in Python",
        "description": "SymPy is a Python library for symbolic mathematics.",
        "home_page": "https://www.sympy.org/",
        "versions": [
            {"version": "1.12", "requires_python": ">=3.8", "deps": ["mpmath>=0.19"]},
        ],
    },
    {
        "name": "pillow",
        "summary": "Python Imaging Library (fork)",
        "description": "Pillow is the friendly PIL fork for opening, manipulating, and saving images.",
        "home_page": "https://python-pillow.org/",
        "versions": [
            {"version": "10.2.0", "requires_python": ">=3.8", "deps": []},
        ],
    },
]


def main() -> int:
    db = SessionLocal()
    try:
        ensure_default_runtimes(db)
        created = 0
        for entry in CATALOGUE:
            name = entry["name"]
            normalized = normalize_package_name(name)
            pkg = db.scalar(select(Package).where(Package.normalized_name == normalized))
            if pkg is None:
                pkg = Package(
                    name=name,
                    normalized_name=normalized,
                    summary=entry["summary"],
                    description=entry["description"],
                    home_page=entry["home_page"],
                    approval_status=PackageApprovalStatus.approved.value,
                    is_active=True,
                    pypi_project_url=f"https://pypi.org/project/{name}/",
                )
                db.add(pkg)
                db.flush()
                created += 1
            else:
                # Preserve administrator revoke/block decisions — never re-approve.
                if pkg.approval_status != PackageApprovalStatus.blocked.value:
                    pkg.summary = entry["summary"]
                    pkg.description = entry["description"]
                    pkg.home_page = entry["home_page"]
                    pkg.is_active = True
                    db.add(pkg)

            for ver in entry["versions"]:
                existing = next((v for v in pkg.versions if v.version == ver["version"]), None)
                if existing is None:
                    # reload versions if new package
                    db.flush()
                    existing = db.scalar(
                        select(PackageVersion).where(
                            PackageVersion.package_id == pkg.id,
                            PackageVersion.version == ver["version"],
                        )
                    )
                if existing is None:
                    db.add(
                        PackageVersion(
                            package_id=pkg.id,
                            version=ver["version"],
                            requires_python=ver.get("requires_python"),
                            approval_status=PackageApprovalStatus.approved.value,
                            is_yanked=False,
                            os_compatibility="manylinux / any (catalogue metadata only)",
                            dependencies_json={"requires": ver.get("deps") or []},
                            notes="Catalogue entry only — wheel not cached; not installed into Judge0.",
                        )
                    )
                else:
                    # Do not re-approve revoked/blocked versions.
                    if existing.approval_status != PackageApprovalStatus.blocked.value:
                        existing.dependencies_json = {"requires": ver.get("deps") or []}
                        db.add(existing)


        db.commit()
        print(f"Catalogue ready. New packages created: {created}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
