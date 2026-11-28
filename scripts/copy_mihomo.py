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
    mapping = ['# Mihomo 文件来源', '', '序号对应配置中 sub-urls 的顺序。', '', '| 文件 | 来源目录 | 订阅序号 |', '| --- | --- | --- |']
    for subscription_index, directory in sorted(directories):
        source = directory / 'mihomo.yaml'
        if not source.is_file():
            print(f'{directory.name}/mihomo.yaml not found; skipping', flush=True)
            continue
        count += 1
        destination = root / f'mihomo_{count}.yaml'
        shutil.copyfile(source, destination)
        mapping.append(f'| {destination.name} | {directory.name}/mihomo.yaml | {subscription_index} |')
        print(f'Copied {directory.name}/mihomo.yaml to {destination.name}', flush=True)
    if count == 0:
        mapping.append('| 无 | 无 | 无 |')
    (root / 'mihomo.md').write_text('\n'.join(mapping) + '\n', encoding='utf-8')
    print(f'Prepared {count} Mihomo files for upload', flush=True)
    return count


if __name__ == '__main__':
    root = os.environ.get('SUBSCHECK_OUTPUT_DIR')
    if not root or not Path(root).is_dir():
        raise SystemExit('Subscription output directory is missing')
    copy_mihomo(Path(root))
