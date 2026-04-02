"""
NeXusMUDBOT - Build Script
Compiles the bot into a distributable folder using PyInstaller.

Output: dist/NeXusMUDBOT-VERSION/
  NeXusMUDBOT(.exe)        - main bot (normal + headless modes)
  NeXusMUDBOT-setup(.exe)  - interactive setup wizard

Usage:
    python build.py           # Full build
    python build.py --clean   # Delete build/ and dist/ first, then build

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import os
import shutil
import subprocess
import sys


def get_version() -> str:
    """Read VERSION from the spec file so build.py and the spec always agree."""
    spec = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nexusmudbot.spec')
    with open(spec, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('VERSION'):
                return line.split('=')[1].strip().strip("'\"")
    return 'unknown'


def main():
    """Run PyInstaller with nexusmudbot.spec and report the output location."""
    parser = argparse.ArgumentParser(description='Build NeXusMUDBOT executables.')
    parser.add_argument('--clean', action='store_true', help='Clean build artifacts before building')
    args = parser.parse_args()

    if args.clean:
        for folder in ('build', 'dist'):
            if os.path.exists(folder):
                print(f"Removing {folder}/ ...")
                shutil.rmtree(folder)

    print("Building NeXusMUDBOT ...")
    print()

    result = subprocess.run(
        [sys.executable, '-m', 'PyInstaller', 'nexusmudbot.spec', '--noconfirm'],
        cwd = os.path.dirname(os.path.abspath(__file__)),
    )

    if result.returncode != 0:
        print()
        print("Build FAILED. See output above for details.")
        sys.exit(1)

    version = get_version()
    dist = os.path.abspath(os.path.join('dist', f'NeXusMUDBOT-{version}'))
    print()
    print("=" * 60)
    print(f"Build complete!  v{version}")
    print(f"Output folder: {dist}")
    print()
    print(f"To distribute: zip the dist/NeXusMUDBOT-{version}/ folder.")
    print()
    print("First-time setup:")
    print("  NeXusMUDBOT-setup    <- run this first to create config.cfg")
    print()
    print("Start the bot:")
    print("  NeXusMUDBOT                   <- opens browser automatically")
    print("  NeXusMUDBOT --headless        <- headless, open browser manually")
    print("=" * 60)


if __name__ == '__main__':
    main()
