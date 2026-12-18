from django.urls import path
from . import views

urlpatterns = [
    path('optical-report/', views.create_optical_report, name='create_optical_report'),
    path('optical-reports/', views.optical_report_list, name='optical_report_list'),
    path('report-success/', views.report_success, name='report_success'),
    path('payment/<int:report_id>/', views.vendor_payment_status, name='vendor_payment_status'),
    path('chat-history/<int:report_id>/', views.vendor_chat_history, name='vendor_chat_history'),
    path('edit/<int:report_id>/', views.edit_optical_report, name='edit_optical_report'),
    path('delete/<int:report_id>/', views.delete_optical_report, name='delete_optical_report'),
    path('print/<int:report_id>/', views.print_optical_report, name='print_optical_report'),
]
