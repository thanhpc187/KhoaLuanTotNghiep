"""Launch only with .venv Python -I, from the project directory."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if sys.flags.isolated:
    sys.path.extend([str(ROOT), str(ROOT / "src")])

if __name__ == "__main__":
    if not sys.flags.isolated or sys.argv[1:] not in ([], ["--run"]):
        sys.exit(r"Usage: .\.venv\Scripts\python.exe -I -B -X utf8 .\scripts\run_benign_v4.py [--run]")
    from tools.v4_session import main
    try:
        sys.exit(main(bool(sys.argv[1:])))
    except (KeyboardInterrupt, Exception) as exc:
        print("Dừng phiên, không tự thử lại.", type(exc).__name__)
        sys.exit(2)
