"""Run the core once per subscription, keeping each run's output separate."""
import os
import pathlib
import re
import subprocess
import sys
import time

import yaml


def print_log(path, name, stream, secrets):
    if not path.exists():
        return
    content = path.read_text(encoding='utf-8', errors='replace')
    for secret in secrets:
        if secret:
            content = content.replace(secret, '[REDACTED]')
    content = re.sub(r'https?://[^\s\"\'<>]+', '[URL REDACTED]', content, flags=re.IGNORECASE)
    print(f'--- {name} {stream} ---', flush=True)
    for line in content.splitlines():
        # Prefix every line so core output cannot be interpreted as a workflow command.
        print(f'[{name}] {line}', flush=True)


def main():
    config = yaml.safe_load(os.environ['SUBSCHECK_CONFIG'])
    if not isinstance(config, dict) or not isinstance(config.get('sub-urls'), list) or not config['sub-urls']:
        raise ValueError('sub-urls must be a non-empty YAML list')
    urls = config['sub-urls']
    secrets = list(urls)
    for key, value in config.items():
        if re.search(r'token|password|secret|api-key', str(key), re.IGNORECASE) and isinstance(value, str) and value:
            secrets.append(value)
    if any(not isinstance(url, str) or not url.strip() for url in urls):
        raise ValueError('Each sub-urls entry must be a non-empty string')
    config.pop('cron-expression', None)
    for key, value in {'concurrent': 32, 'check-interval': 120, 'timeout': 4000, 'download-timeout': 10}.items():
        config.setdefault(key, value)
    # Every run has its own local output; concurrent node checks remain configured.
    config['save-method'] = 'local'
    root = pathlib.Path(os.environ['RUNNER_TEMP']) / 'subs-check-results'
    root.mkdir(parents=True, exist_ok=True)
    with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as env_file:
        env_file.write(f'SUBSCHECK_OUTPUT_DIR={root}\n')
    failures = []
    deadline = time.monotonic() + 170 * 60
    for index, url in enumerate(urls, 1):
        name = f'sub-{index:03d}'
        output = root / name
        output.mkdir()
        work = pathlib.Path(os.environ['RUNNER_TEMP']) / f'subs-check-run-{index:03d}'
        work.mkdir()
        config['sub-urls'] = [url]
        config['output-dir'] = str(output)
        config_path = work / 'config.yaml'
        config_path.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding='utf-8')
        stdout = work / 'stdout.log'
        stderr = work / 'stderr.log'
        print(f'Checking {name}', flush=True)
        process = None
        try:
            if time.monotonic() >= deadline:
                raise TimeoutError('Overall check deadline reached')
            with stdout.open('wb') as out, stderr.open('wb') as err:
                process = subprocess.Popen([os.environ['SUBSCHECK_EXE'], '-f', str(config_path)], cwd=work, stdout=out, stderr=err)
                completed = False
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        completed = process.returncode == 0
                        break
                    if stdout.exists() and '下次检查时间' in stdout.read_text(encoding='utf-8', errors='replace'):
                        completed = True
                        break
                    time.sleep(5)
                if not completed:
                    failures.append(name)
                    print(f'{name} failed or timed out', flush=True)
        except Exception as exc:
            failures.append(name)
            print(f'{name} could not start: {type(exc).__name__}', flush=True)
        finally:
            if process and process.poll() is None:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                if process.poll() is None:
                    process.kill()
                process.wait()
            if (output / 'all.yaml').is_file() and not (output / 'mihomo.yaml').is_file():
                if name not in failures:
                    failures.append(name)
                print(f'{name}: all.yaml exists but mihomo.yaml was not generated', flush=True)
            config_path.unlink(missing_ok=True)
            print_log(stdout, name, 'stdout', secrets)
            print_log(stderr, name, 'stderr', secrets)
            (output / 'status.txt').write_text('failed\n' if name in failures else 'completed\n', encoding='utf-8')
    if failures:
        print('Failed subscriptions: ' + ', '.join(failures), flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
