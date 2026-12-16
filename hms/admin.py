from .models import Consultation
from django.contrib import admin
from .models import Prescription, PrescriptionMedicine
from .models import (
    Patient,
    Doctor,
    Appointment,
    Bill,
    Department,
    UserProfile,
    Receptionist
)


# ==========================================
# EXISTING MODELS
# ==========================================

admin.site.register(Department)
admin.site.register(Patient)
admin.site.register(Doctor)
admin.site.register(Appointment)
admin.site.register(Bill)


# ==========================================
# USER PROFILE ADMIN
# ==========================================

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'user',
        'role',
        'phone',
        'created_at'
    )

    list_filter = ('role',)

    search_fields = (
        'user__username',
        'user__email',
        'phone'
    )

    readonly_fields = ('created_at',)


# ==========================================
# RECEPTIONIST ADMIN
# ==========================================

@admin.register(Receptionist)
class ReceptionistAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'email',
        'phone',
        'joining_date',
        'active',
        'user'
    )

    list_filter = (
        'active',
        'joining_date'
    )

    search_fields = (
        'name',
        'email',
        'phone',
        'user__username'
    )

    readonly_fields = ('created_at',)

    list_per_page = 10


# ==========================================
# ADMIN PANEL CUSTOMIZATION
# ==========================================

admin.site.site_header = "MediCare 3D - Hospital Management System"

admin.site.site_title = "MediCare Admin"

admin.site.index_title = "Welcome to Hospital Administration"




@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'get_patient',
        'get_doctor',
        'follow_up_date',
        'created_at'
    )

    search_fields = (
        'appointment__patient__name',
        'appointment__doctor__name',
        'diagnosis'
    )

    list_filter = (
        'created_at',
        'follow_up_date'
    )

    readonly_fields = (
        'created_at',
        'updated_at'
    )

    list_per_page = 10

    @admin.display(description='Patient')
    def get_patient(self, obj):
        return obj.appointment.patient.name

    @admin.display(description='Doctor')
    def get_doctor(self, obj):
        return obj.appointment.doctor.name
    
    
    
    
    # ==========================================
# PRESCRIPTION MEDICINE INLINE
# ==========================================

class PrescriptionMedicineInline(admin.TabularInline):

    model = PrescriptionMedicine

    extra = 1


# ==========================================
# PRESCRIPTION ADMIN
# ==========================================

@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):

    list_display = (
        'prescription_number',
        'get_patient',
        'get_doctor',
        'created_at'
    )

    search_fields = (
        'consultation__appointment__patient__name',
        'consultation__appointment__doctor__name',
        'medicines__medicine_name'
    )

    list_filter = (
        'created_at',
    )

    readonly_fields = (
        'created_at',
        'updated_at'
    )

    inlines = [
        PrescriptionMedicineInline
    ]

    list_per_page = 10

    @admin.display(description='Patient')
    def get_patient(self, obj):
        return obj.patient.name

    @admin.display(description='Doctor')
    def get_doctor(self, obj):
        return obj.doctor.name


# ==========================================
# PRESCRIPTION MEDICINE ADMIN
# ==========================================

@admin.register(PrescriptionMedicine)
class PrescriptionMedicineAdmin(admin.ModelAdmin):

    list_display = (
        'medicine_name',
        'prescription',
        'dosage',
        'frequency',
        'duration'
    )

    search_fields = (
        'medicine_name',
    )

    list_per_page = 10