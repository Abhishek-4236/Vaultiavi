"""Exercise the running application with a new test account. Creates persistent test records."""
import argparse
import secrets
import time

import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8000/api/v1')
    parser.add_argument('--url', required=True)
    args = parser.parse_args()
    base = args.base.rstrip('/')
    session = requests.Session()

    def call(method, path, **kwargs):
        response = session.request(method, base + path, timeout=30, **kwargs)
        if not response.ok:
            raise RuntimeError(f'{method} {path}: HTTP {response.status_code}')
        return response.json() if response.content else None

    email = f'workflow-test-{secrets.token_hex(8)}@example.test'
    password = secrets.token_urlsafe(24)
    call('POST', '/auth/register', json={'email': email, 'password': password})
    login = call('POST', '/auth/login', json={'email': email, 'password': password})
    session.headers['Authorization'] = 'Bearer ' + login['access_token']
    job = call('POST', '/videos/link', json={'url': args.url, 'analyze_visuals': False})
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        result = call('GET', f"/jobs/{job['job_id']}")
        if result['status'] in ('completed', 'failed'):
            break
        time.sleep(2)
    else:
        raise RuntimeError('Job did not finish within five minutes')
    if result['status'] != 'completed':
        raise RuntimeError('Processing failed: ' + str(result.get('error')))
    video_id = result['video_id']
    video = call('GET', f'/videos/{video_id}')
    resources = call('GET', f'/videos/{video_id}/resources')
    call('GET', '/stats')
    search = call('GET', '/search', params={'q': resources[0]['name'] if resources else 'video'})
    if resources:
        call('GET', f"/resources/{resources[0]['id']}")
    print(f"Completed video {video_id}; summary present: {bool(video.get('summary'))}; "
          f"resources: {len(resources)}; search count: {search.get('count')}; "
          f"steps: {video.get('processing_steps')}")
    print('A test account and its records remain in the configured database.')


if __name__ == '__main__':
    main()
