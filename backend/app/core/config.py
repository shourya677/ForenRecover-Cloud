from pathlib import Path

from backend.app.core.deployment_config import load_settings

PROJECT_ROOT = Path(__file__).resolve().parents[3]

LAB_ROOT = load_settings().runtime_root
DATABASE_PATH = LAB_ROOT / "database" / "forenrecover.db"
EVIDENCE_VAULT = LAB_ROOT / "evidence_vault"
SYNTHETIC_CASES = LAB_ROOT / "synthetic_cases"
BACKUP_REPOSITORY = LAB_ROOT / "backup_repository"
CLEAN_ROOM = LAB_ROOT / "clean_room"
RESTIC_EXECUTABLE = PROJECT_ROOT / ".tools" / "restic.exe"

MAX_EVIDENCE_SIZE = 50 * 1024 * 1024
APPLICATION_NAME = "ForenRecover"
APPLICATION_VERSION = "1.0.0"
