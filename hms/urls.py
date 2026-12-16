from django.urls import path
from . import views

from . import report_exports
urlpatterns = [

    # ==========================================
    # AUTHENTICATION
    # ==========================================

    path('', views.dashboard, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),


    # ==========================================
    # ROLE BASED DASHBOARDS
    # ==========================================

    path('doctor-dashboard/', views.doctor_dashboard, name='doctor_dashboard'),

    path('receptionist-dashboard/', views.receptionist_dashboard, name='receptionist_dashboard'),

    path('patient-dashboard/', views.patient_dashboard, name='patient_dashboard'),


    # ==========================================
    # PATIENT MANAGEMENT
    # ==========================================

    path('patients/', views.patient_list, name='patient_list'),

    path('patients/add/', views.patient_add, name='patient_add'),

    path('patients/link-account/', views.patient_link_account, name='patient_link_account'),

    path('patients/<int:pk>/', views.patient_detail, name='patient_detail'),

    path('patients/<int:pk>/edit/', views.patient_edit, name='patient_edit'),

    path('patients/<int:pk>/delete/', views.patient_delete, name='patient_delete'),


    # ==========================================
    # DOCTOR MANAGEMENT
    # ==========================================

    path('doctors/', views.doctor_list, name='doctor_list'),

    path('doctors/add/', views.doctor_add, name='doctor_add'),

    path('doctors/availability/', views.doctor_update_availability, name='doctor_update_availability'),

    path('doctors/<int:pk>/', views.doctor_detail, name='doctor_detail'),

    path('doctors/<int:pk>/edit/', views.doctor_edit, name='doctor_edit'),

    path('doctors/<int:pk>/delete/', views.doctor_delete, name='doctor_delete'),


    # ==========================================
    # DOCTOR MY PATIENTS (NEW)
    # ==========================================

    path('doctor/patients/', views.doctor_patients, name='doctor_patients'),

    path('doctor/patients/<int:pk>/', views.doctor_patient_detail, name='doctor_patient_detail'),


    # ==========================================
    # RECEPTIONIST MANAGEMENT
    # ==========================================

    path('receptionists/', views.receptionist_list, name='receptionist_list'),

    path('receptionists/add/', views.receptionist_add, name='receptionist_add'),

    path('receptionists/<int:pk>/edit/', views.receptionist_edit, name='receptionist_edit'),

    path('receptionists/<int:pk>/delete/', views.receptionist_delete, name='receptionist_delete'),


    # ==========================================
    # STAFF ACCOUNT MANAGEMENT
    # ==========================================

    path('staff-accounts/create/', views.staff_account_create, name='staff_account_create'),


    # ==========================================
    # APPOINTMENT MANAGEMENT
    # ==========================================

    path('appointments/', views.appointment_list, name='appointment_list'),

    path('appointments/add/', views.appointment_add, name='appointment_add'),

    path('appointments/book/', views.patient_book_appointment, name='patient_book_appointment'),

    path('appointments/<int:pk>/edit/', views.appointment_edit, name='appointment_edit'),

    path('appointments/<int:pk>/delete/', views.appointment_delete, name='appointment_delete'),

    path('appointments/<int:pk>/status/', views.appointment_update_status, name='appointment_update_status'),


    # ==========================================
    # BILLING MANAGEMENT
    # ==========================================

    path('bills/', views.bill_list, name='bill_list'),

    path('bills/add/', views.bill_add, name='bill_add'),

    path('bills/<int:pk>/', views.bill_detail, name='bill_detail'),

    path('bills/<int:pk>/edit/', views.bill_edit, name='bill_edit'),

    path('bills/<int:pk>/delete/', views.bill_delete, name='bill_delete'),
    path('billing-dashboard/', views.billing_dashboard, name='billing_dashboard'),








# ==========================================
# CONSULTATION MANAGEMENT
# ==========================================

path(
    'consultations/',
    views.consultation_list,
    name='consultation_list'
),

path(
    'consultations/add/<int:pk>/',
    views.consultation_add,
    name='consultation_add'
),

path(
    'consultations/<int:pk>/edit/',
    views.consultation_edit,
    name='consultation_edit'
),

path(
    'consultations/<int:pk>/',
    views.consultation_detail,
    name='consultation_detail'
),


# ==========================================
# PRESCRIPTION MANAGEMENT
# ==========================================

path(
    'prescriptions/',
    views.prescription_list,
    name='prescription_list'
),

path(
    'prescriptions/add/<int:pk>/',
    views.prescription_add,
    name='prescription_add'
),

path(
    'prescriptions/<int:pk>/edit/',
    views.prescription_edit,
    name='prescription_edit'
),

path(
    'prescriptions/<int:pk>/',
    views.prescription_detail,
    name='prescription_detail'
),

path(
    'prescriptions/<int:pk>/pdf/',
    views.prescription_pdf,
    name='prescription_pdf'
),


# ==========================================
# PAYMENT MANAGEMENT
# ==========================================

path(
    'bills/<int:pk>/payment/',
    views.payment_add,
    name='payment_add'
),

path(
    'payments/<int:pk>/receipt/',
    views.payment_receipt,
    name='payment_receipt'
),



# ==========================================
# BILLING PDF DOWNLOAD
# ==========================================

path(
    'bills/<int:pk>/pdf/',
    views.bill_pdf,
    name='bill_pdf'
),

path(
    'payments/<int:pk>/pdf/',
    views.payment_receipt_pdf,
    name='payment_receipt_pdf'
),


path(
    'billing-dashboard/',
    views.billing_dashboard,
    name='billing_dashboard'
),

# ==========================================
# REPORTS MANAGEMENT
# ==========================================

path(
    'reports/',
    views.reports_dashboard,
    name='reports_dashboard'
),

# ==========================================
# PATIENT REPORT
# ==========================================

path(
    'reports/patients/',
    views.patient_report,
    name='patient_report'
),

# ==========================================
# DOCTOR PERFORMANCE REPORT
# ==========================================

path(
    'reports/doctors/',
    views.doctor_report,
    name='doctor_report'
),

# ==========================================
# APPOINTMENT REPORT
# ==========================================

path(
    'reports/appointments/',
    views.appointment_report,
    name='appointment_report'
),

# ==========================================
# DEPARTMENT REPORT
# ==========================================

path(
    'reports/departments/',
    views.department_report,
    name='department_report'
),


# ==========================================
# REVENUE REPORT
# ==========================================

path(
    'reports/revenue/',
    views.revenue_report,
    name='revenue_report'
),


# ==========================================
# REPORT EXPORTS
# ==========================================

path(
    'reports/export/<str:report_type>/csv/',
    report_exports.export_csv,
    name='export_csv'
),

path(
    'reports/export/<str:report_type>/excel/',
    report_exports.export_excel,
    name='export_excel'
),
]


