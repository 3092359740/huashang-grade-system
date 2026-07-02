"""
华商创新班成绩管理系统 - HSC Innovation Class Grade Management System
Flask + SQLite + Chart.js
"""
import os
import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, g

app = Flask(__name__)
app.secret_key = 'huashang-grade-system-2026-secret'
DATABASE = os.path.join(os.path.dirname(__file__), 'database', 'grades.db')

# ===================== 数据库 =====================
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db:
        db.close()

def init_db():
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
    db = sqlite3.connect(DATABASE)
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'teacher',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_no TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            gender TEXT DEFAULT '男',
            phone TEXT,
            email TEXT,
            class_name TEXT DEFAULT '创新班',
            enrollment_year INTEGER DEFAULT 2024,
            status TEXT DEFAULT '在读',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            credit REAL DEFAULT 3.0,
            category TEXT DEFAULT '必修',
            sort_order INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            score REAL NOT NULL,
            semester TEXT NOT NULL,
            exam_type TEXT DEFAULT '期末',
            remarks TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            UNIQUE(student_id, subject_id, semester, exam_type)
        );

        INSERT OR IGNORE INTO users (username, password, role) VALUES ('admin', 'admin123', 'admin');
        INSERT OR IGNORE INTO users (username, password, role) VALUES ('teacher', 'teacher123', 'teacher');

        INSERT OR IGNORE INTO subjects (name, credit, category, sort_order) VALUES
            ('高等数学', 5.0, '必修', 1),
            ('线性代数', 3.0, '必修', 2),
            ('概率论与数理统计', 3.0, '必修', 3),
            ('大学英语', 4.0, '必修', 4),
            ('程序设计基础', 4.0, '必修', 5),
            ('数据结构与算法', 4.0, '必修', 6),
            ('数据库原理', 3.0, '必修', 7),
            ('操作系统', 3.0, '必修', 8),
            ('计算机网络', 3.0, '必修', 9),
            ('软件工程', 3.0, '必修', 10),
            ('马克思主义原理', 2.0, '公共必修', 11),
            ('体育', 1.0, '公共必修', 12);
    ''')
    db.commit()
    db.close()

# ===================== 认证 =====================
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username', '')
    password = data.get('password', '')
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE username=? AND password=?',
                      (username, password)).fetchone()
    if user:
        session['user'] = dict(user)
        return jsonify({'success': True, 'user': dict(user)})
    return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

@app.route('/api/logout')
def logout():
    session.pop('user', None)
    return jsonify({'success': True})

@app.route('/api/me')
def get_me():
    if 'user' in session:
        return jsonify({'authenticated': True, 'user': session['user']})
    return jsonify({'authenticated': False})

# ===================== 学生管理 =====================
@app.route('/api/students')
def get_students():
    db = get_db()
    search = request.args.get('search', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset = (page - 1) * per_page

    if search:
        students = db.execute(
            'SELECT * FROM students WHERE name LIKE ? OR student_no LIKE ? ORDER BY student_no LIMIT ? OFFSET ?',
            (f'%{search}%', f'%{search}%', per_page, offset)).fetchall()
        total = db.execute(
            'SELECT COUNT(*) FROM students WHERE name LIKE ? OR student_no LIKE ?',
            (f'%{search}%', f'%{search}%')).fetchone()[0]
    else:
        students = db.execute('SELECT * FROM students ORDER BY student_no LIMIT ? OFFSET ?',
                              (per_page, offset)).fetchall()
        total = db.execute('SELECT COUNT(*) FROM students').fetchone()[0]

    return jsonify({
        'students': [dict(s) for s in students],
        'total': total,
        'page': page,
        'per_page': per_page
    })

@app.route('/api/students', methods=['POST'])
def add_student():
    data = request.get_json()
    db = get_db()
    try:
        cursor = db.execute('INSERT INTO students (student_no, name, gender, phone, email, class_name, enrollment_year) VALUES (?,?,?,?,?,?,?)',
                    (data['student_no'], data['name'], data.get('gender', '男'),
                     data.get('phone', ''), data.get('email', ''),
                     data.get('class_name', '创新班'), data.get('enrollment_year', 2024)))
        db.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'message': '学号已存在'}), 400

@app.route('/api/students/<int:sid>', methods=['PUT'])
def update_student(sid):
    data = request.get_json()
    db = get_db()
    db.execute('UPDATE students SET name=?, gender=?, phone=?, email=?, class_name=?, enrollment_year=?, status=? WHERE id=?',
               (data['name'], data.get('gender', '男'), data.get('phone', ''),
                data.get('email', ''), data.get('class_name', '创新班'),
                data.get('enrollment_year', 2024), data.get('status', '在读'), sid))
    db.commit()
    return jsonify({'success': True})

@app.route('/api/students/<int:sid>', methods=['DELETE'])
def delete_student(sid):
    db = get_db()
    db.execute('DELETE FROM grades WHERE student_id=?', (sid,))
    db.execute('DELETE FROM students WHERE id=?', (sid,))
    db.commit()
    return jsonify({'success': True})

@app.route('/api/students/<int:sid>')
def get_student(sid):
    db = get_db()
    student = db.execute('SELECT * FROM students WHERE id=?', (sid,)).fetchone()
    if student:
        return jsonify(dict(student))
    return jsonify({'error': '未找到'}), 404

# ===================== 科目管理 =====================
@app.route('/api/subjects')
def get_subjects():
    db = get_db()
    subjects = db.execute('SELECT * FROM subjects ORDER BY sort_order').fetchall()
    return jsonify([dict(s) for s in subjects])

@app.route('/api/subjects', methods=['POST'])
def add_subject():
    data = request.get_json()
    db = get_db()
    try:
        cursor = db.execute('INSERT INTO subjects (name, credit, category) VALUES (?,?,?)',
                    (data['name'], data.get('credit', 3.0), data.get('category', '必修')))
        db.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'message': '科目已存在'}), 400

# ===================== 成绩管理 =====================
@app.route('/api/grades', methods=['POST'])
def add_grade():
    data = request.get_json()
    db = get_db()
    try:
        db.execute('INSERT OR REPLACE INTO grades (student_id, subject_id, score, semester, exam_type, remarks) VALUES (?,?,?,?,?,?)',
                   (data['student_id'], data['subject_id'], data['score'],
                    data.get('semester', '2024-2025-1'), data.get('exam_type', '期末'),
                    data.get('remarks', '')))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400

@app.route('/api/grades/query')
def query_grades():
    db = get_db()
    semester = request.args.get('semester', '')
    subject_id = request.args.get('subject_id', '')
    student_no = request.args.get('student_no', '')

    sql = '''SELECT g.id, g.score, g.semester, g.exam_type, g.remarks, g.created_at,
             s.id as student_id, s.student_no, s.name as student_name, s.gender, s.class_name,
             sub.id as subject_id, sub.name as subject_name, sub.credit, sub.category
             FROM grades g
             JOIN students s ON g.student_id = s.id
             JOIN subjects sub ON g.subject_id = sub.id
             WHERE 1=1'''
    params = []
    if semester:
        sql += ' AND g.semester = ?'
        params.append(semester)
    if subject_id:
        sql += ' AND g.subject_id = ?'
        params.append(subject_id)
    if student_no:
        sql += ' AND s.student_no LIKE ?'
        params.append(f'%{student_no}%')
    sql += ' ORDER BY s.student_no, sub.sort_order'

    grades = db.execute(sql, params).fetchall()
    return jsonify([dict(g) for g in grades])

@app.route('/api/grades/stats')
def grade_stats():
    db = get_db()
    semester = request.args.get('semester', '')

    # 总体统计
    sql = '''SELECT COUNT(DISTINCT student_id) as total_students,
             ROUND(AVG(score), 2) as avg_score,
             ROUND(MAX(score), 2) as max_score,
             ROUND(MIN(score), 2) as min_score,
             ROUND(SUM(CASE WHEN score >= 90 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as excellent_rate,
             ROUND(SUM(CASE WHEN score < 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as fail_rate
             FROM grades WHERE 1=1'''
    params = []
    if semester:
        sql += ' AND semester = ?'
        params.append(semester)
    overall = dict(db.execute(sql, params).fetchone())

    # 各科统计
    sub_sql = '''SELECT sub.name, sub.category,
                 ROUND(AVG(g.score), 2) as avg_score,
                 ROUND(MAX(g.score), 2) as max_score,
                 ROUND(MIN(g.score), 2) as min_score,
                 COUNT(*) as count,
                 ROUND(SUM(CASE WHEN g.score >= 90 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as excellent_rate,
                 ROUND(SUM(CASE WHEN g.score < 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as fail_rate
                 FROM grades g JOIN subjects sub ON g.subject_id = sub.id
                 WHERE 1=1'''
    if semester:
        sub_sql += ' AND g.semester = ?'
    sub_sql += ' GROUP BY sub.id ORDER BY sub.sort_order'
    subjects_stats = [dict(r) for r in db.execute(sub_sql, params).fetchall()]

    # 分数段分布
    dist_sql = '''SELECT
        SUM(CASE WHEN score >= 90 THEN 1 ELSE 0 END) as level_a,
        SUM(CASE WHEN score >= 80 AND score < 90 THEN 1 ELSE 0 END) as level_b,
        SUM(CASE WHEN score >= 70 AND score < 80 THEN 1 ELSE 0 END) as level_c,
        SUM(CASE WHEN score >= 60 AND score < 70 THEN 1 ELSE 0 END) as level_d,
        SUM(CASE WHEN score < 60 THEN 1 ELSE 0 END) as level_f
        FROM grades WHERE 1=1'''
    if semester:
        dist_sql += ' AND semester = ?'
    distribution = dict(db.execute(dist_sql, params).fetchone())

    # 排名 (加权平均)
    rank_sql = '''SELECT s.student_no, s.name, s.class_name,
                  ROUND(SUM(g.score * sub.credit) / SUM(sub.credit), 2) as weighted_avg
                  FROM grades g
                  JOIN students s ON g.student_id = s.id
                  JOIN subjects sub ON g.subject_id = sub.id
                  WHERE sub.category = '必修' '''
    if semester:
        rank_sql += ' AND g.semester = ?'
    rank_sql += ' GROUP BY s.id ORDER BY weighted_avg DESC LIMIT 20'
    rankings = [dict(r) for r in db.execute(rank_sql, params).fetchall()]

    # 各学期趋势
    trend_sql = '''SELECT semester,
                   ROUND(AVG(score), 2) as avg_score,
                   COUNT(DISTINCT student_id) as student_count
                   FROM grades GROUP BY semester ORDER BY semester'''
    trends = [dict(r) for r in db.execute(trend_sql).fetchall()]

    return jsonify({
        'overall': overall,
        'subjects_stats': subjects_stats,
        'distribution': distribution,
        'rankings': rankings,
        'trends': trends
    })

@app.route('/api/grades/student/<int:sid>')
def student_grades(sid):
    db = get_db()
    grades = db.execute('''SELECT g.*, sub.name as subject_name, sub.credit, sub.category
                           FROM grades g JOIN subjects sub ON g.subject_id = sub.id
                           WHERE g.student_id = ? ORDER BY g.semester, sub.sort_order''', (sid,)).fetchall()
    return jsonify([dict(g) for g in grades])

@app.route('/api/grades/batch', methods=['POST'])
def batch_grades():
    data = request.get_json()
    db = get_db()
    grades_list = data.get('grades', [])
    try:
        for g in grades_list:
            db.execute('INSERT OR REPLACE INTO grades (student_id, subject_id, score, semester, exam_type, remarks) VALUES (?,?,?,?,?,?)',
                       (g['student_id'], g['subject_id'], g['score'],
                        g.get('semester', '2024-2025-1'), g.get('exam_type', '期末'), g.get('remarks', '')))
        db.commit()
        return jsonify({'success': True, 'count': len(grades_list)})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400

# ===================== 数据导入 =====================
@app.route('/api/demo-data', methods=['POST'])
def generate_demo_data():
    """生成演示数据"""
    db = get_db()
    # 清空现有数据
    db.execute('DELETE FROM grades')
    db.execute('DELETE FROM students')
    db.commit()

    # 生成30名学生
    import random
    random.seed(42)
    surnames = ['张', '李', '王', '刘', '陈', '杨', '赵', '黄', '周', '吴',
                '徐', '孙', '胡', '朱', '高', '林', '何', '郭', '马', '罗',
                '梁', '宋', '郑', '谢', '韩', '唐', '冯', '于', '董', '萧']
    names_given = ['伟', '芳', '娜', '敏', '静', '丽', '强', '磊', '洋', '勇',
                   '艳', '杰', '娟', '涛', '明', '超', '秀英', '华', '慧', '鑫',
                   '桂英', '文', '婷', '飞', '玉兰', '斌', '玲', '军', '刚', '建华']

    students = []
    for i in range(30):
        no = f'2024{1001+i:04d}'
        name = random.choice(surnames) + random.choice(names_given)
        gender = '女' if random.random() > 0.55 else '男'
        phone = f'138{random.randint(10000000,99999999)}'
        email = f'{no}@hsc.edu.cn'
        db.execute('INSERT INTO students (student_no, name, gender, phone, email) VALUES (?,?,?,?,?)',
                   (no, name, gender, phone, email))
        students.append(db.execute('SELECT last_insert_rowid()').fetchone()[0])

    # 获取科目
    subjects = db.execute('SELECT id, credit FROM subjects').fetchall()

    # 生成两个学期的成绩
    semesters = ['2024-2025-1', '2024-2025-2']
    for sem in semesters:
        for sid in students:
            for sub in subjects:
                # 正态分布模拟成绩,均值75,标准差12
                score = round(random.gauss(75, 12), 1)
                score = max(0, min(100, score))
                score = round(score)  # 整数
                db.execute('INSERT INTO grades (student_id, subject_id, score, semester) VALUES (?,?,?,?)',
                           (sid, sub['id'], score, sem))

    db.commit()
    return jsonify({'success': True, 'students': len(students), 'message': '演示数据已生成'})

# ===================== 页面路由 =====================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

# ===================== 初始化 =====================
with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
