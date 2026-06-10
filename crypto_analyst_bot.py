# -*- coding: utf-8 -*-
"""
Created on Sat Sep 13 11:22:27 2024

@author: Nastaran
"""

import requests
import tkinter as tk
import time
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tkinter import messagebox
import sqlite3
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import requests

def get_pairs():
    try:
        response = requests.get("https://api.nobitex.ir/v2/pairs")
        response.raise_for_status()  # چک کردن خطاهای HTTP
        pairs = response.json()  # تبدیل پاسخ به فرمت JSON
        return pairs
    except requests.exceptions.RequestException as e:
        print(f"خطا در دریافت داده‌ها: {e}")
        return None

pairs = get_pairs()
if pairs:
    print(pairs)
else:
    print("نتوانستیم جفت ارزها را دریافت کنیم.")


# اتصال به پایگاه داده SQLite
conn = sqlite3.connect("crypto_data.db")
cursor = conn.cursor()

# ساخت جدول اگر وجود نداشته باشد
cursor.execute("""
    CREATE TABLE IF NOT EXISTS prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        pair TEXT,
        price REAL
    )
""")
conn.commit()

# لیست قیمت‌ها برای ترسیم نمودار
price_history = []

# وضعیت اجرای رفرش داده‌ها
is_running = True

# متغیرهای هشدار
alert_triggered = False
user_alert_price = None

# متغیرهای سود و زیان
user_buy_price = None
user_buy_amount = 1  # مقدار فرضی ارز خریداری‌شده (مثلاً 1 BTC)

# جفت ارز پیش‌فرض
current_pair = "BTCIRT"

# تعریف ThreadPoolExecutor برای درخواست‌های هم‌زمان
executor = ThreadPoolExecutor(max_workers=5)

# تابع دریافت سفارش‌ها

def fetch_order_book():
    global current_pair
    try:
        url = f'https://api.nobitex.ir/v3/orderbook/{current_pair}'
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            bids = data['bids'][:5]
            asks = data['asks'][:5]

            if bids and asks:
                avg_price = (float(bids[0][0]) + float(asks[0][0])) / 2
                price_history.append(avg_price)
                if len(price_history) > 20:
                    price_history.pop(0)
                check_alert(avg_price)
                save_to_db(avg_price)
                update_profit_loss(avg_price)

            return bids, asks
        else:
            return [], []
    except requests.exceptions.RequestException:
        return [], []


# تابع بررسی هشدار

def check_alert(avg_price):
    global alert_triggered
    if user_alert_price is not None:
        if avg_price >= user_alert_price and not alert_triggered:
            alert_triggered = True
            messagebox.showinfo("🎯 هشدار قیمت!", f"قیمت به {int(avg_price)} رسید! بالاتر از حد تعیین‌شده {int(user_alert_price)}.")
        elif avg_price < user_alert_price:
            alert_triggered = False


def save_to_db(price):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO prices (timestamp, pair, price) VALUES (?, ?, ?)", (now, current_pair, price))
    conn.commit()


# محاسبه و نمایش سود و زیان فرضی

def update_profit_loss(current_price):
    global user_buy_price
    if user_buy_price is not None:
        profit = (current_price - user_buy_price) * user_buy_amount
        pnl_var.set(f"📈 سود/زیان فرضی: {int(profit):,} تومان")
    else:
        pnl_var.set("📈 سود/زیان فرضی: -")


# به‌روزرسانی رابط گرافیکی

def update_gui():
    if not is_running:
        root.after(1000, update_gui)
        return

    bids, asks = fetch_order_book()

    bid_text.delete(1.0, tk.END)
    ask_text.delete(1.0, tk.END)

    if bids:
        bid_text.insert(tk.END, "🟢 سفارش‌های خرید (Bids):\n\n")
        for price, amount in bids:
            bid_text.insert(tk.END, f"قیمت: {price}\nمقدار: {amount}\n\n")
    else:
        bid_text.insert(tk.END, "❌ خطا در دریافت سفارش‌های خرید\n")

    if asks:
        ask_text.insert(tk.END, "🔴 سفارش‌های فروش (Asks):\n\n")
        for price, amount in asks:
            ask_text.insert(tk.END, f"قیمت: {price}\nمقدار: {amount}\n\n")
    else:
        ask_text.insert(tk.END, "❌ خطا در دریافت سفارش‌های فروش\n")

    update_chart()
    root.after(10000, update_gui)


# به‌روزرسانی نمودار

def update_chart():
    ax.clear()
    ax.plot(price_history, marker='o', color='cyan')
    ax.set_facecolor('#202124')
    fig.patch.set_facecolor('#202124')
    ax.set_title(f"Nomudar Lahzei Gheymat {current_pair}", color='white')
    ax.set_ylabel("Gheymat (IRT)", color='white')
    ax.set_xlabel("Zaman", color='white')
    ax.tick_params(axis='x', colors='white')
    ax.tick_params(axis='y', colors='white')
    ax.grid(True, color='#444444')
    canvas.draw()


# توقف / شروع عملیات

def toggle_run():
    global is_running
    is_running = not is_running
    btn_text.set("▶️ شروع" if not is_running else "⏸️ توقف")


# ثبت مقدار هشدار

def set_alert():
    global user_alert_price, alert_triggered
    try:
        user_alert_price = int(alert_entry.get())
        alert_triggered = False
        messagebox.showinfo("تنظیم هشدار", f"هشدار قیمتی روی {user_alert_price} تنظیم شد.")
    except ValueError:
        messagebox.showerror("خطا", "لطفاً یک عدد صحیح وارد کنید.")


# تنظیم قیمت خرید برای سود و زیان

def set_buy_price():
    global user_buy_price
    try:
        user_buy_price = int(buy_price_entry.get())
        messagebox.showinfo("قیمت خرید تنظیم شد", f"قیمت خرید روی {user_buy_price} تومان تنظیم شد.")
    except ValueError:
        messagebox.showerror("خطا", "لطفاً یک عدد صحیح وارد کنید.")


# تغییر جفت ارز

def change_pair():
    global current_pair, price_history
    current_pair = pair_entry.get().strip().upper()
    price_history = []
    messagebox.showinfo("جفت ارز تغییر کرد", f"جفت ارز جدید: {current_pair}")


# سفارش خرید نمونه

def place_fake_buy():
    messagebox.showinfo("سفارش خرید", "✅ سفارش خرید نمونه با موفقیت ثبت شد!")


# سفارش فروش نمونه

def place_fake_sell():
    messagebox.showinfo("سفارش فروش", "✅ سفارش فروش نمونه با موفقیت ثبت شد!")


def show_available_pairs():
    try:
        url = "https://api.nobitex.ir/v2/market/stats"
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            markets = data['stats'].keys()
            market_list = "\n".join(markets)
            messagebox.showinfo("🔍 جفت‌ارزهای موجود", f"{market_list}")
        else:
            messagebox.showerror("❌ خطا", "خطا در دریافت لیست جفت‌ارزها.")
    except:
        messagebox.showerror("❌ خطا", "مشکلی در اتصال به سرور رخ داد.")


# رابط گرافیکی

root = tk.Tk()
root.title("📊 سفارش‌های نوبیتکس")
root.geometry("1000x650")
root.configure(bg='#202124')

frame = tk.Frame(root, bg='#202124')
frame.pack(side=tk.LEFT, padx=10, pady=10)

bid_text = tk.Text(frame, width=40, height=20, font=("Tahoma", 10), fg="lime", bg="#2d2d2d")
bid_text.pack(side=tk.TOP, padx=5, pady=5)

ask_text = tk.Text(frame, width=40, height=20, font=("Tahoma", 10), fg="salmon", bg="#2d2d2d")
ask_text.pack(side=tk.BOTTOM, padx=5, pady=5)

btn_text = tk.StringVar()
btn_text.set("⏸️ توقف")
toggle_button = tk.Button(root, textvariable=btn_text, command=toggle_run, bg="#444", fg="white", font=("Tahoma", 12))
toggle_button.pack(pady=10)

# دکمه‌های سفارش خرید و فروش
order_frame = tk.Frame(root, bg="#202124")
order_frame.pack(pady=5)

buy_btn = tk.Button(order_frame, text="🟢 سفارش خرید", command=place_fake_buy, font=("Tahoma", 10), bg="green", fg="white")
buy_btn.pack(side=tk.LEFT, padx=5)

sell_btn = tk.Button(order_frame, text="🔴 سفارش فروش", command=place_fake_sell, font=("Tahoma", 10), bg="red", fg="white")
sell_btn.pack(side=tk.LEFT, padx=5)

# فیلد تنظیم هشدار
alert_frame = tk.Frame(root, bg="#202124")
alert_frame.pack(pady=5)

tk.Label(alert_frame, text="🎯 قیمت هشدار: ", font=("Tahoma", 10), bg="#202124", fg="white").pack(side=tk.LEFT)
alert_entry = tk.Entry(alert_frame, font=("Tahoma", 10))
alert_entry.pack(side=tk.LEFT)
alert_btn = tk.Button(alert_frame, text="تنظیم هشدار", command=set_alert, font=("Tahoma", 10), bg="#444", fg="white")
alert_btn.pack(side=tk.LEFT, padx=5)

# فیلد تغییر جفت ارز
pair_frame = tk.Frame(root, bg="#202124")
pair_frame.pack(pady=5)
pair_list_btn = tk.Button(pair_frame, text="🔍 نمایش جفت‌ارزها", command=show_available_pairs, font=("Tahoma", 10), bg="#555", fg="white")
pair_list_btn.pack(side=tk.LEFT, padx=5)

tk.Label(pair_frame, text="🔀 جفت‌ارز: ", font=("Tahoma", 10), bg="#202124", fg="white").pack(side=tk.LEFT)
pair_entry = tk.Entry(pair_frame, font=("Tahoma", 10))
pair_entry.pack(side=tk.LEFT)
change_pair_btn = tk.Button(pair_frame, text="تغییر جفت ارز", command=change_pair, font=("Tahoma", 10), bg="#555", fg="white")
change_pair_btn.pack(side=tk.LEFT, padx=5)

# فیلد قیمت خرید
buy_price_frame = tk.Frame(root, bg="#202124")
buy_price_frame.pack(pady=5)

tk.Label(buy_price_frame, text="💰 قیمت خرید: ", font=("Tahoma", 10), bg="#202124", fg="white").pack(side=tk.LEFT)
buy_price_entry = tk.Entry(buy_price_frame, font=("Tahoma", 10))
buy_price_entry.pack(side=tk.LEFT)
buy_price_btn = tk.Button(buy_price_frame, text="تنظیم قیمت خرید", command=set_buy_price, font=("Tahoma", 10), bg="#444", fg="white")
buy_price_btn.pack(side=tk.LEFT, padx=5)

# فیلد سود و زیان فرضی
pnl_var = tk.StringVar()
pnl_label = tk.Label(root, textvariable=pnl_var, font=("Tahoma", 12), bg="#202124", fg="white")
pnl_label.pack(pady=10)

# رسم نمودار قیم# رسم نمودار قیمت با اندازه مناسب# نمودار قیمت
fig, ax = plt.subplots(figsize=(6, 4), dpi=100)
ax.set_facecolor('#202124')
fig.patch.set_facecolor('#202124')
canvas = FigureCanvasTkAgg(fig, root)
canvas.get_tk_widget().pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True)

# شروع بروزرسانی داده‌ها
update_gui()

root.mainloop()
