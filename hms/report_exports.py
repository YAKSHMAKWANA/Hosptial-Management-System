import csv

from io import BytesIO
from django.http import HttpResponse, Http404
from django.utils import timezone
from django.db.models import Count
from django.views.decorators.cache import never_cache

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from .models import (
    Patient,
    Doctor,
    Appointment,
    Department,
    Bill,
    Payment
)

from .permissions import role_required


# ==========================================
# REPORT DATA
# ==========================================

def get_report_data(report_type):

    # PATIENT REPORT

    if report_type == 'patients':

        headers = [
            'Patient ID',
            'Patient Name',
            'Age',
            'Gender',
            'Blood Group',
            'Registration Date'
        ]

        rows = [
            [
                p.patient_id,
                p.name,
                p.age,
                p.get_gender_display(),
                p.blood_group,
                timezone.localtime(
                    p.created_at
                ).strftime('%d-%m-%Y')
            ]
            for p in Patient.objects.all()
        ]

    # DOCTOR REPORT

    elif report_type == 'doctors':

        headers = [
            'Doctor ID',
            'Doctor Name',
            'Specialization',
            'Department',
            'Qualification',
            'Experience',
            'Availability'
        ]

        rows = [
            [
                d.pk,
                d.name,
                d.specialization,
                d.department.name if d.department else '',
                d.qualification,
                d.experience_years,
                'Available' if d.available else 'Unavailable'
            ]
            for d in Doctor.objects.select_related(
                'department'
            )
        ]

    # APPOINTMENT REPORT

    elif report_type == 'appointments':

        headers = [
            'Appointment ID',
            'Patient ID',
            'Patient Name',
            'Doctor Name',
            'Department',
            'Appointment Date',
            'Appointment Time',
            'Status'
        ]

        rows = [
            [
                a.pk,
                a.patient.patient_id,
                a.patient.name,
                a.doctor.name,
                a.doctor.department.name
                if a.doctor.department else '',
                a.appointment_date.strftime('%d-%m-%Y'),
                a.appointment_time.strftime('%I:%M %p'),
                a.status
            ]
            for a in Appointment.objects.select_related(
                'patient',
                'doctor',
                'doctor__department'
            )
        ]

    # DEPARTMENT REPORT

    elif report_type == 'departments':

        headers = [
            'Department ID',
            'Department Name',
            'Description',
            'Total Doctors',
            'Total Appointments',
            'Unique Patients'
        ]

        departments = Department.objects.annotate(
            doctor_count=Count(
                'doctor',
                distinct=True
            ),
            appointment_count=Count(
                'doctor__appointment',
                distinct=True
            ),
            patient_count=Count(
                'doctor__appointment__patient',
                distinct=True
            )
        )

        rows = [
            [
                d.pk,
                d.name,
                d.description,
                d.doctor_count,
                d.appointment_count,
                d.patient_count
            ]
            for d in departments
        ]

    # REVENUE REPORT

    elif report_type == 'revenue':

        headers = [
            'Bill Number',
            'Patient ID',
            'Patient Name',
            'Bill Date',
            'Consultation Fee',
            'Medicine Charges',
            'Lab Charges',
            'Other Charges',
            'Discount',
            'Total Amount',
            'Paid Amount',
            'Balance Amount',
            'Payment Status'
        ]

        rows = [
            [
                b.bill_number,
                b.patient.patient_id,
                b.patient.name,
                b.bill_date.strftime('%d-%m-%Y'),
                b.consultation_fee,
                b.medicine_charges,
                b.lab_charges,
                b.other_charges,
                b.discount,
                b.total_amount,
                b.paid_amount,
                b.total_amount - b.paid_amount,
                b.payment_status
            ]
            for b in Bill.objects.select_related(
                'patient'
            )
        ]

    # PAYMENT REPORT

    elif report_type == 'payments':

        headers = [
            'Payment ID',
            'Bill Number',
            'Patient ID',
            'Patient Name',
            'Amount',
            'Payment Method',
            'Payment Date',
            'Received By'
        ]

        rows = [
            [
                p.pk,
                p.bill.bill_number,
                p.bill.patient.patient_id,
                p.bill.patient.name,
                p.amount,
                p.payment_method,
                timezone.localtime(
                    p.payment_date
                ).strftime('%d-%m-%Y %I:%M %p'),
                p.received_by.username
                if p.received_by else ''
            ]
            for p in Payment.objects.select_related(
                'bill',
                'bill__patient',
                'received_by'
            )
        ]

    else:

        raise Http404('Invalid report type.')

    return headers, rows


# ==========================================
# SAFE SPREADSHEET VALUES
# ==========================================

def safe_cell(value):

    if isinstance(value, str):

        value = ''.join(
            char for char in value
            if ord(char) >= 32 or char in '\n\r\t'
        )

        if (
            value.lstrip().startswith(
                ('=', '+', '-', '@')
            )
            or value.startswith(('\t', '\r', '\n'))
        ):
            return "'" + value

    return value


# ==========================================
# CSV EXPORT
# ==========================================

@role_required("Admin")
@never_cache
def export_csv(request, report_type):

    headers, rows = get_report_data(report_type)

    today = timezone.localdate().strftime('%Y-%m-%d')

    filename = f'{report_type}_report_{today}.csv'

    response = HttpResponse(
        content_type='text/csv; charset=utf-8'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{filename}"'
    )

    # UTF-8 support for Excel

    response.write('\ufeff')

    writer = csv.writer(response)

    writer.writerow(headers)

    for row in rows:

        writer.writerow([
            safe_cell(value)
            for value in row
        ])

    return response


# ==========================================
# EXCEL EXPORT
# ==========================================

@role_required("Admin")
@never_cache
def export_excel(request, report_type):

    headers, rows = get_report_data(report_type)

    workbook = Workbook()

    sheet = workbook.active

    sheet.title = report_type.title()

    total_columns = len(headers)

    # REPORT TITLE

    sheet.merge_cells(
        start_row=1,
        start_column=1,
        end_row=1,
        end_column=total_columns
    )

    title_cell = sheet.cell(
        row=1,
        column=1,
        value=f'MediCare 3D - {report_type.title()} Report'
    )

    title_cell.font = Font(
        size=18,
        bold=True,
        color='FFFFFF'
    )

    title_cell.fill = PatternFill(
        fill_type='solid',
        fgColor='172554'
    )

    title_cell.alignment = Alignment(
        horizontal='center',
        vertical='center'
    )

    sheet.row_dimensions[1].height = 35

    # GENERATED DATE

    sheet.merge_cells(
        start_row=2,
        start_column=1,
        end_row=2,
        end_column=total_columns
    )

    sheet.cell(
        row=2,
        column=1,
        value=(
            'Generated On: ' +
            timezone.localdate().strftime('%d-%m-%Y')
        )
    )

    sheet.row_dimensions[2].height = 25

    # TABLE HEADERS

    for column, header in enumerate(headers, start=1):

        cell = sheet.cell(
            row=4,
            column=column,
            value=header
        )

        cell.font = Font(
            bold=True,
            color='FFFFFF'
        )

        cell.fill = PatternFill(
            fill_type='solid',
            fgColor='2563EB'
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center'
        )

    sheet.row_dimensions[4].height = 28

    # TABLE RECORDS

    for row_number, row in enumerate(rows, start=5):

        for column_number, value in enumerate(row, start=1):

            cell = sheet.cell(
                row=row_number,
                column=column_number,
                value=safe_cell(value)
            )

            cell.alignment = Alignment(
                vertical='center',
                wrap_text=True
            )

            if row_number % 2 == 0:

                cell.fill = PatternFill(
                    fill_type='solid',
                    fgColor='EFF6FF'
                )

            if headers[column_number - 1] in [
                'Amount',
                'Consultation Fee',
                'Medicine Charges',
                'Lab Charges',
                'Other Charges',
                'Discount',
                'Total Amount',
                'Paid Amount',
                'Balance Amount'
            ]:

                cell.number_format = '#,##0.00'

        sheet.row_dimensions[row_number].height = 24

    # AUTO COLUMN WIDTH

    for column_number in range(1, total_columns + 1):

        max_length = len(headers[column_number - 1])

        for row_number in range(5, sheet.max_row + 1):

            value = sheet.cell(
                row=row_number,
                column=column_number
            ).value

            if value is not None:

                max_length = max(
                    max_length,
                    len(str(value))
                )

        sheet.column_dimensions[
            get_column_letter(column_number)
        ].width = min(max(max_length + 5, 15), 45)

    # EXCEL FILTER AND FREEZE HEADER

    sheet.freeze_panes = 'A5'

    sheet.auto_filter.ref = (
        f'A4:{get_column_letter(total_columns)}'
        f'{max(sheet.max_row, 4)}'
    )

    # DOWNLOAD FILE

    output = BytesIO()

    workbook.save(output)

    output.seek(0)

    today = timezone.localdate().strftime('%Y-%m-%d')

    filename = f'{report_type}_report_{today}.xlsx'

    response = HttpResponse(
        output.getvalue(),
        content_type=(
            'application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.sheet'
        )
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{filename}"'
    )

    return response