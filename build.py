"""
NeXusMUDBOT - Build Script
Compiles the bot into a distributable folder using PyInstaller.

Output: dist/NeXusMUDBOT/
  NeXusMUDBOT(.exe)        - main bot (normal + headless modes)
  NeXusMUDBOT-setup(.exe)  - interactive setup wizard

Usage:
    python build.py           # Full build
    python build.py --clean   # Delete build/ and dist/ first, then build

Version: 2026.03.30 2:30A
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import os
import shutil
import subprocess
import sys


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

    dist = os.path.abspath(os.path.join('dist', 'NeXusMUDBOT'))
    print()
    print("=" * 60)
    print("Build complete!")
    print(f"Output folder: {dist}")
    print()
    print("To distribute: zip the dist/NeXusMUDBOT/ folder.")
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
