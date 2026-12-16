
from django import forms
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import Consultation
from django.forms import inlineformset_factory
from .models import Prescription, PrescriptionMedicine, Payment

from .models import (
    Patient,
    Doctor,
    Appointment,
    Bill,
    Department,
    Receptionist
)


# ==========================================
# PATIENT FORM
# ==========================================

class PatientForm(forms.ModelForm):

    class Meta:

        model = Patient

        exclude = ['user', 'patient_id', 'created_at']

        widgets = {

            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Full Name'
            }),

            'age': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Age'
            }),

            'gender': forms.Select(attrs={
                'class': 'form-select'
            }),

            'blood_group': forms.Select(attrs={
                'class': 'form-select'
            }),

            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Phone Number'
            }),

            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Email'
            }),

            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Address'
            }),

            'emergency_contact': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Emergency Contact'
            }),

            'medical_history': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2
            }),

            'allergies': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Allergies if any'
            }),
        }


# ==========================================
# DOCTOR FORM
# ==========================================

class DoctorForm(forms.ModelForm):

    class Meta:

        model = Doctor

        exclude = ['user', 'created_at']

        widgets = {

            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Doctor Full Name'
            }),

            'specialization': forms.Select(attrs={
                'class': 'form-select'
            }),

            'department': forms.Select(attrs={
                'class': 'form-select'
            }),

            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Phone Number'
            }),

            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Email'
            }),

            'qualification': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'MBBS, MD etc.'
            }),

            'experience_years': forms.NumberInput(attrs={
                'class': 'form-control'
            }),

            'available': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }


# ==========================================
# APPOINTMENT FORM
# ==========================================

class AppointmentForm(forms.ModelForm):

    class Meta:

        model = Appointment

        exclude = ['created_at']

        widgets = {

            'patient': forms.Select(attrs={
                'class': 'form-select'
            }),

            'doctor': forms.Select(attrs={
                'class': 'form-select'
            }),

            'appointment_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={
                    'class': 'form-control',
                    'type': 'date'
                }
            ),

            'appointment_time': forms.TimeInput(
                format='%H:%M',
                attrs={
                    'class': 'form-control',
                    'type': 'time'
                }
            ),

            'reason': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter reason for visit'
            }),

            'status': forms.Select(attrs={
                'class': 'form-select'
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter additional notes'
            }),
        }


    # ======================================
    # SMART APPOINTMENT VALIDATION
    # ======================================

    def clean(self):

        cleaned_data = super().clean()

        patient = cleaned_data.get('patient')
        doctor = cleaned_data.get('doctor')
        appointment_date = cleaned_data.get('appointment_date')
        appointment_time = cleaned_data.get('appointment_time')
        status = cleaned_data.get('status')

        if status != 'Scheduled':
            return cleaned_data


        # DOCTOR AVAILABILITY

        if doctor and not doctor.available:

            self.add_error(
                'doctor',
                'This doctor is currently unavailable.'
            )


        # PAST DATE & TIME VALIDATION

        now = timezone.localtime()

        if appointment_date:

            if appointment_date < now.date():

                self.add_error(
                    'appointment_date',
                    'Appointment date cannot be in the past.'
                )

            elif appointment_date == now.date():

                if appointment_time and appointment_time <= now.time():

                    self.add_error(
                        'appointment_time',
                        'Please select a future appointment time.'
                    )


        # DUPLICATE APPOINTMENT VALIDATION

        if appointment_date and appointment_time:

            existing_appointments = Appointment.objects.filter(
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                status='Scheduled'
            )

            if self.instance.pk:

                existing_appointments = existing_appointments.exclude(
                    pk=self.instance.pk
                )


            # DOCTOR DUPLICATE VALIDATION

            if doctor and existing_appointments.filter(
                doctor=doctor
            ).exists():

                self.add_error(
                    'appointment_time',
                    'This doctor already has an appointment at this time.'
                )


            # PATIENT DUPLICATE VALIDATION

            if patient and existing_appointments.filter(
                patient=patient
            ).exists():

                self.add_error(
                    'patient',
                    'This patient already has an appointment at this time.'
                )

        return cleaned_data


# ==========================================
# BILL FORM
# ==========================================

class BillForm(forms.ModelForm):
    class Meta:
        model = Bill
        fields = ['patient', 'appointment', 'consultation_fee',
                  'medicine_charges', 'lab_charges', 'other_charges',
                  'discount', 'paid_amount', 'payment_method', 'notes']
        widgets = {
            'patient': forms.Select(attrs={'class': 'form-select'}),
            'appointment': forms.Select(attrs={'class': 'form-select'}),
            **{name: forms.NumberInput(attrs={'class': 'form-control',
                'min': '0', 'step': '0.01'}) for name in (
                'consultation_fee', 'medicine_charges', 'lab_charges',
                'other_charges', 'discount', 'paid_amount')},
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Payments must be recorded separately, not overwritten by bill edits.
        self.fields['paid_amount'].disabled = True
        self.fields['payment_method'].disabled = True
        if self.instance.pk and self.instance.paid_amount > 0:
            self.fields['patient'].disabled = True
            self.fields['appointment'].disabled = True


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['amount', 'payment_method', 'reference_number', 'notes']
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'min': '0.01', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'reference_number': forms.TextInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, bill, **kwargs):
        super().__init__(*args, **kwargs)
        self.bill = bill
        self.instance.bill = bill
        self.fields['amount'].widget.attrs['max'] = str(bill.balance_amount())

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= 0:
            raise forms.ValidationError('Payment must be greater than zero.')
        if amount > self.bill.balance_amount():
            raise forms.ValidationError('Payment cannot exceed the pending balance.')
        return amount


# ==========================================
# RECEPTIONIST FORM (NEW)
# ==========================================

class ReceptionistForm(forms.ModelForm):

    class Meta:

        model = Receptionist

        fields = [
            'name',
            'email',
            'phone',
            'address',
            'joining_date',
            'active'
        ]

        widgets = {

            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Receptionist Full Name'
            }),

            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Email Address'
            }),

            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Phone Number'
            }),

            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter Address'
            }),

            'joining_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={
                    'class': 'form-control',
                    'type': 'date'
                }
            ),

            'active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }


# ==========================================
# STAFF ACCOUNT FORM (NEW)
# ==========================================

class StaffAccountForm(forms.Form):

    ROLE_CHOICES = [
        ('Doctor', 'Doctor'),
        ('Receptionist', 'Receptionist'),
    ]


    role = forms.ChoiceField(

        choices=ROLE_CHOICES,

        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )


    doctor = forms.ModelChoiceField(

        queryset=Doctor.objects.none(),

        required=False,

        empty_label='Select Doctor',

        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )


    receptionist = forms.ModelChoiceField(

        queryset=Receptionist.objects.none(),

        required=False,

        empty_label='Select Receptionist',

        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )


    username = forms.CharField(

        max_length=150,

        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter Username',
            'autocomplete': 'off'
        })
    )


    email = forms.EmailField(

        max_length=254,

        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter Email Address'
        })
    )


    password = forms.CharField(

        strip=False,

        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter Password',
            'autocomplete': 'new-password'
        })
    )


    confirm_password = forms.CharField(

        strip=False,

        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm Password',
            'autocomplete': 'new-password'
        })
    )


    # ======================================
    # SHOW STAFF WITHOUT LOGIN ACCOUNTS
    # ======================================

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields['doctor'].queryset = Doctor.objects.filter(
            user__isnull=True
        )

        self.fields['receptionist'].queryset = Receptionist.objects.filter(
            user__isnull=True,
            active=True
        )


    # ======================================
    # USERNAME VALIDATION
    # ======================================

    def clean_username(self):

        username = self.cleaned_data['username'].strip()

        for validator in User._meta.get_field('username').validators:
            validator(username)

        if User.objects.filter(
            username__iexact=username
        ).exists():

            raise forms.ValidationError(
                'This username already exists.'
            )

        return username


    # ======================================
    # EMAIL VALIDATION
    # ======================================

    def clean_email(self):

        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(
            email__iexact=email
        ).exists():

            raise forms.ValidationError(
                'This email is already registered.'
            )

        return email


    # ======================================
    # STAFF & PASSWORD VALIDATION
    # ======================================

    def clean(self):

        cleaned_data = super().clean()

        role = cleaned_data.get('role')
        doctor = cleaned_data.get('doctor')
        receptionist = cleaned_data.get('receptionist')

        username = cleaned_data.get('username')
        email = cleaned_data.get('email')

        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')


        # DOCTOR VALIDATION

        if role == 'Doctor':

            if not doctor:

                self.add_error(
                    'doctor',
                    'Please select a doctor.'
                )

            if receptionist:

                self.add_error(
                    'receptionist',
                    'Do not select a receptionist for a doctor account.'
                )

            if doctor and email and doctor.email.lower() != email.lower():

                self.add_error(
                    'email',
                    'Email must match the selected doctor record.'
                )


        # RECEPTIONIST VALIDATION

        elif role == 'Receptionist':

            if not receptionist:

                self.add_error(
                    'receptionist',
                    'Please select a receptionist.'
                )

            if doctor:

                self.add_error(
                    'doctor',
                    'Do not select a doctor for a receptionist account.'
                )

            if receptionist and email and receptionist.email.lower() != email.lower():

                self.add_error(
                    'email',
                    'Email must match the selected receptionist record.'
                )


        # CONFIRM PASSWORD VALIDATION

        if password and confirm_password:

            if password != confirm_password:

                self.add_error(
                    'confirm_password',
                    'Passwords do not match.'
                )


        # DJANGO PASSWORD VALIDATION

        if password:

            try:

                temp_user = User(
                    username=username or '',
                    email=email or ''
                )

                validate_password(
                    password,
                    user=temp_user
                )

            except ValidationError as error:

                self.add_error(
                    'password',
                    error
                )

        return cleaned_data


# ==========================================
# PATIENT ACCOUNT LINKING FORM
# ==========================================

class PatientLinkAccountForm(forms.Form):

    patient = forms.ModelChoiceField(
        queryset=Patient.objects.none(),
        empty_label='Select Patient Record',
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )

    user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        empty_label='Select Patient Account',
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )

    verified = forms.BooleanField(
        required=True,
        label='Patient identity has been verified',
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input'
        })
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields['patient'].queryset = Patient.objects.filter(
            user__isnull=True
        )

        self.fields['user'].queryset = User.objects.filter(
            profile__role='Patient',
            patient_profile__isnull=True,
            is_active=True,
            is_superuser=False,
            is_staff=False,
            doctor__isnull=True,
            receptionist_profile__isnull=True
        ).order_by('username')
        
        
        
        
        
        # ==========================================
# PATIENT SELF APPOINTMENT BOOKING FORM
# ==========================================

class PatientAppointmentForm(forms.ModelForm):

    class Meta:

        model = Appointment

        fields = [
            'doctor',
            'appointment_date',
            'appointment_time',
            'reason'
        ]

        widgets = {

            'doctor': forms.Select(attrs={
                'class': 'form-select'
            }),

            'appointment_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),

            'appointment_time': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time'
            }),

            'reason': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter reason for visit'
            })
        }

    def __init__(self, *args, patient=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.patient = patient

        self.fields['doctor'].queryset = Doctor.objects.filter(
            available=True
        )

        self.fields['appointment_date'].widget.attrs['min'] = (
            timezone.localdate().isoformat()
        )

    def clean(self):

        cleaned_data = super().clean()

        doctor = cleaned_data.get('doctor')
        date = cleaned_data.get('appointment_date')
        time = cleaned_data.get('appointment_time')

        now = timezone.localtime()

        if date and date < now.date():

            self.add_error(
                'appointment_date',
                'Appointment date cannot be in the past.'
            )

        elif date == now.date() and time and time <= now.time():

            self.add_error(
                'appointment_time',
                'Please select a future time.'
            )

        if doctor and not doctor.available:

            self.add_error(
                'doctor',
                'Doctor is currently unavailable.'
            )

        if date and time:

            appointments = Appointment.objects.filter(
                appointment_date=date,
                appointment_time=time,
                status='Scheduled'
            )

            if doctor and appointments.filter(doctor=doctor).exists():

                self.add_error(
                    'appointment_time',
                    'Doctor already has an appointment at this time.'
                )

            if self.patient and appointments.filter(
                patient=self.patient
            ).exists():

                self.add_error(
                    'appointment_time',
                    'You already have an appointment at this time.'
                )

        return cleaned_data
    
    
    
    
class ConsultationForm(forms.ModelForm):

    class Meta:

        model = Consultation

        fields = [
            'symptoms',
            'diagnosis',
            'treatment_notes',
            'follow_up_date'
        ]

        widgets = {

            'symptoms': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter patient symptoms'
            }),

            'diagnosis': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter diagnosis'
            }),

            'treatment_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Enter treatment notes'
            }),

            'follow_up_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={
                    'class': 'form-control',
                    'type': 'date'
                }
            ),

        }
        
        
        
        
        
        
        # ==========================================
# PRESCRIPTION FORM
# ==========================================

class PrescriptionForm(forms.ModelForm):

    class Meta:

        model = Prescription

        fields = ['instructions']

        widgets = {
            'instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Enter general instructions'
            })
        }


# ==========================================
# PRESCRIPTION MEDICINE FORM
# ==========================================

class PrescriptionMedicineForm(forms.ModelForm):

    class Meta:

        model = PrescriptionMedicine

        fields = [
            'medicine_name',
            'dosage',
            'frequency',
            'duration',
            'instructions'
        ]

        widgets = {

            'medicine_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Medicine name'
            }),

            'dosage': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Dosage'
            }),

            'frequency': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Frequency'
            }),

            'duration': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Duration'
            }),

            'instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Additional instructions'
            }),

        }


# ==========================================
# DYNAMIC MEDICINE FORMSET
# ==========================================

PrescriptionMedicineFormSet = inlineformset_factory(

    Prescription,

    PrescriptionMedicine,

    form=PrescriptionMedicineForm,

    extra=1,

    can_delete=True,

    min_num=1,

    validate_min=True,

    max_num=20,

    validate_max=True

)