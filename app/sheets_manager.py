from google.oauth2 import service_account
from googleapiclient.discovery import build
from datetime import datetime
import json

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SERVICE_ACCOUNT_FILE = 'credentials.json'
SPREADSHEET_ID = '1E4gtwETPmT9Sh3FhQ1K8qfhh9Tk8G7KBKNsdPjjVCiE'  # استبدل هذا بمعرف جدول البيانات الخاص بك

def get_sheets_service():
    try:
        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        service = build('sheets', 'v4', credentials=credentials)
        sheets = service.spreadsheets()
        # Test connection
        sheets.get(spreadsheetId=SPREADSHEET_ID).execute()
        return sheets
    except FileNotFoundError:
        raise Exception("ملف credentials.json غير موجود. الرجاء التأكد من وجود الملف في المجلد الصحيح")
    except Exception as e:
        if 'invalid_grant' in str(e):
            raise Exception("خطأ في صلاحيات الوصول. الرجاء التحقق من صحة ملف الاعتماد")
        elif 'invalid spreadsheet ID' in str(e):
            raise Exception(f"معرف جدول البيانات غير صحيح: {SPREADSHEET_ID}")
        else:
            raise Exception(f"حدث خطأ في الاتصال بخدمة Google Sheets: {str(e)}")
        return None

class SheetManager:
    def delete_row(self, section, row_index):
        """
        حذف صف من القسم المحدد بناءً على رقم الصف (row_index)
        """
        try:
            # حساب رقم الصف في الشيت (A2 = index 0)
            sheet_row = row_index + 2
            # جلب sheetId الرقمي
            sheet_id = self._get_sheet_id(section)
            requests = [{
                'deleteDimension': {
                    'range': {
                        'sheetId': sheet_id,
                        'dimension': 'ROWS',
                        'startIndex': sheet_row - 1,
                        'endIndex': sheet_row
                    }
                }
            }]
            body = {'requests': requests}
            response = self.sheets.batchUpdate(
                spreadsheetId=SPREADSHEET_ID,
                body=body
            ).execute()
            return True, 'تم حذف الصف بنجاح'
        except Exception as e:
            return False, f'خطأ أثناء الحذف: {e}'

    def _get_sheet_id(self, section):
        # جلب sheetId الرقمي من اسم الورقة
        meta = self.sheets.get(spreadsheetId=SPREADSHEET_ID).execute()
        for sheet in meta['sheets']:
            if sheet['properties']['title'] == section:
                return sheet['properties']['sheetId']
        raise Exception('تعذر العثور على ورقة القسم')
    def __init__(self):
        self.sheets = get_sheets_service()
        self.sheet_ranges = {
            "الوسطى": "الوسطى!A2:H",
            "الرياض": "الرياض!A2:H",
            "جدة": "جدة!A2:H",
            "الدمام": "الدمام!A2:H",
            "مكة": "مكة!A2:H",
            "تبوك": "تبوك!A2:H",
            "أبها": "أبها!A2:H",
            "المدينة": "المدينة!A2:H",
            "الطائف": "الطائف!A2:H",
            "المقر_الرئيسي": "المقر_الرئيسي!A2:H"
        }

    def get_section_data(self, section):
        try:
            result = self.sheets.values().get(
                spreadsheetId=SPREADSHEET_ID,
                range=self.sheet_ranges[section]
            ).execute()
            return result.get('values', [])
        except Exception as e:
            print(f"Error getting data for section {section}: {e}")
            return []

    def append_row(self, section, row_data):
        """
        إضافة صف جديد في القسم المحدد
        section: اسم القسم
        row_data: بيانات الصف الجديد (بما في ذلك التاريخ)
        """
        print(f"[DEBUG] بدء عملية إضافة صف للقسم: {section}")

        if not self.sheets:
            print("[DEBUG] لم يتم الاتصال بخدمة Google Sheets")
            return False, "لم يتم الاتصال بخدمة Google Sheets"

        # التحقق من صحة البيانات
        if not row_data or len(row_data) < 8:
            print(f"[DEBUG] البيانات غير كافية. الطول: {len(row_data) if row_data else 0}")
            return False, "البيانات غير كافية أو غير صالحة"

        print(f"[DEBUG] البيانات المرسلة: {row_data}")

        try:
            # استخدام النطاق المحدد مسبقًا
            range_name = self.sheet_ranges[section]
            print(f"[DEBUG] النطاق المستخدم: {range_name}")

            body = {
                'values': [row_data]
            }

            print("[DEBUG] إرسال طلب إلى Google Sheets API...")
            result = self.sheets.values().append(
                spreadsheetId=SPREADSHEET_ID,
                range=range_name,
                valueInputOption='USER_ENTERED',
                insertDataOption='INSERT_ROWS',
                body=body
            ).execute()

            print(f"[DEBUG] نتيجة الإضافة: {result}")

            # التحقق من وجود تحديثات
            updated_rows = result.get('updates', {}).get('updatedRows', 0)
            print(f"[DEBUG] عدد الصفوف المحدثة: {updated_rows}")

            if updated_rows > 0:
                return True, "تم حفظ البيانات بنجاح"
            else:
                return False, "لم يتم حفظ أي بيانات"

        except Exception as e:
            error_message = str(e)
            print(f"[ERROR] أثناء حفظ البيانات: {error_message}")
            import traceback
            traceback.print_exc()

            if 'insufficient permission' in error_message:
                return False, "ليس لديك صلاحية الكتابة في جدول البيانات"
            elif 'invalid range' in error_message:
                return False, f"نطاق غير صحيح للقسم {section}"
            else:
                return False, f"حدث خطأ أثناء حفظ البيانات: {error_message}"

    def update_row(self, section, row_index, row_data):
        """
        تحديث صف في القسم المحدد
        row_index: فهرس الصف (يبدأ من 0)
        row_data: البيانات الجديدة للصف (بما في ذلك التاريخ)
        """
        try:
            # التحقق من البيانات
            if not row_data or len(row_data) < 8:
                return False, "البيانات غير كافية أو غير صالحة"

            # تحديد النطاق ليشمل جميع الأعمدة بما في ذلك التاريخ
            # استخدام نطاق ديناميكي حسب عدد الأعمدة
            last_column = chr(ord('A') + len(row_data) - 1)
            range_name = f"{section}!A{row_index+2}:{last_column}{row_index+2}"

            body = {
                'values': [row_data]
            }

            print(f"[DEBUG] تحديث الصف {row_index} في القسم {section}")
            print(f"[DEBUG] النطاق: {range_name}")
            print(f"[DEBUG] البيانات: {row_data}")

            result = self.sheets.values().update(
                spreadsheetId=SPREADSHEET_ID,
                range=range_name,
                valueInputOption='USER_ENTERED',
                body=body
            ).execute()

            print(f"[DEBUG] نتيجة التحديث: {result}")

            # التحقق من وجود تحديثات
            if result.get('updatedRows', 0) > 0:
                return True, "تم تحديث البيانات بنجاح"
            else:
                return False, "لم يتم تحديث أي بيانات، قد تكون البيانات المرسلة مطابقة للبيانات الحالية"

        except Exception as e:
            error_message = str(e)
            print(f"[ERROR] خطأ في تحديث الصف في القسم {section}: {error_message}")
            if 'insufficient permission' in error_message:
                return False, "ليس لديك صلاحية تعديل البيانات في جدول البيانات"
            elif 'invalid range' in error_message:
                return False, f"نطاق غير صحيح للقسم {section}"
            else:
                return False, f"حدث خطأ أثناء تحديث البيانات: {error_message}"

    def get_dashboard_data(self):
        """
        Fetch and aggregate data for dashboard visualization
        """
        data = {}
        for section in self.sheet_ranges.keys():
            data[section] = self.get_section_data(section)
        return data

    def export_section_data(self, section, format='csv'):
        """
        Export section data in specified format
        """
        data = self.get_section_data(section)
        if format == 'json':
            return json.dumps(data)
        # Add more export format handlers as needed
        return data