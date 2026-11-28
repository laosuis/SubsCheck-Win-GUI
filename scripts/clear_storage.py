"""Remove existing objects under this run's subscription prefixes."""
import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


def request(url, method, headers, body):
    data = json.dumps(body).encode('utf-8')
    req = Request(url, data=data, headers={**headers, 'Content-Type': 'application/json'}, method=method)
    with urlopen(req, timeout=60) as response:
        return json.load(response)


def clear_prefix(base, bucket, headers, prefix):
    paths = []
    pending = [prefix]
    while pending:
        current = pending.pop()
        offset = 0
        while True:
            page = request(f'{base}/storage/v1/object/list/{bucket}', 'POST', headers,
                           {'prefix': current, 'limit': 1000, 'offset': offset,
                            'sortBy': {'column': 'name', 'order': 'asc'}})
            for entry in page:
                path = f"{current}/{entry['name']}"
                if entry.get('id') is None:
                    pending.append(path)
                else:
                    paths.append(path)
            if len(page) < 1000:
                break
            offset += len(page)
    for start in range(0, len(paths), 1000):
        request(f'{base}/storage/v1/object/{bucket}', 'DELETE', headers,
                {'prefixes': paths[start:start + 1000]})
    print(f'Cleared {len(paths)} objects under {prefix}/', flush=True)


def main():
    base = os.environ['SUPABASE_URL'].rstrip('/')
    bucket = quote(os.environ['SUPABASE_STORAGE_BUCKET'], safe='')
    key = os.environ['SUPABASE_SECRET_KEY']
    headers = {'apikey': key}
    if key.startswith('eyJ'):
        headers['Authorization'] = f'Bearer {key}'
    root = Path(os.environ['SUBSCHECK_OUTPUT_DIR'])
    for directory in sorted(root.iterdir()):
        if directory.is_dir() and directory.name.startswith('sub-') and directory.name[4:].isdigit():
            clear_prefix(base, bucket, headers, f'SubsCheck/{directory.name}')


if __name__ == '__main__':
    main()
