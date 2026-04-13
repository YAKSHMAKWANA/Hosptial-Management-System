from django.contrib import admin
from .models import Patient, Doctor, Appointment, Bill, Department

admin.site.register(Department)
admin.site.register(Patient)
admin.site.register(Doctor)
admin.site.register(Appointment)
admin.site.register(Bill)

admin.site.site_header = "Hospital Management System"
admin.site.site_title = "HMS Admin"
admin.site.index_title = "Welcome to HMS"
