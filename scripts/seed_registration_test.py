"""Seed local acceptance accounts only into the named PostgreSQL test copy."""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[1] / '.env')
# Validate before importing the application, which performs startup schema work.
for key in ('DATABASE_URL', 'ETHICS_DATABASE_URL'):
    url = make_url(os.environ.get(key, 'sqlite://'))
    if (not url.drivername.startswith('postgresql') or
            url.database != 'EthicsMBA_registration_test' or
            url.host not in ('localhost', '127.0.0.1', '::1')):
        raise SystemExit(f'Refusing to seed: {key} must point to local EthicsMBA_registration_test.')
os.environ['MAIL_SERVER'] = ''
os.environ['ALLOW_WORKFLOW_DEMO_SEED'] = 'true'
from app import create_app
from app.workflow_demo import seed_workflow_demo, DEFAULT_WORKFLOW_PASSWORD
app = create_app()
with app.app_context():
    result = seed_workflow_demo()
print('Seed completed in EthicsMBA_registration_test.')
print('Shared demo password:', DEFAULT_WORKFLOW_PASSWORD)
for account in result['accounts']:
    print(account['email'], '| MBA:', account.get('mba_role', 'none'),
          '| Ethics:', account.get('ethics_role', 'none'))
