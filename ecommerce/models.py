from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.validators import MinValueValidator
from decimal import Decimal

class Profile(models.Model):
    USER_ROLES = (
        ('ADMIN', 'Admin'),
        ('VENDOR', 'Vendor'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=USER_ROLES, default='VENDOR')

    def __str__(self):
        return f"{self.user.username} - {self.role}"

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Categories"

class Product(models.Model):
    GENDER_CHOICES = (
        ('MEN', 'Men'),
        ('WOMEN', 'Women'),
        ('UNISEX', 'Unisex'),
    )
    
    PRODUCT_TYPE_CHOICES = (
        ('EYEWEAR', 'Eyewear'),
        ('ACCESSORY', 'Accessory'),
    )
    
    STOCK_STATUS_CHOICES = (
        ('IN_STOCK', 'In Stock'),
        ('LOW_STOCK', 'Low Stock'),
        ('OUT_OF_STOCK', 'Out of Stock'),
    )
    
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    brand_name = models.CharField(max_length=100, blank=True, help_text="Brand name (e.g., Ray-Ban, Oakley, Gucci)")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    vendor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='products')
    image_url = models.URLField(max_length=500, blank=True)
    thumbnail_image = models.ImageField(upload_to='products/thumbnails/', blank=True, null=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default='UNISEX')
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPE_CHOICES, default='EYEWEAR')
    stock_quantity = models.PositiveIntegerField(default=0)
    total_sold = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Analytics fields
    views = models.PositiveIntegerField(default=0)
    likes = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name
    
    def get_total_likes(self):
        return self.likes
    
    def get_total_views(self):
        return self.views
    
    def get_stock_status(self):
        if self.stock_quantity == 0:
            return 'OUT_OF_STOCK'
        elif self.stock_quantity <= 5:
            return 'LOW_STOCK'
        else:
            return 'IN_STOCK'
    
    def get_stock_status_display(self):
        status = self.get_stock_status()
        return dict(self.STOCK_STATUS_CHOICES)[status]
    
    def get_gender_display(self):
        return dict(self.GENDER_CHOICES)[self.gender]
    
    @property
    def has_discount(self):
        """Check if product has a discount (original_price is greater than price)"""
        return self.original_price is not None and self.original_price > self.price
    
    @property
    def discount_percentage(self):
        """Calculate discount percentage"""
        if self.has_discount:
            discount = self.original_price - self.price
            percentage = (discount / self.original_price) * 100
            return round(percentage, 0)
        return 0

class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='products/gallery/')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.product.name}"

class Accessory(models.Model):
    ACCESSORY_TYPE_CHOICES = (
        ('CLEANER', 'Lens Cleaner'),
        ('CASE', 'Eyeglass Case'),
        ('CLOTH', 'Cleaning Cloth'),
        ('TOOL', 'Repair Tool'),
        ('STRAP', 'Eyewear Strap'),
        ('OTHER', 'Other Accessory'),
    )
    
    COMPATIBILITY_CHOICES = (
        ('UNIVERSAL', 'Universal'),
        ('BRAND_SPECIFIC', 'Brand Specific'),
        ('MODEL_SPECIFIC', 'Model Specific'),
    )
    
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    accessory_type = models.CharField(max_length=20, choices=ACCESSORY_TYPE_CHOICES)
    compatibility = models.CharField(max_length=20, choices=COMPATIBILITY_CHOICES, default='UNIVERSAL')
    compatible_brands = models.CharField(
        max_length=500, blank=True,
        help_text='Comma-separated list of compatible brands if brand-specific'
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    total_sold = models.PositiveIntegerField(default=0)
    image_url = models.URLField(max_length=500, blank=True)
    thumbnail_image = models.ImageField(upload_to='accessories/thumbnails/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    views = models.PositiveIntegerField(default=0)
    vendor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accessories')
    
    def __str__(self):
        return self.name
    
    def get_accessory_type_display_label(self):
        return dict(self.ACCESSORY_TYPE_CHOICES).get(self.accessory_type, self.accessory_type)
    
    class Meta:
        verbose_name_plural = 'Accessories'


class AccessoryImage(models.Model):
    accessory = models.ForeignKey(Accessory, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='accessories/gallery/')
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Image for {self.accessory.name}"


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart', null=True, blank=True)
    session_id = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.user:
            return f"Cart for {self.user.username}"
        else:
            return f"Cart for session {self.session_id}"
    
    def get_total_price(self):
        return sum(item.get_total_price() for item in self.items.all())
    
    def get_total_items(self):
        return sum(item.quantity for item in self.items.all())

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    accessory = models.ForeignKey(Accessory, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        item = self.product or self.accessory
        item_name = item.name if item else 'Unknown'
        user_info = self.cart.user.username if self.cart.user else 'guest'
        return f"{self.quantity} x {item_name} in {user_info}'s cart"
    
    def get_total_price(self):
        item = self.product or self.accessory
        if item:
            return item.price * self.quantity
        return 0
    
    def get_price(self):
        item = self.product or self.accessory
        if item:
            return item.price
        return 0
    
    def get_item(self):
        """Return the actual item (product or accessory)"""
        return self.product or self.accessory

class Order(models.Model):
    ORDER_STATUS = (
        ('PENDING', 'Pending'),
        ('PENDING_VERIFICATION', 'Pending Verification'),
        ('VERIFIED', 'Verified'),
        ('CONFIRMED', 'Confirmed'),
        ('PROCESSING', 'Processing'),
        ('SHIPPED', 'Shipped'),
        ('DELIVERED', 'Delivered'),
        ('CANCELLED', 'Cancelled'),
    )
    
    CURRENCY_CHOICES = (
        ('USD', 'US Dollar'),
        ('SLSH', 'Somaliland Shilling'),
    )
    
    PAYMENT_STATUS = (
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
        ('REFUNDED', 'Refunded'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders', null=True, blank=True)
    guest_email = models.EmailField(null=True, blank=True)
    guest_fullname = models.CharField(max_length=200, null=True, blank=True)
    guest_phone = models.CharField(max_length=20, null=True, blank=True)
    guest_country = models.ForeignKey('Country', on_delete=models.SET_NULL, null=True, blank=True)
    guest_region = models.CharField(max_length=100, null=True, blank=True)
    guest_address = models.TextField(null=True, blank=True)
    order_number = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=ORDER_STATUS, default='PENDING')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='PENDING')
    payment_method = models.ForeignKey('PaymentMethod', on_delete=models.SET_NULL, null=True, blank=True)
    currency = models.CharField(max_length=4, choices=CURRENCY_CHOICES, default='USD')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    converted_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    shipping_address = models.TextField()
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        if self.user:
            return f"Order {self.order_number} by {self.user.username}"
        else:
            return f"Order {self.order_number} by guest ({self.guest_fullname})"
    
    def get_total_items(self):
        return sum(item.quantity for item in self.items.all())
    
    def get_display_amount(self):
        if self.currency == 'SLSH' and self.converted_amount:
            return f"{self.converted_amount:.2f} SLSH"
        return f"${self.total_amount:.2f}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    accessory = models.ForeignKey(Accessory, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    calculated_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        if self.product:
            return f"{self.quantity} x {self.product.name} in Order {self.order.order_number}"
        elif self.accessory:
            return f"{self.quantity} x {self.accessory.name} in Order {self.order.order_number}"
        else:
            return f"OrderItem {self.id} in Order {self.order.order_number}"
    
    def get_total_price(self):
        return self.price * self.quantity

class Country(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=2, unique=True)  # e.g., SO, US, UK
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.code})"

class ExchangeRate(models.Model):
    from_currency = models.CharField(max_length=3, default='USD')
    to_currency = models.CharField(max_length=4, default='SLSH')  # Somaliland Shilling
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    updated_by = models.ForeignKey(User, on_delete=models.CASCADE)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"1 {self.from_currency} = {self.rate} {self.to_currency}"

class PaymentMethod(models.Model):
    PAYMENT_TYPES = (
        ('ZAAD', 'Zaad'),
        ('EDAHAB', 'Edahab'),
        ('CARD', 'Credit/Debit Card'),
        ('BANK', 'Bank Transfer'),
    )
    
    name = models.CharField(max_length=50, choices=PAYMENT_TYPES)
    countries = models.ManyToManyField(Country)
    is_active = models.BooleanField(default=True)

    # Simple building blocks
    ussd_code = models.CharField(
        max_length=20,
        blank=True,
        help_text="Base USSD code, e.g. 880 for *880*merchant*amount#",
    )
    slsh_ussd_code = models.CharField(
        max_length=20,
        blank=True,
        help_text="Optional SLSH-specific USSD code. If empty, falls back to USSD code.",
    )
    merchant_number = models.CharField(
        max_length=50,
        blank=True,
        help_text="Merchant wallet / till number, e.g. 8197777.",
    )

    # Advanced templates (override the auto-generated pattern if provided)
    phone_command_template = models.TextField(
        help_text="Legacy template for phone command. Use {amount} and {currency} as placeholders",
        blank=True,
        null=True,
    )
    usd_command_template = models.TextField(
        help_text="Command template for USD payments. If empty, auto-builds from USSD + merchant as *USSD*MERCHANT*{amount}#",
        blank=True,
    )
    slsh_command_template = models.TextField(
        help_text="Command template for SLSH payments. If empty, auto-builds from SLSH USSD + merchant as *USSD*MERCHANT*{amount}#",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} for {self.countries.count()} countries"

class AdminContact(models.Model):
    CONTACT_TYPES = (
        ('PHONE', 'Phone Call'),
        ('WHATSAPP', 'WhatsApp'),
    )
    
    name = models.CharField(max_length=100)
    contact_type = models.CharField(max_length=10, choices=CONTACT_TYPES)
    contact_number = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_contact_type_display()})"

class OrderVerification(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='verification')
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Verification for {self.order.order_number}"

class ProductAcceptance(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='acceptance', null=True, default=None)
    vendor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accepted_products')
    is_accepted = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} - {self.vendor.username}"

class ProductLike(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='product_likes')
    session_id = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')
        # Remove unique constraint for guest users (allow multiple guests to like same product with different sessions)

    def __str__(self):
        if self.user:
            return f"{self.user.username} likes {self.product.name}"
        else:
            return f"Guest ({self.session_id}) likes {self.product.name}"

class VendorCommission(models.Model):
    COMMISSION_TYPES = (
        ('VERIFICATION', 'Online Verification'),
        ('SALE', 'Product Sale'),
    )
    
    COMMISSION_STATUS = (
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('PAID', 'Paid'),
        ('CANCELLED', 'Cancelled'),
    )
    
    vendor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='commissions')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='commissions', null=True, blank=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='commissions')
    commission_type = models.CharField(max_length=20, choices=COMMISSION_TYPES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=COMMISSION_STATUS, default='PENDING')
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  # Percentage
    sale_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)  # Total sale amount
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    verified_by_admin = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_commissions')
    verified_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.vendor.username} - {self.get_commission_type_display()} - ${self.amount}"

    class Meta:
        ordering = ['-created_at']

class ProductView(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='product_views')
    ip_address = models.GenericIPAddressField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        user_info = f"{self.user.username}" if self.user else f"Anonymous ({self.ip_address})"
        return f"{user_info} viewed {self.product.name}"
