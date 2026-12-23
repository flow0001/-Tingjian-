"""Install the isolated runtime. Never opens or modifies notes."""
import argparse
from pathlib import Path
import os
import sys
import subprocess
import venv

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--wheels',type=Path,help="local wheel directory instead of PyPI")
    config=parser.parse_args()
    if sys.version_info<(3,11) or sys.platform not in ('win32','darwin'):
        sys.exit("Use Python 3.11+ on macOS or Windows.")
    import tkinter
    folder=Path.home()/'.codex'/'skill-runtimes'/'tingjian-v3'
    if folder.is_symlink() or (folder.exists() and not (folder/'pyvenv.cfg').is_file()):
        sys.exit("Please check the runtime location.")
    if not folder.exists():
        venv.EnvBuilder(with_pip=True).create(folder)
    python=folder/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    options=['--no-index','--find-links',str(config.wheels.resolve())] if config.wheels else []
    subprocess.run([str(python),'-I','-m','pip','--isolated','--disable-pip-version-check','install',
                    '--no-cache-dir','--only-binary=:all:',*options,'cryptography==51.0.1'],check=True)
    subprocess.run([str(python),'-I','-c','import tkinter; from cryptography.hazmat.primitives.ciphers.aead import AESGCM; AESGCM.generate_key(bit_length=256)'],check=True)
    print('Ready:',python)

if __name__ == '__main__':
    main()
