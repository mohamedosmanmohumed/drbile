from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('mens/', views.mens_collection, name='mens_collection'),
    path('womens/', views.womens_collection, name='womens_collection'),
    path('unisex/', views.unisex_collection, name='unisex_collection'),
    path('accessories/', views.accessories_collection, name='accessories_collection'),
    path('lab-services/', views.lab_services_collection, name='lab_services_collection'),
    path('contact/', views.contact_page, name='contact_page'),
    path('newsletter/subscribe/', views.newsletter_subscribe, name='newsletter_subscribe'),
    path('login/', views.login_view, name='login_view'),
    path('logout/', views.logout_view, name='logout_view'),
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/vendor/', views.vendor_dashboard, name='vendor_dashboard'),
    path('category/list/', views.category_list, name='category_list'),
    path('category/create/', views.category_create, name='category_create'),
    path('category/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('category/<int:pk>/delete/', views.category_delete, name='category_delete'),
    
    # Vendor Management URLs
    path('vendors/', views.vendor_list, name='vendor_list'),
    path('vendors/create/', views.vendor_create, name='vendor_create'),
    path('vendors/<int:pk>/edit/', views.vendor_edit, name='vendor_edit'),
    path('vendors/<int:pk>/delete/', views.vendor_delete, name='vendor_delete'),
    path('vendors/<int:pk>/reset-password/', views.vendor_reset_password, name='vendor_reset_password'),
    path('product/create/', views.unified_product_create, name='product_form'),
    path('product/create/', views.unified_product_create, name='unified_product_create'),
    path('accessory/create/', views.accessory_create, name='accessory_create'),
    path('accessory/<int:pk>/edit/', views.accessory_edit, name='accessory_edit'),
    path('accessory/<int:pk>/delete/', views.accessory_delete, name='accessory_delete'),
    path('product/list/', views.product_list, name='product_list'),
    path('product/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('product/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    path('accessory/<int:pk>/', views.accessory_detail, name='accessory_detail'),
    
    # Cart URLs
    path('cart/', views.view_cart, name='view_cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart, name='update_cart'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/checkout/', views.cart_to_payment, name='cart_checkout'),
    
    # Product Like URL
    path('like-product/<int:product_id>/', views.like_product, name='like_product'),
    
    # Checkout and Order URLs
    path('checkout/', views.checkout, name='checkout'),
    path('checkout/process/', views.process_checkout, name='process_checkout'),
    path('payment/<int:order_id>/', views.payment_form, name='payment_form'),
    path('order/confirmation/<int:order_id>/', views.order_confirmation, name='order_confirmation'),
    path('orders/', views.order_history, name='order_history'),
    path('order-detail/<int:order_id>/', views.order_detail, name='order_detail'),
    # API endpoints
    path('api/payment-methods/', views.api_payment_methods, name='api_payment_methods'),
    path('api/exchange-rate/', views.api_exchange_rate, name='api_exchange_rate'),
    
    # Admin management URLs
    path('dashboard/admin/countries/', views.country_management, name='country_management'),
    path('dashboard/admin/countries/create/', views.country_create, name='country_create'),
    path('dashboard/admin/countries/<int:pk>/edit/', views.country_edit, name='country_edit'),
    path('dashboard/admin/countries/<int:pk>/delete/', views.country_delete, name='country_delete'),
    path('dashboard/admin/exchange-rates/', views.exchange_rate_management, name='exchange_rate_management'),
    path('dashboard/admin/contacts/', views.contact_management, name='contact_management'),
    path('dashboard/admin/payment-methods/', views.payment_method_management, name='payment_method_management'),
    path('dashboard/admin/verifications/', views.verification_management, name='verification_management'),
    path('dashboard/admin/order-search/', views.order_search, name='order_search'),
    path('dashboard/admin/verification-history/', views.admin_verification_history, name='admin_verification_history'),
    path('dashboard/admin/product-acceptance/', views.product_acceptance_management, name='product_acceptance_management'),
    path('dashboard/admin/sales-hub/', views.sales_hub, name='sales_hub'),
    path('dashboard/admin/export-customers/', views.export_customers_csv, name='export_customers_csv'),
    
    # Backup Management URLs
    path('dashboard/admin/backup/', views.backup_management, name='backup_management'),
    path('dashboard/admin/backup/export/', views.export_backup, name='export_backup'),
    path('dashboard/admin/backup/import/', views.import_backup, name='import_backup'),
    
    # Admin Commission Management URLs
    path('dashboard/admin/commissions/', views.commission_management, name='commission_management'),
    path('dashboard/admin/commissions/<int:commission_id>/approve/', views.approve_commission, name='approve_commission'),
    path('dashboard/admin/commissions/<int:commission_id>/paid/', views.mark_commission_paid, name='mark_commission_paid'),
    
    # Admin Vendor Sales Report URLs
    path('dashboard/admin/vendor-verifications/', views.admin_vendor_verifications, name='admin_vendor_verifications'),
    path('dashboard/admin/sales-comparison/', views.admin_sales_comparison, name='admin_sales_comparison'),
    
    # Admin edit/delete URLs
    path('dashboard/admin/contacts/<int:contact_id>/edit/', views.edit_admin_contact, name='edit_admin_contact'),
    path('dashboard/admin/contacts/<int:contact_id>/delete/', views.delete_admin_contact, name='delete_admin_contact'),
    path('dashboard/admin/payment-methods/<int:method_id>/edit/', views.edit_payment_method, name='edit_payment_method'),
    path('dashboard/admin/payment-methods/<int:method_id>/delete/', views.delete_payment_method, name='delete_payment_method'),
    path('dashboard/admin/exchange-rates/<int:rate_id>/edit/', views.edit_exchange_rate, name='edit_exchange_rate'),
    path('dashboard/admin/exchange-rates/<int:rate_id>/delete/', views.delete_exchange_rate, name='delete_exchange_rate'),
    path('dashboard/admin/verifications/<int:verification_id>/verify/', views.verify_order, name='verify_order'),
    path('dashboard/admin/product-acceptance/<int:acceptance_id>/edit/', views.edit_product_acceptance, name='edit_product_acceptance'),
    
    # Vendor acceptance URLs
    path('dashboard/vendor/acceptance/', views.vendor_acceptance_list, name='vendor_acceptance_list'),
    path('dashboard/vendor/acceptance/<int:acceptance_id>/accept/', views.accept_product, name='accept_product'),
    
    # Vendor order verification URLs
    path('dashboard/vendor/orders/verification/', views.vendor_order_verification, name='vendor_order_verification'),
    path('dashboard/vendor/orders/search/', views.vendor_order_search, name='vendor_order_search'),
    path('dashboard/vendor/orders/verification-history/', views.vendor_verification_history, name='vendor_verification_history'),
    path('dashboard/vendor/orders/verification/<int:order_id>/', views.vendor_verify_order, name='vendor_verify_order'),
]
