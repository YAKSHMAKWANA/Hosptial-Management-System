from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.contrib.auth.models import User


# ==========================================
# USER PROFILE & ROLE MANAGEMENT
# ==========================================

class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Doctor', 'Doctor'),
        ('Receptionist', 'Receptionist'),
        ('Patient', 'Patient'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='Patient'
    )

    phone = models.CharField(
        max_length=15,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.role}"


# ==========================================
# DEPARTMENT MODEL
# ==========================================

class Department(models.Model):

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


# ==========================================
# DOCTOR MODEL
# ==========================================

class Doctor(models.Model):

    SPECIALIZATION_CHOICES = [
        ('General', 'General Physician'),
        ('Cardiology', 'Cardiology'),
        ('Neurology', 'Neurology'),
        ('Orthopedics', 'Orthopedics'),
        ('Pediatrics', 'Pediatrics'),
        ('Gynecology', 'Gynecology'),
        ('Dermatology', 'Dermatology'),
        ('ENT', 'ENT'),
        ('Ophthalmology', 'Ophthalmology'),
        ('Psychiatry', 'Psychiatry'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    name = models.CharField(max_length=200)

    specialization = models.CharField(
        max_length=100,
        choices=SPECIALIZATION_CHOICES,
        default='General'
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    phone = models.CharField(max_length=15)

    email = models.EmailField(unique=True)

    qualification = models.CharField(
        max_length=200,
        blank=True
    )

    experience_years = models.IntegerField(default=0)

    available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Dr. {self.name} ({self.specialization})"

    class Meta:
        ordering = ['name']


# ==========================================
# PATIENT MODEL
# ==========================================

class Patient(models.Model):

    BLOOD_GROUP_CHOICES = [
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
    ]

    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    # NEW: Connect Patient with Login Account

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='patient_profile'
    )

    patient_id = models.CharField(
        max_length=20,
        unique=True,
        blank=True
    )

    name = models.CharField(max_length=200)

    age = models.IntegerField()

    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES
    )

    blood_group = models.CharField(
        max_length=5,
        choices=BLOOD_GROUP_CHOICES,
        blank=True
    )

    phone = models.CharField(max_length=15)

    email = models.EmailField(blank=True)

    address = models.TextField()

    emergency_contact = models.CharField(
        max_length=15,
        blank=True
    )

    medical_history = models.TextField(blank=True)

    allergies = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):

        if not self.patient_id:

            last = Patient.objects.order_by('-id').first()

            num = (last.id + 1) if last else 1

            self.patient_id = f'PAT{num:04d}'

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.patient_id})"

    class Meta:
        ordering = ['-created_at']


# ==========================================
# APPOINTMENT MODEL
# ==========================================

class Appointment(models.Model):

    STATUS_CHOICES = [
        ('Scheduled', 'Scheduled'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
        ('No Show', 'No Show'),
    ]

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE
    )

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE
    )

    appointment_date = models.DateField()

    appointment_time = models.TimeField()

    reason = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Scheduled'
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):

        return (
            f"{self.patient.name} - "
            f"Dr. {self.doctor.name} on "
            f"{self.appointment_date}"
        )

    class Meta:
        ordering = [
            '-appointment_date',
            '-appointment_time'
        ]


# ==========================================
# BILLING MODEL
# ==========================================

class Bill(models.Model):

    PAYMENT_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Paid', 'Paid'),
        ('Partial', 'Partial'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Card', 'Card'),
        ('UPI', 'UPI'),
        ('Insurance', 'Insurance'),
    ]

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE
    )

    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    bill_number = models.CharField(
        max_length=20,
        unique=True,
        blank=True
    )

    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    medicine_charges = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    lab_charges = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    other_charges = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    paid_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='Pending'
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default='Cash'
    )

    bill_date = models.DateField(auto_now_add=True)

    notes = models.TextField(blank=True)

    def subtotal_amount(self):
        return sum((self.consultation_fee, self.medicine_charges,
                    self.lab_charges, self.other_charges), Decimal("0.00"))

    def clean(self):
        super().clean()
        errors = {}
        fields = ('consultation_fee', 'medicine_charges', 'lab_charges',
                  'other_charges', 'discount', 'paid_amount')
        for field in fields:
            value = getattr(self, field)
            if value is not None and value < 0:
                errors[field] = "Amount cannot be negative."
        if all(getattr(self, field) is not None for field in fields):
            subtotal = self.subtotal_amount()
            total = subtotal - self.discount
            if self.discount > subtotal:
                errors['discount'] = "Discount cannot exceed subtotal."
            if self.paid_amount > total:
                errors['paid_amount'] = "Paid amount cannot exceed total."
            if total > Decimal("99999999.99"):
                errors['__all__'] = "Total exceeds the supported amount."
        if self.appointment_id and self.patient_id:
            if self.appointment.patient_id != self.patient_id:
                errors['appointment'] = "Appointment must belong to this patient."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.bill_number:
            last = Bill.objects.order_by('-id').first()
            num = (last.id + 1) if last else 1
            self.bill_number = f'BILL{num:05d}'

        self.clean()
        self.total_amount = self.subtotal_amount() - self.discount
        if self.paid_amount == self.total_amount:
            self.payment_status = 'Paid'
        elif self.paid_amount == 0:
            self.payment_status = 'Pending'
        else:
            self.payment_status = 'Partial'
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {
                'total_amount', 'payment_status', 'bill_number'
            }
        super().save(*args, **kwargs)

    def balance_amount(self):

        return self.total_amount - self.paid_amount

    def __str__(self):

        return f"Bill {self.bill_number} - {self.patient.name}"

    class Meta:
        ordering = ['-bill_date']


# ==========================================
# RECEPTIONIST MODEL
# ==========================================

class Receptionist(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='receptionist_profile'
    )

    name = models.CharField(max_length=200)

    email = models.EmailField(unique=True)

    phone = models.CharField(max_length=15)

    address = models.TextField(blank=True)

    joining_date = models.DateField()

    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']
        
        
        
        
# ==========================================
# CONSULTATION MANAGEMENT
# ==========================================

class Consultation(models.Model):

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.PROTECT,
        related_name='consultation'
    )

    symptoms = models.TextField()

    diagnosis = models.TextField()

    treatment_notes = models.TextField()

    follow_up_date = models.DateField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    @property
    def patient(self):
        return self.appointment.patient

    @property
    def doctor(self):
        return self.appointment.doctor

    def __str__(self):
        return f"{self.patient.name} - Dr. {self.doctor.name}"

    class Meta:
        ordering = ['-created_at']
        
        
        
        
        
        # ==========================================
# PRESCRIPTION MANAGEMENT
# ==========================================

class Prescription(models.Model):

    consultation = models.OneToOneField(
        Consultation,
        on_delete=models.PROTECT,
        related_name='prescription'
    )

    instructions = models.TextField(
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    @property
    def patient(self):
        return self.consultation.patient

    @property
    def doctor(self):
        return self.consultation.doctor

    @property
    def prescription_number(self):
        return f"RX{self.pk:05d}" if self.pk else "New"

    def __str__(self):
        return f"{self.prescription_number} - {self.patient.name}"

    class Meta:
        ordering = ['-created_at']


# ==========================================
# PRESCRIPTION MEDICINES
# ==========================================

class PrescriptionMedicine(models.Model):

    prescription = models.ForeignKey(
        Prescription,
        on_delete=models.CASCADE,
        related_name='medicines'
    )

    medicine_name = models.CharField(
        max_length=200
    )

    dosage = models.CharField(
        max_length=100
    )

    frequency = models.CharField(
        max_length=100
    )

    duration = models.CharField(
        max_length=100
    )

    instructions = models.TextField(
        blank=True
    )

    def __str__(self):
        return self.medicine_name

    class Meta:
        ordering = ['id']

# ==========================================
# PAYMENT HISTORY (integration in next phase)
# ==========================================

class Payment(models.Model):
    bill = models.ForeignKey(Bill, on_delete=models.PROTECT, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.01"))])
    payment_method = models.CharField(max_length=20, choices=Bill.PAYMENT_METHOD_CHOICES)
    reference_number = models.CharField(max_length=100, blank=True)
    received_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    payment_date = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.bill.bill_number} - {self.amount}"

    class Meta:
        ordering = ['-payment_date']
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name='payment_amount_positive')
        ]
