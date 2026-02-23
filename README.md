🛍️ Storify – Smart Store Management System

A modern Django-based Store Management Web Application with billing, stock control, analytics, and category management.

Built with ❤️ using Django + Tailwind CSS

🚀 Features
🔐 Authentication

Admin Login

Staff Login

Role-based Access Control

📦 Product Management

Add / Update / Delete Products

Category-wise product organization

Stock quantity tracking

Low stock alert system

Product image & barcode support

🗂 Category Management

Add categories

Delete categories

Organized product filtering

👥 Customer Module

Add customers

View purchase history

🧾 Billing System

Create bills with multiple products

Automatic subtotal, GST, discount calculation

Payment modes (Cash / UPI / Card)

PDF invoice generation

CSV sales export

📊 Analytics Dashboard

Daily sales overview

7-day sales graph

Low stock alerts

Top selling products

Mini demand prediction (based on last 7 days average)

📦 Stock Management

Add stock entries

Supplier support

Stock tracking logs

📝 Activity Logs

Admin can view system activity history

🛠 Tech Stack

Python 3.10+

Django 5.x

SQLite (default)

Tailwind CSS

ReportLab (PDF generation)

📁 Project Structure
storify/
│
├── core/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── templates/
│
├── storify/
│   ├── settings.py
│   ├── urls.py
│
├── manage.py
├── requirements.txt
⚙️ Installation Guide
1️⃣ Clone the Project
git clone <your-repo-link>
cd storify
2️⃣ Create Virtual Environment
Windows:
python -m venv venv
venv\Scripts\activate
Mac/Linux:
python3 -m venv venv
source venv/bin/activate
3️⃣ Install Dependencies
pip install -r requirements.txt
4️⃣ Run Migrations
python manage.py migrate
5️⃣ Create Admin User
python manage.py createsuperuser
6️⃣ Run Server
python manage.py runserver

Open:

http://127.0.0.1:8000/
