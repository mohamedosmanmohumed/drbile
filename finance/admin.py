from django.contrib import admin
from .models import FinanceInvoice, FinanceInvoiceItem, FinanceProductPricing


class FinanceInvoiceItemInline(admin.TabularInline):
    model = FinanceInvoiceItem
    extra = 0
    readonly_fields = ('total',)


@admin.register(FinanceInvoice)
class FinanceInvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'customer_fullname', 'customer_phone', 'payment_method', 'total', 'amount_paid', 'amount_due', 'status', 'created_at')
    list_filter = ('payment_method', 'status', 'created_at')
    search_fields = ('invoice_number', 'customer_fullname', 'customer_phone')
    inlines = [FinanceInvoiceItemInline]


@admin.register(FinanceProductPricing)
class FinanceProductPricingAdmin(admin.ModelAdmin):
    list_display = ('product', 'min_selling_price', 'updated_at')
    search_fields = ('product__name',)
