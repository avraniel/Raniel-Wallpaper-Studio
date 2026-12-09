from pathlib import Path
import subprocess

import PySide6


if __name__ == "__main__":
    qml = Path(__file__).resolve().parent / "studio" / "qml"
    compiler = Path(PySide6.__file__).parent / "qsb.exe"
    for name in ("slice.frag", "transition.frag", "radial.frag"):
        source = qml / name
        output = qml / f"{name}.qsb"
        inputs = (source, compiler, Path(__file__))
        if output.is_file() and all(output.stat().st_mtime_ns >= path.stat().st_mtime_ns for path in inputs):
            continue
        subprocess.run(
            [str(compiler), "--glsl", "300 es,330", "--hlsl", "50",
             "-o", str(output), str(source)],
            check=True,
        )
