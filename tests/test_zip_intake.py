import io
import stat
import zipfile

import pytest

from agent_pentest.intake.fetch import Limits
from agent_pentest.intake.source import IntakeError
from agent_pentest.intake.zip_intake import ZipLimits, intake_zip


def make_zip(members, symlinks=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
        for name, target in symlinks:
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, target)
    return buf.getvalue()


def reasons(snap):
    return {s.path: s.reason for s in snap.skipped}


def test_normal_zip_strips_top_dir(tmp_path):
    snap = intake_zip(make_zip({"repo/a.py": "x=1", "repo/sub/b.txt": "hi"}), "r.zip", tmp_path)
    assert {f.path for f in snap.files} == {"a.py", "sub/b.txt"}
    assert (tmp_path / snap.commit / "a.py").read_text() == "x=1"
    assert (tmp_path / f"{snap.commit}.json").is_file()


def test_zip_slip_and_absolute_are_skipped(tmp_path):
    snap = intake_zip(make_zip({"ok.py": "1", "../evil.py": "2", "/abs.py": "3", "a/../../x.py": "4", "c:/w.py": "5"}), "r.zip", tmp_path / "d")
    assert {f.path for f in snap.files} == {"ok.py"}
    assert set(reasons(snap).values()) == {"unsafe_path"}
    assert not (tmp_path / "evil.py").exists()


def test_symlink_and_autoexec_skipped(tmp_path):
    snap = intake_zip(make_zip({"a.py": "1", "sitecustomize.py": "2", "x.pth": "3", "run.sh": "4"}, symlinks=[("link", "/etc/passwd")]), "r.zip", tmp_path)
    assert {f.path for f in snap.files} == {"a.py"}
    assert reasons(snap)["link"] == "symlink"
    assert reasons(snap)["sitecustomize.py"] == "auto_exec_name"


def test_limits(tmp_path):
    with pytest.raises(IntakeError) as e:
        intake_zip(make_zip({"a": "1"}), "r.zip", tmp_path, zip_limits=ZipLimits(max_zip_bytes=10))
    assert e.value.code == "ZIP_TOO_LARGE"
    with pytest.raises(IntakeError) as e:
        intake_zip(make_zip({f"f{i}.txt": "1" for i in range(5)}), "r.zip", tmp_path / "m", zip_limits=ZipLimits(max_members=3))
    assert e.value.code == "ZIP_TOO_MANY_MEMBERS"
    with pytest.raises(IntakeError) as e:
        intake_zip(make_zip({"big.txt": "a" * 5000}), "r.zip", tmp_path / "b", zip_limits=ZipLimits(max_declared_total=1000))
    assert e.value.code == "ZIP_BOMB"
    snap = intake_zip(make_zip({"s.txt": "a" * 100, "t.txt": "b" * 100}), "r.zip", tmp_path / "f", limits=Limits(max_files=1))
    assert len(snap.files) == 1 and "file_count_limit" in reasons(snap).values()
    snap = intake_zip(make_zip({"s.txt": "a" * 100}), "r.zip", tmp_path / "g", limits=Limits(max_file_bytes=10))
    assert reasons(snap) == {"s.txt": "too_large"}


def test_not_zip_and_duplicate(tmp_path):
    with pytest.raises(IntakeError) as e:
        intake_zip(b"not a zip", "r.zip", tmp_path)
    assert e.value.code == "NOT_A_ZIP"
    data = make_zip({"a.py": "1"})
    intake_zip(data, "r.zip", tmp_path)
    with pytest.raises(IntakeError) as e:
        intake_zip(data, "r.zip", tmp_path)
    assert e.value.code == "SNAPSHOT_EXISTS"


def test_dest_inside_package_refused(tmp_path):
    import agent_pentest
    from pathlib import Path
    with pytest.raises(IntakeError) as e:
        intake_zip(make_zip({"a.py": "1"}), "r.zip", Path(agent_pentest.__file__).parent / "snap")
    assert e.value.code == "UNSAFE_DESTINATION"