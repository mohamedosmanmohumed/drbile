from django.urls import path
from . import views

urlpatterns = [
    path('payment/', views.payment_form, name='finance_payment_form'),
    path('payments/', views.payment_list, name='finance_payment_list'),
    path('payments/<int:payment_id>/edit/', views.edit_payment, name='edit_payment'),
    path('payments/<int:payment_id>/delete/', views.delete_payment, name='delete_payment'),
    path('vendor-payments/', views.vendor_payment_list, name='finance_vendor_payment_list'),
    path('invoice/<int:invoice_id>/', views.generate_invoice, name='generate_invoice'),
    path('vendor-sales/', views.vendor_sales, name='vendor_sales'),
    path('admin-sales/', views.admin_sales_report, name='admin_sales_report'),
]
