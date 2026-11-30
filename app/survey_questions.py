"""Shared survey schema and server-side answer validation."""

from datetime import date, time
from urllib.parse import urlsplit
import re
import base64
from decimal import Decimal, InvalidOperation
from email_validator import validate_email, EmailNotValidError

ANSWER_TYPES = {
    'text': 'Short answer', 'textarea': 'Long answer', 'rating': 'Rating (1-5)',
    'radio': 'Single choice', 'checkbox': 'Multiple choice', 'select': 'Dropdown',
    'yes_no': 'Yes / No', 'likert': 'Agreement scale (1-5)', 'likert7': 'Agreement scale (1-7)',
    'rating10': 'Rating (1-10)', 'nps': 'Recommendation (0-10)', 'number': 'Number', 'date': 'Date', 'email': 'Email address',
    'time': 'Time', 'url': 'Website address', 'phone': 'Phone number',
    'slider': 'Slider (0-100)', 'consent': 'Acknowledgement checkbox',
    'ranking': 'Rank choices', 'matrix': 'Multiple choice grid',
    'matrix_multi': 'Checkbox grid',
    'file': 'File upload (PDF / Word, up to 5 MB)',
}
CHOICE_TYPES = {'radio', 'checkbox', 'select', 'ranking', 'matrix', 'matrix_multi'}
GRID_TYPES = {'matrix', 'matrix_multi'}


def question_metadata(form, index):
    def value(name):
        values = form.getlist(name + '[]')
        return values[index].strip() if index < len(values) else ''
    return {name: value(name) for name in ('section', 'subsection')} | {
        'options': list(dict.fromkeys(line.strip() for line in value('question_options').splitlines() if line.strip())),
        'rows': list(dict.fromkeys(line.strip() for line in value('question_rows').splitlines() if line.strip())),
    }


def validate_question(question):
    if any(len(question.get(name, '')) > 150 for name in ('section', 'subsection')):
        return 'Keep section and subsection names within 150 characters.'
    if question['type'] in CHOICE_TYPES:
        options = question.get('options', [])
        if not 2 <= len(options) <= 50 or any(len(option) > 255 for option in options):
            return 'Choice questions need 2 to 50 distinct options, each within 255 characters.'
    if question['type'] in GRID_TYPES:
        rows = question.get('rows', [])
        if not 1 <= len(rows) <= 30 or any(len(row) > 255 for row in rows):
            return 'Grid questions need 1 to 30 rows, each within 255 characters.'


def answer_value(form, index, question, files=None):
    name = f'question_{index}'
    if question['type'] == 'file':
        from app.ethics_production_app.utils.document_files import read_validated_upload
        data, filename = read_validated_upload(files.get(name) if files is not None else None, 5 * 1024 * 1024)
        return {'filename': filename, 'size': len(data), 'data': base64.b64encode(data).decode('ascii')} if data else None
    if question['type'] in GRID_TYPES:
        return {row: (form.getlist(f'{name}_row_{i}') if question['type'] == 'matrix_multi' else form.get(f'{name}_row_{i}', ''))
                for i, row in enumerate(question.get('rows', []))}
    if question['type'] == 'ranking':
        values = form.getlist(name)
        return values if any(values) else []
    return form.getlist(name) if question['type'] == 'checkbox' else (form.get(name) or '').strip()


def validate_answer(question, answer):
    kind = question['type']
    if question.get('required') and not answer:
        return 'Please answer all required questions.'
    if not answer:
        return None
    if kind == 'file':
        return None
    if kind in GRID_TYPES:
        rows = question.get('rows', [])
        if not isinstance(answer, dict) or set(answer) != set(rows):
            return 'Use the rows provided in the grid.'
        for row in rows:
            values = answer[row] if isinstance(answer[row], list) else [answer[row]] if answer[row] else []
            if question.get('required') and not values:
                return 'Please answer every row in this required grid.'
            if len(values) != len(set(values)) or any(value not in question['options'] for value in values):
                return 'Choose only the options provided for this grid.'
    elif kind == 'ranking':
        if not isinstance(answer, list) or len(answer) != len(question['options']) or set(answer) != set(question['options']):
            return 'Rank every choice once, without duplicates.'
    elif kind in CHOICE_TYPES:
        answers = answer if isinstance(answer, list) else [answer]
        if len(answers) != len(set(answers)) or any(item not in question.get('options', []) for item in answers):
            return 'Choose only the options provided for this question.'
    elif kind in {'rating', 'likert'} and answer not in {'1', '2', '3', '4', '5'}:
        return 'Choose a rating between 1 and 5.'
    elif kind == 'likert7' and answer not in {str(n) for n in range(1, 8)}:
        return 'Choose a value between 1 and 7.'
    elif kind in {'rating10', 'nps'} and answer not in {str(n) for n in range(0 if kind == 'nps' else 1, 11)}:
        return 'Choose a value within the displayed scale.'
    elif kind == 'yes_no' and answer not in {'Yes', 'No'}:
        return 'Choose Yes or No.'
    elif kind == 'consent' and answer != 'Acknowledged':
        return 'Tick the acknowledgement checkbox.'
    elif kind == 'slider' and (not answer.isdigit() or not 0 <= int(answer) <= 100):
        return 'Choose a whole number between 0 and 100.'
    elif kind == 'url':
        try:
            parsed = urlsplit(answer)
            if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                raise ValueError
        except ValueError:
            return 'Enter a website address starting with http:// or https://.'
    elif kind == 'phone' and (not re.fullmatch(r'[+\d() .-]{6,30}', answer) or not 6 <= len(re.sub(r'\D', '', answer)) <= 20):
        return 'Enter a valid phone number.'
    elif kind == 'time':
        try:
            time.fromisoformat(answer)
        except ValueError:
            return 'Enter a valid time.'
    elif kind == 'number':
        try:
            if not Decimal(answer).is_finite():
                raise InvalidOperation
        except InvalidOperation:
            return 'Enter a valid finite number.'
    elif kind == 'date':
        try:
            date.fromisoformat(answer)
        except ValueError:
            return 'Enter a valid date.'
    elif kind == 'email':
        try:
            validate_email(answer, check_deliverability=False)
        except EmailNotValidError:
            return 'Enter a valid email address.'
    if len(str(answer)) > 10000:
        return 'Keep each answer within 10,000 characters.'


def display_answer(answer):
    if isinstance(answer, dict):
        if 'filename' in answer and 'data' in answer:
            return answer['filename']
        return '\n'.join(f'{row}: {display_answer(value)}' for row, value in answer.items())
    return '; '.join(answer) if isinstance(answer, list) else answer
