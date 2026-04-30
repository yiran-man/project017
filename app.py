import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import os

# 数据库文件路径
DB_PATH = "library.db"

def init_db():
    """初始化数据库，创建表结构"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 创建图书表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        isbn TEXT,
        category TEXT,
        stock INTEGER DEFAULT 0,
        publish_date TEXT,
        create_time TEXT DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 创建借阅记录表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS borrow_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL,
        borrower_name TEXT NOT NULL,
        borrow_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        status TEXT DEFAULT '借阅中',
        FOREIGN KEY (book_id) REFERENCES books (id)
    )
    ''')
    
    conn.commit()
    conn.close()

def get_connection():
    """获取数据库连接"""
    return sqlite3.connect(DB_PATH)

# ==================== 图书管理模块 ====================

def add_book(title, author, isbn, category, stock, publish_date):
    """添加图书"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO books (title, author, isbn, category, stock, publish_date)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (title, author, isbn, category, stock, publish_date))
    conn.commit()
    conn.close()

def update_book(book_id, title, author, isbn, category, stock, publish_date):
    """更新图书信息"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE books 
        SET title=?, author=?, isbn=?, category=?, stock=?, publish_date=?
        WHERE id=?
    ''', (title, author, isbn, category, stock, publish_date, book_id))
    conn.commit()
    conn.close()

def delete_book(book_id):
    """删除图书"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM books WHERE id=?', (book_id,))
    conn.commit()
    conn.close()

def get_all_books():
    """获取所有图书"""
    conn = get_connection()
    df = pd.read_sql_query('SELECT * FROM books ORDER BY id DESC', conn)
    conn.close()
    return df

def get_book_by_id(book_id):
    """根据ID获取图书"""
    conn = get_connection()
    df = pd.read_sql_query('SELECT * FROM books WHERE id=?', conn, params=(book_id,))
    conn.close()
    return df

def get_all_categories():
    """获取所有分类"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT category FROM books WHERE category IS NOT NULL AND category != ""')
    categories = [row[0] for row in cursor.fetchall()]
    conn.close()
    return categories

# ==================== 借阅管理模块 ====================

def borrow_book(book_id, borrower_name, borrow_date, due_days=30):
    """借阅图书"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 检查库存
    cursor.execute('SELECT stock FROM books WHERE id=?', (book_id,))
    stock = cursor.fetchone()[0]
    
    if stock <= 0:
        conn.close()
        return False, "库存不足"
    
    # 计算应还日期
    due_date = (datetime.strptime(borrow_date, '%Y-%m-%d') + timedelta(days=due_days)).strftime('%Y-%m-%d')
    
    # 添加借阅记录
    cursor.execute('''
        INSERT INTO borrow_records (book_id, borrower_name, borrow_date, due_date, status)
        VALUES (?, ?, ?, ?, '借阅中')
    ''', (book_id, borrower_name, borrow_date, due_date))
    
    # 减少库存
    cursor.execute('UPDATE books SET stock = stock - 1 WHERE id=?', (book_id,))
    
    conn.commit()
    conn.close()
    return True, "借阅成功"

def return_book(record_id):
    """归还图书"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 获取记录信息
    cursor.execute('SELECT book_id FROM borrow_records WHERE id=?', (record_id,))
    book_id = cursor.fetchone()[0]
    
    # 更新借阅记录
    return_date = datetime.now().strftime('%Y-%m-%d')
    cursor.execute('''
        UPDATE borrow_records 
        SET return_date=?, status='已归还'
        WHERE id=?
    ''', (return_date, record_id))
    
    # 增加库存
    cursor.execute('UPDATE books SET stock = stock + 1 WHERE id=?', (book_id,))
    
    conn.commit()
    conn.close()

def get_all_borrow_records():
    """获取所有借阅记录，关联图书信息"""
    conn = get_connection()
    query = '''
        SELECT br.*, b.title as book_title, b.author as book_author, b.isbn as book_isbn
        FROM borrow_records br
        LEFT JOIN books b ON br.book_id = b.id
        ORDER BY br.id DESC
    '''
    df = pd.read_sql_query(query, conn)
    conn.close()
    df = df.fillna('')
    return df

def filter_borrow_records(status_filter):
    """根据状态筛选借阅记录"""
    df = get_all_borrow_records()
    
    # 计算逾期状态
    today = datetime.now().strftime('%Y-%m-%d')
    df['is_overdue'] = (df['status'] == '借阅中') & (df['due_date'] < today)
    
    if status_filter == '全部':
        return df
    elif status_filter == '借阅中':
        return df[df['status'] == '借阅中']
    elif status_filter == '已归还':
        return df[df['status'] == '已归还']
    elif status_filter == '逾期':
        return df[df['is_overdue']]
    else:
        return df

# ==================== 搜索功能 ====================

def search_books(title_keyword=None, author_keyword=None, isbn=None, category=None):
    """多条件搜索图书"""
    conn = get_connection()
    query = 'SELECT * FROM books WHERE 1=1'
    params = []
    
    if title_keyword:
        query += ' AND title LIKE ?'
        params.append(f'%{title_keyword}%')
    
    if author_keyword:
        query += ' AND author LIKE ?'
        params.append(f'%{author_keyword}%')
    
    if isbn:
        query += ' AND isbn = ?'
        params.append(isbn)
    
    if category:
        query += ' AND category = ?'
        params.append(category)
    
    query += ' ORDER BY id DESC'
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

# ==================== 页面函数 ====================

def book_management_page():
    """图书管理页面"""
    st.header("📚 图书管理")
    
    # 添加图书表单
    st.subheader("添加图书")
    with st.form("add_book_form"):
        col1, col2 = st.columns(2)
        with col1:
            title = st.text_input("书名*")
            author = st.text_input("作者*")
            isbn = st.text_input("ISBN")
            category = st.text_input("分类")
        with col2:
            stock = st.number_input("库存数量", min_value=0, value=1)
            publish_date = st.date_input("出版日期", datetime.now())
        
        submitted = st.form_submit_button("添加图书")
        
        if submitted:
            if not title or not author:
                st.error("书名和作者为必填项！")
            else:
                add_book(title, author, isbn, category, int(stock), publish_date.strftime('%Y-%m-%d'))
                st.success(f"图书《{title}》添加成功！")
                st.rerun()
    
    st.markdown("---")
    
    # 图书列表
    st.subheader("图书列表")
    books_df = get_all_books()
    
    if not books_df.empty:
        # 分页功能
        page_size = 10
        total_pages = (len(books_df) + page_size - 1) // page_size
        
        col1, col2 = st.columns([1, 3])
        with col1:
            page = st.number_input("页码", min_value=1, max_value=total_pages, value=1)
        
        start_idx = (page - 1) * page_size
        end_idx = min(start_idx + page_size, len(books_df))
        display_df = books_df.iloc[start_idx:end_idx]
        
        # 显示图书表格
        st.dataframe(
            display_df.drop(columns=['create_time']),
            use_container_width=True,
            column_config={
                "id": "ID",
                "title": "书名",
                "author": "作者",
                "isbn": "ISBN",
                "category": "分类",
                "stock": "库存",
                "publish_date": "出版日期"
            }
        )
        
        # 编辑和删除操作
        st.subheader("编辑/删除图书")
        book_ids = books_df['id'].tolist()
        book_titles = [f"{row['id']} - {row['title']}" for _, row in books_df.iterrows()]
        
        col1, col2 = st.columns(2)
        with col1:
            action = st.radio("选择操作", ["编辑", "删除"])
        
        with col2:
            selected_book = st.selectbox("选择图书", book_titles)
            if selected_book:
                selected_id = int(selected_book.split(" - ")[0])
                book_to_edit = get_book_by_id(selected_id)
                
                if not book_to_edit.empty:
                    book_data = book_to_edit.iloc[0]
                    
                    if action == "编辑":
                        with st.form(f"edit_form_{selected_id}"):
                            new_title = st.text_input("书名", value=book_data['title'])
                            new_author = st.text_input("作者", value=book_data['author'])
                            new_isbn = st.text_input("ISBN", value=book_data['isbn'] if book_data['isbn'] else "")
                            new_category = st.text_input("分类", value=book_data['category'] if book_data['category'] else "")
                            new_stock = st.number_input("库存", min_value=0, value=int(book_data['stock']))
                            new_publish_date = st.date_input(
                                "出版日期",
                                datetime.strptime(book_data['publish_date'], '%Y-%m-%d') if book_data['publish_date'] else datetime.now()
                            )
                            
                            if st.form_submit_button("保存修改"):
                                update_book(
                                    selected_id, new_title, new_author, new_isbn, 
                                    new_category, int(new_stock), new_publish_date.strftime('%Y-%m-%d')
                                )
                                st.success("图书信息已更新！")
                                st.rerun()
                    else:  # 删除
                        st.warning(f"确定要删除图书《{book_data['title']}》吗？")
                        if st.button("确认删除", type="primary"):
                            delete_book(selected_id)
                            st.success(f"图书《{book_data['title']}》已删除！")
                            st.rerun()
    else:
        st.info("暂无图书数据，请添加图书。")

def borrow_management_page():
    """借阅管理页面"""
    st.header("📖 借阅管理")
    
    # 借阅登记
    st.subheader("借阅登记")
    books_df = get_all_books()
    available_books = books_df[books_df['stock'] > 0] if not books_df.empty else books_df
    
    if not available_books.empty:
        with st.form("borrow_form"):
            col1, col2 = st.columns(2)
            with col1:
                # 显示可借阅的图书
                book_options = [f"{row['id']} - {row['title']} (库存:{row['stock']})" 
                                for _, row in available_books.iterrows()]
                selected_book = st.selectbox("选择图书", book_options)
                borrower_name = st.text_input("借阅人姓名")
            
            with col2:
                borrow_date = st.date_input("借阅日期", datetime.now())
                due_days = st.number_input("借阅天数", min_value=1, value=30)
            
            if st.form_submit_button("确认借阅"):
                if not selected_book or not borrower_name:
                    st.error("请填写完整的借阅信息！")
                else:
                    book_id = int(selected_book.split(" - ")[0])
                    success, message = borrow_book(
                        book_id, borrower_name, 
                        borrow_date.strftime('%Y-%m-%d'),
                        int(due_days)
                    )
                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)
    else:
        st.info("当前没有可借阅的图书。")
    
    st.markdown("---")
    
    # 借阅记录
    st.subheader("借阅记录")
    
    # 筛选选项
    status_filter = st.selectbox(
        "状态筛选",
        ["全部", "借阅中", "已归还", "逾期"]
    )
    
    records_df = filter_borrow_records(status_filter)
    
    if not records_df.empty:
        # 显示表格
        display_df = records_df[['id', 'book_title', 'book_author', 'borrower_name', 
                                  'borrow_date', 'due_date', 'return_date', 'status', 'is_overdue']]
        
        # 自定义样式：逾期标红
        def highlight_overdue(row):
            if row['is_overdue']:
                return ['background-color: #ffcccc'] * len(row)
            return [''] * len(row)
        
        # 准备显示数据
        display_df_styled = display_df.copy()
        display_df_styled['状态'] = display_df_styled.apply(
            lambda x: '逾期' if x['is_overdue'] else x['status'],
            axis=1
        )
        display_df_styled = display_df_styled.drop(columns=['is_overdue'])
        
        # 使用带样式的方式显示
        st.markdown("**说明：逾期记录标红显示**")
        
        # 转换为HTML并添加样式
        html = '<table border="1" style="width:100%; border-collapse: collapse;">'
        html += '<tr style="background-color: #f0f0f0;">'
        for col in ['ID', '书名', '作者', '借阅人', '借阅日期', '应还日期', '归还日期', '状态']:
            html += f'<th style="padding: 8px; text-align: left;">{col}</th>'
        html += '</tr>'
        
        for _, row in display_df.iterrows():
            bg_color = 'background-color: #ffcccc;' if row['is_overdue'] else ''
            status_text = '逾期' if row['is_overdue'] else row['status']
            html += f'<tr style="{bg_color}">'
            html += f'<td style="padding: 8px;">{row["id"]}</td>'
            html += f'<td style="padding: 8px;">{row["book_title"]}</td>'
            html += f'<td style="padding: 8px;">{row["book_author"]}</td>'
            html += f'<td style="padding: 8px;">{row["borrower_name"]}</td>'
            html += f'<td style="padding: 8px;">{row["borrow_date"]}</td>'
            html += f'<td style="padding: 8px;">{row["due_date"]}</td>'
            html += f'<td style="padding: 8px;">{row["return_date"] if row["return_date"] else ""}</td>'
            html += f'<td style="padding: 8px; font-weight: bold;">{status_text}</td>'
            html += '</tr>'
        html += '</table>'
        st.markdown(html, unsafe_allow_html=True)
        
        # 归还操作
        st.subheader("归还操作")
        # 只显示借阅中的记录
        borrowing_df = records_df[records_df['status'] == '借阅中']
        
        if not borrowing_df.empty:
            return_options = [
                f"{row['id']} - {row['book_title']} (借阅人: {row['borrower_name']})" 
                for _, row in borrowing_df.iterrows()
            ]
            selected_return = st.selectbox("选择要归还的图书", return_options)
            
            if selected_return:
                return_id = int(selected_return.split(" - ")[0])
                if st.button("确认归还", type="primary"):
                    return_book(return_id)
                    st.success("归还成功！")
                    st.rerun()
        else:
            st.info("当前没有正在借阅的记录。")
    else:
        st.info("暂无借阅记录。")

def search_stats_page():
    """搜索统计页面"""
    st.header("🔍 搜索统计")
    
    st.subheader("多条件搜索")
    
    # 搜索表单
    with st.form("search_form"):
        col1, col2 = st.columns(2)
        with col1:
            title_keyword = st.text_input("书名关键词（模糊匹配）")
            author_keyword = st.text_input("作者关键词（模糊匹配）")
        
        with col2:
            isbn_exact = st.text_input("ISBN（精确匹配）")
            
            # 获取所有分类
            categories = get_all_categories()
            category_options = [""] + categories
            selected_category = st.selectbox("分类筛选", category_options)
        
        search_btn = st.form_submit_button("搜索")
    
    # 执行搜索
    if search_btn:
        result_df = search_books(
            title_keyword=title_keyword if title_keyword else None,
            author_keyword=author_keyword if author_keyword else None,
            isbn=isbn_exact if isbn_exact else None,
            category=selected_category if selected_category else None
        )
        
        if not result_df.empty:
            st.success(f"找到 {len(result_df)} 条记录")
            st.dataframe(
                result_df.drop(columns=['create_time']),
                use_container_width=True,
                column_config={
                    "id": "ID",
                    "title": "书名",
                    "author": "作者",
                    "isbn": "ISBN",
                    "category": "分类",
                    "stock": "库存",
                    "publish_date": "出版日期"
                }
            )
        else:
            st.info("未找到符合条件的图书。")
    else:
        # 默认显示统计信息
        st.subheader("📊 统计信息")
        
        books_df = get_all_books()
        records_df = get_all_borrow_records()
        
        # 统计数据
        total_books = len(books_df)
        total_stock = books_df['stock'].sum() if not books_df.empty else 0
        total_records = len(records_df)
        borrowing_records = len(records_df[records_df['status'] == '借阅中']) if not records_df.empty else 0
        
        # 计算逾期
        today = datetime.now().strftime('%Y-%m-%d')
        overdue_records = len(records_df[(records_df['status'] == '借阅中') & (records_df['due_date'] < today)]) if not records_df.empty else 0
        
        # 显示统计卡片
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("总图书数", f"{total_books} 种")
        
        with col2:
            st.metric("总库存量", f"{total_stock} 册")
        
        with col3:
            st.metric("当前借阅", f"{borrowing_records} 本")
        
        with col4:
            st.metric("逾期未还", f"{overdue_records} 本")
        
        # 分类统计
        if not books_df.empty and 'category' in books_df.columns:
            st.subheader("📂 分类统计")
            category_stats = books_df.groupby('category').agg({
                'id': 'count',
                'stock': 'sum'
            }).reset_index()
            category_stats.columns = ['分类', '图书种类', '库存数量']
            category_stats = category_stats[category_stats['分类'].notna() & (category_stats['分类'] != '')]
            
            if not category_stats.empty:
                st.dataframe(category_stats, use_container_width=True, hide_index=True)

def main():
    """主函数，应用入口"""
    # 初始化数据库
    init_db()
    
    # 页面配置
    st.set_page_config(
        page_title="图书管理系统",
        page_icon="📚",
        layout="wide"
    )
    
    # 侧边栏导航
    st.sidebar.title("📚 图书管理系统")
    
    # 导航菜单
    page = st.sidebar.radio(
        "选择页面",
        ["图书管理", "借阅管理", "搜索统计"]
    )
    
    st.sidebar.markdown("---")
    st.sidebar.info(f"当前时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 根据选择显示对应页面
    if page == "图书管理":
        book_management_page()
    elif page == "借阅管理":
        borrow_management_page()
    else:
        search_stats_page()

if __name__ == "__main__":
    main()
