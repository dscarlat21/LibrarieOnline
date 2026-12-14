"""Configurează PostgreSQL portabil și datele demo, fără parole în Git sau terminal."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / '.local'
sys.path.insert(0, str(ROOT / '.local-packages'))
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from dotenv import dotenv_values
import psycopg
from psycopg import sql


def command(*args):
    result = subprocess.run([str(arg) for arg in args], check=False,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if result.returncode:
        raise RuntimeError(f'Comanda {Path(str(args[0])).name} a esuat ({result.returncode}).')


def main():
    LOCAL.mkdir(exist_ok=True)
    pg_bin = LOCAL / 'pgsql' / 'bin'
    if not (pg_bin / 'pg_ctl.exe').exists():
        raise RuntimeError('Lipseste PostgreSQL portabil din .local/pgsql. Vezi README pentru instalarea standard sau Docker.')
    env_file = ROOT / '.env'
    if not env_file.exists():
        content = (ROOT / '.env.example').read_text(encoding='utf-8')
        content = content.replace('DJANGO_SECRET_KEY=\n', f'DJANGO_SECRET_KEY={secrets.token_urlsafe(48)}\n')
        content = content.replace('POSTGRES_PASSWORD=schimba-parola-locala', f'POSTGRES_PASSWORD={secrets.token_urlsafe(32)}')
        env_file.write_text(content, encoding='utf-8')
    env = dotenv_values(env_file)
    host = env.get('POSTGRES_HOST', '127.0.0.1')
    port = int(env.get('POSTGRES_PORT', '5432'))
    if host != '127.0.0.1':
        raise RuntimeError('Configurarea portabila este permisa numai pe 127.0.0.1.')
    data = LOCAL / 'pgdata'
    admin_file = LOCAL / 'postgres-admin.json'
    if not (data / 'PG_VERSION').exists():
        if data.exists() and any(data.iterdir()):
            raise RuntimeError('Directorul PostgreSQL contine date. Nu va fi suprascris.')
        password = secrets.token_urlsafe(32)
        admin_file.write_text(json.dumps({'password': password}), encoding='utf-8')
        password_file = LOCAL / 'initdb-password.tmp'
        try:
            password_file.write_text(password, encoding='ascii')
            command(pg_bin / 'initdb.exe', '-D', data, '-U', 'postgres',
                    '--pwfile', password_file, '--auth-host=scram-sha-256',
                    '--auth-local=scram-sha-256', '--encoding=UTF8', '--locale=C')
        finally:
            password_file.unlink(missing_ok=True)
    status = subprocess.run([str(pg_bin / 'pg_ctl.exe'), 'status', '-D', str(data)],
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if status.returncode != 0:
        command(pg_bin / 'pg_ctl.exe', 'start', '-D', data, '-l', LOCAL / 'postgres.log',
                '-o', f'-h 127.0.0.1 -p {port}', '-w', '-t', '30')
    admin_password = json.loads(admin_file.read_text(encoding='utf-8'))['password']
    username = env['POSTGRES_USER']
    db_name = env['POSTGRES_DB']
    # CREATEDB este necesar numai pentru baza temporara a testelor locale.
    with psycopg.connect(host=host, port=port, user='postgres', password=admin_password,
                         dbname='postgres', autocommit=True) as conn:
        if not conn.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (username,)).fetchone():
            conn.execute(sql.SQL('CREATE ROLE {} LOGIN CREATEDB PASSWORD {}').format(
                sql.Identifier(username), sql.Literal(env['POSTGRES_PASSWORD'])))
        if not conn.execute('SELECT 1 FROM pg_database WHERE datname=%s', (db_name,)).fetchone():
            conn.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(db_name), sql.Identifier(username)))
    for key, value in env.items():
        if value is not None:
            os.environ[key] = value
    os.environ.pop('USE_SQLITE_FOR_TESTS', None)
    os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
    import django
    django.setup()
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    call_command('migrate', interactive=False)
    call_command('seed_demo')
    User = get_user_model()
    if not User.objects.filter(username='admin').exists():
        password = secrets.token_urlsafe(18)
        User.objects.create_superuser(username='admin', email='admin@example.invalid', password=password)
        (ROOT / '.local-credentials.txt').write_text(
            'Cont local de dezvoltare — nu publica acest fisier.\n'
            'URL: http://127.0.0.1:8000/admin/\n'
            f'Utilizator: admin\nParola: {password}\n', encoding='utf-8')
        print('Contul admin a fost creat. Datele sunt in .local-credentials.txt (exclus din Git).')
    (LOCAL / 'runtime.json').write_text(json.dumps({'python': sys.executable}), encoding='utf-8')
    print('PostgreSQL local este pregatit. Baza de date si parolele sunt excluse din Git.')


if __name__ == '__main__':
    main()
