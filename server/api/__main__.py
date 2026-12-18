"""Read-only HTTP API for inspecting the configured PostgreSQL database."""
import argparse
import json
from wsgiref.simple_server import make_server

from server.db.load import connection


def _json_response(start_response, status, payload, extra_headers=()):
    body = json.dumps(payload).encode('utf-8')
    headers = [
        ('Content-Type', 'application/json; charset=utf-8'),
        *extra_headers,
        ('Content-Length', str(len(body))),
    ]
    start_response(status, headers)
    return [body]


def _fetch_meetings():
    with connection() as db:
        cursor = db.execute('SELECT * FROM meetings ORDER BY meeting_key')
        if cursor.description is None:
            return []
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def application(environ, start_response):
    if environ.get('PATH_INFO') != '/meetings':
        return _json_response(start_response, '404 Not Found', {'error': 'Not found'})
    if environ.get('REQUEST_METHOD') != 'GET':
        return _json_response(start_response, '405 Method Not Allowed', {'error': 'Use GET'}, [('Allow', 'GET')])
    try:
        payload = _fetch_meetings()
    except Exception:
        # Driver errors may contain connection details; never expose them.
        return _json_response(start_response, '503 Service Unavailable', {'error': 'Database unavailable'})
    return _json_response(start_response, '200 OK', payload)


def main():
    parser = argparse.ArgumentParser(description='Serve the read-only meetings API')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    with make_server(args.host, args.port, application) as httpd:
        print(f'Meetings API: http://{args.host}:{args.port}/meetings', flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
