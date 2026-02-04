import customtkinter as ctk 
from tkinter import messagebox, simpledialog, Toplevel, Listbox
from tkinter import ttk 
import sqlite3
import datetime
import os
import subprocess 
import random 

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.units import cm
except ImportError:
    messagebox.showerror("Missing Library", "ไม่พบไลบรารี 'reportlab'\nกรุณาติดตั้งด้วยคำสั่ง: pip install reportlab")
    exit()

DB_NAME = 'company_inventory.db'     
THAI_FONT = 'THSarabunNew.ttf' 
PAGESIZE = A4 

#1. ส่วนของฐานข้อมูล (Database Functions)

def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def create_tables():

    conn = connect_db()
    c = conn.cursor()
    try:
        # categories
        c.execute('''CREATE TABLE IF NOT EXISTS categories (
                category_id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_name VARCHAR(100) NOT NULL UNIQUE, description TEXT)''')
        
        # suppliers
        c.execute('''CREATE TABLE IF NOT EXISTS suppliers (
                supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_name VARCHAR(150) NOT NULL UNIQUE,
                contact_number VARCHAR(20), address TEXT)''')
        
        # customers
        c.execute('''CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name VARCHAR(150) NOT NULL UNIQUE,
                contact_number VARCHAR(20), address TEXT)''')
        
        # products 
        c.execute('''
            CREATE TABLE IF NOT EXISTS products (
                product_id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name VARCHAR(150) NOT NULL UNIQUE, 
                category_id INTEGER,
                unit VARCHAR(50), 
                price DECIMAL(10, 2) DEFAULT 0.00,
                quantity_in_stock INTEGER DEFAULT 0, 
                status VARCHAR(20) DEFAULT 'Available',
                default_warehouse TEXT DEFAULT 'MAIN',
                default_location TEXT DEFAULT 'A-01',
                FOREIGN KEY (category_id) REFERENCES categories (category_id)
            )
        ''')
        
        c.execute("DROP TABLE IF EXISTS stock_in")
        
        # stock_in_header 
        c.execute('''
            CREATE TABLE IF NOT EXISTS stock_in_header (
                header_id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_no VARCHAR(50) NOT NULL UNIQUE, date_in DATE NOT NULL,
                supplier_id INTEGER, po_number TEXT, po_date DATE,
                approve_po_number TEXT, remarks TEXT,
                FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id)
            )
        ''')

        # stock_in_detail 
        c.execute('''
            CREATE TABLE IF NOT EXISTS stock_in_detail (
                detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL, purchase_price DECIMAL(10, 2) DEFAULT 0.00,
                FOREIGN KEY (header_id) REFERENCES stock_in_header (header_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
            )
        ''')

        c.execute("DROP TABLE IF EXISTS stock_out")
        
        # stock_out_header
        c.execute('''
            CREATE TABLE IF NOT EXISTS stock_out_header (
                header_id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_no VARCHAR(50) NOT NULL UNIQUE, 
                date_out DATE NOT NULL,
                customer_id INTEGER, 
                purpose TEXT,
                so_number TEXT,
                so_date DATE,
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
            )
        ''')
        
        # stock_out_detail
        c.execute('''CREATE TABLE IF NOT EXISTS stock_out_detail (
                detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id INTEGER NOT NULL, product_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
                FOREIGN KEY (header_id) REFERENCES stock_out_header (header_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE)''')

        conn.commit()
    except sqlite3.Error as e:
        print(f"เกิดข้อผิดพลาดในการสร้างตาราง: {e}")
    finally:
        if conn:
            conn.close()

# ฟังก์ชัน Categories
def db_get_all_categories():
    conn = connect_db(); c = conn.cursor(); c.execute("SELECT category_id, category_name FROM categories ORDER BY category_name"); results = c.fetchall(); conn.close(); return results

def db_add_category(name, desc):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("INSERT INTO categories (category_name, description) VALUES (?, ?)", (name, desc)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", f"หมวดหมู่ '{name}' มีอยู่แล้ว"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

def db_delete_category(cat_id):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("DELETE FROM categories WHERE category_id = ?", (cat_id,)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", "ไม่สามารถลบหมวดหมู่ได้\nเพราะยังมีสินค้าบางรายการอ้างอิงถึงอยู่"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

# ฟังก์ชัน Suppliers
def db_get_all_suppliers():
    conn = connect_db(); c = conn.cursor(); c.execute("SELECT supplier_id, supplier_name FROM suppliers ORDER BY supplier_name"); results = c.fetchall(); conn.close(); return results

def db_add_supplier(name, contact, address):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("INSERT INTO suppliers (supplier_name, contact_number, address) VALUES (?, ?, ?)", (name, contact, address)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", f"ผู้ขาย '{name}' มีอยู่แล้ว"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

def db_delete_supplier(supp_id):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("DELETE FROM suppliers WHERE supplier_id = ?", (supp_id,)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", "ไม่สามารถลบผู้ขายได้\nเพราะยังมีข้อมูลรับเข้า (Stock In) อ้างอิงถึงอยู่"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

# ฟังก์ชัน Customers 
def db_get_all_customers():
    conn = connect_db(); c = conn.cursor(); c.execute("SELECT customer_id, customer_name FROM customers ORDER BY customer_name"); results = c.fetchall(); conn.close(); return results

def db_add_customer(name, contact, address):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("INSERT INTO customers (customer_name, contact_number, address) VALUES (?, ?, ?)", (name, contact, address)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", f"ลูกค้า '{name}' มีอยู่แล้ว"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

def db_delete_customer(cust_id):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("DELETE FROM customers WHERE customer_id = ?", (cust_id,)); conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", "ไม่สามารถลบลูกค้ารายนี้ได้\nเพราะยังมีเอกสารใบเบิกอ้างอิงถึงอยู่"); return False
    except Exception as e: messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()
            
#ฟังก์ชันจัดการ Products
def db_get_all_products_simple():
    conn = connect_db(); c = conn.cursor()
    c.execute("SELECT product_id, product_name, quantity_in_stock, price FROM products ORDER BY product_name")
    results = c.fetchall(); conn.close(); return results

def db_get_all_products_display():
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT p.product_id, p.product_name, IFNULL(c.category_name, 'N/A') as category_name, 
            p.price, p.quantity_in_stock, p.status
        FROM products p LEFT JOIN categories c ON p.category_id = c.category_id
        ORDER BY p.product_name
    """)
    results = c.fetchall(); conn.close(); return results

def db_add_product(name, cat_id, unit, price, initial_qty, status, warehouse, location):
    conn = connect_db();
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO products (product_name, category_id, unit, price, quantity_in_stock, status, default_warehouse, default_location)
            VALUES (?, ?, ?, ?, 0, ?, ?, ?)
        """, (name, cat_id, unit, price, status, warehouse, location))
        new_product_id = c.lastrowid
        
        if initial_qty > 0:
            doc_no = db_get_next_stock_in_doc_no()
            date_now = datetime.date.today().isoformat()
        
            purchase_price = price 
            total = initial_qty * purchase_price 
            
            item_list = [(new_product_id, name, unit, initial_qty, purchase_price, total)] 
            
            db_create_stock_in_transaction(
                doc_no, date_now, None, "Initial Stock", item_list, 
                po_number=None, po_date=None, approve_po_number=None,
                existing_conn=conn
            )
        conn.commit(); return True
    except sqlite3.IntegrityError: 
        # messagebox.showerror("ข้อผิดพลาด", f"สินค้า '{name}' มีชื่อซ้ำในระบบ")
        conn.rollback(); 
        return False
    except sqlite3.Error as e: 
        conn.rollback(); 
        messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); 
        return False
    finally: 
        if conn:
            conn.close()

def db_get_product_stock(product_id):
    conn = connect_db();
    try: c = conn.cursor(); c.execute("SELECT quantity_in_stock FROM products WHERE product_id = ?", (product_id,)); result = c.fetchone(); return result[0] if result else 0
    except Exception as e: print(f"Error in db_get_product_stock: {e}"); return 0
    finally: conn.close()

def db_get_product_details(product_id):
    conn = connect_db();
    try:
        c = conn.cursor()
        c.execute("SELECT product_name, category_id, unit, price, status, default_warehouse, default_location FROM products WHERE product_id = ?", (product_id,))
        result = c.fetchone(); return result
    except Exception as e: print(f"Error in db_get_product_details: {e}"); return None
    finally: conn.close()

def db_update_product(product_id, name, cat_id, unit, price, status, warehouse, location):
    conn = connect_db();
    try:
        c = conn.cursor()
        c.execute("""
            UPDATE products SET
            product_name = ?, category_id = ?, unit = ?, price = ?, status = ?,
            default_warehouse = ?, default_location = ?
            WHERE product_id = ?
        """, (name, cat_id, unit, price, status, warehouse, location, product_id))
        conn.commit(); return True
    except sqlite3.IntegrityError: messagebox.showerror("ข้อผิดพลาด", f"ชื่อสินค้า '{name}' ซ้ำกับรายการอื่น"); return False
    except sqlite3.Error as e: conn.rollback(); messagebox.showerror("Database Error", f"เกิดข้อผิดพลาด: {e}"); return False
    finally: conn.close()

#ฟังก์ชัน Stock In
def db_get_next_stock_in_doc_no():
    conn = connect_db();
    try: c = conn.cursor(); c.execute("SELECT MAX(header_id) FROM stock_in_header"); result = c.fetchone(); next_id = (result[0] or 0) + 1; return f"GRN-{next_id:05d}"
    except Exception as e: print(f"Error in db_get_next_stock_in_doc_no: {e}"); return "GRN-00001"
    finally: conn.close()

def db_create_stock_in_transaction(doc_no, date_in, supplier_id, remarks, item_list, 
                                   po_number, po_date, approve_po_number,
                                   existing_conn=None):
    conn = existing_conn or connect_db();
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO stock_in_header (doc_no, date_in, supplier_id, remarks, po_number, po_date, approve_po_number)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (doc_no, date_in, supplier_id, remarks, po_number, po_date, approve_po_number))
        new_header_id = c.lastrowid 
        for prod_id, _, _, qty_to_add, purchase_price, _ in item_list: 
            c.execute("""
                INSERT INTO stock_in_detail (header_id, product_id, quantity, purchase_price)
                VALUES (?, ?, ?, ?)
            """, (new_header_id, prod_id, qty_to_add, purchase_price))
            c.execute("""
                UPDATE products SET quantity_in_stock = quantity_in_stock + ? WHERE product_id = ?
            """, (qty_to_add, prod_id))
        if not existing_conn: conn.commit()
        return True
    except sqlite3.Error as e:
        if not existing_conn: conn.rollback()
        if "UNIQUE constraint failed" not in str(e):
             messagebox.showerror("Database Error", f"เกิดข้อผิดพลาดในการบันทึก: {e}")
        return False
    finally:
        if not existing_conn: conn.close()

# ฟังก์ชัน Stock Out 
def db_get_next_stock_out_doc_no():
    conn = connect_db();
    try: c = conn.cursor(); c.execute("SELECT MAX(header_id) FROM stock_out_header"); result = c.fetchone(); next_id = (result[0] or 0) + 1; return f"WH-{next_id:05d}" 
    except Exception as e: print(f"Error in db_get_next_stock_out_doc_no: {e}"); return "WH-00001"
    finally: conn.close()

def db_create_stock_out_transaction(doc_no, date_out, customer_id, purpose, item_list, 
                                    so_number, so_date):
    """เพิ่ม so_number, so_date"""
    for prod_id, _, _, qty_to_remove in item_list:
        current_stock = db_get_product_stock(prod_id)
        if qty_to_remove > current_stock:
            messagebox.showerror("สต็อกไม่พอ", f"สินค้า ID {prod_id} มีอยู่ {current_stock} ชิ้น\nไม่สามารถเบิก {qty_to_remove} ชิ้นได้")
            return False
    conn = connect_db();
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO stock_out_header (doc_no, date_out, customer_id, purpose, so_number, so_date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (doc_no, date_out, customer_id, purpose, so_number, so_date))
        new_header_id = c.lastrowid
        for prod_id, _, _, qty_to_remove in item_list:
            c.execute("""
                INSERT INTO stock_out_detail (header_id, product_id, quantity)
                VALUES (?, ?, ?)
            """, (new_header_id, prod_id, qty_to_remove))
            c.execute("""
                UPDATE products SET quantity_in_stock = quantity_in_stock - ? WHERE product_id = ?
            """, (qty_to_remove, prod_id))
        conn.commit(); return True
    except sqlite3.Error as e:
        conn.rollback(); messagebox.showerror("Database Error", f"เกิดข้อผิดพลาดในการบันทึก: {e}"); return False
    finally: conn.close()

#ฟังก์ชัน History
def db_get_combined_history(product_id):
    conn = connect_db();
    try:
        c = conn.cursor()
        c.execute("""
            SELECT h.date_in AS date, 'IN' AS type, d.quantity, h.remarks AS note, h.doc_no AS extra
            FROM stock_in_detail d JOIN stock_in_header h ON d.header_id = h.header_id
            WHERE d.product_id = ?
            UNION ALL
            SELECT h.date_out AS date, 'OUT' AS type, -d.quantity, h.purpose AS note, h.doc_no AS extra
            FROM stock_out_detail d JOIN stock_out_header h ON d.header_id = h.header_id
            WHERE d.product_id = ?
            ORDER BY date DESC
        """, (product_id, product_id))
        results = c.fetchall(); return results
    except Exception as e: print(f"Error in db_get_combined_history: {e}"); return []
    finally: conn.close()

# ฟังก์ชันพิมพ์ GRN (Stock In) 
def db_get_all_stock_in_headers():
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT h.header_id, h.doc_no, h.date_in, IFNULL(s.supplier_name, 'N/A'), h.po_number
        FROM stock_in_header h LEFT JOIN suppliers s ON h.supplier_id = s.supplier_id
        ORDER BY h.header_id DESC
    """)
    results = c.fetchall(); conn.close(); return results

def db_get_stock_in_header_details(header_id):
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT h.doc_no, h.date_in, IFNULL(s.supplier_name, 'N/A'), 
               IFNULL(s.address, ''), IFNULL(s.contact_number, ''),
               h.po_number, h.po_date, h.approve_po_number
        FROM stock_in_header h LEFT JOIN suppliers s ON h.supplier_id = s.supplier_id
        WHERE h.header_id = ?
    """, (header_id,))
    result = c.fetchone(); conn.close(); return result

def db_get_stock_in_detail_items(header_id):
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT p.product_name, p.unit, d.quantity, d.purchase_price, (d.quantity * d.purchase_price) as total
        FROM stock_in_detail d JOIN products p ON d.product_id = p.product_id
        WHERE d.header_id = ?
    """, (header_id,))
    results = c.fetchall(); conn.close(); return results

def generate_grn_pdf(header_id, filename="report.pdf"):
    try:
        pdfmetrics.registerFont(TTFont('THSarabun', THAI_FONT))
        pdfmetrics.registerFont(TTFont('THSarabun-Bold', THAI_FONT))
    except Exception: messagebox.showerror("Font Error", f"ไม่พบไฟล์ฟอนต์ '{THAI_FONT}'"); return False
    header_data = db_get_stock_in_header_details(header_id)
    if not header_data: messagebox.showerror("Error", "ไม่พบข้อมูล Header"); return False
    detail_data = db_get_stock_in_detail_items(header_id)
    (doc_no, date_in, supp_name, supp_addr, supp_contact, po_num, po_date, approve_po) = header_data
    c = canvas.Canvas(filename, pagesize=A4); width, height = A4
    def set_font(size, bold=False):
        if bold: c.setFont('THSarabun-Bold', size)
        else: c.setFont('THSarabun', size)
    y = height - 2*cm
    set_font(18, bold=True); c.drawCentredString(width / 2.0, y, "บริษัท ตัวอย่าง จำกัด (สาขา xxxx)"); y -= 0.7*cm
    set_font(12); c.drawCentredString(width / 2.0, y, "XX/XX ถ.XXXX ต.XXXX อ.xxxx กรุงเทพฯ xxxxx"); y -= 1.5*cm
    set_font(16, bold=True); c.drawCentredString(width / 2.0, y, "ใบเบิกสินค้า (Stock In)"); y -= 1*cm
    x_left = 2*cm; x_right = width / 2.0 + 1*cm; y_header = y
    set_font(12, bold=True); c.drawString(x_left, y_header, "ชื่อผู้ขาย:"); c.drawString(x_right, y_header, "เลขที่เอกสาร:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, supp_name); c.drawString(x_right + 3*cm, y_header, doc_no); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, "ที่อยู่:"); c.drawString(x_right, y_header, "วันที่เอกสาร:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, supp_addr); c.drawString(x_right + 3*cm, y_header, date_in); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, "โทร:"); c.drawString(x_right, y_header, "เลขที่ PO:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, supp_contact); c.drawString(x_right + 3*cm, y_header, po_num or 'N/A'); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, ""); c.drawString(x_right, y_header, "วันที่ PO:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, ""); c.drawString(x_right + 3*cm, y_header, po_date or 'N/A'); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, ""); c.drawString(x_right, y_header, "เลขที่ Approve PO:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, ""); c.drawString(x_right + 3*cm, y_header, approve_po or 'N/A'); y_header -= 0.7*cm
    y = y_header - 1*cm
    set_font(12, bold=True); c.rect(x_left, y, width - 4*cm, 1*cm) 
    c.drawString(x_left + 0.5*cm, y + 0.4*cm, "ลำดับ"); c.drawString(x_left + 2*cm, y + 0.4*cm, "รายการ")
    c.drawString(x_left + 9*cm, y + 0.4*cm, "หน่วยนับ"); c.drawString(x_left + 11*cm, y + 0.4*cm, "จำนวน")
    c.drawString(x_left + 13*cm, y + 0.4*cm, "ราคา/หน่วย"); c.drawString(x_left + 16*cm, y + 0.4*cm, "รวม"); y -= 1*cm
    set_font(12); total_sum = 0
    for i, (prod_name, unit, qty, price, total) in enumerate(detail_data):
        c.drawString(x_left + 0.5*cm, y + 0.4*cm, str(i + 1)); c.drawString(x_left + 2*cm, y + 0.4*cm, prod_name)
        c.drawString(x_left + 9*cm, y + 0.4*cm, unit or 'ชิ้น'); c.drawString(x_left + 11*cm, y + 0.4*cm, f"{qty:,.2f}")
        c.drawString(x_left + 13*cm, y + 0.4*cm, f"{price:,.2f}"); c.drawString(x_left + 16*cm, y + 0.4*cm, f"{total:,.2f}")
        total_sum += total; y -= 1*cm
        c.rect(x_left, y + 1*cm, width - 4*cm, 1*cm, stroke=1, fill=0)
    set_font(12, bold=True); c.drawString(x_left + 13*cm, y, "รวมทั้งสิ้น"); c.drawString(x_left + 16*cm, y, f"{total_sum:,.2f}")
    c.showPage(); c.save(); return True

# ฟังก์ชันพิมพ์ SO (Stock Out)
def db_get_all_stock_out_headers():
    
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT h.header_id, h.doc_no, h.date_out, IFNULL(c.customer_name, 'N/A'), h.so_number
        FROM stock_out_header h
        LEFT JOIN customers c ON h.customer_id = c.customer_id
        ORDER BY h.header_id DESC
    """)
    results = c.fetchall(); conn.close(); return results
def db_get_stock_out_header_details(header_id):
    
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT h.doc_no, h.date_out, IFNULL(c.customer_name, 'N/A'), 
               IFNULL(c.address, ''), IFNULL(c.contact_number, ''),
               h.so_number, h.so_date
        FROM stock_out_header h
        LEFT JOIN customers c ON h.customer_id = c.customer_id
        WHERE h.header_id = ?
    """, (header_id,))
    result = c.fetchone(); conn.close(); return result
def db_get_stock_out_detail_items(header_id):
   
    conn = connect_db(); c = conn.cursor()
    c.execute("""
        SELECT p.product_id, p.product_name, p.default_warehouse, p.default_location, d.quantity, p.unit, p.price
        FROM stock_out_detail d
        JOIN products p ON d.product_id = p.product_id
        WHERE d.header_id = ?
    """, (header_id,))
    results = c.fetchall(); conn.close(); return results
def generate_stock_out_pdf(header_id, filename="report.pdf"):
    #ฟังก์ชันหลักในการสร้าง PDF ใบเบิกสินค้า
    try:
        pdfmetrics.registerFont(TTFont('THSarabun', THAI_FONT))
        pdfmetrics.registerFont(TTFont('THSarabun-Bold', THAI_FONT))
    except Exception: messagebox.showerror("Font Error", f"ไม่พบไฟล์ฟอนต์ '{THAI_FONT}'"); return False
    
    header_data = db_get_stock_out_header_details(header_id)
    if not header_data: messagebox.showerror("Error", "ไม่พบข้อมูล Header"); return False
    detail_data = db_get_stock_out_detail_items(header_id)
    (doc_no, date_out, cust_name, cust_addr, cust_contact, so_num, so_date) = header_data

    c = canvas.Canvas(filename, pagesize=A4); width, height = A4
    def set_font(size, bold=False):
        if bold: c.setFont('THSarabun-Bold', size)
        else: c.setFont('THSarabun', size)
    
    y = height - 2*cm
    set_font(18, bold=True); c.drawCentredString(width / 2.0, y, "บริษัท ตัวอย่าง จำกัด (สาขา xxxx)"); y -= 0.7*cm
    set_font(12); c.drawCentredString(width / 2.0, y, "XX/XX ถ.XXXX ต.XXXX อ.xxxx กรุงเทพฯ xxxxx"); y -= 1.5*cm
    set_font(16, bold=True); c.drawCentredString(width / 2.0, y, "ใบเบิกสินค้า (Stock Out)"); y -= 1*cm
    
    x_left = 2*cm; x_right = width / 2.0 + 1*cm; y_header = y
    set_font(12, bold=True); c.drawString(x_left, y_header, "ชื่อลูกค้า:"); c.drawString(x_right, y_header, "เลขที่เอกสาร:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, cust_name); c.drawString(x_right + 3*cm, y_header, doc_no); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, "ที่อยู่:"); c.drawString(x_right, y_header, "วันที่เอกสาร:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, cust_addr); c.drawString(x_right + 3*cm, y_header, date_out); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, "โทร:"); c.drawString(x_right, y_header, "เลขที่ SO:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, cust_contact); c.drawString(x_right + 3*cm, y_header, so_num or 'N/A'); y_header -= 0.7*cm
    set_font(12, bold=True); c.drawString(x_left, y_header, ""); c.drawString(x_right, y_header, "วันที่ SO:")
    set_font(12); c.drawString(x_left + 2.5*cm, y_header, ""); c.drawString(x_right + 3*cm, y_header, so_date or 'N/A'); y_header -= 0.7*cm
    
    y = y_header - 1*cm
    
    set_font(12, bold=True); c.rect(x_left, y, width - 4*cm, 1*cm) 
    c.drawString(x_left + 0.5*cm, y + 0.4*cm, "ลำดับ")
    c.drawString(x_left + 2*cm, y + 0.4*cm, "รหัสสินค้า")
    c.drawString(x_left + 5*cm, y + 0.4*cm, "รายการ")
    c.drawString(x_left + 11*cm, y + 0.4*cm, "คลัง")
    c.drawString(x_left + 12.5*cm, y + 0.4*cm, "ที่เก็บ")
    c.drawString(x_left + 14.5*cm, y + 0.4*cm, "จำนวน")
    c.drawString(x_left + 16.5*cm, y + 0.4*cm, "หน่วย")
    y -= 1*cm
    
    set_font(12); total_sum = 0
    for i, (prod_id, prod_name, wh, loc, qty, unit, price) in enumerate(detail_data):
        c.drawString(x_left + 0.5*cm, y + 0.4*cm, str(i + 1))
        c.drawString(x_left + 2*cm, y + 0.4*cm, f"IC-{prod_id:04d}") # (จำลองรหัสสินค้า)
        c.drawString(x_left + 5*cm, y + 0.4*cm, prod_name)
        c.drawString(x_left + 11*cm, y + 0.4*cm, wh or '01')
        c.drawString(x_left + 12.5*cm, y + 0.4*cm, loc or '01')
        c.drawString(x_left + 14.5*cm, y + 0.4*cm, f"{qty:,.2f}")
        c.drawString(x_left + 16.5*cm, y + 0.4*cm, unit or 'ชิ้น')
        
        total_sum += (qty * price)
        y -= 1*cm
        c.rect(x_left, y + 1*cm, width - 4*cm, 1*cm, stroke=1, fill=0)
        
    set_font(12, bold=True); c.drawString(x_left + 13*cm, y, "รวมทั้งสิ้น")
    c.drawString(x_left + 16*cm, y, f"{total_sum:,.2f}")
    
    c.showPage(); c.save(); return True


# ฟังก์ชันใหม่สำหรับ Generate เลขที่เอกสารอ้างอิง
def generate_random_doc_ref():
    """สร้างเลขที่เอกสารอ้างอิงแบบสุ่ม XXXX-XXXX"""
    num1 = random.randint(1000, 9999)
    num2 = random.randint(1000, 9999)
    return f"{num1}-{num2}"

# ฟังก์ชัน Dataเบื้องต้น 
def insert_dummy_data():
    print("Attempting to insert dummy data...")
    conn = connect_db()
    c = conn.cursor()
    try:
        # 1. เพิ่มหมวดหมู่ (Categories)
        categories = [
            ('CPU', 'Central Processing Units'),
            ('Memory (RAM)', 'Random Access Memory modules'),
            ('Storage', 'SSD and HDD storage devices'),
            ('GPU', 'Graphics Processing Units'),
            ('Peripherals', 'Keyboards, Mice, Monitors')
        ]
        c.executemany("INSERT OR IGNORE INTO categories (category_name, description) VALUES (?, ?)", categories)
        # 2. เพิ่มผู้ขาย (Suppliers)
        suppliers = [
            ('JIB Computer', '02-123-4567', '123 JIB Tower, Bangkok'),
            ('Advice IT', '02-987-6543', '456 Advice Bldg, Nonthaburi'),
            ('Compute & More', '02-111-2222', '789 C&M Mall, Pathumwan')
        ]
        c.executemany("INSERT OR IGNORE INTO suppliers (supplier_name, contact_number, address) VALUES (?, ?, ?)", suppliers)
        # 3. เพิ่มลูกค้า (Customers)
        customers = [
            ('บริษัท ประกอบคอม จำกัด', '081-111-1111', 'Fortune Town, Bangkok'),
            ('ลูกค้าหน้าร้าน (Retail)', 'N/A', 'Walk-in customer'),
            ('ออฟฟิศ ABC จำกัด', '02-555-9999', 'Sathorn')
        ]
        c.executemany("INSERT OR IGNORE INTO customers (customer_name, contact_number, address) VALUES (?, ?, ?)", customers)

        conn.commit()
        print("Inserted master data (Categories, Suppliers, Customers).")

        
        c.execute("SELECT category_id FROM categories WHERE category_name = 'CPU'")
        cpu_cat_id = c.fetchone()[0]
        c.execute("SELECT category_id FROM categories WHERE category_name = 'Memory (RAM)'")
        ram_cat_id = c.fetchone()[0]
        c.execute("SELECT category_id FROM categories WHERE category_name = 'Storage'")
        ssd_cat_id = c.fetchone()[0]
        c.execute("SELECT category_id FROM categories WHERE category_name = 'GPU'")
        gpu_cat_id = c.fetchone()[0]
        c.execute("SELECT category_id FROM categories WHERE category_name = 'Peripherals'")
        peri_cat_id = c.fetchone()[0]
        
        c.execute("SELECT supplier_id FROM suppliers WHERE supplier_name = 'Advice IT'")
        advice_id = c.fetchone()[0]

        product_data = [
            ('Intel Core i5-13400F', cpu_cat_id, 'PCS', 7500.00, 50, 7200.00, 'A-01', 'MAIN'),
            ('AMD Ryzen 5 7600X', cpu_cat_id, 'PCS', 8200.00, 40, 7900.00, 'A-02', 'MAIN'),
            ('Intel Core i9-14900K', cpu_cat_id, 'PCS', 22500.00, 10, 22000.00, 'A-03', 'MAIN'),
            ('AMD Ryzen 7 7800X3D', cpu_cat_id, 'PCS', 14500.00, 25, 14000.00, 'A-04', 'MAIN'),

            ('Kingston Fury Beast 16GB (8x2) DDR4', ram_cat_id, 'SET', 2800.00, 150, 2500.00, 'B-01', 'RACK-B'),
            ('Corsair Vengeance 32GB (16x2) DDR5', ram_cat_id, 'SET', 4500.00, 80, 4200.00, 'B-02', 'RACK-B'),
            ('G.Skill Trident Z5 64GB DDR5', ram_cat_id, 'SET', 8900.00, 30, 8500.00, 'B-03', 'RACK-B'),

            ('Samsung 980 Pro 1TB M.2 NVMe', ssd_cat_id, 'PCS', 4500.00, 75, 4200.00, 'C-01', 'RACK-C'),
            ('Western Digital Black SN850X 2TB', ssd_cat_id, 'PCS', 7200.00, 50, 6900.00, 'C-02', 'RACK-C'),
            ('Seagate Barracuda 4TB (HDD)', ssd_cat_id, 'PCS', 3800.00, 60, 3500.00, 'C-03', 'RACK-C'),
            ('Crucial MX500 1TB (SATA SSD)', ssd_cat_id, 'PCS', 2200.00, 120, 2000.00, 'C-04', 'RACK-C'),

            ('Gigabyte RTX 4060', gpu_cat_id, 'PCS', 12500.00, 30, 12000.00, 'S-01', 'SAFE-A'),
            ('ASUS ROG Strix RTX 4090', gpu_cat_id, 'PCS', 79000.00, 5, 75000.00, 'S-02', 'SAFE-A'),
            ('Sapphire Pulse RX 7800 XT', gpu_cat_id, 'PCS', 21000.00, 15, 20000.00, 'S-03', 'SAFE-A'),

            ('Logitech G Pro X Superlight', peri_cat_id, 'PCS', 4990.00, 100, 4500.00, 'D-01', 'SHELF-D'),
            ('Razer BlackWidow V4 Pro', peri_cat_id, 'PCS', 8990.00, 40, 8500.00, 'D-02', 'SHELF-D'),
            ('Dell UltraSharp U2723QE', peri_cat_id, 'PCS', 22000.00, 20, 21000.00, 'D-03', 'SHELF-D'),
            ('Logitech MX Master 3S', peri_cat_id, 'PCS', 3500.00, 70, 3200.00, 'D-04', 'SHELF-D')
        ]

        # สร้างใบรับเข้า (Stock In Header) 1 ใบสำหรับ "สต็อกตั้งต้น"
        doc_no = "INIT-001"
        date_in = datetime.date.today().isoformat()
        c.execute("INSERT OR IGNORE INTO stock_in_header (doc_no, date_in, supplier_id, remarks) VALUES (?, ?, ?, ?)",
                  (doc_no, date_in, advice_id, 'Initial Stock Load (Bulk)'))
        
        c.execute("SELECT header_id FROM stock_in_header WHERE doc_no = ?", (doc_no,))
        header_id_result = c.fetchone()
        
        if not header_id_result:
             print("Stock header 'INIT-001' already exists. Skipping product stock insert.")
             conn.close()
             return 

        header_id = header_id_result[0]
        print(f"Using Stock In Header ID: {header_id} ({doc_no})")

        # วนลูปเพิ่มสินค้า, เพิ่ม stock_in_detail, และ อัปเดตสต็อก
        for name, cat_id, unit, price, qty, pur_price, loc, wh in product_data:
            
            # 1. เพิ่มสินค้า (ด้วยสต็อก 0 ก่อน)
            c.execute("""
                INSERT OR IGNORE INTO products (product_name, category_id, unit, price, quantity_in_stock, status, default_location, default_warehouse)
                VALUES (?, ?, ?, ?, 0, 'Available', ?, ?)
            """, (name, cat_id, unit, price, loc, wh))
            
            # 2. ดึง ID สินค้าที่เพิ่งสร้าง
            c.execute("SELECT product_id FROM products WHERE product_name = ?", (name,))
            product_id_result = c.fetchone()
            
            if not product_id_result:
                print(f"Could not find or create product: {name}")
                continue
            
            product_id = product_id_result[0]
            
            # 3. สร้างรายการในใบรับเข้า (Stock In Detail)
            c.execute("SELECT detail_id FROM stock_in_detail WHERE header_id = ? AND product_id = ?", (header_id, product_id))
            if c.fetchone():
                print(f"Product '{name}' already exists in this header. Skipping.")
                c.execute("""
                    UPDATE products SET quantity_in_stock = ? WHERE product_id = ?
                """, (qty, product_id))
                continue

            c.execute("""
                INSERT INTO stock_in_detail (header_id, product_id, quantity, purchase_price)
                VALUES (?, ?, ?, ?)
            """, (header_id, product_id, qty, pur_price))
            
            c.execute("""
                UPDATE products SET quantity_in_stock = ? WHERE product_id = ?
            """, (qty, product_id))

        conn.commit()
        print("Dummy products and initial stock inserted successfully.")

    except sqlite3.IntegrityError as e:
        print(f"Data might already exist. Error: {e}")
        conn.rollback()
    except Exception as e:
        print(f"An error occurred while inserting dummy data: {e}")
        conn.rollback()
    finally:
        if conn:
            conn.close()

# ส่วนของ UI
class StockApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"ระบบจัดการสต็อก (V-Ultimate: CustomTkinter) - {DB_NAME}")
        self.root.geometry("1024x768") 
        self.root.state('zoomed') 

        container = ctk.CTkFrame(root, fg_color="transparent") 
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.frames = {} 

        for F in (
            MainPage, CategoryManagerPage, SupplierManagerPage, CustomerManagerPage,
            AddProductPage, EditProductPage, HistoryPage,
            GoodsReceivePage, IssueStockPage,
            PrintGrnPage, PrintSoPage
        ):
            page_name = F.__name__
            frame = F(parent=container, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_frame("MainPage")

    def show_frame(self, page_name):
        frame = self.frames[page_name]
        if hasattr(frame, 'refresh_data'):
            frame.refresh_data()
        frame.tkraise()

    def show_edit_product_page(self, product_id):
        edit_page = self.frames["EditProductPage"]
        edit_page.load_product_data(product_id)
        self.show_frame("EditProductPage")

    def show_history_page(self, product_id, product_name):
        history_page = self.frames["HistoryPage"]
        history_page.load_history(product_id, product_name)
        self.show_frame("HistoryPage")

class MainPage(ctk.CTkFrame): 
    
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        
        self.last_sort_column = 'Name' 
        self.last_sort_reverse = False
        self.col_types = {
            'ID': int,
            'Name': str,
            'Category': str,
            'Price': float,
            'Quantity': int,
            'Status': str
        }
        
        main_frame = ctk.CTkFrame(self) 
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        mgmt_frame = ctk.CTkFrame(main_frame) 
        mgmt_frame.pack(fill="x", pady=5)
        
        ctk.CTkButton(mgmt_frame, text="จัดการหมวดหมู่", command=lambda: controller.show_frame("CategoryManagerPage")).pack(side="left", padx=5)
        ctk.CTkButton(mgmt_frame, text="จัดการผู้ขาย", command=lambda: controller.show_frame("SupplierManagerPage")).pack(side="left", padx=5)
        ctk.CTkButton(mgmt_frame, text="จัดการลูกค้า", command=lambda: controller.show_frame("CustomerManagerPage")).pack(side="left", padx=5)
        ctk.CTkButton(mgmt_frame, text="เพิ่มสินค้าใหม่", command=lambda: controller.show_frame("AddProductPage"), 
                      fg_color="#28a745", hover_color="#218838").pack(side="left", padx=5)
        
        ctk.CTkButton(mgmt_frame, text="พิมพ์ใบรับเข้า", command=lambda: controller.show_frame("PrintGrnPage")).pack(side="left", padx=10)
        ctk.CTkButton(mgmt_frame, text="พิมพ์ใบเบิก", command=lambda: controller.show_frame("PrintSoPage")).pack(side="left", padx=5)

        trans_frame = ctk.CTkFrame(main_frame) 
        trans_frame.pack(fill="x", pady=5)
        
        # --- (แก้ไข) เปลี่ยนข้อความปุ่ม ---
        ctk.CTkButton(trans_frame, text="รับเข้า (Stock IN)", command=lambda: controller.show_frame("GoodsReceivePage"),
                      fg_color="#007bff", hover_color="#0069d9").pack(side="left", padx=5)
        ctk.CTkButton(trans_frame, text="เบิกออก (Stock OUT)", command=lambda: controller.show_frame("IssueStockPage"),
                      fg_color="#dc3545", hover_color="#c82333").pack(side="left", padx=5)
 
        tree_frame = ctk.CTkFrame(main_frame) 
        tree_frame.pack(fill="both", expand=True, pady=10)
        
        cols = ('ID', 'Name', 'Category', 'Price', 'Quantity', 'Status')
        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings') 
        self.tree.column('ID', width=50, anchor='center'); self.tree.column('Name', width=250)
        self.tree.column('Category', width=150); self.tree.column('Price', width=80, anchor='e')
        self.tree.column('Quantity', width=80, anchor='center'); self.tree.column('Status', width=100)
        
        for col in cols:
            self.tree.heading(col, text=col, command=lambda _col=col: self.toggle_sort(_col))
            
        self.tree.pack(side="left", fill="both", expand=True)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview) 
        scrollbar.pack(side="right", fill="y"); self.tree.configure(yscrollcommand=scrollbar.set)
        
        action_frame = ctk.CTkFrame(main_frame) 
        action_frame.pack(fill="x", pady=5)
        ctk.CTkButton(action_frame, text="แก้ไขสินค้าที่เลือก", command=self.open_edit_page).pack(side="left", padx=5)
        ctk.CTkButton(action_frame, text="ดูประวัติสินค้าที่เลือก", command=self.open_history_page).pack(side="left", padx=5)

    def refresh_data(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        products = db_get_all_products_display()
        for p in products: self.tree.insert('', 'end', values=p)
        
        if self.last_sort_column:
            self.sort_by_column(self.last_sort_column, self.last_sort_reverse, False)

    def get_selected_product_info(self):
        try:
            selected_item = self.tree.focus()
            if not selected_item:
                messagebox.showinfo("ข้อผิดพลาด", "กรุณาเลือกสินค้าก่อน", parent=self)
                return None, None
            product_values = self.tree.item(selected_item, 'values')
            return product_values[0], product_values[1] # (ID, Name)
        except Exception:
            messagebox.showinfo("ข้อผิดพลาด", "กรุณาเลือกสินค้าก่อน", parent=self)
            return None, None

    def open_edit_page(self):
        product_id, _ = self.get_selected_product_info()
        if product_id:
            self.controller.show_edit_product_page(product_id)

    def open_history_page(self):
        product_id, product_name = self.get_selected_product_info()
        if product_id:
            self.controller.show_history_page(product_id, product_name)

    def toggle_sort(self, col_name):
        reverse = False
        if col_name == self.last_sort_column:
            reverse = not self.last_sort_reverse
        self.sort_by_column(col_name, reverse)
        self.last_sort_column = col_name
        self.last_sort_reverse = reverse

    def sort_by_column(self, col_name, reverse, update_state=True):
        key_func = self.col_types.get(col_name, str)
        data_list = []
        for k in self.tree.get_children(''):
            val = self.tree.set(k, col_name)
            try:
                typed_val = key_func(val)
            except ValueError:
                typed_val = 0 if key_func in (int, float) else ""
            data_list.append((typed_val, k)) 

        data_list.sort(key=lambda t: t[0], reverse=reverse)

        for index, (val, k) in enumerate(data_list):
            self.tree.move(k, '', index)
        
        if update_state:
            self.last_sort_column = col_name
            self.last_sort_reverse = reverse

class BaseManagerPage(ctk.CTkFrame): 
    
    def __init__(self, parent, controller, title, add_func, delete_func, get_all_func):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        self.title = title
        self.add_func = add_func
        self.delete_func = delete_func
        self.get_all_func = get_all_func
        
        self.item_map = {} 
        
        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=20, weight="bold")).pack(pady=20) 
        
        frame = ctk.CTkFrame(self) 
        frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        list_frame = ctk.CTkFrame(frame) 
        list_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.listbox = Listbox(list_frame, font=("Helvetica", 11), width=60, height=15, 
                                 borderwidth=0, relief="flat") 
        self.listbox.pack(fill="both", expand=True)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent") 
        btn_frame.pack(pady=5)
        ctk.CTkButton(btn_frame, text=f"เพิ่ม{title}", command=self.add_item).pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="ลบที่เลือก", command=self.delete_item).pack(side="left", padx=5)
        ctk.CTkButton(self, text="กลับหน้าหลัก", command=lambda: controller.show_frame("MainPage"), 
                      fg_color="gray", hover_color="darkgray").pack(pady=10) 

    def refresh_data(self):
        self.listbox.delete(0, 'end'); self.item_map.clear()
        
        bg_color = self.listbox.master.cget("fg_color")[1] 
        fg_color = "white" if ctk.get_appearance_mode() == "Dark" else "black"
        self.listbox.config(bg=bg_color, fg=fg_color, 
                            highlightthickness=0, selectbackground="#3471CD", selectforeground="white")

        items = self.get_all_func()
        for id, name in items:
            display_text = f"{name} (ID: {id})"
            self.listbox.insert('end', display_text)
            self.item_map[display_text] = id
            
    def add_item(self):
        raise NotImplementedError

    def delete_item(self):
        try:
            selected_text = self.listbox.get(self.listbox.curselection())
            item_id = self.item_map[selected_text]
            if messagebox.askyesno("ยืนยัน", f"คุณต้องการลบ '{selected_text}' ใช่หรือไม่?", parent=self):
                if self.delete_func(item_id):
                    self.refresh_data()
        except Exception: 
            messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกรายการที่จะลบ", parent=self)

class CategoryManagerPage(BaseManagerPage):
    def __init__(self, parent, controller):
        super().__init__(
            parent, controller, 
            title="จัดการหมวดหมู่", 
            add_func=db_add_category, 
            delete_func=db_delete_category, 
            get_all_func=db_get_all_categories
        )
    def add_item(self):
        name = ctk.CTkInputDialog(text="ชื่อหมวดหมู่:", title="เพิ่มหมวดหมู่").get_input()
        if not name: return
        desc = ctk.CTkInputDialog(text="รายละเอียด:", title="เพิ่มหมวดหมู่").get_input()
        if name and self.add_func(name, desc):
            self.refresh_data()

class SupplierManagerPage(BaseManagerPage):
    def __init__(self, parent, controller):
        super().__init__(
            parent, controller, 
            title="จัดการผู้ขาย", 
            add_func=db_add_supplier, 
            delete_func=db_delete_supplier, 
            get_all_func=db_get_all_suppliers
        )    
    def add_item(self):
        name = ctk.CTkInputDialog(text="ชื่อผู้ขาย:", title="เพิ่มผู้ขาย").get_input()
        if not name: return
        contact = ctk.CTkInputDialog(text=f"เบอร์ติดต่อ ({name}):", title="เพิ่มผู้ขาย").get_input()
        address = ctk.CTkInputDialog(text=f"ที่อยู่ ({name}):", title="เพิ่มผู้ขาย").get_input()
        if self.add_func(name, contact, address):
            self.refresh_data()

class CustomerManagerPage(BaseManagerPage):
    def __init__(self, parent, controller):
        super().__init__(
            parent, controller, 
            title="จัดการลูกค้า", 
            add_func=db_add_customer, 
            delete_func=db_delete_customer, 
            get_all_func=db_get_all_customers
        )
        
    def add_item(self):
        name = ctk.CTkInputDialog(text="ชื่อลูกค้า:", title="เพิ่มลูกค้า").get_input()
        if not name: return
        contact = ctk.CTkInputDialog(text=f"เบอร์ติดต่อ ({name}):", title="เพิ่มลูกค้า").get_input()
        address = ctk.CTkInputDialog(text=f"ที่อยู่ ({name}):", title="เพิ่มลูกค้า").get_input()
        if self.add_func(name, contact, address):
            self.refresh_data()

class AddProductPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        
        ctk.CTkLabel(self, text="เพิ่มสินค้าใหม่", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=20)
        
        frame = ctk.CTkFrame(self) 
        frame.pack(padx=20, pady=10)
        
        self.cat_map = {}
        
        ctk.CTkLabel(frame, text="ชื่อสินค้า:").grid(row=0, column=0, sticky="e", pady=5, padx=5)
        self.name_entry = ctk.CTkEntry(frame, width=300); self.name_entry.grid(row=0, column=1, pady=5, padx=5)
        ctk.CTkLabel(frame, text="หมวดหมู่:").grid(row=1, column=0, sticky="e", pady=5, padx=5)
        self.cat_var = ctk.StringVar(); self.cat_dropdown = ctk.CTkComboBox(frame, variable=self.cat_var, state="readonly")
        self.cat_dropdown.grid(row=1, column=1, sticky="w", pady=5, padx=5)
        
        ctk.CTkLabel(frame, text="หน่วยนับ (Unit):").grid(row=2, column=0, sticky="e", pady=5, padx=5)
        self.unit_entry = ctk.CTkEntry(frame, width=200); self.unit_entry.grid(row=2, column=1, sticky="w", pady=5, padx=5)
        ctk.CTkLabel(frame, text="ราคาขาย (Price):").grid(row=3, column=0, sticky="e", pady=5, padx=5)
        self.price_entry = ctk.CTkEntry(frame, width=200); self.price_entry.grid(row=3, column=1, sticky="w", pady=5, padx=5)
        ctk.CTkLabel(frame, text="จำนวนตั้งต้น:").grid(row=4, column=0, sticky="e", pady=5, padx=5)
        self.qty_entry = ctk.CTkEntry(frame, width=200); self.qty_entry.grid(row=4, column=1, sticky="w", pady=5, padx=5)
        
        ctk.CTkLabel(frame, text="คลัง (Warehouse):").grid(row=5, column=0, sticky="e", pady=5, padx=5)
        self.wh_entry = ctk.CTkEntry(frame, width=200); self.wh_entry.grid(row=5, column=1, sticky="w", pady=5, padx=5)
        ctk.CTkLabel(frame, text="ที่เก็บ (Location):").grid(row=6, column=0, sticky="e", pady=5, padx=5)
        self.loc_entry = ctk.CTkEntry(frame, width=200); self.loc_entry.grid(row=6, column=1, sticky="w", pady=5, padx=5)
        
        ctk.CTkLabel(frame, text="สถานะ:").grid(row=7, column=0, sticky="e", pady=5, padx=5)
        self.status_var = ctk.StringVar(value='Available'); self.status_dropdown = ctk.CTkComboBox(frame, variable=self.status_var, values=['Available', 'Out of Stock', 'Discontinued'], state="readonly")
        self.status_dropdown.grid(row=7, column=1, sticky="w", pady=5, padx=5)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent") 
        btn_frame.pack(pady=20)
        ctk.CTkButton(btn_frame, text="บันทึก", command=self.save_product).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="ยกเลิก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=10)

    def refresh_data(self):
        categories = db_get_all_categories()
        self.cat_map = {name: id for id, name in categories}
        cat_names = [name for id, name in categories]
        self.cat_dropdown.configure(values=cat_names)
        self.cat_dropdown.set('')
        
        self.name_entry.delete(0, 'end'); self.cat_var.set(''); self.unit_entry.delete(0, 'end')
        self.price_entry.delete(0, 'end'); self.qty_entry.delete(0, 'end')
        self.wh_entry.delete(0, 'end'); self.wh_entry.insert(0, "MAIN")
        self.loc_entry.delete(0, 'end'); self.loc_entry.insert(0, "A-01")
        self.status_var.set('Available')

    def save_product(self):
        try:
            name = self.name_entry.get(); cat_id = self.cat_map.get(self.cat_var.get()); unit = self.unit_entry.get()
            price = float(self.price_entry.get() if self.price_entry.get() else 0.0)
            qty = int(self.qty_entry.get() if self.qty_entry.get() else 0)
            status = self.status_var.get()
            warehouse = self.wh_entry.get(); location = self.loc_entry.get()
            
            if not name: messagebox.showerror("ข้อผิดพลาด", "กรุณาป้อนชื่อสินค้า", parent=self); return
            if db_add_product(name, cat_id, unit, price, qty, status, warehouse, location):
                messagebox.showinfo("สำเร็จ", "เพิ่มสินค้าเรียบร้อย", parent=self)
                self.controller.show_frame("MainPage")
        except ValueError: messagebox.showerror("ข้อผิดพลาด", "ราคาและจำนวนต้องเป็นตัวเลข", parent=self)

class EditProductPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        self.product_id = None
        
        ctk.CTkLabel(self, text="แก้ไขสินค้า", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=20)
        
        frame = ctk.CTkFrame(self) 
        frame.pack(padx=20, pady=10)
        
        self.cat_map = {}
        
        ctk.CTkLabel(frame, text="ชื่อสินค้า:").grid(row=0, column=0, sticky="e", pady=5, padx=5)
        self.name_entry = ctk.CTkEntry(frame, width=300); self.name_entry.grid(row=0, column=1, pady=5, padx=5)
        ctk.CTkLabel(frame, text="หมวดหมู่:").grid(row=1, column=0, sticky="e", pady=5, padx=5)
        self.cat_var = ctk.StringVar(); self.cat_dropdown = ctk.CTkComboBox(frame, variable=self.cat_var, state="readonly")
        self.cat_dropdown.grid(row=1, column=1, sticky="w", pady=5, padx=5)
        
        ctk.CTkLabel(frame, text="หน่วยนับ (Unit):").grid(row=2, column=0, sticky="e", pady=5, padx=5)
        self.unit_entry = ctk.CTkEntry(frame, width=200); self.unit_entry.grid(row=2, column=1, sticky="w", pady=5, padx=5)
        ctk.CTkLabel(frame, text="ราคาขาย (Price):").grid(row=3, column=0, sticky="e", pady=5, padx=5)
        self.price_entry = ctk.CTkEntry(frame, width=200); self.price_entry.grid(row=3, column=1, sticky="w", pady=5, padx=5)
        
        ctk.CTkLabel(frame, text="คลัง (Warehouse):").grid(row=4, column=0, sticky="e", pady=5, padx=5)
        self.wh_entry = ctk.CTkEntry(frame, width=200); self.wh_entry.grid(row=4, column=1, sticky="w", pady=5, padx=5)
        ctk.CTkLabel(frame, text="ที่เก็บ (Location):").grid(row=5, column=0, sticky="e", pady=5, padx=5)
        self.loc_entry = ctk.CTkEntry(frame, width=200); self.loc_entry.grid(row=5, column=1, sticky="w", pady=5, padx=5)

        ctk.CTkLabel(frame, text="สถานะ:").grid(row=6, column=0, sticky="e", pady=5, padx=5)
        self.status_var = ctk.StringVar(value='Available'); self.status_dropdown = ctk.CTkComboBox(frame, variable=self.status_var, values=['Available', 'Out of Stock', 'Discontinued'], state="readonly")
        self.status_dropdown.grid(row=6, column=1, sticky="w", pady=5, padx=5)
        
        btn_frame = ctk.CTkFrame(self, fg_color="transparent") 
        btn_frame.pack(pady=20)
        ctk.CTkButton(btn_frame, text="บันทึกการแก้ไข", command=self.save_changes).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="ยกเลิก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=10)

    def load_product_data(self, product_id):
        self.product_id = product_id
        data = db_get_product_details(product_id)
        if not data: 
            messagebox.showerror("ข้อผิดพลาด", "ไม่พบข้อมูลสินค้า", parent=self)
            self.controller.show_frame("MainPage")
            return
            
        old_name, old_cat_id, old_unit, old_price, old_status, old_wh, old_loc = data
        
        categories = db_get_all_categories()
        self.cat_map = {name: id for id, name in categories}
        cat_names = [name for id, name in categories]
        self.cat_dropdown.configure(values=cat_names)
        
        current_cat_name = ""
        for id, name in categories: 
            if id == old_cat_id: current_cat_name = name; break
            
        self.name_entry.delete(0, 'end'); self.name_entry.insert(0, old_name)
        self.cat_var.set(current_cat_name)
        self.unit_entry.delete(0, 'end'); self.unit_entry.insert(0, old_unit)
        self.price_entry.delete(0, 'end'); self.price_entry.insert(0, old_price)
        self.wh_entry.delete(0, 'end'); self.wh_entry.insert(0, old_wh)
        self.loc_entry.delete(0, 'end'); self.loc_entry.insert(0, old_loc)
        self.status_var.set(old_status)

    def save_changes(self):
        if not self.product_id:
            messagebox.showerror("ข้อผิดพลาด", "ไม่มี ID สินค้า", parent=self); return
        try:
            name = self.name_entry.get(); cat_id = self.cat_map.get(self.cat_var.get()); unit = self.unit_entry.get()
            price = float(self.price_entry.get()); status = self.status_var.get()
            warehouse = self.wh_entry.get(); location = self.loc_entry.get()
            
            if db_update_product(self.product_id, name, cat_id, unit, price, status, warehouse, location):
                messagebox.showinfo("สำเร็จ", "อัปเดตข้อมูลสินค้าเรียบร้อย", parent=self)
                self.controller.show_frame("MainPage")
        except ValueError: messagebox.showerror("ข้อผิดพลาด", "ราคาต้องเป็นตัวเลข", parent=self)

class HistoryPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        
        self.title_label = ctk.CTkLabel(self, text="ประวัติสินค้า - ", font=ctk.CTkFont(size=20, weight="bold"))
        self.title_label.pack(pady=10)
        
        tree_frame = ctk.CTkFrame(self) 
        tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        cols = ('Date', 'Type', 'Quantity', 'Note', 'Extra (Doc No)')
        self.hist_tree = ttk.Treeview(tree_frame, columns=cols, show='headings') 
        self.hist_tree.column('Date', width=100); self.hist_tree.column('Type', width=50, anchor='center')
        self.hist_tree.column('Quantity', width=80, anchor='e'); self.hist_tree.column('Note', width=200)
        self.hist_tree.column('Extra (Doc No)', width=150)
        for col in cols: self.hist_tree.heading(col, text=col)
        self.hist_tree.pack(side="left", fill="both", expand=True)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.hist_tree.yview) 
        scrollbar.pack(side="right", fill="y")
        self.hist_tree.configure(yscrollcommand=scrollbar.set)
        
        self.hist_tree.tag_configure('IN', background='#d4edda')
        self.hist_tree.tag_configure('OUT', background='#f8d7da')
        
        ctk.CTkButton(self, text="กลับหน้าหลัก", command=lambda: controller.show_frame("MainPage"), 
                      fg_color="gray", hover_color="darkgray").pack(pady=10) 

    def load_history(self, product_id, product_name):
        self.title_label.configure(text=f"ประวัติสินค้า - {product_name}")
        for i in self.hist_tree.get_children(): self.hist_tree.delete(i)
        history = db_get_combined_history(product_id)
        for row in history:
            tag = row[1]
            self.hist_tree.insert('', 'end', values=row, tags=(tag,))
            
class GoodsReceivePage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        self.receive_supp_map = {}
        self.receive_prod_map = {}
        self.receive_item_list = []
        
        ctk.CTkLabel(self, text="สร้างใบรับเข้า (Stock IN)", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)

        header_frame = ctk.CTkFrame(self) 
        header_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(header_frame, text="เลขที่เอกสาร:", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, sticky="e", padx=5)
        self.doc_no_label = ctk.CTkLabel(header_frame, text="", font=ctk.CTkFont(weight="bold"), text_color="#3471CD"); self.doc_no_label.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(header_frame, text="วันที่:").grid(row=1, column=0, sticky="e", padx=5)
        self.date_entry = ctk.CTkEntry(header_frame); self.date_entry.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(header_frame, text="ผู้ขาย (Supplier):").grid(row=0, column=2, sticky="e", padx=5)
        self.supp_var = ctk.StringVar(); self.supp_dropdown = ctk.CTkComboBox(header_frame, variable=self.supp_var, state="readonly", width=250)
        self.supp_dropdown.grid(row=0, column=3, sticky="w")
        
        ctk.CTkLabel(header_frame, text="เลขที่ PO:").grid(row=1, column=2, sticky="e", padx=5)
        self.po_label = ctk.CTkLabel(header_frame, text="", font=ctk.CTkFont(weight="bold"), width=250, anchor="w")
        self.po_label.grid(row=1, column=3, sticky="w", padx=5)
        
        ctk.CTkLabel(header_frame, text="วันที่ PO:").grid(row=2, column=2, sticky="e", padx=5)
        self.po_date_entry = ctk.CTkEntry(header_frame, width=250); self.po_date_entry.grid(row=2, column=3, sticky="w")
        
        ctk.CTkLabel(header_frame, text="เลขที่ Approve PO:").grid(row=3, column=2, sticky="e", padx=5)
        self.approve_po_label = ctk.CTkLabel(header_frame, text="", font=ctk.CTkFont(weight="bold"), width=250, anchor="w")
        self.approve_po_label.grid(row=3, column=3, sticky="w", padx=5)
        
        ctk.CTkLabel(header_frame, text="หมายเหตุ:").grid(row=2, column=0, sticky="e", padx=5)
        self.remarks_entry = ctk.CTkEntry(header_frame, width=200); self.remarks_entry.grid(row=2, column=1, sticky="w")

        add_item_frame = ctk.CTkFrame(self); add_item_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(add_item_frame, text="สินค้า:").pack(side="left", padx=5)
        self.prod_var = ctk.StringVar(); self.prod_dropdown = ctk.CTkComboBox(add_item_frame, variable=self.prod_var, state="readonly", width=300)
        self.prod_dropdown.pack(side="left", padx=5)
        ctk.CTkLabel(add_item_frame, text="จำนวน:").pack(side="left", padx=5)
        self.qty_entry = ctk.CTkEntry(add_item_frame, width=80); self.qty_entry.pack(side="left", padx=5)
        ctk.CTkLabel(add_item_frame, text="ราคาซื้อ:").pack(side="left", padx=5)
        self.price_entry = ctk.CTkEntry(add_item_frame, width=100); self.price_entry.pack(side="left", padx=5)
        
        self.prod_dropdown.bind("<<ComboboxSelected>>", self.on_product_select)
        
        detail_frame = ctk.CTkFrame(self); detail_frame.pack(fill="both", expand=True, padx=20, pady=10)
        cols = ('ID', 'Name', 'Unit', 'Quantity', 'Price', 'Total')
        self.detail_tree = ttk.Treeview(detail_frame, columns=cols, show='headings') 
        self.detail_tree.column('ID', width=40); self.detail_tree.column('Name', width=250); self.detail_tree.column('Unit', width=80)
        self.detail_tree.column('Quantity', width=80, anchor="e"); self.detail_tree.column('Price', width=80, anchor="e"); self.detail_tree.column('Total', width=100, anchor="e")
        for col in cols: self.detail_tree.heading(col, text=col)
        self.detail_tree.pack(fill="both", expand=True)
        
        self.receive_total_sum = ctk.DoubleVar(value=0.0)

        ctk.CTkButton(add_item_frame, text="เพิ่มรายการ", command=self.add_item_to_list).pack(side="left", padx=5)
        ctk.CTkButton(add_item_frame, text="ลบรายการที่เลือก", command=self.remove_selected_item, fg_color="#dc3545", hover_color="#c82333").pack(side="left", padx=5)
        
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent"); bottom_frame.pack(fill="x", padx=20, pady=10)
        self.total_label = ctk.CTkLabel(bottom_frame, text="ยอดรวมสุทธิ: 0.00 บาท", font=ctk.CTkFont(size=14, weight="bold")); self.total_label.pack(side="left", padx=10)
        
        btn_frame = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        btn_frame.pack(side="right", padx=10)
        ctk.CTkButton(btn_frame, text="บันทึกใบรับเข้า (Save)", command=self.save_receive_document, fg_color="#28a745", hover_color="#218838").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="ยกเลิก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=5)

    def refresh_data(self):
        suppliers = db_get_all_suppliers()
        self.receive_supp_map = {name: id for id, name in suppliers}
        supp_names = [name for id, name in suppliers]
        self.supp_dropdown.configure(values=supp_names)
        
        products = db_get_all_products_simple()
        self.receive_prod_map = {name: (id, stock, price) for id, name, stock, price in products}
        receive_prod_names = [f"{name} (คงเหลือ: {stock})" for id, name, stock, price in products]
        self.prod_dropdown.configure(values=receive_prod_names)
        
        self.doc_no_label.configure(text=db_get_next_stock_in_doc_no())
        date_now = datetime.date.today().isoformat()
        self.date_entry.delete(0, 'end'); self.date_entry.insert(0, date_now)
        self.po_date_entry.delete(0, 'end'); self.po_date_entry.insert(0, date_now)
        self.supp_var.set(''); self.remarks_entry.delete(0, 'end')
        
        self.po_label.configure(text=generate_random_doc_ref())
        self.approve_po_label.configure(text=generate_random_doc_ref())
        
        
        for i in self.detail_tree.get_children(): self.detail_tree.delete(i)
        self.receive_item_list.clear()
        self.receive_total_sum.set(0.0)
        self.total_label.configure(text="ยอดรวมสุทธิ: 0.00 บาท")

    def on_product_select(self, event):
        try:
            prod_name = self.prod_var.get().split(" (คงเหลือ:")[0]
            _, _, price = self.receive_prod_map[prod_name.strip()]
            self.price_entry.delete(0, 'end'); self.price_entry.insert(0, f"{price:.2f}")
        except Exception: self.price_entry.delete(0, 'end')

    def add_item_to_list(self):
        try:
            selected_prod_text = self.prod_var.get(); prod_name = selected_prod_text.split(" (คงเหลือ:")[0]
            prod_id, _, _ = self.receive_prod_map[prod_name.strip()]
            qty_to_add = int(self.qty_entry.get()); price = float(self.price_entry.get()); total = qty_to_add * price
            if qty_to_add <= 0 or price < 0: messagebox.showerror("ข้อผิดพลาด", "จำนวนและราคาต้องมากกว่า 0", parent=self); return
            for item in self.receive_item_list:
                if item[0] == prod_id: messagebox.showerror("รายการซ้ำ", "สินค้านี้ถูกเพิ่มในใบรับแล้ว", parent=self); return
            unit = "ชิ้น"; self.receive_item_list.append((prod_id, prod_name, unit, qty_to_add, price, total)) 
            self.detail_tree.insert('', 'end', values=(prod_id, prod_name, unit, f"{qty_to_add:,}", f"{price:,.2f}", f"{total:,.2f}"))
            self.prod_dropdown.set(''); self.qty_entry.delete(0, 'end'); self.price_entry.delete(0, 'end')
            self.receive_total_sum.set(self.receive_total_sum.get() + total)
            self.total_label.configure(text=f"ยอดรวมสุทธิ: {self.receive_total_sum.get():,.2f} บาท")
        except ValueError: messagebox.showerror("ข้อผิดพลาด", "กรุณาป้อน 'จำนวน' และ 'ราคาซื้อ' เป็นตัวเลขที่ถูกต้อง", parent=self)
        except KeyError: messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกสินค้าจากรายการ", parent=self)
        except Exception as e: print(f"Error in add_item_to_list (Receive): {e}"); messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกสินค้าและป้อนข้อมูลให้ถูกต้อง", parent=self)
    
    def remove_selected_item(self):
        try:
            selected_item = self.detail_tree.focus(); selected_values = self.detail_tree.item(selected_item, 'values')
            prod_id_to_remove = int(selected_values[0])
            total_to_remove = float(selected_values[5].replace(',',''))
            self.receive_item_list = [item for item in self.receive_item_list if item[0] != prod_id_to_remove]
            self.detail_tree.delete(selected_item)
            self.receive_total_sum.set(self.receive_total_sum.get() - total_to_remove)
            self.total_label.configure(text=f"ยอดรวมสุทธิ: {self.receive_total_sum.get():,.2f} บาท")
        except Exception: messagebox.showerror("ข้อผิดพลาด", "กรุณาคลิกเลือกรายการที่จะลบ", parent=self)
        
    def save_receive_document(self):
        doc_no = self.doc_no_label.cget("text"); date = self.date_entry.get(); remarks = self.remarks_entry.get()
        supp_name = self.supp_var.get(); supp_id = self.receive_supp_map.get(supp_name)
        
        po_num = self.po_label.cget("text")
        po_date = self.po_date_entry.get()
        approve_po = self.approve_po_label.cget("text")
        
        if not self.receive_item_list: messagebox.showerror("ข้อผิดพลาด", "ใบรับนี้ไม่มีรายการสินค้า", parent=self); return
        if not supp_id: messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกผู้ขาย", parent=self); return
        if not po_date: po_date = None 
        
        if messagebox.askyesno("ยืนยันการบันทึก", "คุณต้องการบันทึกใบรับเข้า (Stock IN) นี้?\n(สต็อกจะถูกเพิ่มทันที)", parent=self):
            success = db_create_stock_in_transaction(
                doc_no, date, supp_id, remarks, self.receive_item_list,
                po_number=po_num, po_date=po_date, approve_po_number=approve_po
            )
            if success:
                messagebox.showinfo("สำเร็จ", f"บันทึกใบรับ {doc_no} เรียบร้อย\nสต็อกสินค้าถูกเพิ่มแล้ว", parent=self)
                self.controller.show_frame("MainPage")

class IssueStockPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        self.issue_cust_map = {}
        self.issue_prod_map = {}
        self.issue_item_list = []
        
        ctk.CTkLabel(self, text="สร้างใบเบิกออก (Stock OUT)", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)
        
        header_frame = ctk.CTkFrame(self) 
        header_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(header_frame, text="เลขที่เอกสาร:", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, sticky="e", padx=5)
        self.doc_no_label = ctk.CTkLabel(header_frame, text="", font=ctk.CTkFont(weight="bold"), text_color="#3471CD"); self.doc_no_label.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(header_frame, text="วันที่:").grid(row=1, column=0, sticky="e", padx=5)
        self.date_entry = ctk.CTkEntry(header_frame); self.date_entry.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(header_frame, text="ลูกค้า:").grid(row=0, column=2, sticky="e", padx=5)
        self.cust_var = ctk.StringVar(); self.cust_dropdown = ctk.CTkComboBox(header_frame, variable=self.cust_var, state="readonly", width=250)
        self.cust_dropdown.grid(row=0, column=3, sticky="w")
        
        ctk.CTkLabel(header_frame, text="เลขที่ SO:").grid(row=1, column=2, sticky="e", padx=5)
        self.so_label = ctk.CTkLabel(header_frame, text="", font=ctk.CTkFont(weight="bold"), width=250, anchor="w")
        self.so_label.grid(row=1, column=3, sticky="w", padx=5)

        ctk.CTkLabel(header_frame, text="วันที่ SO:").grid(row=2, column=2, sticky="e", padx=5)
        self.so_date_entry = ctk.CTkEntry(header_frame, width=250); self.so_date_entry.grid(row=2, column=3, sticky="w")
        
        ctk.CTkLabel(header_frame, text="เหตุผล/อ้างอิง:").grid(row=2, column=0, sticky="e", padx=5)
        self.purpose_entry = ctk.CTkEntry(header_frame, width=200); self.purpose_entry.grid(row=2, column=1, sticky="w")

        add_item_frame = ctk.CTkFrame(self); add_item_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(add_item_frame, text="เลือกสินค้า:").pack(side="left", padx=5)
        self.prod_var = ctk.StringVar(); self.prod_dropdown = ctk.CTkComboBox(add_item_frame, variable=self.prod_var, state="readonly", width=300)
        self.prod_dropdown.pack(side="left", padx=5)
        ctk.CTkLabel(add_item_frame, text="จำนวน:").pack(side="left", padx=5)
        self.qty_entry = ctk.CTkEntry(add_item_frame, width=100); self.qty_entry.pack(side="left", padx=5)
        
        detail_frame = ctk.CTkFrame(self); detail_frame.pack(fill="both", expand=True, padx=20, pady=10)
        cols = ('ID', 'Name', 'Unit', 'Quantity'); self.detail_tree = ttk.Treeview(detail_frame, columns=cols, show='headings') 
        self.detail_tree.column('ID', width=50); self.detail_tree.column('Name', width=300); self.detail_tree.column('Unit', width=100); self.detail_tree.column('Quantity', width=100, anchor="e")
        for col in cols: self.detail_tree.heading(col, text=col)
        self.detail_tree.pack(fill="both", expand=True)
        
        ctk.CTkButton(add_item_frame, text="เพิ่มรายการ", command=self.add_item_to_list).pack(side="left", padx=5)
        ctk.CTkButton(add_item_frame, text="ลบรายการที่เลือก", command=self.remove_selected_item, fg_color="#dc3545", hover_color="#c82333").pack(side="left", padx=5)
        
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(pady=20)
        ctk.CTkButton(bottom_frame, text="บันทึกใบเบิก (Save)", command=self.save_issue_document, fg_color="#28a745", hover_color="#218838").pack(side="left", padx=5)
        ctk.CTkButton(bottom_frame, text="ยกเลิก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=5)

    def refresh_data(self):
        customers = db_get_all_customers()
        self.issue_cust_map = {name: id for id, name in customers}
        cust_names = [name for id, name in customers]
        self.cust_dropdown.configure(values=cust_names)
        
        products = db_get_all_products_simple()
        self.issue_prod_map = {name: (id, stock, price) for id, name, stock, price in products}
        issue_prod_names = [f"{name} (คงเหลือ: {stock})" for id, name, stock, price in products]
        self.prod_dropdown.configure(values=issue_prod_names)
        
        self.doc_no_label.configure(text=db_get_next_stock_out_doc_no())
        date_now = datetime.date.today().isoformat()
        self.date_entry.delete(0, 'end'); self.date_entry.insert(0, date_now)
        self.so_date_entry.delete(0, 'end'); self.so_date_entry.insert(0, date_now)
        self.cust_var.set(''); self.purpose_entry.delete(0, 'end'); self.prod_var.set('')
        
        self.so_label.configure(text=generate_random_doc_ref())
        
        for i in self.detail_tree.get_children(): self.detail_tree.delete(i)
        self.issue_item_list.clear()

    def add_item_to_list(self):
        try:
            selected_prod_text = self.prod_var.get(); prod_name = selected_prod_text.split(" (คงเหลือ:")[0]
            prod_id, current_stock, _ = self.issue_prod_map[prod_name.strip()]
            qty_to_add = int(self.qty_entry.get())
            if qty_to_add <= 0: messagebox.showerror("ข้อผิดพลาด", "จำนวนต้องมากกว่า 0", parent=self); return
            if qty_to_add > current_stock: messagebox.showerror("สต็อกไม่พอ", f"สินค้า '{prod_name}'\nมีคงเหลือ: {current_stock} ชิ้น\nต้องการเบิก: {qty_to_add} ชิ้น", parent=self); return
            for item in self.issue_item_list:
                if item[0] == prod_id: messagebox.showerror("รายการซ้ำ", "สินค้านี้ถูกเพิ่มในใบเบิกแล้ว", parent=self); return
            unit = "ชิ้น"
            self.issue_item_list.append((prod_id, prod_name, unit, qty_to_add))
            self.detail_tree.insert('', 'end', values=(prod_id, prod_name, unit, qty_to_add))
            self.prod_dropdown.set(''); self.qty_entry.delete(0, 'end')
        except ValueError: messagebox.showerror("ข้อผิดพลาด", "กรุณาป้อนจำนวนเป็นตัวเลข", parent=self)
        except KeyError: messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกสินค้า", parent=self)
        except Exception as e: print(f"Error in add_item_to_list (Issue): {e}"); messagebox.showerror("ข้อผิดพลาด", "กรุณาเลือกสินค้าและป้อนจำนวน", parent=self)
    
    def remove_selected_item(self):
        try:
            selected_item = self.detail_tree.focus(); selected_values = self.detail_tree.item(selected_item, 'values')
            prod_id_to_remove = int(selected_values[0])
            self.issue_item_list = [item for item in self.issue_item_list if item[0] != prod_id_to_remove]
            self.detail_tree.delete(selected_item)
        except Exception: messagebox.showerror("ข้อผิดพลาด", "กรุณาคลิกเลือกรายการที่จะลบ", parent=self)
    
    def save_issue_document(self):
        doc_no = self.doc_no_label.cget("text"); date = self.date_entry.get(); purpose = self.purpose_entry.get()
        cust_name = self.cust_var.get(); cust_id = self.issue_cust_map.get(cust_name)
        
        so_num = self.so_label.cget("text")
        so_date = self.so_date_entry.get()
        
        if not self.issue_item_list: messagebox.showerror("ข้อผิดพลาด", "ใบเบิกนี้ไม่มีรายการสินค้า", parent=self); return
        if not so_date: so_date = None

        if messagebox.askyesno("ยืนยันการบันทึก", "คุณต้องการบันทึกใบเบิกออก (Stock OUT) นี้?\n(สต็อกจะถูกตัดทันที)", parent=self):
            success = db_create_stock_out_transaction(
                doc_no, date, cust_id, purpose, self.issue_item_list,
                so_number=so_num, so_date=so_date
            )
            if success:
                messagebox.showinfo("สำเร็จ", f"บันทึกใบเบิก {doc_no} เรียบร้อย\nสต็อกสินค้าถูกตัดแล้ว", parent=self)
                self.controller.show_frame("MainPage")

class PrintGrnPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        
        ctk.CTkLabel(self, text="ค้นหาและพิมพ์ใบรับสินค้า (GRN)", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)
        
        tree_frame = ctk.CTkFrame(self); tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        cols = ('ID', 'Doc No', 'Date', 'Supplier', 'PO Number')
        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings') 
        self.tree.column('ID', width=40); self.tree.column('Doc No', width=100); self.tree.column('Date', width=80)
        self.tree.column('Supplier', width=200); self.tree.column('PO Number', width=100)
        for col in cols: self.tree.heading(col, text=col)
        self.tree.pack(fill="both", expand=True)
        
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=10)
        ctk.CTkButton(btn_frame, text="พิมพ์เอกสารที่เลือก", command=self.print_selected, fg_color="#28a745", hover_color="#218838").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="กลับหน้าหลัก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=5)

    def refresh_data(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        headers = db_get_all_stock_in_headers()
        for h in headers: self.tree.insert('', 'end', values=h)
        
    def print_selected(self):
        try:
            selected_item = self.tree.focus(); doc_values = self.tree.item(selected_item, 'values')
            header_id = doc_values[0]; doc_no = doc_values[1]; filename = f"{doc_no}.pdf"
            if messagebox.askyesno("ยืนยัน", f"คุณต้องการสร้าง PDF สำหรับ {doc_no}?", parent=self):
                success = generate_grn_pdf(header_id, filename)
                if success:
                    messagebox.showinfo("สำเร็จ", f"สร้างไฟล์ {filename} เรียบร้อยแล้ว")
                    try:
                        if os.name == 'nt': os.startfile(filename)
                        elif os.name == 'posix': subprocess.call(('open', filename))
                    except Exception as e: messagebox.showwarning("Error", f"ไม่สามารถเปิดไฟล์อัตโนมัติได้: {e}")
        except Exception as e: messagebox.showerror("ข้อผิดพลาด", f"กรุณาเลือกเอกสารที่จะพิมพ์: {e}", parent=self)

class PrintSoPage(ctk.CTkFrame): 
    def __init__(self, parent, controller):
        ctk.CTkFrame.__init__(self, parent, fg_color="transparent") 
        self.controller = controller
        
        ctk.CTkLabel(self, text="ค้นหาและพิมพ์ใบเบิกสินค้า (SO)", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)
        
        tree_frame = ctk.CTkFrame(self); tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        cols = ('ID', 'Doc No', 'Date', 'Customer', 'SO Number')
        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings') 
        self.tree.column('ID', width=40); self.tree.column('Doc No', width=100); self.tree.column('Date', width=80)
        self.tree.column('Customer', width=200); self.tree.column('SO Number', width=100)
        for col in cols: self.tree.heading(col, text=col)
        self.tree.pack(fill="both", expand=True)
        
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=10)
        ctk.CTkButton(btn_frame, text="พิมพ์เอกสารที่เลือก", command=self.print_selected, fg_color="#28a745", hover_color="#218838").pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="กลับหน้าหลัก", command=lambda: controller.show_frame("MainPage"), fg_color="gray", hover_color="darkgray").pack(side="left", padx=5)

    def refresh_data(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        headers = db_get_all_stock_out_headers()
        for h in headers: self.tree.insert('', 'end', values=h)

    def print_selected(self):
        try:
            selected_item = self.tree.focus()
            doc_values = self.tree.item(selected_item, 'values')
            header_id = doc_values[0]
            doc_no = doc_values[1]
            filename = f"{doc_no}.pdf"
            
            if messagebox.askyesno("ยืนยัน", f"คุณต้องการสร้าง PDF สำหรับ {doc_no}?", parent=self):
                success = generate_stock_out_pdf(header_id, filename)
                if success:
                    messagebox.showinfo("สำเร็จ", f"สร้างไฟล์ {filename} เรียบร้อยแล้ว")
                    try:
                        if os.name == 'nt': os.startfile(filename)
                        elif os.name == 'posix': subprocess.call(('open', filename))
                    except Exception as e: messagebox.showwarning("Error", f"ไม่สามารถเปิดไฟล์อัตโนมัติได้: {e}")
        except Exception as e:
            messagebox.showerror("ข้อผิดพลาด", f"กรุณาเลือกเอกสารที่จะพิมพ์: {e}", parent=self)

if __name__ == "__main__":
    create_tables() 
    #insert_dummy_data() #อย่าลืมคอมเมนต์ออกหลังรันครั้งแรก
    
    ctk.set_appearance_mode("system")  
    ctk.set_default_color_theme("blue") 

    root = ctk.CTk() 
    
    style = ttk.Style()
    
    current_mode = ctk.get_appearance_mode()
    if current_mode == "Dark":
        style.theme_use('clam') 
    else:
        style.theme_use('default') 


    style.configure("Treeview.Heading", font=("Helvetica", 14, "bold")) 

    style.configure("Treeview", rowheight=30, font=("Helvetica", 12)) 
    
    if current_mode == "Dark":
        style.configure("Treeview", 
                        background="#2b2b2b", 
                        foreground="white", 
                        fieldbackground="#2b2b2b")
        style.map('Treeview', background=[('selected', '#3471CD')])
    else:
         style.configure("Treeview", 
                        background="white", 
                        foreground="black", 
                        fieldbackground="white")
         style.map('Treeview', background=[('selected', '#3471CD')])
    
    app = StockApp(root)
    root.mainloop()