
# 🏥 MediCare 3D - Hospital Management System

A web-based Hospital Management System developed using Python and Django to manage hospital operations through a centralized platform.

## 🚀 Project Overview

MediCare 3D simplifies hospital operations by managing patients, doctors, receptionists, appointments, consultations, prescriptions, billing, payments, and reports.

## ✨ Key Features

- User Authentication and Registration
- Role-Based Access Control
- Interactive Dashboards
- Patient Management
- Doctor Management
- Receptionist Management
- Department Management
- Appointment Booking and Scheduling
- Doctor Availability Management
- Consultation Management
- Prescription Management
- Billing and Payment Management
- Invoice and Payment Receipt PDF
- Reports and Analytics
- Dark and Light Mode
- Responsive User Interface

## 👥 User Roles

| Role | Responsibilities |
|------|------------------|
| Admin | Hospital administration and management |
| Doctor | Appointments, consultations and prescriptions |
| Receptionist | Patient registration, appointments and billing |
| Patient | Personal appointments, prescriptions and bills |

## 🛠️ Technologies Used

- Python 3.13
- Django 5.2.6
- SQLite
- HTML5
- CSS3
- JavaScript
- Bootstrap 5
- Bootstrap Icons
- Chart.js
- ReportLab
- Python-dotenv

## 📂 Project Structure

```text
HospitalProject/
├── hospital/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── hms/
│   ├── migrations/
│   ├── static/
│   ├── templates/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── permissions.py
│   ├── signals.py
│   ├── admin.py
│   └── urls.py
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## ⚙️ Installation and Setup

### 1. Create Virtual Environment

```bash
python -m venv venv
```

### 2. Activate Virtual Environment (Windows)

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using `.env.example`.

Generate a secure secret key:

```bash
python -c "import secrets; print(secrets.token_hex(48))"
```

Configure the `.env` file:

```env
SECRET_KEY=your_generated_secret_key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

### 5. Apply Database Migrations

```bash
python manage.py migrate
```

### 6. Create Admin Account

```bash
python manage.py createsuperuser
```

### 7. Run Development Server

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser.

## 🔐 Security Features

- Django Authentication
- Password Hashing
- CSRF Protection
- Role-Based Permissions
- User-Specific Record Access
- Environment-Based Secret Key
- Server-Side Form Validation

## 🧪 Testing

- Manual functional testing
- Django system checks
- Database migration checks

Automated tests and production security configuration are pending.

## 📸 Screenshots

Project screenshots will be added here.

## 🔮 Future Enhancements

- Email and SMS Notifications
- Online Payment Integration
- REST API Integration
- Mobile Application
- Automated Testing
- Cloud Deployment

## 👨‍💻 Developer

**Yaksh Makwana**

- Python Developer
- MCA Student
- GitHub: https://github.com/YAKSHMAKWANA

## 📌 Disclaimer

This project is developed for educational and demonstration purposes. It is not intended for production use with real patient data.
