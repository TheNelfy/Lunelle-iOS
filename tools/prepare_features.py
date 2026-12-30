#!/usr/bin/env python3
"""Apply the Lunelle v1 feature overlays after the original pinned preparation."""
import argparse
import subprocess
from pathlib import Path
from apply_icons import apply as apply_icons
from apply_settings_backup import apply as apply_settings_backup


def main(root):
    root = root.resolve()
    patch = Path(__file__).resolve().parent / 'patches/lunelle-formatting.patch'
    subprocess.run(['git', '-C', str(root), 'apply', '--check', str(patch)], check=True)
    apply_icons(root)
    apply_settings_backup(root)
    subprocess.run(['git', '-C', str(root), 'apply', str(patch)], check=True)
    print('Lunelle v1 feature sources prepared')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    main(p.parse_args().source)
