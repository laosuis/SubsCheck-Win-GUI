"""Copy available per-subscription Mihomo files to the upload root."""
import os
from pathlib import Path
import re
import shutil


def copy_mihomo(root):
    directories = []
    for path in root.iterdir():
        match = re.fullmatch(r'sub-(\d+)', path.name)
        if match and path.is_dir():
            directories.append((int(match.group(1)), path))
    count = 0
    for _, directory in sorted(directories):
        source = directory / 'mihomo.yaml'
        if not source.is_file():
            print(f'{directory.name}/mihomo.yaml not found; skipping', flush=True)
            continue
        count += 1
        destination = root / f'mihomo_{count}.yaml'
        shutil.copyfile(source, destination)
        print(f'Copied {directory.name}/mihomo.yaml to {destination.name}', flush=True)
    print(f'Prepared {count} Mihomo files for upload', flush=True)
    return count


if __name__ == '__main__':
    root = os.environ.get('SUBSCHECK_OUTPUT_DIR')
    if not root or not Path(root).is_dir():
        raise SystemExit('Subscription output directory is missing')
    copy_mihomo(Path(root))
