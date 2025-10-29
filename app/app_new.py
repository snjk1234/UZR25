from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_file
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from sheets_manager import SheetManager
import pandas as pd
import io
import os
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Constants
SECTIONS = [
    "الوسطى", "الرياض", "جدة", "الدمام", "مكة",
    "تبوك", "أبها", "المدينة", "الطائف", "المقر_الرئيسي"
]

FIELDS = [
    'تسلسل', 'الاسم', 'الاسم_الإنجليزي', 'كلمة_السر', 'القسم',
    'اسم المشرف', 'الاتصال', 'ملاحظات'
]

# User roles
ROLES = {
    'admin': ['read', 'write', 'delete', 'manage_users'],
    'editor': ['read', 'write'],
    'viewer': ['read']
}

class User(UserMixin):
    def __init__(self, id, username, role):
        self.id = id
        self.username = username
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    # Here you would typically load the user from your database
    # For now, we'll use a simple implementation
    return User(user_id, "test_user", "admin")

def role_required(roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role not in roles:
                flash('You do not have permission to access this page.')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.route('/')
@login_required
def index():
    return render_template('index.html', sections=SECTIONS)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        # Add your authentication logic here
        user = User(1, username, 'admin')  # Replace with actual user data
        login_user(user)
        return redirect(url_for('index'))
    return render_template('login.html', sections=SECTIONS)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('تم تسجيل الخروج بنجاح')
    return redirect(url_for('login'))

# --- حفظ بيانات جديدة ---
@app.route('/data/<section>/add', methods=['POST'])
@login_required
def add_row(section):
    # التحقق من قسم صحيح
    if section not in SECTIONS:
        return _json_response({'status': 'error', 'message': 'قسم غير صحيح'}, 400)

    try:
        # التحقق من صلاحيات المستخدم
        if current_user.role not in ['admin', 'editor']:
            return _json_response({'status': 'error', 'message': 'ليس لديك صلاحية إضافة بيانات جديدة'}, 403)

        # التحقق من وجود بيانات JSON
        if not request.is_json:
            print(f"[DEBUG] الطلب ليس من نوع JSON: {request.content_type}")
            return _json_response({'status': 'error', 'message': 'يجب إرسال البيانات بتنسيق JSON'}, 400)

        try:
            data = request.get_json()
            if not data:
                return _json_response({'status': 'error', 'message': 'لم يتم إرسال أي بيانات'}, 400)
        except Exception as json_error:
            print(f"[ERROR] خطأ في تحليل JSON: {str(json_error)}")
            return _json_response({'status': 'error', 'message': 'خطأ في تحليل البيانات المرسلة'}, 400)

        print(f"[DEBUG] البيانات المستلمة: {data}")

        row_data = [data.get(field, '') for field in FIELDS]
        row_data.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        print(f"[DEBUG] بيانات الصف: {row_data}")

        sheet_manager = SheetManager()
        success, message = sheet_manager.append_row(section, row_data)
        print(f"[DEBUG] نتيجة الإضافة: {success}, {message}")

        if success:
            response_data = {
                'status': 'success',
                'message': message,
                'new_row': row_data
            }
            print(f"[DEBUG] إرسال استجابة النجاح: {response_data}")
            return _json_response(response_data, 200)
        else:
            response_data = {
                'status': 'error',
                'message': message
            }
            print(f"[DEBUG] إرسال استجابة الخطأ: {response_data}")
            return _json_response(response_data, 400)
    except Exception as e:
        print(f"[ERROR] استثناء في add_row: {str(e)}")
        import traceback
        traceback.print_exc()
        error_data = {
            'status': 'error',
            'message': str(e)
        }
        return _json_response(error_data, 500)

# دالة مساعدة لإنشاء استجابات JSON
def _json_response(data, status_code):
    """إنشاء استجابة JSON مع رأس المحتوى الصحيح"""
    response = app.make_response(jsonify(data))
    response.status_code = status_code
    response.headers['Content-Type'] = 'application/json; charset=utf-8'
    print(f"[DEBUG] استجابة JSON: الحالة={status_code}, البيانات={data}, الرؤوس={dict(response.headers)}")
    return response

# --- تحديث صف ---
@app.route('/data/<section>/update', methods=['POST'])
@login_required
def update_row(section):
    if section not in SECTIONS:
        return jsonify({'status': 'error', 'message': 'قسم غير صحيح'}), 400
    try:
        # التحقق من وجود بيانات JSON
        if not request.is_json:
            print(f"[DEBUG] الطلب ليس من نوع JSON: {request.content_type}")
            return jsonify({'status': 'error', 'message': 'يجب إرسال البيانات بتنسيق JSON'}), 400

        data = request.get_json()
        print(f"[DEBUG] البيانات المستلمة للتحديث: {data}")

        row_index = data.get('row_index')
        if row_index is None:
            return jsonify({'status': 'error', 'message': 'لم يتم تحديد الصف'}), 400

        # التحقق من صلاحيات المستخدم
        if current_user.role not in ['admin', 'editor']:
            return jsonify({'status': 'error', 'message': 'ليس لديك صلاحية تعديل البيانات'}), 403

        row_data = [data.get(field, '') for field in FIELDS]
        row_data.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        print(f"[DEBUG] بيانات الصف للتحديث: {row_data}")

        sheet_manager = SheetManager()
        success, message = sheet_manager.update_row(section, int(row_index), row_data)
        print(f"[DEBUG] نتيجة التحديث: {success}, {message}")

        if success:
            response = jsonify({'status': 'success', 'message': message})
            print(f"[DEBUG] إرسال استجابة النجاح: {response.get_json()}")
            return response
        else:
            response = jsonify({'status': 'error', 'message': message})
            print(f"[DEBUG] إرسال استجابة الخطأ: {response.get_json()}")
            return response, 400
    except Exception as e:
        print(f"[ERROR] استثناء في update_row: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# --- حذف صف ---
@app.route('/data/<section>/delete', methods=['POST'])
@login_required
def delete_row(section):
    if section not in SECTIONS:
        return jsonify({'status': 'error', 'message': 'قسم غير صحيح'}), 400
    try:
        # التحقق من وجود بيانات JSON
        if not request.is_json:
            print(f"[DEBUG] الطلب ليس من نوع JSON: {request.content_type}")
            return jsonify({'status': 'error', 'message': 'يجب إرسال البيانات بتنسيق JSON'}), 400

        # التحقق من صلاحيات المستخدم
        if current_user.role not in ['admin']:
            return jsonify({'status': 'error', 'message': 'ليس لديك صلاحية حذف البيانات'}), 403

        data = request.get_json()
        print(f"[DEBUG] البيانات المستلمة للحذف: {data}")

        row_index = data.get('row_index')
        if row_index is None:
            return jsonify({'status': 'error', 'message': 'لم يتم تحديد الصف'}), 400

        sheet_manager = SheetManager()
        success, msg = sheet_manager.delete_row(section, int(row_index))
        print(f"[DEBUG] نتيجة الحذف: {success}, {msg}")

        if success:
            response = jsonify({'status': 'success', 'message': msg})
            print(f"[DEBUG] إرسال استجابة النجاح: {response.get_json()}")
            return response
        else:
            response = jsonify({'status': 'error', 'message': msg})
            print(f"[DEBUG] إرسال استجابة الخطأ: {response.get_json()}")
            return response, 400
    except Exception as e:
        print(f"[ERROR] استثناء في delete_row: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/data/<section>', methods=['GET'])
@login_required
def section_data(section):
    if section not in SECTIONS:
        return redirect(url_for('index'))

    sheet_manager = SheetManager()
    section_data = sheet_manager.get_section_data(section)

    return render_template('section_form.html',
                         section=section,
                         fields=FIELDS,
                         existing_data=section_data,
                         sections=SECTIONS)

@app.route('/dashboard')
@login_required
def dashboard():
    sheet_manager = SheetManager()
    dashboard_data = {
        'stats': {},
        'charts': {
            'sectionDistribution': {'values': [], 'labels': []},
            'activity': {'dates': [], 'counts': []}
        },
        'latest': []
    }

    # Gather statistics and chart data
    for section in SECTIONS:
        section_data = sheet_manager.get_section_data(section)
        dashboard_data['stats'][section] = len(section_data)
        dashboard_data['charts']['sectionDistribution']['values'].append(len(section_data))
        dashboard_data['charts']['sectionDistribution']['labels'].append(section)

        # Get latest entries for this section
        latest = sorted(section_data, key=lambda x: x[-1] if len(x) > 8 else '')[-5:]
        for entry in latest:
            if len(entry) >= 8:
                dashboard_data['latest'].append({
                    'section': section,
                    'data': dict(zip(FIELDS, entry)),
                    'date': entry[-1] if len(entry) > 8 else 'N/A'
                })

    # Sort latest entries by date
    dashboard_data['latest'].sort(key=lambda x: x['date'], reverse=True)
    dashboard_data['latest'] = dashboard_data['latest'][:10]  # Keep only top 10

    return render_template('dashboard.html',
                         sections=SECTIONS,
                         fields=FIELDS,
                         dashboard_data=dashboard_data)

@app.route('/export/<section>/<format>')
@login_required
def export_data(section, format):
    if format not in ['xlsx', 'csv'] or section not in SECTIONS:
        return redirect(url_for('index'))

    sheet_manager = SheetManager()
    data = sheet_manager.get_section_data(section)
    expected_cols = len(FIELDS) + 1  # الحقول + تاريخ الإدخال
    fixed_data = []
    for row in data:
        if len(row) < expected_cols:
            # أكمل الصفوف الناقصة بقيم فارغة
            row = row + [''] * (expected_cols - len(row))
        elif len(row) > expected_cols:
            # اقتطع الزائد
            row = row[:expected_cols]
        fixed_data.append(row)

    df = pd.DataFrame(fixed_data, columns=FIELDS + ['تاريخ الإدخال'])

    buffer = io.BytesIO()

    if format == 'xlsx':
        df.to_excel(buffer, index=False)
        mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        file_ext = 'xlsx'
    else:
        df.to_csv(buffer, index=False)
        mimetype = 'text/csv'
        file_ext = 'csv'

    buffer.seek(0)
    filename = f'{section}_data.{file_ext}'

    return send_file(
        buffer,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename
    )

# API endpoints
@app.route('/api/data/<section>', methods=['GET'])
@login_required
def api_get_data(section):
    if section not in SECTIONS:
        return jsonify({'error': 'Invalid section'}), 400

    sheet_manager = SheetManager()
    data = sheet_manager.get_section_data(section)

    formatted_data = []
    for row in data:
        if len(row) >= len(FIELDS):
            entry = {
                field: value
                for field, value in zip(FIELDS, row[:len(FIELDS)])
            }
            entry['date'] = row[-1] if len(row) > len(FIELDS) else None
            formatted_data.append(entry)

    return jsonify(formatted_data)

@app.route('/api/dashboard-data', methods=['GET'])
@login_required
def api_dashboard_data():
    sheet_manager = SheetManager()
    dashboard_data = {
        'stats': {},
        'charts': {
            'sectionDistribution': {'values': [], 'labels': []},
            'activity': {'dates': [], 'counts': []}
        },
        'latest': []
    }

    for section in SECTIONS:
        section_data = sheet_manager.get_section_data(section)
        count = len(section_data)
        dashboard_data['stats'][section] = count
        dashboard_data['charts']['sectionDistribution']['values'].append(count)
        dashboard_data['charts']['sectionDistribution']['labels'].append(section)

        # Get latest entries
        latest = sorted(section_data, key=lambda x: x[-1] if len(x) > len(FIELDS) else '')[-5:]
        for entry in latest:
            if len(entry) >= len(FIELDS):
                dashboard_data['latest'].append({
                    'section': section,
                    'data': dict(zip(FIELDS, entry[:len(FIELDS)])),
                    'date': entry[-1] if len(entry) > len(FIELDS) else 'N/A'
                })

    # Sort and limit latest entries
    dashboard_data['latest'].sort(key=lambda x: x['date'], reverse=True)
    dashboard_data['latest'] = dashboard_data['latest'][:10]

    return jsonify(dashboard_data)

if __name__ == '__main__':
    app.run(debug=True)
