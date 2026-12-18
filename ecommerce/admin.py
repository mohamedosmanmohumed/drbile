from django.contrib import admin
from .models import Category, Product, Cart, CartItem, Order, OrderItem, ProductLike, ProductView, Country, ExchangeRate, PaymentMethod, AdminContact, OrderVerification, ProductAcceptance

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']

@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'code']

@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ['from_currency', 'to_currency', 'rate', 'updated_by', 'updated_at']
    list_filter = ['from_currency', 'to_currency']
    search_fields = ['from_currency', 'to_currency']
    
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['name', 'is_active']
    filter_horizontal = ['countries']
    search_fields = ['name']

    fieldsets = (
        (None, {
            'fields': ('name', 'countries', 'is_active')
        }),
        ('Command Templates', {
            'fields': ('phone_command_template', 'usd_command_template', 'slsh_command_template'),
            'classes': ('collapse',),
            'description': "Templates for payment commands. Use {amount} and {phone} as placeholders."
        }),
    )

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'category', 'vendor', 'gender', 'stock_quantity', 'views', 'likes', 'created_at']
    list_filter = ['category', 'gender', 'created_at']
    search_fields = ['name', 'description']

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'session_id', 'created_at']
    search_fields = ['user__username', 'session_id']

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['cart', 'product', 'quantity']
    search_fields = ['product__name']

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_number', 'user', 'guest_fullname', 'total_amount', 'currency', 'status', 'payment_method', 'created_at']
    list_filter = ['status', 'currency', 'payment_method']
    search_fields = ['order_number', 'guest_fullname', 'guest_email']

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'quantity', 'price']
    search_fields = ['order__order_number', 'product__name']

@admin.register(ProductLike)
class ProductLikeAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'session_id', 'created_at']
    search_fields = ['user__username', 'product__name']

@admin.register(ProductView)
class ProductViewAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'ip_address', 'created_at']
    search_fields = ['user__username', 'product__name']

@admin.register(AdminContact)
class AdminContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_type', 'contact_number', 'is_active', 'created_at']
    list_filter = ['contact_type', 'is_active']
    search_fields = ['name', 'contact_number']

@admin.register(OrderVerification)
class OrderVerificationAdmin(admin.ModelAdmin):
    list_display = ['order', 'is_verified', 'verified_by', 'verified_at', 'created_at']
    list_filter = ['is_verified', 'verified_at']
    search_fields = ['order__order_number']
    readonly_fields = ['order']

@admin.register(ProductAcceptance)
class ProductAcceptanceAdmin(admin.ModelAdmin):
    list_display = ['product', 'vendor', 'is_accepted', 'accepted_at', 'created_at']
    list_filter = ['is_accepted', 'accepted_at']
    search_fields = ['product__name', 'vendor__username']
    readonly_fields = ['product']
