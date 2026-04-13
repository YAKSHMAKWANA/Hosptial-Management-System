from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import date, timedelta
from .models import Patient, Doctor, Appointment, Bill, Department
from .forms import PatientForm, DoctorForm, AppointmentForm, BillForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.shortcuts import render, redirect


def register_view(request):

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')

        # Check username
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists")
            return render(request, 'hms/register.html')

        # Create user
        User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        messages.success(request, "Registration Successful!")
        return redirect('login')

    return render(request, 'hms/register.html')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'hms/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    today = date.today()
    context = {
        'total_patients': Patient.objects.count(),
        'total_doctors': Doctor.objects.count(),
        'today_appointments': Appointment.objects.filter(appointment_date=today).count(),
        'pending_bills': Bill.objects.filter(payment_status='Pending').count(),
        'recent_patients': Patient.objects.all()[:5],
        'today_appt_list': Appointment.objects.filter(appointment_date=today).select_related('patient', 'doctor')[:10],
        'monthly_revenue': Bill.objects.filter(
            bill_date__month=today.month, payment_status='Paid'
        ).aggregate(total=Sum('paid_amount'))['total'] or 0,
    }
    return render(request, 'hms/dashboard.html', context)


# ─── PATIENT VIEWS ──────────────────────────────────────────────────────────

@login_required
def patient_list(request):
    q = request.GET.get('q', '')
    patients = Patient.objects.all()
    if q:
        patients = patients.filter(Q(name__icontains=q) | Q(patient_id__icontains=q) | Q(phone__icontains=q))
    return render(request, 'hms/patient_list.html', {'patients': patients, 'q': q})


@login_required
def patient_add(request):
    form = PatientForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Patient registered successfully!')
        return redirect('patient_list')
    return render(request, 'hms/patient_form.html', {'form': form, 'title': 'Register Patient'})


@login_required
def patient_edit(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    form = PatientForm(request.POST or None, instance=patient)
    if form.is_valid():
        form.save()
        messages.success(request, 'Patient updated successfully!')
        return redirect('patient_list')
    return render(request, 'hms/patient_form.html', {'form': form, 'title': 'Edit Patient', 'patient': patient})


@login_required
def patient_detail(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    appointments = Appointment.objects.filter(patient=patient).select_related('doctor')
    bills = Bill.objects.filter(patient=patient)
    return render(request, 'hms/patient_detail.html', {
        'patient': patient, 'appointments': appointments, 'bills': bills
    })


@login_required
def patient_delete(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    if request.method == 'POST':
        patient.delete()
        messages.success(request, 'Patient deleted.')
        return redirect('patient_list')
    return render(request, 'hms/confirm_delete.html', {'object': patient, 'type': 'Patient'})


# ─── DOCTOR VIEWS ───────────────────────────────────────────────────────────

@login_required
def doctor_list(request):
    q = request.GET.get('q', '')
    doctors = Doctor.objects.all()
    if q:
        doctors = doctors.filter(Q(name__icontains=q) | Q(specialization__icontains=q))
    return render(request, 'hms/doctor_list.html', {'doctors': doctors, 'q': q})


@login_required
def doctor_add(request):
    form = DoctorForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Doctor added successfully!')
        return redirect('doctor_list')
    return render(request, 'hms/doctor_form.html', {'form': form, 'title': 'Add Doctor'})


@login_required
def doctor_edit(request, pk):
    doctor = get_object_or_404(Doctor, pk=pk)
    form = DoctorForm(request.POST or None, instance=doctor)
    if form.is_valid():
        form.save()
        messages.success(request, 'Doctor updated!')
        return redirect('doctor_list')
    return render(request, 'hms/doctor_form.html', {'form': form, 'title': 'Edit Doctor', 'doctor': doctor})


@login_required
def doctor_delete(request, pk):
    doctor = get_object_or_404(Doctor, pk=pk)
    if request.method == 'POST':
        doctor.delete()
        messages.success(request, 'Doctor removed.')
        return redirect('doctor_list')
    return render(request, 'hms/confirm_delete.html', {'object': doctor, 'type': 'Doctor'})


# ─── APPOINTMENT VIEWS ──────────────────────────────────────────────────────

@login_required
def appointment_list(request):
    q = request.GET.get('q', '')
    status = request.GET.get('status', '')
    appointments = Appointment.objects.select_related('patient', 'doctor').all()
    if q:
        appointments = appointments.filter(
            Q(patient__name__icontains=q) | Q(doctor__name__icontains=q)
        )
    if status:
        appointments = appointments.filter(status=status)
    return render(request, 'hms/appointment_list.html', {
        'appointments': appointments, 'q': q, 'status': status
    })


@login_required
def appointment_add(request):
    form = AppointmentForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Appointment booked!')
        return redirect('appointment_list')
    return render(request, 'hms/appointment_form.html', {'form': form, 'title': 'Book Appointment'})


@login_required
def appointment_edit(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    form = AppointmentForm(request.POST or None, instance=appt)
    if form.is_valid():
        form.save()
        messages.success(request, 'Appointment updated!')
        return redirect('appointment_list')
    return render(request, 'hms/appointment_form.html', {'form': form, 'title': 'Edit Appointment'})


@login_required
def appointment_delete(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    if request.method == 'POST':
        appt.delete()
        messages.success(request, 'Appointment deleted.')
        return redirect('appointment_list')
    return render(request, 'hms/confirm_delete.html', {'object': appt, 'type': 'Appointment'})


# ─── BILLING VIEWS ──────────────────────────────────────────────────────────

@login_required
def bill_list(request):
    q = request.GET.get('q', '')
    bills = Bill.objects.select_related('patient').all()
    if q:
        bills = bills.filter(Q(patient__name__icontains=q) | Q(bill_number__icontains=q))
    return render(request, 'hms/bill_list.html', {'bills': bills, 'q': q})


@login_required
def bill_add(request):
    form = BillForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Bill created!')
        return redirect('bill_list')
    return render(request, 'hms/bill_form.html', {'form': form, 'title': 'Create Bill'})


@login_required
def bill_edit(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    form = BillForm(request.POST or None, instance=bill)
    if form.is_valid():
        form.save()
        messages.success(request, 'Bill updated!')
        return redirect('bill_list')
    return render(request, 'hms/bill_form.html', {'form': form, 'title': 'Edit Bill', 'bill': bill})


@login_required
def bill_detail(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    return render(request, 'hms/bill_detail.html', {'bill': bill})


@login_required
def bill_delete(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == 'POST':
        bill.delete()
        messages.success(request, 'Bill deleted.')
        return redirect('bill_list')
    return render(request, 'hms/confirm_delete.html', {'object': bill, 'type': 'Bill'})
