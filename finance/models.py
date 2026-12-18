from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP
from ecommerce.models import Product, Accessory


class FinanceProductPricing(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='finance_pricing')
    min_selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.product.name} min price {self.min_selling_price}"


class FinanceInvoice(models.Model):
    PAYMENT_METHODS = (
        ('CASH', 'Cash'),
        ('ZAAD', 'Zaad'),
        ('EDAHAB', 'Edahab'),
        ('HYBRID', 'Hybrid'),
    )

    STATUS = (
        ('PENDING', 'Pending'),
        ('PARTIAL', 'Partially Paid'),
        ('PAID', 'Paid'),
    )

    invoice_number = models.CharField(max_length=40, unique=True)
    customer_fullname = models.CharField(max_length=200)
    customer_phone = models.CharField(max_length=20, blank=True, help_text="Customer phone number for filtering and contact")
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS)
    hybrid_details = models.TextField(blank=True)
    payment_date = models.DateTimeField(default=timezone.now)
    promise_date = models.DateField(null=True, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    vat_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('5.00'))
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    amount_due = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    remark = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.invoice_number

    def recalc_totals(self):
        subtotal = sum((item.total for item in self.items.all()), Decimal('0.00'))
        self.subtotal = subtotal
        vat_amt = (subtotal * self.vat_percent / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.vat_amount = vat_amt
        total_before_discount = (subtotal + vat_amt).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        discount_amt = self.discount_amount or Decimal('0.00')
        if self.discount_percent and self.discount_percent > 0:
            discount_amt = (total_before_discount * self.discount_percent / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.discount_amount = discount_amt

        total = (total_before_discount - discount_amt).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.total = total if total > 0 else Decimal('0.00')
        computed_due = (self.total - (self.amount_paid or Decimal('0.00'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.amount_due = computed_due if computed_due > 0 else Decimal('0.00')
        if (self.amount_paid or Decimal('0.00')) >= self.total:
            self.status = 'PAID'
        elif self.amount_paid > 0:
            self.status = 'PARTIAL'
        else:
            self.status = 'PENDING'


class FinanceInvoiceItem(models.Model):
    invoice = models.ForeignKey(FinanceInvoice, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, null=True, blank=True)
    accessory = models.ForeignKey(Accessory, on_delete=models.PROTECT, null=True, blank=True)
    quantity = models.PositiveIntegerField()
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        if self.product:
            return f"{self.invoice.invoice_number} - {self.product.name}"
        elif self.accessory:
            return f"{self.invoice.invoice_number} - {self.accessory.name}"
        return f"{self.invoice.invoice_number} - Unknown Item"

    # Payment Info
    is_paid = models.BooleanField(default=False, help_text="Whether the customer has paid for this optical report")
    invoice_number = models.CharField(max_length=50, blank=True, null=True, help_text="Invoice number for payment tracking")
    payment_notes = models.TextField(blank=True, null=True, help_text="Notes about payment or invoice details")
