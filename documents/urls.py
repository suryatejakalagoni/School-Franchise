from django.urls import path

from . import views

urlpatterns = [
    path('student/<int:student_id>/report-card/', views.report_card_pdf, name='doc_report_card'),
    path('student/<int:student_id>/id-card/', views.id_card_pdf, name='doc_id_card'),
    path('payment/<int:payment_id>/receipt/', views.fee_receipt_pdf, name='doc_fee_receipt'),
]
