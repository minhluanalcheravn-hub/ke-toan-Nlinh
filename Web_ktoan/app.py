# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
import json
import os
from datetime import datetime, timedelta
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import io
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from flask_mail import Mail, Message
import threading
import requests
from dateutil import parser
import hashlib
import base64

app = Flask(__name__)
app.secret_key = 'ban_phai_doi_khoa_nay_thanh_bi_mat_thuc_te_2024'

# Cấu hình Email (thay bằng email thật của bạn)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your_email@gmail.com'  # Thay bằng email của bạn
app.config['MAIL_PASSWORD'] = 'your_app_password'  # Thay bằng mật khẩu ứng dụng
app.config['MAIL_DEFAULT_SENDER'] = 'your_email@gmail.com'

mail = Mail(app)

# Khởi tạo scheduler cho nhắc nhở
scheduler = BackgroundScheduler()
scheduler.start()

# --- Danh mục chi tiêu ---
CATEGORIES = {
    'thu': ['Lương', 'Thưởng', 'Đầu tư', 'Kinh doanh', 'Quà tặng', 'Khác'],
    'chi': ['Ăn uống', 'Di chuyển', 'Nhà cửa', 'Hóa đơn', 'Giải trí', 'Sức khỏe', 'Giáo dục', 'Mua sắm', 'Khác']
}

# --- Hàm đọc/ghi dữ liệu ---
def load_users():
    if os.path.exists('users.json'):
        with open('users.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open('users.json', 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def load_transactions(username):
    if os.path.exists('data.json'):
        with open('data.json', 'r', encoding='utf-8') as f:
            all_data = json.load(f)
            return all_data.get(username, [])
    return []

def save_transactions(username, transactions):
    all_data = {}
    if os.path.exists('data.json'):
        with open('data.json', 'r', encoding='utf-8') as f:
            all_data = json.load(f)
    
    all_data[username] = transactions
    
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

def load_reminders(username):
    """Đọc danh sách nhắc nhở"""
    if os.path.exists('reminders.json'):
        with open('reminders.json', 'r', encoding='utf-8') as f:
            all_reminders = json.load(f)
            return all_reminders.get(username, [])
    return []

def save_reminders(username, reminders):
    """Lưu danh sách nhắc nhở"""
    all_reminders = {}
    if os.path.exists('reminders.json'):
        with open('reminders.json', 'r', encoding='utf-8') as f:
            all_reminders = json.load(f)
    
    all_reminders[username] = reminders
    
    with open('reminders.json', 'w', encoding='utf-8') as f:
        json.dump(all_reminders, f, ensure_ascii=False, indent=2)

def load_notifications(username):
    """Đọc thông báo"""
    if os.path.exists('notifications.json'):
        with open('notifications.json', 'r', encoding='utf-8') as f:
            all_notifications = json.load(f)
            return all_notifications.get(username, [])
    return []

def save_notifications(username, notifications):
    """Lưu thông báo"""
    all_notifications = {}
    if os.path.exists('notifications.json'):
        with open('notifications.json', 'r', encoding='utf-8') as f:
            all_notifications = json.load(f)
    
    all_notifications[username] = notifications
    
    with open('notifications.json', 'w', encoding='utf-8') as f:
        json.dump(all_notifications, f, ensure_ascii=False, indent=2)

def add_notification(username, title, message, type='info'):
    """Thêm thông báo mới"""
    notifications = load_notifications(username)
    notifications.insert(0, {
        'id': len(notifications) + 1,
        'title': title,
        'message': message,
        'type': type,
        'time': datetime.now().strftime('%d/%m/%Y %H:%M'),
        'read': False
    })
    # Giữ tối đa 50 thông báo
    notifications = notifications[:50]
    save_notifications(username, notifications)

def check_budget_alerts(username):
    """Kiểm tra ngân sách và tạo cảnh báo"""
    transactions = load_transactions(username)
    current_month = datetime.now().strftime('%m/%Y')
    
    # Tính tổng chi tháng này
    monthly_chi = sum(t['so_tien'] for t in transactions 
                     if t['loai'] == 'chi' and t['ngay'][:7] == current_month)
    
    # Ngưỡng cảnh báo
    if monthly_chi > 10000000:  # 10 triệu
        add_notification(username, '⚠️ Cảnh báo chi tiêu', 
                        f'Chi tiêu tháng này đã đạt {monthly_chi:,.0f}đ, vượt ngưỡng 10 triệu!',
                        'warning')
    elif monthly_chi > 5000000:  # 5 triệu
        add_notification(username, '📊 Thông báo chi tiêu', 
                        f'Chi tiêu tháng này đã đạt {monthly_chi:,.0f}đ',
                        'info')

def send_reminder_email(username, reminder):
    """Gửi email nhắc nhở"""
    users = load_users()
    user = users.get(username, {})
    email = user.get('email', '')
    
    if email:
        try:
            msg = Message(
                subject=f'🔔 Nhắc nhở: {reminder["title"]}',
                recipients=[email],
                body=f"""
                {reminder['message']}
                
                Thời gian: {reminder['datetime']}
                
                ---
                Hệ thống Kế toán Pro
                """
            )
            mail.send(msg)
            return True
        except Exception as e:
            print(f"Lỗi gửi email: {e}")
            return False
    return False

def check_reminders():
    """Kiểm tra và gửi nhắc nhở (chạy nền)"""
    users = load_users()
    for username in users.keys():
        reminders = load_reminders(username)
        now = datetime.now()
        
        for reminder in reminders:
            if reminder.get('sent'):
                continue
                
            reminder_time = parser.parse(reminder['datetime'])
            if now >= reminder_time:
                # Gửi thông báo trong app
                add_notification(username, f'🔔 Nhắc nhở: {reminder["title"]}', 
                               reminder['message'], 'reminder')
                
                # Gửi email nếu bật
                if reminder.get('email_notify', False):
                    send_reminder_email(username, reminder)
                
                reminder['sent'] = True
        
        save_reminders(username, reminders)

# Lên lịch kiểm tra nhắc nhở mỗi phút
scheduler.add_job(func=check_reminders, trigger='interval', minutes=1)

# --- Routes ---
@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        users = load_users()
        
        if username in users and users[username]['password'] == password:
            session['username'] = username
            session['fullname'] = users[username]['fullname']
            flash('Đăng nhập thành công!', 'success')
            
            # Thêm thông báo chào mừng
            add_notification(username, '👋 Chào mừng bạn trở lại!', 
                           f'Chúc bạn một ngày làm việc hiệu quả, {users[username]["fullname"]}!',
                           'success')
            
            return redirect(url_for('dashboard'))
        else:
            flash('Tên đăng nhập hoặc mật khẩu không đúng!', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Đã đăng xuất!', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    transactions = load_transactions(session['username'])
    
    # Thống kê cơ bản
    tong_thu = sum(t['so_tien'] for t in transactions if t['loai'] == 'thu')
    tong_chi = sum(t['so_tien'] for t in transactions if t['loai'] == 'chi')
    so_du = tong_thu - tong_chi
    
    # Thống kê theo danh mục
    thu_theo_dm = {}
    chi_theo_dm = {}
    
    for t in transactions:
        dm = t.get('danh_muc', 'Khác')
        if t['loai'] == 'thu':
            thu_theo_dm[dm] = thu_theo_dm.get(dm, 0) + t['so_tien']
        else:
            chi_theo_dm[dm] = chi_theo_dm.get(dm, 0) + t['so_tien']
    
    # Dữ liệu cho biểu đồ
    chart_data = {
        'labels': list(chi_theo_dm.keys()),
        'values': list(chi_theo_dm.values())
    }
    
    # 5 giao dịch gần nhất
    recent_transactions = sorted(transactions, key=lambda x: x['ngay'], reverse=True)[:5]
    
    # Đếm thông báo chưa đọc
    notifications = load_notifications(session['username'])
    unread_count = sum(1 for n in notifications if not n.get('read', False))
    
    return render_template('dashboard.html', 
                         fullname=session['fullname'],
                         tong_thu=tong_thu,
                         tong_chi=tong_chi,
                         so_du=so_du,
                         chart_data=chart_data,
                         recent_transactions=recent_transactions,
                         thu_theo_dm=thu_theo_dm,
                         chi_theo_dm=chi_theo_dm,
                         unread_count=unread_count)

@app.route('/them_giaodich', methods=['GET', 'POST'])
def them_giaodich():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        loai = request.form['loai']
        danh_muc = request.form['danh_muc']
        mo_ta = request.form['mo_ta']
        so_tien = float(request.form['so_tien'])
        ngay = datetime.now().strftime('%d/%m/%Y %H:%M')
        
        giao_dich = {
            'loai': loai,
            'danh_muc': danh_muc,
            'mo_ta': mo_ta,
            'so_tien': so_tien,
            'ngay': ngay
        }
        
        transactions = load_transactions(session['username'])
        transactions.append(giao_dich)
        save_transactions(session['username'], transactions)
        
        # Kiểm tra ngân sách
        check_budget_alerts(session['username'])
        
        # Thêm thông báo thành công
        add_notification(session['username'], '✅ Thêm giao dịch thành công',
                        f'Đã thêm {mo_ta} với số tiền {so_tien:,.0f}đ',
                        'success')
        
        flash('Thêm giao dịch thành công!', 'success')
        return redirect(url_for('danh_sach'))
    
    return render_template('them_giaodich.html', categories=CATEGORIES)

@app.route('/danh_sach')
def danh_sach():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    transactions = load_transactions(session['username'])
    
    # Lọc theo tham số
    loai = request.args.get('loai', '')
    danh_muc = request.args.get('danh_muc', '')
    search = request.args.get('search', '')
    
    filtered = transactions
    
    if loai:
        filtered = [t for t in filtered if t['loai'] == loai]
    
    if danh_muc:
        filtered = [t for t in filtered if t.get('danh_muc', 'Khác') == danh_muc]
    
    if search:
        filtered = [t for t in filtered if search.lower() in t['mo_ta'].lower()]
    
    filtered = sorted(filtered, key=lambda x: x['ngay'], reverse=True)
    
    notifications = load_notifications(session['username'])
    unread_count = sum(1 for n in notifications if not n.get('read', False))
    
    return render_template('danh_sach.html', 
                         transactions=filtered,
                         categories=CATEGORIES,
                         loai=loai,
                         danh_muc=danh_muc,
                         search=search,
                         unread_count=unread_count)

@app.route('/sua_giaodich/<int:index>', methods=['GET', 'POST'])
def sua_giaodich(index):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    transactions = load_transactions(session['username'])
    
    if index < 0 or index >= len(transactions):
        flash('Giao dịch không tồn tại!', 'error')
        return redirect(url_for('danh_sach'))
    
    giao_dich = transactions[index]
    
    if request.method == 'POST':
        loai = request.form['loai']
        danh_muc = request.form['danh_muc']
        mo_ta = request.form['mo_ta']
        so_tien = float(request.form['so_tien'])
        ngay = request.form.get('ngay', giao_dich['ngay'])
        
        transactions[index] = {
            'loai': loai,
            'danh_muc': danh_muc,
            'mo_ta': mo_ta,
            'so_tien': so_tien,
            'ngay': ngay
        }
        
        save_transactions(session['username'], transactions)
        
        add_notification(session['username'], '✏️ Cập nhật giao dịch',
                        f'Đã sửa giao dịch {mo_ta}',
                        'info')
        
        flash('Cập nhật giao dịch thành công!', 'success')
        return redirect(url_for('danh_sach'))
    
    notifications = load_notifications(session['username'])
    unread_count = sum(1 for n in notifications if not n.get('read', False))
    
    return render_template('sua_giaodich.html', giao_dich=giao_dich, index=index, 
                         categories=CATEGORIES, unread_count=unread_count)

@app.route('/xoa_giaodich/<int:index>')
def xoa_giaodich(index):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    transactions = load_transactions(session['username'])
    if 0 <= index < len(transactions):
        deleted = transactions[index]
        del transactions[index]
        save_transactions(session['username'], transactions)
        
        add_notification(session['username'], '🗑️ Đã xóa giao dịch',
                        f'Đã xóa {deleted["mo_ta"]} - {deleted["so_tien"]:,.0f}đ',
                        'warning')
        
        flash('Đã xóa giao dịch!', 'success')
    
    return redirect(url_for('danh_sach'))

@app.route('/notifications')
def notifications():
    """Xem tất cả thông báo"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    notifications = load_notifications(session['username'])
    
    # Đánh dấu tất cả là đã đọc
    for n in notifications:
        n['read'] = True
    save_notifications(session['username'], notifications)
    
    return render_template('notifications.html', notifications=notifications)

@app.route('/mark_notification_read/<int:notif_id>')
def mark_notification_read(notif_id):
    """Đánh dấu đã đọc thông báo"""
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    notifications = load_notifications(session['username'])
    for n in notifications:
        if n['id'] == notif_id:
            n['read'] = True
            break
    
    save_notifications(session['username'], notifications)
    return jsonify({'success': True})

@app.route('/reminders')
def reminders():
    """Quản lý nhắc nhở"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    reminders = load_reminders(session['username'])
    notifications = load_notifications(session['username'])
    unread_count = sum(1 for n in notifications if not n.get('read', False))
    
    return render_template('reminders.html', reminders=reminders, unread_count=unread_count)

@app.route('/add_reminder', methods=['POST'])
def add_reminder():
    """Thêm nhắc nhở mới"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    title = request.form['title']
    message = request.form['message']
    datetime_str = request.form['datetime']
    email_notify = request.form.get('email_notify') == 'on'
    
    reminder = {
        'id': int(datetime.now().timestamp()),
        'title': title,
        'message': message,
        'datetime': datetime_str,
        'email_notify': email_notify,
        'sent': False,
        'created': datetime.now().strftime('%d/%m/%Y %H:%M')
    }
    
    reminders = load_reminders(session['username'])
    reminders.append(reminder)
    save_reminders(session['username'], reminders)
    
    add_notification(session['username'], '⏰ Đã tạo nhắc nhở',
                    f'Nhắc nhở "{title}" sẽ được gửi vào {datetime_str}',
                    'success')
    
    flash('Đã thêm nhắc nhở!', 'success')
    return redirect(url_for('reminders'))

@app.route('/delete_reminder/<int:reminder_id>')
def delete_reminder(reminder_id):
    """Xóa nhắc nhở"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    reminders = load_reminders(session['username'])
    reminders = [r for r in reminders if r['id'] != reminder_id]
    save_reminders(session['username'], reminders)
    
    flash('Đã xóa nhắc nhở!', 'success')
    return redirect(url_for('reminders'))

@app.route('/export_excel')
def export_excel():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    transactions = load_transactions(session['username'])
    
    # Chuyển đổi dữ liệu thành DataFrame
    df = pd.DataFrame(transactions)
    
    # Xuất ra Excel
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Giao dịch', index=False)
    
    output.seek(0)
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'baocao_{session["username"]}_{datetime.now().strftime("%Y%m%d")}.xlsx'
    )

@app.route('/api/stats')
def api_stats():
    """API trả về dữ liệu thống kê cho biểu đồ"""
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    transactions = load_transactions(session['username'])
    
    # Thống kê theo tháng
    monthly_stats = {}
    for t in transactions:
        month = t['ngay'][:7]  # Lấy MM/YYYY
        if month not in monthly_stats:
            monthly_stats[month] = {'thu': 0, 'chi': 0}
        
        if t['loai'] == 'thu':
            monthly_stats[month]['thu'] += t['so_tien']
        else:
            monthly_stats[month]['chi'] += t['so_tien']
    
    return jsonify(monthly_stats)

@app.route('/sync_cloud', methods=['POST'])
def sync_cloud():
    """Đồng bộ dữ liệu lên cloud (Google Drive)"""
    if 'username' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        # Lấy dữ liệu cần đồng bộ
        transactions = load_transactions(session['username'])
        reminders = load_reminders(session['username'])
        
        # Tạo file backup
        backup_data = {
            'username': session['username'],
            'transactions': transactions,
            'reminders': reminders,
            'timestamp': datetime.now().isoformat()
        }
        
        # Lưu file backup
        backup_file = f"backup_{session['username']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(backup_file, 'w', encoding='utf-8') as f:
            json.dump(backup_data, f, ensure_ascii=False, indent=2)
        
        # TODO: Upload lên Google Drive (cần cấu hình thêm)
        # Hiện tại chỉ tạo file backup local
        
        add_notification(session['username'], '☁️ Đồng bộ thành công',
                        f'Đã tạo bản sao lưu: {backup_file}',
                        'success')
        
        return jsonify({'success': True, 'message': 'Đã tạo bản sao lưu thành công!'})
    
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    """Cài đặt người dùng"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    users = load_users()
    user = users.get(session['username'], {})
    
    if request.method == 'POST':
        # Cập nhật email
        email = request.form.get('email', '')
        user['email'] = email
        
        # Cập nhật mật khẩu nếu có
        new_password = request.form.get('new_password')
        if new_password:
            user['password'] = new_password
            flash('Đã đổi mật khẩu thành công!', 'success')
        
        users[session['username']] = user
        save_users(users)
        
        flash('Đã cập nhật cài đặt!', 'success')
        return redirect(url_for('settings'))
    
    notifications = load_notifications(session['username'])
    unread_count = sum(1 for n in notifications if not n.get('read', False))
    
    return render_template('settings.html', user=user, unread_count=unread_count)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)