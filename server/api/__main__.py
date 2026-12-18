"""Read-only HTTP API for inspecting the configured PostgreSQL database."""
import argparse
import json
from wsgiref.simple_server import make_server

from server.db.load import connection


def application(environ, start_response):
    headers = [('Content-Type', 'application/json; charset=utf-8')]
    if environ.get('PATH_INFO') != '/meetings':
        status, payload = '404 Not Found', {'error': 'Not found'}
    elif environ.get('REQUEST_METHOD') != 'GET':
        status, payload = '405 Method Not Allowed', {'error': 'Use GET'}
        headers.append(('Allow', 'GET'))
    else:
        try:
            with connection() as db:
                cursor = db.execute('SELECT * FROM meetings ORDER BY meeting_key')
                columns = [column[0] for column in cursor.description]
                payload = [dict(zip(columns, row)) for row in cursor.fetchall()]
            status = '200 OK'
        except Exception:
            # Driver errors may contain connection details; never expose them.
            status, payload = '503 Service Unavailable', {'error': 'Database unavailable'}
    body = json.dumps(payload).encode('utf-8')
    headers.append(('Content-Length', str(len(body))))
    start_response(status, headers)
    return [body]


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
