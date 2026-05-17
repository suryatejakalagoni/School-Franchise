from django.urls import path

from . import views

urlpatterns = [
    path('export.csv', views.export_payments_csv, name='export_payments_csv'),
    path('record/', views.record_payment, name='record_payment'),
]
