from django.db import models

class OpticalReport(models.Model):
    # Customer Info
    full_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=20)
    date_created = models.DateTimeField(auto_now_add=True)
    reminder_date = models.DateField(blank=True, null=True, help_text="Date when patient should return for yearly optical replacement")

    # Right Eye (OD)
    od_sphere = models.DecimalField(max_digits=4, decimal_places=2)
    od_cylinder = models.DecimalField(max_digits=4, decimal_places=2, blank=True, null=True)
    od_axis = models.IntegerField(blank=True, null=True)

    # Left Eye (OS)
    os_sphere = models.DecimalField(max_digits=4, decimal_places=2)
    os_cylinder = models.DecimalField(max_digits=4, decimal_places=2, blank=True, null=True)
    os_axis = models.IntegerField(blank=True, null=True)

    # Common Measurements
    add_power = models.DecimalField(max_digits=4, decimal_places=2, blank=True, null=True)
    pupillary_distance = models.DecimalField(max_digits=5, decimal_places=2)
    
    # Payment tracking
    is_paid = models.BooleanField(default=False, help_text="Whether the customer has paid for this optical report")
    invoice_number = models.CharField(max_length=50, blank=True, null=True, help_text="Invoice number for payment tracking")
    payment_notes = models.TextField(blank=True, null=True, help_text="Notes about payment or invoice details")

    def __str__(self):
        return f"{self.full_name} - {self.date_created.strftime('%Y-%m-%d')}"
