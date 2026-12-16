"""Persistent foreground helper for the VS Code adapter. Run with -I -B -u."""
from pathlib import Path
import sys


if __name__ == "__main__":
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from foreground_mcp import main
        if len(sys.argv) != 3 or sys.argv[1] != "--kit-root":
            raise ValueError
        root = Path(sys.argv[2])
        if not root.is_absolute() or len(root.drive) != 2 or root.drive[1] != ":":
            raise ValueError
        root = root.resolve(strict=True)
        if len(root.drive) != 2 or not root.is_dir():
            raise ValueError
        code = main(extension=True, kit_root=root)
    except BaseException:
        code = 1
    raise SystemExit(code)
