from decimal import Decimal
from datetime import timedelta
from django.db.models.functions import TruncMonth
from django.db.models.deletion import ProtectedError
from django.db import OperationalError
from io import BytesIO
from xml.sax.saxutils import escape
from django.http import FileResponse
from django.views.decorators.cache import never_cache
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import IntegrityError, transaction
from django.contrib import messages
from django.db.models import Q, Sum, Count, F
from django.utils import timezone
from django.views.decorators.http import require_POST


# ==========================================
# MODELS
# ==========================================

from .models import (
    Patient,
    Doctor,
    Appointment,
    Bill,
    Department,
    UserProfile,
    Receptionist,
    Consultation,
    Prescription,
    PrescriptionMedicine,
    Payment
)


# ==========================================
# FORMS
# ==========================================

from .forms import (
    PatientForm,
    DoctorForm,
    AppointmentForm,
    BillForm,
    ReceptionistForm,
    StaffAccountForm,
    PatientLinkAccountForm,
    PatientAppointmentForm,
    ConsultationForm,
    PrescriptionForm,
    PrescriptionMedicineFormSet,
    PaymentForm
)


# ==========================================
# PERMISSIONS
# ==========================================

from .permissions import get_user_role, role_required

# ==========================================
# REGISTRATION
# ==========================================

def register_view(request):

    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not all([username, email, password, confirm_password]):
            messages.error(request, "All fields are required.")
            return render(request, 'hms/register.html')

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, 'hms/register.html')

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, 'hms/register.html')

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already registered.")
            return render(request, 'hms/register.html')

        try:

            user = User(username=username, email=email)

            user.full_clean(exclude=['password'])

            validate_password(password, user=user)

        except ValidationError as e:

            for error in e.messages:
                messages.error(request, error)

            return render(request, 'hms/register.html')

        try:

            with transaction.atomic():

                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password
                )

                UserProfile.objects.update_or_create(
                    user=user,
                    defaults={'role': 'Patient'}
                )

        except IntegrityError:

            messages.error(request, "Unable to create account.")
            return render(request, 'hms/register.html')

        messages.success(
            request,
            "Registration successful! Please sign in."
        )

        return redirect('login')

    return render(request, 'hms/register.html')


# ==========================================
# LOGIN
# ==========================================

def login_view(request):

    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            login(request, user)

            messages.success(
                request,
                f"Welcome back, {user.username}!"
            )

            return redirect('dashboard')

        messages.error(request, "Invalid username or password.")

    return render(request, 'hms/login.html')


# ==========================================
# LOGOUT
# ==========================================

@login_required
def logout_view(request):

    logout(request)

    messages.success(
        request,
        "You have been logged out successfully."
    )

    return redirect('login')


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@login_required
def dashboard(request):

    role = get_user_role(request.user)

    if role == 'Doctor':
        return redirect('doctor_dashboard')

    if role == 'Receptionist':
        return redirect('receptionist_dashboard')

    if role == 'Patient':
        return redirect('patient_dashboard')

    if role != 'Admin':
        raise PermissionDenied

    today = timezone.localdate()

    monthly_revenue = Bill.objects.filter(
        bill_date__month=today.month,
        bill_date__year=today.year,
        payment_status='Paid'
    ).aggregate(
        total=Sum('paid_amount')
    )['total'] or 0

    total_revenue = Bill.objects.filter(
        payment_status='Paid'
    ).aggregate(
        total=Sum('paid_amount')
    )['total'] or 0

    context = {

        'today': today,

        'total_patients': Patient.objects.count(),

        'total_doctors': Doctor.objects.count(),

        'total_appointments': Appointment.objects.count(),

        'today_appointments': Appointment.objects.filter(
            appointment_date=today
        ).count(),

        'pending_bills': Bill.objects.filter(
            payment_status='Pending'
        ).count(),

        'total_bills': Bill.objects.count(),

        'paid_bills': Bill.objects.filter(
            payment_status='Paid'
        ).count(),

        'monthly_revenue': monthly_revenue,

        'total_revenue': total_revenue,

        'recent_patients': Patient.objects.order_by('-pk')[:5],

        'today_appt_list': Appointment.objects.filter(
            appointment_date=today
        ).select_related('patient', 'doctor')[:10]

    }

    return render(request, 'hms/dashboard.html', context)


# ==========================================
# PATIENT MANAGEMENT
# ==========================================

@role_required("Admin", "Receptionist")
def patient_list(request):

    q = request.GET.get('q', '').strip()

    patients = Patient.objects.all()

    if q:

        patients = patients.filter(
            Q(name__icontains=q) |
            Q(patient_id__icontains=q) |
            Q(phone__icontains=q)
        )

    return render(request, 'hms/patient_list.html', {
        'patients': patients,
        'q': q
    })


@role_required("Admin", "Receptionist")
def patient_add(request):

    form = PatientForm(
        request.POST if request.method == 'POST' else None
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Patient registered successfully!"
        )

        return redirect('patient_list')

    return render(request, 'hms/patient_form.html', {
        'form': form,
        'title': 'Register Patient'
    })


@role_required("Admin", "Receptionist")
def patient_edit(request, pk):

    patient = get_object_or_404(Patient, pk=pk)

    form = PatientForm(
        request.POST if request.method == 'POST' else None,
        instance=patient
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Patient updated successfully!"
        )

        return redirect('patient_list')

    return render(request, 'hms/patient_form.html', {
        'form': form,
        'title': 'Edit Patient',
        'patient': patient
    })


@role_required("Admin", "Receptionist", "Patient")
def patient_detail(request, pk):

    patients = Patient.objects.all()

    if get_user_role(request.user) == 'Patient':
        patients = patients.filter(user=request.user)

    patient = get_object_or_404(patients, pk=pk)

    appointments = Appointment.objects.filter(
        patient=patient
    ).select_related('doctor')

    bills = Bill.objects.filter(patient=patient)

    return render(request, 'hms/patient_detail.html', {
        'patient': patient,
        'appointments': appointments,
        'bills': bills
    })


@role_required("Admin")
def patient_delete(request, pk):

    patient = get_object_or_404(Patient, pk=pk)

    if request.method == 'POST':

        patient.delete()

        messages.success(
            request,
            "Patient deleted successfully."
        )

        return redirect('patient_list')

    return render(request, 'hms/confirm_delete.html', {
        'object': patient,
        'type': 'Patient'
    })


# ==========================================
# DOCTOR MANAGEMENT
# ==========================================

@role_required("Admin", "Receptionist")
def doctor_list(request):

    q = request.GET.get('q', '').strip()

    doctors = Doctor.objects.all()

    if q:

        doctors = doctors.filter(
            Q(name__icontains=q) |
            Q(specialization__icontains=q)
        )

    return render(request, 'hms/doctor_list.html', {
        'doctors': doctors,
        'q': q
    })


@role_required("Admin")
def doctor_add(request):

    form = DoctorForm(
        request.POST if request.method == 'POST' else None
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Doctor added successfully!"
        )

        return redirect('doctor_list')

    return render(request, 'hms/doctor_form.html', {
        'form': form,
        'title': 'Add Doctor'
    })


@role_required("Admin")
def doctor_edit(request, pk):

    doctor = get_object_or_404(Doctor, pk=pk)

    form = DoctorForm(
        request.POST if request.method == 'POST' else None,
        instance=doctor
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Doctor updated successfully!"
        )

        return redirect('doctor_list')

    return render(request, 'hms/doctor_form.html', {
        'form': form,
        'title': 'Edit Doctor',
        'doctor': doctor
    })


@role_required("Admin", "Receptionist", "Doctor")
def doctor_detail(request, pk):

    doctors = Doctor.objects.select_related('department')

    if get_user_role(request.user) == 'Doctor':
        doctors = doctors.filter(user=request.user)

    doctor = get_object_or_404(doctors, pk=pk)

    appointments = Appointment.objects.filter(
        doctor=doctor
    ).select_related('patient').order_by(
        '-appointment_date',
        '-appointment_time'
    )

    context = {

        'doctor': doctor,

        'appointments': appointments,

        'total_appointments': appointments.count(),

        'completed_appointments': appointments.filter(
            status='Completed'
        ).count(),

        'scheduled_appointments': appointments.filter(
            status='Scheduled'
        ).count(),

        'cancelled_appointments': appointments.filter(
            status='Cancelled'
        ).count()

    }

    return render(request, 'hms/doctor_detail.html', context)


@role_required("Admin")
def doctor_delete(request, pk):

    doctor = get_object_or_404(Doctor, pk=pk)

    if request.method == 'POST':

        doctor.delete()

        messages.success(
            request,
            "Doctor removed successfully."
        )

        return redirect('doctor_list')

    return render(request, 'hms/confirm_delete.html', {
        'object': doctor,
        'type': 'Doctor'
    })


# ==========================================
# APPOINTMENT MANAGEMENT
# ==========================================

@role_required("Admin", "Receptionist", "Doctor", "Patient")
def appointment_list(request):

    q = request.GET.get('q', '').strip()

    status = request.GET.get('status', '')

    appointments = Appointment.objects.select_related(
        'patient',
        'doctor'
    )

    role = get_user_role(request.user)

    if role == 'Doctor':

        appointments = appointments.filter(
            doctor__user=request.user
        )

    elif role == 'Patient':

        appointments = appointments.filter(
            patient__user=request.user
        )

    if q:

        appointments = appointments.filter(
            Q(patient__name__icontains=q) |
            Q(doctor__name__icontains=q)
        )

    if status:

        appointments = appointments.filter(status=status)

    return render(request, 'hms/appointment_list.html', {
        'appointments': appointments,
        'q': q,
        'status': status
    })


@role_required("Admin", "Receptionist")
def appointment_add(request):

    initial_data = {}

    patient_id = request.GET.get('patient')
    doctor_id = request.GET.get('doctor')

    if patient_id and patient_id.isdecimal():

        patient = Patient.objects.filter(
            pk=patient_id
        ).first()

        if patient:
            initial_data['patient'] = patient.pk

    if doctor_id and doctor_id.isdecimal():

        doctor = Doctor.objects.filter(
            pk=doctor_id,
            available=True
        ).first()

        if doctor:
            initial_data['doctor'] = doctor.pk

    if request.method == 'POST':

        form = AppointmentForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Appointment booked successfully!"
            )

            return redirect('appointment_list')

    else:

        form = AppointmentForm(initial=initial_data)

    return render(request, 'hms/appointment_form.html', {
        'form': form,
        'title': 'Book Appointment'
    })


@role_required("Admin", "Receptionist")
def appointment_edit(request, pk):

    appt = get_object_or_404(Appointment, pk=pk)

    form = AppointmentForm(
        request.POST if request.method == 'POST' else None,
        instance=appt
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Appointment updated successfully!"
        )

        return redirect('appointment_list')

    return render(request, 'hms/appointment_form.html', {
        'form': form,
        'title': 'Edit Appointment',
        'appt': appt
    })


@role_required("Admin")
def appointment_delete(request, pk):

    appt = get_object_or_404(Appointment, pk=pk)

    if request.method == 'POST':

        appt.delete()

        messages.success(
            request,
            "Appointment deleted successfully."
        )

        return redirect('appointment_list')

    return render(request, 'hms/confirm_delete.html', {
        'object': appt,
        'type': 'Appointment'
    })


@role_required("Admin", "Receptionist", "Doctor", "Patient")
@require_POST
def appointment_update_status(request, pk):

    role = get_user_role(request.user)

    queryset = Appointment.objects.all()

    if role == 'Doctor':

        queryset = queryset.filter(
            doctor__user=request.user
        )

    elif role == 'Patient':

        queryset = queryset.filter(
            patient__user=request.user
        )

    appointment = get_object_or_404(queryset, pk=pk)

    new_status = request.POST.get('status')

    if role in ('Patient', 'Receptionist'):

        if new_status != 'Cancelled':
            raise PermissionDenied

    if new_status not in ['Completed', 'Cancelled', 'No Show']:

        messages.error(request, "Invalid appointment status.")

        return redirect('appointment_list')

    updated = queryset.filter(
        pk=appointment.pk,
        status='Scheduled'
    ).update(status=new_status)

    if not updated:

        messages.error(
            request,
            "Only scheduled appointments can be updated."
        )

    else:

        messages.success(
            request,
            f"Appointment marked as {new_status} successfully!"
        )

    return redirect('appointment_list')


# ==========================================
# BILLING MANAGEMENT
# ==========================================

@role_required("Admin", "Receptionist", "Patient")
def bill_list(request):
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    role = get_user_role(request.user)
    bills = Bill.objects.select_related('patient', 'appointment')
    if role == 'Patient':
        bills = bills.filter(patient__user=request.user)
    if q:
        bills = bills.filter(Q(patient__name__icontains=q) |
                             Q(patient__patient_id__icontains=q) |
                             Q(bill_number__icontains=q))
    if status in ('Pending', 'Partial', 'Paid'):
        bills = bills.filter(payment_status=status)
    else:
        status = ''
    totals = bills.aggregate(total=Sum('total_amount'), paid=Sum('paid_amount'))
    total = totals['total'] or 0
    paid = totals['paid'] or 0
    return render(request, 'hms/bill_list.html', {
        'bills': bills, 'q': q, 'status': status, 'role': role,
        'total_bills': bills.count(), 'total_amount': total,
        'paid_amount': paid, 'pending_amount': total - paid,
    })


@role_required("Admin", "Receptionist")
def bill_add(request):
    form = BillForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                bill = form.save()
            messages.success(request, 'Bill created successfully!')
            return redirect('bill_detail', pk=bill.pk)
        except (ValidationError, IntegrityError, OperationalError):
            form.add_error(None, 'Unable to save bill. Check the details and try again.')
    return render(request, 'hms/bill_form.html', {'form': form, 'title': 'Create Bill'})


@role_required("Admin", "Receptionist")
def bill_edit(request, pk):
    if request.method == 'POST':
        try:
            with transaction.atomic():
                bill = get_object_or_404(Bill.objects.select_for_update(), pk=pk)
                form = BillForm(request.POST, instance=bill)
                if form.is_valid():
                    form.save()
                    messages.success(request, 'Bill updated successfully!')
                    return redirect('bill_detail', pk=pk)
        except (ValidationError, IntegrityError, OperationalError):
            bill = get_object_or_404(Bill, pk=pk)
            form = BillForm(request.POST, instance=bill)
            form.is_valid()
            form.add_error(None, 'Unable to update bill. Please try again.')
    else:
        bill = get_object_or_404(Bill, pk=pk)
        form = BillForm(instance=bill)
    return render(request, 'hms/bill_form.html', {
        'form': form, 'title': 'Edit Bill', 'bill': bill,
    })


@role_required("Admin", "Receptionist", "Patient")
@never_cache
def bill_detail(request, pk):
    role = get_user_role(request.user)
    bills = Bill.objects.select_related('patient', 'appointment')
    if role == 'Patient':
        bills = bills.filter(patient__user=request.user)
    bill = get_object_or_404(bills, pk=pk)
    payments = bill.payments.select_related('received_by')
    recorded = payments.aggregate(total=Sum('amount'))['total'] or 0
    return render(request, 'hms/bill_detail.html', {
        'bill': bill, 'payments': payments, 'role': role,
        'recorded_amount': recorded, 'legacy_paid_amount': bill.paid_amount - recorded,
        'balance': bill.balance_amount(),
    })


@role_required("Admin")
def bill_delete(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                bill = get_object_or_404(Bill.objects.select_for_update(), pk=pk)
                if bill.paid_amount > 0 or bill.payments.exists():
                    messages.error(request, 'Bills with payments cannot be deleted.')
                    return redirect('bill_detail', pk=pk)
                bill.delete()
        except (ProtectedError, IntegrityError, OperationalError):
            messages.error(request, 'Unable to delete this bill.')
            return redirect('bill_detail', pk=pk)
        messages.success(request, 'Bill deleted successfully.')
        return redirect('bill_list')
    return render(request, 'hms/confirm_delete.html', {'object': bill, 'type': 'Bill'})


@role_required("Admin", "Receptionist")
@never_cache
def payment_add(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                bill = get_object_or_404(Bill.objects.select_for_update(), pk=pk)
                form = PaymentForm(request.POST, bill=bill)
                if form.is_valid():
                    payment = form.save(commit=False)
                    payment.bill = bill
                    payment.received_by = request.user
                    bill.paid_amount += payment.amount
                    bill.payment_method = payment.payment_method
                    bill.save(update_fields=['paid_amount', 'payment_method'])
                    payment.save()
                    messages.success(request, 'Payment recorded successfully!')
                    return redirect('bill_detail', pk=pk)
        except (ValidationError, IntegrityError, OperationalError):
            bill = get_object_or_404(Bill, pk=pk)
            form = PaymentForm(request.POST, bill=bill)
            form.is_valid()
            form.add_error(None, 'Payment was not saved. Check the balance and try again.')
    else:
        if bill.balance_amount() <= 0:
            messages.info(request, 'This bill has no pending balance.')
            return redirect('bill_detail', pk=pk)
        form = PaymentForm(bill=bill)
    return render(request, 'hms/payment_form.html', {
        'form': form, 'bill': bill, 'balance': bill.balance_amount(),
        'title': 'Record Payment',
    })


@role_required("Admin", "Receptionist", "Patient")
@never_cache
def payment_receipt(request, pk):
    role = get_user_role(request.user)
    payments = Payment.objects.select_related('bill__patient', 'received_by')
    if role == 'Patient':
        payments = payments.filter(bill__patient__user=request.user)
    payment = get_object_or_404(payments, pk=pk)
    return render(request, 'hms/payment_receipt.html', {
        'payment': payment, 'bill': payment.bill,
        'patient': payment.bill.patient, 'role': role,
    })


# ==========================================
# DOCTOR DASHBOARD
# ==========================================

@role_required("Doctor")
def doctor_dashboard(request):

    doctor = Doctor.objects.filter(
        user=request.user
    ).first()

    appointments = Appointment.objects.filter(
        doctor__user=request.user
    ).select_related('patient', 'doctor')

    context = {

        'doctor': doctor,

        'appointments': appointments,

        'total_appointments': appointments.count(),

        'today_appointments': appointments.filter(
            appointment_date=timezone.localdate()
        ).count()

    }

    return render(
        request,
        'hms/doctor_dashboard.html',
        context
    )


# ==========================================
# RECEPTIONIST DASHBOARD
# ==========================================

@role_required("Receptionist")
def receptionist_dashboard(request):

    context = {

        'total_patients': Patient.objects.count(),

        'total_doctors': Doctor.objects.count(),

        'today_appointments': Appointment.objects.filter(
            appointment_date=timezone.localdate()
        ).count(),

        'pending_bills': Bill.objects.filter(
            payment_status__in=['Pending', 'Partial']
        ).count()

    }

    return render(
        request,
        'hms/receptionist_dashboard.html',
        context
    )


# ==========================================
# PATIENT DASHBOARD
# ==========================================

@role_required("Patient")
def patient_dashboard(request):

    patient = Patient.objects.filter(
        user=request.user
    ).first()

    appointments = Appointment.objects.filter(
        patient__user=request.user
    ).select_related('doctor')

    bills = Bill.objects.filter(
        patient__user=request.user
    )

    context = {

        'patient': patient,

        'appointments': appointments,

        'bills': bills,

        'total_appointments': appointments.count(),

        'total_bills': bills.count()

    }

    return render(
        request,
        'hms/patient_dashboard.html',
        context
    )


# ==========================================
# RECEPTIONIST MANAGEMENT
# ==========================================

@role_required("Admin")
def receptionist_list(request):

    q = request.GET.get('q', '').strip()

    receptionists = Receptionist.objects.all()

    if q:

        receptionists = receptionists.filter(
            Q(name__icontains=q) |
            Q(email__icontains=q) |
            Q(phone__icontains=q)
        )

    context = {

        'receptionists': receptionists,

        'q': q,

        'total_receptionists': Receptionist.objects.count(),

        'active_receptionists': Receptionist.objects.filter(
            active=True
        ).count(),

        'inactive_receptionists': Receptionist.objects.filter(
            active=False
        ).count()

    }

    return render(
        request,
        'hms/receptionist_list.html',
        context
    )


@role_required("Admin")
def receptionist_add(request):

    form = ReceptionistForm(
        request.POST if request.method == 'POST' else None
    )

    if request.method == 'POST' and form.is_valid():

        form.save()

        messages.success(
            request,
            "Receptionist added successfully!"
        )

        return redirect('receptionist_list')

    return render(request, 'hms/receptionist_form.html', {
        'form': form,
        'title': 'Add Receptionist'
    })


@role_required("Admin")
def receptionist_edit(request, pk):

    receptionist = get_object_or_404(
        Receptionist,
        pk=pk
    )

    form = ReceptionistForm(
        request.POST if request.method == 'POST' else None,
        instance=receptionist
    )

    if request.method == 'POST' and form.is_valid():

        with transaction.atomic():

            receptionist = form.save()

            if receptionist.user:

                receptionist.user.is_active = receptionist.active

                receptionist.user.save(
                    update_fields=['is_active']
                )

        messages.success(
            request,
            "Receptionist updated successfully!"
        )

        return redirect('receptionist_list')

    return render(request, 'hms/receptionist_form.html', {
        'form': form,
        'title': 'Edit Receptionist',
        'receptionist': receptionist
    })


@role_required("Admin")
@require_POST
def receptionist_delete(request, pk):

    receptionist = get_object_or_404(
        Receptionist,
        pk=pk
    )

    if receptionist.user_id:

        messages.error(
            request,
            "This receptionist has a linked login account. "
            "Deactivate the receptionist instead."
        )

        return redirect('receptionist_list')

    receptionist.delete()

    messages.success(
        request,
        "Receptionist deleted successfully!"
    )

    return redirect('receptionist_list')


# ==========================================
# STAFF ACCOUNT MANAGEMENT
# ==========================================

@role_required("Admin")
def staff_account_create(request):

    if request.method == 'POST':

        form = StaffAccountForm(request.POST)

        if form.is_valid():

            role = form.cleaned_data['role']
            username = form.cleaned_data['username']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']

            try:

                with transaction.atomic():

                    if role == 'Doctor':

                        employee = Doctor.objects.select_for_update().get(
                            pk=form.cleaned_data['doctor'].pk
                        )

                    elif role == 'Receptionist':

                        employee = Receptionist.objects.select_for_update().get(
                            pk=form.cleaned_data['receptionist'].pk
                        )

                        if not employee.active:

                            raise ValidationError(
                                "Receptionist is inactive."
                            )

                    else:

                        raise ValidationError("Invalid staff role.")

                    if employee.user_id:

                        raise ValidationError(
                            "This employee already has a login account."
                        )

                    if employee.email.lower() != email.lower():

                        raise ValidationError(
                            "Email must match the employee record."
                        )

                    if User.objects.filter(
                        username__iexact=username
                    ).exists():

                        raise ValidationError(
                            "Username already exists."
                        )

                    if User.objects.filter(
                        email__iexact=email
                    ).exists():

                        raise ValidationError(
                            "Email already exists."
                        )

                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                        is_staff=False,
                        is_superuser=False
                    )

                    UserProfile.objects.update_or_create(
                        user=user,
                        defaults={'role': role}
                    )

                    employee.user = user

                    employee.save(update_fields=['user'])

                messages.success(
                    request,
                    f"{role} login account created successfully!"
                )

                if role == 'Doctor':
                    return redirect('doctor_list')

                return redirect('receptionist_list')

            except ValidationError as error:

                form.add_error(None, error)

            except (Doctor.DoesNotExist, Receptionist.DoesNotExist):

                form.add_error(
                    None,
                    "Employee record no longer exists."
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Unable to create account. Please check the details."
                )

    else:

        form = StaffAccountForm()

    return render(request, 'hms/staff_account_form.html', {
        'form': form
    })


# ==========================================
# PATIENT ACCOUNT LINKING
# ==========================================

@role_required("Admin", "Receptionist")
def patient_link_account(request):

    if request.method == 'POST':

        form = PatientLinkAccountForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    patient = Patient.objects.select_for_update().get(
                        pk=form.cleaned_data['patient'].pk
                    )

                    user = User.objects.select_for_update().get(
                        pk=form.cleaned_data['user'].pk,
                        profile__role='Patient',
                        is_active=True,
                        is_superuser=False,
                        is_staff=False
                    )

                    if patient.user_id:

                        form.add_error(
                            'patient',
                            "This patient already has a linked account."
                        )

                    elif (
                        Patient.objects.filter(user=user).exists()
                        or Doctor.objects.filter(user=user).exists()
                        or Receptionist.objects.filter(user=user).exists()
                    ):

                        form.add_error(
                            'user',
                            "This account is already linked."
                        )

                    else:

                        updated = Patient.objects.filter(
                            pk=patient.pk,
                            user__isnull=True
                        ).update(user=user)

                        if updated:

                            messages.success(
                                request,
                                "Patient account linked successfully!"
                            )

                            return redirect('patient_list')

                        form.add_error(
                            'patient',
                            "Patient account is already linked."
                        )

            except (Patient.DoesNotExist, User.DoesNotExist):

                form.add_error(
                    None,
                    "Selected patient or account is no longer available."
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Unable to link account. Please try again."
                )

    else:

        form = PatientLinkAccountForm()

    return render(request, 'hms/patient_link_account.html', {
        'form': form
    })


# ==========================================
# PATIENT SELF APPOINTMENT BOOKING
# ==========================================

@role_required("Patient")
def patient_book_appointment(request):

    patient = Patient.objects.filter(
        user=request.user
    ).first()

    if not patient:

        messages.error(
            request,
            "Please contact reception to link your patient profile."
        )

        return redirect('patient_dashboard')

    if request.method == 'POST':

        form = PatientAppointmentForm(
            request.POST,
            patient=patient
        )

        if form.is_valid():

            appointment = form.save(commit=False)

            appointment.patient = patient
            appointment.status = 'Scheduled'

            appointment.save()

            messages.success(
                request,
                "Appointment booked successfully!"
            )

            return redirect('appointment_list')

    else:

        form = PatientAppointmentForm(
            patient=patient
        )

    return render(request, 'hms/patient_book_appointment.html', {
        'form': form,
        'patient': patient
    })


# ==========================================
# DOCTOR AVAILABILITY MANAGEMENT
# ==========================================

@role_required("Doctor")
@require_POST
def doctor_update_availability(request):

    doctor = get_object_or_404(
        Doctor,
        user=request.user
    )

    availability = request.POST.get('available')

    if availability not in ['true', 'false']:

        messages.error(
            request,
            "Invalid availability status."
        )

        return redirect('doctor_dashboard')

    doctor.available = availability == 'true'

    doctor.save(update_fields=['available'])

    if doctor.available:

        messages.success(
            request,
            "You are now available for appointments."
        )

    else:

        messages.success(
            request,
            "You are now unavailable for new appointments."
        )

    return redirect('doctor_dashboard')


# ==========================================
# DOCTOR MY PATIENTS
# ==========================================

@role_required("Doctor")
def doctor_patients(request):

    doctor = get_object_or_404(
        Doctor,
        user=request.user
    )

    q = request.GET.get('q', '').strip()

    appointments = Appointment.objects.filter(
        doctor=doctor,
        status__in=['Scheduled', 'Completed']
    )

    patients = Patient.objects.filter(
        pk__in=appointments.values('patient_id')
    )

    if q:

        patients = patients.filter(
            Q(name__icontains=q) |
            Q(patient_id__icontains=q)
        )

    patients = patients.order_by('name')

    context = {

        'doctor': doctor,

        'patients': patients,

        'q': q,

        'total_patients': patients.count()

    }

    return render(
        request,
        'hms/doctor_patients.html',
        context
    )


# ==========================================
# DOCTOR PATIENT DETAILS (NEW)
# ==========================================

@role_required("Doctor")
def doctor_patient_detail(request, pk):

    doctor = get_object_or_404(
        Doctor,
        user=request.user
    )

    appointments = Appointment.objects.filter(
        doctor=doctor,
        patient_id=pk
    ).order_by(
        '-appointment_date',
        '-appointment_time'
    )

    # Check patient permission

    if not appointments.filter(
        status__in=['Scheduled', 'Completed']
    ).exists():

        raise PermissionDenied

    patient = get_object_or_404(
        Patient,
        pk=pk
    )

    context = {

        'patient': patient,

        'doctor': doctor,

        'appointments': appointments,

        'total_appointments': appointments.count()

    }

    return render(
        request,
        'hms/doctor_patient_detail.html',
        context
    )
    
    
    # ==========================================
# ADD CONSULTATION
# ==========================================

@role_required("Doctor")
def consultation_add(request, pk):

    appointment = get_object_or_404(
        Appointment,
        pk=pk,
        doctor__user=request.user,
        status__in=['Scheduled', 'Completed']
    )

    existing = Consultation.objects.filter(
        appointment=appointment
    ).first()

    if existing:

        messages.info(
            request,
            "Consultation already exists."
        )

        return redirect(
            'consultation_edit',
            pk=existing.pk
        )

    if request.method == 'POST':

        form = ConsultationForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    appointment = get_object_or_404(
                        Appointment.objects.select_for_update(),
                        pk=pk,
                        doctor__user=request.user,
                        status__in=['Scheduled', 'Completed']
                    )

                    consultation = form.save(commit=False)

                    consultation.appointment = appointment

                    consultation.save()

                    appointment.status = 'Completed'

                    appointment.save(
                        update_fields=['status']
                    )

                messages.success(
                    request,
                    "Consultation saved successfully!"
                )

                return redirect(
                    'doctor_patient_detail',
                    pk=appointment.patient_id
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "A consultation already exists for this appointment."
                )

    else:

        form = ConsultationForm()

    context = {

        'form': form,

        'appointment': appointment,

        'patient': appointment.patient,

        'doctor': appointment.doctor,

        'title': 'Add Consultation'

    }

    return render(
        request,
        'hms/consultation_form.html',
        context
    )


# ==========================================
# EDIT CONSULTATION
# ==========================================

@role_required("Doctor")
def consultation_edit(request, pk):

    consultation = get_object_or_404(
        Consultation,
        pk=pk,
        appointment__doctor__user=request.user
    )

    appointment = consultation.appointment

    if request.method == 'POST':

        form = ConsultationForm(
            request.POST,
            instance=consultation
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Consultation updated successfully!"
            )

            return redirect(
                'doctor_patient_detail',
                pk=appointment.patient_id
            )

    else:

        form = ConsultationForm(
            instance=consultation
        )

    context = {

        'form': form,

        'consultation': consultation,

        'appointment': appointment,

        'patient': appointment.patient,

        'doctor': appointment.doctor,

        'title': 'Edit Consultation'

    }

    return render(
        request,
        'hms/consultation_form.html',
        context
    )


# ==========================================
# CONSULTATION HISTORY
# ==========================================

@role_required("Doctor")
def consultation_list(request):

    q = request.GET.get('q', '').strip()

    consultations = Consultation.objects.filter(
        appointment__doctor__user=request.user
    ).select_related(
        'appointment__patient',
        'appointment__doctor'
    )

    if q:

        consultations = consultations.filter(

            Q(appointment__patient__name__icontains=q) |

            Q(appointment__patient__patient_id__icontains=q) |

            Q(diagnosis__icontains=q)

        )

    context = {

        'consultations': consultations,

        'total_consultations': consultations.count(),

        'q': q

    }

    return render(
        request,
        'hms/consultation_list.html',
        context
    )


# ==========================================
# CONSULTATION DETAILS
# ==========================================

@role_required("Doctor")
def consultation_detail(request, pk):

    consultation = get_object_or_404(
        Consultation.objects.select_related(
            'appointment__patient',
            'appointment__doctor'
        ),
        pk=pk,
        appointment__doctor__user=request.user
    )

    return render(
        request,
        'hms/consultation_detail.html',
        {
            'consultation': consultation,
            'patient': consultation.patient,
            'doctor': consultation.doctor
        }
    )
    
    
    
    



# ==========================================
# CREATE PRESCRIPTION
# ==========================================

@role_required("Doctor")
def prescription_add(request, pk):

    consultation = get_object_or_404(
        Consultation,
        pk=pk,
        appointment__doctor__user=request.user,
        appointment__status='Completed'
    )

    existing = Prescription.objects.filter(
        consultation=consultation
    ).first()

    if existing:

        messages.info(
            request,
            "Prescription already exists."
        )

        return redirect(
            'prescription_edit',
            pk=existing.pk
        )

    prescription = Prescription(
        consultation=consultation
    )

    if request.method == 'POST':

        form = PrescriptionForm(
            request.POST,
            instance=prescription
        )

        formset = PrescriptionMedicineFormSet(
            request.POST,
            instance=prescription,
            prefix='medicines'
        )

        if form.is_valid() and formset.is_valid():

            try:

                with transaction.atomic():

                    prescription = form.save()

                    formset.instance = prescription

                    formset.save()

                messages.success(
                    request,
                    "Prescription created successfully!"
                )

                return redirect(
                    'prescription_detail',
                    pk=prescription.pk
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Unable to save prescription. Please try again."
                )

    else:

        form = PrescriptionForm(
            instance=prescription
        )

        formset = PrescriptionMedicineFormSet(
            instance=prescription,
            prefix='medicines'
        )

    context = {

        'form': form,

        'formset': formset,

        'consultation': consultation,

        'patient': consultation.patient,

        'doctor': consultation.doctor,

        'title': 'Create Prescription'

    }

    return render(
        request,
        'hms/prescription_form.html',
        context
    )


# ==========================================
# EDIT PRESCRIPTION
# ==========================================

@role_required("Doctor")
def prescription_edit(request, pk):

    prescription = get_object_or_404(
        Prescription,
        pk=pk,
        consultation__appointment__doctor__user=request.user
    )

    if request.method == 'POST':

        form = PrescriptionForm(
            request.POST,
            instance=prescription
        )

        formset = PrescriptionMedicineFormSet(
            request.POST,
            instance=prescription,
            prefix='medicines'
        )

        if form.is_valid() and formset.is_valid():

            with transaction.atomic():

                prescription = form.save()

                formset.instance = prescription

                formset.save()

            messages.success(
                request,
                "Prescription updated successfully!"
            )

            return redirect(
                'prescription_detail',
                pk=prescription.pk
            )

    else:

        form = PrescriptionForm(
            instance=prescription
        )

        formset = PrescriptionMedicineFormSet(
            instance=prescription,
            prefix='medicines'
        )

    context = {

        'form': form,

        'formset': formset,

        'prescription': prescription,

        'consultation': prescription.consultation,

        'patient': prescription.patient,

        'doctor': prescription.doctor,

        'title': 'Edit Prescription'

    }

    return render(
        request,
        'hms/prescription_form.html',
        context
    )


# ==========================================
# PRESCRIPTION LIST
# ==========================================

@role_required("Doctor", "Patient")
def prescription_list(request):

    role = get_user_role(request.user)

    q = request.GET.get('q', '').strip()

    prescriptions = Prescription.objects.select_related(
        'consultation__appointment__patient',
        'consultation__appointment__doctor'
    ).prefetch_related(
        'medicines'
    )

    if role == 'Doctor':

        prescriptions = prescriptions.filter(
            consultation__appointment__doctor__user=request.user
        )

    elif role == 'Patient':

        prescriptions = prescriptions.filter(
            consultation__appointment__patient__user=request.user
        )

    if q:

        prescriptions = prescriptions.filter(

            Q(
                consultation__appointment__patient__name__icontains=q
            ) |

            Q(
                consultation__appointment__patient__patient_id__icontains=q
            ) |

            Q(
                consultation__appointment__doctor__name__icontains=q
            ) |

            Q(
                medicines__medicine_name__icontains=q
            )

        ).distinct()

    context = {

        'prescriptions': prescriptions,

        'total_prescriptions': prescriptions.count(),

        'q': q,

        'role': role

    }

    return render(
        request,
        'hms/prescription_list.html',
        context
    )


# ==========================================
# PRESCRIPTION DETAILS
# ==========================================

@role_required("Doctor", "Patient")
def prescription_detail(request, pk):

    role = get_user_role(request.user)

    prescriptions = Prescription.objects.select_related(
        'consultation__appointment__patient',
        'consultation__appointment__doctor'
    ).prefetch_related(
        'medicines'
    )

    if role == 'Doctor':

        prescriptions = prescriptions.filter(
            consultation__appointment__doctor__user=request.user
        )

    elif role == 'Patient':

        prescriptions = prescriptions.filter(
            consultation__appointment__patient__user=request.user
        )

    prescription = get_object_or_404(
        prescriptions,
        pk=pk
    )

    context = {

        'prescription': prescription,

        'patient': prescription.patient,

        'doctor': prescription.doctor,

        'consultation': prescription.consultation,

        'medicines': prescription.medicines.all(),

        'role': role

    }

    return render(
        request,
        'hms/prescription_detail.html',
        context
    )

# ==========================================
# PRESCRIPTION PDF DOWNLOAD
# ==========================================

@role_required("Doctor", "Patient")
@never_cache
def prescription_pdf(request, pk):
    role = get_user_role(request.user)
    queryset = Prescription.objects.select_related(
        'consultation__appointment__patient',
        'consultation__appointment__doctor'
    ).prefetch_related('medicines')
    if role == 'Doctor':
        queryset = queryset.filter(consultation__appointment__doctor__user=request.user)
    elif role == 'Patient':
        queryset = queryset.filter(consultation__appointment__patient__user=request.user)
    else:
        raise PermissionDenied
    prescription = get_object_or_404(queryset, pk=pk)
    patient = prescription.patient
    doctor = prescription.doctor
    consultation = prescription.consultation
    buffer = BytesIO()
    pdf = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=35,
                            rightMargin=35, topMargin=35, bottomMargin=35)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='HospitalTitle', fontSize=24, leading=30,
                             alignment=1, textColor=colors.HexColor('#2563eb')))
    styles.add(ParagraphStyle(name='SectionTitle', fontSize=13, leading=18,
                             textColor=colors.HexColor('#1d4ed8'),
                             spaceBefore=12, spaceAfter=8))
    styles.add(ParagraphStyle(name='TableHeader', fontSize=9, leading=12,
                             textColor=colors.white, fontName='Helvetica-Bold'))
    elements = []

    def cell(value, style='Normal'):
        return Paragraph(escape(str(value)).replace('\n', '<br/>'), styles[style])

    def section(title):
        elements.append(cell(title, 'SectionTitle'))

    def table(rows, widths, header=False):
        data = [[cell(v, 'TableHeader' if header and i == 0 else 'Normal')
                 for v in row] for i, row in enumerate(rows)]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0, splitInRow=1)
        commands = [
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]
        if header:
            commands.append(('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2563eb')))
        else:
            commands.append(('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#eff6ff')))
        t.setStyle(TableStyle(commands))
        elements.append(t)

    elements.append(cell('MediCare Hospital', 'HospitalTitle'))
    elements.append(cell('Smart Hospital Management System', 'Heading2'))
    elements.append(cell('MEDICAL PRESCRIPTION', 'Heading2'))
    elements.append(Spacer(1, 12))
    table([
        ['Prescription Number', prescription.prescription_number],
        ['Prescription Date', timezone.localtime(prescription.created_at).strftime('%d %B %Y')],
    ], [160, 350])
    section('Patient Information')
    table([
        ['Patient ID', patient.patient_id], ['Patient Name', patient.name],
        ['Age', f'{patient.age} Years'], ['Gender', patient.get_gender_display()],
        ['Blood Group', patient.blood_group or 'N/A'],
        ['Allergies', patient.allergies or 'Not recorded'],
    ], [160, 350])
    section('Doctor Information')
    table([
        ['Doctor', f'Dr. {doctor.name}'],
        ['Specialization', doctor.get_specialization_display()],
        ['Qualification', doctor.qualification or 'N/A'],
    ], [160, 350])
    section('Diagnosis')
    elements.append(cell(consultation.diagnosis))
    section('Prescribed Medicines')
    rows = [['No.', 'Medicine', 'Dosage', 'Frequency', 'Duration', 'Instructions']]
    for index, medicine in enumerate(prescription.medicines.all(), 1):
        rows.append([index, medicine.medicine_name, medicine.dosage,
                     medicine.frequency, medicine.duration, medicine.instructions or '-'])
    table(rows, [30, 105, 75, 80, 70, 150], header=True)
    section('General Instructions')
    elements.append(cell(prescription.instructions or 'No additional instructions.'))
    section('Follow-up Date')
    elements.append(cell(consultation.follow_up_date.strftime('%d %B %Y')
                         if consultation.follow_up_date else 'No follow-up scheduled.'))
    elements.append(Spacer(1, 24))
    elements.append(cell(f'Dr. {doctor.name}', 'Heading3'))
    elements.append(cell(doctor.qualification))
    elements.append(Spacer(1, 12))
    elements.append(cell('Electronically generated record - MediCare 3D'))
    pdf.build(elements)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True,
                        filename=f'{prescription.prescription_number}.pdf',
                        content_type='application/pdf')

# ==========================================
# BILLING PDF DOWNLOAD
# ==========================================

from io import BytesIO
from xml.sax.saxutils import escape
from django.http import FileResponse
from django.views.decorators.cache import never_cache

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)


# ==========================================
# COMMON PDF GENERATOR
# ==========================================

def generate_billing_pdf(title, number, sections, filename):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    styles['Title'].textColor = colors.HexColor('#1d4ed8')
    styles['Heading2'].textColor = colors.HexColor('#1e40af')

    elements = []

    def safe_text(value):
        return escape(str(value if value is not None else '-')).replace(
            '\n', '<br/>'
        )

    elements.append(
        Paragraph("MediCare 3D", styles['Title'])
    )

    elements.append(
        Paragraph(
            "Smart Hospital Management System",
            styles['Normal']
        )
    )

    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(safe_text(title), styles['Heading1'])
    )

    elements.append(
        Paragraph(
            "Document Number: " + safe_text(number),
            styles['Normal']
        )
    )

    elements.append(Spacer(1, 20))

    for heading, rows in sections:

        elements.append(
            Paragraph(safe_text(heading), styles['Heading2'])
        )

        elements.append(Spacer(1, 8))

        table_data = [
            [
                Paragraph(safe_text(label), styles['Normal']),
                Paragraph(safe_text(value), styles['Normal'])
            ]
            for label, value in rows
        ]

        table = Table(
            table_data,
            colWidths=[doc.width * 0.42, doc.width * 0.58],
            splitByRow=1,
            splitInRow=1
        )

        table.setStyle(TableStyle([

            ('BACKGROUND', (0, 0), (0, -1),
             colors.HexColor('#dbeafe')),

            ('ROWBACKGROUNDS', (1, 0), (1, -1), [
                colors.white,
                colors.HexColor('#f8fafc')
            ]),

            ('GRID', (0, 0), (-1, -1), 0.5,
             colors.HexColor('#cbd5e1')),

            ('VALIGN', (0, 0), (-1, -1), 'TOP'),

            ('LEFTPADDING', (0, 0), (-1, -1), 12),

            ('RIGHTPADDING', (0, 0), (-1, -1), 12),

            ('TOPPADDING', (0, 0), (-1, -1), 10),

            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),

        ]))

        elements.append(table)

        elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "Thank you for choosing MediCare 3D.",
            styles['Normal']
        )
    )

    elements.append(Spacer(1, 8))

    elements.append(
        Paragraph(
            "This is a computer-generated document.",
            styles['Italic']
        )
    )

    def page_footer(canvas, document):

        canvas.saveState()

        canvas.setStrokeColor(
            colors.HexColor('#cbd5e1')
        )

        canvas.line(40, 30, A4[0] - 40, 30)

        canvas.setFont('Helvetica', 8)

        canvas.drawString(40, 18, "MediCare 3D")

        canvas.drawRightString(
            A4[0] - 40,
            18,
            f"Page {document.page}"
        )

        canvas.restoreState()

    doc.build(
        elements,
        onFirstPage=page_footer,
        onLaterPages=page_footer
    )

    buffer.seek(0)

    return FileResponse(
        buffer,
        as_attachment=True,
        filename=filename,
        content_type='application/pdf'
    )


# ==========================================
# CURRENCY FORMAT
# ==========================================

def billing_currency(amount):

    return f"INR {amount:,.2f}"


# ==========================================
# DOWNLOAD INVOICE PDF
# ==========================================

@role_required("Admin", "Receptionist", "Patient")
@never_cache
def bill_pdf(request, pk):

    role = get_user_role(request.user)

    bills = Bill.objects.select_related(
        'patient',
        'appointment__doctor'
    )

    if role == 'Patient':

        bills = bills.filter(
            patient__user=request.user
        )

    bill = get_object_or_404(bills, pk=pk)

    patient = bill.patient

    subtotal = (
        bill.consultation_fee +
        bill.medicine_charges +
        bill.lab_charges +
        bill.other_charges
    )

    patient_rows = [

        ('Patient Name', patient.name),

        ('Patient ID', patient.patient_id),

        ('Phone', patient.phone),

        ('Address', patient.address),

        ('Invoice Date',
         bill.bill_date.strftime('%d %b %Y')),

    ]

    if bill.appointment:

        patient_rows.append((
            'Doctor',
            f"Dr. {bill.appointment.doctor.name}"
        ))

        patient_rows.append((
            'Appointment Date',
            bill.appointment.appointment_date.strftime(
                '%d %b %Y'
            )
        ))

    sections = [

        (
            'Patient Information',
            patient_rows
        ),

        (
            'Hospital Charges',
            [

                (
                    'Consultation Fee',
                    billing_currency(bill.consultation_fee)
                ),

                (
                    'Medicine Charges',
                    billing_currency(bill.medicine_charges)
                ),

                (
                    'Lab Charges',
                    billing_currency(bill.lab_charges)
                ),

                (
                    'Other Charges',
                    billing_currency(bill.other_charges)
                ),

                (
                    'Subtotal',
                    billing_currency(subtotal)
                ),

                (
                    'Discount',
                    billing_currency(bill.discount)
                ),

            ]
        ),

        (
            'Payment Summary',
            [

                (
                    'Total Bill Amount',
                    billing_currency(bill.total_amount)
                ),

                (
                    'Paid Amount',
                    billing_currency(bill.paid_amount)
                ),

                (
                    'Pending Balance',
                    billing_currency(bill.balance_amount())
                ),

                (
                    'Payment Status',
                    bill.payment_status
                ),

            ]
        ),

    ]

    if bill.notes:

        sections.append((
            'Additional Notes',
            [('Notes', bill.notes)]
        ))

    return generate_billing_pdf(

        title='Hospital Invoice',

        number=bill.bill_number,

        sections=sections,

        filename=f"Invoice_{bill.pk}.pdf"

    )


# ==========================================
# DOWNLOAD PAYMENT RECEIPT PDF
# ==========================================

@role_required("Admin", "Receptionist", "Patient")
@never_cache
def payment_receipt_pdf(request, pk):

    role = get_user_role(request.user)

    payments = Payment.objects.select_related(

        'bill__patient',

        'received_by'

    )

    if role == 'Patient':

        payments = payments.filter(
            bill__patient__user=request.user
        )

    payment = get_object_or_404(payments, pk=pk)

    bill = payment.bill

    patient = bill.patient

    receipt_number = f"PAY{payment.pk:05d}"

    received_by = 'Not Available'

    if payment.received_by:

        received_by = (
            payment.received_by.get_full_name()
            or payment.received_by.username
        )

    payment_date = payment.payment_date

    if timezone.is_aware(payment_date):

        payment_date = timezone.localtime(payment_date)

    sections = [

        (
            'Patient Information',
            [

                ('Patient Name', patient.name),

                ('Patient ID', patient.patient_id),

                ('Phone', patient.phone),

                ('Invoice Number', bill.bill_number),

            ]
        ),

        (
            'Transaction Details',
            [

                ('Receipt Number', receipt_number),

                (
                    'Payment Date',
                    payment_date.strftime('%d %b %Y')
                ),

                (
                    'Payment Time',
                    payment_date.strftime('%I:%M %p')
                ),

                (
                    'Payment Received',
                    billing_currency(payment.amount)
                ),

                (
                    'Payment Method',
                    payment.payment_method
                ),

                (
                    'Transaction Reference',
                    payment.reference_number or 'Not Provided'
                ),

                ('Received By', received_by),

            ]
        ),

        (
            'Current Bill Summary',
            [

                (
                    'Total Bill Amount',
                    billing_currency(bill.total_amount)
                ),

                (
                    'Total Paid Amount',
                    billing_currency(bill.paid_amount)
                ),

                (
                    'Current Pending Balance',
                    billing_currency(bill.balance_amount())
                ),

                (
                    'Current Payment Status',
                    bill.payment_status
                ),

                (
                    'Balance Information',
                    'Includes any subsequent payments.'
                ),

            ]
        ),

    ]

    if payment.notes:

        sections.append((
            'Payment Notes',
            [('Notes', payment.notes)]
        ))

    return generate_billing_pdf(

        title='Payment Receipt',

        number=receipt_number,

        sections=sections,

        filename=f"Receipt_{receipt_number}.pdf"

    )


# ==========================================
# ADVANCED BILLING DASHBOARD
# ==========================================

@role_required("Admin", "Receptionist")
@never_cache
def billing_dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    bills = Bill.objects.all()
    payments = Payment.objects.all()
    zero = Decimal('0.00')
    total_bills = bills.count()
    paid_bills = bills.filter(payment_status='Paid').count()
    pending_bills = bills.filter(payment_status='Pending').count()
    partial_bills = bills.filter(payment_status='Partial').count()
    total_billed = bills.aggregate(total=Sum('total_amount'))['total'] or zero
    total_revenue = bills.aggregate(total=Sum('paid_amount'))['total'] or zero
    pending_balance = total_billed - total_revenue
    today_collection = payments.filter(payment_date__date=today).aggregate(total=Sum('amount'))['total'] or zero
    monthly_revenue = payments.filter(payment_date__date__range=(month_start, today)).aggregate(total=Sum('amount'))['total'] or zero
    method_data = list(payments.order_by().values('payment_method').annotate(total=Sum('amount'), count=Count('id')).order_by('-total'))
    months = []
    current_month = month_start
    for i in range(6):
        months.append(current_month)
        current_month = (current_month - timedelta(days=1)).replace(day=1)
    months.reverse()
    monthly_data = payments.filter(payment_date__date__range=(months[0], today)).order_by().annotate(month=TruncMonth('payment_date')).values('month').annotate(total=Sum('amount')).order_by('month')
    revenue_map = {item['month'].strftime('%Y-%m'): float(item['total']) for item in monthly_data}
    recorded_revenue = payments.aggregate(total=Sum('amount'))['total'] or zero
    context = {
        'today': today,
        'total_bills': total_bills,
        'paid_bills': paid_bills,
        'pending_bills': pending_bills,
        'partial_bills': partial_bills,
        'total_billed': total_billed,
        'total_revenue': total_revenue,
        'pending_balance': pending_balance,
        'today_collection': today_collection,
        'monthly_revenue': monthly_revenue,
        'month_labels': [m.strftime('%b %Y') for m in months],
        'month_values': [revenue_map.get(m.strftime('%Y-%m'), 0) for m in months],
        'method_labels': [item['payment_method'] for item in method_data],
        'method_values': [float(item['total']) for item in method_data],
        'status_labels': ['Paid', 'Partial', 'Pending'],
        'status_values': [paid_bills, partial_bills, pending_bills],
        'recent_payments': payments.select_related('bill__patient', 'received_by').order_by('-payment_date')[:10],
        'outstanding_bills': bills.filter(total_amount__gt=F('paid_amount')).select_related('patient').annotate(outstanding=F('total_amount') - F('paid_amount')).order_by('-outstanding')[:10],
        'legacy_difference': total_revenue - recorded_revenue,
    }
    return render(request, 'hms/billing_dashboard.html', context)

# ==========================================
# REPORTS DASHBOARD
# ==========================================

@role_required("Admin")
@never_cache
def reports_dashboard(request):

    context = {

        'total_patients': Patient.objects.count(),

        'total_doctors': Doctor.objects.count(),

        'total_appointments': Appointment.objects.count(),

        'total_departments': Department.objects.count(),

        'total_bills': Bill.objects.count(),

        'total_payments': Payment.objects.count(),

    }

    return render(
        request,
        'hms/reports_dashboard.html',
        context
    )
    
    
    
    
# ==========================================
# ADVANCED PATIENT REPORT
# ==========================================

from django import forms
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth


class PatientReportFilterForm(forms.Form):

    from_date = forms.DateField(
        required=False
    )

    to_date = forms.DateField(
        required=False
    )

    gender = forms.ChoiceField(
        choices=[('', 'All Genders')] +
        list(Patient.GENDER_CHOICES),
        required=False
    )

    blood_group = forms.ChoiceField(
        choices=[('', 'All Blood Groups')] +
        list(Patient.BLOOD_GROUP_CHOICES),
        required=False
    )

    q = forms.CharField(
        required=False,
        max_length=200
    )

    def clean(self):

        cleaned_data = super().clean()

        from_date = cleaned_data.get('from_date')
        to_date = cleaned_data.get('to_date')

        if from_date and to_date:

            if from_date > to_date:

                raise forms.ValidationError(
                    "From date cannot be greater than To date."
                )

        return cleaned_data


@role_required("Admin")
@never_cache
def patient_report(request):

    patients = Patient.objects.all()

    filter_form = PatientReportFilterForm(request.GET)

    from_date = ''
    to_date = ''
    gender = ''
    blood_group = ''
    q = ''

    # ======================================
    # FILTERS
    # ======================================

    if filter_form.is_valid():

        data = filter_form.cleaned_data

        from_date = data.get('from_date')
        to_date = data.get('to_date')
        gender = data.get('gender')
        blood_group = data.get('blood_group')
        q = data.get('q')

        if from_date:

            patients = patients.filter(
                created_at__date__gte=from_date
            )

        if to_date:

            patients = patients.filter(
                created_at__date__lte=to_date
            )

        if gender:

            patients = patients.filter(
                gender=gender
            )

        if blood_group:

            patients = patients.filter(
                blood_group=blood_group
            )

        if q:

            patients = patients.filter(

                Q(name__icontains=q) |

                Q(patient_id__icontains=q) |

                Q(phone__icontains=q)

            )

    else:

        patients = patients.none()

    # ======================================
    # PATIENT STATISTICS
    # ======================================

    total_patients = patients.count()

    male_patients = patients.filter(
        gender='M'
    ).count()

    female_patients = patients.filter(
        gender='F'
    ).count()

    other_patients = patients.filter(
        gender='O'
    ).count()

    # ======================================
    # REGISTRATION CHART
    # ======================================

    registration_data = patients.annotate(

        month=TruncMonth('created_at')

    ).values(

        'month'

    ).annotate(

        total=Count('id')

    ).order_by('month')

    month_labels = [

        item['month'].strftime('%b %Y')

        for item in registration_data

    ]

    month_values = [

        item['total']

        for item in registration_data

    ]

    # ======================================
    # GENDER CHART
    # ======================================

    gender_labels = [
        'Male',
        'Female',
        'Other'
    ]

    gender_values = [
        male_patients,
        female_patients,
        other_patients
    ]

    # ======================================
    # BLOOD GROUP CHART
    # ======================================

    blood_data = patients.values(

        'blood_group'

    ).annotate(

        total=Count('id')

    ).order_by('blood_group')

    blood_labels = [

        item['blood_group'] or 'Not Recorded'

        for item in blood_data

    ]

    blood_values = [

        item['total']

        for item in blood_data

    ]

    # ======================================
    # CONTEXT
    # ======================================

    context = {

        'patients': patients.order_by('-created_at'),

        'total_patients': total_patients,

        'male_patients': male_patients,

        'female_patients': female_patients,

        'other_patients': other_patients,

        'from_date': from_date,

        'to_date': to_date,

        'gender': gender,

        'blood_group': blood_group,

        'q': q,

        'blood_groups': Patient.BLOOD_GROUP_CHOICES,

        'month_labels': month_labels,

        'month_values': month_values,

        'gender_labels': gender_labels,

        'gender_values': gender_values,

        'blood_labels': blood_labels,

        'blood_values': blood_values,

        'filter_form': filter_form,

    }

    return render(

        request,

        'hms/patient_report.html',

        context

    )




# ==========================================
# DOCTOR PERFORMANCE REPORT
# ==========================================

from django import forms
from django.db.models import Count, Q


class DoctorReportFilterForm(forms.Form):

    from_date = forms.DateField(required=False)

    to_date = forms.DateField(required=False)

    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False
    )

    specialization = forms.ChoiceField(
        choices=[('', 'All Specializations')] +
        list(Doctor.SPECIALIZATION_CHOICES),
        required=False
    )

    availability = forms.ChoiceField(
        choices=[
            ('', 'All Doctors'),
            ('available', 'Available'),
            ('unavailable', 'Unavailable')
        ],
        required=False
    )

    q = forms.CharField(
        required=False,
        max_length=200
    )

    def clean(self):

        data = super().clean()

        from_date = data.get('from_date')
        to_date = data.get('to_date')

        if from_date and to_date:

            if from_date > to_date:

                raise forms.ValidationError(
                    'From date cannot be greater than To date.'
                )

        return data


@role_required("Admin")
@never_cache
def doctor_report(request):

    doctors = Doctor.objects.select_related(
        'department'
    ).all()

    filter_form = DoctorReportFilterForm(request.GET)

    from_date = None
    to_date = None
    department = None
    specialization = ''
    availability = ''
    q = ''

    appointment_filter = Q(
        appointment__pk__isnull=False
    )

    # ======================================
    # FILTERS
    # ======================================

    if filter_form.is_valid():

        data = filter_form.cleaned_data

        from_date = data.get('from_date')
        to_date = data.get('to_date')
        department = data.get('department')
        specialization = data.get('specialization')
        availability = data.get('availability')
        q = data.get('q')

        if department:

            doctors = doctors.filter(
                department=department
            )

        if specialization:

            doctors = doctors.filter(
                specialization=specialization
            )

        if availability == 'available':

            doctors = doctors.filter(
                available=True
            )

        elif availability == 'unavailable':

            doctors = doctors.filter(
                available=False
            )

        if q:

            doctors = doctors.filter(

                Q(name__icontains=q) |

                Q(email__icontains=q) |

                Q(specialization__icontains=q)

            )

        if from_date:

            appointment_filter &= Q(
                appointment__appointment_date__gte=from_date
            )

        if to_date:

            appointment_filter &= Q(
                appointment__appointment_date__lte=to_date
            )

    else:

        doctors = doctors.none()

    # ======================================
    # DOCTOR PERFORMANCE STATISTICS
    # ======================================

    doctors = doctors.annotate(

        total_appointments=Count(
            'appointment',
            filter=appointment_filter,
            distinct=True
        ),

        completed_appointments=Count(
            'appointment',
            filter=appointment_filter & Q(
                appointment__status='Completed'
            ),
            distinct=True
        ),

        scheduled_appointments=Count(
            'appointment',
            filter=appointment_filter & Q(
                appointment__status='Scheduled'
            ),
            distinct=True
        ),

        cancelled_appointments=Count(
            'appointment',
            filter=appointment_filter & Q(
                appointment__status='Cancelled'
            ),
            distinct=True
        ),

        no_show_appointments=Count(
            'appointment',
            filter=appointment_filter & Q(
                appointment__status='No Show'
            ),
            distinct=True
        ),

        total_consultations=Count(
            'appointment__consultation',
            filter=appointment_filter,
            distinct=True
        )

    ).order_by('-completed_appointments', 'name')

    doctor_records = list(doctors)

    # ======================================
    # OVERALL STATISTICS
    # ======================================

    total_doctors = len(doctor_records)

    available_doctors = sum(
        1 for doctor in doctor_records
        if doctor.available
    )

    unavailable_doctors = (
        total_doctors - available_doctors
    )

    total_appointments = sum(
        doctor.total_appointments
        for doctor in doctor_records
    )

    completed_appointments = sum(
        doctor.completed_appointments
        for doctor in doctor_records
    )

    scheduled_appointments = sum(
        doctor.scheduled_appointments
        for doctor in doctor_records
    )

    cancelled_appointments = sum(
        doctor.cancelled_appointments
        for doctor in doctor_records
    )

    no_show_appointments = sum(
        doctor.no_show_appointments
        for doctor in doctor_records
    )

    total_consultations = sum(
        doctor.total_consultations
        for doctor in doctor_records
    )

    # ======================================
    # COMPLETION PERCENTAGE
    # ======================================

    for doctor in doctor_records:

        if doctor.total_appointments > 0:

            doctor.completion_rate = round(

                (
                    doctor.completed_appointments /
                    doctor.total_appointments
                ) * 100,

                1

            )

        else:

            doctor.completion_rate = 0

    overall_completion = 0

    if total_appointments > 0:

        overall_completion = round(

            (
                completed_appointments /
                total_appointments
            ) * 100,

            1

        )

    # ======================================
    # CHART DATA
    # ======================================

    chart_doctors = doctor_records[:10]

    doctor_labels = [
        f"Dr. {doctor.name}"
        for doctor in chart_doctors
    ]

    completed_values = [
        doctor.completed_appointments
        for doctor in chart_doctors
    ]

    scheduled_values = [
        doctor.scheduled_appointments
        for doctor in chart_doctors
    ]

    status_labels = [
        'Completed',
        'Scheduled',
        'Cancelled',
        'No Show'
    ]

    status_values = [
        completed_appointments,
        scheduled_appointments,
        cancelled_appointments,
        no_show_appointments
    ]

    # ======================================
    # CONTEXT
    # ======================================

    context = {

        'doctors': doctor_records,

        'total_doctors': total_doctors,

        'available_doctors': available_doctors,

        'unavailable_doctors': unavailable_doctors,

        'total_appointments': total_appointments,

        'completed_appointments': completed_appointments,

        'scheduled_appointments': scheduled_appointments,

        'cancelled_appointments': cancelled_appointments,

        'no_show_appointments': no_show_appointments,

        'total_consultations': total_consultations,

        'overall_completion': overall_completion,

        'departments': Department.objects.all(),

        'specializations': Doctor.SPECIALIZATION_CHOICES,

        'selected_department': department,

        'specialization': specialization,

        'availability': availability,

        'from_date': from_date,

        'to_date': to_date,

        'q': q,

        'filter_form': filter_form,

        'doctor_labels': doctor_labels,

        'completed_values': completed_values,

        'scheduled_values': scheduled_values,

        'status_labels': status_labels,

        'status_values': status_values,

    }

    return render(
        request,
        'hms/doctor_report.html',
        context
    )




# ==========================================
# ADVANCED APPOINTMENT REPORT
# ==========================================

from django import forms
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth


class AppointmentReportFilterForm(forms.Form):

    from_date = forms.DateField(
        required=False
    )

    to_date = forms.DateField(
        required=False
    )

    doctor = forms.ModelChoiceField(
        queryset=Doctor.objects.all(),
        required=False
    )

    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False
    )

    status = forms.ChoiceField(
        choices=[('', 'All Status')] +
        list(Appointment.STATUS_CHOICES),
        required=False
    )

    q = forms.CharField(
        required=False,
        max_length=200
    )

    def clean(self):

        data = super().clean()

        from_date = data.get('from_date')
        to_date = data.get('to_date')

        if from_date and to_date:

            if from_date > to_date:

                raise forms.ValidationError(
                    'From date cannot be greater than To date.'
                )

        return data


@role_required("Admin")
@never_cache
def appointment_report(request):

    appointments = Appointment.objects.select_related(
        'patient',
        'doctor',
        'doctor__department'
    ).all()

    filter_form = AppointmentReportFilterForm(
        request.GET
    )

    from_date = None
    to_date = None
    doctor = None
    department = None
    status = ''
    q = ''

    # ======================================
    # APPLY FILTERS
    # ======================================

    if filter_form.is_valid():

        data = filter_form.cleaned_data

        from_date = data.get('from_date')
        to_date = data.get('to_date')
        doctor = data.get('doctor')
        department = data.get('department')
        status = data.get('status')
        q = data.get('q')

        if from_date:

            appointments = appointments.filter(
                appointment_date__gte=from_date
            )

        if to_date:

            appointments = appointments.filter(
                appointment_date__lte=to_date
            )

        if doctor:

            appointments = appointments.filter(
                doctor=doctor
            )

        if department:

            appointments = appointments.filter(
                doctor__department=department
            )

        if status:

            appointments = appointments.filter(
                status=status
            )

        if q:

            appointments = appointments.filter(

                Q(patient__name__icontains=q) |

                Q(patient__patient_id__icontains=q) |

                Q(doctor__name__icontains=q)

            )

    else:

        appointments = appointments.none()

    # ======================================
    # APPOINTMENT STATISTICS
    # ======================================

    statistics = appointments.aggregate(

        total=Count('id'),

        completed=Count(
            'id',
            filter=Q(status='Completed')
        ),

        scheduled=Count(
            'id',
            filter=Q(status='Scheduled')
        ),

        cancelled=Count(
            'id',
            filter=Q(status='Cancelled')
        ),

        no_show=Count(
            'id',
            filter=Q(status='No Show')
        )

    )

    total_appointments = statistics['total']

    completed_appointments = statistics['completed']

    scheduled_appointments = statistics['scheduled']

    cancelled_appointments = statistics['cancelled']

    no_show_appointments = statistics['no_show']

    completion_rate = 0

    if total_appointments > 0:

        completion_rate = round(

            (
                completed_appointments /
                total_appointments
            ) * 100,

            1

        )

    # ======================================
    # MONTHLY APPOINTMENT TREND
    # ======================================

    monthly_data = appointments.annotate(

        month=TruncMonth('appointment_date')

    ).values(

        'month'

    ).annotate(

        total=Count('id'),

        completed=Count(
            'id',
            filter=Q(status='Completed')
        )

    ).order_by('month')

    month_labels = [

        item['month'].strftime('%b %Y')

        for item in monthly_data

    ]

    month_values = [

        item['total']

        for item in monthly_data

    ]

    completed_values = [

        item['completed']

        for item in monthly_data

    ]

    # ======================================
    # APPOINTMENT STATUS CHART
    # ======================================

    status_labels = [

        'Completed',

        'Scheduled',

        'Cancelled',

        'No Show'

    ]

    status_values = [

        completed_appointments,

        scheduled_appointments,

        cancelled_appointments,

        no_show_appointments

    ]

    # ======================================
    # DOCTOR-WISE APPOINTMENTS
    # ======================================

    doctor_data = appointments.values(

        'doctor_id',

        'doctor__name'

    ).annotate(

        total=Count('id')

    ).order_by('-total', 'doctor__name')[:10]

    doctor_labels = [

        f"Dr. {item['doctor__name']}"

        for item in doctor_data

    ]

    doctor_values = [

        item['total']

        for item in doctor_data

    ]

    # ======================================
    # DEPARTMENT-WISE APPOINTMENTS
    # ======================================

    department_data = appointments.values(

        'doctor__department_id',

        'doctor__department__name'

    ).annotate(

        total=Count('id')

    ).order_by('-total', 'doctor__department__name')

    department_labels = [

        item['doctor__department__name']
        or 'Not Assigned'

        for item in department_data

    ]

    department_values = [

        item['total']

        for item in department_data

    ]

    # ======================================
    # CONTEXT
    # ======================================

    context = {

        'appointments': appointments.order_by(
            '-appointment_date',
            '-appointment_time'
        ),

        'total_appointments': total_appointments,

        'completed_appointments': completed_appointments,

        'scheduled_appointments': scheduled_appointments,

        'cancelled_appointments': cancelled_appointments,

        'no_show_appointments': no_show_appointments,

        'completion_rate': completion_rate,

        'doctors': Doctor.objects.all(),

        'departments': Department.objects.all(),

        'status_choices': Appointment.STATUS_CHOICES,

        'selected_doctor': doctor,

        'selected_department': department,

        'selected_status': status,

        'from_date': from_date,

        'to_date': to_date,

        'q': q,

        'filter_form': filter_form,

        'month_labels': month_labels,

        'month_values': month_values,

        'completed_values': completed_values,

        'status_labels': status_labels,

        'status_values': status_values,

        'doctor_labels': doctor_labels,

        'doctor_values': doctor_values,

        'department_labels': department_labels,

        'department_values': department_values,

    }

    return render(
        request,
        'hms/appointment_report.html',
        context
    )



# ==========================================
# DEPARTMENT-WISE REPORT
# ==========================================

from django import forms
from django.db.models import Count, Q


class DepartmentReportFilterForm(forms.Form):

    from_date = forms.DateField(required=False)

    to_date = forms.DateField(required=False)

    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False
    )

    q = forms.CharField(
        required=False,
        max_length=200
    )

    def clean(self):

        data = super().clean()

        from_date = data.get('from_date')
        to_date = data.get('to_date')

        if from_date and to_date:

            if from_date > to_date:

                raise forms.ValidationError(
                    'From date cannot be greater than To date.'
                )

        return data


@role_required("Admin")
@never_cache
def department_report(request):

    departments = Department.objects.all()

    filter_form = DepartmentReportFilterForm(
        request.GET
    )

    from_date = None
    to_date = None
    selected_department = None
    q = ''

    appointment_filter = Q(
        doctor__appointment__pk__isnull=False
    )

    # ======================================
    # APPLY FILTERS
    # ======================================

    if filter_form.is_valid():

        data = filter_form.cleaned_data

        from_date = data.get('from_date')
        to_date = data.get('to_date')
        selected_department = data.get('department')
        q = data.get('q')

        if selected_department:

            departments = departments.filter(
                pk=selected_department.pk
            )

        if q:

            departments = departments.filter(

                Q(name__icontains=q) |

                Q(description__icontains=q)

            )

        if from_date:

            appointment_filter &= Q(
                doctor__appointment__appointment_date__gte=from_date
            )

        if to_date:

            appointment_filter &= Q(
                doctor__appointment__appointment_date__lte=to_date
            )

    else:

        departments = departments.none()

    # ======================================
    # DEPARTMENT STATISTICS
    # ======================================

    departments = departments.annotate(

        total_doctors=Count(
            'doctor',
            distinct=True
        ),

        available_doctors=Count(
            'doctor',
            filter=Q(doctor__available=True),
            distinct=True
        ),

        total_patients=Count(
            'doctor__appointment__patient',
            filter=appointment_filter,
            distinct=True
        ),

        total_appointments=Count(
            'doctor__appointment',
            filter=appointment_filter,
            distinct=True
        ),

        completed_appointments=Count(
            'doctor__appointment',
            filter=appointment_filter & Q(
                doctor__appointment__status='Completed'
            ),
            distinct=True
        ),

        scheduled_appointments=Count(
            'doctor__appointment',
            filter=appointment_filter & Q(
                doctor__appointment__status='Scheduled'
            ),
            distinct=True
        ),

        cancelled_appointments=Count(
            'doctor__appointment',
            filter=appointment_filter & Q(
                doctor__appointment__status='Cancelled'
            ),
            distinct=True
        ),

        no_show_appointments=Count(
            'doctor__appointment',
            filter=appointment_filter & Q(
                doctor__appointment__status='No Show'
            ),
            distinct=True
        ),

        total_consultations=Count(
            'doctor__appointment__consultation',
            filter=appointment_filter,
            distinct=True
        )

    ).order_by('-total_appointments', 'name')

    department_records = list(departments)

    # ======================================
    # OVERALL STATISTICS
    # ======================================

    total_departments = len(department_records)

    total_doctors = sum(
        department.total_doctors
        for department in department_records
    )

    available_doctors = sum(
        department.available_doctors
        for department in department_records
    )

    total_appointments = sum(
        department.total_appointments
        for department in department_records
    )

    completed_appointments = sum(
        department.completed_appointments
        for department in department_records
    )

    scheduled_appointments = sum(
        department.scheduled_appointments
        for department in department_records
    )

    cancelled_appointments = sum(
        department.cancelled_appointments
        for department in department_records
    )

    no_show_appointments = sum(
        department.no_show_appointments
        for department in department_records
    )

    total_consultations = sum(
        department.total_consultations
        for department in department_records
    )

    # ======================================
    # UNIQUE PATIENT COUNT
    # ======================================

    department_ids = [
        department.pk
        for department in department_records
    ]

    appointments = Appointment.objects.filter(
        doctor__department_id__in=department_ids
    )

    if from_date:

        appointments = appointments.filter(
            appointment_date__gte=from_date
        )

    if to_date:

        appointments = appointments.filter(
            appointment_date__lte=to_date
        )

    total_patients = appointments.values(
        'patient_id'
    ).distinct().count()

    # ======================================
    # UNASSIGNED DOCTORS
    # ======================================

    unassigned_doctors = Doctor.objects.filter(
        department__isnull=True
    ).count()

    # ======================================
    # COMPLETION RATE
    # ======================================

    for department in department_records:

        department.completion_rate = 0

        if department.total_appointments > 0:

            department.completion_rate = round(

                (
                    department.completed_appointments /
                    department.total_appointments
                ) * 100,

                1

            )

    overall_completion = 0

    if total_appointments > 0:

        overall_completion = round(

            (
                completed_appointments /
                total_appointments
            ) * 100,

            1

        )

    # ======================================
    # CHART DATA
    # ======================================

    department_labels = [

        department.name

        for department in department_records

    ]

    doctor_values = [

        department.total_doctors

        for department in department_records

    ]

    appointment_values = [

        department.total_appointments

        for department in department_records

    ]

    completed_values = [

        department.completed_appointments

        for department in department_records

    ]

    patient_values = [

        department.total_patients

        for department in department_records

    ]

    status_labels = [

        'Completed',

        'Scheduled',

        'Cancelled',

        'No Show'

    ]

    status_values = [

        completed_appointments,

        scheduled_appointments,

        cancelled_appointments,

        no_show_appointments

    ]

    # ======================================
    # CONTEXT
    # ======================================

    context = {

        'departments': department_records,

        'all_departments': Department.objects.all(),

        'total_departments': total_departments,

        'total_doctors': total_doctors,

        'available_doctors': available_doctors,

        'total_patients': total_patients,

        'total_appointments': total_appointments,

        'completed_appointments': completed_appointments,

        'scheduled_appointments': scheduled_appointments,

        'cancelled_appointments': cancelled_appointments,

        'no_show_appointments': no_show_appointments,

        'total_consultations': total_consultations,

        'overall_completion': overall_completion,

        'unassigned_doctors': unassigned_doctors,

        'selected_department': selected_department,

        'from_date': from_date,

        'to_date': to_date,

        'q': q,

        'filter_form': filter_form,

        'department_labels': department_labels,

        'doctor_values': doctor_values,

        'appointment_values': appointment_values,

        'completed_values': completed_values,

        'patient_values': patient_values,

        'status_labels': status_labels,

        'status_values': status_values,

    }

    return render(
        request,
        'hms/department_report.html',
        context
    )


# ==========================================
# ADVANCED REVENUE REPORT
# ==========================================

from decimal import Decimal
from django import forms
from django.db.models import Sum, Count, Q
from django.db.models.functions import TruncMonth


class RevenueReportFilterForm(forms.Form):

    from_date = forms.DateField(required=False)

    to_date = forms.DateField(required=False)

    payment_method = forms.ChoiceField(
        choices=[('', 'All Methods')] +
        list(Bill.PAYMENT_METHOD_CHOICES),
        required=False
    )

    q = forms.CharField(
        required=False,
        max_length=200
    )

    def clean(self):

        data = super().clean()

        from_date = data.get('from_date')
        to_date = data.get('to_date')

        if from_date and to_date:

            if from_date > to_date:

                raise forms.ValidationError(
                    'From date cannot be greater than To date.'
                )

        return data


@role_required("Admin")
@never_cache
def revenue_report(request):

    zero = Decimal('0.00')

    bills = Bill.objects.select_related(
        'patient'
    ).all()

    payments = Payment.objects.select_related(
        'bill',
        'bill__patient',
        'received_by'
    ).all()

    filter_form = RevenueReportFilterForm(
        request.GET
    )

    from_date = None
    to_date = None
    payment_method = ''
    q = ''

    # ======================================
    # APPLY FILTERS
    # ======================================

    if filter_form.is_valid():

        data = filter_form.cleaned_data

        from_date = data.get('from_date')
        to_date = data.get('to_date')
        payment_method = data.get('payment_method')
        q = data.get('q')

        if from_date:

            bills = bills.filter(
                bill_date__gte=from_date
            )

            payments = payments.filter(
                payment_date__date__gte=from_date
            )

        if to_date:

            bills = bills.filter(
                bill_date__lte=to_date
            )

            payments = payments.filter(
                payment_date__date__lte=to_date
            )

        if payment_method:

            payments = payments.filter(
                payment_method=payment_method
            )

        if q:

            bills = bills.filter(

                Q(patient__name__icontains=q) |

                Q(patient__patient_id__icontains=q) |

                Q(bill_number__icontains=q)

            )

            payments = payments.filter(

                Q(bill__patient__name__icontains=q) |

                Q(bill__patient__patient_id__icontains=q) |

                Q(bill__bill_number__icontains=q)

            )

    else:

        bills = bills.none()
        payments = payments.none()

    # ======================================
    # BILL STATISTICS
    # ======================================

    bill_stats = bills.aggregate(

        total_bills=Count('id'),

        total_billed=Sum('total_amount'),

        total_received=Sum('paid_amount'),

        total_discount=Sum('discount'),

        paid_bills=Count(
            'id',
            filter=Q(payment_status='Paid')
        ),

        pending_bills=Count(
            'id',
            filter=Q(payment_status='Pending')
        ),

        partial_bills=Count(
            'id',
            filter=Q(payment_status='Partial')
        )

    )

    total_billed = bill_stats['total_billed'] or zero

    total_received = bill_stats['total_received'] or zero

    total_discount = bill_stats['total_discount'] or zero

    outstanding_balance = (
        total_billed - total_received
    )

    # ======================================
    # PAYMENT COLLECTION STATISTICS
    # ======================================

    payment_stats = payments.aggregate(

        total_collection=Sum('amount'),

        total_payments=Count('id')

    )

    total_collection = (
        payment_stats['total_collection'] or zero
    )

    total_payments = payment_stats['total_payments']

    average_payment = zero

    if total_payments:

        average_payment = (
            total_collection / total_payments
        ).quantize(Decimal('0.01'))

    # ======================================
    # COLLECTION RATE
    # ======================================

    collection_rate = zero

    if total_billed > 0:

        collection_rate = (

            (total_received / total_billed) * 100

        ).quantize(Decimal('0.01'))

    # ======================================
    # MONTHLY REVENUE CHART
    # ======================================

    monthly_data = payments.annotate(

        month=TruncMonth('payment_date')

    ).values(

        'month'

    ).annotate(

        total=Sum('amount')

    ).order_by('month')

    month_labels = [

        item['month'].strftime('%b %Y')

        for item in monthly_data

    ]

    month_values = [

        float(item['total'] or zero)

        for item in monthly_data

    ]

    # ======================================
    # PAYMENT METHOD DISTRIBUTION
    # ======================================

    method_data = payments.values(

        'payment_method'

    ).annotate(

        total=Sum('amount'),

        count=Count('id')

    ).order_by('-total')

    method_records = list(method_data)

    method_labels = [

        item['payment_method']

        for item in method_records

    ]

    method_values = [

        float(item['total'] or zero)

        for item in method_records

    ]

    # ======================================
    # BILL STATUS CHART
    # ======================================

    bill_status_labels = [
        'Paid',
        'Pending',
        'Partial'
    ]

    bill_status_values = [

        bill_stats['paid_bills'],

        bill_stats['pending_bills'],

        bill_stats['partial_bills']

    ]

    # ======================================
    # HOSPITAL-WIDE LEDGER DIFFERENCE
    # ======================================

    hospital_received = Bill.objects.aggregate(

        total=Sum('paid_amount')

    )['total'] or zero

    hospital_payments = Payment.objects.aggregate(

        total=Sum('amount')

    )['total'] or zero

    ledger_difference = (

        hospital_received - hospital_payments

    )

    # ======================================
    # CONTEXT
    # ======================================

    context = {

        'bills': bills.order_by('-bill_date', '-pk'),

        'payments': payments.order_by('-payment_date'),

        'total_bills': bill_stats['total_bills'],

        'total_billed': total_billed,

        'total_received': total_received,

        'outstanding_balance': outstanding_balance,

        'total_discount': total_discount,

        'total_collection': total_collection,

        'total_payments': total_payments,

        'average_payment': average_payment,

        'collection_rate': collection_rate,

        'paid_bills': bill_stats['paid_bills'],

        'pending_bills': bill_stats['pending_bills'],

        'partial_bills': bill_stats['partial_bills'],

        'ledger_difference': ledger_difference,

        'method_records': method_records,

        'payment_methods': Bill.PAYMENT_METHOD_CHOICES,

        'selected_method': payment_method,

        'from_date': from_date,

        'to_date': to_date,

        'q': q,

        'filter_form': filter_form,

        'month_labels': month_labels,

        'month_values': month_values,

        'method_labels': method_labels,

        'method_values': method_values,

        'bill_status_labels': bill_status_labels,

        'bill_status_values': bill_status_values,

    }

    return render(

        request,

        'hms/revenue_report.html',

        context

    )
