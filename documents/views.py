from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.http import FileResponse
from django.shortcuts import get_object_or_404

# from students.models import Student  # moved to authentication.models — Phase 3
# from fees.models import Payment      # moved to authentication.models — Phase 3

from . import pdf as pdfgen


def _pdf_response(data: bytes, filename: str) -> FileResponse:
    return FileResponse(
        BytesIO(data),
        as_attachment=True,
        filename=filename,
        content_type='application/pdf',
    )


@login_required
def report_card_pdf(request, student_id):
    student = get_object_or_404(Student, pk=student_id)
    data = pdfgen.render_report_card(student)
    filename = f'report-card-{student.first_name.lower()}-{student.last_name.lower()}-{student.pk:04d}.pdf'
    return _pdf_response(data, filename)


@login_required
def id_card_pdf(request, student_id):
    student = get_object_or_404(Student, pk=student_id)
    data = pdfgen.render_id_card(student)
    filename = f'id-card-{student.first_name.lower()}-{student.last_name.lower()}-{student.pk:04d}.pdf'
    return _pdf_response(data, filename)


@login_required
def fee_receipt_pdf(request, payment_id):
    payment = get_object_or_404(Payment, pk=payment_id)
    data = pdfgen.render_fee_receipt(payment)
    rcpt = getattr(payment, 'receipt_number', None) or f'RCP-{payment.pk:06d}'
    filename = f'receipt-{rcpt}.pdf'
    return _pdf_response(data, filename)
