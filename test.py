import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import json
import os
from collections import defaultdict

# ==============================================================================
# 1. إعدادات الصفحة والبيانات الأساسية
# ==============================================================================

# إعدادات العرض باللغة العربية
st.set_page_config(page_title="نظام حضور وانصراف الموظفين - الويب", layout="wide")

# لتوجيه النص لليمين (لغة عربية)
st.markdown("""
    <style>
    .stApp { direction: rtl; text-align: right; }
    .stApp * { text-align: right; }
    div[data-testid="stTextInput"] input { text-align: right; }
    </style>
    """, unsafe_allow_html=True)

# كلمة السر للإدارة
ADMIN_PASSWORD = "a2cf1543"

# أسماء ملفات البيانات (تخزين مؤقت)
ATTENDANCE_FILE = "attendance_records.csv"
EMPLOYEES_FILE = "employees.csv"

# ==============================================================================
# 2. الدوال المساعدة لإدارة البيانات
# ==============================================================================

def load_data():
    """تحميل بيانات الموظفين وسجلات الحضور من CSV إلى Session State"""
    
    # تحميل الموظفين
    if os.path.exists(EMPLOYEES_FILE):
        df_emp = pd.read_csv(EMPLOYEES_FILE)
        # تحويل DataFrame إلى Dict لسهولة الوصول (كما كان في Tkinter)
        employees_dict = df_emp.set_index('emp_id').T.to_dict('dict')
    else:
        employees_dict = {}
    st.session_state['employees'] = employees_dict

    # تحميل سجلات الحضور
    if os.path.exists(ATTENDANCE_FILE):
        df_att = pd.read_csv(ATTENDANCE_FILE)
        # تحويل DataFrame إلى هيكل defaultdict المعقد الذي كان موجوداً
        attendance_dict = defaultdict(lambda: defaultdict(list))
        for index, row in df_att.iterrows():
            date_str = row['date']
            emp_id = str(row['emp_id'])
            # هنا يتم بناء الهيكل (date -> emp_id -> list of records)
            attendance_dict[date_str][emp_id].append({
                'check_in': row['check_in'],
                'check_out': row['check_out'] if pd.notna(row['check_out']) else ''
            })
    else:
        attendance_dict = defaultdict(lambda: defaultdict(list))
    st.session_state['attendance'] = attendance_dict

def save_data():
    """حفظ بيانات الموظفين وسجلات الحضور إلى CSV"""
    
    # حفظ بيانات الموظفين
    df_emp = pd.DataFrame.from_dict(st.session_state['employees'], orient='index')
    df_emp.index.name = 'emp_id'
    df_emp.reset_index(inplace=True)
    df_emp.to_csv(EMPLOYEES_FILE, index=False, encoding='utf-8-sig')

    # حفظ سجلات الحضور
    all_records = []
    for date, emp_data in st.session_state['attendance'].items():
        for emp_id, records in emp_data.items():
            for record in records:
                all_records.append({
                    'date': date,
                    'emp_id': emp_id,
                    'check_in': record['check_in'],
                    'check_out': record['check_out']
                })
    df_att = pd.DataFrame(all_records)
    df_att.to_csv(ATTENDANCE_FILE, index=False, encoding='utf-8-sig')
    
def calculate_hourly_rate(monthly_salary):
    """حساب سعر الساعة"""
    return round(monthly_salary / 26 / 8, 2) if monthly_salary else 0 # 26 يوم عمل * 8 ساعات افتراضية

def calculate_salary(hourly_rate, hours):
    """حساب الراتب من سعر الساعة وعدد الساعات"""
    return round(hourly_rate * hours, 2)

def has_open_checkin(emp_id):
    """التحقق من وجود حضور مفتوح (بدون انصراف) للموظف في أي يوم"""
    for date in st.session_state['attendance']:
        if emp_id in st.session_state['attendance'][date]:
            for record in st.session_state['attendance'][date][emp_id]:
                if record.get('check_in') and not record.get('check_out'):
                    return True, date
    return False, None

# ==============================================================================
# 3. دوال منطق الحضور والانصراف
# ==============================================================================

def handle_check_in(emp_id):
    """تسجيل الحضور"""
    if not emp_id:
        st.error("يرجى إدخال كود الموظف")
        return
    
    emp_id = str(emp_id)

    if emp_id not in st.session_state['employees']:
        st.error("كود الموظف غير مسجل")
        return

    has_open, open_date = has_open_checkin(emp_id)
    if has_open:
        st.error(f"الموظف متحضر بالفعل من تاريخ {open_date}. يجب تسجيل الانصراف أولاً.")
        return

    today = datetime.now().strftime('%Y-%m-%d')
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    st.session_state['attendance'][today][emp_id].append({
        'check_in': now,
        'check_out': ''
    })
    
    save_data()
    st.success("✅ تم تسجيل الحضور بنجاح")

def handle_check_out(emp_id):
    """تسجيل الانصراف"""
    if not emp_id:
        st.error("يرجى إدخال كود الموظف")
        return
    
    emp_id = str(emp_id)

    if emp_id not in st.session_state['employees']:
        st.error("كود الموظف غير مسجل")
        return

    found_record = None
    found_date = None
    
    # البحث عن آخر حضور مفتوح
    for date in sorted(st.session_state['attendance'].keys(), reverse=True):
        if emp_id in st.session_state['attendance'][date]:
            for record in reversed(st.session_state['attendance'][date][emp_id]):
                if record['check_in'] and not record['check_out']:
                    found_record = record
                    found_date = date
                    break
            if found_record:
                break
    
    if not found_record:
        st.error("❌ لا يوجد حضور مسجل يحتاج إلى انصراف")
        return
    
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    found_record['check_out'] = now
    save_data()
    
    if found_date != datetime.now().strftime('%Y-%m-%d'):
        st.warning(f"تم تسجيل الانصراف بنجاح. تم إغلاق جلسة الحضور من تاريخ {found_date}")
    else:
        st.success("✅ تم تسجيل الانصراف بنجاح")


# ==============================================================================
# 4. دوال عرض الواجهة (UI)
# ==============================================================================

def employee_attendance_ui():
    """واجهة الموظف لتسجيل الحضور والانصراف"""
    st.header("تسجيل الحضور والانصراف")

    with st.container(border=True):
        col1, col2 = st.columns(2)
        
        with col1:
            emp_id = st.text_input("كود الموظف أو الرقم الوظيفي:", key='emp_id_input')
        
        emp_name = st.session_state['employees'].get(str(emp_id), {}).get('name', 'غير مسجل')
        
        with col2:
            st.markdown(f"**اسم الموظف:** {emp_name}")
            
            has_open, open_date = has_open_checkin(str(emp_id))
            if has_open:
                if open_date == datetime.now().strftime('%Y-%m-%d'):
                    status = f'<p style="color: green; font-weight: bold;">متحضر اليوم</p>'
                    in_disabled, out_disabled = True, False
                else:
                    status = f'<p style="color: orange; font-weight: bold;">متحضر من {open_date}</p>'
                    in_disabled, out_disabled = True, False
            else:
                status = f'<p style="color: blue; font-weight: bold;">منصرف</p>'
                in_disabled, out_disabled = False, True
            
            st.markdown(f"**الحالة:** {status}", unsafe_allow_html=True)
            
        st.divider()
        
        col_in, col_out = st.columns(2)
        
        with col_in:
            if st.button("حضور (Check In)", type="primary", disabled=in_disabled):
                handle_check_in(emp_id)
        
        with col_out:
            if st.button("انصراف (Check Out)", disabled=out_disabled):
                handle_check_out(emp_id)

    st.subheader("سجل الحضور اليومي")
    display_daily_attendance()

def display_daily_attendance():
    """عرض سجل الحضور اليومي الحالي"""
    today = datetime.now().strftime('%Y-%m-%d')
    
    records_list = []
    total_daily_hours = defaultdict(float)
    
    if today in st.session_state['attendance']:
        for emp_id, records in st.session_state['attendance'][today].items():
            if emp_id in st.session_state['employees']:
                emp_name = st.session_state['employees'][emp_id]['name']
                
                for i, record in enumerate(records, 1):
                    check_in = record.get('check_in', '')
                    check_out = record.get('check_out', '')
                    hours = 0
                    
                    if check_in and check_out:
                        try:
                            time_in = datetime.strptime(check_in, '%Y-%m-%d %H:%M:%S')
                            time_out = datetime.strptime(check_out, '%Y-%m-%d %H:%M:%S')
                            delta = time_out - time_in
                            hours = round(delta.total_seconds() / 3600, 2)
                            total_daily_hours[emp_id] += hours
                        except ValueError:
                            hours = 'خطأ في الوقت'

                    records_list.append({
                        "كود الموظف": emp_id,
                        "الاسم": emp_name,
                        "وقت الحضور": check_in.split(' ')[1] if check_in else '',
                        "وقت الانصراف": check_out.split(' ')[1] if check_out else '',
                        "الساعات": hours
                    })

    if records_list:
        df_daily = pd.DataFrame(records_list)
        st.dataframe(df_daily, use_container_width=True)
        
        # عرض إجمالي الساعات لكل موظف في جدول منفصل
        total_hours_data = [{"الاسم": st.session_state['employees'][e]['name'], "الإجمالي": h}
                            for e, h in total_daily_hours.items()]
        if total_hours_data:
            st.markdown("**إجمالي ساعات عمل اليوم:**")
            st.dataframe(pd.DataFrame(total_hours_data), hide_index=True)
    else:
        st.info("لم يتم تسجيل أي حضور اليوم.")

def admin_login_ui():
    """واجهة تسجيل دخول المدير"""
    st.header("دخول المدير")
    password = st.text_input("أدخل كلمة السر:", type="password", key='admin_pass_input')

    if st.button("دخول كمدير"):
        if password == ADMIN_PASSWORD:
            st.session_state['logged_in'] = True
            st.rerun()
        else:
            st.error("كلمة السر غير صحيحة")

def admin_ui():
    """واجهة المدير الرئيسية"""
    st.header("✨ واجهة المدير")

    # إنشاء tabs (بدلاً من ttk.Notebook)
    tab1, tab2 = st.tabs(["إدارة الموظفين", "التقارير"])

    with tab1:
        employee_management_ui()
    
    with tab2:
        reports_ui()

    if st.sidebar.button("تسجيل الخروج", type="secondary"):
        st.session_state['logged_in'] = False
        st.rerun()

# ==============================================================================
# 5. دوال الإدارة والتقارير (كما كانت في Tkinter)
# ==============================================================================

def employee_management_ui():
    """تبويب إدارة الموظفين"""
    
    st.subheader("إضافة موظف جديد")
    with st.form("add_employee_form", border=True):
        col1, col2 = st.columns(2)
        with col1:
            new_emp_id = st.text_input("كود الموظف:")
            new_emp_dept = st.text_input("القسم:")
        with col2:
            new_emp_name = st.text_input("اسم الموظف:")
            new_emp_salary = st.number_input("الراتب الشهري (جنيه):", min_value=0.0)
        
        submitted = st.form_submit_button("➕ إضافة موظف", type="primary")

        if submitted:
            if not new_emp_id or not new_emp_name:
                st.error("يرجى إدخال كود الموظف واسمه")
            elif str(new_emp_id) in st.session_state['employees']:
                st.error("كود الموظف مسجل مسبقاً")
            else:
                st.session_state['employees'][str(new_emp_id)] = {
                    'name': new_emp_name,
                    'department': new_emp_dept,
                    'monthly_salary': float(new_emp_salary)
                }
                save_data()
                st.success(f"تم إضافة الموظف {new_emp_name} بنجاح")
                st.rerun() # لإعادة تحميل القائمة

    st.subheader("قائمة الموظفين")
    df_emp = pd.DataFrame.from_dict(st.session_state['employees'], orient='index')
    if not df_emp.empty:
        df_emp.index.name = 'كود الموظف'
        df_emp = df_emp.reset_index()
        
        # إضافة عمود سعر الساعة
        df_emp['سعر الساعه'] = df_emp['monthly_salary'].apply(calculate_hourly_rate)
        df_emp = df_emp.rename(columns={
            'name': 'اسم الموظف', 
            'department': 'القسم', 
            'monthly_salary': 'الراتب الشهري'
        })
        
        selected_rows = st.dataframe(df_emp, 
                                     use_container_width=True, 
                                     selection_mode='single-row', 
                                     hide_index=True)
        
        if selected_rows and selected_rows.selection:
            selected_emp_id = df_emp.iloc[selected_rows.selection['rows'][0]]['كود الموظف']
            
            if st.button("❌ حذف الموظف المحدد"):
                if st.session_state['employees'].pop(str(selected_emp_id), None):
                    # حذف بيانات الحضور الخاصة به أيضاً (منطق مشابه لـ Tkinter)
                    for date in list(st.session_state['attendance'].keys()):
                        if str(selected_emp_id) in st.session_state['attendance'][date]:
                            del st.session_state['attendance'][date][str(selected_emp_id)]
                        if not st.session_state['attendance'][date]:
                            del st.session_state['attendance'][date]
                    
                    save_data()
                    st.success(f"تم حذف الموظف {selected_emp_id} بنجاح")
                    st.rerun()
    else:
        st.info("لا يوجد موظفون مسجلون حالياً.")

def generate_report_df(report_type, start_date_str=None, end_date_str=None, emp_id=None):
    """دالة موحدة لتوليد التقرير (يومي أو شهري) وإرجاع DataFrame"""
    all_data = []
    
    if report_type == 'daily':
        target_date = start_date_str # في حالة التقرير اليومي، التاريخ هو start_date
        
        if target_date in st.session_state['attendance']:
            for emp_id_att, records in st.session_state['attendance'][target_date].items():
                if emp_id_att in st.session_state['employees']:
                    emp_data = st.session_state['employees'][emp_id_att]
                    monthly_salary = emp_data.get('monthly_salary', 0)
                    hourly_rate = calculate_hourly_rate(monthly_salary)
                    
                    for i, record in enumerate(records, 1):
                        check_in = record.get('check_in', '')
                        check_out = record.get('check_out', '')
                        hours, salary = 0, 0
                        
                        if check_in and check_out:
                            try:
                                time_in = datetime.strptime(check_in, '%Y-%m-%d %H:%M:%S')
                                time_out = datetime.strptime(check_out, '%Y-%m-%d %H:%M:%S')
                                delta = time_out - time_in
                                hours = round(delta.total_seconds() / 3600, 2)
                                salary = calculate_salary(hourly_rate, hours)
                            except ValueError:
                                pass
                        
                        all_data.append({
                            'كود الموظف': emp_id_att,
                            'اسم الموظف': emp_data['name'],
                            'وقت الحضور': check_in,
                            'وقت الانصراف': check_out,
                            'الساعات': hours,
                            'الراتب': salary
                        })
        
        df = pd.DataFrame(all_data)
        if not df.empty:
            # إضافة صف الإجمالي اليومي
            daily_summary = df.groupby(['كود الموظف', 'اسم الموظف']).agg(
                total_hours=('الساعات', 'sum'),
                total_salary=('الراتب', 'sum')
            ).reset_index()
            daily_summary['نوع السجل'] = 'إجمالي اليوم'
            
            # تجهيز البيانات للإخراج النهائي
            final_df = pd.DataFrame(all_data)
            final_df['نوع السجل'] = 'سجل فردي'
            
            # دمج لتسهيل العرض (يمكن عرضها بشكل منفصل لتجنب التعقيد)
            # سنعرضها في جدولين منفصلين لتسهيل قراءة Streamlit
            return final_df.drop(columns=['نوع السجل']), daily_summary
        return pd.DataFrame(), pd.DataFrame()

    elif report_type == 'monthly':
        if not emp_id: return pd.DataFrame(), pd.DataFrame()
        
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
        
        emp_data = st.session_state['employees'].get(str(emp_id), {})
        monthly_salary = emp_data.get('monthly_salary', 0)
        hourly_rate = calculate_hourly_rate(monthly_salary)
        
        daily_records = defaultdict(float) # لتخزين إجمالي الساعات في اليوم
        
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            if date_str in st.session_state['attendance'] and str(emp_id) in st.session_state['attendance'][date_str]:
                day_total = 0
                for record in st.session_state['attendance'][date_str][str(emp_id)]:
                    check_in = record.get('check_in', '')
                    check_out = record.get('check_out', '')
                    if check_in and check_out:
                        try:
                            time_in = datetime.strptime(check_in, '%Y-%m-%d %H:%M:%S')
                            time_out = datetime.strptime(check_out, '%Y-%m-%d %H:%M:%S')
                            delta = time_out - time_in
                            day_total += round(delta.total_seconds() / 3600, 2)
                        except ValueError:
                            pass
                
                if day_total > 0:
                    first_checkin = st.session_state['attendance'][date_str][str(emp_id)][0].get('check_in', '').split(' ')[1]
                    last_checkout = ''
                    for record in reversed(st.session_state['attendance'][date_str][str(emp_id)]):
                        if record.get('check_out'):
                            last_checkout = record.get('check_out', '').split(' ')[1]
                            break
                            
                    all_data.append({
                        'التاريخ': date_str,
                        'وقت الحضور': first_checkin,
                        'وقت الانصراف': last_checkout,
                        'الساعات': day_total,
                        'الراتب': calculate_salary(hourly_rate, day_total)
                    })
            
            current_date += timedelta(days=1)
        
        df = pd.DataFrame(all_data)
        
        if not df.empty:
            total_hours = df['الساعات'].sum()
            total_salary = df['الراتب'].sum()
            summary = pd.DataFrame([{'الإجمالي': total_hours, 'إجمالي الراتب': total_salary}])
            return df, summary
        return pd.DataFrame(), pd.DataFrame()

def reports_ui():
    """تبويب التقارير"""
    st.subheader("توليد التقارير")

    report_type = st.radio("نوع التقرير", 
                           ["يومي", "شهري"], 
                           key='report_type_radio', 
                           horizontal=True)

    if report_type == 'يومي':
        st.markdown("---")
        st.markdown("#### تقرير يومي")
        report_date = st.date_input("تاريخ التقرير:", datetime.now().date())
        
        if st.button("عرض التقرير اليومي", key='daily_btn', type="primary"):
            df_report, df_summary = generate_report_df('daily', start_date_str=report_date.strftime('%Y-%m-%d'))
            
            if not df_report.empty:
                st.markdown("##### سجلات الحضور الفردية:")
                st.dataframe(df_report, use_container_width=True, hide_index=True)
                st.markdown("##### إجمالي الساعات والراتب:")
                st.dataframe(df_summary, use_container_width=True, hide_index=True)
                export_data(df_report, f"daily_report_{report_date.strftime('%Y%m%d')}", 'daily')
            else:
                st.info("لا توجد بيانات حضور للتاريخ المحدد.")

    elif report_type == 'شهري':
        st.markdown("---")
        st.markdown("#### تقرير شهري (لفترة زمنية)")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            emp_id = st.text_input("كود الموظف:", key='monthly_emp_id')
        with col2:
            start_date = st.date_input("من تاريخ:", datetime.now().replace(day=1).date())
        with col3:
            end_date = st.date_input("إلى تاريخ:", datetime.now().date())
            
        if st.button("عرض التقرير الشهري", key='monthly_btn', type="primary"):
            if not emp_id:
                st.error("يرجى إدخال كود الموظف أولاً.")
                return
            
            df_report, df_summary = generate_report_df('monthly', 
                                                       start_date_str=start_date.strftime('%Y-%m-%d'),
                                                       end_date_str=end_date.strftime('%Y-%m-%d'),
                                                       emp_id=emp_id)
            
            if not df_report.empty:
                st.dataframe(df_report, use_container_width=True, hide_index=True)
                st.markdown("##### الإجمالي العام للفترة:")
                st.dataframe(df_summary, use_container_width=True, hide_index=True)
                export_data(df_report, f"monthly_report_{emp_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}", 'monthly')
            else:
                st.info("لا توجد بيانات حضور للفترة المحددة أو للموظف.")

def export_data(df, file_name, report_type):
    """تصدير البيانات (Excel و CSV)"""
    
    col_excel, col_csv = st.columns(2)
    
    with col_excel:
        if st.download_button(
            label="⬇️ تصدير إلى Excel",
            data=df.to_excel(index=False).encode('utf-8-sig'),
            file_name=f"{file_name}.xlsx",
            mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            key=f'excel_export_{report_type}'
        ):
            st.success("تم تجهيز ملف Excel للتحميل.")
            
    with col_csv:
        if st.download_button(
            label="⬇️ تصدير إلى CSV",
            data=df.to_csv(index=False).encode('utf-8-sig'),
            file_name=f"{file_name}.csv",
            mime='text/csv',
            key=f'csv_export_{report_type}'
        ):
            st.success("تم تجهيز ملف CSV للتحميل.")
            
    # *تم حذف وظيفة PDF لأنها تحتاج مكتبات إضافية مثل fpdf غير مدمجة في Streamlit بسهولة.*


# ==============================================================================
# 6. نقطة الدخول الرئيسية للتطبيق
# ==============================================================================

if 'initialized' not in st.session_state:
    st.session_state['initialized'] = True
    st.session_state['logged_in'] = False
    # تحميل البيانات عند بدء التطبيق لأول مرة (أو عند إعادة تشغيل السيرفر)
    load_data()

# شريط جانبي ثابت للعودة
with st.sidebar:
    st.title("القائمة الرئيسية")
    if st.button("العودة إلى الصفحة الرئيسية"):
        st.session_state['logged_in'] = False
        st.rerun()

# توجيه المستخدم حسب حالة تسجيل الدخول
if st.session_state['logged_in']:
    admin_ui()
else:
    # تقسيم الصفحة الرئيسية إلى دخول الموظف ودخول المدير
    col_emp, col_admin = st.columns(2)
    
    with col_emp:
        st.header("تسجيل الدخول كموظف")
        # عرض واجهة الموظف مباشرة
        employee_attendance_ui()
        
    with col_admin:
        st.header("دخول المدير")
        admin_login_ui()