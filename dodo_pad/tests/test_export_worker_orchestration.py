import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        source = root / "source.wav"; source.write_bytes(b"placeholder")
        snapshot = {
            "title": "Test",
            "sample_rate": 48000,
            "source_audio": str(source),
            "lead_events": [{"start_frame": 0, "end_frame": 12000, "midi_note": 60}],
            "tempo_bpm": None,
        }
        spec = {"kind": "midi", "destination": str(root / "out.mid"), "overwrite": False}
        sp=root/"snapshot.json"; ep=root/"spec.json"; sp.write_text(json.dumps(snapshot)); ep.write_text(json.dumps(spec))
        env=dict(os.environ); env["PYTHONPATH"]=str(Path(__file__).resolve().parents[2])
        main_py=Path(__file__).resolve().parents[2]/"main.py"
        result=subprocess.run([sys.executable,str(main_py),"--export-worker",str(sp),str(ep)],env=env,cwd=root,text=True,capture_output=True)
        assert result.returncode == 0, result.stderr
        assert (root/"out.mid").is_file()
        result2=subprocess.run([sys.executable,str(main_py),"--export-worker",str(sp),str(ep)],env=env,cwd=root,text=True,capture_output=True)
        assert result2.returncode != 0


if __name__ == "__main__":
    main()
