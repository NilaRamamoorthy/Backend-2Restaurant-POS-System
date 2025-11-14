import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from datetime import datetime
from tkcalendar import DateEntry

# --------------------- DATABASE SETUP ---------------------
conn = sqlite3.connect("database.db")
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS tables (
    table_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
)
''')

c.execute('''
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_id INTEGER,
    date TEXT,
    total REAL DEFAULT 0,
    status TEXT DEFAULT 'Pending',
    FOREIGN KEY(table_id) REFERENCES tables(table_id)
)
''')

c.execute('''
CREATE TABLE IF NOT EXISTS order_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER,
    name TEXT,
    qty INTEGER,
    price REAL,
    total REAL,
    status TEXT DEFAULT 'Pending',
    FOREIGN KEY(order_id) REFERENCES orders(order_id)
)
''')
conn.commit()

# --------------------- POS SYSTEM ---------------------
class RestaurantPOS:
    def __init__(self, root):
        self.root = root
        self.root.title("Restaurant POS System")
        self.root.geometry("1200x650")
        self.root.configure(bg="#f5f5f5")

        self.current_order_id = None
        self.items = []
        self.total = 0.0
        self.gst_rate = 0.05  # 5% GST

        # ---------------- HEADER ----------------
        header_frame = tk.Frame(root, bg="#1e3d59")
        header_frame.pack(fill="x")
        try:
            from PIL import Image, ImageTk
            logo_img = Image.open("asserts/logo.ico").resize((50, 50))
            self.logo = ImageTk.PhotoImage(logo_img)
            tk.Label(header_frame, image=self.logo, bg="#1e3d59").pack(side="left", padx=10)
        except:
            pass
        tk.Label(header_frame, text="Restaurant POS System",
                 font=("Verdana", 20, "bold"), fg="#f5f5f5", bg="#1e3d59").pack(side="left", padx=10)

        # ---------------- TABLE SELECTION ----------------
        table_frame = tk.Frame(root, bg="#f5f5f5")
        table_frame.pack(pady=10)

        tk.Label(table_frame, text="Select Table:", font=("Verdana", 12), bg="#f5f5f5").pack(side="left", padx=5)
        self.table_var = tk.StringVar()
        self.load_tables()
        self.table_menu = ttk.Combobox(table_frame, textvariable=self.table_var, values=self.tables_list, state="readonly")
        self.table_menu.pack(side="left", padx=5)
        tk.Button(table_frame, text="New Table", command=self.add_table,
                  bg="#28a745", fg="white").pack(side="left", padx=5)
        tk.Button(table_frame, text="Start Order", command=self.start_order,
                  bg="#007bff", fg="white").pack(side="left", padx=5)
        tk.Button(table_frame, text="Kitchen Screen", command=self.open_kitchen_screen,
                  bg="#ff9900", fg="white").pack(side="left", padx=5)
        tk.Button(table_frame, text="Daily Orders", command=self.open_daily_orders,
                  bg="#17a2b8", fg="white").pack(side="left", padx=5)

        # ---------------- ORDER ENTRY ----------------
        entry_frame = tk.Frame(root, bg="#f5f5f5")
        entry_frame.pack(pady=10, fill="x")

        tk.Label(entry_frame, text="Item Name:", bg="#f5f5f5").grid(row=0, column=0)
        self.item_name = tk.Entry(entry_frame)
        self.item_name.grid(row=0, column=1, padx=5)

        tk.Label(entry_frame, text="Qty:", bg="#f5f5f5").grid(row=0, column=2)
        self.qty = tk.Entry(entry_frame, width=5)
        self.qty.grid(row=0, column=3, padx=5)

        tk.Label(entry_frame, text="Price:", bg="#f5f5f5").grid(row=0, column=4)
        self.price = tk.Entry(entry_frame, width=10)
        self.price.grid(row=0, column=5, padx=5)

        tk.Button(entry_frame, text="Add Item", command=self.add_item,
                  bg="#ff6f61", fg="white").grid(row=0, column=6, padx=5)

        # ---------------- ORDER TABLE ----------------
        self.tree = ttk.Treeview(root, columns=("OrderID", "Table", "Item", "Qty", "Price", "Total", "Status"), show="headings", height=15)
        self.tree.heading("OrderID", text="Order ID")
        self.tree.heading("Table", text="Table")
        self.tree.heading("Item", text="Item")
        self.tree.heading("Qty", text="Qty")
        self.tree.heading("Price", text="Price")
        self.tree.heading("Total", text="Total")
        self.tree.heading("Status", text="Status")
        self.tree.pack(padx=10, pady=10, fill="x")

        self.tree.bind("<ButtonRelease-1>", self.select_order)

        # ---------------- TOTAL AND BUTTONS ----------------
        self.total_label = tk.Label(root, text="Total: ₹0.00", font=("Verdana", 14, "bold"), bg="#f5f5f5")
        self.total_label.pack()

        button_frame = tk.Frame(root, bg="#f5f5f5")
        button_frame.pack(pady=10)

        tk.Button(button_frame, text="Generate Bill PDF", command=self.generate_pdf,
                  bg="#28a745", fg="white").pack(side="left", padx=5)
        tk.Button(button_frame, text="Clear Order", command=self.clear_order,
                  bg="#dc3545", fg="white").pack(side="left", padx=5)
        tk.Button(button_frame, text="Refresh Orders", command=self.load_orders,
                  bg="#17a2b8", fg="white").pack(side="left", padx=5)

        self.load_orders()

    # --------------------- TABLE MANAGEMENT ---------------------
    def load_tables(self):
        c.execute("SELECT name FROM tables")
        self.tables_list = [row[0] for row in c.fetchall()]

    def add_table(self):
        table_name = simpledialog.askstring("New Table", "Enter table name:")
        if table_name:
            try:
                c.execute("INSERT INTO tables(name) VALUES (?)", (table_name,))
                conn.commit()
                self.load_tables()
                self.table_menu.config(values=self.tables_list)
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Table already exists!")

    # --------------------- START ORDER ---------------------
    def start_order(self):
        table_name = self.table_var.get()
        if not table_name:
            messagebox.showerror("Error", "Select a table first!")
            return
        c.execute("SELECT table_id FROM tables WHERE name=?", (table_name,))
        table_id = c.fetchone()[0]

        # Check if active order exists for this table
        c.execute("SELECT COUNT(*) FROM orders WHERE table_id=? AND status IN ('Pending','Prepared')", (table_id,))
        active_count = c.fetchone()[0]
        if active_count > 0:
            messagebox.showerror("Error", f"There is already an active order for table {table_name}!")
            return

        # Insert new order
        c.execute("INSERT INTO orders(table_id, date) VALUES (?, ?)",
                  (table_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        self.load_orders()
        messagebox.showinfo("Order Started", f"Order started for table {table_name}!")

    # --------------------- LOAD ORDERS ---------------------
    def load_orders(self):
        self.tree.delete(*self.tree.get_children())
        c.execute('''
            SELECT o.order_id, t.name, oi.name, oi.qty, oi.price, oi.total, o.status
            FROM orders o
            JOIN tables t ON o.table_id = t.table_id
            LEFT JOIN order_items oi ON o.order_id = oi.order_id
            ORDER BY o.order_id
        ''')
        rows = c.fetchall()
        for row in rows:
            self.tree.insert("", "end", values=row)

    # --------------------- SELECT ORDER ---------------------
    def select_order(self, event):
        selected = self.tree.selection()
        if selected:
            order_id = self.tree.item(selected[0])['values'][0]
            self.current_order_id = order_id
            self.load_items()

    def load_items(self):
        self.items.clear()
        self.tree.delete(*self.tree.get_children())
        c.execute('''
            SELECT o.order_id, t.name, oi.name, oi.qty, oi.price, oi.total, oi.status
            FROM orders o
            JOIN tables t ON o.table_id = t.table_id
            LEFT JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_id=?
        ''', (self.current_order_id,))
        rows = c.fetchall()
        for row in rows:
            self.items.append((row[2], row[3], row[4], row[5]))
            self.tree.insert("", "end", values=row)
        self.update_total_label()

    # --------------------- ADD ITEM ---------------------
    def add_item(self):
        if not self.current_order_id:
            messagebox.showerror("Error", "Select or start an order first!")
            return
        name = self.item_name.get()
        try:
            qty = int(self.qty.get())
            price = float(self.price.get())
        except:
            messagebox.showerror("Error", "Invalid quantity or price")
            return
        total = qty * price
        self.items.append((name, qty, price, total))

        c.execute("INSERT INTO order_items(order_id, name, qty, price, total) VALUES (?, ?, ?, ?, ?)",
                  (self.current_order_id, name, qty, price, total))
        conn.commit()

        c.execute("SELECT SUM(total) FROM order_items WHERE order_id=?", (self.current_order_id,))
        self.total = c.fetchone()[0] or 0
        c.execute("UPDATE orders SET total=? WHERE order_id=?", (self.total, self.current_order_id))
        conn.commit()

        self.load_items()
        self.item_name.delete(0, tk.END)
        self.qty.delete(0, tk.END)
        self.price.delete(0, tk.END)

    # --------------------- UPDATE TOTAL ---------------------
    def update_total_label(self):
        gst_amount = self.total * self.gst_rate
        grand_total = self.total + gst_amount
        self.total_label.config(text=f"Subtotal: ₹{self.total:.2f} | GST(5%): ₹{gst_amount:.2f} | Grand Total: ₹{grand_total:.2f}")

    # --------------------- GENERATE PDF BILL ---------------------
    def generate_pdf(self):
        if not self.current_order_id:
            messagebox.showerror("Error", "Select an order first!")
            return

        c.execute("SELECT COUNT(*) FROM order_items WHERE order_id=? AND status!='Prepared'", (self.current_order_id,))
        pending_count = c.fetchone()[0]
        if pending_count > 0:
            messagebox.showerror("Error", "All items must be prepared before generating bill!")
            return

        filename = f"bill_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.pdf"
        c_pdf = canvas.Canvas(filename, pagesize=A4)
        width, height = A4

        c_pdf.setFont("Helvetica-Bold", 18)
        c_pdf.drawString(200, 800, "Restaurant Bill")
        c_pdf.setFont("Helvetica", 12)
        c_pdf.drawString(50, 780, f"Date: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}")
        c_pdf.drawString(400, 780, f"Order ID: {self.current_order_id}")
        c_pdf.line(50, 775, 550, 775)

        y = 750
        c_pdf.drawString(50, y, "Item")
        c_pdf.drawString(150, y, "Qty")
        c_pdf.drawString(220, y, "Price")
        c_pdf.drawString(400, y, "Total")
        c_pdf.line(50, y-5, 550, y-5)

        for name, qty, price, total in self.items:
            y -= 20
            c_pdf.drawString(50, y, name)
            c_pdf.drawString(260, y, str(qty))
            c_pdf.drawString(320, y, f"₹{price:.2f}")
            c_pdf.drawString(400, y, f"₹{total:.2f}")

        gst_amount = self.total * self.gst_rate
        grand_total = self.total + gst_amount

        y -= 40
        c_pdf.drawString(50, y, f"Subtotal: ₹{self.total:.2f}")
        y -= 20
        c_pdf.drawString(50, y, f"GST (5%): ₹{gst_amount:.2f}")
        y -= 20
        c_pdf.drawString(50, y, f"Grand Total: ₹{grand_total:.2f}")

        c_pdf.save()
        messagebox.showinfo("Success", f"Bill saved as {filename}")

        c.execute("UPDATE orders SET status='Completed' WHERE order_id=?", (self.current_order_id,))
        conn.commit()
        self.clear_order()
        self.load_orders()

    # --------------------- CLEAR ORDER ---------------------
    def clear_order(self):
        self.items.clear()
        self.tree.delete(*self.tree.get_children())
        self.total = 0
        self.update_total_label()
        self.current_order_id = None
        self.load_orders()

    # --------------------- KITCHEN SCREEN ---------------------
    def open_kitchen_screen(self):
        kitchen_win = tk.Toplevel(self.root)
        kitchen_win.title("Kitchen Screen")
        kitchen_win.geometry("800x400")

        tk.Label(kitchen_win, text="Order Items", font=("Verdana", 16, "bold")).pack(pady=10)

        tree = ttk.Treeview(kitchen_win, columns=("ItemID","OrderID", "Table", "Item", "Qty", "Status"), show="headings")
        tree.heading("ItemID", text="Item ID")
        tree.heading("OrderID", text="Order ID")
        tree.heading("Table", text="Table")
        tree.heading("Item", text="Item")
        tree.heading("Qty", text="Qty")
        tree.heading("Status", text="Status")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        tree.tag_configure("Pending", background="#ffcccc")
        tree.tag_configure("Prepared", background="#fff4b3")
        tree.tag_configure("Completed", background="#ccffcc")

        def load_items():
            tree.delete(*tree.get_children())
            c.execute('''
                SELECT oi.item_id, o.order_id, t.name, oi.name, oi.qty, oi.status
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.order_id
                JOIN tables t ON o.table_id = t.table_id
            ''')
            for row in c.fetchall():
                tree.insert("", "end", values=row, tags=(row[5],))
            # Update overall order status
            c.execute("SELECT order_id FROM orders")
            for order in c.fetchall():
                order_id, status = order
                if status == "Pending":
                   c.execute("SELECT COUNT(*) FROM order_items WHERE order_id=? AND status='Pending'", (order_id,))
                   pending_count = c.fetchone()[0]
                   if pending_count == 0:
                     c.execute("UPDATE orders SET status='Prepared' WHERE order_id=?", (order_id,))
            conn.commit()

        def mark_prepared():
            selected = tree.selection()
            if not selected:
                messagebox.showerror("Error", "Select an item")
                return
            for sel in selected:
                item_id = tree.item(sel)['values'][0]
                c.execute("UPDATE order_items SET status='Prepared' WHERE item_id=?", (item_id,))
            conn.commit()
            load_items()
            messagebox.showinfo("Success", "Selected items marked as Prepared!")

        tk.Button(kitchen_win, text="Mark as Prepared", command=mark_prepared, bg="#28a745", fg="white").pack(pady=5)

        load_items()

    # --------------------- DAILY ORDERS ---------------------
    def open_daily_orders(self):
        daily_win = tk.Toplevel(self.root)
        daily_win.title("Daily Orders")
        daily_win.geometry("700x500")

        tk.Label(daily_win, text="Select Date:", font=("Verdana", 12, "bold")).pack(pady=5)
        date_var = tk.StringVar()

        date_entry = DateEntry(daily_win, textvariable=date_var, date_pattern='yyyy-mm-dd')
        date_entry.pack(pady=5)
        date_var.set(datetime.now().strftime("%Y-%m-%d"))

        total_label = tk.Label(daily_win, text="Total Sum: ₹0.00", font=("Verdana", 14, "bold"))
        total_label.pack(pady=5)

        tree = ttk.Treeview(daily_win, columns=("OrderID", "Table", "Total", "Status"), show="headings", height=20)
        tree.heading("OrderID", text="Order ID")
        tree.heading("Table", text="Table")
        tree.heading("Total", text="Total")
        tree.heading("Status", text="Status")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        tree.tag_configure("Pending", background="#ffcccc")
        tree.tag_configure("Prepared", background="#fff4b3")
        tree.tag_configure("Completed", background="#ccffcc")

        def load_daily_orders(event=None):
            selected_date = date_var.get()
            tree.delete(*tree.get_children())
            c.execute('''
                SELECT o.order_id, t.name, o.total, o.status
                FROM orders o
                JOIN tables t ON o.table_id = t.table_id
                WHERE date(o.date)=?
            ''', (selected_date,))
            rows = c.fetchall()
            overall_total = 0
            for row in rows:
                tree.insert("", "end", values=row, tags=(row[3],))
                overall_total += row[2]
            total_label.config(text=f"Total Sum: ₹{overall_total:.2f}")

        date_entry.bind("<<DateEntrySelected>>", load_daily_orders)
        load_daily_orders()


# --------------------- MAIN ---------------------
if __name__ == "__main__":
    root = tk.Tk()
    try:
        root.iconbitmap("asserts/logo.ico")
    except:
        pass

    app = RestaurantPOS(root)
    root.mainloop()
